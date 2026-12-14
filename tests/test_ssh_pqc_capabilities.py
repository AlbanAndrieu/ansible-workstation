"""Read-only capability checks; no sshd, LAN or service mutations."""

import importlib.util
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "capabilities",
    Path(__file__).resolve().parents[1] / "scripts/check-ssh-pqc-capabilities.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class CapabilitiesTest(unittest.TestCase):
    def test_complete_offer_is_not_effective_policy(self):
        def fake(command, **_kwargs):
            return subprocess.CompletedProcess(
                command, 0, "\n".join(MODULE.REQUIRED[command[-1]]) + "\n", ""
            )

        with patch.object(MODULE.subprocess, "run", side_effect=fake):
            report = MODULE.audit()
        self.assertTrue(report["baseline_available"])
        self.assertFalse(report["effective_config_verified"])
        self.assertFalse(report["negotiation_verified"])

    def test_missing_and_failed_are_not_success(self):
        def fake(command, **_kwargs):
            return subprocess.CompletedProcess(command, 0, "legacy-only\n", "")

        with patch.object(MODULE.subprocess, "run", side_effect=fake):
            self.assertFalse(MODULE.audit()["baseline_available"])
        with patch.object(MODULE.subprocess, "run", side_effect=OSError):
            report = MODULE.audit()
        self.assertFalse(report["baseline_available"])
        self.assertIsNone(report["roles"]["kex"]["algorithms"])

    def test_rejects_untrusted_output(self):
        result = subprocess.CompletedProcess([], 0, "bad value\n", "")
        with patch.object(MODULE.subprocess, "run", return_value=result):
            report = MODULE.audit()
        self.assertFalse(report["baseline_available"])
        self.assertNotIn("bad value", str(report))
