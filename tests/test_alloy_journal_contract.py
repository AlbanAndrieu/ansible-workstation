"""Offline contract for the opt-in Alloy journal shipping to Loki on TrueNAS."""

from __future__ import annotations

from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class AlloyJournalContractTests(unittest.TestCase):
    def setUp(self):
        self.defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
        self.tasks = yaml.safe_load((ROOT / "tasks/monitoring_alloy.yml").read_text())
        self.template = (ROOT / "templates/alloy-journal.alloy.j2").read_text()

    def test_alloy_is_opt_in_and_pushes_to_truenas_loki(self):
        self.assertIs(self.defaults["workstation_alloy_enabled"], False)
        self.assertEqual(
            self.defaults["workstation_alloy_loki_url"],
            "http://172.17.0.24:3100/loki/api/v1/push",
        )
        monitoring = yaml.safe_load((ROOT / "tasks/monitoring.yml").read_text())
        [load] = [
            t
            for t in monitoring
            if t.get("ansible.builtin.import_tasks") == "monitoring_alloy.yml"
        ]
        self.assertEqual(load["when"], "workstation_alloy_enabled | bool")

    def test_config_is_validated_and_not_world_readable(self):
        [conf] = [t for t in self.tasks if "ansible.builtin.template" in t]
        template = conf["ansible.builtin.template"]
        self.assertEqual(template["dest"], "/etc/alloy/config.alloy")
        self.assertEqual(template["mode"], "0640")
        self.assertIn("alloy fmt", template["validate"])

    def test_journal_only_without_docker_socket(self):
        self.assertIn('loki.source.journal "workstation"', self.template)
        self.assertIn("{{ workstation_alloy_loki_url }}", self.template)
        # Docker socket access would make the alloy user root-equivalent.
        self.assertNotIn("docker", self.template)
        groups = [
            t["ansible.builtin.user"]["groups"]
            for t in self.tasks
            if "ansible.builtin.user" in t
        ]
        self.assertEqual(groups, [["systemd-journal", "adm"]])


if __name__ == "__main__":
    unittest.main()
