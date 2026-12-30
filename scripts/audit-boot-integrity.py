#!/usr/bin/env python3
"""Read-only Secure Boot, TPM and NVIDIA module audit, without sudo.

Answers one question: can Secure Boot be turned on without losing the GPU?
Every installed kernel is checked, since the next boot may not use the running one.
LUKS key slots (TPM binding) need root and are not examined.
"""

from __future__ import annotations
import importlib.util
import re
from pathlib import Path

_COMMON = importlib.util.spec_from_file_location(
    "audit_common",
    Path(__file__).with_name("audit_common.py"),
)
common = importlib.util.module_from_spec(_COMMON)
_COMMON.loader.exec_module(common)

EFI_GLOBAL = "8be4df61-93ca-11d2-aa0d-00e098032b8c"
EFI_IMAGE_SECURITY = "d719b2cb-3d3a-4596-a3bc-dad00e67656f"
SHIM_LOCK = "605dab50-e046-4300-abb6-3dd810dd8b23"
DKMS_MOK = "var/lib/shim-signed/mok/MOK.der"
# Kernel taint bits (Documentation/admin-guide/tainted-kernels.rst).
TAINT_FLAGS = {0: "P", 12: "O", 13: "E"}
UNKNOWN = "unknown"


def read(path, limit=1024 * 1024):
    try:
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
        return raw if len(raw) <= limit else None
    except OSError:
        return None


def presence(path):
    try:
        path.stat()
        return "present"
    except FileNotFoundError:
        return "absent"
    except OSError:
        return "unknown"


def efi_flag(root, name):
    raw = read(root / f"sys/firmware/efi/efivars/{name}-{EFI_GLOBAL}", 5)
    if raw is None or len(raw) != 5 or raw[4] not in (0, 1):
        return None
    return raw[4]


def secure_boot(root):
    efi = presence(root / "sys/firmware/efi")
    if efi == "absent":
        return "legacy_bios"
    if efi != "present":
        return "unknown"
    state = efi_flag(root, "SecureBoot")
    return {1: "enabled", 0: "disabled"}.get(state, "unknown")


def boot_security(root):
    setup = efi_flag(root, "SetupMode")
    raw = read(root / "sys/kernel/security/lockdown", 256)
    mode = UNKNOWN
    if raw:
        matches = re.findall(rb"\[(none|integrity|confidentiality)\]", raw)
        if len(matches) == 1:
            mode = matches[0].decode("ascii")
    raw = read(root / "sys/module/module/parameters/sig_enforce", 8)
    enforcement = {b"Y": "enabled", b"N": "disabled"}.get(
        raw.strip() if raw else None, UNKNOWN
    )
    efivars = root / "sys/firmware/efi/efivars"
    dbx = (
        presence(efivars / f"dbx-{EFI_IMAGE_SECURITY}")
        if presence(efivars) == "present"
        else UNKNOWN
    )
    return {
        "setup_mode": {0: "user", 1: "setup"}.get(setup, UNKNOWN),
        "dbx_presence": dbx,
        "dbx_freshness": UNKNOWN,
        "lockdown": mode,
        "module_signature_enforcement": enforcement,
        "grub_edit_protection": "not_examined",
        "external_boot_policy": "not_examined",
        "firmware_update_support": "not_examined",
    }


def tpm(root):
    raw = read(root / "sys/class/tpm/tpm0/tpm_version_major")
    if raw is None:
        return (
            "absent" if presence(root / "sys/class/tpm/tpm0") == "absent" else UNKNOWN
        )
    return {b"2": "2.0", b"1": "1.2"}.get(raw.strip(), "unknown")


def dkms_mok(root):
    der = read(root / DKMS_MOK)
    if not der:
        return "missing" if presence(root / DKMS_MOK) == "absent" else UNKNOWN
    # The enrolled DER certificates sit verbatim in the EFI signature lists.
    lists = [
        read(p)
        for p in (
            *(root / "sys/firmware/efi/efivars").glob(f"MokListRT*-{SHIM_LOCK}"),
            *(root / "sys/firmware/efi/mok-variables").glob("MokListRT*"),
        )
    ]
    if any(der in (raw or b"") for raw in lists):
        return "enrolled"
    return "not_enrolled" if lists and all(raw for raw in lists) else UNKNOWN


def nvidia(root, run):
    module = presence(root / "sys/module/nvidia")
    if module != "present":
        return {"nvidia_module": "not_loaded" if module == "absent" else UNKNOWN}
    raw_taint = read(root / "sys/module/nvidia/taint", 64)
    taint = (
        raw_taint.decode("ascii").strip()
        if raw_taint is not None and re.fullmatch(rb"[A-Z]*\n", raw_taint)
        else None
    )
    status, signer = run(["/usr/sbin/modinfo", "-F", "signer", "nvidia"])
    if status != "ok":
        signature = "unknown"
    else:
        signature = "signed" if signer.strip() else "unsigned"
    return {
        "nvidia_module": "loaded",
        "nvidia_signature": signature,
        # E: the kernel could not verify the signature against a trusted key.
        "nvidia_signature_trusted": (
            "E" not in taint
            if taint is not None and re.fullmatch(r"[A-Z]*", taint)
            else None
        ),
    }


