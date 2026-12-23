"""Pure tests with a fake runner: no audit script, gsettings or systemctl runs."""

import datetime
import importlib.util
import json
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/audit-workstation-drift.py"
spec = importlib.util.spec_from_file_location("drift", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

NOW = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
REPORTS = {
    "audit-workstation-configuration.py": (
        0,
        {
            "policy": {
                "findings": {
                    "dns/resolver": {"level": "required", "outcome": "expected"},
                    "etc/apt": {"level": "review", "outcome": "review_required"},
                },
            },
        },
    ),
    "audit-workstation-listeners.py": (
        0,
        {"tcp": {"status": "ok", "summary": {"bind_scopes": {"wildcard": 0}}}},
    ),
    "audit-workstation-network.py": (
        0,
        {"firewall_probes": {"nft": {"status": "access_denied"}}},
    ),
    "audit-boot-integrity.py": (0, {"verdict": "secure_boot_on"}),
    "audit-input-capture.py": (2, {"verdict": "deskflow_unauthenticated_peers"}),
    "audit-openclaw-source.py": (None, ""),
}
TIMER = {
    "state": "LoadState=loaded\nActiveState=active\n",
    "service": "Result=success\n",
}
GSETTINGS = {
    "idle-delay": "uint32 300",
    "lock-enabled": "true",
    "lock-delay": "uint32 0",
}


def runner(overrides=None):
    reports = {**REPORTS, **(overrides or {})}

    def run(argv):
        name = Path(argv[3]).name if len(argv) > 3 else ""
        if name in reports:
            rc, data = reports[name]
            return rc, json.dumps(data) if isinstance(data, dict) else data
        if argv[0].endswith("gsettings"):
            return 0, GSETTINGS[argv[-1]] + "\n"
        if argv[0].endswith("systemctl") and "--user" in argv:
            unit = "service" if "workstation-cleanup.service" in argv else "state"
            return 0, TIMER[unit]
        if argv[0].endswith("systemctl"):
            stamp = int(NOW.timestamp()) - 3600
            return 0, f"InactiveEnterTimestamp=@{stamp}\nResult=success\n"
        return 0, "abc123\n"

    return run


class DriftContracts(unittest.TestCase):
    def test_statuses_and_worst_overall(self):
        report = mod.audit(runner(), NOW)
        checks = report["checks"]
        self.assertEqual(checks["config_dns"]["status"], "WARN")
        self.assertEqual(checks["listeners"]["status"], "PASS")
        self.assertEqual(checks["network_filter"]["status"], "NOT_RUN")
        self.assertEqual(checks["boot"]["status"], "PASS")
        self.assertEqual(checks["gnome_input_capture"]["status"], "FAIL")
        self.assertEqual(checks["openclaw_source"]["status"], "NOT_RUN")
        self.assertEqual(checks["gnome_session_lock"]["status"], "PASS")
        self.assertEqual(checks["backup_restic"]["detail"]["age_hours"], 1)
        self.assertEqual(report["overall"], "FAIL")
        self.assertEqual(report["repo_commit"], "abc123")
        self.assertEqual(report["generated_at"], "2026-11-29T00:00:00+00:00")

    def test_required_policy_drift_fails(self):
        drift = {
            "policy": {
                "findings": {
                    "dns/resolver": {"level": "required", "outcome": "missing"},
                },
            },
        }
        report = mod.audit(
            runner({"audit-workstation-configuration.py": (0, drift)}),
            NOW,
        )
        self.assertEqual(report["checks"]["config_dns"]["status"], "FAIL")
        self.assertEqual(
            report["checks"]["config_dns"]["detail"],
            {"policy_drift": ["dns/resolver"]},
        )

    def test_long_lock_warns_and_disabled_lock_fails(self):
        GSETTINGS["idle-delay"] = "uint32 1800"
        try:
            self.assertEqual(mod.gnome_lock(runner(), NOW)[0], "WARN")
            GSETTINGS["lock-enabled"] = "false"
            self.assertEqual(mod.gnome_lock(runner(), NOW)[0], "FAIL")
        finally:
            GSETTINGS.update({"idle-delay": "uint32 300", "lock-enabled": "true"})

    def test_missing_cleanup_timer_warns(self):
        self.assertEqual(
            mod.audit(runner(), NOW)["checks"]["cleanup_timer"]["status"],
            "PASS",
        )
        try:
            TIMER["state"] = "LoadState=not-found\nActiveState=inactive\n"
            check = mod.audit(runner(), NOW)["checks"]["cleanup_timer"]
        finally:
            TIMER["state"] = "LoadState=loaded\nActiveState=active\n"
        self.assertEqual(
            (check["status"], check["detail"]["load_state"]),
            ("WARN", "not-found"),
        )

    def test_failed_cleanup_run_warns_even_with_an_active_timer(self):
        try:
            TIMER["service"] = "Result=exit-code\n"
            check = mod.audit(runner(), NOW)["checks"]["cleanup_timer"]
        finally:
            TIMER["service"] = "Result=success\n"
        self.assertEqual(
            (check["status"], check["detail"]["last_result"]),
            ("WARN", "exit-code"),
        )

    def test_unreadable_sources_are_not_run(self):
        def broken(argv):
            return None, ""

        report = mod.audit(broken, NOW)
        self.assertNotIn(
            "PASS",
            {c["status"] for c in report["checks"].values() if c["source"] != "inline"},
        )
        self.assertEqual(report["checks"]["backup_restic"]["status"], "NOT_RUN")
        self.assertEqual(report["checks"]["cleanup_timer"]["status"], "NOT_RUN")
        self.assertEqual(report["repo_commit"], "unknown")


if __name__ == "__main__":
    unittest.main()
