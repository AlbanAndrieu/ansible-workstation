#!/usr/bin/env python3
"""One read-only drift summary over the existing workstation audits (W09).

It collects nothing itself: each audit script runs once with fixed argv, and
only its verdict is mapped to PASS, WARN, FAIL or NOT_RUN, with provenance
(script, exit code, repo commit) and freshness (UTC time). Three small inline
collectors cover what no audit read yet: GNOME lock (gsettings), last Restic
backup (systemctl show) and disk usage (statvfs). Anything unreadable is
NOT_RUN, never PASS.
"""

from __future__ import annotations
import datetime
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys

_COMMON = importlib.util.spec_from_file_location(
    "audit_common",
    Path(__file__).with_name("audit_common.py"),
)
common = importlib.util.module_from_spec(_COMMON)
_COMMON.loader.exec_module(common)

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ("PASS", "WARN", "NOT_RUN", "FAIL")  # worst last
# Exit 2 is the audits' "reported, action needed" code: its JSON is still valid.
REPORTING_CODES = (0, 2)


def configuration(report, _rc):
    findings = report.get("policy", {}).get("findings", {})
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


def input_capture(report, rc):
    return ("PASS" if rc == 0 else "FAIL"), {"verdict": report.get("verdict")}


CHECKS = (
    ("config_dns", "audit-workstation-configuration.py", ("--json",), configuration),
    ("listeners", "audit-workstation-listeners.py", ("--format", "json"), listeners),
    ("network_filter", "audit-workstation-network.py", ("--format", "json"), network),
    ("boot", "audit-boot-integrity.py", (), verdict_of("secure_boot_on")),
    ("gnome_input_capture", "audit-input-capture.py", (), input_capture),
    ("openclaw_source", "audit-openclaw-source.py", (), verdict_of()),
)
LOCK_MAX_SECONDS = 900  # CIS-style 15 min idle lock
BACKUP_MAX_AGE = 48 * 3600
DISK_WARN, DISK_FAIL = 80, 95


def gnome_lock(runner, _now):
    def get(schema, key):
        rc, out = runner(["/usr/bin/gsettings", "get", schema, key])
        return out.split()[-1] if rc == 0 and out.split() else None

    idle = get("org.gnome.desktop.session", "idle-delay")
    enabled = get("org.gnome.desktop.screensaver", "lock-enabled")
    delay = get("org.gnome.desktop.screensaver", "lock-delay")
    if None in (idle, enabled, delay):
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
    if not stamp.isdigit():
        return "NOT_RUN", {"reason": "no_run_since_boot_or_unit_missing"}
    age = int(now.timestamp()) - int(stamp)
    detail = {"result": props.get("Result"), "age_hours": age // 3600}
    if props.get("Result") != "success":
        return "FAIL", detail
    # Off-site copy (W02) is not visible from here: PASS covers the TrueNAS repo only.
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


def evaluate(name, script, args, classify, runner):
    rc, out = runner(
        [sys.executable, "-I", "-B", str(ROOT / "scripts" / script), *args],
    )
    entry = {"source": f"scripts/{script}", "exit_code": rc}
    try:
        report = json.loads(out) if rc in REPORTING_CODES else None
    except ValueError:
        report = None
    if not isinstance(report, dict):
        return {
            **entry,
            "status": "NOT_RUN",
            "detail": {"reason": "audit_did_not_report"},
        }
    status, detail = classify(report, rc)
    return {**entry, "status": status, "schema": report.get("schema"), "detail": detail}


def commit(runner):
    rc, out = runner(
        ["/usr/bin/git", "-C", str(ROOT), "rev-parse", "--short=12", "HEAD"],
    )
    return out.strip() if rc == 0 else "unknown"


def audit(runner=run, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    checks = {name: evaluate(name, *rest, runner) for name, *rest in CHECKS}
    for name, collect in COLLECTORS:
        status, detail = collect(runner, now)
        checks[name] = {"source": "inline", "status": status, "detail": detail}
    counts = {s: sum(c["status"] == s for c in checks.values()) for s in STATUSES}
    return {
        "schema": "workstation-drift-summary/v1",
        "read_only": True,
        "generated_at": now.isoformat(timespec="seconds"),
        "repo_commit": commit(runner),
        "overall": max((c["status"] for c in checks.values()), key=STATUSES.index),
        "counts": counts,
        "checks": checks,
    }


def main():
    report = audit()
    common.emit(report)
    return 2 if report["overall"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
