#!/usr/bin/env python3
"""Check local OpenSSH capabilities, then on request the effective client
configuration (--effective) and the key exchange really negotiated (--negotiate).

--negotiate opens one connection per host and stops before authentication: no
key, agent or YubiKey is used and known_hosts is never written. A server that
counts failed logins sees one attempt.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess

REQUIRED = {
    "kex": {"mlkem768x25519-sha256"},
    "cipher": {"aes256-gcm@openssh.com", "chacha20-poly1305@openssh.com"},
    "mac": {"hmac-sha2-512-etm@openssh.com", "hmac-sha2-256-etm@openssh.com"},
}
HYBRID = {
    "mlkem768x25519-sha256",
    "sntrup761x25519-sha512",
    "sntrup761x25519-sha512@openssh.com",
}
HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9._@-]{0,254}")
KEX_LINE = re.compile(r"^debug1: kex: algorithm: (\S+)\r?$", re.MULTILINE)
CIPHER_LINE = re.compile(
    r"^debug1: kex: client->server cipher: (\S+) MAC: (\S+)",
    re.MULTILINE,
)
# No authentication method, no key, no shared master, no write to known_hosts.
PROBE_OPTIONS = (
    "BatchMode=yes",
    "PreferredAuthentications=none",
    "PubkeyAuthentication=no",
    "StrictHostKeyChecking=yes",
    "UpdateHostKeys=no",
    "ControlMaster=no",
    "ControlPath=none",
    "PermitLocalCommand=no",
    "ConnectTimeout=8",
)
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9@._+-]{0,127}")


def run_ssh(arguments: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["/usr/bin/ssh", *arguments],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        timeout=20,
        check=False,
    )


def effective(host: str) -> dict:
    """Algorithms the client would offer to this host; Match exec rules do run."""
    try:
        result = run_ssh(["-G", "--", host])
        options = dict(
            line.split(" ", 1) for line in result.stdout.splitlines() if " " in line
        )
        kex = options["kexalgorithms"].split(",")
        macs = options["macs"].split(",")
        if result.returncode or any(not TOKEN.fullmatch(n) for n in kex + macs):
            raise ValueError("invalid effective configuration")
    except (OSError, KeyError, ValueError, subprocess.TimeoutExpired):
        return {"status": "NOT_VERIFIED"}
    return {
        "status": "OBSERVED",
        "first_kex": kex[0],
        "hybrid_first": kex[0] in HYBRID,
        "sha1_offered": sorted(n for n in kex + macs if "sha1" in n),
    }


def negotiate(host: str) -> dict:
    """The exchange both ends agreed on, read before any authentication."""
    options = [part for option in PROBE_OPTIONS for part in ("-o", option)]
    try:
        log = run_ssh(["-v", "-T", *options, "--", host]).stderr
    except (OSError, ValueError, subprocess.TimeoutExpired):
        log = ""
    kex, cipher = KEX_LINE.search(log), CIPHER_LINE.search(log)
    if not kex or not cipher:
        return {"status": "NOT_VERIFIED"}
    return {
        "status": "OBSERVED",
        "kex": kex.group(1),
        "cipher": cipher.group(1),
        "mac": cipher.group(2),
        "hybrid": kex.group(1) in HYBRID,
    }


def host_name(value: str) -> str:
    if not HOST.fullmatch(value):
        raise argparse.ArgumentTypeError("invalid host")
    return value


def audit() -> dict:
    roles = {}
    for role, required in REQUIRED.items():
        try:
            result = subprocess.run(
                ["/usr/bin/ssh", "-Q", role],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                env={"PATH": "/usr/bin:/bin", "LC_ALL": "C"},
            )
            names = result.stdout.splitlines()
            if (
                result.returncode
                or not 1 <= len(names) <= 1024
                or any(not TOKEN.fullmatch(name) for name in names)
            ):
                raise ValueError("invalid capability report")
            roles[role] = {
                "status": "OBSERVED_NOT_CERTIFIED",
                "algorithms": sorted(set(names)),
                "missing_required": sorted(required - set(names)),
            }
        except (OSError, ValueError, UnicodeError, subprocess.TimeoutExpired):
            roles[role] = {
                "status": "NOT_VERIFIED",
                "algorithms": None,
                "missing_required": None,
            }
    return {
        "scope": "local-ssh-binary-capabilities",
        "roles": roles,
        "baseline_available": all(
            row["status"] == "OBSERVED_NOT_CERTIFIED" and not row["missing_required"]
            for row in roles.values()
        ),
        "effective_config_verified": False,
        "negotiation_verified": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("--effective", "--negotiate"):
        parser.add_argument(
            name,
            action="append",
            default=[],
            type=host_name,
            metavar="HOST",
        )
    args = parser.parse_args()
    report = audit()
    passed = report["baseline_available"]
    if args.effective:
        hosts = {host: effective(host) for host in args.effective}
        report["effective_config"] = hosts
        report["effective_config_verified"] = all(
            row["status"] == "OBSERVED" for row in hosts.values()
        )
        passed = passed and all(row.get("hybrid_first") for row in hosts.values())
    if args.negotiate:
        hosts = {host: negotiate(host) for host in args.negotiate}
        report["negotiation"] = hosts
        report["negotiation_verified"] = all(
            row["status"] == "OBSERVED" for row in hosts.values()
        )
        passed = passed and all(row.get("hybrid") for row in hosts.values())
    print(json.dumps(report, indent=2))
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
