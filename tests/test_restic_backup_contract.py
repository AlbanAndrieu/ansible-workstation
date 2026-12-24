"""Offline guardrails for the opt-in Restic backup playbook and units."""

from pathlib import Path
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
UNITS = ROOT / "files/restic"


def play():
    return yaml.safe_load((ROOT / "playbooks/restic-backup.yml").read_text())[0]


class ResticBackupContract(unittest.TestCase):
    def test_check_only_by_default(self):
        p = play()
        self.assertIs(p["become"], False)
        self.assertIs(p["vars"]["restic_apply"], False)
        self.assertIs(p["vars"]["restic_apply_approved"], False)
        for task in p["tasks"]:
            if task.get("become"):
                self.assertIn(
                    task["when"],
                    ("restic_write", "restic_offsite_write"),
                    task["name"],
                )

    def test_existing_repository_never_gets_a_new_password(self):
        # A reinstall keeps the repository on TrueNAS but loses the TPM credential.
        names = [t["name"] for t in play()["tasks"]]
        guard = names.index("Refuse a new password for an existing repository")
        self.assertLess(
            guard,
            names.index("Generate the repository password once, TPM-encrypted"),
        )
        task = play()["tasks"][guard]
        self.assertIn(
            'select(.name == "restic workstation")',
            task["ansible.builtin.assert"]["fail_msg"],
        )

    def test_password_never_in_git_or_unit(self):
        for path in UNITS.iterdir():
            text = path.read_text()
            self.assertNotIn("RESTIC_PASSWORD=", text, path)
        backup = (UNITS / "restic-backup.service.j2").read_text()
        self.assertIn("LoadCredentialEncrypted=restic.password:", backup)

    def test_backup_runs_unprivileged_and_is_monitored(self):
        backup = (UNITS / "restic-backup.service.j2").read_text()
        self.assertIn("User={{ restic_user }}", backup)
        self.assertIn("AmbientCapabilities=CAP_DAC_READ_SEARCH", backup)
        self.assertIn("OnFailure=restic-notify@%n.service", backup)
        self.assertTrue(backup.rstrip().endswith("/last-success"))
        timer = (UNITS / "restic-backup.timer").read_text()
        self.assertIn("Persistent=true", timer)
        self.assertIn("%S/restic/last-success.prom", backup)
        zabbix = (UNITS / "zabbix-restic.conf").read_text()
        self.assertIn("UserParameter=restic.last_success_age,", zabbix)

    def test_node_exporter_exposes_host_metrics_to_truenas_only(self):
        args = (UNITS / "prometheus-node-exporter.default").read_text()
        # Host metrics (CPU, memory, filesystems, ZFS, systemd) feed TrueNAS
        # Prometheus and the OpenClaw heartbeat; ufw keeps them TrueNAS-only.
        self.assertNotIn("--collector.disable-defaults", args)
        self.assertIn("--collector.systemd", args)
        self.assertIn("--collector.textfile ", args)
        self.assertIn("--collector.textfile.directory=/var/lib/restic", args)
        # apt, docker-health, nvme and smartmon textfile collectors write here.
        self.assertIn(
            "--collector.textfile.directory=/var/lib/prometheus/node-exporter",
            args,
        )
        self.assertIn("--web.listen-address=172.17.0.57:9100", args)
        harden = yaml.safe_load((ROOT / "playbooks/harden-network.yml").read_text())
        rule = next(r for r in harden[0]["vars"]["harden_rules"] if r["port"] == "9100")
        self.assertEqual(rule["from"], "{{ harden_truenas }}")

    def test_node_exporter_keeps_the_stabilization_flags(self):
        args = (UNITS / "prometheus-node-exporter.default").read_text()
        stabilize = yaml.safe_load(
            (ROOT / "playbooks/stabilize-workstation.yml").read_text(),
        )
        for flag in stabilize[0]["vars"]["stabilize_node_exporter_flags"]:
            with self.subTest(flag=flag):
                self.assertIn(f"{flag} ", args.replace('"', " "))

    def test_restore_test_stays_in_a_private_tmp(self):
        unit = (UNITS / "restic-restore-test.service.j2").read_text()
        dests = [t["dest"] for t in play()["vars"]["restic_templates"]]
        self.assertIn("/etc/systemd/system/restic-restore-test.service", dests)
        self.assertIn("PrivateTmp=yes", unit)
        self.assertIn("ProtectSystem=strict", unit)
        self.assertIn("--target /tmp/restore", unit)
        self.assertIn("ExecStart=/usr/bin/diff -r", unit)
        self.assertNotIn("AmbientCapabilities=CAP_DAC_OVERRIDE", unit)

    def test_offsite_copy_is_off_until_a_repository_is_set(self):
        p = play()
        self.assertEqual(p["vars"]["restic_offsite_repository"], "")
        self.assertIn("restic_write", p["vars"]["restic_offsite_write"])
        offsite = [t for t in p["tasks"] if "off-site copy" in t["name"]]
        self.assertGreaterEqual(len(offsite), 4)
        for task in offsite:
            self.assertEqual(task["when"], "restic_offsite_write", task["name"])
        dests = [t["dest"] for t in p["vars"]["restic_templates"]]
        self.assertFalse([d for d in dests if "offsite" in d])

    def test_offsite_copy_is_independent_and_never_deletes(self):
        unit = (UNITS / "restic-offsite.service.j2").read_text()
        for name in ("restic.password", "restic-offsite.password", "restic-offsite.s3"):
            self.assertIn(f"LoadCredentialEncrypted={name}:", unit)
        self.assertNotIn("AWS_SECRET_ACCESS_KEY", unit)
        self.assertIn("RESTIC_PASSWORD_FILE=%d/restic-offsite.password", unit)
        commands = [ln for ln in unit.splitlines() if ln.startswith("ExecStart")]
        self.assertFalse([c for c in commands if "forget" in c or "prune" in c])
        self.assertIn("--copy-chunker-params", unit)
        # The stamp comes last: no freshness without a readable remote copy.
        self.assertIn("--verify", commands[-2])
        self.assertIn("offsite-last-success.prom", commands[-1])

    def test_init_never_overwrites_a_repository(self):
        init = (UNITS / "restic-init.service.j2").read_text()
        self.assertIn("ConditionPathExists=!{{ restic_repository }}/config", init)

    def test_home_scope_keeps_local_secrets_and_skips_redownloaded_bundles(self):
        include = (UNITS / "include.txt.j2").read_text().splitlines()
        exclude = (UNITS / "exclude.txt.j2").read_text().splitlines()
        for path in (".password-store", "keys", "keyrings-backup", ".ssh", ".gnupg"):
            self.assertIn(f"{{{{ restic_home }}}}/{path}", include)
        for path in (
            ".config/Claude/vm_bundles",
            ".config/google-chrome/OptGuideOnDeviceModel",
        ):
            self.assertIn(f"{{{{ restic_home }}}}/{path}", exclude)

    def test_maven_settings_come_from_the_real_directory(self):
        include = (UNITS / "include.txt.j2").read_text().splitlines()
        self.assertIn("{{ restic_maven_dir }}/settings.xml", include)
        self.assertIn("{{ restic_maven_dir }}/settings-security.xml", include)
        p = play()
        self.assertFalse(
            p["vars"]["restic_maven_dir"].startswith(p["vars"]["restic_home"]),
        )


if __name__ == "__main__":
    unittest.main()
