"""Offline contract for the Wazuh agent: opt-in, pinned to the manager, held."""

from __future__ import annotations

from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]


class WazuhAgentContractTests(unittest.TestCase):
    def setUp(self):
        self.defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
        tasks = yaml.safe_load((ROOT / "tasks/security_wazuh_agent.yml").read_text())
        self.tasks = {t["name"].split(" | ", 1)[1]: t for t in tasks}

    def test_agent_is_opt_in(self):
        self.assertIs(self.defaults["workstation_wazuh_agent_enabled"], False)
        security = yaml.safe_load((ROOT / "tasks/security.yml").read_text())
        task = next(
            t
            for t in security
            if t.get("ansible.builtin.import_tasks") == "security_wazuh_agent.yml"
        )
        self.assertEqual(task["when"], "workstation_wazuh_agent_enabled | bool")

    def test_agent_is_pinned_and_held(self):
        version = self.defaults["workstation_wazuh_agent_version"]
        self.assertRegex(version, r"^4\.14\.7-1$")
        apt = self.tasks["Install the Wazuh agent pinned to the manager version"]
        self.assertEqual(
            apt["ansible.builtin.apt"]["name"],
            "wazuh-agent={{ workstation_wazuh_agent_version }}",
        )
        hold = self.tasks["Hold the Wazuh agent version"]
        hold = hold["ansible.builtin.dpkg_selections"]
        self.assertEqual(hold, {"name": "wazuh-agent", "selection": "hold"})

    def test_repository_is_signed(self):
        repo = self.tasks["Add the Wazuh 4.x APT repository"]
        repo = repo["ansible.builtin.deb822_repository"]
        self.assertEqual(repo["uris"], "https://packages.wazuh.com/4.x/apt/")
        self.assertEqual(
            repo["signed_by"],
            "https://packages.wazuh.com/key/GPG-KEY-WAZUH",
        )

    def test_manager_address_change_restarts_the_agent(self):
        self.assertEqual(self.defaults["workstation_wazuh_manager"], "172.17.0.24")
        service = self.tasks["Enable the Wazuh agent"]
        service = service["ansible.builtin.systemd_service"]
        self.assertIn("workstation_wazuh_conf is changed", service["state"])


if __name__ == "__main__":
    unittest.main()
