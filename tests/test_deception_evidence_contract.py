"""Offline contracts for the W15 synthetic-only EVE projection."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
FILTER = ROOT / "files/deception/eve-summary.jq"
RULES = ROOT / "files/deception/synthetic.rules"
_SPEC = importlib.util.spec_from_file_location(
    "replay",
    ROOT / "scripts/replay-deception-rules.py",
)
replay = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(replay)


def alert(sid=9900401, **overrides):
    return {
        "event_type": "alert",
        "src_ip": "PRIVATE",
        "payload": "SECRET",
        "alert": {"signature_id": sid, "gid": 1, "rev": 1, **overrides},
    }


class RuleContractTests(unittest.TestCase):
    def test_only_lab_rules(self):
        rules = [
            line for line in RULES.read_text().splitlines() if line.startswith("alert ")
        ]
        self.assertEqual(len(rules), 2)
        for rule, sid in zip(rules, (9900401, 9900402), strict=True):
            self.assertTrue(rule.startswith("alert http 192.0.2.10 any -> 192.0.2.2"))
            self.assertIn(f"sid:{sid}; rev:1;", rule)


def stats(gap=0, unseen=0):
    tcp = {"reassembly_gap": gap, "ack_unseen_data": unseen}
    return {"event_type": "stats", "stats": {"tcp": tcp, "host": "PRIVATE"}}


class ReplayTests(unittest.TestCase):
    """Fabrication et verdict ; le moteur réel ne tourne que sur le poste."""

    def test_packets_have_valid_checksums_and_lab_addresses(self):
        frame = replay.packet(replay.SUBJECT, replay.SENSOR, 1, 80, 1, 1, 2, b"abc")
        header, segment = frame[14:34], frame[34:]
        self.assertEqual(replay.checksum(header), 0)
        pseudo = header[12:20] + bytes([0, 6]) + len(segment).to_bytes(2, "big")
        self.assertEqual(replay.checksum(pseudo + segment), 0)
        for source in (replay.SUBJECT, replay.OTHER, replay.SENSOR):
            self.assertTrue(source.startswith("192.0.2."))

    def test_captures_are_reproducible_and_loss_removes_one_packet(self):
        first, second = replay.scenarios(), replay.scenarios()
        self.assertEqual(first, second)
        whole = replay.session([b"a", b"b"])
        self.assertEqual(len(replay.session([b"a", b"b"], drop=1)), len(whole) - 1)

    def test_lost_segment_never_counts_as_absence(self):
        def judge(gaps, gap_expected, uri=0):
            summary = {"uriAlerts": uri, "bodyAlerts": 0, "captureGaps": gaps}
            return replay.judge(summary, (0, 0), gap_expected)

        self.assertTrue(judge(0, False))
        self.assertFalse(judge(0, True))
        self.assertFalse(judge(1, False))
        self.assertFalse(judge(None, False))
        self.assertFalse(judge(0, False, uri=1))

    def test_engine_runs_without_network_or_privilege(self):
        with patch.object(replay.subprocess, "run") as run:
            replay.suricata(Path("/work-fixture"), "-T")
        command = " ".join(run.call_args.args[0])
        for option in ("--network none", "--cap-drop ALL", "--read-only", ":/rules:ro"):
            self.assertIn(option, command)
        self.assertRegex(replay.IMAGE, r"@sha256:[0-9a-f]{64}$")


@unittest.skipUnless(shutil.which("jq"), "jq not installed: projection NOT_RUN")
class EveProjectionTests(unittest.TestCase):
    def run_filter(self, rows, raw=False):
        data = rows if raw else "\n".join(map(json.dumps, rows))
        return subprocess.run(
            ["jq", "-n", "-e", "-f", str(FILTER)],
            input=data,
            text=True,
            capture_output=True,
            timeout=10,
        )

    def assert_counts(self, rows, expected):
        result = self.run_filter(rows)
        self.assertEqual(result.returncode, 0)
        data = json.loads(result.stdout)
        self.assertEqual((data["uriAlerts"], data["bodyAlerts"]), expected)
        self.assertEqual(data["verdict"], "observed-only")
        self.assertEqual(
            set(data),
            {
                "schemaVersion",
                "sensor",
                "scope",
                "verdict",
                "records",
                "uriAlerts",
                "bodyAlerts",
                "captureGaps",
            },
        )
        self.assertNotIn("SECRET", result.stdout)
        self.assertNotIn("PRIVATE", result.stdout)

    def test_positive_and_redaction(self):
        self.assert_counts([alert(), alert(9900402), alert(9900402)], (1, 2))

    def test_unrelated_alerts_and_nonalerts(self):
        self.assert_counts(
            [
                alert(9900403),
                alert(rev=2),
                alert(gid=2),
                {"event_type": "http", "alert": alert()["alert"]},
            ],
            (0, 0),
        )

    def test_capture_gaps_are_reported(self):
        for rows, expected in (
            ([alert()], None),
            ([stats()], 0),
            ([stats(gap=1)], 1),
            ([stats(unseen=2)], 2),
            ([stats(1, 2), alert(), stats()], 3),
        ):
            with self.subTest(rows=rows):
                result = self.run_filter(rows)
                self.assertEqual(result.returncode, 0)
                self.assertEqual(json.loads(result.stdout)["captureGaps"], expected)
                self.assertNotIn("PRIVATE", result.stdout)

    def test_invalid_input_emits_no_report(self):
        for rows in (
            [],
            [[]],
            [alert("9900401")],
            [alert(9900401.5)],
            [{"event_type": "alert"}],
            [{}],
            [{"event_type": "stats"}],
            [{"event_type": "stats", "stats": {"tcp": {"reassembly_gap": 0}}}],
            [stats(gap="1")],
            [stats(unseen=-1)],
        ):
            with self.subTest(rows=rows):
                result = self.run_filter(rows)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, "")

    def test_truncated_input_emits_no_report(self):
        result = self.run_filter('{"event_type":"http"}\n{', raw=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")

    def test_record_limit(self):
        result = self.run_filter([{"event_type": "flow"}] * 100001)
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
