"""Synthetic W17 receipts only; no workstation, network or filesystem probes."""

from __future__ import annotations

import copy
import datetime as dt
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "coverage", ROOT / "scripts/audit_backup_coverage.py"
)
coverage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(coverage)
NOW = dt.datetime(2026, 12, 28, 12, tzinfo=dt.timezone.utc)
STAMP = NOW.isoformat()


def evidence():
    rows = []
    for key in coverage.CLASSES:
        row = {
            "class_id": key,
            "scope": "complete",
            "zfs_state": "encrypted_unlocked",
            "transport": "encrypted_verified",
            "acl": "least_privilege_verified",
            "snapshot": "present",
            "snapshot_at": STAMP,
            "snapshot_cadence": "within_target_verified",
            "replication": "none",
            "copy_domain": "independent",
            "copy_at": STAMP,
            "copy_cadence": "within_target_verified",
            "copy_encryption": "encrypted_verified",
            "copy_delete_protection": "denied_verified",
            "recovery_keys": "independent_verified",
            "restore": "independent_verified",
            "restore_at": STAMP,
        }
        if key == "restic_system":
            row.update(
                restic_client="encrypted",
                restic_snapshot="present",
                restic_snapshot_at=STAMP,
                restic_cadence="within_target_verified",
            )
        rows.append(row)
    return {
        "schema": coverage.EVIDENCE_SCHEMA,
        "observed_at": STAMP,
        "revisions": {"workstation": "1" * 40, "nabla-compose": "2" * 40},
        "classes": rows,
    }


def assess(receipt):
    return coverage.project(receipt, NOW)


