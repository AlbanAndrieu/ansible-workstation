"""Pure tests with a fake runner: no audit script, gsettings or systemctl runs."""

import datetime
import importlib.util
import json
from pathlib import Path
import unittest
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/audit-workstation-drift.py"
spec = importlib.util.spec_from_file_location("drift", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

NOW = datetime.datetime(2026, 11, 29, tzinfo=datetime.timezone.utc)
REVISION = "abc123" + "0" * 34
PRIVATE = "private-fixture-do-not-export"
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
    "audit-boot-integrity.py": (
        0,
        {
            "secure_boot": "enabled",
            "verdict": "secure_boot_on",
            "boot_security": {
                "setup_mode": "user",
                "module_signature_enforcement": "enabled",
            },
        },
    ),
    "audit-workstation-inventory.py": (
        0,
        {
            "schema": "workstation-system-inventory/v1",
            "packages": {"unattended-upgrades": "1.0", "private": PRIVATE},
            "storage_and_boot": {"luks_device_detected": True, "serial": PRIVATE},
            "security": {
                "unit_states": {
                    "unattended-upgrades.service": {"is-active": "inactive"},
                    "apt-daily-upgrade.timer": {"is-active": "active"},
                },
                "apparmor_kernel_enabled": True,
            },
            "system": {"os": {"id": "ubuntu"}, "hostname": PRIVATE},
        },
    ),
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
        return 0, REVISION + "\n"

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
        self.assertEqual(report["repo_commit"], REVISION[:12])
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

    def personal(self, run=None):
        report = mod.audit(run or runner(), NOW)
        projected = report["personal_computer_hardening"]
        return projected, {c["control_id"]: c for c in projected["controls"]}

    def test_w17_projection_matches_matrix_and_redacts(self):
        projected, controls = self.personal()
        matrix = (
            SCRIPT.parents[1] / "docs/personal-computers-security-review.md"
        ).read_text()
        expected = [
            line.split("|")[1].strip()
            for line in matrix.splitlines()
            if line.startswith("| PC-")
        ]
        self.assertEqual(list(controls), expected)
        self.assertEqual(len(controls), 35)
        self.assertEqual(
            projected["schema"], "workstation-personal-computer-hardening/v1"
        )
        self.assertEqual(projected["revision"], REVISION)
        self.assertEqual(projected["observed_at"], NOW.isoformat())
        self.assertNotIn(PRIVATE, json.dumps(projected))
        self.assertEqual(controls["PC-01"]["status"], "WARN")
        self.assertEqual(controls["PC-02"]["status"], "NOT_RUN")
        self.assertEqual(controls["PC-03"]["status"], "NOT_RUN")
        self.assertEqual(controls["PC-05"]["status"], "PASS")
        self.assertEqual(controls["PC-11"]["source"], "manual")
        self.assertEqual(controls["PC-30"]["status"], "N_A")
        self.assertEqual(controls["PC-31"]["status"], "PASS")
        self.assertEqual(controls["PC-34"]["status"], "NOT_RUN")
        for control in controls.values():
            self.assertEqual(
                control["historical_evidence"]["control_id"], control["control_id"]
            )
            self.assertNotIn("status", control["historical_evidence"])

    def test_w17_unavailable_sources_never_pass(self):
        for rc, data in [
            (None, ""),
            (1, "permission denied"),
            (0, ""),
            (0, "{"),
            (0, {}),
            (0, {"unexpected": True}),
        ]:
            with self.subTest(rc=rc, data=data):
                _, controls = self.personal(
                    runner(
                        {
                            "audit-boot-integrity.py": (rc, data),
                            "audit-workstation-inventory.py": (rc, data),
                        }
                    )
                )
                for control in ("PC-01", "PC-02", "PC-31", "PC-34"):
                    self.assertEqual(controls[control]["status"], "NOT_RUN")

    def test_w17_ready_to_enable_not_enabled(self):
        _, controls = self.personal(
            runner(
                {
                    "audit-boot-integrity.py": (
                        0,
                        {
                            "secure_boot": "disabled",
                            "verdict": "secure_boot_off_ready_to_enable",
                        },
                    ),
                }
            )
        )
        self.assertEqual(controls["PC-31"]["status"], "WARN")

    def test_w17_active_units_do_not_prove_update_freshness(self):
        data = json.loads(json.dumps(REPORTS["audit-workstation-inventory.py"][1]))
        data["security"]["unit_states"]["unattended-upgrades.service"]["is-active"] = (
            "active"
        )
        _, controls = self.personal(
            runner({"audit-workstation-inventory.py": (0, data)})
        )
        self.assertEqual(controls["PC-01"]["status"], "NOT_RUN")
        self.assertEqual(controls["PC-01"]["reason"], "update_freshness_not_measured")

    def test_w17_collectors_run_once(self):
        calls = []
        fake = runner()

        def recording(argv):
            calls.append(argv)
            return fake(argv)

        self.personal(recording)
        for script in REPORTS:
            self.assertEqual(
                sum(len(argv) > 3 and Path(argv[3]).name == script for argv in calls), 1
            )

    def test_malformed_gsettings_and_future_backup(self):
        def malformed(argv):
            return 0, "unexpected 300"

        self.assertEqual(mod.gnome_lock(malformed, NOW)[0], "NOT_RUN")
        self.assertEqual(
            mod.backup(
                lambda _: (
                    0,
                    "Result=success\n"
                    f"InactiveEnterTimestamp=@{int(NOW.timestamp()) + 1}",
                ),
                NOW,
            )[0],
            "NOT_RUN",
        )

    def test_backup_evidence_is_additive_and_never_accepted_by_w09(self):
        receipt = {
            "schema": mod.backup_coverage.EVIDENCE_SCHEMA,
            "observed_at": NOW.isoformat(),
            "revisions": {"workstation": REVISION, "nabla-compose": "2" * 40},
            "classes": [
                {"class_id": "nfs_documents", "zfs_state": "unencrypted"},
            ],
        }
        baseline = mod.audit(runner(), NOW)
        observed = mod.audit(runner(), NOW, backup_evidence=receipt)
        self.assertEqual(observed["checks"], baseline["checks"])
        self.assertEqual(observed["counts"], baseline["counts"])
        self.assertEqual(observed["overall"], baseline["overall"])
        personal = observed["personal_computer_hardening"]
        coverage = personal["backup_coverage"]
        self.assertEqual(coverage["runtime_acceptance"], "NOT_RUN")
        self.assertEqual(coverage["status"], "FAIL")
        control = next(c for c in personal["controls"] if c["control_id"] == "PC-03")
        self.assertEqual(control["status"], "FAIL")
        self.assertEqual(control["reason"], "backup_coverage_gap_reported")

    def test_complete_supplied_evidence_cannot_override_local_failure_or_accept(self):
        for state, expected in (
            ("PASS", "NOT_RUN"),
            ("WARN", "WARN"),
            ("FAIL", "FAIL"),
        ):
            with self.subTest(state=state):
                projected = mod.personal.project(
                    {"backup_restic": {"status": state}},
                    None,
                    REVISION,
                    NOW.isoformat(),
                    {"status": "PASS"},
                )
                pc03 = next(
                    c for c in projected["controls"] if c["control_id"] == "PC-03"
                )
                self.assertEqual(pc03["status"], expected)

    def test_backup_evidence_stdin_is_explicit_bounded_and_invalid_on_read_failure(
        self,
    ):
        for args, read_value, expected in (
            ([], b"{}", None),
            (["--backup-evidence-stdin"], b'{"a": 1}', {"a": 1}),
            (["--backup-evidence-stdin"], OSError(), {}),
        ):
            with self.subTest(args=args, read_value=read_value):
                stdin = mock.Mock()
                if isinstance(read_value, OSError):
                    stdin.buffer.read.side_effect = read_value
                else:
                    stdin.buffer.read.return_value = read_value
                with (
                    mock.patch.object(mod.sys, "argv", ["audit", *args]),
                    mock.patch.object(mod.sys, "stdin", stdin),
                    mock.patch.object(
                        mod, "audit", return_value={"overall": "PASS"}
                    ) as audit,
                    mock.patch.object(mod.common, "emit"),
                ):
                    self.assertEqual(mod.main(), 0)
                    audit.assert_called_once_with(backup_evidence=expected)
                if args:
                    stdin.buffer.read.assert_called_once_with(
                        mod.backup_coverage.MAX_EVIDENCE_BYTES + 1
                    )
                else:
                    stdin.buffer.read.assert_not_called()

    def test_w17_boot_without_enforcement_never_passes(self):
        for security, expected in (
            ({"setup_mode": "user"}, "NOT_RUN"),
            (
                {"setup_mode": "user", "module_signature_enforcement": "disabled"},
                "WARN",
            ),
            (
                {"setup_mode": "setup", "module_signature_enforcement": "enabled"},
                "WARN",
            ),
        ):
            with self.subTest(security=security):
                report = mod.audit(
                    runner(
                        {
                            "audit-boot-integrity.py": (
                                0,
                                {
                                    "secure_boot": "enabled",
                                    "verdict": "secure_boot_on",
                                    "boot_security": security,
                                },
                            ),
                        }
                    ),
                    NOW,
                )
                self.assertEqual(report["checks"]["boot"]["status"], expected)

    def test_w17_storage_projection_is_redacted_and_partial_not_pass(self):
        inv = json.loads(json.dumps(REPORTS["audit-workstation-inventory.py"][1]))
        inv["storage_and_boot"]["coverage"] = {
            "schema": "workstation-storage-coverage/v1",
            "mounts": {
                "root": {"state": "luks_ancestor_observed", "scope": "exact_mount"},
                "home": {"state": PRIVATE, "scope": PRIVATE},
                "data": {"state": "no_luks_in_visible_chain", "scope": "exact_mount"},
            },
            "hibernation": {"resume_device": PRIVATE, "resume_storage": PRIVATE},
        }
        report = mod.audit(runner({"audit-workstation-inventory.py": (0, inv)}), NOW)
        w17 = report["personal_computer_hardening"]
        pc02 = next(c for c in w17["controls"] if c["control_id"] == "PC-02")
        self.assertEqual(pc02["status"], "WARN")
        self.assertEqual(w17["storage_coverage"]["mounts"]["home"]["state"], "unknown")
        self.assertEqual(w17["storage_coverage"]["runtime_acceptance"], "NOT_RUN")
        self.assertNotIn(PRIVATE, json.dumps(w17))


if __name__ == "__main__":
    unittest.main()
