#!/usr/bin/env python3
"""One read-only drift summary over the existing workstation audits (W09).

Each audit script runs once with fixed argv; existing verdicts, GNOME lock,
Restic service, disk usage and cleanup timer feed the W09 summary. W17
projects these observations and the existing system inventory into the 35
control IDs, without treating partial signals or historical receipts as PASS.
"""

from __future__ import annotations
import argparse
import datetime
import importlib.util
import json
import os
import re
from pathlib import Path
import subprocess
import sys

_COMMON = importlib.util.spec_from_file_location(
    "audit_common",
    Path(__file__).with_name("audit_common.py"),
)
common = importlib.util.module_from_spec(_COMMON)
_COMMON.loader.exec_module(common)
_PERSONAL = importlib.util.spec_from_file_location(
    "audit_personal_computer", Path(__file__).with_name("audit_personal_computer.py")
)
personal = importlib.util.module_from_spec(_PERSONAL)
_PERSONAL.loader.exec_module(personal)
_BACKUP_COVERAGE = importlib.util.spec_from_file_location(
    "audit_backup_coverage", Path(__file__).with_name("audit_backup_coverage.py")
)
backup_coverage = importlib.util.module_from_spec(_BACKUP_COVERAGE)
_BACKUP_COVERAGE.loader.exec_module(backup_coverage)

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("PASS", "WARN", "NOT_RUN", "FAIL")  # worst last
# Exit 2 is the audits' "reported, action needed" code: its JSON is still valid.
REPORTING_CODES = (0, 2)


def configuration(report, _rc):
    findings = report.get("policy", {}).get("findings", {})
    if not findings:
        return "NOT_RUN", {"reason": "policy_findings_missing"}
    broken = sorted(
        name
        for name, f in findings.items()
        if f.get("level") in ("required", "baseline") and f.get("outcome") != "expected"
    )
    review = sum(1 for f in findings.values() if f.get("outcome") == "review_required")
    if broken:
        return "FAIL", {"policy_drift": broken}
    return ("WARN" if review else "PASS"), {"review_required": review}


def listeners(report, _rc):
    tcp = report.get("tcp", {})
    if tcp.get("status") != "ok":
        return "NOT_RUN", {"tcp": common.public_status(tcp.get("status"))}
    wildcard = tcp["summary"]["bind_scopes"]["wildcard"]
    # Reachability is not measured here: wildcard binds need a firewall review.
    return ("WARN" if wildcard else "PASS"), {"tcp_wildcard": wildcard}


def network(report, _rc):
    probes = report.get("firewall_probes", {})
    if not any(p.get("status") == "ok" for p in probes.values()):
        return "NOT_RUN", {"reason": "firewall_rules_need_audit_network_privileged"}
    return "PASS", {"ip_forward": report.get("ip_forward")}


def verdict_of(*passing):
    def check(report, rc):
        verdict = report.get("verdict") or report.get("source_audit")
        return ("PASS" if verdict in passing or rc == 0 else "WARN"), {
            "verdict": verdict,
        }

    return check


def boot_integrity(report, _rc):
    state = report.get("secure_boot")
    verdict = report.get("verdict")
    security = personal.boot_security_projection(report.get("boot_security"))
    detail = {"boot_security": security}
    if (
        state == "enabled"
        and verdict == "secure_boot_on"
        and security["setup_mode"] == "user"
        and security["module_signature_enforcement"] == "enabled"
    ):
        return "PASS", {**detail, "verdict": verdict}
    if state in ("disabled", "legacy_bios") or (
        state == "enabled"
        and (
            verdict
            in (
                "secure_boot_on_kernel_without_signed_nvidia",
                "secure_boot_on_nvidia_untrusted",
                "secure_boot_on_setup_mode_inconsistent",
                "secure_boot_on_signature_enforcement_disabled",
            )
            or security["module_signature_enforcement"] == "disabled"
            or security["setup_mode"] == "setup"
        )
    ):
        return "WARN", {**detail, "reason": "boot_integrity_needs_review"}
    return "NOT_RUN", {**detail, "reason": "boot_state_or_enforcement_unknown"}


