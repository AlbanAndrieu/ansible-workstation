"""Tests hermétiques H13 : ni scanner, ni bubblewrap, ni réseau."""

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location(
    "source_audit",
    Path(__file__).resolve().parents[1] / "scripts/source-audit.py",
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)


class SourceAudit(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.compose = self.root / "compose"
        security = self.compose / "config/security"
        security.mkdir(parents=True)
        self.scanner = self.root / "opengrep"
        self.scanner.write_text("scanner")
        self.rules = security / "rules.yml"
        self.rules.write_text("rules: []")
        pins = {
            "scanner": {"sha256": hashlib.sha256(b"scanner").hexdigest()},
            "rules": {
                "path": "config/security/rules.yml",
                "sha256": hashlib.sha256(b"rules: []").hexdigest(),
            },
        }
        (security / "opengrep-pins.json").write_text(json.dumps(pins))

    def test_unpinned_inputs_are_refused(self):
        rules, _ = mod.verified_inputs(self.compose, self.scanner)
        self.assertEqual(rules, self.rules)
        for target in (self.scanner, self.rules):
            original = target.read_text()
            target.write_text("tampered")
            with self.subTest(target=target.name), self.assertRaises(mod.Refused):
                mod.verified_inputs(self.compose, self.scanner)
            target.write_text(original)

    def test_sandbox_mounts_nothing_but_the_declared_inputs(self):
        command = mod.sandbox(self.root / "work", [self.scanner])
        self.assertIn("--unshare-all", command)
        self.assertNotIn("--share-net", command)
        self.assertIn("--clearenv", command)
        writable = [command[i + 1] for i, w in enumerate(command) if w == "--bind"]
        self.assertEqual(writable, [str(self.root / "work")])
        readonly = [command[i + 1] for i, w in enumerate(command) if w == "--ro-bind"]
        self.assertEqual(readonly, ["/usr", str(self.scanner)])

    def audit(self):
        args = argparse.Namespace(
            compose=self.compose,
            scanner=self.scanner,
            schema=self.root / "schema.json",
        )
        return mod.Audit(args, self.root)

    def corpus(self, absent_closes=False, partial_receipt=False):
        """Rejoue le corpus avec un CLI simulé, éventuellement fautif."""
        audit = self.audit()
        states = {"moved": "unchanged", "fixed": "absent", "regression": "new"}

        def scan(_root, name, _project, **override):
            if "rules_sha" in override:
                return 1, {}
            if name == "interrupted":
                folder = self.root / name
                folder.mkdir()
                (folder / "opengrep.sarif").touch()
                if partial_receipt:
                    (folder / "sast-receipt.json").touch()
                return 1, {}
            return 0, {"findings": 0 if name == "fixed" else 1}

        def baseline(_before, after):
            if after == "interrupted":
                return 1, {}
            counts = dict.fromkeys(("new", "unchanged", "updated", "absent"), 0)
            counts[states[after]] = 1
            return 0, {**counts, "closure_authorized": absent_closes}

        with (
            patch.object(audit, "closed", return_value=True),
            patch.object(audit, "scan", side_effect=scan),
            patch.object(audit, "baseline", side_effect=baseline),
            patch.object(mod, "git"),
        ):
            return mod.corpus(audit)

    def test_corpus_passes_only_when_the_contract_holds(self):
        self.assertEqual(self.corpus()["overall"], "PASS")

    def test_absence_that_closes_a_finding_fails(self):
        report = self.corpus(absent_closes=True)
        self.assertEqual(report["overall"], "FAIL")
        self.assertFalse(report["checks"]["moved->fixed=absent"])

    def test_interrupted_scan_with_a_receipt_fails(self):
        report = self.corpus(partial_receipt=True)
        self.assertFalse(report["checks"]["interrupted_has_no_receipt"])


if __name__ == "__main__":
    unittest.main()