def nvidia_kernels(root, run):
    """Count installed kernels, and those whose NVIDIA module the DKMS key signed."""
    # Removed kernels keep their .list and /lib/modules directory, not .md5sums.
    # shortcut: Debian packages and DKMS key only; extend if NVIDIA modules ever
    # come prebuilt from Canonical (linux-modules-nvidia-*).
    names = [
        path.name.removeprefix("linux-image-").removesuffix(".md5sums")
        for path in (root / "var/lib/dpkg/info").glob("linux-image-[0-9]*.md5sums")
    ]
    status, out = run(
        ["/usr/bin/openssl", "x509", "-inform", "DER", "-noout", "-serial"]
        + ["-in", str(root / DKMS_MOK)],
    )
    serial = out.strip().removeprefix("serial=").upper() if status == "ok" else ""
    signed = 0
    for name in names:
        status, out = run(["/usr/sbin/modinfo", "-k", name, "-F", "sig_key", "nvidia"])
        key = out.strip().replace(":", "").upper()
        signed += status == "ok" and key != "" and key == serial
    return {"installed": len(names), "signed_by_dkms_key": signed}


def kernel_taint(root):
    raw = read(root / "proc/sys/kernel/tainted")
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return ["unknown"]
    return [flag for bit, flag in TAINT_FLAGS.items() if value >> bit & 1]


def verdict(report):
    state = report["secure_boot"]
    kernels = report["nvidia_kernels"]
    uses_nvidia = report["nvidia_module"] == "loaded" or kernels["signed_by_dkms_key"]
    covered = 0 < kernels["installed"] == kernels["signed_by_dkms_key"]
    if state == "enabled":
        if report["nvidia_module"] == UNKNOWN:
            return "secure_boot_on_nvidia_unknown"
        if uses_nvidia and not covered:
            return "secure_boot_on_kernel_without_signed_nvidia"
        if report["nvidia_module"] == "loaded":
            if (
                report["nvidia_signature"] == "unsigned"
                or report["nvidia_signature_trusted"] is False
            ):
                return "secure_boot_on_nvidia_untrusted"
            if (
                report["nvidia_signature"] != "signed"
                or report["nvidia_signature_trusted"] is None
            ):
                return "secure_boot_on_nvidia_unknown"
        security = report["boot_security"]
        if security["setup_mode"] == "setup":
            return "secure_boot_on_setup_mode_inconsistent"
        if security["module_signature_enforcement"] == "disabled":
            return "secure_boot_on_signature_enforcement_disabled"
        if (
            security["setup_mode"] != "user"
            or security["module_signature_enforcement"] != "enabled"
        ):
            return "secure_boot_on_enforcement_unknown"
        return "secure_boot_on"
    if state != "disabled":
        return f"secure_boot_{state}"
    if report["nvidia_module"] == UNKNOWN:
        return "secure_boot_off_nvidia_unknown"
    if report["nvidia_module"] == "not_loaded" and not uses_nvidia:
        return "secure_boot_off_ready_to_enable"
    if report["nvidia_module"] == "loaded" and report["nvidia_signature"] != "signed":
        return "secure_boot_off_nvidia_not_signed"
    if not covered:
        return "secure_boot_off_kernel_without_signed_nvidia"
    if report["dkms_mok"] == UNKNOWN:
        return "secure_boot_off_mok_unknown"
    if report["dkms_mok"] != "enrolled":
        return "secure_boot_off_enroll_dkms_key_first"
    return "secure_boot_off_ready_to_enable"


def run(argv):
    return common.run_fixed(argv, timeout=5, max_bytes=256)


def audit(root=Path("/"), runner=run):
    report = {
        "schema": "workstation-boot-integrity/v2",
        "read_only": True,
        "secure_boot": secure_boot(root),
        "boot_security": boot_security(root),
        "tpm": tpm(root),
        "dkms_mok": dkms_mok(root),
        "kernel_taint": kernel_taint(root),
        "nvidia_kernels": nvidia_kernels(root, runner),
        "luks_tpm_binding": "not_examined",
        **nvidia(root, runner),
    }
    report["verdict"] = verdict(report)
    return report


def main():
    report = audit()
    common.emit(report)
    ready = report["verdict"] in ("secure_boot_on", "secure_boot_off_ready_to_enable")
    return 0 if ready else 2


if __name__ == "__main__":
    raise SystemExit(main())
