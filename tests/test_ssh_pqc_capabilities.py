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
                command,
                0,
                "\n".join(MODULE.REQUIRED[command[-1]]) + "\n",
                "",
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

    def test_effective_config_reports_order_and_sha1(self):
        text = (
            "kexalgorithms curve25519-sha256,mlkem768x25519-sha256\n"
            "macs hmac-sha1,hmac-sha2-256\n"
        )
        result = subprocess.CompletedProcess([], 0, text, "")
        with patch.object(MODULE.subprocess, "run", return_value=result):
            row = MODULE.effective("nas")
        self.assertFalse(row["hybrid_first"])
        self.assertEqual(row["sha1_offered"], ["hmac-sha1"])
        broken = subprocess.CompletedProcess([], 255, "", "")
        with patch.object(MODULE.subprocess, "run", return_value=broken):
            self.assertEqual(MODULE.effective("nas"), {"status": "NOT_VERIFIED"})

    def test_negotiation_never_authenticates(self):
        log = (
            "debug1: kex: algorithm: {}\r\n"
            "debug1: kex: client->server cipher: aes256-gcm@openssh.com"
            " MAC: <implicit> compression: none\r\n"
        )
        cases = {"mlkem768x25519-sha256": True, "curve25519-sha256": False}
        for kex, hybrid in cases.items():
            result = subprocess.CompletedProcess([], 255, "", log.format(kex))
            with (
                self.subTest(kex=kex),
                patch.object(MODULE.subprocess, "run", return_value=result) as run,
            ):
                self.assertIs(MODULE.negotiate("nas")["hybrid"], hybrid)
                command = run.call_args.args[0]
                for option in (
                    "PubkeyAuthentication=no",
                    "PreferredAuthentications=none",
                    "ControlPath=none",
                    "StrictHostKeyChecking=yes",
                ):
                    self.assertIn(option, command)
                self.assertEqual(command[-2:], ["--", "nas"])

    def test_failed_negotiation_is_not_verified(self):
        log = "debug1: kex: algorithm: (no match)\r\n"
        result = subprocess.CompletedProcess([], 255, "", log)
        with patch.object(MODULE.subprocess, "run", return_value=result):
            self.assertEqual(MODULE.negotiate("nas"), {"status": "NOT_VERIFIED"})
        for host in ("-oProxyCommand=x", "a b", ""):
            with self.assertRaises(MODULE.argparse.ArgumentTypeError):
                MODULE.host_name(host)

    def test_rejects_untrusted_output(self):
        result = subprocess.CompletedProcess([], 0, "bad value\n", "")
        with patch.object(MODULE.subprocess, "run", return_value=result):
            report = MODULE.audit()
        self.assertFalse(report["baseline_available"])
        self.assertNotIn("bad value", str(report))