def input_capture(report, rc):
    return ("PASS" if rc == 0 else "FAIL"), {"verdict": report.get("verdict")}


CHECKS = (
    ("config_dns", "audit-workstation-configuration.py", ("--json",), configuration),
    ("listeners", "audit-workstation-listeners.py", ("--format", "json"), listeners),
    ("network_filter", "audit-workstation-network.py", ("--format", "json"), network),
    ("boot", "audit-boot-integrity.py", (), boot_integrity),
    ("gnome_input_capture", "audit-input-capture.py", (), input_capture),
    ("openclaw_source", "audit-openclaw-source.py", (), verdict_of()),
)
LOCK_MAX_SECONDS = 900  # CIS-style 15 min idle lock
BACKUP_MAX_AGE = 48 * 3600
DISK_WARN, DISK_FAIL = 80, 95


def gnome_lock(runner, _now):
    def get(schema, key):
        rc, out = runner(["/usr/bin/gsettings", "get", schema, key])
        if rc != 0 or not isinstance(out, str):
            return None
        value = out.strip()
        if key == "lock-enabled":
            return value if value in ("true", "false") else None
        match = re.fullmatch(r"uint32 ([0-9]{1,10})", value)
        return match.group(1) if match else None

    idle = get("org.gnome.desktop.session", "idle-delay")
    enabled = get("org.gnome.desktop.screensaver", "lock-enabled")
    delay = get("org.gnome.desktop.screensaver", "lock-delay")
    if (
        idle is None
        or delay is None
        or not idle.isdigit()
        or not delay.isdigit()
        or enabled not in ("true", "false")
        or len(idle) > 10
        or len(delay) > 10
    ):
        return "NOT_RUN", {"reason": "gsettings_unavailable"}
    seconds = int(idle) + int(delay)
    detail = {"lock_after_seconds": seconds, "lock_enabled": enabled == "true"}
    if enabled != "true" or int(idle) == 0:
        return "FAIL", detail
    return ("WARN" if seconds > LOCK_MAX_SECONDS else "PASS"), detail