class BackupCoverageContract(unittest.TestCase):
    def test_absence_has_all_five_classes_and_never_passes(self):
        report = assess(None)
        self.assertEqual(report["schema"], coverage.REPORT_SCHEMA)
        self.assertEqual(report["evidence_state"], "absent")
        self.assertEqual(report["status"], "NOT_RUN")
        self.assertEqual(report["runtime_acceptance"], "NOT_RUN")
        self.assertEqual(
            [row["class_id"] for row in report["classes"]], list(coverage.CLASSES)
        )
        self.assertTrue(all(c["status"] == "NOT_RUN" for c in report["classes"]))

    def test_complete_receipt_assesses_only_provided_evidence(self):
        report = assess(evidence())
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(report["runtime_acceptance"], "NOT_RUN")
        restic, docs, *_ = report["classes"]
        self.assertEqual(restic["controls"]["restic_client"]["status"], "PASS")
        self.assertEqual(docs["controls"]["restic_client"]["status"], "N_A")
        self.assertEqual(docs["controls"]["replication"]["status"], "N_A")
        self.assertEqual(docs["status"], "PASS")

    def test_zfs_unencrypted_locked_unknown_separately_from_restic(self):
        for state, expected in (
            ("unencrypted", "FAIL"),
            ("encrypted_locked", "WARN"),
            ("unknown", "NOT_RUN"),
        ):
            with self.subTest(state=state):
                receipt = evidence()
                receipt["classes"][0]["zfs_state"] = state
                row = assess(receipt)["classes"][0]
                self.assertEqual(row["controls"]["restic_client"]["status"], "PASS")
                self.assertEqual(row["controls"]["zfs_state"]["status"], expected)
                self.assertEqual(row["status"], expected)

    def test_snapshot_is_not_independent_and_copy_without_restore_not_pass(self):
        for field, state, expected in (
            ("copy_domain", "same_domain", "FAIL"),
            ("copy_domain", "absent", "FAIL"),
            ("restore", "not_tested", "NOT_RUN"),
            ("restore", "source_only", "FAIL"),
            ("restore", "failed", "FAIL"),
            ("copy_encryption", "unencrypted", "FAIL"),
            ("copy_delete_protection", "deletion_possible", "FAIL"),
            ("recovery_keys", "dependent_on_source", "FAIL"),
            ("acl", "overbroad", "FAIL"),
            ("transport", "cleartext", "WARN"),
        ):
            with self.subTest(field=field, state=state):
                receipt = evidence()
                receipt["classes"][1][field] = state
                row = assess(receipt)["classes"][1]
                self.assertEqual(row["controls"]["snapshot"]["status"], "PASS")
                self.assertEqual(row["status"], expected)

    def test_uncovered_class_and_partial_scope_cannot_pass(self):
        receipt = evidence()
        receipt["classes"].pop()
        report = assess(receipt)
        self.assertEqual(report["classes"][-1]["class_id"], "nfs_videos")
        self.assertEqual(report["classes"][-1]["status"], "NOT_RUN")
        self.assertEqual(report["status"], "NOT_RUN")
        receipt["classes"][1]["scope"] = "partial"
        self.assertEqual(assess(receipt)["status"], "FAIL")

    def test_freshness_and_cadence_are_distinct(self):
        for field, check, duration in (
            ("restic_snapshot_at", "restic_snapshot", dt.timedelta(hours=49)),
            ("snapshot_at", "snapshot", dt.timedelta(hours=49)),
            ("copy_at", "copy_domain", dt.timedelta(hours=49)),
            ("restore_at", "restore", dt.timedelta(days=91)),
        ):
            with self.subTest(field=field):
                receipt = evidence()
                receipt["classes"][0][field] = (NOW - duration).isoformat()
                result = assess(receipt)["classes"][0]["controls"][check]
                self.assertEqual(result["status"], "WARN")
                self.assertEqual(result["freshness"], "stale")
        receipt = evidence()
        receipt["classes"][0]["snapshot_cadence"] = "outside_target"
        self.assertEqual(assess(receipt)["classes"][0]["status"], "WARN")
        receipt["classes"][0]["snapshot_cadence"] = "unknown"
        self.assertEqual(assess(receipt)["classes"][0]["status"], "NOT_RUN")
        del receipt["classes"][0]["copy_at"]
        result = assess(receipt)["classes"][0]["controls"]["copy_domain"]
        self.assertEqual(result["status"], "NOT_RUN")
        self.assertEqual(result["freshness"], "unknown")

    def test_stale_envelope_does_not_replay_historical_pass_or_failure(self):
        receipt = evidence()
        old = (NOW - dt.timedelta(days=3)).isoformat()
        receipt["observed_at"] = old
        for row in receipt["classes"]:
            for key in coverage.TIMES:
                if key in row:
                    row[key] = old
        receipt["classes"][1]["zfs_state"] = "unencrypted"
        report = assess(receipt)
        self.assertEqual(report["evidence_state"], "stale")
        self.assertEqual(report["status"], "NOT_RUN")
        self.assertNotIn("unencrypted", json.dumps(report))

    def test_invalid_future_dates_duplicate_ids_unknown_keys_or_types(self):
        bad = []
        for field, value in (
            ("observed_at", "2026-12-28T13:00:00Z"),
            ("observed_at", "2026-12-28"),
            ("observed_at", "2026-12-28T12:00:00+01:00"),
            ("revisions", {"workstation": "1" * 40}),
            ("schema", "unexpected"),
        ):
            receipt = evidence()
            receipt[field] = value
            bad.append(receipt)
        receipt = evidence()
        receipt["classes"] = [receipt["classes"][0]] * 2
        bad.append(receipt)
        for field, value in (
            ("class_id", "private/path"),
            ("class_id", {}),
            ("scope", True),
            ("zfs_state", []),
            ("copy_at", "2026-12-28T12:00:01Z"),
            ("keylocation", "PRIVATE-MARKER"),
        ):
            receipt = evidence()
            receipt["classes"][0][field] = value
            bad.append(receipt)
        for receipt in bad:
            with self.subTest():
                report = assess(receipt)
                self.assertEqual(report["evidence_state"], "invalid")
                self.assertEqual(report["status"], "NOT_RUN")
                self.assertNotIn("PRIVATE-MARKER", json.dumps(report))
                self.assertNotIn("private/path", json.dumps(report))

    def test_decode_rejects_duplicate_keys_oversize_and_invalid_utf8(self):
        for raw in (
            b'{"schema":"one","schema":"two"}',
            b" " * (coverage.MAX_EVIDENCE_BYTES + 1),
            b"\xff",
            b"null",
            b"{",
        ):
            self.assertEqual(assess(coverage.decode(raw))["evidence_state"], "invalid")
        receipt = evidence()
        encoded = json.dumps(receipt).encode()
        self.assertEqual(coverage.decode(encoded), receipt)

    def test_remediation_is_non_destructive_and_only_for_current_confirmed_gaps(self):
        no_receipt = assess(None)["remediation"]
        self.assertEqual(no_receipt["mode"], "plan_only")
        self.assertTrue(no_receipt["retain_source"])
        self.assertTrue(no_receipt["authorization_required"])
        self.assertEqual(no_receipt["execution"], "NOT_RUN")
        for row in no_receipt["classes"]:
            self.assertEqual(row["confirmed_gap_actions"], [])
            self.assertIn("scope", row["missing_evidence"])

        receipt = evidence()
        receipt["classes"][0]["zfs_state"] = "encrypted_locked"
        receipt["classes"][1]["zfs_state"] = "unencrypted"
        receipt["classes"][1]["copy_delete_protection"] = "deletion_possible"
        receipt["classes"][1]["restore"] = "not_tested"
        plan = assess(receipt)["remediation"]
        self.assertIn(
            "retain_source_until_reviewed_acceptance", plan["migration_gates"]
        )
        restic, docs, *_ = plan["classes"]
        self.assertEqual(
            restic["confirmed_gap_actions"],
            [
                {
                    "check": "zfs_state",
                    "action": "verify_dataset_unlock_and_recovery",
                    "owner": "nabla-compose",
                }
            ],
        )
        self.assertEqual(
            {a["action"] for a in docs["confirmed_gap_actions"]},
            {"prepare_separate_encrypted_dataset", "verify_deletion_protection"},
        )
        self.assertIn("restore", docs["missing_evidence"])
        self.assertNotIn("restore", [a["check"] for a in docs["confirmed_gap_actions"]])

    def test_output_is_detached_and_has_no_raw_fields(self):
        receipt = evidence()
        before = copy.deepcopy(receipt)
        report = assess(receipt)
        self.assertEqual(receipt, before)
        self.assertNotIn("snapshot_at", json.dumps(report))
        self.assertNotIn("copy_at", json.dumps(report))
        self.assertNotIn("restore_at", json.dumps(report))


if __name__ == "__main__":
    unittest.main()
