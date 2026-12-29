"""W17 topology projection from bounded, read-only block and proc metadata.

No device IDs, mount names, swap filenames or raw inputs leave this module.
A LUKS ancestor is a positive signal, not proof of whole-disk/data coverage.
"""

from __future__ import annotations

import json
from pathlib import Path
import re

SCHEMA = "workstation-storage-coverage/v1"
LIMIT = 128 * 1024
MOUNTS = {"root": "/", "home": "/home", "data": "/data", "workspace": "/workspace"}
DEV = re.compile(r"[0-9]{1,10}:[0-9]{1,10}")
UNKNOWN = "unknown"
LUKS = "luks_ancestor_observed"
PLAIN = "no_luks_in_visible_chain"
CRYPT = "dm_crypt_without_luks_proof"
MIXED = "mixed_or_unknown"


def read_text(path, limit):
    """Proc/sys pseudo-files can report size zero: read at most limit + 1."""
    try:
        with Path(path).open("rb") as stream:
            raw = stream.read(limit + 1)
        return raw.decode("utf-8") if len(raw) <= limit else ""
    except (OSError, UnicodeError, ValueError):
        return ""


def unescape(value):
    return re.sub(
        r"\\(040|011|012|134)", lambda match: chr(int(match.group(1), 8)), value
    )


def combine(states):
    values = set(states)
    if not values:
        return UNKNOWN
    return next(iter(values)) if len(values) == 1 else MIXED


def block_paths(raw):
    """Retain ephemeral major:minor IDs in memory for joins, including multipath."""
    indexed, swaps = {}, set()

    def visit(items, parent_fs=None, state=UNKNOWN, physical=False):
        if not isinstance(items, list):
            raise ValueError("invalid tree")
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("invalid node")
            dev = item.get("maj:min")
            kind = item.get("type")
            fs = item.get("fstype")
            mounts = item.get("mountpoints")
            if (
                not isinstance(dev, str)
                or not DEV.fullmatch(dev)
                or not isinstance(kind, str)
                or "fstype" not in item
                or (fs is not None and not isinstance(fs, str))
                or "mountpoints" not in item
                or (
                    mounts is not None
                    and (
                        not isinstance(mounts, list)
                        or any(m is not None and not isinstance(m, str) for m in mounts)
                    )
                )
            ):
                raise ValueError("invalid node")
            visible_physical = physical or kind == "disk"
            current = state
            if kind == "crypt":
                if parent_fs == "crypto_LUKS" or state == LUKS:
                    current = LUKS
                else:
                    current = CRYPT
            elif state in (LUKS, CRYPT):
                current = state
            elif visible_physical and kind in ("disk", "part", "lvm"):
                current = PLAIN
            else:
                current = UNKNOWN
            indexed.setdefault(dev, set()).add(current)
            if "[SWAP]" in (mounts or []):
                swaps.add(dev)
            visit(item.get("children", []), fs, current, visible_physical)

    try:
        devices = json.loads(raw)["blockdevices"]
        if not devices:
            raise ValueError("empty tree")
        visit(devices)
    except (ValueError, KeyError, TypeError, RecursionError):
        return {}, set()
    return {dev: combine(states) for dev, states in indexed.items()}, swaps


def mounts_from_proc(raw):
    result = {}
    if not raw or not raw.endswith("\n"):
        return {}
    for line in raw.splitlines():
        left, sep, right = line.partition(" - ")
        fields, tail = left.split(), right.split()
        if (
            not sep
            or len(fields) < 6
            or len(tail) < 3
            or not DEV.fullmatch(fields[2])
            or not fields[4].startswith("/")
        ):
            return {}
        mount = unescape(fields[4])
        # Stacked mounts are ambiguous; never select an arbitrary one.
        result.setdefault(mount, []).append((fields[2], tail[0]))
    return result if "/" in result else {}


def covering_mount(path, mounts, devices):
    matches = [
        mount
        for mount in mounts
        if path == mount or path.startswith(mount.rstrip("/") + "/")
    ]
    if not matches:
        return {"scope": UNKNOWN, "state": UNKNOWN}
    nearest = max(matches, key=len)
    candidates = mounts[nearest]
    state = UNKNOWN
    if len(candidates) == 1:
        dev, fs = candidates[0]
        # Do not infer native filesystem encryption or multi-device coverage.
        if fs in ("ext2", "ext3", "ext4", "xfs", "f2fs"):
            state = devices.get(dev, UNKNOWN)
    return {
        "scope": "exact_mount" if path == nearest else "covering_mount",
        "state": state,
    }


def swap_state(raw, mounts, devices, partitions):
    lines = raw.splitlines()
    if (
        not raw.endswith("\n")
        or not lines
        or lines[0].split() != ["Filename", "Type", "Size", "Used", "Priority"]
    ):
        return UNKNOWN
    if len(lines) == 1:
        return UNKNOWN if partitions else "none_active"
    states = []
    count = 0
    for line in lines[1:]:
        fields = line.rsplit(None, 4)
        if len(fields) != 5 or not all(
            re.fullmatch(r"-?[0-9]+", value) for value in fields[2:]
        ):
            return UNKNOWN
        name, kind = fields[:2]
        if kind == "partition":
            count += 1
        elif kind == "file" and name.startswith("/"):
            states.append(covering_mount(unescape(name), mounts, devices)["state"])
        else:
            return UNKNOWN
    if count != len(partitions):
        return UNKNOWN
    states.extend(devices[dev] for dev in partitions)
    return combine(states)


def hibernation_state(power_state, resume, devices):
    words = power_state.split()
    capability = UNKNOWN
    if words and set(words) <= {"freeze", "standby", "mem", "disk"}:
        capability = "available" if "disk" in words else "not_advertised"
    device = resume.strip()
    if device == "0:0":
        configured, state = "not_configured", UNKNOWN
    elif DEV.fullmatch(device):
        configured, state = "configured", devices.get(device, UNKNOWN)
    else:
        configured, state = UNKNOWN, UNKNOWN
    return {
        "capability": capability,
        "resume_device": configured,
        "resume_storage": state,
        "runtime_acceptance": "NOT_RUN",
    }


def project(blocks, mountinfo, swaps, power_state, resume):
    devices, partitions = block_paths(blocks)
    mounts = mounts_from_proc(mountinfo)
    return {
        "schema": SCHEMA,
        "mounts": {
            name: covering_mount(path, mounts, devices) for name, path in MOUNTS.items()
        },
        "swap": swap_state(swaps, mounts, devices, partitions),
        "hibernation": hibernation_state(power_state, resume, devices),
        "runtime_acceptance": "NOT_RUN",
    }
