#!/usr/bin/env python3
"""Read only public SSH key metadata; no agent, network, sudo, or writes."""

from __future__ import annotations

import argparse
from collections import Counter
import importlib.util
import json
from pathlib import Path
import re
import subprocess

_FILE = importlib.util.spec_from_file_location(
    "audit_file",
    Path(__file__).with_name("audit_file.py"),
)
file_reader = importlib.util.module_from_spec(_FILE)
_FILE.loader.exec_module(file_reader)

MAX_FILE = 256 * 1024
MAX_FILES = 256
# Every OpenSSH public key line names its algorithm.
SSH_KEY = re.compile(rb"(?:^|\s)(?:ssh-|ecdsa-sha2-|sk-ssh-|sk-ecdsa-)", re.MULTILINE)
ROW = re.compile(r"^(\d+) (SHA256:[A-Za-z0-9+/]+) .* \(([A-Za-z0-9-]+)\)$")


def classify(kind: str, bits: int) -> tuple[str, str]:
    """RSA key quality is separate from negotiation of RSA/SHA-1 signatures."""
    if kind in {"RSA", "RSA-CERT"}:
        return (
            "WEAK" if bits < 2048 else "BELOW_TARGET" if bits < 3072 else "MODERN",
            "CLASSICAL_MIGRATION",
        )
    if kind in {"DSA", "DSA-CERT"}:
        return "WEAK", "CLASSICAL_MIGRATION"
    if kind in {
        "ED25519",
        "ED25519-SK",
        "ECDSA-SK",
        "ED25519-CERT",
        "ED25519-SK-CERT",
        "ECDSA-SK-CERT",
    }:
        # Fixed 256-bit formats: a larger reported size is not a valid format.
        # FIDO2 stays usable; this inventory is not an authorization policy.
        return (
            ("BELOW_ANSSI", "CLASSICAL_MIGRATION")
            if bits == 256
            else ("UNKNOWN", "UNKNOWN")
        )
    if kind in {"ECDSA", "ECDSA-CERT"}:
        if bits not in (256, 384, 521):
            return "UNKNOWN", "UNKNOWN"
        return "MODERN" if bits >= 384 else "BELOW_ANSSI", "CLASSICAL_MIGRATION"
    # New key formats require review; don't assume PQ safety from a name.
    return "UNKNOWN", "UNKNOWN"


class NotSSH(ValueError):
    """A *.pub file of another tool (WireGuard...): out of scope, not an error."""


def inspect_file(path: Path, scope: str, fingerprints: bool = False) -> list[dict]:
    data = file_reader.read_bounded(path, max_bytes=MAX_FILE)
    if b"PRIVATE KEY" in data:
        raise ValueError("invalid public file")
    if scope == "user_public" and data.strip() and not SSH_KEY.search(data):
        raise NotSSH
    lines = [
        line
        for line in data.splitlines()
        if line.strip() and not line.lstrip().startswith(b"#")
    ]
    if not lines:
        return []
    # ssh-keygen consumes only the public-key material provided via stdin.
    result = subprocess.run(
        ["/usr/bin/ssh-keygen", "-lf", "/dev/stdin", "-E", "sha256"],
        input=b"\n".join(lines) + b"\n",
        capture_output=True,
        timeout=5,
        check=False,
        env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
    )
    if result.returncode or len(result.stdout) > MAX_FILE:
        raise ValueError("public key parsing failed")
    rows = []
    for line in result.stdout.decode("utf-8").splitlines():
        match = ROW.fullmatch(line)
        if not match:
            raise ValueError("unexpected key metadata")
        size, fingerprint, kind = match.groups()
        bits = int(size)
        classical, pqc = classify(kind, bits)
        row = {
            "scope": scope,
            "algorithm": kind,
            "bits": bits,
            "classical": classical,
            "pqc_signature": pqc,
        }
        if fingerprints:
            row["fingerprint"] = fingerprint
        rows.append(row)
    if len(rows) != len(lines):
        raise ValueError("incomplete public key parsing")
    return rows


def inventory(home: Path, host_dir: Path, fingerprints: bool = False) -> dict:
    entries, errors, other = [], 0, 0
    for directory, pattern, scope in (
        (home / ".ssh", "*.pub", "user_public"),
        (home / ".ssh", "authorized_keys*", "user_authorized"),
        (host_dir, "ssh_host_*_key.pub", "host_public"),
    ):
        if directory.is_symlink() or not directory.is_dir():
            errors += 1
            continue
        try:
            files = sorted(directory.glob(pattern))
            if scope == "user_authorized":
                files = [
                    file
                    for file in files
                    if file.name in {"authorized_keys", "authorized_keys2"}
                ]
            if len(files) > MAX_FILES:
                errors += 1
                continue
            for file in files:
                try:
                    entries.extend(inspect_file(file, scope, fingerprints))
                except NotSSH:
                    other += 1
                except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired):
                    errors += 1
        except OSError:
            errors += 1
    counts = dict(Counter(row["classical"] for row in entries))
    return {
        "schema": "nabla.ssh-public-inventory.v1",
        "scope": "current-user-and-host-public-files",
        "status": "INCOMPLETE" if errors or not entries else "OBSERVED_NOT_CERTIFIED",
        "errors": errors,
        "not_ssh_files": other,
        "counts": counts,
        "classical_policy": {
            "reference": "ANSSI-2026-12-18",
            "rsa_target_bits": 3072,
            "curve_target_bits": 384,
            "purpose": "transitional_advisory",
            "authorization_policy": False,
        },
        "keys": entries,
        "negotiation_verified": False,
        "authorization_verified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--include-fingerprints",
        action="store_true",
        help="Private local report only",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail below the local baseline or on missing evidence",
    )
    args = parser.parse_args()
    report = inventory(Path.home(), Path("/etc/ssh"), args.include_fingerprints)
    print(json.dumps(report, indent=2))
    if args.strict and (
        report["status"] == "INCOMPLETE"
        or any(kind != "MODERN" for kind in report["counts"])
    ):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
