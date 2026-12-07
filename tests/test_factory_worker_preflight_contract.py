"""Tests hermétiques W16, sans lecture du matériel du runner."""

import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "factory_worker", ROOT / "scripts/audit-factory-worker.py"
)
worker = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(worker)


class FactoryWorkerPreflight(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pci = self.root / "sys/bus/pci/devices"
        self.pci.mkdir(parents=True)
        self.groups = self.root / "sys/kernel/iommu_groups"
        self.groups.mkdir(parents=True)

    def gpu(self, addr, boot="0", driver="nvidia", group=None, members=()):
        dev = self.pci / addr
        dev.mkdir()
        for attr, value in (
            ("class", "0x030000"),
            ("vendor", "0x10de"),
            ("device", "0x1f08"),
            ("boot_vga", boot),
        ):
            (dev / attr).write_text(value)
        if driver:
            target = self.root / "drivers" / driver
            target.mkdir(parents=True, exist_ok=True)
            (dev / "driver").symlink_to(target)
        if group is not None:
            target = self.groups / str(group)
            (target / "devices").mkdir(parents=True, exist_ok=True)
            for member in members:
                (target / "devices" / member).touch()
            (dev / "iommu_group").symlink_to(target)
        return dev

    def test_single_display_gpu_refuses_automatic_decision(self):
        self.gpu("0000:01:00.0", "1")
        report = worker.audit(self.root)
        self.assertIn("SINGLE_GPU_HOST_DISPLAY_RISK", report["gpus"][0]["constraints"])
        self.assertIn("BOOT_VGA_OR_UNKNOWN", report["gpus"][0]["constraints"])
        self.assertIn("IOMMU_NOT_ESTABLISHED", report["gpus"][0]["constraints"])
        self.assertEqual(report["gpu_passthrough"], "NOT_RUN")
        self.assertEqual(report["decision"], "OWNER_REVIEW_REQUIRED")

    def test_foreign_pci_slot_is_not_isolated(self):
        self.gpu("0000:01:00.0", group=4, members=("0000:01:00.0", "0000:02:00.0"))
        self.assertIn(
            "IOMMU_GROUP_SHARED", worker.audit(self.root)["gpus"][0]["constraints"]
        )

    def test_multifunction_slot_is_not_approval(self):
        self.gpu(
            "0000:01:00.0",
            driver="vfio-pci",
            group=4,
            members=("0000:01:00.0", "0000:01:00.1"),
        )
        self.gpu("0000:02:00.0", "1")
        report = worker.audit(self.root)
        self.assertEqual(report["gpus"][0]["constraints"], [])
        self.assertEqual(report["decision"], "OWNER_REVIEW_REQUIRED")
        self.assertEqual(report["host_ollama_usage"], "NOT_RUN")

    def test_missing_group_content_unknown(self):
        self.gpu("0000:01:00.0", group=3, members=("0000:01:00.1",))
        self.assertIn(
            "IOMMU_NOT_ESTABLISHED", worker.audit(self.root)["gpus"][0]["constraints"]
        )

    def test_missing_hardware_not_pass(self):
        report = worker.audit(self.root)
        self.assertEqual(report["gpus"], [])
        self.assertEqual(
            report["capacity"], {"online_cpus": None, "mem_available_mib": None}
        )
        self.assertEqual(report["decision"], "OWNER_REVIEW_REQUIRED")

    def test_capacity_from_fixture_not_host(self):
        (self.root / "proc").mkdir()
        (self.root / "proc/meminfo").write_text("MemAvailable: 8192000 kB\n")
        for idx, online in ((0, None), (1, "1"), (2, "0")):
            cpu = self.root / f"sys/devices/system/cpu/cpu{idx}"
            cpu.mkdir(parents=True)
            if online is not None:
                (cpu / "online").write_text(online)
        self.assertEqual(
            worker.capacity(self.root), {"online_cpus": 2, "mem_available_mib": 8000}
        )

    def test_offline_never_reads_sysfs(self):
        with (
            patch.dict("os.environ", {"AGENT_EXECUTION_MODE": "offline"}),
            patch.object(worker, "audit") as audit,
        ):
            self.assertEqual(worker.main(), 2)
            audit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
