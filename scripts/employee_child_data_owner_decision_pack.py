#!/usr/bin/env python3
"""Build and validate a controlled Employee-child data-owner decision pack.

The generated workbook is intentionally private because it contains the minimum raw
Employee data needed by an authorized data owner. Its companion manifest contains no
raw database values. Every review row is bound to a digest of the displayed evidence,
so the validator rejects edited evidence, missing rows, duplicate rows, invalid
choices, and selections outside the generated candidate set.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import tempfile
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

try:
    from scripts.employee_child_fk_recovery import (
        ROW_METADATA_COLUMNS,
        TABLE_SPECS,
        RecoveryError,
        _assert_no_raw_sensitive_values,
        _columns,
        _table_exists,
        connect_source,
        file_sha256,
        fk_state,
        load_manifest,
        write_private_json,
    )
except ModuleNotFoundError:  # pragma: no cover - direct execution from scripts/
    from employee_child_fk_recovery import (  # type: ignore
        ROW_METADATA_COLUMNS,
        TABLE_SPECS,
        RecoveryError,
        _assert_no_raw_sensitive_values,
        _columns,
        _table_exists,
        connect_source,
        file_sha256,
        fk_state,
        load_manifest,
        write_private_json,
    )


PACK_VERSION = 1

MODIFIED_CHOICES = (
    "KEEP_CURRENT",
    "RESTORE_HISTORICAL_VARIANT",
    "MANUAL_FIELD_MERGE",
    "DEFER",
)
ORPHAN_CHOICES = ("RESTORE", "DO_NOT_RESTORE", "DEFER")
AMBIGUOUS_CHOICES = (
    "MATCH_CURRENT_ROW_FOR_REVIEW",
    "RESTORE_AS_ADDITIONAL_RECORD",
    "DO_NOT_RESTORE",
    "DEFER",
)
HISTORY_CHOICES = (
    "PRESERVE_REKEY_AND_REWRITE_SNAPSHOT",
    "KEEP_ORPHANED_HOLD",
    "DELETE_HISTORY",
    "DEFER",
)

TABLE_LABELS = {
    "employee_personal_profiles": "Personal profile",
    "employee_additional_profiles": "Additional profile",
    "employee_payroll_finance_profiles": "Payroll & finance profile",
    "employee_addresses": "Address",
    "employee_bank_accounts": "Bank account",
    "employee_certifications": "Certification",
    "employee_compliance_records": "Compliance",
    "employee_educations": "Education",
    "employee_emergency_contacts": "Emergency contact",
    "employee_family_members": "Family member",
}

EDITABLE_HEADERS = {
    "decision",
    "selected_variant_digest",
    "selected_current_row_id",
    "rationale",
    "reviewer",
    "decision_date",
}

SHEET_MODIFIED = "Modified"
SHEET_ORPHAN = "Orphan-only"
SHEET_AMBIGUOUS = "Ambiguous"
SHEET_HISTORY_POLICY = "History policy"
SHEET_HISTORY_INVENTORY = "History inventory"
SHEET_CONTROL = "_Control"
SHEET_OPTIONS = "_Options"


class DecisionPackError(RecoveryError):
    pass


def _canonical_digest(value: Any) -> str:
    serialized = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


def _json_value(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"binary_sha256": hashlib.sha256(value).hexdigest(), "bytes": len(value)}
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _json_text(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _excel_safe(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (dict, list, tuple)):
        text = _json_text(value)
    elif isinstance(value, (date, datetime)):
        text = value.isoformat()
    else:
        text = str(value)
    if text.startswith(("=", "+", "-", "@")):
        return "'" + text
    if len(text) > 32700:
        raise DecisionPackError("workbook evidence exceeds the safe Excel cell limit")
    return text


def _business_columns(connection: Any, table: str) -> list[str]:
    return [column for column in _columns(connection, table) if column not in ROW_METADATA_COLUMNS]


def _row(connection: Any, table: str, row_id: int, employee_id: int | None = None) -> Any:
    sql = f'SELECT * FROM "{table}" WHERE id=?'
    params: tuple[Any, ...] = (row_id,)
    if employee_id is not None:
        sql += " AND employee_id=?"
        params = (row_id, employee_id)
    row = connection.execute(sql, params).fetchone()
    if not row:
        raise DecisionPackError(f"manifest row is absent: {table}#{row_id}")
    return row


def _payload(row: Any, columns: Iterable[str]) -> dict[str, Any]:
    return {column: _json_value(row[column]) for column in columns}


def _employee_label(connection: Any, employee_id: int | None) -> dict[str, Any]:
    if employee_id is None:
        return {"employee_id": "", "employee_number": "", "employee_name": "UNRESOLVED"}
    row = connection.execute("SELECT * FROM employees WHERE id=?", (employee_id,)).fetchone()
    if not row:
        raise DecisionPackError(f"current Employee is absent: {employee_id}")
    columns = set(row.keys())
    employee_number = row["employee_number"] if "employee_number" in columns else ""
    return {
        "employee_id": employee_id,
        "employee_number": employee_number or "",
        "employee_name": (
            (row["full_name"] if "full_name" in columns else None)
            or (row["name"] if "name" in columns else None)
            or ""
        ),
    }


def _mapping_by_old_id(manifest: dict[str, Any]) -> dict[int, dict[str, Any]]:
    return {int(item["old_employee_id"]): item for item in manifest["identity_mappings"]}


def _evidence_digest(evidence: dict[str, Any]) -> str:
    return _canonical_digest({key: _excel_safe(value) for key, value in evidence.items()})


def _record_token(
    recovery_manifest_sha256: str,
    kind: str,
    decision_id: str,
    evidence_sha256: str,
) -> str:
    return _canonical_digest(
        {
            "decision_id": decision_id,
            "evidence_sha256": evidence_sha256,
            "kind": kind,
            "recovery_manifest_sha256": recovery_manifest_sha256,
        }
    )


def _group_child_rows(rows: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    groups: dict[tuple[str, int | None, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = (str(row["table"]), row["current_employee_id"], str(row["natural_key_digest"]))
        groups[key].append(row)
    return [
        sorted(group, key=lambda item: int(item["source_row_id"]))
        for _key, group in sorted(groups.items(), key=lambda item: item[0])
    ]


def _modified_reviews(
    connection: Any,
    manifest: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = [row for row in manifest["child_rows"] if row["classification"] == "same_key_modified"]
    mappings = _mapping_by_old_id(manifest)
    workbook_rows: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    for index, group in enumerate(_group_child_rows(rows), start=1):
        decision_id = f"MOD-{index:04d}"
        first = group[0]
        table = str(first["table"])
        current_employee_id = int(first["current_employee_id"])
        key_columns = TABLE_SPECS[table]
        business_columns = _business_columns(connection, table)
        changed_fields = sorted({field for item in group for field in item["changed_field_names"]})
        source_rows = [
            _row(connection, table, int(item["source_row_id"]), int(item["old_employee_id"]))
            for item in group
        ]
        current_row_ids = sorted({int(value) for item in group for value in item["matched_current_row_ids"]})
        if len(current_row_ids) != 1:
            raise DecisionPackError(f"modified group {decision_id} does not have one current row")
        current = _row(connection, table, current_row_ids[0], current_employee_id)

        variant_groups: dict[str, list[tuple[dict[str, Any], Any]]] = defaultdict(list)
        for item, source in zip(group, source_rows):
            variant_groups[str(item["business_payload_digest"])].append((item, source))
        variants = []
        for digest, items in sorted(variant_groups.items()):
            representative = items[0][1]
            variants.append(
                {
                    "variant_digest": digest,
                    "source_row_ids": [int(item[0]["source_row_id"]) for item in items],
                    "old_employee_ids": [int(item[0]["old_employee_id"]) for item in items],
                    "cohorts": sorted(
                        {
                            str(mappings[int(item[0]["old_employee_id"])]["cohort"])
                            for item in items
                        }
                    ),
                    "changed_values": _payload(representative, changed_fields),
                }
            )
        employee = _employee_label(connection, current_employee_id)
        evidence = {
            "decision_id": decision_id,
            **employee,
            "domain_table": table,
            "domain_label": TABLE_LABELS.get(table, table),
            "natural_key": _json_text(_payload(source_rows[0], key_columns)),
            "source_row_ids": ",".join(str(int(item["source_row_id"])) for item in group),
            "current_row_ids": ",".join(str(value) for value in current_row_ids),
            "changed_fields": ",".join(changed_fields),
            "current_changed_values": _json_text(_payload(current, changed_fields)),
            "historical_variants": _json_text(variants),
            "review_guidance": "Keep current unless authoritative evidence supports a correction",
        }
        evidence_sha256 = _evidence_digest(evidence)
        token = _record_token(manifest["manifest_sha256"], "modified", decision_id, evidence_sha256)
        workbook_rows.append({**evidence, "record_token": token})
        manifest_rows.append(
            {
                "decision_id": decision_id,
                "record_token": token,
                "evidence_sha256": evidence_sha256,
                "table": table,
                "current_employee_id": current_employee_id,
                "natural_key_digest": first["natural_key_digest"],
                "source_row_ids": [int(item["source_row_id"]) for item in group],
                "current_row_ids": current_row_ids,
                "historical_variant_digests": [item["variant_digest"] for item in variants],
                "allowed_decisions": list(MODIFIED_CHOICES),
            }
        )
    return workbook_rows, manifest_rows


def _orphan_reviews(
    connection: Any,
    manifest: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = [row for row in manifest["child_rows"] if row["classification"] == "orphan_only_key"]
    mappings = _mapping_by_old_id(manifest)
    workbook_rows: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    for index, group in enumerate(_group_child_rows(rows), start=1):
        decision_id = f"ORP-{index:04d}"
        first = group[0]
        table = str(first["table"])
        current_employee_id = int(first["current_employee_id"])
        business_columns = _business_columns(connection, table)
        source_rows = [
            _row(connection, table, int(item["source_row_id"]), int(item["old_employee_id"]))
            for item in group
        ]
        digests = {str(item["business_payload_digest"]) for item in group}
        if len(digests) != 1:
            raise DecisionPackError(f"orphan-only group {decision_id} contains payload conflicts")
        employee = _employee_label(connection, current_employee_id)
        evidence = {
            "decision_id": decision_id,
            **employee,
            "domain_table": table,
            "domain_label": TABLE_LABELS.get(table, table),
            "natural_key": _json_text(_payload(source_rows[0], TABLE_SPECS[table])),
            "source_row_ids": ",".join(str(int(item["source_row_id"])) for item in group),
            "historical_cohorts": ",".join(
                sorted({str(mappings[int(item["old_employee_id"])]["cohort"]) for item in group})
            ),
            "redundant_source_rows": len(group) - 1,
            "record_payload": _json_text(_payload(source_rows[0], business_columns)),
            "review_guidance": "Confirm ownership and content, then choose restore or do not restore",
        }
        evidence_sha256 = _evidence_digest(evidence)
        token = _record_token(manifest["manifest_sha256"], "orphan_only", decision_id, evidence_sha256)
        workbook_rows.append({**evidence, "record_token": token})
        manifest_rows.append(
            {
                "decision_id": decision_id,
                "record_token": token,
                "evidence_sha256": evidence_sha256,
                "table": table,
                "current_employee_id": current_employee_id,
                "natural_key_digest": first["natural_key_digest"],
                "source_row_ids": [int(item["source_row_id"]) for item in group],
                "payload_digest": first["business_payload_digest"],
                "allowed_decisions": list(ORPHAN_CHOICES),
            }
        )
    return workbook_rows, manifest_rows


def _ambiguous_reviews(
    connection: Any,
    manifest: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    rows = sorted(
        (row for row in manifest["child_rows"] if row["classification"] == "ambiguous_key"),
        key=lambda item: (str(item["table"]), int(item["source_row_id"])),
    )
    workbook_rows: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    for index, item in enumerate(rows, start=1):
        decision_id = f"AMB-{index:03d}"
        table = str(item["table"])
        old_employee_id = int(item["old_employee_id"])
        current_employee_id = (
            int(item["current_employee_id"]) if item["current_employee_id"] is not None else None
        )
        source = _row(connection, table, int(item["source_row_id"]), old_employee_id)
        business_columns = _business_columns(connection, table)
        matched_ids = sorted(int(value) for value in item["matched_current_row_ids"])
        matches = [
            {
                "current_row_id": row_id,
                "payload": _payload(_row(connection, table, row_id, current_employee_id), business_columns),
            }
            for row_id in matched_ids
        ]
        employee = _employee_label(connection, current_employee_id)
        evidence = {
            "decision_id": decision_id,
            **employee,
            "domain_table": table,
            "domain_label": TABLE_LABELS.get(table, table),
            "source_row_id": item["source_row_id"],
            "old_employee_id": old_employee_id,
            "natural_key": _json_text(_payload(source, TABLE_SPECS[table])),
            "source_payload": _json_text(_payload(source, business_columns)),
            "matched_current_rows": _json_text(matches),
            "review_guidance": "Manual comparison required; automation is prohibited",
        }
        evidence_sha256 = _evidence_digest(evidence)
        token = _record_token(manifest["manifest_sha256"], "ambiguous", decision_id, evidence_sha256)
        workbook_rows.append({**evidence, "record_token": token})
        manifest_rows.append(
            {
                "decision_id": decision_id,
                "record_token": token,
                "evidence_sha256": evidence_sha256,
                "table": table,
                "source_row_id": int(item["source_row_id"]),
                "old_employee_id": old_employee_id,
                "current_employee_id": current_employee_id,
                "matched_current_row_ids": matched_ids,
                "allowed_decisions": list(AMBIGUOUS_CHOICES),
            }
        )
    return workbook_rows, manifest_rows


def _history_reviews(
    connection: Any,
    manifest: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    workbook_rows: list[dict[str, Any]] = []
    manifest_rows: list[dict[str, Any]] = []
    rows = sorted(manifest["history_rows"], key=lambda item: int(item["source_row_id"]))
    for index, item in enumerate(rows, start=1):
        inventory_id = f"HIST-{index:03d}"
        source = _row(
            connection,
            "employee_employment_histories",
            int(item["source_row_id"]),
            int(item["old_employee_id"]),
        )
        employee = _employee_label(connection, int(item["current_employee_id"]))
        evidence = {
            "inventory_id": inventory_id,
            **employee,
            "source_row_id": item["source_row_id"],
            "old_employee_id": item["old_employee_id"],
            "old_employment_id": item["old_employment_id"],
            "current_employment_ids": ",".join(str(value) for value in item["current_employment_ids"]),
            "change_type": item["change_type"],
            "changed_at": source["changed_at"],
            "snapshot_digest": item["snapshot_digest"],
        }
        evidence_sha256 = _evidence_digest(evidence)
        workbook_rows.append({**evidence, "record_token": evidence_sha256})
        manifest_rows.append(
            {
                "inventory_id": inventory_id,
                "evidence_sha256": evidence_sha256,
                "source_row_id": int(item["source_row_id"]),
                "old_employee_id": int(item["old_employee_id"]),
                "current_employee_id": int(item["current_employee_id"]),
                "old_employment_id": int(item["old_employment_id"]),
                "current_employment_ids": [int(value) for value in item["current_employment_ids"]],
                "snapshot_digest": item["snapshot_digest"],
            }
        )

    policy_evidence = {
        "decision_id": "HISTORY-POLICY-001",
        "history_rows": len(rows),
        "unique_events": len({item["snapshot_digest"] for item in rows}),
        "change_types": _json_text(manifest["history_summary"].get("change_types", {})),
        "rehearsed_action": "rekey employee/employment parent and rewrite embedded identity fields",
        "adr_boundary": "ADR-002 prefers additive history preservation; deletion requires explicit owner approval",
    }
    evidence_sha256 = _evidence_digest(policy_evidence)
    token = _record_token(
        manifest["manifest_sha256"], "history_policy", "HISTORY-POLICY-001", evidence_sha256
    )
    workbook_policy = {**policy_evidence, "record_token": token}
    manifest_policy = {
        "decision_id": "HISTORY-POLICY-001",
        "record_token": token,
        "evidence_sha256": evidence_sha256,
        "history_rows": len(rows),
        "allowed_decisions": list(HISTORY_CHOICES),
        "inventory": manifest_rows,
    }
    return workbook_rows, workbook_policy, manifest_policy


def build_pack_model(database: Path, recovery_manifest: dict[str, Any]) -> dict[str, Any]:
    if recovery_manifest.get("manifest_version") != 1:
        raise DecisionPackError("unsupported recovery manifest version")
    if file_sha256(database) != recovery_manifest["source"]["database_sha256"]:
        raise DecisionPackError("database checksum does not match recovery manifest")
    connection = connect_source(database)
    try:
        integrity = str(connection.execute("PRAGMA integrity_check").fetchone()[0])
        state = fk_state(connection)
        expected_state = recovery_manifest["source"]["foreign_keys"]
        if integrity != "ok":
            raise DecisionPackError(f"database integrity check failed: {integrity}")
        if (
            state["count"] != expected_state["count"]
            or state["fingerprint_sha256"] != expected_state["fingerprint_sha256"]
        ):
            raise DecisionPackError("database FK state does not match recovery manifest")
        modified_workbook, modified_manifest = _modified_reviews(connection, recovery_manifest)
        orphan_workbook, orphan_manifest = _orphan_reviews(connection, recovery_manifest)
        ambiguous_workbook, ambiguous_manifest = _ambiguous_reviews(connection, recovery_manifest)
        history_workbook, history_policy_workbook, history_manifest = _history_reviews(
            connection, recovery_manifest
        )
    finally:
        connection.close()

    pack_manifest = {
        "pack_version": PACK_VERSION,
        "source": {
            "database_sha256": recovery_manifest["source"]["database_sha256"],
            "fk_count": state["count"],
            "fk_fingerprint": state["fingerprint_sha256"],
            "recovery_manifest_sha256": recovery_manifest["manifest_sha256"],
        },
        "counts": {
            "modified_source_rows": sum(len(item["source_row_ids"]) for item in modified_manifest),
            "modified_decision_groups": len(modified_manifest),
            "orphan_source_rows": sum(len(item["source_row_ids"]) for item in orphan_manifest),
            "orphan_decision_groups": len(orphan_manifest),
            "ambiguous_cases": len(ambiguous_manifest),
            "history_rows": history_manifest["history_rows"],
            "history_policy_decisions": 1,
        },
        "modified": modified_manifest,
        "orphan_only": orphan_manifest,
        "ambiguous": ambiguous_manifest,
        "history_policy": history_manifest,
        "raw_database_values_included": False,
        "production_mutation_authorized": False,
    }
    connection = connect_source(database)
    try:
        _assert_no_raw_sensitive_values(connection, pack_manifest)
    finally:
        connection.close()
    pack_manifest["pack_sha256"] = _canonical_digest(pack_manifest)
    return {
        "manifest": pack_manifest,
        "workbook": {
            "modified": modified_workbook,
            "orphan_only": orphan_workbook,
            "ambiguous": ambiguous_workbook,
            "history_policy": history_policy_workbook,
            "history_inventory": history_workbook,
        },
    }


def load_pack_manifest(path: Path) -> dict[str, Any]:
    with path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    expected = payload.pop("pack_sha256", None)
    actual = _canonical_digest(payload)
    payload["pack_sha256"] = expected
    if not expected or expected != actual:
        raise DecisionPackError("decision-pack manifest digest mismatch")
    if payload.get("pack_version") != PACK_VERSION:
        raise DecisionPackError("unsupported decision-pack manifest version")
    return payload


def _headers(rows: list[dict[str, Any]], editable: Iterable[str]) -> list[str]:
    if not rows:
        return ["decision_id", "record_token", *editable]
    evidence_headers = list(rows[0])
    return [*evidence_headers, *editable]


def _append_review_sheet(
    workbook: Workbook,
    title: str,
    rows: list[dict[str, Any]],
    editable: tuple[str, ...],
    options_column: str | None,
) -> None:
    sheet = workbook.create_sheet(title)
    headers = _headers(rows, editable)
    sheet.append(headers)
    for item in rows:
        sheet.append([_excel_safe(item.get(header, "")) for header in headers])
    header_fill = PatternFill("solid", fgColor="1F4E78")
    input_fill = PatternFill("solid", fgColor="FFF2CC")
    for cell in sheet[1]:
        cell.font = Font(color="FFFFFF", bold=True)
        cell.fill = header_fill
        cell.alignment = Alignment(wrap_text=True, vertical="top")
    editable_indexes = {headers.index(header) + 1 for header in editable}
    for row in sheet.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
            if cell.column in editable_indexes:
                cell.fill = input_fill
    if options_column and len(rows) > 0:
        decision_column = headers.index("decision") + 1
        validation = DataValidation(
            type="list",
            formula1=f"'{SHEET_OPTIONS}'!${options_column}$1:${options_column}$20",
            allow_blank=True,
        )
        validation.error = "Pilih keputusan dari daftar yang disediakan."
        validation.errorTitle = "Keputusan tidak valid"
        validation.showErrorMessage = True
        sheet.add_data_validation(validation)
        validation.add(
            f"{get_column_letter(decision_column)}2:{get_column_letter(decision_column)}{len(rows) + 1}"
        )
    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = sheet.dimensions
    sheet.sheet_view.showGridLines = False
    for index, header in enumerate(headers, start=1):
        width = 18
        if header in {"employee_name", "natural_key", "changed_fields", "domain_label"}:
            width = 28
        if "payload" in header or "variants" in header or header in {
            "current_changed_values",
            "matched_current_rows",
            "rationale",
            "review_guidance",
        }:
            width = 55
        if header == "record_token":
            sheet.column_dimensions[get_column_letter(index)].hidden = True
        sheet.column_dimensions[get_column_letter(index)].width = width


def write_private_workbook(path: Path, model: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(path.parent, 0o700)
    workbook = Workbook()
    instructions = workbook.active
    instructions.title = "Instructions"
    manifest = model["manifest"]
    counts = manifest["counts"]
    instruction_rows = [
        ("P1-A Employee-child Data-owner Decision Pack",),
        ("PRIVATE / RESTRICTED", "Workbook ini memuat data Employee. Jangan commit, upload, atau kirim tanpa kanal yang disetujui."),
        ("Source database SHA-256", manifest["source"]["database_sha256"]),
        ("Recovery manifest SHA-256", manifest["source"]["recovery_manifest_sha256"]),
        ("Decision pack SHA-256", manifest["pack_sha256"]),
        ("Modified", f"{counts['modified_source_rows']} rows / {counts['modified_decision_groups']} decisions"),
        ("Orphan-only", f"{counts['orphan_source_rows']} rows / {counts['orphan_decision_groups']} decisions"),
        ("Ambiguous", f"{counts['ambiguous_cases']} manual cases"),
        ("History", f"{counts['history_rows']} inventory rows / one class policy"),
        ("Cara isi", "Isi hanya sel kuning: decision, selection bila diminta, rationale, reviewer, dan decision_date (YYYY-MM-DD)."),
        ("Guidance", "Kolom review_guidance adalah rekomendasi konservatif, bukan keputusan otomatis."),
        ("Modified", "RESTORE_HISTORICAL_VARIANT wajib memilih digest varian; MANUAL_FIELD_MERGE tetap memerlukan runbook terpisah."),
        ("Ambiguous", "MATCH_CURRENT_ROW_FOR_REVIEW wajib memilih current row ID. Tidak ada aksi otomatis dari workbook ini."),
        ("History", "ADR-002 memprioritaskan preservasi additive; DELETE_HISTORY adalah keputusan destruktif dan memerlukan approval eksplisit."),
        ("Boundary", "Workbook/decision manifest tidak menjalankan perubahan database. Apply production tetap HOLD."),
    ]
    for row in instruction_rows:
        instructions.append([_excel_safe(value) for value in row])
    instructions.column_dimensions["A"].width = 32
    instructions.column_dimensions["B"].width = 110
    for row in instructions.iter_rows():
        for cell in row:
            cell.alignment = Alignment(wrap_text=True, vertical="top")
    instructions["A1"].font = Font(bold=True, size=14, color="FFFFFF")
    instructions["A1"].fill = PatternFill("solid", fgColor="1F4E78")

    options = workbook.create_sheet(SHEET_OPTIONS)
    for column, values in enumerate(
        (MODIFIED_CHOICES, ORPHAN_CHOICES, AMBIGUOUS_CHOICES, HISTORY_CHOICES), start=1
    ):
        for row, value in enumerate(values, start=1):
            options.cell(row=row, column=column, value=value)

    workbook_rows = model["workbook"]
    _append_review_sheet(
        workbook,
        SHEET_MODIFIED,
        workbook_rows["modified"],
        ("decision", "selected_variant_digest", "rationale", "reviewer", "decision_date"),
        "A",
    )
    _append_review_sheet(
        workbook,
        SHEET_ORPHAN,
        workbook_rows["orphan_only"],
        ("decision", "rationale", "reviewer", "decision_date"),
        "B",
    )
    _append_review_sheet(
        workbook,
        SHEET_AMBIGUOUS,
        workbook_rows["ambiguous"],
        ("decision", "selected_current_row_id", "rationale", "reviewer", "decision_date"),
        "C",
    )
    _append_review_sheet(
        workbook,
        SHEET_HISTORY_POLICY,
        [workbook_rows["history_policy"]],
        ("decision", "rationale", "reviewer", "decision_date"),
        "D",
    )
    _append_review_sheet(
        workbook,
        SHEET_HISTORY_INVENTORY,
        workbook_rows["history_inventory"],
        (),
        None,
    )

    control = workbook.create_sheet(SHEET_CONTROL)
    controls = {
        "pack_version": PACK_VERSION,
        "pack_sha256": manifest["pack_sha256"],
        "recovery_manifest_sha256": manifest["source"]["recovery_manifest_sha256"],
        "source_database_sha256": manifest["source"]["database_sha256"],
        "modified_rows": len(workbook_rows["modified"]),
        "orphan_rows": len(workbook_rows["orphan_only"]),
        "ambiguous_rows": len(workbook_rows["ambiguous"]),
        "history_policy_rows": 1,
        "history_inventory_rows": len(workbook_rows["history_inventory"]),
    }
    for key, value in controls.items():
        control.append([key, str(value)])
    options.sheet_state = "veryHidden"
    control.sheet_state = "veryHidden"
    workbook.security.lockStructure = True
    workbook.properties.title = "Employee-child P1-A Data-owner Decision Pack"
    workbook.properties.subject = "Private controlled recovery decision evidence"
    workbook.properties.creator = "HRIS SaaS controlled recovery utility"

    descriptor, temporary_name = tempfile.mkstemp(suffix=".xlsx", prefix=path.name + ".", dir=path.parent)
    os.close(descriptor)
    try:
        workbook.save(temporary_name)
        os.chmod(temporary_name, 0o600)
        os.replace(temporary_name, path)
        os.chmod(path, 0o600)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise


def _sheet_rows(sheet: Any) -> tuple[list[str], list[dict[str, Any]], dict[str, int]]:
    headers = [str(cell.value or "") for cell in sheet[1]]
    if not headers or len(headers) != len(set(headers)):
        raise DecisionPackError(f"sheet {sheet.title} has invalid/duplicate headers")
    indexes = {header: index for index, header in enumerate(headers)}
    rows: list[dict[str, Any]] = []
    for cells in sheet.iter_rows(min_row=2):
        if not any(cell.value not in (None, "") for cell in cells):
            continue
        values: dict[str, Any] = {}
        for header, cell in zip(headers, cells):
            if header in EDITABLE_HEADERS and cell.data_type == "f":
                raise DecisionPackError(f"formula is not allowed in editable field {sheet.title}.{header}")
            values[header] = cell.value
        rows.append(values)
    return headers, rows, indexes


def _normalized_input(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (date, datetime)):
        return value.isoformat()[:10]
    return str(value).strip()


def _validate_sheet(
    workbook: Any,
    sheet_name: str,
    expected_items: list[dict[str, Any]],
    *,
    kind: str,
    require_complete: bool,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    if sheet_name not in workbook.sheetnames:
        raise DecisionPackError(f"missing workbook sheet: {sheet_name}")
    headers, rows, _indexes = _sheet_rows(workbook[sheet_name])
    expected = {item["decision_id"]: item for item in expected_items}
    actual: dict[str, dict[str, Any]] = {}
    for row in rows:
        decision_id = _normalized_input(row.get("decision_id"))
        if not decision_id or decision_id in actual:
            raise DecisionPackError(f"duplicate/missing decision ID in {sheet_name}")
        actual[decision_id] = row
    if set(actual) != set(expected):
        raise DecisionPackError(f"decision rows in {sheet_name} do not match pack manifest")

    results: list[dict[str, Any]] = []
    status = {"approved": 0, "deferred": 0, "pending": 0}
    for decision_id, item in expected.items():
        row = actual[decision_id]
        if _normalized_input(row.get("record_token")) != item["record_token"]:
            raise DecisionPackError(f"record token mismatch for {decision_id}")
        evidence = {
            header: _excel_safe(row.get(header))
            for header in headers
            if header not in EDITABLE_HEADERS and header != "record_token"
        }
        if _canonical_digest(evidence) != item["evidence_sha256"]:
            raise DecisionPackError(f"displayed evidence was edited for {decision_id}")

        decision = _normalized_input(row.get("decision")).upper()
        selected_variant = _normalized_input(row.get("selected_variant_digest"))
        selected_current = _normalized_input(row.get("selected_current_row_id"))
        rationale = _normalized_input(row.get("rationale"))
        reviewer = _normalized_input(row.get("reviewer"))
        decision_date = _normalized_input(row.get("decision_date"))
        if not decision:
            status["pending"] += 1
            decision = "PENDING"
        else:
            if decision not in item["allowed_decisions"]:
                raise DecisionPackError(f"invalid decision for {decision_id}: {decision}")
            if not rationale or not reviewer or not decision_date:
                raise DecisionPackError(
                    f"decision metadata is incomplete for {decision_id}; rationale/reviewer/date required"
                )
            try:
                parsed_decision_date = date.fromisoformat(decision_date)
            except ValueError as exc:
                raise DecisionPackError(
                    f"decision_date must use YYYY-MM-DD for {decision_id}"
                ) from exc
            if parsed_decision_date.isoformat() != decision_date:
                raise DecisionPackError(f"decision_date must use YYYY-MM-DD for {decision_id}")
            if decision == "DEFER" or decision == "KEEP_ORPHANED_HOLD":
                status["deferred"] += 1
            else:
                status["approved"] += 1

        if kind == "modified":
            allowed_variants = set(item["historical_variant_digests"])
            if decision == "RESTORE_HISTORICAL_VARIANT" and selected_variant not in allowed_variants:
                raise DecisionPackError(f"historical variant selection is invalid for {decision_id}")
            if decision != "RESTORE_HISTORICAL_VARIANT" and selected_variant:
                raise DecisionPackError(f"unexpected historical variant selection for {decision_id}")
        if kind == "ambiguous":
            allowed_current = {str(value) for value in item["matched_current_row_ids"]}
            if decision == "MATCH_CURRENT_ROW_FOR_REVIEW" and selected_current not in allowed_current:
                raise DecisionPackError(f"current-row selection is invalid for {decision_id}")
            if decision != "MATCH_CURRENT_ROW_FOR_REVIEW" and selected_current:
                raise DecisionPackError(f"unexpected current-row selection for {decision_id}")

        results.append(
            {
                "decision_id": decision_id,
                "record_token": item["record_token"],
                "decision": decision,
                "selected_variant_digest": selected_variant or None,
                "selected_current_row_id": int(selected_current) if selected_current else None,
                "rationale": rationale or None,
                "reviewer": reviewer or None,
                "decision_date": decision_date or None,
            }
        )
    if require_complete and (status["pending"] or status["deferred"]):
        raise DecisionPackError(
            f"{sheet_name} is not complete: pending={status['pending']}, deferred={status['deferred']}"
        )
    return results, status


def _validate_inventory(workbook: Any, expected: list[dict[str, Any]]) -> None:
    if SHEET_HISTORY_INVENTORY not in workbook.sheetnames:
        raise DecisionPackError(f"missing workbook sheet: {SHEET_HISTORY_INVENTORY}")
    headers, rows, _indexes = _sheet_rows(workbook[SHEET_HISTORY_INVENTORY])
    actual = {_normalized_input(row.get("inventory_id")): row for row in rows}
    expected_by_id = {item["inventory_id"]: item for item in expected}
    if len(actual) != len(rows) or set(actual) != set(expected_by_id):
        raise DecisionPackError("history inventory rows do not match pack manifest")
    for inventory_id, item in expected_by_id.items():
        row = actual[inventory_id]
        evidence = {
            header: _excel_safe(row.get(header))
            for header in headers
            if header != "record_token"
        }
        if _normalized_input(row.get("record_token")) != item["evidence_sha256"]:
            raise DecisionPackError(f"history inventory token mismatch for {inventory_id}")
        if _canonical_digest(evidence) != item["evidence_sha256"]:
            raise DecisionPackError(f"history inventory evidence was edited for {inventory_id}")


def validate_workbook(
    workbook_path: Path,
    pack_manifest: dict[str, Any],
    *,
    require_complete: bool = False,
) -> dict[str, Any]:
    if workbook_path.is_symlink() or not workbook_path.is_file():
        raise DecisionPackError("decision workbook must be a regular non-symlink file")
    workbook = load_workbook(workbook_path, read_only=True, data_only=False, keep_links=False)
    try:
        if SHEET_CONTROL not in workbook.sheetnames:
            raise DecisionPackError("workbook control sheet is missing")
        controls = {
            str(row[0].value): str(row[1].value)
            for row in workbook[SHEET_CONTROL].iter_rows()
            if row[0].value is not None
        }
        if controls.get("pack_sha256") != pack_manifest["pack_sha256"]:
            raise DecisionPackError("workbook is not bound to the decision-pack manifest")
        modified, modified_status = _validate_sheet(
            workbook,
            SHEET_MODIFIED,
            pack_manifest["modified"],
            kind="modified",
            require_complete=require_complete,
        )
        orphan, orphan_status = _validate_sheet(
            workbook,
            SHEET_ORPHAN,
            pack_manifest["orphan_only"],
            kind="orphan_only",
            require_complete=require_complete,
        )
        ambiguous, ambiguous_status = _validate_sheet(
            workbook,
            SHEET_AMBIGUOUS,
            pack_manifest["ambiguous"],
            kind="ambiguous",
            require_complete=require_complete,
        )
        history, history_status = _validate_sheet(
            workbook,
            SHEET_HISTORY_POLICY,
            [pack_manifest["history_policy"]],
            kind="history_policy",
            require_complete=require_complete,
        )
        _validate_inventory(workbook, pack_manifest["history_policy"]["inventory"])
    finally:
        workbook.close()

    status = {
        key: sum(part[key] for part in (modified_status, orphan_status, ambiguous_status, history_status))
        for key in ("approved", "deferred", "pending")
    }
    result = {
        "decision_manifest_version": 1,
        "pack_sha256": pack_manifest["pack_sha256"],
        "source": pack_manifest["source"],
        "status": "COMPLETE" if not status["pending"] and not status["deferred"] else "IN_REVIEW",
        "summary": status,
        "decisions": {
            "modified": modified,
            "orphan_only": orphan,
            "ambiguous": ambiguous,
            "history_policy": history[0],
        },
        "operator_text_may_contain_sensitive_data": True,
        "production_mutation_authorized": False,
    }
    result["decision_manifest_sha256"] = _canonical_digest(result)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    generate = subparsers.add_parser("generate", help="generate a private decision workbook and PII-safe manifest")
    generate.add_argument("--database", type=Path, required=True)
    generate.add_argument("--recovery-manifest", type=Path, required=True)
    generate.add_argument("--pack-manifest", type=Path, required=True)
    generate.add_argument("--workbook", type=Path, required=True)

    validate = subparsers.add_parser("validate", help="validate reviewer input and emit a bound decision manifest")
    validate.add_argument("--pack-manifest", type=Path, required=True)
    validate.add_argument("--workbook", type=Path, required=True)
    validate.add_argument("--result", type=Path, required=True)
    validate.add_argument("--require-complete", action="store_true")

    args = parser.parse_args()
    if args.command == "generate":
        recovery_manifest = load_manifest(args.recovery_manifest)
        model = build_pack_model(args.database, recovery_manifest)
        write_private_json(args.pack_manifest, model["manifest"])
        write_private_workbook(args.workbook, model)
        counts = model["manifest"]["counts"]
        print("pack_sha256", model["manifest"]["pack_sha256"])
        print("modified", counts["modified_source_rows"], counts["modified_decision_groups"])
        print("orphan_only", counts["orphan_source_rows"], counts["orphan_decision_groups"])
        print("ambiguous", counts["ambiguous_cases"])
        print("history", counts["history_rows"], counts["history_policy_decisions"])
        print("production_mutation_authorized", False)
        return 0

    pack_manifest = load_pack_manifest(args.pack_manifest)
    result = validate_workbook(
        args.workbook,
        pack_manifest,
        require_complete=args.require_complete,
    )
    write_private_json(args.result, result)
    print("status", result["status"])
    print("summary", json.dumps(result["summary"], sort_keys=True))
    print("decision_manifest_sha256", result["decision_manifest_sha256"])
    print("production_mutation_authorized", False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
