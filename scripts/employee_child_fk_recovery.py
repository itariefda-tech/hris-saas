#!/usr/bin/env python3
"""PII-safe Employee-child FK recovery preview and disposable rehearsal.

The preview command opens its source with SQLite immutable/query-only semantics. The
mutation commands are intentionally limited to bounded, disposable scenarios and
refuse to operate unless a matching preview manifest is supplied.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import tempfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any


IDENTITY_FIELDS = (
    ("national_id", "national_id_number", "ktp_number"),
    ("email", "personal_email", "email"),
    ("phone", "primary_phone", "no_hp"),
    ("birth_date", "birth_date", "date_of_birth"),
)

TABLE_SPECS: dict[str, tuple[str, ...]] = {
    "employee_personal_profiles": (),
    "employee_additional_profiles": (),
    "employee_payroll_finance_profiles": (),
    "employee_addresses": ("address_type",),
    "employee_bank_accounts": ("account_number",),
    "employee_certifications": ("certification_name", "certificate_number"),
    "employee_compliance_records": ("compliance_type", "document_number"),
    "employee_educations": (
        "education_level",
        "institution_name",
        "major",
        "graduation_year",
    ),
    "employee_emergency_contacts": ("priority_order", "full_name", "phone_number"),
    "employee_family_members": ("relationship", "full_name", "birth_date"),
}

ROW_METADATA_COLUMNS = {
    "id",
    "employee_id",
    "migration_source",
    "migration_notes",
    "created_at",
    "created_by_user_id",
    "updated_at",
    "updated_by_user_id",
    "approval_revision",
    "deleted_at",
    "deleted_by",
    "delete_reason",
}

HISTORY_IGNORED_JSON_KEYS = {
    "id",
    "employee_id",
    "employment_id",
    "created_at",
    "updated_at",
    "created_by_user_id",
    "updated_by_user_id",
}

ACTION_BY_CLASSIFICATION = {
    "exact_duplicate": "delete_exact_duplicate_candidate",
    "same_key_modified": "data_owner_conflict_review",
    "orphan_only_key": "data_owner_rekey_review",
    "ambiguous_key": "manual_identity_and_key_review",
}

SENSITIVE_COLUMNS: dict[str, tuple[str, ...]] = {
    "employees": ("name", "full_name", "email", "no_hp", "address", "ktp_number", "npwp_number"),
    "employee_personal_profiles": (
        "preferred_name",
        "personal_email",
        "primary_phone",
        "secondary_phone",
        "national_id_number",
        "tax_number",
    ),
    "employee_addresses": ("address_line", "postal_code"),
    "employee_bank_accounts": ("account_number", "account_holder_name"),
    "employee_certifications": ("certificate_number",),
    "employee_compliance_records": ("document_number",),
    "employee_emergency_contacts": ("full_name", "phone_number", "alternate_phone", "address"),
    "employee_family_members": ("full_name", "national_id_number", "phone_number"),
}


class RecoveryError(RuntimeError):
    pass


def _normalize(value: Any) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value or "").lower())


def _sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def connect_source(path: Path) -> sqlite3.Connection:
    resolved = path.resolve()
    connection = sqlite3.connect(resolved.as_uri() + "?immutable=1", uri=True)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA query_only = ON")
    if connection.execute("PRAGMA query_only").fetchone()[0] != 1:
        connection.close()
        raise RecoveryError("source database could not be forced to query_only")
    return connection


def connect_working(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    return connection


def _table_exists(connection: sqlite3.Connection, table: str) -> bool:
    return bool(
        connection.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone()
    )


def _columns(connection: sqlite3.Connection, table: str) -> list[str]:
    return [str(row[1]) for row in connection.execute(f'PRAGMA table_info("{table}")')]


def fk_state(connection: sqlite3.Connection) -> dict[str, Any]:
    rows = [tuple(row) for row in connection.execute("PRAGMA foreign_key_check")]
    serialized = "\n".join("|".join(str(value) for value in row) for row in sorted(rows))
    return {
        "count": len(rows),
        "unique_rows": len({(row[0], row[1]) for row in rows}),
        "fingerprint_sha256": _sha256_text(serialized),
        "groups": [
            {"table": table, "parent": parent, "count": count}
            for (table, parent), count in sorted(Counter((row[0], row[2]) for row in rows).items())
        ],
    }


def _wipe_boundaries(connection: sqlite3.Connection) -> list[str]:
    if not _table_exists(connection, "audit_logs"):
        return []
    values: list[str] = []
    rows = connection.execute(
        "SELECT created_at, details_json FROM audit_logs WHERE action='TENANT_WIPED' ORDER BY created_at"
    ).fetchall()
    for row in rows:
        try:
            details = json.loads(row["details_json"] or "{}")
        except (TypeError, json.JSONDecodeError):
            continue
        deleted = details.get("deleted_counts") if isinstance(details, dict) else None
        if isinstance(deleted, dict) and int(deleted.get("employees") or 0) > 0:
            values.append(str(row["created_at"]))
    return values


def _cohort(created_at: Any, boundaries: list[str]) -> str:
    value = str(created_at or "")
    for index, boundary in enumerate(boundaries, start=1):
        if value < boundary:
            return f"pre_employee_wipe_{index}"
    return "post_last_employee_wipe"


def build_identity_mapping(connection: sqlite3.Connection) -> tuple[dict[int, dict[str, Any]], dict[str, Any]]:
    orphan_rows = connection.execute(
        """
        SELECT p.*
        FROM employee_personal_profiles p
        LEFT JOIN employees e ON e.id=p.employee_id
        WHERE e.id IS NULL
        ORDER BY p.employee_id
        """
    ).fetchall()
    employees = connection.execute(
        "SELECT id, ktp_number, email, no_hp, date_of_birth FROM employees ORDER BY id"
    ).fetchall()
    boundaries = _wipe_boundaries(connection)
    mapping: dict[int, dict[str, Any]] = {}
    score_counts: Counter[int] = Counter()

    for orphan in orphan_rows:
        orphan_values = {
            label: _normalize(orphan[orphan_column])
            for label, orphan_column, _current_column in IDENTITY_FIELDS
        }
        candidates: list[tuple[int, int, list[str]]] = []
        for employee in employees:
            matched = [
                label
                for label, _orphan_column, current_column in IDENTITY_FIELDS
                if orphan_values[label]
                and _normalize(employee[current_column])
                and orphan_values[label] == _normalize(employee[current_column])
            ]
            candidates.append((len(matched), int(employee["id"]), matched))
        if not candidates:
            continue
        best_score = max(item[0] for item in candidates)
        best = [item for item in candidates if item[0] == best_score]
        second_score = max((item[0] for item in candidates if item[0] < best_score), default=0)
        if best_score < 2 or len(best) != 1:
            continue
        _score, current_id, matched_fields = best[0]
        old_id = int(orphan["employee_id"])
        mapping[old_id] = {
            "old_employee_id": old_id,
            "current_employee_id": current_id,
            "match_score": best_score,
            "score_margin": best_score - second_score,
            "matched_identity_fields": matched_fields,
            "cohort": _cohort(orphan["created_at"], boundaries),
        }
        score_counts[best_score] += 1

    reverse = Counter(item["current_employee_id"] for item in mapping.values())
    summary = {
        "orphan_personal_profiles": len(orphan_rows),
        "mapped_old_employee_ids": len(mapping),
        "distinct_current_employee_ids": len(reverse),
        "match_score_histogram": {str(key): value for key, value in sorted(score_counts.items())},
        "old_ids_per_current_histogram": {
            str(key): value for key, value in sorted(Counter(reverse.values()).items())
        },
        "unmapped_or_ambiguous": len(orphan_rows) - len(mapping),
        "employee_wipe_boundaries": boundaries,
    }
    return mapping, summary


def _payload(row: sqlite3.Row, columns: list[str]) -> tuple[str, ...]:
    return tuple(_normalize(row[column]) for column in columns)


def _natural_key(row: sqlite3.Row, columns: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(_normalize(row[column]) for column in columns) if columns else ("__singleton__",)


def classify_child_rows(
    connection: sqlite3.Connection,
    mapping: dict[int, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    entries: list[dict[str, Any]] = []
    table_summary: dict[str, Any] = {}
    totals: Counter[str] = Counter()

    for table, key_columns in TABLE_SPECS.items():
        if not _table_exists(connection, table):
            continue
        columns = _columns(connection, table)
        if "employee_id" not in columns or "id" not in columns:
            continue
        business_columns = [column for column in columns if column not in ROW_METADATA_COLUMNS]
        rows = connection.execute(
            f"""
            SELECT o.* FROM "{table}" o
            LEFT JOIN employees e ON e.id=o.employee_id
            WHERE e.id IS NULL
            ORDER BY o.id
            """
        ).fetchall()
        counts: Counter[str] = Counter()

        for orphan in rows:
            old_employee_id = int(orphan["employee_id"])
            identity = mapping.get(old_employee_id)
            if not identity:
                classification = "ambiguous_key"
                current_employee_id = None
                exact: list[sqlite3.Row] = []
                key_matches: list[sqlite3.Row] = []
            else:
                current_employee_id = int(identity["current_employee_id"])
                current_rows = connection.execute(
                    f'SELECT * FROM "{table}" WHERE employee_id=? ORDER BY id',
                    (current_employee_id,),
                ).fetchall()
                if "deleted_at" in columns:
                    current_rows = [row for row in current_rows if row["deleted_at"] is None]
                exact = [row for row in current_rows if _payload(row, business_columns) == _payload(orphan, business_columns)]
                orphan_key = _natural_key(orphan, key_columns)
                key_matches = [row for row in current_rows if _natural_key(row, key_columns) == orphan_key]
                if exact:
                    classification = "exact_duplicate"
                elif len(key_matches) == 1:
                    classification = "same_key_modified"
                elif len(key_matches) > 1:
                    classification = "ambiguous_key"
                else:
                    classification = "orphan_only_key"

            matched_rows = exact if exact else key_matches
            changed_fields: list[str] = []
            if classification == "same_key_modified" and matched_rows:
                changed_fields = [
                    column
                    for column in business_columns
                    if _normalize(orphan[column]) != _normalize(matched_rows[0][column])
                ]
            natural_key_digest = _sha256_text(
                json.dumps(_natural_key(orphan, key_columns), separators=(",", ":"))
            )
            business_payload_digest = _sha256_text(
                json.dumps(_payload(orphan, business_columns), separators=(",", ":"))
            )
            entry = {
                "table": table,
                "source_row_id": int(orphan["id"]),
                "old_employee_id": old_employee_id,
                "current_employee_id": current_employee_id,
                "classification": classification,
                "proposed_action": ACTION_BY_CLASSIFICATION[classification],
                "natural_key_digest": natural_key_digest,
                "business_payload_digest": business_payload_digest,
                "matched_current_row_ids": [int(row["id"]) for row in matched_rows],
                "changed_field_names": changed_fields,
            }
            entries.append(entry)
            counts[classification] += 1
            totals[classification] += 1

        table_summary[table] = {"rows": len(rows), **dict(sorted(counts.items()))}

    return entries, {"tables": table_summary, "totals": dict(sorted(totals.items()))}


def _scrub_history_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _scrub_history_json(item)
            for key, item in sorted(value.items())
            if key not in HISTORY_IGNORED_JSON_KEYS
        }
    if isinstance(value, list):
        return [_scrub_history_json(item) for item in value]
    return value


def _history_json(value: Any) -> Any:
    try:
        return _scrub_history_json(json.loads(value or "{}"))
    except (TypeError, json.JSONDecodeError):
        return {"unparseable": True}


def classify_history_rows(
    connection: sqlite3.Connection,
    mapping: dict[int, dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    if not _table_exists(connection, "employee_employment_histories"):
        return [], {"rows": 0}
    rows = connection.execute(
        """
        SELECT h.*
        FROM employee_employment_histories h
        LEFT JOIN employees e ON e.id=h.employee_id
        LEFT JOIN employee_employments m ON m.id=h.employment_id
        WHERE e.id IS NULL OR m.id IS NULL
        ORDER BY h.id
        """
    ).fetchall()
    entries: list[dict[str, Any]] = []
    classifications: Counter[str] = Counter()
    change_types: Counter[str] = Counter()

    for history in rows:
        old_employee_id = int(history["employee_id"])
        identity = mapping.get(old_employee_id)
        current_employee_id = int(identity["current_employee_id"]) if identity else None
        current_employment_ids: list[int] = []
        current_histories: list[sqlite3.Row] = []
        if current_employee_id is not None:
            current_employment_ids = [
                int(row["id"])
                for row in connection.execute(
                    """
                    SELECT id FROM employee_employments
                    WHERE employee_id=? AND deleted_at IS NULL
                    ORDER BY id
                    """,
                    (current_employee_id,),
                ).fetchall()
            ]
            current_histories = connection.execute(
                "SELECT * FROM employee_employment_histories WHERE employee_id=? ORDER BY id",
                (current_employee_id,),
            ).fetchall()
        signature = (
            str(history["change_type"] or ""),
            _history_json(history["before_json"]),
            _history_json(history["after_json"]),
        )
        semantic_matches = [
            row
            for row in current_histories
            if (
                str(row["change_type"] or ""),
                _history_json(row["before_json"]),
                _history_json(row["after_json"]),
            )
            == signature
        ]
        classification = "semantic_duplicate" if semantic_matches else "history_policy_required"
        entries.append(
            {
                "table": "employee_employment_histories",
                "source_row_id": int(history["id"]),
                "old_employee_id": old_employee_id,
                "current_employee_id": current_employee_id,
                "old_employment_id": int(history["employment_id"]) if history["employment_id"] is not None else None,
                "current_employment_ids": current_employment_ids,
                "change_type": str(history["change_type"] or ""),
                "classification": classification,
                "proposed_action": (
                    "delete_semantic_duplicate_candidate"
                    if classification == "semantic_duplicate"
                    else "data_owner_history_preservation_review"
                ),
                "matched_current_history_row_ids": [int(row["id"]) for row in semantic_matches],
                "snapshot_digest": _sha256_text(
                    json.dumps(signature, sort_keys=True, separators=(",", ":"), default=str)
                ),
            }
        )
        classifications[classification] += 1
        change_types[str(history["change_type"] or "")] += 1

    return entries, {
        "rows": len(rows),
        "classifications": dict(sorted(classifications.items())),
        "change_types": dict(sorted(change_types.items())),
    }


def _active_employment_summary(
    connection: sqlite3.Connection,
    mapping: dict[int, dict[str, Any]],
) -> dict[str, int]:
    histogram: Counter[int] = Counter()
    for current_id in sorted({item["current_employee_id"] for item in mapping.values()}):
        count = connection.execute(
            "SELECT COUNT(*) FROM employee_employments WHERE employee_id=? AND deleted_at IS NULL",
            (current_id,),
        ).fetchone()[0]
        histogram[int(count)] += 1
    return {str(key): value for key, value in sorted(histogram.items())}


def _assert_no_raw_sensitive_values(connection: sqlite3.Connection, manifest: dict[str, Any]) -> None:
    serialized = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    for table, requested_columns in SENSITIVE_COLUMNS.items():
        if not _table_exists(connection, table):
            continue
        available = [column for column in requested_columns if column in _columns(connection, table)]
        if not available:
            continue
        selected_columns = ", ".join(f'"{column}"' for column in available)
        rows = connection.execute(
            f'SELECT {selected_columns} FROM "{table}"'
        ).fetchall()
        for row in rows:
            for column in available:
                value = row[column]
                if not isinstance(value, str) or len(value.strip()) < 5:
                    continue
                if json.dumps(value.strip(), ensure_ascii=True) in serialized:
                    raise RecoveryError(f"manifest leaked a raw sensitive value from {table}.{column}")


def build_manifest(database: Path) -> dict[str, Any]:
    connection = connect_source(database)
    try:
        integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        state = fk_state(connection)
        mapping, mapping_summary = build_identity_mapping(connection)
        child_rows, child_summary = classify_child_rows(connection, mapping)
        history_rows, history_summary = classify_history_rows(connection, mapping)
        manifest = {
            "manifest_version": 1,
            "source": {
                "database_filename": database.name,
                "database_sha256": file_sha256(database),
                "integrity_check": integrity,
                "foreign_keys": state,
            },
            "identity_mapping_summary": mapping_summary,
            "active_employment_count_histogram": _active_employment_summary(connection, mapping),
            "identity_mappings": [mapping[key] for key in sorted(mapping)],
            "child_summary": child_summary,
            "child_rows": child_rows,
            "history_summary": history_summary,
            "history_rows": history_rows,
            "decision_gates": {
                "exact_duplicate": "technical_candidate_only",
                "same_key_modified": "data_owner_required",
                "orphan_only_key": "data_owner_required",
                "ambiguous_key": "manual_resolution_required",
                "history_policy_required": "data_owner_and_audit_policy_required",
            },
            "raw_sensitive_values_included": False,
        }
        _assert_no_raw_sensitive_values(connection, manifest)
    finally:
        connection.close()
    serialized = json.dumps(manifest, sort_keys=True, separators=(",", ":"))
    manifest["manifest_sha256"] = _sha256_text(serialized)
    return manifest


def validate_expected(
    manifest: dict[str, Any],
    *,
    expected_fk_count: int | None = None,
    expected_fk_fingerprint: str | None = None,
    expected_mapped_old_ids: int | None = None,
    expected_current_ids: int | None = None,
) -> None:
    source = manifest["source"]
    mapping = manifest["identity_mapping_summary"]
    checks = (
        (expected_fk_count, source["foreign_keys"]["count"], "foreign-key count"),
        (expected_fk_fingerprint, source["foreign_keys"]["fingerprint_sha256"], "foreign-key fingerprint"),
        (expected_mapped_old_ids, mapping["mapped_old_employee_ids"], "mapped old Employee count"),
        (expected_current_ids, mapping["distinct_current_employee_ids"], "distinct current Employee count"),
    )
    for expected, actual, label in checks:
        if expected is not None and expected != actual:
            raise RecoveryError(f"{label} mismatch: expected={expected}, actual={actual}")


def write_private_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    descriptor, temporary_name = tempfile.mkstemp(prefix=path.name + ".", dir=path.parent)
    try:
        os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, sort_keys=True)
            handle.write("\n")
        os.replace(temporary_name, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def load_manifest(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        manifest = json.load(handle)
    expected_digest = manifest.pop("manifest_sha256", None)
    actual_digest = _sha256_text(json.dumps(manifest, sort_keys=True, separators=(",", ":")))
    manifest["manifest_sha256"] = expected_digest
    if not expected_digest or expected_digest != actual_digest:
        raise RecoveryError("manifest digest mismatch")
    return manifest


def _mapped_current_fingerprint(connection: sqlite3.Connection, manifest: dict[str, Any]) -> str:
    employee_ids = sorted({int(item["current_employee_id"]) for item in manifest["identity_mappings"]})
    tables = ["employees", "employee_employments", *TABLE_SPECS]
    values: list[Any] = []
    for table in tables:
        if not _table_exists(connection, table):
            continue
        columns = _columns(connection, table)
        employee_column = "id" if table == "employees" else "employee_id"
        if employee_column not in columns:
            continue
        placeholders = ",".join("?" for _ in employee_ids)
        rows = connection.execute(
            f'SELECT * FROM "{table}" WHERE "{employee_column}" IN ({placeholders}) ORDER BY id',
            tuple(employee_ids),
        ).fetchall()
        values.append(
            {
                "table": table,
                "rows": [[row[column] for column in columns] for row in rows],
            }
        )
    return _sha256_text(json.dumps(values, sort_keys=True, separators=(",", ":"), default=str))


def _verify_working_source(connection: sqlite3.Connection, database: Path, manifest: dict[str, Any]) -> dict[str, Any]:
    if file_sha256(database) != manifest["source"]["database_sha256"]:
        raise RecoveryError("working database checksum does not match manifest source")
    state = fk_state(connection)
    expected = manifest["source"]["foreign_keys"]
    if state["count"] != expected["count"] or state["fingerprint_sha256"] != expected["fingerprint_sha256"]:
        raise RecoveryError("working database FK baseline does not match manifest source")
    return state


def rehearse_exact_duplicates(
    database: Path,
    manifest: dict[str, Any],
    *,
    rollback: bool,
    disposable_copy_confirmed: bool = False,
) -> dict[str, Any]:
    if not disposable_copy_confirmed:
        raise RecoveryError("disposable-copy confirmation is required")
    connection = connect_working(database)
    try:
        before_state = _verify_working_source(connection, database, manifest)
        before_current = _mapped_current_fingerprint(connection, manifest)
        candidates = [
            row for row in manifest["child_rows"] if row["classification"] == "exact_duplicate"
        ]
        deleted: Counter[str] = Counter()
        connection.execute("BEGIN IMMEDIATE")
        for row in candidates:
            cursor = connection.execute(
                f'DELETE FROM "{row["table"]}" WHERE id=? AND employee_id=?',
                (int(row["source_row_id"]), int(row["old_employee_id"])),
            )
            if cursor.rowcount != 1:
                raise RecoveryError(
                    f'bounded delete mismatch for {row["table"]} row {row["source_row_id"]}'
                )
            deleted[row["table"]] += 1
        in_transaction_state = fk_state(connection)
        if rollback:
            connection.rollback()
        else:
            connection.commit()
        after_state = fk_state(connection)
        after_integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        after_current = _mapped_current_fingerprint(connection, manifest)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    expected_in_transaction_count = before_state["count"] - len(candidates)
    if in_transaction_state["count"] != expected_in_transaction_count:
        raise RecoveryError(
            "exact-duplicate rehearsal produced unexpected FK delta: "
            f"expected={expected_in_transaction_count}, actual={in_transaction_state['count']}"
        )
    expected_after = before_state if rollback else in_transaction_state
    if after_state["count"] != expected_after["count"] or after_state["fingerprint_sha256"] != expected_after["fingerprint_sha256"]:
        raise RecoveryError("rollback/commit postflight does not match expected FK state")
    if after_integrity != "ok":
        raise RecoveryError(f"rehearsal integrity_check failed: {after_integrity}")
    if before_current != after_current:
        raise RecoveryError("current Employee aggregate fingerprint changed")

    result = {
        "scenario": "exact_duplicate_rollback" if rollback else "exact_duplicate_commit",
        "source_manifest_sha256": manifest["manifest_sha256"],
        "candidate_rows": len(candidates),
        "deleted_by_table": dict(sorted(deleted.items())),
        "before_fk": before_state,
        "in_transaction_fk": in_transaction_state,
        "after_fk": after_state,
        "integrity_check": after_integrity,
        "current_employee_aggregate_unchanged": before_current == after_current,
        "transaction_rolled_back": rollback,
    }
    result["result_sha256"] = _sha256_text(
        json.dumps(result, sort_keys=True, separators=(",", ":"))
    )
    return result


def rehearse_orphan_only_merge_rollback(
    database: Path,
    manifest: dict[str, Any],
    *,
    disposable_copy_confirmed: bool = False,
) -> dict[str, Any]:
    if not disposable_copy_confirmed:
        raise RecoveryError("disposable-copy confirmation is required")
    connection = connect_working(database)
    try:
        before_state = _verify_working_source(connection, database, manifest)
        before_current = _mapped_current_fingerprint(connection, manifest)
        exact_candidates = [
            row for row in manifest["child_rows"] if row["classification"] == "exact_duplicate"
        ]
        orphan_candidates = [
            row for row in manifest["child_rows"] if row["classification"] == "orphan_only_key"
        ]
        groups: dict[tuple[str, int, str], list[dict[str, Any]]] = defaultdict(list)
        for row in orphan_candidates:
            key = (str(row["table"]), int(row["current_employee_id"]), str(row["natural_key_digest"]))
            groups[key].append(row)
        conflicting_groups = [
            rows for rows in groups.values() if len({row["business_payload_digest"] for row in rows}) != 1
        ]
        if conflicting_groups:
            raise RecoveryError(
                f"orphan-only candidate groups contain {len(conflicting_groups)} payload conflicts"
            )

        exact_deleted: Counter[str] = Counter()
        rekeyed: Counter[str] = Counter()
        redundant_deleted: Counter[str] = Counter()
        connection.execute("BEGIN IMMEDIATE")
        for row in exact_candidates:
            cursor = connection.execute(
                f'DELETE FROM "{row["table"]}" WHERE id=? AND employee_id=?',
                (int(row["source_row_id"]), int(row["old_employee_id"])),
            )
            if cursor.rowcount != 1:
                raise RecoveryError("exact candidate changed before orphan-only rehearsal")
            exact_deleted[row["table"]] += 1

        for (table, current_employee_id, _digest), rows in sorted(groups.items()):
            ordered = sorted(rows, key=lambda row: int(row["source_row_id"]))
            representative = ordered[0]
            cursor = connection.execute(
                f'UPDATE "{table}" SET employee_id=? WHERE id=? AND employee_id=?',
                (
                    current_employee_id,
                    int(representative["source_row_id"]),
                    int(representative["old_employee_id"]),
                ),
            )
            if cursor.rowcount != 1:
                raise RecoveryError("orphan-only representative changed before bounded rekey")
            rekeyed[table] += 1
            for duplicate in ordered[1:]:
                cursor = connection.execute(
                    f'DELETE FROM "{table}" WHERE id=? AND employee_id=?',
                    (int(duplicate["source_row_id"]), int(duplicate["old_employee_id"])),
                )
                if cursor.rowcount != 1:
                    raise RecoveryError("orphan-only duplicate changed before bounded delete")
                redundant_deleted[table] += 1

        in_transaction_state = fk_state(connection)
        in_transaction_integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        connection.rollback()
        after_state = fk_state(connection)
        after_integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        after_current = _mapped_current_fingerprint(connection, manifest)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    expected_in_transaction_count = (
        before_state["count"] - len(exact_candidates) - len(orphan_candidates)
    )
    if in_transaction_state["count"] != expected_in_transaction_count:
        raise RecoveryError(
            "orphan-only rehearsal produced unexpected FK delta: "
            f"expected={expected_in_transaction_count}, actual={in_transaction_state['count']}"
        )
    if in_transaction_integrity != "ok" or after_integrity != "ok":
        raise RecoveryError("orphan-only rehearsal integrity_check failed")
    if after_state != before_state:
        raise RecoveryError("orphan-only rehearsal rollback did not restore FK baseline")
    if after_current != before_current:
        raise RecoveryError("orphan-only rehearsal rollback changed current Employee aggregate")

    result = {
        "scenario": "orphan_only_deduplicated_merge_rollback",
        "source_manifest_sha256": manifest["manifest_sha256"],
        "exact_duplicate_rows_deleted_in_transaction": len(exact_candidates),
        "orphan_only_source_rows": len(orphan_candidates),
        "orphan_only_target_key_groups": len(groups),
        "orphan_only_rows_rekeyed": sum(rekeyed.values()),
        "orphan_only_redundant_rows_deleted": sum(redundant_deleted.values()),
        "rekeyed_by_table": dict(sorted(rekeyed.items())),
        "redundant_deleted_by_table": dict(sorted(redundant_deleted.items())),
        "before_fk": before_state,
        "in_transaction_fk": in_transaction_state,
        "after_fk": after_state,
        "in_transaction_integrity_check": in_transaction_integrity,
        "after_integrity_check": after_integrity,
        "current_employee_aggregate_restored": after_current == before_current,
        "transaction_rolled_back": True,
        "business_approval_granted": False,
    }
    result["result_sha256"] = _sha256_text(
        json.dumps(result, sort_keys=True, separators=(",", ":"))
    )
    return result


def _rewrite_history_snapshot(
    raw_value: Any,
    *,
    old_employee_id: int,
    current_employee_id: int,
    old_employment_id: int | None,
    current_employment_id: int,
    employee_mapping: dict[int, int],
) -> tuple[str, int]:
    try:
        document = json.loads(raw_value or "{}")
    except (TypeError, json.JSONDecodeError) as exc:
        raise RecoveryError("history snapshot is not valid JSON") from exc
    if not isinstance(document, dict):
        raise RecoveryError("history snapshot must be a JSON object")
    rewrites = 0
    for key in ("employee_id", "supervisor_employee_id", "manager_employee_id"):
        value = document.get(key)
        if value is None:
            continue
        try:
            numeric = int(value)
        except (TypeError, ValueError):
            continue
        replacement = employee_mapping.get(numeric)
        if key == "employee_id" and numeric == old_employee_id:
            replacement = current_employee_id
        if replacement is not None and replacement != numeric:
            document[key] = replacement
            rewrites += 1
    for key in ("id", "employment_id"):
        if key not in document or old_employment_id is None:
            continue
        try:
            numeric = int(document[key])
        except (TypeError, ValueError):
            continue
        if numeric == old_employment_id and numeric != current_employment_id:
            document[key] = current_employment_id
            rewrites += 1
    return json.dumps(document, sort_keys=True, separators=(",", ":")), rewrites


def rehearse_history_rekey_rollback(
    database: Path,
    manifest: dict[str, Any],
    *,
    disposable_copy_confirmed: bool = False,
) -> dict[str, Any]:
    if not disposable_copy_confirmed:
        raise RecoveryError("disposable-copy confirmation is required")
    connection = connect_working(database)
    try:
        before_state = _verify_working_source(connection, database, manifest)
        before_current = _mapped_current_fingerprint(connection, manifest)
        candidates = [
            row
            for row in manifest["history_rows"]
            if row["classification"] == "history_policy_required"
        ]
        employee_mapping = {
            int(row["old_employee_id"]): int(row["current_employee_id"])
            for row in manifest["identity_mappings"]
        }
        rewritten_fields = 0
        connection.execute("BEGIN IMMEDIATE")
        for row in candidates:
            current_employment_ids = [int(value) for value in row["current_employment_ids"]]
            if len(current_employment_ids) != 1:
                raise RecoveryError("history candidate does not have exactly one current Employment")
            source = connection.execute(
                "SELECT * FROM employee_employment_histories WHERE id=? AND employee_id=? AND employment_id=?",
                (
                    int(row["source_row_id"]),
                    int(row["old_employee_id"]),
                    int(row["old_employment_id"]),
                ),
            ).fetchone()
            if not source:
                raise RecoveryError("history candidate changed before bounded rekey")
            current_employment_id = current_employment_ids[0]
            before_json, before_rewrites = _rewrite_history_snapshot(
                source["before_json"],
                old_employee_id=int(row["old_employee_id"]),
                current_employee_id=int(row["current_employee_id"]),
                old_employment_id=int(row["old_employment_id"]),
                current_employment_id=current_employment_id,
                employee_mapping=employee_mapping,
            )
            after_json, after_rewrites = _rewrite_history_snapshot(
                source["after_json"],
                old_employee_id=int(row["old_employee_id"]),
                current_employee_id=int(row["current_employee_id"]),
                old_employment_id=int(row["old_employment_id"]),
                current_employment_id=current_employment_id,
                employee_mapping=employee_mapping,
            )
            cursor = connection.execute(
                """
                UPDATE employee_employment_histories
                SET employee_id=?, employment_id=?, before_json=?, after_json=?
                WHERE id=? AND employee_id=? AND employment_id=?
                """,
                (
                    int(row["current_employee_id"]),
                    current_employment_id,
                    before_json,
                    after_json,
                    int(row["source_row_id"]),
                    int(row["old_employee_id"]),
                    int(row["old_employment_id"]),
                ),
            )
            if cursor.rowcount != 1:
                raise RecoveryError("bounded history update did not affect exactly one row")
            rewritten_fields += before_rewrites + after_rewrites

        in_transaction_state = fk_state(connection)
        in_transaction_integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        connection.rollback()
        after_state = fk_state(connection)
        after_integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        after_current = _mapped_current_fingerprint(connection, manifest)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

    expected_in_transaction_count = before_state["count"] - (2 * len(candidates))
    if in_transaction_state["count"] != expected_in_transaction_count:
        raise RecoveryError(
            "history rehearsal produced unexpected FK delta: "
            f"expected={expected_in_transaction_count}, actual={in_transaction_state['count']}"
        )
    if in_transaction_integrity != "ok" or after_integrity != "ok":
        raise RecoveryError("history rehearsal integrity_check failed")
    if after_state != before_state:
        raise RecoveryError("history rehearsal rollback did not restore FK baseline")
    if after_current != before_current:
        raise RecoveryError("history rehearsal rollback changed current Employee aggregate")

    result = {
        "scenario": "history_rekey_and_snapshot_rewrite_rollback",
        "source_manifest_sha256": manifest["manifest_sha256"],
        "history_rows_rekeyed_in_transaction": len(candidates),
        "snapshot_identity_fields_rewritten": rewritten_fields,
        "before_fk": before_state,
        "in_transaction_fk": in_transaction_state,
        "after_fk": after_state,
        "in_transaction_integrity_check": in_transaction_integrity,
        "after_integrity_check": after_integrity,
        "current_employee_aggregate_restored": after_current == before_current,
        "transaction_rolled_back": True,
        "business_approval_granted": False,
    }
    result["result_sha256"] = _sha256_text(
        json.dumps(result, sort_keys=True, separators=(",", ":"))
    )
    return result


def _print_preview_summary(manifest: dict[str, Any]) -> None:
    print("integrity", manifest["source"]["integrity_check"])
    print("fk_count", manifest["source"]["foreign_keys"]["count"])
    print("fk_fingerprint", manifest["source"]["foreign_keys"]["fingerprint_sha256"])
    print("mapped_old_employee_ids", manifest["identity_mapping_summary"]["mapped_old_employee_ids"])
    print("distinct_current_employee_ids", manifest["identity_mapping_summary"]["distinct_current_employee_ids"])
    print("child_classifications", json.dumps(manifest["child_summary"]["totals"], sort_keys=True))
    print("history_classifications", json.dumps(manifest["history_summary"]["classifications"], sort_keys=True))
    print("manifest_sha256", manifest["manifest_sha256"])


def validate_disposable_target(
    database: Path,
    source_database: Path,
    manifest: dict[str, Any],
    *,
    confirmed: bool,
) -> None:
    if not confirmed:
        raise RecoveryError("pass --confirm-disposable-copy for any rehearsal mutation")
    if database.is_symlink() or source_database.is_symlink():
        raise RecoveryError("symlink database paths are not allowed")
    database = database.resolve()
    source_database = source_database.resolve()
    if not database.is_file() or not source_database.is_file():
        raise RecoveryError("source and disposable database files must exist")
    if os.path.samefile(database, source_database):
        raise RecoveryError("rehearsal target must not be the source database or a hardlink")
    forbidden_roots = (Path("/data"), Path("/opt/hris-saas-data"))
    for root in forbidden_roots:
        try:
            database.relative_to(root)
        except ValueError:
            continue
        raise RecoveryError(f"rehearsal target is inside forbidden production data root {root}")
    if file_sha256(source_database) != manifest["source"]["database_sha256"]:
        raise RecoveryError("declared source database does not match the manifest")
    if file_sha256(database) != manifest["source"]["database_sha256"]:
        raise RecoveryError("disposable database is not an exact source copy")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    preview = subparsers.add_parser("preview", help="build a query-only PII-safe recovery manifest")
    preview.add_argument("--database", type=Path, required=True)
    preview.add_argument("--manifest", type=Path, required=True)
    preview.add_argument("--expected-fk-count", type=int)
    preview.add_argument("--expected-fk-fingerprint")
    preview.add_argument("--expected-mapped-old-ids", type=int)
    preview.add_argument("--expected-current-ids", type=int)

    for command in (
        "commit-exact",
        "rollback-exact",
        "rollback-orphan-only",
        "rollback-history",
    ):
        rehearsal = subparsers.add_parser(command, help=f"run {command} on a disposable database copy")
        rehearsal.add_argument("--database", type=Path, required=True)
        rehearsal.add_argument("--source-database", type=Path, required=True)
        rehearsal.add_argument("--manifest", type=Path, required=True)
        rehearsal.add_argument("--result", type=Path, required=True)
        rehearsal.add_argument("--confirm-disposable-copy", action="store_true")

    args = parser.parse_args()
    if args.command == "preview":
        manifest = build_manifest(args.database)
        validate_expected(
            manifest,
            expected_fk_count=args.expected_fk_count,
            expected_fk_fingerprint=args.expected_fk_fingerprint,
            expected_mapped_old_ids=args.expected_mapped_old_ids,
            expected_current_ids=args.expected_current_ids,
        )
        write_private_json(args.manifest, manifest)
        _print_preview_summary(manifest)
        return 0

    manifest = load_manifest(args.manifest)
    validate_disposable_target(
        args.database,
        args.source_database,
        manifest,
        confirmed=args.confirm_disposable_copy,
    )
    if args.command == "rollback-orphan-only":
        result = rehearse_orphan_only_merge_rollback(
            args.database,
            manifest,
            disposable_copy_confirmed=True,
        )
    elif args.command == "rollback-history":
        result = rehearse_history_rekey_rollback(
            args.database,
            manifest,
            disposable_copy_confirmed=True,
        )
    else:
        result = rehearse_exact_duplicates(
            args.database,
            manifest,
            rollback=args.command == "rollback-exact",
            disposable_copy_confirmed=True,
        )
    write_private_json(args.result, result)
    print("scenario", result["scenario"])
    print(
        "candidate_rows",
        result.get(
            "candidate_rows",
            result.get("orphan_only_source_rows", result.get("history_rows_rekeyed_in_transaction")),
        ),
    )
    print("before_fk_count", result["before_fk"]["count"])
    print("in_transaction_fk_count", result["in_transaction_fk"]["count"])
    print("after_fk_count", result["after_fk"]["count"])
    print("integrity", result.get("integrity_check", result.get("after_integrity_check")))
    print(
        "current_employee_aggregate_unchanged",
        result.get(
            "current_employee_aggregate_unchanged",
            result.get("current_employee_aggregate_restored"),
        ),
    )
    print("result_sha256", result["result_sha256"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
