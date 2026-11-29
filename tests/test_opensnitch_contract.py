"""Offline contract for the W04 OpenSnitch install: opt-in, log-only, to syslog."""

from __future__ import annotations

from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
# Keys of the default-config.json shipped by Ubuntu opensnitch 1.6.9: a key the role
# drops would silently fall back to a daemon default.
PACKAGE_KEYS = {
    "Server",
    "DefaultAction",
    "DefaultDuration",
    "InterceptUnknown",
    "ProcMonitorMethod",
    "LogLevel",
    "LogUTC",
    "LogMicro",
    "Firewall",
    "Rules",
    "Stats",
    "Internal",
}


class OpenSnitchContractTests(unittest.TestCase):
    def setUp(self):
        self.defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
        self.config = self.defaults["workstation_opensnitch_config"]

    def test_opensnitch_is_opt_in_without_gui(self):
        self.assertIs(self.defaults["workstation_opensnitch_enabled"], False)
        self.assertIs(self.defaults["workstation_opensnitch_ui"], False)
        network = yaml.safe_load((ROOT / "tasks/network.yml").read_text())
        task = next(
            t
            for t in network
            if t.get("ansible.builtin.import_tasks") == "network_opensnitch.yml"
        )
        self.assertEqual(task["when"], "workstation_opensnitch_enabled | bool")

    def test_config_never_blocks_and_keeps_every_package_key(self):
        self.assertEqual(self.config["DefaultAction"], "allow")
        self.assertIs(self.config["InterceptUnknown"], False)
        self.assertEqual(self.config["ProcMonitorMethod"], "ebpf")
        self.assertLessEqual(PACKAGE_KEYS, set(self.config))

    def test_connection_events_go_to_local_syslog(self):
        loggers = self.config["Server"]["Loggers"]
        self.assertEqual(
            loggers,
            [
                {
                    "Name": "syslog",
                    "Server": "",
                    "Protocol": "",
                    "Format": "rfc5424",
                    "Tag": "opensnitchd",
                    "Workers": 2,
                },
            ],
        )

    def test_config_change_restarts_the_daemon(self):
        tasks = yaml.safe_load((ROOT / "tasks/network_opensnitch.yml").read_text())
        packages = tasks[0]["ansible.builtin.apt"]["name"]
        self.assertEqual(packages, ["opensnitch", "opensnitch-ebpf-modules"])
        service = tasks[-1]["ansible.builtin.systemd_service"]
        self.assertEqual(service["name"], "opensnitch.service")
        self.assertIn("workstation_opensnitch_conf is changed", service["state"])


if __name__ == "__main__":
    unittest.main()
