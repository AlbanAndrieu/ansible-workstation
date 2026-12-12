"""Private temporary files only; no host or network probes."""

import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "audit_file",
    ROOT / "scripts/audit_file.py",
)
READER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(READER)


class BoundedFileTests(unittest.TestCase):
    def test_bounded_file_contract(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "fixture"
            path.write_bytes(b"fixture")
            path.chmod(0o600)
            self.assertEqual(
                READER.read_bounded(path, max_bytes=7, private=True),
                b"fixture",
            )
            with self.assertRaises(ValueError):
                READER.read_bounded(path, max_bytes=6)
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                READER.read_bounded(path, max_bytes=7, private=True)
            self.assertEqual(READER.read_bounded(path, max_bytes=7), b"fixture")
            link = path.with_name("link")
            link.symlink_to(path)
            fifo = path.with_name("fifo")
            os.mkfifo(fifo)
            for invalid in (link, fifo, path.parent):
                with self.subTest(path=invalid.name), self.assertRaises(ValueError):
                    READER.read_bounded(invalid, max_bytes=7)
            path.write_bytes(b"")
            self.assertEqual(READER.read_bounded(path, max_bytes=7), b"")


@unittest.skipUnless(shutil.which("/usr/bin/jq"), "jq not installed: NOT_RUN")
class EvidenceCommandTests(unittest.TestCase):
    def test_private_summary_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "eve.json"
            path.write_text(
                json.dumps(
                    {
                        "event_type": "alert",
                        "alert": {"gid": 1, "rev": 1, "signature_id": 9900401},
                        "payload": "PRIVATE",
                    },
                ),
            )
            path.chmod(0o600)

            def run():
                return subprocess.run(
                    [
                        sys.executable,
                        "-I",
                        str(ROOT / "scripts/summarize-deception-eve.py"),
                        "--source",
                        str(path),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=20,
                )

            result = run()
            self.assertEqual(result.returncode, 0)
            self.assertEqual(json.loads(result.stdout)["uriAlerts"], 1)
            self.assertNotIn("PRIVATE", result.stdout)
            path.chmod(0o644)
            result = run()
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")
            path.chmod(0o600)
            for invalid in (b'{"PRIVATE":', b"{\xff", b"x" * (10 * 1024 * 1024 + 1)):
                path.write_bytes(invalid)
                result = run()
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("PRIVATE", result.stderr)


if __name__ == "__main__":
    unittest.main()
