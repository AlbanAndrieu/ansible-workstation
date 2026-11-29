"""Offline tests for the W04 traffic mirror (dry run only, nothing touches the host)."""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "files/nabla-traffic-mirror.sh"


def dry_run(action: str, **env: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["bash", str(SCRIPT), action],
        env={**os.environ, "NABLA_MIRROR_DRY_RUN": "1", **env},
        capture_output=True,
        text=True,
        check=False,
    )


class TrafficMirrorScriptTests(unittest.TestCase):
    def test_truenas_is_excluded_before_mirroring_in_both_directions(self):
        lines = dry_run("up").stdout.splitlines()
        for direction in ("ingress", "egress"):
            prefix = f"tc filter add dev eno1 {direction} prio "
            rules = [r.removeprefix(prefix) for r in lines if r.startswith(prefix)]
            self.assertEqual(
                rules,
                [
                    "4901 protocol ip flower dst_ip 172.17.0.24 action pass",
                    "4902 protocol ip flower src_ip 172.17.0.24 action pass",
                    "4903 protocol all matchall"
                    " action mirred egress mirror dev nabmirror0",
                ],
            )

    def test_vxlan_targets_the_collector_and_only_copies_are_shaped(self):
        out = dry_run("up").stdout
        self.assertIn(
            "ip link add nabmirror0 type vxlan id 4242 remote 172.17.0.24 dstport 4789"
            " dev eno1 nolearning",
            out,
        )
        self.assertIn("tc qdisc replace dev nabmirror0 root tbf rate 200mbit", out)
        self.assertNotIn("qdisc replace dev eno1", out)
        self.assertNotIn("police", out)

    def test_down_removes_only_its_own_filters_and_device(self):
        out = dry_run("down").stdout.splitlines()
        self.assertEqual(len(out), 7)
        self.assertTrue(all(" prio 490" in line for line in out[:6]))
        self.assertEqual(out[6], "ip link del nabmirror0")

    def test_invalid_settings_are_rejected(self):
        for env in (
            {"NABLA_MIRROR_IFACE": "eno1;reboot"},
            {"NABLA_MIRROR_COLLECTOR": "truenas"},
            {"NABLA_MIRROR_VNI": "0"},
            {"NABLA_MIRROR_VNI": "16777216"},
            {"NABLA_MIRROR_RATE": "fast"},
        ):
            with self.subTest(env=env):
                result = dry_run("up", **env)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
        self.assertEqual(dry_run("start").returncode, 2)


class TrafficMirrorWiringTests(unittest.TestCase):
    def test_mirror_is_opt_in(self):
        defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
        self.assertIs(defaults["workstation_traffic_mirror_enabled"], False)
        network = yaml.safe_load((ROOT / "tasks/network.yml").read_text())
        task = next(
            t
            for t in network
            if t.get("ansible.builtin.import_tasks") == "network_traffic_mirror.yml"
        )
        self.assertEqual(task["when"], "workstation_traffic_mirror_enabled | bool")

    def test_unit_stops_by_removing_the_mirror(self):
        tasks = yaml.safe_load((ROOT / "tasks/network_traffic_mirror.yml").read_text())
        unit = next(t for t in tasks if "content" in t.get("ansible.builtin.copy", {}))
        content = unit["ansible.builtin.copy"]["content"]
        self.assertIn("ExecStart=/usr/local/sbin/nabla-traffic-mirror up", content)
        self.assertIn("ExecStop=/usr/local/sbin/nabla-traffic-mirror down", content)


if __name__ == "__main__":
    unittest.main()
