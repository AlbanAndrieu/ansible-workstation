"""Offline contracts for the W15 synthetic-only EVE projection."""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
FILTER = ROOT / "files/deception/eve-summary.jq"
RULES = ROOT / "files/deception/synthetic.rules"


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

    def test_invalid_input_emits_no_report(self):
        for rows in (
            [],
            [[]],
            [alert("9900401")],
            [alert(9900401.5)],
            [{"event_type": "alert"}],
            [{}],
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
