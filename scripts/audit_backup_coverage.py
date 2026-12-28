"""Pure W17.2.1 assessment of redacted backup receipts, not a NAS collector.

Only explicit evidence is accepted. No data paths, dataset names, endpoints,
credentials, shell commands or free-form strings enter the published report.
"""

from __future__ import annotations

import datetime as dt
import json
import re

EVIDENCE_SCHEMA = "workstation-backup-evidence/v1"
REPORT_SCHEMA = "workstation-backup-coverage/v1"
CLASSES = (
    "restic_system",
    "nfs_documents",
    "nfs_pictures",
    "nfs_music",
    "nfs_videos",
)
# These are proposed W17 assessment windows, not deployment or SLA changes.
EVIDENCE_MAX_AGE = dt.timedelta(hours=48)
COPY_MAX_AGE = dt.timedelta(hours=48)
SNAPSHOT_MAX_AGE = dt.timedelta(hours=48)
RESTORE_MAX_AGE = dt.timedelta(days=90)
MAX_EVIDENCE_BYTES = 64 * 1024
REVISIONS = ("workstation", "nabla-compose")
UNKNOWN = "unknown"
STATUSES = ("PASS", "NOT_RUN", "WARN", "FAIL")

# Only allowlisted observations; no arbitrary source labels in the report.
RULES = {
    "scope": {"complete": "PASS", "partial": "FAIL", "absent": "FAIL"},
    "restic_client": {"encrypted": "PASS", "unencrypted": "FAIL"},
    "restic_snapshot": {"present": "PASS", "absent": "FAIL"},
    "restic_cadence": {"within_target_verified": "PASS", "outside_target": "WARN"},
    "zfs_state": {
        "encrypted_unlocked": "PASS",
        "encrypted_locked": "WARN",
        "unencrypted": "FAIL",
    },
    "transport": {"encrypted_verified": "PASS", "cleartext": "WARN"},
    "acl": {"least_privilege_verified": "PASS", "overbroad": "FAIL"},
    "snapshot": {"present": "PASS", "absent": "FAIL"},
    "snapshot_cadence": {"within_target_verified": "PASS", "outside_target": "WARN"},
    "replication": {
        "independent": "PASS",
        "same_domain": "WARN",
        "none": "N_A",
    },
    "copy_domain": {
        "independent": "PASS",
        "same_domain": "FAIL",
        "absent": "FAIL",
    },
    "copy_cadence": {"within_target_verified": "PASS", "outside_target": "WARN"},
    "copy_encryption": {"encrypted_verified": "PASS", "unencrypted": "FAIL"},
    "copy_delete_protection": {
        "denied_verified": "PASS",
        "deletion_possible": "FAIL",
    },
    "recovery_keys": {
        "independent_verified": "PASS",
        "dependent_on_source": "FAIL",
    },
    "restore": {
        "independent_verified": "PASS",
        "source_only": "FAIL",
        "failed": "FAIL",
        "not_tested": "NOT_RUN",
    },
}
TIMES = ("restic_snapshot_at", "snapshot_at", "copy_at", "restore_at")


def moment(value):
    """Only unambiguous UTC timestamps; never return a raw supplied string."""
    if not isinstance(value, str) or not re.fullmatch(
        r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(?:Z|\+00:00)",
        value,
    ):
        return None
    try:
        return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate key")
        result[key] = value
    return result


def decode(raw):
    """Decode bounded JSON; malformed or duplicate evidence stays invalid."""
    if not isinstance(raw, bytes) or len(raw) > MAX_EVIDENCE_BYTES:
        return {}
    try:
        return json.loads(raw, object_pairs_hook=unique_object) or {}
    except (ValueError, UnicodeError, RecursionError):
        return {}


def validated(evidence, now):
    if evidence is None:
        return "absent", None, {}, {}
    if (
        not isinstance(evidence, dict)
        or set(evidence) != {"schema", "observed_at", "revisions", "classes"}
        or evidence["schema"] != EVIDENCE_SCHEMA
    ):
        return "invalid", None, {}, {}
    observed = moment(evidence["observed_at"])
    revisions = evidence["revisions"]
    if (
        observed is None
        or observed > now
        or not isinstance(revisions, dict)
        or set(revisions) != set(REVISIONS)
        or not all(
            isinstance(sha, str) and re.fullmatch(r"[a-f0-9]{40}", sha)
            for sha in revisions.values()
        )
    ):
        return "invalid", None, {}, {}
    rows = evidence["classes"]
    if not isinstance(rows, list) or len(rows) > len(CLASSES):
        return "invalid", None, {}, {}
    indexed = {}
    for row in rows:
        if (
            not isinstance(row, dict)
            or set(row) - {"class_id", *RULES, *TIMES}
            or row.get("class_id") not in CLASSES
            or row["class_id"] in indexed
        ):
            return "invalid", None, {}, {}
        for field, options in RULES.items():
            value = row.get(field, UNKNOWN)
            if not isinstance(value, str) or (
                value != UNKNOWN and value not in options
            ):
                return "invalid", None, {}, {}
        for field in TIMES:
            if row.get(field) is not None:
                stamp = moment(row[field])
                if stamp is None or stamp > observed:
                    return "invalid", None, {}, {}
        indexed[row["class_id"]] = row
    if now - observed > EVIDENCE_MAX_AGE:
        return "stale", observed, revisions, {}
    return "current", observed, revisions, indexed


