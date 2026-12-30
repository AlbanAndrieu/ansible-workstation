"""Public-key fixtures only; no workstation or agent access."""

import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "ssh_crypto",
    Path(__file__).resolve().parents[1] / "scripts/audit-ssh-crypto.py",
)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class SshCryptoTest(unittest.TestCase):
    def test_policy_separates_classical_and_pqc(self):
        self.assertEqual(MODULE.classify("RSA", 1024), ("WEAK", "CLASSICAL_MIGRATION"))
        self.assertEqual(
            MODULE.classify("RSA", 2048),
            ("BELOW_TARGET", "CLASSICAL_MIGRATION"),
        )
        self.assertEqual(
            MODULE.classify("RSA", 4096),
            ("MODERN", "CLASSICAL_MIGRATION"),
        )
        self.assertEqual(
            MODULE.classify("ED25519-SK", 256),
            ("BELOW_ANSSI", "CLASSICAL_MIGRATION"),
        )
        self.assertEqual(
            MODULE.classify("ECDSA", 384),
            ("MODERN", "CLASSICAL_MIGRATION"),
        )
        self.assertEqual(MODULE.classify("future", 256), ("UNKNOWN", "UNKNOWN"))

    def test_fixed_curve_formats_cannot_become_modern_by_reported_size(self):
        for algorithm in ("ED25519", "ED25519-SK", "ECDSA-SK", "ED25519-SK-CERT"):
            self.assertEqual(
                MODULE.classify(algorithm, 256), ("BELOW_ANSSI", "CLASSICAL_MIGRATION")
            )
            self.assertEqual(MODULE.classify(algorithm, 384), ("UNKNOWN", "UNKNOWN"))
        self.assertEqual(
            MODULE.classify("ECDSA", 521), ("MODERN", "CLASSICAL_MIGRATION")
        )
        self.assertEqual(MODULE.classify("ECDSA", 400), ("UNKNOWN", "UNKNOWN"))

    def test_public_fixture_and_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            ssh = root / ".ssh"
            ssh.mkdir()
            host = root / "host"
            host.mkdir()
            path = root / "synthetic"
            subprocess.run(
                [
                    "/usr/bin/ssh-keygen",
                    "-q",
                    "-t",
                    "ed25519",
                    "-N",
                    "",
                    "-C",
                    "private-comment",
                    "-f",
                    str(path),
                ],
                check=True,
            )
            public = ssh / "test.pub"
            public.write_bytes(path.with_suffix(".pub").read_bytes())
            private = MODULE.inventory(root, host, True)
            self.assertEqual(private["keys"][0]["algorithm"], "ED25519")
            self.assertIn("fingerprint", private["keys"][0])
            self.assertNotIn("private-comment", str(private))
            self.assertNotIn("fingerprint", MODULE.inventory(root, host)["keys"][0])
            # Clé d'un autre outil : hors périmètre. Clé SSH abîmée : erreur.
            (ssh / "wireguard.pub").write_text("c3ludGhldGljLW5vdC1hLWtleQ==\n")
            other = MODULE.inventory(root, host)
            self.assertEqual((other["errors"], other["not_ssh_files"]), (0, 1))
            (ssh / "broken.pub").write_text("ssh-ed25519 AAAA\n")
            self.assertEqual(MODULE.inventory(root, host)["errors"], 1)
            (ssh / "broken.pub").unlink()
            (ssh / "link.pub").symlink_to(path)
            self.assertEqual(MODULE.inventory(root, host)["status"], "INCOMPLETE")

    def test_empty_is_not_compliant(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(MODULE.inventory(root, root)["status"], "INCOMPLETE")
