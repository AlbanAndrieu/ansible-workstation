#!/usr/bin/env python3
"""Check local OpenSSH binary capabilities, not effective config or negotiation."""

from __future__ import annotations

import json
import re
import subprocess

REQUIRED = {
    "kex": {"mlkem768x25519-sha256"},
    "cipher": {"aes256-gcm@openssh.com", "chacha20-poly1305@openssh.com"},
    "mac": {"hmac-sha2-512-etm@openssh.com", "hmac-sha2-256-etm@openssh.com"},
}
TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9@._+-]{0,127}")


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
    report = audit()
    print(json.dumps(report, indent=2))
    return 0 if report["baseline_available"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
