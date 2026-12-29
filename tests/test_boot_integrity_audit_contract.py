"""Pure tests on a fake root: no efivars, modinfo or TPM access."""

import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/audit-boot-integrity.py"
spec = importlib.util.spec_from_file_location("bootaudit", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CERT = b"\x30\x82fake-dkms-der"


def write(root, rel, data):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def fake_root(root, *, secure_boot=0, enrolled=False, taint=b"POE\n", kernels=("7-a",)):
    efivars = "sys/firmware/efi/efivars"
    write(
        root,
        f"{efivars}/SecureBoot-{mod.EFI_GLOBAL}",
        b"\x06\x00\x00\x00" + bytes([secure_boot]),
    )
    write(root, f"{efivars}/SetupMode-{mod.EFI_GLOBAL}", b"\x06\x00\x00\x00\x00")
    write(
        root,
        "sys/module/module/parameters/sig_enforce",
        b"Y\n" if secure_boot else b"N\n",
    )
    mok_list = b"\x07\x00\x00\x00header" + (CERT if enrolled else b"canonical-ca")
    write(root, f"{efivars}/MokListRT-{mod.SHIM_LOCK}", mok_list)
    write(root, mod.DKMS_MOK, CERT)
    write(root, "sys/class/tpm/tpm0/tpm_version_major", b"2\n")
    write(root, "sys/module/nvidia/taint", taint)
    write(root, "proc/sys/kernel/tainted", b"12289\n")
    for name in kernels:
        write(root, f"var/lib/dpkg/info/linux-image-{name}.md5sums", b"")
    # Removed kernel: its leftovers must not count.
    write(root, "var/lib/dpkg/info/linux-image-6-old.list", b"")


def signed(argv, other_key=()):
    if "-serial" in argv:
        return "ok", "serial=7A18\n"
    if "sig_key" in argv:
        return "ok", "E9:DF\n" if argv[2] in other_key else "7A:18\n"
    return "ok", "dkms key\n"


class BootIntegrityContracts(unittest.TestCase):
    def test_unenrolled_dkms_key_blocks_secure_boot(self):
        with tempfile.TemporaryDirectory() as d:
            fake_root(Path(d))
            report = mod.audit(Path(d), signed)
        self.assertEqual(report["verdict"], "secure_boot_off_enroll_dkms_key_first")
        self.assertEqual(report["kernel_taint"], ["P", "O", "E"])
        self.assertFalse(report["nvidia_signature_trusted"])
        self.assertEqual(report["tpm"], "2.0")

    def test_enrolled_key_is_ready(self):
        with tempfile.TemporaryDirectory() as d:
            fake_root(Path(d), enrolled=True)
            report = mod.audit(Path(d), signed)
        self.assertEqual(report["dkms_mok"], "enrolled")
        self.assertEqual(report["verdict"], "secure_boot_off_ready_to_enable")

    def test_every_installed_kernel_must_be_covered(self):
        def missing(argv):
            return ("failed", "") if "7-b" in argv else signed(argv)

        def other(argv):
            return signed(argv, other_key=("7-b",))

        def no_certificate(argv):
            return ("failed", "") if "-serial" in argv else signed(argv)

        for secure_boot, state in ((0, "off"), (1, "on")):
            for runner in (missing, other, no_certificate):
                with (
                    self.subTest(state=state, runner=runner.__name__),
                    tempfile.TemporaryDirectory() as d,
                ):
                    fake_root(
                        Path(d),
                        secure_boot=secure_boot,
                        enrolled=True,
                        kernels=("7-a", "7-b"),
                    )
                    report = mod.audit(Path(d), runner)
                self.assertEqual(report["nvidia_kernels"]["installed"], 2)
                self.assertEqual(
                    report["verdict"],
                    f"secure_boot_{state}_kernel_without_signed_nvidia",
                )

    def test_unknown_kernel_list_is_never_ready(self):
        with tempfile.TemporaryDirectory() as d:
            fake_root(Path(d), enrolled=True, kernels=())
            report = mod.audit(Path(d), signed)
        self.assertEqual(
            report["verdict"],
            "secure_boot_off_kernel_without_signed_nvidia",
        )

    def test_unsigned_module_is_never_ready(self):
        with tempfile.TemporaryDirectory() as d:
            fake_root(Path(d), enrolled=True)
            report = mod.audit(Path(d), lambda argv: ("ok", "\n"))
        self.assertEqual(report["verdict"], "secure_boot_off_nvidia_not_signed")

    def test_secure_boot_on_and_legacy_bios(self):
        with tempfile.TemporaryDirectory() as d:
            fake_root(Path(d), secure_boot=1, taint=b"PO\n")
            self.assertEqual(mod.audit(Path(d), signed)["verdict"], "secure_boot_on")
        with tempfile.TemporaryDirectory() as d:
            report = mod.audit(Path(d), signed)
        self.assertEqual(report["verdict"], "secure_boot_legacy_bios")
        self.assertEqual(report["nvidia_module"], "not_loaded")

    def test_secure_boot_requires_live_signature_enforcement_and_user_mode(self):
        for value, expected in (
            (b"N\n", "secure_boot_on_signature_enforcement_disabled"),
            (b"?", "secure_boot_on_enforcement_unknown"),
            (None, "secure_boot_on_enforcement_unknown"),
        ):
            with self.subTest(value=value), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                fake_root(root, secure_boot=1, taint=b"PO\n")
                rel = "sys/module/module/parameters/sig_enforce"
                if value is None:
                    (root / rel).unlink()
                else:
                    write(root, rel, value)
                report = mod.audit(root, signed)
                self.assertEqual(report["verdict"], expected)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fake_root(root, secure_boot=1, taint=b"PO\n")
            write(
                root,
                f"sys/firmware/efi/efivars/SetupMode-{mod.EFI_GLOBAL}",
                b"\x00" * 4 + b"\x01",
            )
            self.assertEqual(
                mod.audit(root, signed)["verdict"],
                "secure_boot_on_setup_mode_inconsistent",
            )

    def test_dbx_presence_is_not_freshness_and_lockdown_is_separate(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fake_root(root, secure_boot=1, taint=b"PO\n")
            write(
                root,
                f"sys/firmware/efi/efivars/dbx-{mod.EFI_IMAGE_SECURITY}",
                b"PRIVATE-MARKER",
            )
            write(
                root,
                "sys/kernel/security/lockdown",
                b"[none] integrity confidentiality\n",
            )
            report = mod.audit(root, signed)
            self.assertEqual(report["verdict"], "secure_boot_on")
            self.assertEqual(report["boot_security"]["lockdown"], "none")
            self.assertEqual(report["boot_security"]["dbx_presence"], "present")
            self.assertEqual(report["boot_security"]["dbx_freshness"], "unknown")
            self.assertNotIn("PRIVATE-MARKER", repr(report))

    def test_invalid_efi_value_and_missing_taint_do_not_pass(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fake_root(root, secure_boot=1, taint=b"PO\n")
            (root / "sys/module/nvidia/taint").unlink()
            report = mod.audit(root, signed)
            self.assertEqual(report["verdict"], "secure_boot_on_nvidia_unknown")
            self.assertIsNone(report["nvidia_signature_trusted"])
            write(
                root,
                f"sys/firmware/efi/efivars/SecureBoot-{mod.EFI_GLOBAL}",
                b"\x00" * 4 + b"\x02",
            )
            self.assertEqual(mod.audit(root, signed)["secure_boot"], "unknown")

    def test_unavailable_mok_list_is_unknown_not_unenrolled(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            fake_root(root)
            (root / f"sys/firmware/efi/efivars/MokListRT-{mod.SHIM_LOCK}").unlink()
            report = mod.audit(root, signed)
            self.assertEqual(report["dkms_mok"], "unknown")
            self.assertEqual(report["verdict"], "secure_boot_off_mok_unknown")

    def test_report_holds_no_signer_name_nor_path(self):
        with tempfile.TemporaryDirectory() as d:
            fake_root(Path(d))
            report = mod.audit(Path(d), signed)
        text = repr(report)
        self.assertNotIn("dkms key", text)
        self.assertNotIn(d, text)


if __name__ == "__main__":
    unittest.main()
