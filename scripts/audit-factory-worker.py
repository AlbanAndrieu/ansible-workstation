#!/usr/bin/env python3
"""Inventaire local W16 : capacité CPU, GPU, IOMMU ; aucune modification d'hôte."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import sys

PCI_ADDRESS = re.compile(r"[0-9a-f]{4}:[0-9a-f]{2}:[0-9a-f]{2}\.[0-7]")
HEX_ID = re.compile(r"0x[0-9a-f]{4}")


def read(path: Path) -> str:
    try:
        # Petits attributs système uniquement, jamais de configuration ni secrets.
        with path.open() as stream:
            return stream.read(4096).strip()
    except OSError:
        return ""


def link_name(path: Path) -> str | None:
    try:
        return path.resolve(strict=True).name if path.is_symlink() else None
    except (OSError, RuntimeError):
        return None


def group_details(device: Path) -> dict:
    group = device / "iommu_group"
    name = link_name(group)
    if name is None or not name.isdecimal():
        return {"iommu_group": None, "group_members": [], "other_slot": None}
    try:
        members = sorted(
            p.name
            for p in (group / "devices").iterdir()
            if PCI_ADDRESS.fullmatch(p.name)
        )
    except OSError:
        members = []
    return {
        "iommu_group": int(name),
        "group_members": members,
        # Les fonctions GPU/audio du même slot ne sont pas déclarées sûres pour autant.
        "other_slot": any(
            p.rsplit(".", 1)[0] != device.name.rsplit(".", 1)[0] for p in members
        )
        if device.name in members
        else None,
    }


def gpu_inventory(root: Path) -> list[dict]:
    base = root / "sys/bus/pci/devices"
    devices = []
    for path in sorted(base.glob("*")):
        if not PCI_ADDRESS.fullmatch(path.name) or not read(path / "class").startswith(
            "0x03"
        ):
            continue
        vendor = read(path / "vendor")
        model = read(path / "device")
        boot = read(path / "boot_vga")
        driver = link_name(path / "driver")
        devices.append(
            {
                "pci": path.name,
                "vendor": vendor if HEX_ID.fullmatch(vendor) else None,
                "device": model if HEX_ID.fullmatch(model) else None,
                "driver": driver,
                "boot_vga": {"0": False, "1": True}.get(boot),
                **group_details(path),
            }
        )
    return devices


def gpu_constraints(gpu: dict, count: int) -> list[str]:
    constraints = []
    if count <= 1:
        constraints.append("SINGLE_GPU_HOST_DISPLAY_RISK")
    if gpu["boot_vga"] is not False:
        constraints.append("BOOT_VGA_OR_UNKNOWN")
    if gpu["iommu_group"] is None or gpu["other_slot"] is None:
        constraints.append("IOMMU_NOT_ESTABLISHED")
    elif gpu["other_slot"]:
        constraints.append("IOMMU_GROUP_SHARED")
    if gpu["driver"] != "vfio-pci":
        constraints.append("HOST_DRIVER_OR_UNBOUND_REVIEW")
    return constraints


def capacity(root: Path) -> dict:
    meminfo = read(root / "proc/meminfo")
    match = re.search(r"^MemAvailable:\s+(\d+)\s+kB$", meminfo, re.M)
    # Linux ne fournit pas toujours cpu0/online. Exclure les CPU hors ligne.
    cpus = [
        p
        for p in (root / "sys/devices/system/cpu").glob("cpu[0-9]*")
        if re.fullmatch(r"cpu\d+", p.name)
    ]
    online = 0
    for cpu in cpus:
        state = read(cpu / "online")
        if state == "1" or (cpu.name == "cpu0" and not (cpu / "online").exists()):
            online += 1
    return {
        "online_cpus": online or None,
        "mem_available_mib": int(match.group(1)) // 1024 if match else None,
    }


def audit(root: Path) -> dict:
    gpus = gpu_inventory(root)
    return {
        "scope": "local_read_only",
        "capacity": capacity(root),
        "gpus": [
            {**gpu, "constraints": gpu_constraints(gpu, len(gpus))} for gpu in gpus
        ],
        "iommu_groups_visible": len(
            list((root / "sys/kernel/iommu_groups").glob("[0-9]*"))
        ),
        "gpu_passthrough": "NOT_RUN",
        "host_ollama_usage": "NOT_RUN",
        "worker_isolation": "NOT_RUN",
        "decision": "OWNER_REVIEW_REQUIRED",
    }


def main() -> int:
    if os.environ.get("AGENT_EXECUTION_MODE") != "workstation":
        print(
            json.dumps(
                {
                    "decision": "NOT_RUN",
                    "reason": "mode workstation requis ; aucune lecture matérielle",
                }
            )
        )
        return 2
    if (
        not sys.platform.startswith("linux")
        or not Path("/sys/bus/pci/devices").is_dir()
    ):
        print(
            json.dumps(
                {"decision": "NOT_RUN", "reason": "hôte Linux PCI non disponible"}
            )
        )
        return 2
    print(json.dumps(audit(Path("/")), indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