def observation(value, field):
    return {"state": value, "status": RULES[field].get(value, "NOT_RUN")}


def freshness(result, row, field, now, max_age):
    """A positive operation without a timestamp cannot prove freshness."""
    if result["status"] != "PASS":
        return result
    stamp = moment(row.get(field))
    if stamp is None:
        return {**result, "status": "NOT_RUN", "freshness": "unknown"}
    age = now - stamp
    return {
        **result,
        "status": "WARN" if age > max_age else "PASS",
        "freshness": "stale" if age > max_age else "current",
        "age_hours": age // dt.timedelta(hours=1),
    }


def assess_class(class_id, row, now):
    controls = {field: observation(row.get(field, UNKNOWN), field) for field in RULES}
    # For files stored directly on the NAS, native ZFS is the primary store.
    # Do not require a second Restic copy on the workstation.
    if class_id != "restic_system":
        for key in ("restic_client", "restic_snapshot", "restic_cadence"):
            controls[key] = {"state": "not_applicable", "status": "N_A"}
    for check, time_field, window in (
        ("restic_snapshot", "restic_snapshot_at", SNAPSHOT_MAX_AGE),
        ("snapshot", "snapshot_at", SNAPSHOT_MAX_AGE),
        ("copy_domain", "copy_at", COPY_MAX_AGE),
        ("restore", "restore_at", RESTORE_MAX_AGE),
    ):
        controls[check] = freshness(controls[check], row, time_field, now, window)
    # Replication is informational: S3 or another independent copy is valid.
    required = [
        item["status"]
        for key, item in controls.items()
        if key != "replication" and item["status"] != "N_A"
    ]
    return {
        "class_id": class_id,
        "storage": "restic_on_nas" if class_id == "restic_system" else "direct_nfs",
        "status": max(required, key=STATUSES.index),
        "controls": controls,
    }


# Fixed action IDs only. They are advice for a reviewed plan, never executable
# operations or authorization to mutate TrueNAS.
ACTIONS = {
    "scope": "reconcile_class_coverage",
    "restic_client": "review_restic_encryption",
    "restic_snapshot": "review_restic_repository",
    "restic_cadence": "review_restic_schedule",
    "transport": "review_encrypted_transport",
    "acl": "review_effective_acl",
    "snapshot": "review_snapshot_policy",
    "snapshot_cadence": "review_snapshot_schedule",
    "copy_domain": "plan_independent_copy",
    "copy_cadence": "review_copy_schedule",
    "copy_encryption": "review_copy_encryption",
    "copy_delete_protection": "verify_deletion_protection",
    "recovery_keys": "verify_independent_keys",
    "restore": "plan_isolated_restore",
}
MIGRATION_GATES = (
    "validate_target_quota_and_capacity",
    "validate_nfs_transport_acl_and_clients",
    "validate_independent_key_recovery",
    "validate_independent_copy_and_delete_denial",
    "validate_restore_integrity_and_rto",
    "retain_source_until_reviewed_acceptance",
)


def remediation(rows):
    plans = []
    for row in rows:
        actions, missing = [], []
        for field, check in row["controls"].items():
            if field == "replication" or check["status"] in ("PASS", "N_A"):
                continue
            if check["status"] == "NOT_RUN":
                missing.append(field)
                continue
            if field == "zfs_state":
                action = (
                    "prepare_separate_encrypted_dataset"
                    if check["state"] == "unencrypted"
                    else "verify_dataset_unlock_and_recovery"
                )
            elif field == "copy_domain" and check.get("freshness") == "stale":
                action = "review_independent_copy_freshness"
            else:
                action = ACTIONS[field]
            if field.startswith("restic_"):
                owner = "ansible-workstation"
            elif field in (
                "zfs_state",
                "snapshot",
                "snapshot_cadence",
                "transport",
                "acl",
            ):
                owner = "nabla-compose"
            elif row["class_id"] == "restic_system":
                owner = "workstation-and-compose"
            else:
                owner = "nabla-compose"
            actions.append({"check": field, "action": action, "owner": owner})
        plans.append(
            {
                "class_id": row["class_id"],
                "confirmed_gap_actions": actions,
                "missing_evidence": missing,
            }
        )
    return {
        "mode": "plan_only",
        "execution": "NOT_RUN",
        "authorization_required": True,
        "retain_source": True,
        "migration_gates": list(MIGRATION_GATES),
        "classes": plans,
    }


def project(evidence, now):
    state, observed, revisions, rows = validated(evidence, now)
    classes = [assess_class(key, rows.get(key, {}), now) for key in CLASSES]
    status = max((row["status"] for row in classes), key=STATUSES.index)
    return {
        "schema": REPORT_SCHEMA,
        "source": "provided_redacted_evidence",
        "evidence_state": state,
        "evidence_observed_at": observed.isoformat() if observed else None,
        "evidence_revisions": dict(revisions),
        "thresholds_hours": {
            "evidence": EVIDENCE_MAX_AGE // dt.timedelta(hours=1),
            "copy": COPY_MAX_AGE // dt.timedelta(hours=1),
            "snapshot": SNAPSHOT_MAX_AGE // dt.timedelta(hours=1),
            "restore": RESTORE_MAX_AGE // dt.timedelta(hours=1),
        },
        "status": status,
        "runtime_acceptance": "NOT_RUN",
        "classes": classes,
        "remediation": remediation(classes),
    }
