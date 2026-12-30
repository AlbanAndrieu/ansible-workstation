"""Pure W17 projection of the existing drift and inventory observations.

No subprocess, I/O, host identifiers or raw probe data: a positive partial
signal must not be mistaken for an end-to-end control or historical receipt.
"""

from __future__ import annotations

SCHEMA = "workstation-personal-computer-hardening/v1"
HISTORY = "docs/personal-computers-security-review.md#matrice-de-couverture"
MANUAL = frozenset((11, 16, 17, 18, 22))
IDS = tuple(f"PC-{number:02d}" for number in range(1, 36))
INVENTORY = "scripts/audit-workstation-inventory.py"
DRIFT = "scripts/audit-workstation-drift.py"


def field(data, *path):
    for key in path:
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def outcome(status, reason, source):
    return {"status": status, "reason": reason, "source": source}


STORAGE_STATES = (
    "luks_ancestor_observed",
    "no_luks_in_visible_chain",
    "dm_crypt_without_luks_proof",
    "mixed_or_unknown",
    "unknown",
)
BOOT_STATES = {
    "setup_mode": ("user", "setup"),
    "dbx_presence": ("present", "absent"),
    "dbx_freshness": (),
    "lockdown": ("none", "integrity", "confidentiality"),
    "module_signature_enforcement": ("enabled", "disabled"),
    "grub_edit_protection": ("not_examined",),
    "external_boot_policy": ("not_examined",),
    "firmware_update_support": ("not_examined",),
}


def state(value, allowed):
    return value if isinstance(value, str) and value in allowed else "unknown"


def boot_security_projection(raw):
    return {
        key: state(field(raw, key), allowed) for key, allowed in BOOT_STATES.items()
    }


def storage_projection(inventory):
    raw = field(inventory, "storage_and_boot", "coverage")
    if (
        field(inventory, "schema") != "workstation-system-inventory/v1"
        or field(raw, "schema") != "workstation-storage-coverage/v1"
    ):
        raw = None
    hibernation = field(raw, "hibernation")
    return {
        "schema": "workstation-storage-coverage/v1",
        "mounts": {
            name: {
                "scope": state(
                    field(raw, "mounts", name, "scope"),
                    ("exact_mount", "covering_mount"),
                ),
                "state": state(field(raw, "mounts", name, "state"), STORAGE_STATES),
            }
            for name in ("root", "home", "data", "workspace")
        },
        "swap": state(field(raw, "swap"), (*STORAGE_STATES, "none_active")),
        "hibernation": {
            "capability": state(
                field(hibernation, "capability"), ("available", "not_advertised")
            ),
            "resume_device": state(
                field(hibernation, "resume_device"), ("configured", "not_configured")
            ),
            "resume_storage": state(
                field(hibernation, "resume_storage"), STORAGE_STATES
            ),
            "runtime_acceptance": "NOT_RUN",
        },
        "runtime_acceptance": "NOT_RUN",
    }


def storage_warning(coverage):
    states = [item["state"] for item in coverage["mounts"].values()]
    states.extend((coverage["swap"], coverage["hibernation"]["resume_storage"]))
    return any(s in ("no_luks_in_visible_chain", "mixed_or_unknown") for s in states)


def inventory_controls(inventory):
    """Use only documented, typed values; never expose versions or device data."""
    if field(inventory, "schema") != "workstation-system-inventory/v1":
        return {}
    updates = field(inventory, "packages", "unattended-upgrades")
    upgrade_unit = field(
        inventory, "security", "unit_states", "unattended-upgrades.service", "is-active"
    )
    timer = field(
        inventory, "security", "unit_states", "apt-daily-upgrade.timer", "is-active"
    )
    result = {}
    if isinstance(updates, str) and updates:
        if upgrade_unit in ("inactive", "failed") or timer in ("inactive", "failed"):
            result[1] = outcome(
                "WARN", "update_package_present_unit_inactive", INVENTORY
            )
        elif upgrade_unit == timer == "active":
            result[1] = outcome("NOT_RUN", "update_freshness_not_measured", INVENTORY)
    if field(inventory, "storage_and_boot", "luks_device_detected") is True:
        result[2] = outcome("NOT_RUN", "luks_present_coverage_unknown", INVENTORY)
    if isinstance(field(inventory, "packages"), dict) and inventory["packages"]:
        result[7] = outcome("NOT_RUN", "package_allowlist_only", INVENTORY)
    if field(inventory, "system", "os", "id") == "ubuntu":
        result[27] = outcome("NOT_RUN", "os_support_status_not_measured", INVENTORY)
    if field(inventory, "security", "unit_states", "ssh.service", "is-active") in (
        "active",
        "inactive",
        "failed",
    ):
        result[32] = outcome("NOT_RUN", "ssh_unit_not_crypto_evidence", INVENTORY)
    apparmor = field(inventory, "security", "apparmor_kernel_enabled")
    if apparmor is True:
        result[34] = outcome(
            "NOT_RUN", "apparmor_profile_enforcement_unknown", INVENTORY
        )
    elif apparmor is False:
        result[34] = outcome("WARN", "apparmor_kernel_disabled", INVENTORY)
    return result


