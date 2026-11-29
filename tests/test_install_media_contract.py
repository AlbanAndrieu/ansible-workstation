"""Offline contract for the install key: no secret, no unattended disk."""

from __future__ import annotations

from pathlib import Path
import unittest

import jinja2
import yaml

ROOT = Path(__file__).resolve().parents[1]


class InstallMediaContractTests(unittest.TestCase):
    def setUp(self):
        playbook = (ROOT / "playbooks/install-media.yml").read_text()
        self.play = yaml.safe_load(playbook)[0]
        self.tasks = {t["name"]: t for t in self.play["tasks"]}
        template = (ROOT / "templates/autoinstall-user-data.yaml.j2").read_text()
        rendered = jinja2.Template(template, undefined=jinja2.StrictUndefined).render(
            install_media_release="26.04.1",
            install_media_repo=self.play["vars"]["install_media_repo"],
        )
        self.user_data = yaml.safe_load(rendered)["autoinstall"]

    def test_identity_and_storage_stay_interactive(self):
        # /home, /workspace and /data live on other disks: never pick one unattended.
        self.assertEqual(self.user_data["version"], 1)
        sections = set(self.user_data["interactive-sections"])
        self.assertEqual(sections, {"identity", "storage"})
        self.assertNotIn("identity", self.user_data)
        self.assertNotIn("storage", self.user_data)

    def test_key_carries_no_secret(self):
        text = yaml.safe_dump(self.user_data).lower()
        for word in ("password", "ssh_authorized", "token", "passphrase"):
            self.assertNotIn(word, text)
        self.assertTrue(
            self.play["vars"]["install_media_repo"].startswith("https://github.com/"),
        )

    def test_iso_is_verified_before_anything_else(self):
        names = [t["name"] for t in self.play["tasks"]]
        self.assertLess(
            names.index("Verify the Ubuntu signature of SHA256SUMS"),
            names.index("Write the install key"),
        )
        verify = self.tasks["Verify the Ubuntu signature of SHA256SUMS"]
        self.assertIn("gpgv", verify["ansible.builtin.command"]["cmd"])

    def test_write_needs_two_approvals_and_a_usb_by_id_disk(self):
        self.assertIs(self.play["vars"]["install_media_apply"], False)
        self.assertIs(self.play["vars"]["install_media_apply_approved"], False)
        write = self.tasks["Write the install key"]
        self.assertEqual(write["when"], "install_media_write")
        checks = self.tasks["Check the target device"]["block"]
        usb = checks[0]["ansible.builtin.assert"]["that"]
        by_id = "install_media_device is match('^/dev/disk/by-id/usb-[^/]+$')"
        self.assertIn(by_id, usb)
        size = checks[3]["ansible.builtin.assert"]["that"]
        self.assertIn("install_media_lsblk.stdout.split()[0] == '1'", size)  # removable
        self.assertEqual(self.play["vars"]["install_media_max_bytes"], 128 * 1024**3)


if __name__ == "__main__":
    unittest.main()
