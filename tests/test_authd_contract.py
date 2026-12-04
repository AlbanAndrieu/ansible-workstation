"""Offline contract for authd + Entra ID: opt-in, rescue account, PAM/NSS backup."""

from __future__ import annotations

from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks/security_authd.yml"


class AuthdContractTests(unittest.TestCase):
    def setUp(self):
        self.defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
        tasks = yaml.safe_load(TASKS.read_text())
        self.names = [t["name"].split(" | ", 1)[1] for t in tasks]
        self.tasks = dict(zip(self.names, tasks))

    def test_authd_is_opt_in(self):
        self.assertIs(self.defaults["workstation_authd_enabled"], False)
        security = yaml.safe_load((ROOT / "tasks/security.yml").read_text())
        task = next(
            t
            for t in security
            if t.get("ansible.builtin.import_tasks") == "security_authd.yml"
        )
        self.assertEqual(task["when"], "workstation_authd_enabled | bool")
        self.assertIn("authd", task["tags"])

    def test_repository_holds_no_identifier_or_secret(self):
        self.assertEqual(self.defaults["workstation_authd_tenant_id"], "")
        self.assertEqual(self.defaults["workstation_authd_client_id"], "")
        self.assertEqual(self.defaults["workstation_authd_allowed_users"], [])
        # latest/stable of authd-msentraid is empty; only 0.x/stable is published.
        self.assertEqual(self.defaults["workstation_authd_snap_channel"], "0.x/stable")
        self.assertNotIn("client_secret", TASKS.read_text())

    def test_rescue_account_and_backup_precede_pam_changes(self):
        install = self.names.index("Install authd")
        for guard in (
            "Validate authd Entra ID settings",
            "Require a usable local rescue account",
            "Back up PAM and NSS before authd",
        ):
            self.assertLess(self.names.index(guard), install, guard)
        backup = self.tasks["Back up PAM and NSS before authd"][
            "ansible.builtin.command"
        ]
        self.assertIn("pam.d nsswitch.conf", backup["cmd"])
        # Written once: a rerun must not replace the pre-authd snapshot.
        self.assertEqual(backup["creates"], "{{ workstation_authd_backup }}")
        rescue = self.tasks["Require a usable local rescue account"]
        self.assertIn("== 'P'", " ".join(rescue["ansible.builtin.assert"]["that"]))

    def test_broker_owner_is_never_implicit(self):
        conf = self.tasks["Configure the Entra ID broker"]
        values = {i["option"]: i["value"] for i in conf["loop"]}
        self.assertEqual(
            values["issuer"],
            "https://login.microsoftonline.com/{{ workstation_authd_tenant_id }}/v2.0",
        )
        self.assertEqual(
            values["allowed_users"],
            "{{ workstation_authd_allowed_users | join(',') }}",
        )
        self.assertEqual(conf["community.general.ini_file"]["mode"], "0600")


if __name__ == "__main__":
    unittest.main()