def drift_controls(checks):
    result = {}
    backup = field(checks, "backup_restic", "status")
    if backup == "PASS":
        result[3] = outcome(
            "NOT_RUN", "restic_recent_nas_and_offsite_unverified", DRIFT
        )
    elif backup in ("WARN", "FAIL"):
        result[3] = outcome(backup, "restic_local_stale_or_failed", DRIFT)
    lock = field(checks, "gnome_session_lock", "status")
    if lock in ("PASS", "WARN", "FAIL"):
        # The existing W09 threshold remains a recommendation, not an apply.
        result[5] = outcome(
            lock,
            {
                "PASS": "session_lock_configured",
                "WARN": "session_lock_delay_review",
                "FAIL": "session_lock_disabled",
            }[lock],
            DRIFT,
        )
    listeners = field(checks, "listeners", "status")
    if listeners in ("PASS", "WARN"):
        state = "WARN" if listeners == "WARN" else "NOT_RUN"
        for number in (13, 33):
            result[number] = outcome(state, "listener_reachability_unverified", DRIFT)
    if field(checks, "network_filter", "status") == "PASS":
        result[20] = outcome("NOT_RUN", "firewall_probe_not_policy_proof", DRIFT)
    if field(checks, "gnome_input_capture", "status") in ("PASS", "FAIL"):
        result[21] = outcome("NOT_RUN", "input_capture_not_full_keylogger_audit", DRIFT)
    boot = field(checks, "boot", "status")
    if boot in ("PASS", "WARN"):
        result[31] = outcome(
            boot,
            "boot_integrity_observed"
            if boot == "PASS"
            else "boot_integrity_needs_review",
            DRIFT,
        )
    return result


def project(checks, inventory, revision, observed_at, backup_coverage=None):
    mapped = inventory_controls(inventory) | drift_controls(checks)
    coverage = storage_projection(inventory)
    if storage_warning(coverage):
        mapped[2] = outcome("WARN", "storage_ancestry_needs_review", INVENTORY)
    security = boot_security_projection(
        field(checks, "boot", "detail", "boot_security")
    )
    if security["setup_mode"] == "setup" or security["dbx_presence"] == "absent":
        mapped[26] = outcome("WARN", "firmware_boot_policy_needs_review", DRIFT)
    # User-supplied receipts can flag gaps but cannot attest W17.2.3.
    reported = field(backup_coverage, "status")
    local = field(mapped, 3, "status")
    if reported == "FAIL" or (reported == "WARN" and local != "FAIL"):
        mapped[3] = outcome(reported, "backup_coverage_gap_reported", DRIFT)
    elif reported == "PASS" and local not in ("WARN", "FAIL"):
        mapped[3] = outcome("NOT_RUN", "backup_receipt_pending_acceptance", DRIFT)
    controls = []
    for number, control_id in enumerate(IDS, start=1):
        if number in MANUAL:
            current = outcome("NOT_RUN", "manual_control", "manual")
        elif number == 30:
            current = outcome("N_A", "windows_only", "scope")
        else:
            current = mapped.get(
                number, outcome("NOT_RUN", "control_not_measured", "none")
            )
        controls.append(
            {
                "control_id": control_id,
                **current,
                "historical_evidence": {"document": HISTORY, "control_id": control_id},
            }
        )
    return {
        "schema": SCHEMA,
        "revision": revision,
        "observed_at": observed_at,
        "controls": controls,
        "backup_coverage": backup_coverage,
        "storage_coverage": coverage,
        "boot_security": security,
    }
