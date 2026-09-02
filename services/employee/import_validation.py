"""Employee XLSX Phase 4 staging, validation, and preview (never commit)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import csv
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import time
from typing import Any, Mapping

from openpyxl import Workbook

from .create_service import validate_draft_employee_create_command
from .errors import EmployeeServiceForbidden, EmployeeServiceNotFound, EmployeeValidationError
from .import_parser import (
    EmployeeImportParserError,
    ParsedEmployeeWorkbook,
    employee_import_manifest_signature_matches,
    parse_employee_import_xlsx,
)
from .import_buffer import (
    CandidateChildDraft,
    EmployeeImportBufferService,
    EmployeeImportCandidateDraft,
    ensure_employee_import_review_buffer_schema,
)
from .import_template import (
    EmployeeImportReferenceResolver,
    FIELD_LABELS,
    REQUIRED_COLUMNS,
    RESTRICTED_SHEETS,
    SHEET_PURPOSES,
    reference_snapshot_hash,
)
from .permissions import EmployeeActor, EMPLOYEE_RESTRICTED_PERMISSIONS
from .validation import (
    validate_additional_profile, validate_address, validate_certification, validate_compliance,
    validate_bank_account, validate_contract, validate_education, validate_emergency_contact, validate_family_member,
    validate_language, validate_medical_notes, validate_payroll_finance_profile, validate_skill,
    validate_work_experience,
)


IMPORT_PERMISSIONS = {"manage_employees", "manage_employees_add", "employee.manage"}
ACTIVE_STATES = {"UPLOADED", "VALIDATING", "INVALID", "READY"}
TERMINAL_STATES = {"INVALID", "READY", "EXPIRED"}
DEFAULT_EXPIRY_HOURS = 24
MAX_COLLECTED_IMPORT_ISSUES = 5_000
IMPORT_FALLBACK_EMAIL_DOMAIN = "example.invalid"
SENSITIVE_COLUMNS = {
    "work_email", "personal_email", "primary_phone", "secondary_phone", "phone_number",
    "alternate_phone", "address_line", "document_number", "account_number",
}
TECHNICAL_NORMALIZATION_CODES = frozenset({
    "WORKSHEET_DIMENSION_RECONSTRUCTED",
    "EMPTY_FORMATTED_ROWS_IGNORED",
})
SHEET_VALIDATORS = {
    "Addresses": validate_address,
    "Family_Members": validate_family_member,
    "Emergency_Contacts": validate_emergency_contact,
    "Contracts": validate_contract,
    "Educations": validate_education,
    "Work_Experiences": validate_work_experience,
    "Certifications": validate_certification,
    "Bank_Accounts": validate_bank_account,
    "Payroll_Finance": validate_payroll_finance_profile,
    "Legal_Compliance": validate_compliance,
    "Additional_Profile": validate_additional_profile,
    "Medical_Notes": validate_medical_notes,
    "Skills": validate_skill,
    "Languages": validate_language,
}


def employee_import_display_column(column: str, template_version: str) -> str:
    if template_version in {"4", "5"}:
        return {"work_email": "email", "primary_phone": "phone"}.get(column, column)
    return column


def resolve_import_structure_codes(
    conn: sqlite3.Connection, *, tenant_id: int, values: Mapping[str, Any],
) -> dict[str, Any]:
    """Resolve the v5 Structure code triple into canonical employment IDs.

    Structure masters remain owned by Organization.  Import may only reference
    an active, same-tenant triple; it never creates a Department, Position, or
    Job Level from a spreadsheet.
    """
    result = dict(values)
    fields = ("organization_unit_code", "position_code", "job_level_code")
    populated = [field for field in fields if str(result.get(field) or "").strip()]
    if not populated:
        for field in fields:
            result.pop(field, None)
        return result
    if len(populated) != len(fields):
        raise EmployeeValidationError(
            "Department/Organization Unit, Position, dan Job Level harus diisi bersama.",
            details={"field": next(field for field in fields if field not in populated),
                     "code": "STRUCTURE_TRIPLE_REQUIRED"},
        )
    unit_code, position_code, level_code = (str(result[field]).strip() for field in fields)
    unit = conn.execute(
        """SELECT id,name FROM departments WHERE tenant_id=? AND deleted_at IS NULL
           AND upper(COALESCE(status, 'ACTIVE'))='ACTIVE' AND COALESCE(is_active, 1)=1
           AND unit_code=? COLLATE NOCASE LIMIT 1""", (tenant_id, unit_code),
    ).fetchone()
    position = conn.execute(
        """SELECT id,name,organization_unit_id,department_id,job_level_id FROM positions
           WHERE tenant_id=? AND deleted_at IS NULL AND upper(COALESCE(status, 'ACTIVE'))='ACTIVE'
           AND COALESCE(is_active, 1)=1 AND position_code=? COLLATE NOCASE LIMIT 1""",
        (tenant_id, position_code),
    ).fetchone()
    level = conn.execute(
        """SELECT id,name FROM job_levels WHERE tenant_id=? AND deleted_at IS NULL
           AND upper(COALESCE(status, 'ACTIVE'))='ACTIVE' AND COALESCE(is_active, 1)=1
           AND level_code=? COLLATE NOCASE LIMIT 1""", (tenant_id, level_code),
    ).fetchone()
    if not unit or not position or not level:
        missing = "organization_unit_code" if not unit else "position_code" if not position else "job_level_code"
        raise EmployeeValidationError("Kode Structure tidak ditemukan atau tidak aktif pada tenant ini.",
                                      details={"field": missing, "code": "STRUCTURE_REFERENCE_NOT_FOUND"})
    position_unit_id = position["organization_unit_id"] or position["department_id"]
    if int(position_unit_id or 0) != int(unit["id"]):
        raise EmployeeValidationError("Position tidak berada pada Department/Organization Unit yang dipilih.",
                                      details={"field": "position_code", "code": "STRUCTURE_POSITION_UNIT_MISMATCH"})
    if int(position["job_level_id"] or 0) != int(level["id"]):
        raise EmployeeValidationError("Job Level tidak sesuai dengan Position yang dipilih.",
                                      details={"field": "job_level_code", "code": "STRUCTURE_POSITION_LEVEL_MISMATCH"})
    result.update({
        "department_id": int(unit["id"]), "organization_unit_id": int(unit["id"]),
        "department_name": str(unit["name"]), "position_id": int(position["id"]),
        "position_name": str(position["name"]), "job_level_id": int(level["id"]),
        "job_level_name": str(level["name"]),
    })
    for field in fields:
        result.pop(field, None)
    return result


def prepare_import_employee_command(
    values: Mapping[str, Any], *, tenant_id: int, allow_legacy_fallback: bool = True,
) -> tuple[dict[str, Any], list[ImportIssue]]:
    """Normalize legacy workbooks while keeping v4 required fields strict.

    The generated values are reserved, deterministic placeholders.  They are only
    used for v1-v3 imports whose source workbook omits the value and every
    substitution is retained as an actionable preview warning. V4 never inserts
    these placeholders because its required fields match Add Employee.
    """
    command = dict(values)
    employee_number = str(command.get("employee_number") or "").strip()
    digest = sha256(f"{int(tenant_id)}:{employee_number}".encode("utf-8")).hexdigest()
    warnings: list[ImportIssue] = []

    if allow_legacy_fallback and not str(command.get("work_email") or "").strip():
        command["work_email"] = f"pending-import+{digest[:24]}@{IMPORT_FALLBACK_EMAIL_DOMAIN}"
        warnings.append(ImportIssue(
            "IMPORT_FALLBACK_WORK_EMAIL",
            "work_email kosong; placeholder non-kontak dibuat dan wajib diganti sebelum Employee diaktifkan.",
            severity="warning", sheet="Employees", column="work_email",
        ))
    if allow_legacy_fallback and not str(command.get("primary_phone") or "").strip():
        command["primary_phone"] = f"000{int(digest[:12], 16) % 10**12:012d}"
        warnings.append(ImportIssue(
            "IMPORT_FALLBACK_PRIMARY_PHONE",
            "primary_phone kosong; placeholder non-kontak dibuat dan wajib diganti sebelum Employee diaktifkan.",
            severity="warning", sheet="Employees", column="primary_phone",
        ))
    if allow_legacy_fallback and not str(command.get("marital_status") or "").strip():
        command["marital_status"] = "unknown"
        warnings.append(ImportIssue(
            "IMPORT_FALLBACK_MARITAL_STATUS",
            "marital_status kosong; status unknown disimpan dan wajib dilengkapi sebelum Employee diaktifkan.",
            severity="warning", sheet="Employees", column="marital_status",
        ))
    return command, warnings


def prepare_import_child_payload(
    sheet_name: str, values: Mapping[str, Any],
) -> tuple[dict[str, Any], list[ImportIssue]]:
    """Normalize safe legacy child values and return actionable warnings."""

    command = dict(values)
    warnings: list[ImportIssue] = []
    if (
        sheet_name == "Addresses"
        and str(command.get("address_type") or "").strip().casefold() == "registered"
        and command.get("is_same_as_registered") is True
    ):
        command["is_same_as_registered"] = False
        warnings.append(ImportIssue(
            "IMPORT_REGISTERED_ADDRESS_SELF_COPY_NORMALIZED",
            "Alamat registered tidak dapat menjadi salinan dirinya sendiri; nilai dinormalisasi menjadi false.",
            severity="warning", sheet="Addresses", column="is_same_as_registered",
        ))
    return command, warnings


def import_compatibility_value_is_valid(field: str, value: object) -> bool:
    """Check a Legal Compliance value before mirroring it to Payroll Finance."""
    try:
        validate_payroll_finance_profile({field: value, "verification_status": "unverified"})
    except EmployeeValidationError:
        return False
    return True


def ensure_employee_import_phase4_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS employee_import_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id TEXT NOT NULL UNIQUE,
            tenant_id INTEGER NOT NULL,
            actor_user_id INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('UPLOADED','VALIDATING','INVALID','READY','EXPIRED')),
            original_filename TEXT NOT NULL,
            storage_key TEXT NOT NULL UNIQUE,
            file_sha256 TEXT NOT NULL,
            file_size INTEGER NOT NULL,
            template_version TEXT,
            reference_snapshot_hash TEXT,
            employee_count INTEGER NOT NULL DEFAULT 0,
            child_count INTEGER NOT NULL DEFAULT 0,
            issue_count INTEGER NOT NULL DEFAULT 0,
            error_count INTEGER NOT NULL DEFAULT 0,
            warning_count INTEGER NOT NULL DEFAULT 0,
            preview_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            validated_at TEXT
        );
        CREATE TABLE IF NOT EXISTS employee_import_issues (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            batch_id TEXT NOT NULL,
            severity TEXT NOT NULL CHECK(severity IN ('error','warning')),
            code TEXT NOT NULL,
            sheet_name TEXT,
            row_number INTEGER,
            column_name TEXT,
            safe_message TEXT NOT NULL,
            recommended_action TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY(batch_id) REFERENCES employee_import_batches(batch_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_employee_import_batches_tenant_status
            ON employee_import_batches(tenant_id, status, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_employee_import_batches_actor
            ON employee_import_batches(tenant_id, actor_user_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_employee_import_issues_batch
            ON employee_import_issues(tenant_id, batch_id, severity, sheet_name, row_number);
        """
    )
    ensure_employee_import_review_buffer_schema(conn)
    columns = {row[1] for row in conn.execute("PRAGMA table_info(employee_import_batches)")}
    if "preview_json" not in columns:
        conn.execute("ALTER TABLE employee_import_batches ADD COLUMN preview_json TEXT NOT NULL DEFAULT '[]'")
    additive_columns = {
        "commit_status": "commit_status TEXT NOT NULL DEFAULT 'NOT_STARTED'",
        "claim_token": "claim_token TEXT",
        "idempotency_key": "idempotency_key TEXT",
        "commit_result_json": "commit_result_json TEXT",
        "commit_error_code": "commit_error_code TEXT",
        "commit_started_at": "commit_started_at TEXT",
        "committed_at": "committed_at TEXT",
        "file_cleaned_at": "file_cleaned_at TEXT",
        "validation_duration_ms": "validation_duration_ms REAL",
        "commit_duration_ms": "commit_duration_ms REAL",
        "transaction_duration_ms": "transaction_duration_ms REAL",
        "parser_duration_ms": "parser_duration_ms REAL",
        "parser_physical_rows": "parser_physical_rows INTEGER NOT NULL DEFAULT 0",
        "parser_physical_cells": "parser_physical_cells INTEGER NOT NULL DEFAULT 0",
        "parser_effective_rows": "parser_effective_rows INTEGER NOT NULL DEFAULT 0",
        "parser_effective_cells": "parser_effective_cells INTEGER NOT NULL DEFAULT 0",
        "parser_employee_rows": "parser_employee_rows INTEGER NOT NULL DEFAULT 0",
        "parser_child_rows": "parser_child_rows INTEGER NOT NULL DEFAULT 0",
        "parser_normalization_count": "parser_normalization_count INTEGER NOT NULL DEFAULT 0",
        "parser_rejection_class": "parser_rejection_class TEXT",
        "warnings_acknowledged_at": "warnings_acknowledged_at TEXT",
        "warnings_acknowledged_by_user_id": "warnings_acknowledged_by_user_id INTEGER",
    }
    for name, definition in additive_columns.items():
        if name not in columns:
            conn.execute(f"ALTER TABLE employee_import_batches ADD COLUMN {definition}")
    issue_columns = {
        row[1] for row in conn.execute("PRAGMA table_info(employee_import_issues)")
    }
    if "recommended_action" not in issue_columns:
        conn.execute(
            "ALTER TABLE employee_import_issues ADD COLUMN recommended_action TEXT NOT NULL DEFAULT ''"
        )
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS employee_import_created_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            batch_id TEXT NOT NULL,
            employee_id INTEGER NOT NULL,
            employee_number TEXT NOT NULL,
            row_number INTEGER NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(batch_id, employee_id),
            UNIQUE(batch_id, employee_number),
            FOREIGN KEY(batch_id) REFERENCES employee_import_batches(batch_id) ON DELETE CASCADE,
            FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE RESTRICT
        );
        CREATE INDEX IF NOT EXISTS idx_employee_import_created_batch
            ON employee_import_created_records(tenant_id, batch_id, row_number);
        """
    )


@dataclass(frozen=True)
class ImportIssue:
    code: str
    message: str
    severity: str = "error"
    sheet: str | None = None
    row: int | None = None
    column: str | None = None
    recommended_action: str | None = None


def _recommended_action_for_issue(issue: ImportIssue) -> str:
    if issue.recommended_action:
        return issue.recommended_action
    if issue.code in TECHNICAL_NORMALIZATION_CODES:
        return "Tidak perlu memperbaiki nilai data; normalisasi hanya memulihkan metadata workbook di memori."
    if issue.code == "RESTRICTED_PERMISSION_REQUIRED":
        return "Minta permission Employee sensitif kepada administrator, lalu validasi ulang batch."
    if issue.code in {"REFERENCE_NOT_FOUND", "REFERENCE_SNAPSHOT_STALE"}:
        return "Pilih kode aktif dari References pada template terbaru, lalu unggah ulang."
    if issue.code.startswith("TEMPLATE_") or issue.sheet == "__Workbook":
        return "Unduh template resmi terbaru dan salin hanya nilai data sebelum mengunggah ulang."
    if issue.code == "EMPLOYEE_ALREADY_EXISTS":
        return (
            "Employee Number ini sudah terdaftar pada tenant aktif. Hapus baris bila Employee existing "
            "bukan target import create-only; gunakan Employee Number baru hanya untuk Employee baru. "
            "Perubahan Employee existing harus memakai workflow update terpisah."
        )
    if "DUPLICATE" in issue.code:
        return "Periksa identitas yang ditunjukkan, hapus atau koreksi duplikasi, lalu unggah ulang."
    if issue.severity == "warning":
        return "Tinjau warning dan koreksi bila diperlukan sebelum menyetujui kandidat."
    location = f" pada {issue.sheet}.{issue.column}" if issue.sheet and issue.column else ""
    return f"Perbaiki nilai{location} sesuai aturan template, lalu unggah dan validasi ulang."


class BoundedImportIssueList(list[ImportIssue]):
    """Bound issue persistence without hiding that further issues were truncated."""

    def __init__(self, maximum: int = MAX_COLLECTED_IMPORT_ISSUES):
        super().__init__()
        self.maximum = max(2, int(maximum))
        self.truncated_count = 0
        self._finalized = False

    def append(self, issue: ImportIssue) -> None:
        if self._finalized:
            raise RuntimeError("Issue collection is already finalized.")
        if len(self) < self.maximum - 1:
            super().append(issue)
        else:
            self.truncated_count += 1

    def finalize(self) -> list[ImportIssue]:
        if self._finalized:
            return self
        self._finalized = True
        if self.truncated_count:
            super().append(ImportIssue(
                "ISSUE_COLLECTION_LIMIT_REACHED",
                (
                    f"{self.truncated_count} issue tambahan tidak ditampilkan agar laporan tetap "
                    "bounded; perbaiki issue yang tersedia lalu validasi ulang."
                ),
                sheet="__Workbook",
                row=1,
                column="validation",
                recommended_action=(
                    "Perbaiki issue yang sudah ditampilkan, lalu unggah ulang untuk melihat sisa issue."
                ),
            ))
        return self


class EmployeeImportValidationService:
    def __init__(self, conn: sqlite3.Connection, *, storage_root: str | Path, manifest_secret: bytes,
                 clock=None, review_buffer_enabled: bool = False):
        self.conn = conn
        self.root = Path(storage_root).resolve()
        self.secret = manifest_secret
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.review_buffer_enabled = bool(review_buffer_enabled)
        ensure_employee_import_phase4_schema(conn)

    def upload_and_validate(self, actor: object, *, tenant_id: int, filename: str,
                            content_type: str | None, payload: bytes) -> dict[str, Any]:
        validation_started = time.perf_counter()
        user = self._authorize(actor, tenant_id)
        now = self._now()
        self.cleanup_expired(now=now)
        safe_name = self._safe_filename(filename)
        batch_id = secrets.token_urlsafe(24)
        storage_key = f"{int(tenant_id)}/{secrets.token_urlsafe(32)}.xlsx"
        target = self._storage_path(storage_key)
        target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "wb") as handle:
                handle.write(payload)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        timestamp = self._iso(now)
        try:
            self.conn.execute(
                """INSERT INTO employee_import_batches
                   (batch_id,tenant_id,actor_user_id,status,original_filename,storage_key,file_sha256,
                    file_size,created_at,updated_at,expires_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (batch_id, int(tenant_id), int(user.user_id or 0), "UPLOADED", safe_name, storage_key,
                 sha256(payload).hexdigest(), len(payload), timestamp, timestamp,
                 self._iso(now + timedelta(hours=DEFAULT_EXPIRY_HOURS))),
            )
            self.conn.commit()
        except Exception:
            target.unlink(missing_ok=True)
            raise
        self._set_status(batch_id, "VALIDATING", timestamp)
        try:
            parsed = parse_employee_import_xlsx(
                payload, filename=safe_name, content_type=content_type,
                secret=self.secret, expected_tenant_id=int(tenant_id), now=now,
                allow_tenant_mismatch=self.review_buffer_enabled,
                allow_signature_mismatch=self.review_buffer_enabled,
            )
            issues = self._validate_domain(parsed, user, int(tenant_id))
            self._finish(batch_id, parsed, issues, now)
            if self.review_buffer_enabled:
                self._stage_review_candidates(user, int(tenant_id), batch_id, parsed, issues)
        except EmployeeImportParserError as exc:
            details = exc.details
            issue = ImportIssue(exc.code, exc.message, sheet=details.get("sheet") or "__Workbook",
                                row=details.get("row") or 1, column=details.get("column") or "structure",
                                recommended_action=exc.recommended_action)
            self._finish(
                batch_id, None, [issue], now,
                parser_rejection_class=exc.rejection_class,
            )
        except EmployeeValidationError as exc:
            issue = ImportIssue("DOMAIN_VALIDATION_FAILED", exc.message, sheet="__Workbook",
                                row=1, column=str(exc.details.get("field") or "domain"))
            self._finish(batch_id, None, [issue], now, parser_rejection_class="domain")
        duration_ms = round((time.perf_counter() - validation_started) * 1000, 3)
        self.conn.execute(
            "UPDATE employee_import_batches SET validation_duration_ms=? WHERE batch_id=?",
            (duration_ms, batch_id),
        )
        self.conn.commit()
        return self.get_batch(actor, tenant_id=tenant_id, batch_id=batch_id)

    def get_batch(self, actor: object, *, tenant_id: int, batch_id: str) -> dict[str, Any]:
        user = self._authorize(actor, tenant_id)
        row = self._batch_row(batch_id, tenant_id, int(user.user_id or 0))
        result = dict(row)
        result["ok"] = True
        result["batch_id"] = row["batch_id"]
        result["issues_url"] = f"/dashboard/admin/employees/import/batches/{row['batch_id']}/issues"
        result["error_workbook_url"] = f"/dashboard/admin/employees/import/batches/{row['batch_id']}/errors.xlsx"
        result["error_csv_url"] = f"/dashboard/admin/employees/import/batches/{row['batch_id']}/errors.csv"
        result["result_url"] = f"/dashboard/admin/employees/import/batches/{row['batch_id']}/result"
        result["review_url"] = f"/dashboard/admin/employees/import?batch_id={row['batch_id']}&view=buffer"
        result["preview"] = json.loads(row["preview_json"] or "[]")
        issue_codes = {
            item[0] for item in self.conn.execute(
                "SELECT code FROM employee_import_issues WHERE tenant_id=? AND batch_id=?",
                (int(tenant_id), row["batch_id"]),
            ).fetchall()
        }
        normalization_summary = self._normalization_summary(
            tenant_id=int(tenant_id), batch_id=row["batch_id"],
            parser_normalization_count=int(row["parser_normalization_count"] or 0),
        )
        operator_counts = self._operator_issue_counts(
            tenant_id=int(tenant_id), batch_id=row["batch_id"],
        )
        # Keep the historical counters for audit compatibility, while the operator
        # contract separates accepted parser repairs from actionable issues.
        result["operator_warning_count"] = operator_counts["warning"]
        result["operator_issue_count"] = operator_counts["error"] + operator_counts["warning"]
        result["normalization_summary"] = normalization_summary
        if "REFERENCE_SNAPSHOT_STALE" in issue_codes:
            result["reference_status"] = "Perlu ditinjau: reference template berubah; data sudah diperiksa terhadap tenant aktif."
        elif row["template_version"] is None:
            result["reference_status"] = "Belum tersedia karena workbook belum dapat dibaca sampai contract template."
        else:
            result["reference_status"] = "Sesuai saat validasi terhadap reference tenant aktif."
        result["template_refresh_recommended"] = bool(
            row["status"] == "EXPIRED"
            or issue_codes.intersection({"TEMPLATE_EXPIRED", "TEMPLATE_VERSION_UNSUPPORTED", "REFERENCE_SNAPSHOT_STALE"})
        )
        result["warnings_acknowledged"] = bool(row["warnings_acknowledged_at"])
        result["warnings_acknowledged_at"] = row["warnings_acknowledged_at"]
        review_rows = self.conn.execute(
            """SELECT status,COUNT(*) AS total FROM employee_import_candidates
                 WHERE tenant_id=? AND batch_id=? GROUP BY status""",
            (int(tenant_id), row["batch_id"]),
        ).fetchall()
        result["review_summary"] = {item["status"]: int(item["total"]) for item in review_rows}
        for private_field in ("preview_json", "storage_key", "id", "claim_token", "idempotency_key",
                              "commit_result_json"):
            result.pop(private_field, None)
        return result

    def _stage_review_candidates(
        self,
        actor: EmployeeActor,
        tenant_id: int,
        batch_id: str,
        parsed: ParsedEmployeeWorkbook,
        issues: list[ImportIssue],
    ) -> None:
        sheet_map = {sheet.name: sheet for sheet in parsed.sheets}
        child_rows_by_number: dict[str, list[tuple[str, Any]]] = {}
        for sheet in parsed.sheets:
            if sheet.name in {"Instructions", "References", "Employees"}:
                continue
            for row in sheet.rows:
                number = str(row.to_dict().get("employee_number") or "").strip().casefold()
                if number:
                    child_rows_by_number.setdefault(number, []).append((sheet.name, row))

        known_locations = {
            (sheet.name, row.row_number)
            for sheet in parsed.sheets
            for row in sheet.rows
            if sheet.name not in {"Instructions", "References"}
        }
        global_issues = [
            issue for issue in issues
            if issue.row is None or (str(issue.sheet or ""), int(issue.row or 0)) not in known_locations
            and str(issue.sheet or "") not in {"Employees"}
        ]

        drafts: list[EmployeeImportCandidateDraft] = []
        for employee_row in sheet_map["Employees"].rows:
            raw_values = employee_row.to_dict()
            values, _fallback_warnings = prepare_import_employee_command(
                raw_values, tenant_id=tenant_id,
                allow_legacy_fallback=parsed.manifest.template_version not in {"4", "5"},
            )
            number = str(values.get("employee_number") or "").strip()
            related_children = child_rows_by_number.get(number.casefold(), [])
            locations = {("Employees", employee_row.row_number)} | {
                (sheet_name, child_row.row_number) for sheet_name, child_row in related_children
            }
            candidate_issues = [
                issue for issue in issues
                if issue in global_issues or (str(issue.sheet or ""), int(issue.row or 0)) in locations
            ]
            error_count = sum(issue.severity == "error" for issue in candidate_issues)
            warning_count = sum(issue.severity == "warning" for issue in candidate_issues)
            join_date = values.get("join_date") if isinstance(values.get("join_date"), date) else None
            drafts.append(EmployeeImportCandidateDraft(
                source_row_number=employee_row.row_number,
                employee_number=number,
                full_name=str(values.get("full_name") or ""),
                join_date=join_date,
                payload=values,
                children=tuple(CandidateChildDraft(
                    sheet_name=sheet_name,
                    source_row_number=child_row.row_number,
                    payload=prepare_import_child_payload(sheet_name, child_row.to_dict())[0],
                ) for sheet_name, child_row in related_children),
                warning_count=warning_count,
                error_count=error_count,
                status="BLOCKED" if error_count else "NEEDS_REVIEW",
            ))

        for superseded in parsed.superseded_candidates:
            values, _fallback_warnings = prepare_import_employee_command(
                superseded.employee_row.to_dict(), tenant_id=tenant_id,
                allow_legacy_fallback=parsed.manifest.template_version not in {"4", "5"},
            )
            duplicate_warnings = [
                issue for issue in issues
                if issue.code == "DUPLICATE_NAME_LATEST_JOIN_DATE_SELECTED"
                and issue.row == superseded.employee_row.row_number
            ]
            join_date = values.get("join_date") if isinstance(values.get("join_date"), date) else None
            drafts.append(EmployeeImportCandidateDraft(
                source_row_number=superseded.employee_row.row_number,
                employee_number=str(values.get("employee_number") or "").strip(),
                full_name=str(values.get("full_name") or ""),
                join_date=join_date,
                payload=values,
                children=tuple(CandidateChildDraft(
                    sheet_name=sheet_name,
                    source_row_number=child_row.row_number,
                    payload=prepare_import_child_payload(sheet_name, child_row.to_dict())[0],
                ) for sheet_name, child_row in superseded.child_rows),
                warning_count=max(1, len(duplicate_warnings)),
                error_count=0,
                status="SUPERSEDED",
            ))

        EmployeeImportBufferService(
            self.conn, clock=self.clock,
        ).stage_batch_candidates(
            actor, tenant_id=tenant_id, batch_id=batch_id, candidates=drafts,
        )

    def list_issues(self, actor: object, *, tenant_id: int, batch_id: str, page: int = 1,
                    per_page: int = 50, severity: str | None = None,
                    sheet: str | None = None, column: str | None = None,
                    code: str | None = None, include_normalizations: bool = False) -> dict[str, Any]:
        user = self._authorize(actor, tenant_id)
        self._batch_row(batch_id, tenant_id, int(user.user_id or 0))
        page, per_page = max(1, int(page)), min(100, max(1, int(per_page)))
        where, params = self._issue_where(
            tenant_id=tenant_id, batch_id=batch_id, severity=severity, sheet=sheet,
            column=column, code=code, include_normalizations=include_normalizations,
        )
        total = int(self.conn.execute(f"SELECT COUNT(*) FROM employee_import_issues WHERE {where}", params).fetchone()[0])
        rows = self.conn.execute(
            f"""SELECT severity,code,sheet_name AS sheet,row_number AS row,column_name AS column,
                       safe_message AS message,recommended_action
                FROM employee_import_issues WHERE {where}
                ORDER BY CASE severity WHEN 'error' THEN 0 ELSE 1 END, sheet_name, row_number, id
                LIMIT ? OFFSET ?""", (*params, per_page, (page - 1) * per_page)).fetchall()
        return {"ok": True, "items": [self._issue_payload(row) for row in rows], "page": page,
                "per_page": per_page, "total": total}

    def error_workbook(self, actor: object, *, tenant_id: int, batch_id: str,
                       severity: str | None = None, sheet: str | None = None,
                       code: str | None = None) -> bytes:
        # Export all issues without introducing an N+1 query.
        user = self._authorize(actor, tenant_id)
        self._batch_row(batch_id, tenant_id, int(user.user_id or 0))
        where, params = self._issue_where(
            tenant_id=tenant_id, batch_id=batch_id, severity=severity, sheet=sheet,
            code=code, include_normalizations=False,
        )
        rows = self.conn.execute(
            """SELECT severity,code,sheet_name,row_number,column_name,safe_message,recommended_action
               FROM employee_import_issues WHERE """ + where + " ORDER BY id",
            params).fetchall()
        workbook = Workbook(write_only=True)
        sheet = workbook.create_sheet("Validation_Issues")
        sheet.append(["severity", "code", "sheet", "row", "column", "field_label", "message", "recommended_action"])
        for row in rows:
            payload = self._issue_payload(row)
            sheet.append([self._escape_formula(payload[key]) for key in (
                "severity", "code", "sheet", "row", "column", "field_label", "message", "recommended_action",
            )])
        output = BytesIO()
        workbook.save(output)
        return output.getvalue()

    def error_csv(self, actor: object, *, tenant_id: int, batch_id: str,
                  severity: str | None = None, sheet: str | None = None,
                  code: str | None = None) -> bytes:
        """Return a formula-safe, value-redacted error report for lightweight repair work."""
        user = self._authorize(actor, tenant_id)
        self._batch_row(batch_id, tenant_id, int(user.user_id or 0))
        where, params = self._issue_where(
            tenant_id=tenant_id, batch_id=batch_id, severity=severity, sheet=sheet,
            code=code, include_normalizations=False,
        )
        rows = self.conn.execute(
            """SELECT severity,code,sheet_name,row_number,column_name,safe_message,recommended_action
               FROM employee_import_issues WHERE """ + where + " ORDER BY id",
            params,
        ).fetchall()
        # utf-8-sig makes Excel open Indonesian text safely without mutating workbook data.
        text = StringIO()
        writer = csv.DictWriter(
            text,
            fieldnames=["severity", "code", "sheet", "row", "column", "field_label", "message", "recommended_action"],
            lineterminator="\n",
        )
        writer.writeheader()
        for row in rows:
            payload = self._issue_payload(row)
            writer.writerow({key: self._escape_formula(payload[key]) for key in writer.fieldnames})
        return text.getvalue().encode("utf-8-sig")

    def acknowledge_warnings(self, actor: object, *, tenant_id: int, batch_id: str) -> dict[str, Any]:
        """Persist an operator acknowledgement only; it never changes Employee or candidate data."""
        user = self._authorize(actor, tenant_id)
        self._batch_row(batch_id, tenant_id, int(user.user_id or 0))
        timestamp = self._iso(self._now())
        self.conn.execute(
            """UPDATE employee_import_batches
               SET warnings_acknowledged_at=COALESCE(warnings_acknowledged_at, ?),
                   warnings_acknowledged_by_user_id=COALESCE(warnings_acknowledged_by_user_id, ?),
                   updated_at=?
               WHERE batch_id=? AND tenant_id=?""",
            (timestamp, int(user.user_id or 0), timestamp, batch_id, int(tenant_id)),
        )
        self.conn.commit()
        return self.get_batch(actor, tenant_id=tenant_id, batch_id=batch_id)

    @staticmethod
    def _issue_payload(row: Mapping[str, Any]) -> dict[str, Any]:
        payload = dict(row)
        payload["sheet"] = payload.get("sheet", payload.pop("sheet_name", None))
        payload["row"] = payload.get("row", payload.pop("row_number", None))
        payload["column"] = payload.get("column", payload.pop("column_name", None))
        payload["message"] = payload.get("message", payload.pop("safe_message", ""))
        column = str(payload.get("column") or "")
        payload["field_label"] = FIELD_LABELS.get(
            column, column.replace("_", " ").strip().title() if column else "Struktur workbook",
        )
        payload["sheet_label"] = SHEET_PURPOSES.get(str(payload.get("sheet") or ""), payload.get("sheet") or "Workbook")
        return payload

    @staticmethod
    def _issue_where(*, tenant_id: int, batch_id: str, severity: str | None = None,
                     sheet: str | None = None, column: str | None = None,
                     code: str | None = None, include_normalizations: bool = False) -> tuple[str, list[Any]]:
        clauses, params = ["tenant_id = ?", "batch_id = ?"], [int(tenant_id), batch_id]
        if not include_normalizations:
            placeholders = ",".join("?" for _ in TECHNICAL_NORMALIZATION_CODES)
            clauses.append(f"code NOT IN ({placeholders})")
            params.extend(sorted(TECHNICAL_NORMALIZATION_CODES))
        for value, column_name in ((severity, "severity"), (sheet, "sheet_name"),
                                   (column, "column_name"), (code, "code")):
            normalized = str(value or "").strip()
            if not normalized:
                continue
            if column_name == "severity" and normalized not in {"error", "warning"}:
                continue
            if column_name != "severity" and not re.fullmatch(r"[A-Za-z0-9_ -]{1,80}", normalized):
                continue
            clauses.append(f"{column_name} = ?")
            params.append(normalized)
        return " AND ".join(clauses), params

    def _operator_issue_counts(self, *, tenant_id: int, batch_id: str) -> dict[str, int]:
        placeholders = ",".join("?" for _ in TECHNICAL_NORMALIZATION_CODES)
        rows = self.conn.execute(
            f"""SELECT severity, COUNT(*) AS total
                FROM employee_import_issues
                WHERE tenant_id=? AND batch_id=? AND code NOT IN ({placeholders})
                GROUP BY severity""",
            (tenant_id, batch_id, *sorted(TECHNICAL_NORMALIZATION_CODES)),
        ).fetchall()
        counts = {"error": 0, "warning": 0}
        counts.update({str(row["severity"]): int(row["total"]) for row in rows})
        return counts

    def _normalization_summary(
        self, *, tenant_id: int, batch_id: str, parser_normalization_count: int,
    ) -> dict[str, Any]:
        placeholders = ",".join("?" for _ in TECHNICAL_NORMALIZATION_CODES)
        rows = self.conn.execute(
            f"""SELECT code, COUNT(*) AS total, COUNT(DISTINCT COALESCE(sheet_name, '')) AS sheet_count
                FROM employee_import_issues
                WHERE tenant_id=? AND batch_id=? AND code IN ({placeholders})
                GROUP BY code ORDER BY code""",
            (tenant_id, batch_id, *sorted(TECHNICAL_NORMALIZATION_CODES)),
        ).fetchall()
        persisted_count = sum(int(item["total"]) for item in rows)
        sheet_count = sum(int(item["sheet_count"]) for item in rows)
        count = max(int(parser_normalization_count), persisted_count)
        return {
            "count": count,
            "sheet_count": sheet_count,
            "codes": [str(item["code"]) for item in rows],
            "accepted": bool(count),
            "message": (
                f"{count} normalisasi teknis aman diterapkan"
                + (f" pada {sheet_count} sheet" if sheet_count else "")
                + "; nilai data bisnis tidak diubah dan file tetap dapat diproses."
                if count else "Tidak ada normalisasi teknis."
            ),
        }

    def cleanup_expired(self, *, now: datetime | None = None) -> int:
        current = self._iso(now or self._now())
        rows = self.conn.execute(
            """SELECT batch_id,storage_key FROM employee_import_batches
               WHERE status != 'EXPIRED' AND commit_status != 'COMMITTED' AND expires_at <= ?""",
            (current,)).fetchall()
        for row in rows:
            self._storage_path(row["storage_key"]).unlink(missing_ok=True)
            self.conn.execute("UPDATE employee_import_batches SET status='EXPIRED',updated_at=? WHERE batch_id=?",
                              (current, row["batch_id"]))
        if rows:
            self.conn.commit()
        return len(rows)

    def _validate_domain(self, parsed: ParsedEmployeeWorkbook, actor: EmployeeActor,
                         tenant_id: int) -> list[ImportIssue]:
        issues = BoundedImportIssueList()
        for warning in parsed.warnings:
            issues.append(ImportIssue(
                warning.code,
                warning.message,
                severity=warning.severity,
                sheet=warning.sheet,
                row=warning.row,
                column=warning.column,
                recommended_action=warning.recommended_action,
            ))
        sheet_map = {sheet.name: sheet for sheet in parsed.sheets}
        if parsed.manifest.tenant_id != int(tenant_id):
            issues.append(ImportIssue(
                "TEMPLATE_TENANT_MISMATCH_ACCEPTED",
                "Template berasal dari tenant lain; data divalidasi ulang dan akan masuk hanya ke tenant aktif.",
                severity="warning",
                sheet="__Workbook",
                row=1,
                column="structure",
            ))
        if not employee_import_manifest_signature_matches(parsed.manifest, self.secret):
            issues.append(ImportIssue(
                "TEMPLATE_SIGNATURE_MISMATCH_ACCEPTED",
                "Signature berasal dari konfigurasi aplikasi lain; workbook divalidasi penuh sebelum masuk buffer.",
                severity="warning",
                sheet="__Workbook",
                row=1,
                column="structure",
            ))
        for resolution in parsed.duplicate_name_resolutions:
            issues.append(ImportIssue(
                "DUPLICATE_NAME_LATEST_JOIN_DATE_SELECTED",
                "Nama yang sama di workbook disaring; data dengan tanggal bergabung paling akhir dipertahankan.",
                severity="warning",
                sheet="Employees",
                row=resolution.discarded_row_number,
                column="full_name",
            ))
        restricted_present = any(sheet_map.get(name) and sheet_map[name].rows
                                 for name in RESTRICTED_SHEETS)
        if restricted_present and not actor.has_any(EMPLOYEE_RESTRICTED_PERMISSIONS):
            restricted_sheet = next(name for name in sorted(RESTRICTED_SHEETS)
                                    if sheet_map.get(name) and sheet_map[name].rows)
            issues.append(ImportIssue("RESTRICTED_PERMISSION_REQUIRED",
                                      "Data restricted memerlukan permission Employee sensitif.",
                                      sheet=restricted_sheet,
                                      row=sheet_map[restricted_sheet].rows[0].row_number,
                                      column="employee_number"))
        current_refs = EmployeeImportReferenceResolver(self.conn).resolve(tenant_id=tenant_id)
        if reference_snapshot_hash(current_refs) != parsed.manifest.reference_snapshot_hash:
            issues.append(ImportIssue("REFERENCE_SNAPSHOT_STALE",
                                      "Reference template berbeda; semua kode divalidasi ulang terhadap tenant aktif.",
                                      severity="warning" if self.review_buffer_enabled else "error",
                                      sheet="References", row=1, column="code"))
        references: dict[str, set[str]] = {}
        for item in current_refs:
            references.setdefault(item.reference_type, set()).add(item.code.casefold())
        employee_rows = sheet_map["Employees"].rows
        intra_batch_numbers = {
            str(row.to_dict().get("employee_number") or "").strip().casefold()
            for row in employee_rows
            if str(row.to_dict().get("employee_number") or "").strip()
        }
        references.setdefault("employee_number", set()).update(intra_batch_numbers)
        seen: dict[str, int] = {}
        seen_work_emails: dict[str, int] = {}
        seen_primary_phones: dict[str, int] = {}
        known_batch = set()
        for row in employee_rows:
            values, row_warnings = prepare_import_employee_command(
                row.to_dict(), tenant_id=tenant_id,
                allow_legacy_fallback=parsed.manifest.template_version not in {"4", "5"},
            )
            for warning in row_warnings:
                issues.append(ImportIssue(
                    warning.code, warning.message, severity=warning.severity,
                    sheet=warning.sheet, row=row.row_number, column=warning.column,
                ))
            number = str(values.get("employee_number") or "").strip()
            folded = number.casefold()
            if not number:
                issues.append(ImportIssue("REQUIRED_FIELD_MISSING", "employee_number wajib diisi.",
                                          sheet="Employees", row=row.row_number, column="employee_number"))
            elif folded in seen:
                issues.append(ImportIssue("DUPLICATE_IN_BATCH", "employee_number duplikat dalam workbook.",
                                          sheet="Employees", row=row.row_number, column="employee_number"))
            else:
                seen[folded] = row.row_number
                known_batch.add(folded)
            work_email = str(values.get("work_email") or "").strip().casefold()
            if work_email:
                if work_email in seen_work_emails:
                    display_column = employee_import_display_column(
                        "work_email", parsed.manifest.template_version,
                    )
                    issues.append(ImportIssue(
                        "DUPLICATE_IDENTITY_IN_BATCH",
                        f"{display_column} duplikat dalam workbook.",
                        sheet="Employees", row=row.row_number,
                        column=display_column))
                else:
                    seen_work_emails[work_email] = row.row_number
            primary_phone = re.sub(r"\D", "", str(values.get("primary_phone") or ""))
            if primary_phone:
                if primary_phone in seen_primary_phones:
                    display_column = employee_import_display_column(
                        "primary_phone", parsed.manifest.template_version,
                    )
                    issues.append(ImportIssue(
                        "DUPLICATE_IDENTITY_IN_BATCH",
                        f"{display_column} duplikat dalam workbook.",
                        sheet="Employees", row=row.row_number,
                        column=display_column))
                else:
                    seen_primary_phones[primary_phone] = row.row_number
            legacy_fallback_fields = (
                {"work_email", "primary_phone", "marital_status"}
                if parsed.manifest.template_version not in {"4", "5"} else set()
            )
            for column in REQUIRED_COLUMNS["Employees"] - legacy_fallback_fields:
                if values.get(column) is None:
                    display_column = employee_import_display_column(
                        column, parsed.manifest.template_version,
                    )
                    issues.append(ImportIssue(
                        "REQUIRED_FIELD_MISSING", f"{display_column} wajib diisi.",
                        sheet="Employees", row=row.row_number, column=display_column,
                    ))
            self._check_refs(values, row.row_number, "Employees", references, issues)
            for column in ("supervisor_employee_number", "manager_employee_number"):
                target = str(values.get(column) or "").strip().casefold()
                if target and target == folded:
                    issues.append(ImportIssue("HIERARCHY_SELF_REFERENCE",
                                              f"{column} tidak boleh menunjuk Employee yang sama.",
                                              sheet="Employees", row=row.row_number, column=column))
        existing = set()
        if known_batch:
            placeholders = ",".join("?" for _ in known_batch)
            rows = self.conn.execute(
                f"""SELECT lower(employee_number) FROM employees WHERE tenant_id=? AND deleted_at IS NULL
                    AND lower(employee_number) IN ({placeholders})""", (tenant_id, *known_batch)).fetchall()
            existing = {str(row[0]).casefold() for row in rows}
        for folded in existing:
            issues.append(ImportIssue(
                "EMPLOYEE_ALREADY_EXISTS",
                "Employee Number sudah terdaftar pada tenant aktif; import hanya membuat Employee baru dan tidak akan menimpa data existing.",
                sheet="Employees", row=seen[folded], column="employee_number",
            ))
        addresses: dict[str, list[Mapping[str, Any]]] = {}
        family_keys: set[tuple[str, str, str, str]] = set()
        emergency_priorities: set[tuple[str, int]] = set()
        emergency_primary: dict[str, int] = {}
        contract_keys: set[tuple[str, str]] = set()
        education_keys: set[tuple[str, ...]] = set()
        experience_keys: set[tuple[str, ...]] = set()
        certification_keys: set[tuple[str, ...]] = set()
        bank_keys: set[tuple[str, str]] = set()
        bank_primary: dict[str, int] = {}
        payroll_profiles: set[str] = set()
        compliance_keys: set[tuple[str, str, str]] = set()
        additional_profiles: set[str] = set()
        medical_profiles: set[str] = set()
        skill_keys: set[tuple[str, str]] = set()
        language_keys: set[tuple[str, str]] = set()
        for sheet_name, sheet in sheet_map.items():
            if sheet_name in {"Instructions", "References", "Employees"}:
                continue
            for row in sheet.rows:
                values, child_warnings = prepare_import_child_payload(sheet_name, row.to_dict())
                for warning in child_warnings:
                    issues.append(ImportIssue(
                        warning.code, warning.message, severity=warning.severity,
                        sheet=warning.sheet, row=row.row_number, column=warning.column,
                    ))
                number = str(values.get("employee_number") or "").strip().casefold()
                for column in REQUIRED_COLUMNS.get(sheet_name, ()):
                    if values.get(column) is None:
                        issues.append(ImportIssue("REQUIRED_FIELD_MISSING", f"{column} wajib diisi.",
                                                  sheet=sheet_name, row=row.row_number, column=column))
                if number not in known_batch:
                    issues.append(ImportIssue("PARENT_EMPLOYEE_NOT_FOUND",
                                              "Child row tidak memiliki parent pada sheet Employees.",
                                              sheet=sheet_name, row=row.row_number, column="employee_number"))
                self._check_refs(values, row.row_number, sheet_name, references, issues)
                try:
                    validation_payload = {
                        key: value for key, value in values.items() if key != "employee_number"}
                    if sheet_name == "Bank_Accounts":
                        if validation_payload.pop("bank_code", None):
                            raise EmployeeValidationError(
                                "bank_code belum didukung tanpa master bank aktif; gunakan bank_name_fallback.",
                                details={"field": "bank_code"})
                        validation_payload["bank_name"] = validation_payload.pop(
                            "bank_name_fallback", None)
                        validation_payload["verification_status"] = "unverified"
                        validation_payload["document_id"] = None
                    elif sheet_name == "Payroll_Finance":
                        validation_payload["verification_status"] = "unverified"
                    elif sheet_name == "Legal_Compliance":
                        validation_payload["status"] = "pending_verification"
                        validation_payload["document_id"] = None
                    SHEET_VALIDATORS[sheet_name](validation_payload)
                except EmployeeValidationError as exc:
                    issues.append(ImportIssue("CHILD_FIELD_INVALID", exc.message, sheet=sheet_name,
                                              row=row.row_number,
                                              column=str(exc.details.get("field") or "row")))
                if sheet_name == "Legal_Compliance":
                    compatibility_fields = {
                        "npwp": "tax_number",
                        "bpjs_kesehatan": "bpjs_health_number",
                        "bpjs_tk": "bpjs_employment_number",
                    }
                    compatibility_field = compatibility_fields.get(
                        str(values.get("compliance_type") or "").strip().casefold()
                    )
                    document_number = values.get("document_number")
                    if compatibility_field and document_number and not import_compatibility_value_is_valid(
                        compatibility_field, document_number
                    ):
                        issues.append(ImportIssue(
                            "IMPORT_COMPATIBILITY_MIRROR_DEFERRED",
                            f"{compatibility_field} tidak valid untuk Payroll Finance; data legal disimpan tanpa mirror dan wajib dilengkapi.",
                            severity="warning", sheet=sheet_name, row=row.row_number,
                            column="document_number",
                        ))
                if sheet_name == "Addresses":
                    addresses.setdefault(number, []).append(values)
                elif sheet_name == "Family_Members":
                    key = (number, str(values.get("relationship") or "").casefold(),
                           str(values.get("full_name") or "").casefold(),
                           str(values.get("birth_date") or ""))
                    if key in family_keys:
                        issues.append(ImportIssue("FAMILY_DUPLICATE", "Anggota keluarga duplikat.",
                                                  sheet=sheet_name, row=row.row_number,
                                                  column="full_name"))
                    family_keys.add(key)
                elif sheet_name == "Emergency_Contacts":
                    priority_key = (number, int(values.get("priority_order") or 1))
                    if priority_key in emergency_priorities:
                        issues.append(ImportIssue("EMERGENCY_PRIORITY_DUPLICATE",
                                                  "Priority kontak darurat duplikat.", sheet=sheet_name,
                                                  row=row.row_number, column="priority_order"))
                    emergency_priorities.add(priority_key)
                    if values.get("is_primary") is True:
                        emergency_primary[number] = emergency_primary.get(number, 0) + 1
                        if emergency_primary[number] > 1:
                            issues.append(ImportIssue("EMERGENCY_PRIMARY_DUPLICATE",
                                                      "Maksimal satu kontak darurat primary.",
                                                      sheet=sheet_name, row=row.row_number,
                                                      column="is_primary"))
                elif sheet_name == "Contracts":
                    key = (number, str(values.get("contract_number") or "").casefold())
                    if key in contract_keys:
                        issues.append(ImportIssue("CONTRACT_DUPLICATE", "Nomor kontrak duplikat.",
                                                  sheet=sheet_name, row=row.row_number,
                                                  column="contract_number"))
                    contract_keys.add(key)
                elif sheet_name == "Educations":
                    key = (number,) + tuple(str(values.get(column) or "").strip().casefold()
                                            for column in ("institution_name", "education_level",
                                                           "major", "graduation_year"))
                    if key in education_keys:
                        issues.append(ImportIssue("EDUCATION_DUPLICATE", "Data pendidikan duplikat.",
                                                  sheet=sheet_name, row=row.row_number,
                                                  column="institution_name"))
                    education_keys.add(key)
                elif sheet_name == "Work_Experiences":
                    key = (number,) + tuple(str(values.get(column) or "").strip().casefold()
                                            for column in ("company_name", "position_name", "start_date"))
                    if key in experience_keys:
                        issues.append(ImportIssue("WORK_EXPERIENCE_DUPLICATE",
                                                  "Pengalaman kerja duplikat.", sheet=sheet_name,
                                                  row=row.row_number, column="company_name"))
                    experience_keys.add(key)
                elif sheet_name == "Certifications":
                    key = (number,) + tuple(str(values.get(column) or "").strip().casefold()
                                            for column in ("certification_name", "issuing_organization",
                                                           "certificate_number", "issue_date"))
                    if key in certification_keys:
                        issues.append(ImportIssue("CERTIFICATION_DUPLICATE", "Sertifikasi duplikat.",
                                                  sheet=sheet_name, row=row.row_number,
                                                  column="certification_name"))
                    certification_keys.add(key)
                elif sheet_name == "Bank_Accounts":
                    key = (number, str(values.get("account_number") or "").strip().casefold())
                    if key in bank_keys:
                        issues.append(ImportIssue("BANK_ACCOUNT_DUPLICATE", "Rekening bank duplikat.",
                                                  sheet=sheet_name, row=row.row_number,
                                                  column="account_number"))
                    bank_keys.add(key)
                    if values.get("is_primary") is True:
                        bank_primary[number] = bank_primary.get(number, 0) + 1
                        if bank_primary[number] > 1:
                            issues.append(ImportIssue("BANK_PRIMARY_DUPLICATE",
                                                      "Maksimal satu rekening primary per Employee.",
                                                      sheet=sheet_name, row=row.row_number,
                                                      column="is_primary"))
                elif sheet_name == "Payroll_Finance":
                    if number in payroll_profiles:
                        issues.append(ImportIssue("PAYROLL_FINANCE_DUPLICATE",
                                                  "Maksimal satu profil Payroll Finance per Employee.",
                                                  sheet=sheet_name, row=row.row_number,
                                                  column="employee_number"))
                    payroll_profiles.add(number)
                elif sheet_name == "Legal_Compliance":
                    key = (number, str(values.get("compliance_type") or "").strip().casefold(),
                           str(values.get("document_number") or "").strip().casefold())
                    if key in compliance_keys:
                        issues.append(ImportIssue("LEGAL_COMPLIANCE_DUPLICATE",
                                                  "Legal compliance duplikat.", sheet=sheet_name,
                                                  row=row.row_number, column="document_number"))
                    compliance_keys.add(key)
                elif sheet_name == "Additional_Profile":
                    if number in additional_profiles:
                        issues.append(ImportIssue(
                            "ADDITIONAL_PROFILE_DUPLICATE",
                            "Maksimal satu Additional Profile per Employee.",
                            sheet=sheet_name, row=row.row_number, column="employee_number"))
                    additional_profiles.add(number)
                elif sheet_name == "Medical_Notes":
                    if number in medical_profiles:
                        issues.append(ImportIssue(
                            "MEDICAL_NOTES_DUPLICATE",
                            "Maksimal satu Medical Notes per Employee.",
                            sheet=sheet_name, row=row.row_number, column="employee_number"))
                    medical_profiles.add(number)
                elif sheet_name == "Skills":
                    key = (number, str(values.get("skill_name") or "").strip().casefold())
                    if key in skill_keys:
                        issues.append(ImportIssue(
                            "SKILL_DUPLICATE", "Skill duplikat untuk Employee yang sama.",
                            sheet=sheet_name, row=row.row_number, column="skill_name"))
                    skill_keys.add(key)
                elif sheet_name == "Languages":
                    key = (number, str(values.get("language_name") or "").strip().casefold())
                    if key in language_keys:
                        issues.append(ImportIssue(
                            "LANGUAGE_DUPLICATE", "Language duplikat untuk Employee yang sama.",
                            sheet=sheet_name, row=row.row_number, column="language_name"))
                    language_keys.add(key)
        for row in employee_rows:
            values, _warnings = prepare_import_employee_command(
                row.to_dict(), tenant_id=tenant_id,
                allow_legacy_fallback=parsed.manifest.template_version not in {"4", "5"},
            )
            number = str(values.get("employee_number") or "").strip().casefold()
            registered = [item for item in addresses.get(number, [])
                          if item.get("address_type") == "registered" and item.get("is_primary") is True]
            if len(registered) != 1:
                issues.append(ImportIssue("PRIMARY_REGISTERED_ADDRESS_REQUIRED",
                                          "Employee wajib memiliki tepat satu alamat registered primary.",
                                          sheet="Employees", row=row.row_number, column="employee_number"))
                continue
            if any(values.get(column) is None for column in REQUIRED_COLUMNS["Employees"]):
                # The row already has one precise REQUIRED_FIELD_MISSING issue per
                # absent template field; avoid a second, canonical-name error from
                # the aggregate validator.
                continue
            command = dict(values)
            if parsed.manifest.template_version == "5":
                try:
                    command = resolve_import_structure_codes(self.conn, tenant_id=tenant_id, values=command)
                except EmployeeValidationError as exc:
                    issues.append(ImportIssue(str(exc.details.get("code") or "STRUCTURE_REFERENCE_INVALID"),
                                              exc.message, sheet="Employees", row=row.row_number,
                                              column=str(exc.details.get("field") or "organization_unit_code")))
                    continue
            else:
                command.pop("position_code", None); command.pop("job_level_code", None)
            command.pop("grade_code", None); command.pop("supervisor_employee_number", None)
            command.pop("manager_employee_number", None); command.pop("reports_to_position_code", None)
            command["registered_address"] = {
                key: value for key, value in registered[0].items()
                if key != "employee_number"
            }
            try:
                validate_draft_employee_create_command(command)
            except EmployeeValidationError as exc:
                field = str(exc.details.get("field") or "employee")
                field = employee_import_display_column(field, parsed.manifest.template_version)
                issues.append(ImportIssue("EMPLOYEE_FIELD_INVALID", exc.message, sheet="Employees",
                                          row=row.row_number, column=field))
        self._append_hierarchy_cycle_issue(employee_rows, tenant_id, issues)
        return issues.finalize()

    def _append_hierarchy_cycle_issue(self, employee_rows, tenant_id, issues):
        employment_columns = {
            str(row[1]) for row in self.conn.execute("PRAGMA table_info(employee_employments)")
        }
        supervisor_expr = "em.supervisor_employee_id" if "supervisor_employee_id" in employment_columns else "NULL"
        manager_expr = "em.manager_employee_id" if "manager_employee_id" in employment_columns else "NULL"
        existing_rows = self.conn.execute(
            f"""SELECT e.id,e.employee_number,{supervisor_expr} AS supervisor_employee_id,
                      {manager_expr} AS manager_employee_id
               FROM employees e LEFT JOIN employee_employments em ON em.employee_id=e.id
               WHERE e.tenant_id=? AND e.deleted_at IS NULL AND COALESCE(e.is_active,0)=1""",
            (tenant_id,)).fetchall()
        id_to_number = {int(row["id"]): str(row["employee_number"]).casefold() for row in existing_rows}
        graph = {
            str(row["employee_number"]).casefold(): {
                id_to_number[int(target)] for target in (row["supervisor_employee_id"], row["manager_employee_id"])
                if target is not None and int(target) in id_to_number
            }
            for row in existing_rows
        }
        batch_rows = {str(row.to_dict().get("employee_number") or "").casefold(): row for row in employee_rows}
        for number, row in batch_rows.items():
            values = row.to_dict()
            graph[number] = {
                str(value).casefold() for value in (
                    values.get("supervisor_employee_number"), values.get("manager_employee_number"))
                if value
            }
        visiting: set[str] = set(); visited: set[str] = set()
        def visit(node):
            if node in visiting:
                return True
            if node in visited:
                return False
            visiting.add(node)
            cyclic = any(visit(target) for target in graph.get(node, set()))
            visiting.remove(node); visited.add(node)
            return cyclic
        for number, row in batch_rows.items():
            if visit(number):
                issues.append(ImportIssue("HIERARCHY_CYCLE",
                                          "Hierarchy supervisor/manager membentuk cycle.",
                                          sheet="Employees", row=row.row_number,
                                          column="supervisor_employee_number"))
                break

    @staticmethod
    def _check_refs(values, row_number, sheet_name, references, issues):
        from .import_template import FIELD_REFERENCE_TYPES
        for column, reference_type in FIELD_REFERENCE_TYPES.items():
            value = values.get(column)
            normalized = ("yes" if value is True else "no" if value is False else str(value).casefold())
            if value is not None and normalized not in references.get(reference_type, set()):
                issues.append(ImportIssue("REFERENCE_NOT_FOUND", f"{column} tidak ada pada reference aktif.",
                                          sheet=sheet_name, row=row_number, column=column))

    def _finish(self, batch_id, parsed, issues, now, *, parser_rejection_class=None):
        timestamp = self._iso(now)
        self.conn.execute("DELETE FROM employee_import_issues WHERE batch_id=?", (batch_id,))
        for issue in issues:
            self.conn.execute(
                """INSERT INTO employee_import_issues
                   (tenant_id,batch_id,severity,code,sheet_name,row_number,column_name,safe_message,
                    recommended_action,created_at)
                   SELECT tenant_id,?,?,?,?,?,?,?,?,? FROM employee_import_batches WHERE batch_id=?""",
                (batch_id, issue.severity, issue.code, issue.sheet, issue.row, issue.column,
                 issue.message, _recommended_action_for_issue(issue), timestamp, batch_id))
        employee_count = len(parsed.sheet("Employees").rows) if parsed else 0
        child_count = sum(len(sheet.rows) for sheet in parsed.sheets if sheet.name not in {"Instructions", "References", "Employees"}) if parsed else 0
        errors = sum(issue.severity == "error" for issue in issues)
        warnings = sum(issue.severity == "warning" for issue in issues)
        preview = self._masked_preview(parsed) if parsed else []
        parser_stats = parsed.stats if parsed else None
        self.conn.execute(
            """UPDATE employee_import_batches SET status=?,template_version=?,reference_snapshot_hash=?,
               employee_count=?,child_count=?,issue_count=?,error_count=?,warning_count=?,preview_json=?,
               parser_duration_ms=?,parser_physical_rows=?,parser_physical_cells=?,parser_effective_rows=?,
               parser_effective_cells=?,parser_employee_rows=?,parser_child_rows=?,parser_normalization_count=?,
               parser_rejection_class=?,updated_at=?,validated_at=?
               WHERE batch_id=?""",
            ("INVALID" if errors else "READY", parsed.manifest.template_version if parsed else None,
             parsed.manifest.reference_snapshot_hash if parsed else None, employee_count, child_count,
             len(issues), errors, warnings, json.dumps(preview, ensure_ascii=False, separators=(",", ":")),
             round(parsed.parse_seconds * 1000, 3) if parsed else None,
             parser_stats.physical_rows if parser_stats else 0,
             parser_stats.physical_cells if parser_stats else 0,
             parser_stats.effective_rows if parser_stats else 0,
             parser_stats.effective_cells if parser_stats else 0,
             parser_stats.employee_rows if parser_stats else 0,
             parser_stats.child_rows if parser_stats else 0,
             parser_stats.safe_normalization_count if parser_stats else 0,
             parser_stats.rejection_class if parser_stats else parser_rejection_class,
             timestamp, timestamp, batch_id))
        self.conn.commit()

    @staticmethod
    def _masked_preview(parsed):
        rows = []
        for row in parsed.sheet("Employees").rows[:25]:
            item = {}
            for key, value in row.to_dict().items():
                if key in SENSITIVE_COLUMNS and value is not None:
                    text = str(value)
                    item[key] = (text[:2] + "***" + text[-2:]) if len(text) > 4 else "***"
                elif isinstance(value, (date, datetime)):
                    item[key] = value.isoformat()
                else:
                    item[key] = value
            item["_row"] = row.row_number
            rows.append(item)
        return rows

    def _authorize(self, actor, tenant_id):
        user = EmployeeActor.from_obj(actor)
        if not user.user_id or not user.has_any(IMPORT_PERMISSIONS):
            raise EmployeeServiceForbidden("Permission import Employee diperlukan.")
        if user.role not in {"owner", "hr_superadmin"} and user.tenant_id != int(tenant_id):
            raise EmployeeServiceForbidden("Batch import berada di tenant berbeda.")
        return user

    def _batch_row(self, batch_id, tenant_id, actor_user_id):
        if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", str(batch_id)):
            raise EmployeeServiceNotFound("Batch import tidak ditemukan.")
        row = self.conn.execute(
            """SELECT * FROM employee_import_batches WHERE batch_id=? AND tenant_id=? AND actor_user_id=?""",
            (batch_id, int(tenant_id), int(actor_user_id))).fetchone()
        if row is None:
            raise EmployeeServiceNotFound("Batch import tidak ditemukan.")
        return row

    def _set_status(self, batch_id, status, timestamp):
        updated = self.conn.execute(
            "UPDATE employee_import_batches SET status=?,updated_at=? WHERE batch_id=? AND status='UPLOADED'",
            (status, timestamp, batch_id)).rowcount
        if updated != 1:
            raise RuntimeError("Invalid import batch transition")
        self.conn.commit()

    def _storage_path(self, key):
        target = (self.root / key).resolve()
        if self.root != target and self.root not in target.parents:
            raise EmployeeValidationError("Storage key import tidak valid.")
        return target

    @staticmethod
    def _safe_filename(value):
        name = Path(str(value or "")).name
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._ -]{0,180}\.xlsx", name, re.I):
            raise EmployeeValidationError("Nama file XLSX tidak valid.")
        return name

    @staticmethod
    def _escape_formula(value):
        if isinstance(value, str) and value[:1] in {"=", "+", "-", "@"}:
            return "'" + value
        return value

    def _now(self):
        value = self.clock()
        if value.tzinfo is None:
            raise ValueError("Import clock must be timezone-aware")
        return value.astimezone(timezone.utc).replace(microsecond=0)

    @staticmethod
    def _iso(value):
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