def backup(runner, now):
    unit = "restic-backup.service"
    rc, out = runner(
        [
            "/usr/bin/systemctl",
            "show",
            unit,
            "-p",
            "Result",
            "-p",
            "InactiveEnterTimestamp",
            "--timestamp=unix",
        ],
    )
    props = (
        dict(line.partition("=")[::2] for line in out.splitlines()) if rc == 0 else {}
    )
    stamp = props.get("InactiveEnterTimestamp", "").lstrip("@")
    if not stamp.isdigit() or len(stamp) > 12 or not props.get("Result"):
        return "NOT_RUN", {"reason": "no_run_since_boot_or_unit_missing"}
    age = int(now.timestamp()) - int(stamp)
    if age < 0:
        return "NOT_RUN", {"reason": "future_backup_timestamp"}
    detail = {"result": props.get("Result"), "age_hours": age // 3600}
    if props.get("Result") != "success":
        return "FAIL", detail
    # Only the local service result is visible; no repository or copy proof.
    return ("PASS" if age <= BACKUP_MAX_AGE else "WARN"), detail


def storage(_runner, _now, mounts=("/", "/home")):
    used = {}
    for mount in mounts:
        try:
            st = os.statvfs(mount)
        except OSError:
            continue
        used[mount] = round(100 * (1 - st.f_bavail / st.f_blocks)) if st.f_blocks else 0
    if not used:
        return "NOT_RUN", {"reason": "statvfs_failed"}
    worst = max(used.values())
    status = "FAIL" if worst >= DISK_FAIL else "WARN" if worst >= DISK_WARN else "PASS"
    return status, {"used_percent": used}


def cleanup_timer(runner, _now):
    # W11 : le 11/12, le timer donné en place depuis le 22/11 n'était plus installé.
    rc, out = runner(
        [
            "/usr/bin/systemctl",
            "--user",
            "show",
            "workstation-cleanup.timer",
            "-p",
            "LoadState",
            "-p",
            "ActiveState",
        ],
    )
    props = (
        dict(line.partition("=")[::2] for line in out.splitlines()) if rc == 0 else {}
    )
    load, active = props.get("LoadState"), props.get("ActiveState")
    if load is None or active is None:
        return "NOT_RUN", {"reason": "user_systemd_unavailable"}
    detail = {"load_state": load, "active_state": active}
    # Le timer peut être actif alors que son dernier passage a échoué (20/12).
    rc, out = runner(
        [
            "/usr/bin/systemctl",
            "--user",
            "show",
            "workstation-cleanup.service",
            "-p",
            "Result",
        ],
    )
    detail["last_result"] = (
        out.strip().partition("=")[2] if rc == 0 else ""
    ) or "unknown"
    # Absent, arrêté ou en échec : avertissement, la correction reste manuelle.
    healthy = (
        load == "loaded" and active == "active" and detail["last_result"] == "success"
    )
    return ("PASS" if healthy else "WARN"), detail


COLLECTORS = (
    ("gnome_session_lock", gnome_lock),
    ("backup_restic", backup),
    ("storage_capacity", storage),
    ("cleanup_timer", cleanup_timer),
)


def run(argv):
    # Inherited env: user-unit and portal checks need the session bus.
    try:
        result = subprocess.run(
            argv,
            input="",
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
    except (subprocess.TimeoutExpired, OSError):
        return None, ""
    return result.returncode, result.stdout


def read_report(script, args, runner):
    rc, out = runner(
        [sys.executable, "-I", "-B", str(ROOT / "scripts" / script), *args],
    )
    try:
        report = json.loads(out) if rc in REPORTING_CODES else None
    except (ValueError, TypeError):
        report = None
    return rc, report if isinstance(report, dict) and report else None


def evaluate(name, script, args, classify, runner):
    rc, report = read_report(script, args, runner)
    entry = {"source": f"scripts/{script}", "exit_code": rc}
    if report is None:
        return {
            **entry,
            "status": "NOT_RUN",
            "detail": {"reason": "audit_did_not_report"},
        }
    try:
        status, detail = classify(report, rc)
    except (AttributeError, KeyError, TypeError, ValueError):
        return {
            **entry,
            "status": "NOT_RUN",
            "detail": {"reason": "invalid_audit_report"},
        }
    return {**entry, "status": status, "schema": report.get("schema"), "detail": detail}


def commit(runner):
    rc, out = runner(
        ["/usr/bin/git", "-C", str(ROOT), "rev-parse", "HEAD"],
    )
    revision = out.strip() if rc == 0 and isinstance(out, str) else ""
    return revision if re.fullmatch(r"[0-9a-f]{40}", revision) else "unknown"


def audit(runner=run, now=None, backup_evidence=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    checks = {name: evaluate(name, *rest, runner) for name, *rest in CHECKS}
    for name, collect in COLLECTORS:
        status, detail = collect(runner, now)
        checks[name] = {"source": "inline", "status": status, "detail": detail}
    counts = {s: sum(c["status"] == s for c in checks.values()) for s in STATUSES}
    revision = commit(runner)
    observed_at = now.astimezone(datetime.timezone.utc).isoformat(timespec="seconds")
    _, inventory = read_report(
        "audit-workstation-inventory.py", ("--format", "json"), runner
    )
    coverage = backup_coverage.project(backup_evidence, now)
    return {
        "schema": "workstation-drift-summary/v1",
        "read_only": True,
        "generated_at": observed_at,
        "repo_commit": revision[:12],
        "overall": max((c["status"] for c in checks.values()), key=STATUSES.index),
        "counts": counts,
        "checks": checks,
        "personal_computer_hardening": personal.project(
            checks, inventory, revision, observed_at, coverage
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--backup-evidence-stdin",
        action="store_true",
        help="Read a bounded, redacted W17 backup receipt from stdin; no NAS access",
    )
    args = parser.parse_args()
    evidence = None
    if args.backup_evidence_stdin:
        try:
            raw = sys.stdin.buffer.read(backup_coverage.MAX_EVIDENCE_BYTES + 1)
        except (AttributeError, OSError):
            raw = b""
        evidence = backup_coverage.decode(raw)
    report = audit(backup_evidence=evidence)
    common.emit(report)
    return 2 if report["overall"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
