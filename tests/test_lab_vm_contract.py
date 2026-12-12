"""Offline contract for the H04 HP-02/HP-10 isolated lab VMs (tasks/lab_vm.yml)."""

from __future__ import annotations

import fcntl
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

# The XML parsed here is the repository's own rendered templates, never external input.
import xml.etree.ElementTree as ET  # nosec B405

import jinja2
import yaml

ROOT = Path(__file__).resolve().parents[1]
TASKS = ROOT / "tasks/lab_vm.yml"
LIFECYCLE = ROOT / "files/nabla-lab.sh"
NEGATIVE = ROOT / "files/lab-hp02-negative-test.sh"
FORBIDDEN_GUEST = (
    "filesystem",
    "hostdev",
    "redirdev",
    "smartcard",
    "graphics",
    "channel",
    "shmem",
    "vsock",
    "tpm",
)


def render(name: str, **extra) -> str:
    # Ansible renders these XML/nftables templates without autoescape; so does the test.
    env = jinja2.Environment(  # nosec B701
        loader=jinja2.FileSystemLoader(ROOT / "templates"),
        undefined=jinja2.StrictUndefined,
    )
    defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
    return env.get_template(name).render(**defaults, **extra)


class LabVmContractTests(unittest.TestCase):
    def setUp(self):
        self.defaults = yaml.safe_load((ROOT / "defaults/main.yml").read_text())
        self.domains = self.defaults["workstation_lab_vm_domains"]

    def test_lab_is_opt_in(self):
        self.assertIs(self.defaults["workstation_lab_vm_enabled"], False)
        security = yaml.safe_load((ROOT / "tasks/security.yml").read_text())
        task = next(
            t for t in security if t.get("ansible.builtin.import_tasks") == "lab_vm.yml"
        )
        self.assertEqual(task["when"], "workstation_lab_vm_enabled | bool")
        self.assertIn("lab_vm", task["tags"])

    def test_role_never_starts_or_autostarts_anything(self):
        text = TASKS.read_text() + LIFECYCLE.read_text()
        self.assertNotIn("autostart: true", text)
        self.assertNotRegex(text, r"virsh (net-)?autostart (?!--disable)")
        modules = {k for t in yaml.safe_load(TASKS.read_text()) for k in t}
        self.assertFalse(
            {"community.libvirt.virt", "community.libvirt.virt_net"} & modules,
        )
        self.assertFalse(any(m.endswith((".command", ".shell")) for m in modules))

    def test_network_has_no_forward_address_or_ipv6(self):
        net = ET.fromstring(render("lab-vm-network.xml.j2"))  # nosec B314
        self.assertEqual(net.tag, "network")
        for tag in ("forward", "ip", "dns", "dhcp", "route", "nat"):
            self.assertIsNone(net.find(f".//{tag}"), tag)
        self.assertNotIn("ipv6", net.attrib)
        self.assertEqual(net.find("bridge").get("name"), "virbr-nlab")

    def test_guests_share_nothing_with_the_host(self):
        for item in self.domains:
            dom = ET.fromstring(render("lab-vm-domain.xml.j2", item=item))  # nosec B314
            for tag in FORBIDDEN_GUEST:
                self.assertIsNone(dom.find(f".//{tag}"), (item["name"], tag))
            self.assertEqual(
                dom.find("devices/controller[@type='usb']").get("model"),
                "none",
            )
            (iface,) = dom.findall("devices/interface")
            self.assertEqual(iface.get("type"), "network")
            self.assertEqual(iface.find("source").get("network"), "nabla-lab")
            self.assertEqual(iface.find("filterref").get("filter"), "clean-traffic")
            disk = dom.find("devices/disk/source").get("file")
            self.assertTrue(disk.endswith(f"/run/{item['name']}.qcow2"), disk)

    def test_guest_sizes_and_addresses(self):
        by_role = {d["role"]: d for d in self.domains}
        self.assertEqual(set(by_role), {"subject", "instrumentation"})
        self.assertTrue(2048 <= by_role["subject"]["memory_mib"] <= 4096)
        self.assertEqual(by_role["subject"]["vcpus"], 2)
        self.assertTrue(2048 <= by_role["instrumentation"]["memory_mib"] <= 3072)
        self.assertIn(by_role["instrumentation"]["vcpus"], (1, 2))
        for d in self.domains:
            self.assertTrue(d["ip"].startswith("192.0.2."), d["ip"])
            self.assertEqual(d["base_sha256"], "")
            self.assertLessEqual(len(d["tap"]), 15)

    def test_hypervisor_firewall_isolates_the_taps(self):
        nft = render("lab-vm.nft.j2")
        taps = '{ "nlab-instr", "nlab-subj" }'
        for rule in (
            f"iifname {taps} ether type != {{ ip, arp }} counter drop",
            f"iifname {taps} oifname {taps} counter accept",
            f"iifname {taps} counter drop",
            f"oifname {taps} counter drop",
            'iifname "virbr-nlab" counter drop',
            'oifname "virbr-nlab" counter drop',
        ):
            self.assertIn(rule, nft)
        # Only the lab taps are matched: docker0 and other bridges keep their policy.
        self.assertEqual(nft.count("policy accept"), 4)

    def test_env_orders_instrumentation_first(self):
        env = render("lab-vm.env.j2")
        self.assertIn(
            "NABLA_LAB_DOMAINS='nabla-lab-instrumentation nabla-lab-subject'",
            env,
        )
        self.assertIn("NABLA_LAB_MEMORY_MIB=5120", env)
        self.assertEqual(render("lab-vm-base.sha256.j2").strip(), "")


class LabScriptsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def preflight(
        self,
        mem_kib: int,
        load: str,
        min_disk: int,
    ) -> subprocess.CompletedProcess:
        (self.dir / "meminfo").write_text(
            f"MemTotal: 1 kB\nMemAvailable: {mem_kib} kB\n",
        )
        (self.dir / "loadavg").write_text(f"{load} 0.00 0.00 1/100 1\n")
        env = render("lab-vm.env.j2").replace(
            "NABLA_LAB_MIN_DISK_GIB=20",
            f"NABLA_LAB_MIN_DISK_GIB={min_disk}",
        )
        env = re.sub(r"NABLA_LAB_DIR='[^']*'", f"NABLA_LAB_DIR='{self.dir}'", env)
        (self.dir / "lab.env").write_text(env)
        return subprocess.run(
            ["bash", str(LIFECYCLE), "preflight"],
            env={
                **os.environ,
                "NABLA_LAB_CONF_DIR": str(self.dir),
                "NABLA_LAB_PROC": str(self.dir),
            },
            capture_output=True,
            text=True,
        )

    def test_preflight_passes_on_an_idle_host(self):
        result = self.preflight(64 * 1024 * 1024, "0.00", 0)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_preflight_aborts_when_saturated(self):
        # 5120 MiB of guests + 4096 MiB reserve: 9000 MiB available is not enough.
        self.assertIn("RAM", self.preflight(9000 * 1024, "0.00", 0).stderr)
        self.assertIn("CPU", self.preflight(64 * 1024 * 1024, "9999", 0).stderr)
        self.assertIn("disk", self.preflight(64 * 1024 * 1024, "0.00", 10**9).stderr)

    def teardown_fixture(self, action, failure="", state="running", locked=False):
        self.preflight(64 * 1024 * 1024, "0.00", 0)
        bin_dir = self.dir / "stopbin"
        bin_dir.mkdir()
        (self.dir / "run").mkdir()
        guests = ("nabla-lab-instrumentation", "nabla-lab-subject")
        for guest in guests:
            (self.dir / guest).write_text(state)
            (self.dir / "run" / f"{guest}.qcow2").write_text("evidence")
        (self.dir / "run" / "unrelated.qcow2").write_text("keep")
        (self.dir / "network").write_text("yes")
        (self.dir / "tables").write_text(
            "table bridge nabla_lab\ntable inet nabla_lab\n",
        )
        (bin_dir / "virsh").write_text(
            """#!/bin/sh
shift 2
echo "$*" >> "$FIXTURE/calls"
case "$1" in
list)
  [ "$FAILURE" != list ] || exit 1
  for d in nabla-lab-instrumentation nabla-lab-subject; do
    [ ! -f "$FIXTURE/$d" ] || echo "$d"
  done ;;
domstate)
  cat "$FIXTURE/$2" ;;
destroy)
  [ "$FAILURE" != destroy ] || exit 1
  [ "$FAILURE" = still-running ] || echo "shut off" > "$FIXTURE/$2" ;;
undefine)
  [ "$FAILURE" != undefine ] || exit 1
  [ "$FAILURE" = still-defined ] || rm "$FIXTURE/$2" ;;
net-list)
  [ "$FAILURE" != net-list ] || exit 1
  [ ! -f "$FIXTURE/network" ] || echo nabla-lab ;;
net-info)
  printf 'Active: %s\\n' "$(cat "$FIXTURE/network")" ;;
net-destroy)
  [ "$FAILURE" != net-destroy ] || exit 1
  [ "$FAILURE" = net-active ] || echo no > "$FIXTURE/network" ;;
net-undefine)
  [ "$FAILURE" != net-undefine ] || exit 1
  rm "$FIXTURE/network" ;;
*) exit 99 ;;
esac
""",
        )
        (bin_dir / "nft").write_text(
            """#!/bin/sh
echo "nft $*" >> "$FIXTURE/calls"
case "$1" in
list) cat "$FIXTURE/tables" ;;
delete)
  [ "$FAILURE" != nft-delete ] || exit 1
  sed -i "/^table $3 nabla_lab$/d" "$FIXTURE/tables" ;;
*) exit 99 ;;
esac
""",
        )
        (bin_dir / "qemu-img").write_text(
            '#!/bin/sh\necho "qemu-img $*" >> "$FIXTURE/calls"\nexit 0\n',
        )
        for stub in bin_dir.iterdir():
            stub.chmod(0o755)
        with (self.dir / "lifecycle.lock").open("a") as lock:
            if locked:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            result = subprocess.run(
                ["bash", str(LIFECYCLE), action],
                env={
                    "PATH": f"{bin_dir}:/usr/bin:/bin",
                    "NABLA_LAB_CONF_DIR": str(self.dir),
                    "FIXTURE": str(self.dir),
                    "FAILURE": failure,
                },
                capture_output=True,
                text=True,
                timeout=10,
            )
        self.assertEqual((self.dir / "run" / "unrelated.qcow2").read_text(), "keep")
        calls_path = self.dir / "calls"
        calls = calls_path.read_text() if calls_path.exists() else ""
        return result, calls

    def test_stop_undefines_guests_so_the_next_start_can_define_them(self):
        result, calls = self.teardown_fixture("stop")
        self.assertEqual(result.returncode, 0, result.stderr)
        for guest in ("nabla-lab-instrumentation", "nabla-lab-subject"):
            self.assertIn(f"undefine {guest}", calls)
        self.assertIn("qemu-img create", calls)
        self.assertNotIn("nft delete", calls)

    def test_halt_preserves_evidence_and_firewall(self):
        result, calls = self.teardown_fixture("halt")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("qemu-img", calls)
        self.assertNotIn("nft delete", calls)
        for overlay in (self.dir / "run").glob("nabla-lab-*.qcow2"):
            self.assertEqual(overlay.read_text(), "evidence")
        self.assertEqual(len(list((self.dir / "run").glob("nabla-lab-*.qcow2"))), 2)

    def test_kill_refuses_failed_domain_or_network_teardown(self):
        for failure in (
            "list",
            "destroy",
            "still-running",
            "undefine",
            "still-defined",
            "net-list",
            "net-destroy",
            "net-active",
            "net-undefine",
        ):
            with self.subTest(failure=failure):
                # Each scenario has an independent private fixture.
                original = self.dir
                with tempfile.TemporaryDirectory() as directory:
                    self.dir = Path(directory)
                    try:
                        result, calls = self.teardown_fixture("kill", failure)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertNotIn("nft delete", calls)
                        self.assertNotIn("qemu-img", calls)
                        self.assertEqual(
                            len(list((self.dir / "run").glob("nabla-lab-*.qcow2"))),
                            2,
                        )
                    finally:
                        self.dir = original

    def test_restore_refuses_paused_guest(self):
        result, calls = self.teardown_fixture("restore", state="paused")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("qemu-img", calls)
        self.assertEqual(len(list((self.dir / "run").glob("nabla-lab-*.qcow2"))), 2)

    def test_kill_removes_only_declared_overlays_after_isolation(self):
        # Cleanup must not broaden to an arbitrary overlay glob.
        result, calls = self.teardown_fixture("kill")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertLess(calls.index("net-undefine"), calls.index("nft delete"))
        self.assertFalse(list((self.dir / "run").glob("nabla-lab-*.qcow2")))
        self.assertNotIn("run/*.qcow2", LIFECYCLE.read_text())

    def test_firewall_cleanup_failure_preserves_evidence(self):
        result, calls = self.teardown_fixture("kill", "nft-delete")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("nft delete", calls)
        self.assertEqual(len(list((self.dir / "run").glob("nabla-lab-*.qcow2"))), 2)

    def test_lifecycle_lock_blocks_concurrent_mutations(self):
        result, calls = self.teardown_fixture("kill", locked=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("another lab lifecycle operation", result.stderr)
        self.assertEqual(calls, "")
        self.assertEqual(len(list((self.dir / "run").glob("nabla-lab-*.qcow2"))), 2)

    def negative(
        self,
        nc_rc: int,
        lab_dns: str = "echo 192.0.2.2; exit 0",
    ) -> subprocess.CompletedProcess:
        bin_dir = self.dir / "bin"
        bin_dir.mkdir(exist_ok=True)
        stubs = {
            "timeout": 'shift; exec "$@"',
            # Only the lab resolver answers, with a simulated lab address.
            "dig": f'for a; do [ "$a" = @192.0.2.2 ] && {{ {lab_dns}; }}; done; exit 9',
            "curl": "exit 7",
            "ping": "exit 1",
            "nc": f"exit {nc_rc}",
        }
        for name, body in stubs.items():
            stub = bin_dir / name
            stub.write_text(f"#!/bin/sh\n{body}\n")
            stub.chmod(0o755)
        return subprocess.run(
            ["bash", str(NEGATIVE)],
            env={"PATH": f"{bin_dir}:/usr/bin:/bin", "PROBE_TIMEOUT": "1"},
            capture_output=True,
            text=True,
        )

    def test_negative_acceptance_passes_when_everything_is_blocked(self):
        result = self.negative(nc_rc=1)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertNotIn("FAIL", result.stdout)
        self.assertIn("PASS tcp 172.17.0.24:2049", result.stdout)

    def test_negative_acceptance_fails_on_any_lan_reach(self):
        result = self.negative(nc_rc=0)
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL tcp 172.17.0.57:11434", result.stdout)

    def test_negative_acceptance_is_inconclusive_when_lab_dns_times_out(self):
        # Seen on 05/12: dig +short prints its timeout on stdout, which is not
        # an answer.
        result = self.negative(
            nc_rc=1,
            lab_dns='echo ";; communications error to 192.0.2.2#53: timed out"; exit 9',
        )
        self.assertEqual(result.returncode, 3, result.stdout)
        self.assertIn("INCONCLUSIVE", result.stdout)


if __name__ == "__main__":
    unittest.main()
