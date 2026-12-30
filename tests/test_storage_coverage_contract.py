"""Pure W17 block graph and proc metadata fixtures; no real disks or mounts."""

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

SPEC = importlib.util.spec_from_file_location(
    "coverage",
    Path(__file__).resolve().parents[1] / "scripts/audit_storage_coverage.py",
)
mod = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(mod)

HEADER = "Filename Type Size Used Priority\n"


def node(dev, kind, fs=None, mounts=None, children=None):
    value = {"maj:min": dev, "type": kind, "fstype": fs, "mountpoints": mounts}
    if children is not None:
        value["children"] = children
    return value


def fixture():
    encrypted = node(
        "8:0",
        "disk",
        children=[
            node(
                "8:1",
                "part",
                "crypto_LUKS",
                children=[
                    node("253:0", "crypt", "ext4", ["/"]),
                    node("253:1", "crypt", "swap", ["[SWAP]"]),
                ],
            )
        ],
    )
    plain = node(
        "9:0",
        "disk",
        children=[
            node("9:1", "part", "ext4", ["/data"]),
        ],
    )
    raw = json.dumps({"blockdevices": [encrypted, plain]})
    mounts = (
        "1 0 253:0 / / rw - ext4 /dev/PRIVATE-ROOT rw\n"
        "2 1 9:1 / /data rw - ext4 /dev/PRIVATE-DATA rw\n"
        "3 1 0:44 / /workspace rw - nfs PRIVATE-NAS:/private rw\n"
    )
    swaps = HEADER + "/dev/PRIVATE-SWAP partition 10 0 -2\n"
    return raw, mounts, swaps


class StorageCoverageContracts(unittest.TestCase):
    def test_mount_swap_resume_join_and_no_private_values(self):
        raw, mounts, swaps = fixture()
        result = mod.project(raw, mounts, swaps, "freeze mem disk\n", "253:1\n")
        self.assertEqual(result["mounts"]["root"]["state"], mod.LUKS)
        self.assertEqual(
            result["mounts"]["home"],
            {
                "scope": "covering_mount",
                "state": mod.LUKS,
            },
        )
        self.assertEqual(result["mounts"]["data"]["state"], mod.PLAIN)
        self.assertEqual(result["mounts"]["workspace"]["state"], mod.UNKNOWN)
        self.assertEqual(result["swap"], mod.LUKS)
        self.assertEqual(result["hibernation"]["resume_storage"], mod.LUKS)
        self.assertEqual(result["hibernation"]["runtime_acceptance"], "NOT_RUN")
        serialized = json.dumps(result)
        for marker in ("PRIVATE", "253:1", "9:1", "/dev/", "/data", "/workspace"):
            self.assertNotIn(marker, serialized)

    def test_missing_and_malformed_evidence_stays_unknown(self):
        for blocks in ("", "{}", '{"blockdevices":[{}]}', "[]"):
            result = mod.project(blocks, "", "", "", "")
            self.assertTrue(
                all(v["state"] == mod.UNKNOWN for v in result["mounts"].values())
            )
            self.assertEqual(result["swap"], mod.UNKNOWN)
            self.assertEqual(result["hibernation"]["capability"], mod.UNKNOWN)
        raw, mounts, swaps = fixture()
        self.assertEqual(
            mod.project(raw, mounts.rstrip("\n"), swaps, "", "")["mounts"]["root"][
                "state"
            ],
            mod.UNKNOWN,
        )

    def test_multipath_conflict_does_not_claim_encryption(self):
        raw, mounts, swaps = fixture()
        devices = json.loads(raw)["blockdevices"]
        devices.append(
            node("9:2", "disk", children=[node("253:0", "crypt", "ext4", ["/"])])
        )
        result = mod.project(
            json.dumps({"blockdevices": devices}), mounts, swaps, "", ""
        )
        self.assertEqual(result["mounts"]["root"]["state"], mod.MIXED)

    def test_dm_crypt_without_luks_is_not_luks(self):
        raw, mounts, swaps = fixture()
        devices = json.loads(raw)["blockdevices"]
        devices[0]["children"][0]["fstype"] = None
        result = mod.project(
            json.dumps({"blockdevices": devices}), mounts, swaps, "", ""
        )
        self.assertEqual(result["mounts"]["root"]["state"], mod.CRYPT)

    def test_swapfile_multiple_devices_and_contradictions(self):
        raw, mounts, swaps = fixture()
        swaps += "/data/private-swap file 20 0 -3\n"
        self.assertEqual(mod.project(raw, mounts, swaps, "", "")["swap"], mod.MIXED)
        self.assertEqual(mod.project(raw, mounts, HEADER, "", "")["swap"], mod.UNKNOWN)
        self.assertEqual(
            mod.project("", "", HEADER, "mem\n", "0:0\n")["swap"], "none_active"
        )
        self.assertEqual(
            mod.project(raw, mounts, swaps + "malformed\n", "", "")["swap"], mod.UNKNOWN
        )

    def test_overmounted_or_multidevice_filesystem_is_unknown(self):
        raw, mounts, swaps = fixture()
        stacked = mounts + "4 1 9:1 / / rw - ext4 /dev/PRIVATE rw\n"
        self.assertEqual(
            mod.project(raw, stacked, swaps, "", "")["mounts"]["root"]["state"],
            mod.UNKNOWN,
        )
        multidevice = mounts.replace(
            " - ext4 /dev/PRIVATE-ROOT", " - btrfs /dev/PRIVATE-ROOT"
        )
        self.assertEqual(
            mod.project(raw, multidevice, swaps, "", "")["mounts"]["root"]["state"],
            mod.UNKNOWN,
        )

    def test_bounded_metadata_never_uses_truncated_or_non_utf8(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "fixture"
            path.write_bytes(b"abcde")
            self.assertEqual(mod.read_text(path, 4), "")
            self.assertEqual(mod.read_text(path, 5), "abcde")
            path.write_bytes(b"\xff")
            self.assertEqual(mod.read_text(path, 5), "")
            self.assertEqual(mod.read_text(path / "missing", 5), "")


if __name__ == "__main__":
    unittest.main()
