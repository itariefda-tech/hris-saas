"""Secure, database-neutral XLSX parser for Employee import.

This module owns only the untrusted file boundary. It deliberately does not import
application, repository, database, permission, or Employee mutation modules.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import hmac
from io import BytesIO
import json
from pathlib import PurePosixPath
import re
import stat
import time
from typing import Any, Iterable, Mapping, Union
import zipfile

from defusedxml import ElementTree as SafeElementTree
from defusedxml.common import DefusedXmlException
from openpyxl import load_workbook
from openpyxl.utils.cell import column_index_from_string, range_boundaries
from openpyxl.utils.exceptions import InvalidFileException


XLSX_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
OLE_COMPOUND_MAGIC = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"
ZIP_MAGICS = (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08")

MANIFEST_KEYS = (
    "template_kind",
    "template_version",
    "schema_contract_version",
    "tenant_id",
    "generated_at",
    "generated_by_user_id",
    "expires_at",
    "reference_snapshot_hash",
    "nonce",
    "signature",
)
SIGNED_MANIFEST_KEYS = MANIFEST_KEYS[:-1]

_DATE_FIELDS = {
    "birth_date",
    "join_date",
    "probation_start_date",
    "probation_end_date",
    "permanent_date",
    "start_date",
    "end_date",
    "issue_date",
    "expiry_date",
    "issued_date",
    "payroll_effective_date",
    "last_medical_check_date",
}
_BOOLEAN_FIELDS = {
    "example_only",
    "is_primary",
    "is_same_as_registered",
    "is_dependent",
    "is_current",
}
_INTEGER_FIELDS = {"sort_order", "priority_order", "start_year", "graduation_year"}
_DECIMAL_FIELDS = {"gpa", "height_cm", "weight_kg"}

_FORBIDDEN_ENTRY_FRAGMENTS = (
    "vbaproject",
    "/activex/",
    "/embeddings/",
    "/externallinks/",
    "/connections.xml",
    "/querytables/",
    "/customxml/",
    "/ctrlprops/",
    "/media/",
    "/pivot",
    "/slicer",
    "/model/",
    "_xmlsignatures/",
)
_FORBIDDEN_CONTENT_TYPE_FRAGMENTS = (
    "macroenabled",
    "vbaproject",
    "activex",
    "oleobject",
    "externalLink".lower(),
)
_ALLOWED_RELATIONSHIP_SUFFIXES = {
    "officeDocument",
    "core-properties",
    "extended-properties",
    "custom-properties",
    "worksheet",
    "styles",
    "theme",
    "sharedStrings",
    "calcChain",
    "comments",
    "vmlDrawing",
}

_CELL_COORDINATE_RE = re.compile(r"^([A-Za-z]{1,3})([1-9][0-9]*)$")


def _parser_rejection_class(code: str) -> str:
    if code in {"FILE_TOO_LARGE", "XLSX_RESOURCE_LIMIT_EXCEEDED"}:
        return "resource"
    if code in {
        "XLSX_ENCRYPTED",
        "XLSX_UNSAFE_CONTENT",
        "FORMULA_NOT_ALLOWED",
        "TEMPLATE_TENANT_MISMATCH",
        "TEMPLATE_SIGNATURE_INVALID",
    }:
        return "security"
    if code in {"CELL_TYPE_INVALID"}:
        return "cell_type"
    if code.startswith("TEMPLATE_"):
        return "template_contract"
    if code.startswith("SHEET_") or code in {
        "HEADER_MISMATCH",
        "CELL_OUTSIDE_CONTRACT",
        "WORKSHEET_STRUCTURE_INVALID",
    }:
        return "workbook_structure"
    if code in {"FILE_TYPE_UNSUPPORTED", "XLSX_CORRUPT"}:
        return "file_structure"
    return "parser"


def _parser_recommended_action(code: str) -> str:
    rejection_class = _parser_rejection_class(code)
    if rejection_class == "resource":
        return "Kurangi data atau struktur workbook, lalu unggah ulang memakai template resmi yang baru."
    if rejection_class == "security":
        return "Hapus formula, macro, link, atau komponen aktif; gunakan template resmi tanpa mengubah manifest."
    if rejection_class == "cell_type":
        return "Perbaiki format cell sesuai komentar header, simpan, lalu unggah ulang."
    if rejection_class in {"template_contract", "workbook_structure"}:
        return "Unduh template resmi terbaru dan salin hanya nilai data ke kolom yang tersedia."
    return "Unduh ulang template resmi; bila tetap gagal, laporkan file tanpa menyalin data sensitif ke pesan."


class EmployeeImportParserError(Exception):
    """Structured parser failure that never embeds an untrusted cell value."""

    status_code = 422

    def __init__(
        self,
        code: str,
        message: str,
        *,
        sheet: str | None = None,
        row: int | None = None,
        column: str | None = None,
        details: Mapping[str, Any] | None = None,
        recommended_action: str | None = None,
    ):
        super().__init__(message)
        self.code = code
        self.message = message
        self.rejection_class = _parser_rejection_class(code)
        self.recommended_action = recommended_action or _parser_recommended_action(code)
        safe_details: dict[str, Any] = dict(details or {})
        if sheet is not None:
            safe_details["sheet"] = sheet
        if row is not None:
            safe_details["row"] = row
        if column is not None:
            safe_details["column"] = column
        self.details = safe_details

    def to_dict(self) -> dict[str, Any]:
        return {
            "ok": False,
            "code": self.code,
            "message": self.message,
            "details": dict(self.details),
            "rejection_class": self.rejection_class,
            "recommended_action": self.recommended_action,
        }


@dataclass(frozen=True)
class EmployeeImportParserLimits:
    max_file_bytes: int = 10 * 1024 * 1024
    max_zip_entries: int = 256
    max_total_uncompressed_bytes: int = 50 * 1024 * 1024
    max_entry_uncompressed_bytes: int = 20 * 1024 * 1024
    max_compression_ratio: float = 100.0
    compression_ratio_min_bytes: int = 4096
    max_sheets: int = 18
    max_rows_per_sheet: int = 3001
    max_total_rows: int = 4000
    max_columns: int = 64
    max_non_empty_cells: int = 100_000
    max_structural_rows_per_sheet: int = 10_000
    max_total_structural_rows: int = 50_000
    max_structural_cells_per_sheet: int = 200_000
    max_total_structural_cells: int = 300_000
    max_structural_row_index: int = 10_000
    max_structural_column_index: int = 256
    max_text_length: int = 10_000
    max_employee_rows: int = 500
    max_child_rows: int = 2_500
    max_parse_seconds: float = 30.0


DEFAULT_LIMITS = EmployeeImportParserLimits()


@dataclass(frozen=True)
class ColumnContract:
    name: str
    value_type: str = "text"


@dataclass(frozen=True)
class SheetContract:
    name: str
    columns: tuple[ColumnContract, ...]
    category: str

    @property
    def headers(self) -> tuple[str, ...]:
        return tuple(column.name for column in self.columns)


@dataclass(frozen=True)
class WorkbookContract:
    template_kind: str
    template_version: str
    schema_contract_version: str
    sheets: tuple[SheetContract, ...]

    def sheet(self, name: str) -> SheetContract:
        for sheet in self.sheets:
            if sheet.name == name:
                return sheet
        raise KeyError(name)

    @property
    def sheet_names(self) -> tuple[str, ...]:
        return tuple(sheet.name for sheet in self.sheets)


def _columns(*names: str) -> tuple[ColumnContract, ...]:
    values = []
    for name in names:
        if name in _DATE_FIELDS:
            value_type = "date"
        elif name in _BOOLEAN_FIELDS:
            value_type = "boolean"
        elif name in _INTEGER_FIELDS:
            value_type = "integer"
        elif name in _DECIMAL_FIELDS:
            value_type = "decimal"
        else:
            value_type = "text"
        values.append(ColumnContract(name, value_type))
    return tuple(values)


EMPLOYEE_IMPORT_V1_CONTRACT = WorkbookContract(
    template_kind="employee_create_only",
    template_version="1",
    schema_contract_version="employee_import_v1",
    sheets=(
        SheetContract("Instructions", _columns("section", "instruction"), "metadata"),
        SheetContract(
            "Employees",
            _columns(
                "employee_number",
                "full_name",
                "work_email",
                "primary_phone",
                "gender",
                "marital_status",
                "birth_place",
                "birth_date",
                "religion",
                "blood_type",
                "nationality",
                "personal_email",
                "secondary_phone",
                "employment_type",
                "join_date",
                "probation_start_date",
                "probation_end_date",
                "permanent_date",
                "work_phone",
                "project_or_division_name",
                "position_code",
                "job_level_code",
                "grade_code",
                "supervisor_employee_number",
                "manager_employee_number",
                "reports_to_position_code",
                "example_only",
            ),
            "employee",
        ),
        SheetContract(
            "Addresses",
            _columns(
                "employee_number",
                "address_type",
                "address_line",
                "province",
                "city",
                "district",
                "subdistrict",
                "postal_code",
                "is_primary",
                "is_same_as_registered",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Family_Members",
            _columns(
                "employee_number",
                "relationship",
                "full_name",
                "gender",
                "birth_place",
                "birth_date",
                "birth_notes",
                "phone_number",
                "is_dependent",
                "sort_order",
                "notes",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Emergency_Contacts",
            _columns(
                "employee_number",
                "full_name",
                "relationship",
                "phone_number",
                "alternate_phone",
                "address",
                "priority_order",
                "is_primary",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Contracts",
            _columns(
                "employee_number",
                "contract_number",
                "contract_type",
                "start_date",
                "end_date",
                "notes",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Educations",
            _columns(
                "employee_number",
                "education_level",
                "institution_name",
                "major",
                "start_year",
                "graduation_year",
                "gpa",
                "certificate_number",
                "notes",
                "sort_order",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Work_Experiences",
            _columns(
                "employee_number",
                "company_name",
                "position_name",
                "industry",
                "start_date",
                "end_date",
                "is_current",
                "job_description",
                "reason_for_leaving",
                "reference_contact",
                "sort_order",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Certifications",
            _columns(
                "employee_number",
                "certification_name",
                "issuing_organization",
                "certificate_number",
                "issue_date",
                "expiry_date",
                "notes",
                "sort_order",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Payroll_Finance",
            _columns(
                "employee_number",
                "tax_status",
                "ptkp_status",
                "payment_method",
                "payroll_effective_date",
                "currency",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Legal_Compliance",
            _columns(
                "employee_number",
                "compliance_type",
                "document_number",
                "issued_date",
                "expiry_date",
                "issuing_authority",
                "notes",
                "notification_hook_key",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Additional_Profile",
            _columns(
                "employee_number",
                "shirt_size",
                "pants_size",
                "jacket_size",
                "shoe_size",
                "helmet_size",
                "height_cm",
                "weight_kg",
                "general_notes",
                "hobbies",
                "example_only",
            ),
            "child",
        ),
        SheetContract(
            "Skills",
            _columns(
                "employee_number", "skill_name", "skill_level", "notes", "sort_order", "example_only"
            ),
            "child",
        ),
        SheetContract(
            "Languages",
            _columns(
                "employee_number", "language_name", "language_level", "notes", "sort_order", "example_only"
            ),
            "child",
        ),
        SheetContract("References", _columns("reference_type", "code", "label"), "metadata"),
        SheetContract(
            "__Manifest",
            (ColumnContract("key", "text"), ColumnContract("value", "manifest")),
            "manifest",
        ),
    ),
)

_BANK_ACCOUNTS_SHEET = SheetContract(
    "Bank_Accounts",
    _columns("employee_number", "bank_code", "bank_name_fallback", "bank_branch",
             "account_number", "account_holder_name", "is_primary", "example_only"),
    "child",
)
_v2_sheets = list(EMPLOYEE_IMPORT_V1_CONTRACT.sheets)
_v2_sheets.insert(
    next(index for index, sheet in enumerate(_v2_sheets) if sheet.name == "Payroll_Finance"),
    _BANK_ACCOUNTS_SHEET,
)
EMPLOYEE_IMPORT_V2_CONTRACT = WorkbookContract(
    template_kind="employee_create_only",
    template_version="2",
    schema_contract_version="employee_import_v2",
    sheets=tuple(_v2_sheets),
)

_MEDICAL_NOTES_SHEET = SheetContract(
    "Medical_Notes",
    _columns(
        "employee_number",
        "allergy_notes",
        "medical_condition_notes",
        "medication_notes",
        "work_restriction_notes",
        "last_medical_check_date",
        "medical_clearance_status",
        "example_only",
    ),
    "child",
)
_v3_sheets = list(EMPLOYEE_IMPORT_V2_CONTRACT.sheets)
_v3_sheets.insert(
    next(index for index, sheet in enumerate(_v3_sheets) if sheet.name == "Skills"),
    _MEDICAL_NOTES_SHEET,
)
EMPLOYEE_IMPORT_V3_CONTRACT = WorkbookContract(
    template_kind="employee_create_only",
    template_version="3",
    schema_contract_version="employee_import_v3",
    sheets=tuple(_v3_sheets),
)

# V4 uses the same language as Add Employee for the primary contact fields.
# Downstream services still receive canonical work_email/primary_phone keys after
# parser normalization. personal_email is deliberately omitted from this bulk
# create template to remove the ambiguous choice between two email columns.
_v4_sheets = list(EMPLOYEE_IMPORT_V3_CONTRACT.sheets)
_v4_employee_columns: list[ColumnContract] = []
for _column in EMPLOYEE_IMPORT_V3_CONTRACT.sheet("Employees").columns:
    if _column.name == "work_email":
        _v4_employee_columns.append(ColumnContract("email", "text"))
    elif _column.name == "primary_phone":
        _v4_employee_columns.append(ColumnContract("phone", "text"))
    elif _column.name == "personal_email":
        continue
    else:
        _v4_employee_columns.append(_column)
_v4_sheets[
    next(index for index, sheet in enumerate(_v4_sheets) if sheet.name == "Employees")
] = SheetContract("Employees", tuple(_v4_employee_columns), "employee")
EMPLOYEE_IMPORT_V4_CONTRACT = WorkbookContract(
    template_kind="employee_create_only",
    template_version="4",
    schema_contract_version="employee_import_v4",
    sheets=tuple(_v4_sheets),
)

# V5 adds canonical Organization Structure references.  The import contract uses
# immutable codes rather than display names so a Structure rename cannot change
# the meaning of a previously prepared workbook.
_v5_sheets = list(EMPLOYEE_IMPORT_V4_CONTRACT.sheets)
_v5_employee_columns: list[ColumnContract] = []
for _column in EMPLOYEE_IMPORT_V4_CONTRACT.sheet("Employees").columns:
    _v5_employee_columns.append(_column)
    if _column.name == "project_or_division_name":
        _v5_employee_columns.extend(_columns("organization_unit_code"))
_v5_sheets[
    next(index for index, sheet in enumerate(_v5_sheets) if sheet.name == "Employees")
] = SheetContract("Employees", tuple(_v5_employee_columns), "employee")
EMPLOYEE_IMPORT_V5_CONTRACT = WorkbookContract(
    template_kind="employee_create_only",
    template_version="5",
    schema_contract_version="employee_import_v5",
    sheets=tuple(_v5_sheets),
)


NeutralValue = Union[str, int, Decimal, bool, date, None]


@dataclass(frozen=True)
class NeutralSheetRow:
    row_number: int
    values: tuple[tuple[str, NeutralValue], ...]

    def to_dict(self) -> dict[str, NeutralValue]:
        return dict(self.values)


@dataclass(frozen=True)
class ParsedSheet:
    name: str
    headers: tuple[str, ...]
    rows: tuple[NeutralSheetRow, ...]


@dataclass(frozen=True)
class DuplicateEmployeeNameResolution:
    """A deterministic, privacy-safe record of a duplicate-name import decision."""

    discarded_row_number: int
    kept_row_number: int


@dataclass(frozen=True)
class SupersededEmployeeImportCandidate:
    employee_row: NeutralSheetRow
    kept_row_number: int
    child_rows: tuple[tuple[str, NeutralSheetRow], ...] = ()


@dataclass(frozen=True)
class EmployeeImportManifest:
    template_kind: str
    template_version: str
    schema_contract_version: str
    tenant_id: int
    generated_at: datetime
    generated_by_user_id: int
    expires_at: datetime
    reference_snapshot_hash: str
    nonce: str
    signature: str

    def signed_mapping(self) -> dict[str, object]:
        return {
            "template_kind": self.template_kind,
            "template_version": self.template_version,
            "schema_contract_version": self.schema_contract_version,
            "tenant_id": self.tenant_id,
            "generated_at": self.generated_at,
            "generated_by_user_id": self.generated_by_user_id,
            "expires_at": self.expires_at,
            "reference_snapshot_hash": self.reference_snapshot_hash,
            "nonce": self.nonce,
        }


@dataclass(frozen=True)
class XlsxPreflightReport:
    file_sha256: str
    file_size: int
    zip_entry_count: int
    total_uncompressed_bytes: int
    maximum_compression_ratio: float
    worksheet_structures: tuple["WorksheetXmlStats", ...] = ()


@dataclass(frozen=True)
class WorksheetXmlStats:
    archive_path: str
    dimension_ref: str | None
    dimension_reconstructed: bool
    row_nodes: int
    cell_nodes: int
    empty_formatted_rows: int
    maximum_row_index: int
    maximum_column_index: int


@dataclass(frozen=True)
class WorksheetParseStats:
    sheet: str
    physical_rows: int
    physical_cells: int
    effective_rows: int
    effective_cells: int
    maximum_effective_row: int
    maximum_effective_column: int
    dimension_reconstructed: bool
    empty_formatted_rows_ignored: int


@dataclass(frozen=True)
class EmployeeImportParserWarning:
    code: str
    message: str
    sheet: str
    row: int = 1
    column: str = "structure"
    severity: str = "warning"
    recommended_action: str = "Tidak perlu mengubah nilai data; gunakan template resmi baru bila warning berulang."
    details: tuple[tuple[str, int], ...] = ()


@dataclass(frozen=True)
class EmployeeImportParserStats:
    physical_rows: int
    physical_cells: int
    effective_rows: int
    effective_cells: int
    employee_rows: int
    child_rows: int
    safe_normalization_count: int
    reconstructed_dimension_sheets: int
    empty_formatted_rows_ignored: int
    rejection_class: str
    sheets: tuple[WorksheetParseStats, ...]


@dataclass(frozen=True)
class ParsedEmployeeWorkbook:
    manifest: EmployeeImportManifest
    sheets: tuple[ParsedSheet, ...]
    preflight: XlsxPreflightReport
    parse_seconds: float
    non_empty_cells: int
    stats: EmployeeImportParserStats
    warnings: tuple[EmployeeImportParserWarning, ...] = ()
    duplicate_name_resolutions: tuple[DuplicateEmployeeNameResolution, ...] = ()
    superseded_candidates: tuple[SupersededEmployeeImportCandidate, ...] = ()

    def sheet(self, name: str) -> ParsedSheet:
        for sheet in self.sheets:
            if sheet.name == name:
                return sheet
        raise KeyError(name)


def _normalised_full_name(value: NeutralValue) -> str:
    return " ".join(str(value or "").split()).casefold()


def _keep_latest_join_date_for_duplicate_names(
    sheets: list[ParsedSheet],
) -> tuple[
    list[ParsedSheet],
    tuple[DuplicateEmployeeNameResolution, ...],
    tuple[SupersededEmployeeImportCandidate, ...],
]:
    """Keep one employee per normalized name and retain its latest join date.

    This deliberately handles exact normalized names only. Fuzzy name matching would
    risk merging different people and is therefore outside the import contract.
    """

    employee_sheet = next((sheet for sheet in sheets if sheet.name == "Employees"), None)
    if employee_sheet is None:
        return sheets, (), ()

    grouped: dict[str, list[NeutralSheetRow]] = {}
    for row in employee_sheet.rows:
        normalized_name = _normalised_full_name(row.to_dict().get("full_name"))
        if normalized_name:
            grouped.setdefault(normalized_name, []).append(row)

    kept_rows: set[int] = set()
    discarded_numbers: set[str] = set()
    kept_numbers: set[str] = set()
    resolutions: list[DuplicateEmployeeNameResolution] = []
    discarded_rows: list[tuple[NeutralSheetRow, int, str, str]] = []
    for rows in grouped.values():
        if len(rows) == 1:
            kept_rows.add(rows[0].row_number)
            continue
        kept = max(
            rows,
            key=lambda row: (
                row.to_dict().get("join_date") if isinstance(row.to_dict().get("join_date"), date) else date.min,
                row.row_number,
            ),
        )
        kept_rows.add(kept.row_number)
        kept_number = str(kept.to_dict().get("employee_number") or "").strip().casefold()
        if kept_number:
            kept_numbers.add(kept_number)
        for row in rows:
            if row.row_number == kept.row_number:
                continue
            discarded_number = str(row.to_dict().get("employee_number") or "").strip().casefold()
            if discarded_number:
                discarded_numbers.add(discarded_number)
            discarded_rows.append((row, kept.row_number, discarded_number, kept_number))
            resolutions.append(DuplicateEmployeeNameResolution(
                discarded_row_number=row.row_number,
                kept_row_number=kept.row_number,
            ))

    if not resolutions:
        return sheets, (), ()
    child_numbers_to_discard = discarded_numbers - kept_numbers
    superseded: list[SupersededEmployeeImportCandidate] = []
    for row, kept_row_number, discarded_number, kept_number in discarded_rows:
        child_rows: list[tuple[str, NeutralSheetRow]] = []
        if discarded_number and discarded_number != kept_number:
            for sheet in sheets:
                if sheet.name in {"Instructions", "References", "Employees"}:
                    continue
                for child_row in sheet.rows:
                    child_number = str(child_row.to_dict().get("employee_number") or "").strip().casefold()
                    if child_number == discarded_number:
                        child_rows.append((sheet.name, child_row))
        superseded.append(SupersededEmployeeImportCandidate(
            employee_row=row,
            kept_row_number=kept_row_number,
            child_rows=tuple(child_rows),
        ))
    normalized_sheets: list[ParsedSheet] = []
    for sheet in sheets:
        if sheet.name == "Employees":
            rows = tuple(
                row for row in sheet.rows
                if row.row_number in kept_rows or not _normalised_full_name(row.to_dict().get("full_name"))
            )
        elif child_numbers_to_discard:
            rows = tuple(
                row for row in sheet.rows
                if str(row.to_dict().get("employee_number") or "").strip().casefold() not in child_numbers_to_discard
            )
        else:
            rows = sheet.rows
        normalized_sheets.append(ParsedSheet(sheet.name, sheet.headers, rows))
    return normalized_sheets, tuple(resolutions), tuple(superseded)


def _normalize_contract_aliases(
    sheets: list[ParsedSheet], contract: WorkbookContract,
) -> list[ParsedSheet]:
    """Translate v4 Add Employee labels to canonical Employee command keys."""

    if contract.template_version not in {"4", "5"}:
        return sheets
    normalized: list[ParsedSheet] = []
    for sheet in sheets:
        if sheet.name != "Employees":
            normalized.append(sheet)
            continue
        rows: list[NeutralSheetRow] = []
        for row in sheet.rows:
            values = row.to_dict()
            values["work_email"] = values.pop("email", None)
            values["primary_phone"] = values.pop("phone", None)
            rows.append(NeutralSheetRow(row.row_number, tuple(values.items())))
        normalized.append(ParsedSheet(sheet.name, sheet.headers, tuple(rows)))
    return normalized


def _fail(
    code: str,
    message: str,
    *,
    sheet: str | None = None,
    row: int | None = None,
    column: str | None = None,
    details: Mapping[str, Any] | None = None,
    recommended_action: str | None = None,
) -> None:
    raise EmployeeImportParserError(
        code,
        message,
        sheet=sheet,
        row=row,
        column=column,
        details=details,
        recommended_action=recommended_action,
    )


def _check_deadline(started_at: float, limits: EmployeeImportParserLimits) -> None:
    if time.monotonic() - started_at > limits.max_parse_seconds:
        _fail(
            "XLSX_RESOURCE_LIMIT_EXCEEDED",
            "Waktu pemrosesan workbook melewati batas aman.",
            details={"limit": "parse_seconds"},
        )


def _safe_xml(payload: bytes) -> Any:
    try:
        return SafeElementTree.fromstring(payload)
    except DefusedXmlException:
        _fail("XLSX_UNSAFE_CONTENT", "Workbook mengandung XML yang tidak aman.")
    except Exception:
        _fail("XLSX_CORRUPT", "Struktur XML workbook rusak.")


def _detect_encrypted_office(payload: bytes) -> bool:
    # Password-protected modern OOXML is wrapped in an OLE/CFBF container instead
    # of the ZIP container required by plain XLSX. Treat every OLE payload carrying
    # an .xlsx upload contract as encrypted/unsupported; never attempt decryption.
    return payload.startswith(OLE_COMPOUND_MAGIC)


def _validate_archive_path(name: str) -> None:
    if not name or "\x00" in name or "\\" in name or name.startswith("/"):
        _fail("XLSX_UNSAFE_CONTENT", "Workbook memiliki entry ZIP yang tidak aman.")
    path = PurePosixPath(name)
    if any(part in {"", ".", ".."} for part in path.parts):
        _fail("XLSX_UNSAFE_CONTENT", "Workbook memiliki entry ZIP yang tidak aman.")


def _inspect_relationships(
    archive: zipfile.ZipFile,
    names: Iterable[str],
    *,
    started_at: float,
    limits: EmployeeImportParserLimits,
) -> None:
    for name in names:
        _check_deadline(started_at, limits)
        lowered = name.casefold()
        if not lowered.endswith(".rels"):
            continue
        root = _safe_xml(archive.read(name))
        for relation in root.findall(".//{*}Relationship"):
            relation_type = (relation.attrib.get("Type") or "").rsplit("/", 1)[-1]
            target_mode = (relation.attrib.get("TargetMode") or "").casefold()
            if target_mode == "external" or relation_type not in _ALLOWED_RELATIONSHIP_SUFFIXES:
                _fail(
                    "XLSX_UNSAFE_CONTENT",
                    "Workbook mengandung relationship yang tidak didukung.",
                    details={"unsafe_component": "relationship"},
                )


def _inspect_content_types(
    archive: zipfile.ZipFile,
    *,
    started_at: float,
    limits: EmployeeImportParserLimits,
) -> None:
    _check_deadline(started_at, limits)
    root = _safe_xml(archive.read("[Content_Types].xml"))
    workbook_main_found = False
    for item in list(root):
        content_type = (item.attrib.get("ContentType") or "").casefold()
        if any(fragment.casefold() in content_type for fragment in _FORBIDDEN_CONTENT_TYPE_FRAGMENTS):
            _fail(
                "XLSX_UNSAFE_CONTENT",
                "Workbook mengandung content type yang tidak didukung.",
                details={"unsafe_component": "content_type"},
            )
        if content_type == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml":
            workbook_main_found = True
    if not workbook_main_found:
        _fail("FILE_TYPE_UNSUPPORTED", "File bukan workbook XLSX standar tanpa macro.")


def _inspect_worksheet_xml(
    archive: zipfile.ZipFile,
    names: Iterable[str],
    *,
    started_at: float,
    limits: EmployeeImportParserLimits,
) -> tuple[WorksheetXmlStats, ...]:
    structures: list[WorksheetXmlStats] = []
    total_row_nodes = 0
    total_cell_nodes = 0
    for name in names:
        _check_deadline(started_at, limits)
        lowered = name.casefold()
        if not (lowered.startswith("xl/worksheets/") and lowered.endswith(".xml")):
            continue
        root = _safe_xml(archive.read(name))
        if root.findall(".//{*}mergeCell"):
            _fail(
                "HEADER_MISMATCH",
                "Merged cell tidak didukung pada workbook import.",
                details={"reason": "merged_cell"},
            )
        if root.findall(".//{*}f"):
            _fail(
                "FORMULA_NOT_ALLOWED",
                "Formula tidak diizinkan pada workbook import.",
                details={"unsafe_component": "worksheet_formula"},
            )

        dimension_node = root.find("./{*}dimension")
        dimension_ref = (
            str(dimension_node.attrib.get("ref") or "").strip()
            if dimension_node is not None
            else None
        ) or None
        dimension_bounds: tuple[int, int, int, int] | None = None
        if dimension_ref:
            try:
                dimension_bounds = range_boundaries(dimension_ref)
            except (TypeError, ValueError):
                dimension_bounds = None

        row_nodes = root.findall(".//{*}sheetData/{*}row")
        row_count = len(row_nodes)
        cell_count = 0
        empty_formatted_rows = 0
        maximum_row_index = 0
        maximum_column_index = 0
        for row_node in row_nodes:
            _check_deadline(started_at, limits)
            row_reference = str(row_node.attrib.get("r") or "").strip()
            parsed_row_reference: int | None = None
            if row_reference:
                try:
                    parsed_row_reference = int(row_reference)
                except ValueError:
                    _fail(
                        "WORKSHEET_STRUCTURE_INVALID",
                        "Nomor row worksheet tidak valid.",
                        details={"unsafe_component": "row_reference"},
                    )
                if parsed_row_reference <= 0:
                    _fail(
                        "WORKSHEET_STRUCTURE_INVALID",
                        "Nomor row worksheet tidak valid.",
                        details={"unsafe_component": "row_reference"},
                    )
                maximum_row_index = max(maximum_row_index, parsed_row_reference)
            cells = row_node.findall("./{*}c")
            cell_count += len(cells)
            row_has_value = False
            for cell_node in cells:
                coordinate = str(cell_node.attrib.get("r") or "").strip()
                match = _CELL_COORDINATE_RE.fullmatch(coordinate)
                if not match:
                    _fail(
                        "WORKSHEET_STRUCTURE_INVALID",
                        "Koordinat cell worksheet tidak valid.",
                        details={"unsafe_component": "cell_reference"},
                    )
                try:
                    column_index = column_index_from_string(match.group(1))
                except ValueError:
                    _fail(
                        "WORKSHEET_STRUCTURE_INVALID",
                        "Koordinat cell worksheet tidak valid.",
                        details={"unsafe_component": "cell_reference"},
                    )
                row_index = int(match.group(2))
                if parsed_row_reference is not None and row_index != parsed_row_reference:
                    _fail(
                        "WORKSHEET_STRUCTURE_INVALID",
                        "Koordinat cell tidak sesuai dengan row worksheet.",
                        details={"unsafe_component": "cell_row_mismatch"},
                    )
                maximum_column_index = max(maximum_column_index, column_index)
                maximum_row_index = max(maximum_row_index, row_index)
                value_node = cell_node.find("./{*}v")
                inline_text_nodes = cell_node.findall(".//{*}is//{*}t")
                if (
                    value_node is not None
                    and value_node.text is not None
                    and value_node.text.strip() != ""
                ) or any((node.text or "").strip() for node in inline_text_nodes):
                    row_has_value = True
            if not row_has_value:
                empty_formatted_rows += 1

        total_row_nodes += row_count
        total_cell_nodes += cell_count
        if row_count > limits.max_structural_rows_per_sheet:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Jumlah node row worksheet melewati batas struktural aman.",
                details={"limit": "structural_rows_per_sheet"},
            )
        if cell_count > limits.max_structural_cells_per_sheet:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Jumlah node cell worksheet melewati batas struktural aman.",
                details={"limit": "structural_cells_per_sheet"},
            )
        if maximum_row_index > limits.max_structural_row_index:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Indeks row worksheet melewati batas struktural aman.",
                details={"limit": "structural_row_index"},
            )
        if maximum_column_index > limits.max_structural_column_index:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Indeks kolom worksheet melewati batas struktural aman.",
                details={"limit": "structural_column_index"},
            )
        if total_row_nodes > limits.max_total_structural_rows:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Total node row workbook melewati batas struktural aman.",
                details={"limit": "total_structural_rows"},
            )
        if total_cell_nodes > limits.max_total_structural_cells:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Total node cell workbook melewati batas struktural aman.",
                details={"limit": "total_structural_cells"},
            )

        dimension_reconstructed = dimension_bounds is None
        if dimension_bounds is not None:
            minimum_column, minimum_row, declared_max_column, declared_max_row = dimension_bounds
            if (
                minimum_column != 1
                or minimum_row != 1
                or declared_max_row != maximum_row_index
                or declared_max_column != maximum_column_index
            ):
                dimension_reconstructed = True
        structures.append(WorksheetXmlStats(
            archive_path=name,
            dimension_ref=dimension_ref,
            dimension_reconstructed=dimension_reconstructed,
            row_nodes=row_count,
            cell_nodes=cell_count,
            empty_formatted_rows=empty_formatted_rows,
            maximum_row_index=maximum_row_index,
            maximum_column_index=maximum_column_index,
        ))
    return tuple(structures)


def preflight_employee_import_xlsx(
    payload: bytes,
    *,
    filename: str,
    content_type: str | None = XLSX_CONTENT_TYPE,
    limits: EmployeeImportParserLimits = DEFAULT_LIMITS,
) -> XlsxPreflightReport:
    """Validate the untrusted container before openpyxl sees any workbook XML."""

    started_at = time.monotonic()
    if not isinstance(payload, bytes):
        _fail("FILE_TYPE_UNSUPPORTED", "Upload workbook harus berupa bytes.")
    safe_filename = filename.strip() if isinstance(filename, str) else ""
    if (
        not safe_filename
        or "\x00" in safe_filename
        or "/" in safe_filename
        or "\\" in safe_filename
        or not safe_filename.casefold().endswith(".xlsx")
    ):
        _fail("FILE_TYPE_UNSUPPORTED", "Nama file harus berakhiran .xlsx tanpa path.")
    if content_type is not None and content_type.casefold().split(";", 1)[0].strip() != XLSX_CONTENT_TYPE:
        _fail("FILE_TYPE_UNSUPPORTED", "MIME type workbook tidak didukung.")
    if len(payload) > limits.max_file_bytes:
        _fail(
            "FILE_TOO_LARGE",
            "Ukuran workbook melewati batas aman.",
            details={"maximum_bytes": limits.max_file_bytes},
        )
    if payload.startswith(OLE_COMPOUND_MAGIC):
        if _detect_encrypted_office(payload):
            _fail("XLSX_ENCRYPTED", "Workbook terenkripsi atau dilindungi password.")
    if not payload.startswith(ZIP_MAGICS) or not zipfile.is_zipfile(BytesIO(payload)):
        _fail("XLSX_CORRUPT", "File tidak memiliki container ZIP XLSX yang valid.")

    try:
        with zipfile.ZipFile(BytesIO(payload)) as archive:
            infos = archive.infolist()
            if len(infos) > limits.max_zip_entries:
                _fail(
                    "XLSX_RESOURCE_LIMIT_EXCEEDED",
                    "Jumlah entry ZIP melewati batas aman.",
                    details={"limit": "zip_entries"},
                )
            names: list[str] = []
            seen_names: set[str] = set()
            total_uncompressed = 0
            maximum_ratio = 0.0
            for info in infos:
                _check_deadline(started_at, limits)
                _validate_archive_path(info.filename)
                folded = info.filename.casefold()
                if folded in seen_names:
                    _fail("XLSX_UNSAFE_CONTENT", "Workbook memiliki duplicate ZIP entry.")
                seen_names.add(folded)
                names.append(info.filename)
                mode = info.external_attr >> 16
                if mode and stat.S_ISLNK(mode):
                    _fail("XLSX_UNSAFE_CONTENT", "Symlink ZIP entry tidak didukung.")
                if info.flag_bits & 0x1:
                    _fail("XLSX_ENCRYPTED", "Workbook memiliki ZIP entry terenkripsi.")
                if info.file_size > limits.max_entry_uncompressed_bytes:
                    _fail(
                        "XLSX_RESOURCE_LIMIT_EXCEEDED",
                        "Ukuran satu entry workbook melewati batas aman.",
                        details={"limit": "entry_uncompressed_bytes"},
                    )
                total_uncompressed += info.file_size
                ratio = info.file_size / max(info.compress_size, 1)
                maximum_ratio = max(maximum_ratio, ratio)
                if info.file_size >= limits.compression_ratio_min_bytes and ratio > limits.max_compression_ratio:
                    _fail(
                        "XLSX_RESOURCE_LIMIT_EXCEEDED",
                        "Rasio kompresi workbook melewati batas aman.",
                        details={"limit": "compression_ratio"},
                    )
                if any(fragment in f"/{folded}" for fragment in _FORBIDDEN_ENTRY_FRAGMENTS):
                    _fail(
                        "XLSX_UNSAFE_CONTENT",
                        "Workbook mengandung komponen aktif atau embedded yang tidak didukung.",
                        details={"unsafe_component": "archive_entry"},
                    )
                if folded.startswith("xl/drawings/") and not folded.endswith(".vml"):
                    _fail(
                        "XLSX_UNSAFE_CONTENT",
                        "Drawing atau image workbook tidak didukung.",
                        details={"unsafe_component": "drawing"},
                    )
            if total_uncompressed > limits.max_total_uncompressed_bytes:
                _fail(
                    "XLSX_RESOURCE_LIMIT_EXCEEDED",
                    "Ukuran workbook setelah ekstraksi melewati batas aman.",
                    details={"limit": "total_uncompressed_bytes"},
                )
            required_entries = {"[content_types].xml", "_rels/.rels", "xl/workbook.xml"}
            if not required_entries.issubset(seen_names):
                _fail("XLSX_CORRUPT", "Struktur minimum workbook tidak lengkap.")
            _inspect_content_types(archive, started_at=started_at, limits=limits)
            _inspect_relationships(archive, names, started_at=started_at, limits=limits)
            worksheet_structures = _inspect_worksheet_xml(
                archive, names, started_at=started_at, limits=limits,
            )
            _check_deadline(started_at, limits)
    except EmployeeImportParserError:
        raise
    except (zipfile.BadZipFile, RuntimeError, OSError):
        _fail("XLSX_CORRUPT", "Container workbook rusak.")

    return XlsxPreflightReport(
        file_sha256=sha256(payload).hexdigest(),
        file_size=len(payload),
        zip_entry_count=len(infos),
        total_uncompressed_bytes=total_uncompressed,
        maximum_compression_ratio=round(maximum_ratio, 4),
        worksheet_structures=worksheet_structures,
    )


def _canonical_timestamp(value: object, field: str) -> str:
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            _fail("TEMPLATE_MANIFEST_INVALID", "Timestamp manifest tidak valid.", details={"field": field})
    if parsed.tzinfo is None:
        _fail("TEMPLATE_MANIFEST_INVALID", "Timestamp manifest wajib memiliki timezone.", details={"field": field})
    normalized = parsed.astimezone(timezone.utc).isoformat(timespec="seconds")
    return normalized.replace("+00:00", "Z")


def _canonical_manifest_value(key: str, value: object) -> str:
    if key in {"tenant_id", "generated_by_user_id"}:
        if isinstance(value, bool):
            _fail("TEMPLATE_MANIFEST_INVALID", "ID manifest tidak valid.", details={"field": key})
        try:
            parsed = int(str(value).strip())
        except (TypeError, ValueError):
            _fail("TEMPLATE_MANIFEST_INVALID", "ID manifest tidak valid.", details={"field": key})
        if parsed <= 0:
            _fail("TEMPLATE_MANIFEST_INVALID", "ID manifest tidak valid.", details={"field": key})
        return str(parsed)
    if key in {"generated_at", "expires_at"}:
        return _canonical_timestamp(value, key)
    text = str(value).strip()
    if not text:
        _fail("TEMPLATE_MANIFEST_INVALID", "Nilai manifest wajib diisi.", details={"field": key})
    if key in {"reference_snapshot_hash", "signature"}:
        return text.casefold()
    return text


def canonical_manifest_payload(values: Mapping[str, object]) -> bytes:
    missing = [key for key in SIGNED_MANIFEST_KEYS if key not in values]
    if missing:
        _fail(
            "TEMPLATE_MANIFEST_MISSING",
            "Metadata manifest tidak lengkap.",
            details={"missing_keys": missing},
        )
    canonical = {key: _canonical_manifest_value(key, values[key]) for key in SIGNED_MANIFEST_KEYS}
    return json.dumps(canonical, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def sign_employee_import_manifest(values: Mapping[str, object], secret: bytes) -> str:
    if not isinstance(secret, bytes) or len(secret) < 32:
        raise ValueError("Manifest HMAC secret must contain at least 32 bytes.")
    return hmac.new(secret, canonical_manifest_payload(values), "sha256").hexdigest()


def employee_import_manifest_signature_matches(
    manifest: EmployeeImportManifest, secret: bytes,
) -> bool:
    expected = sign_employee_import_manifest(manifest.signed_mapping(), secret)
    return bool(
        re.fullmatch(r"[0-9a-f]{64}", manifest.signature)
        and hmac.compare_digest(expected, manifest.signature)
    )


def _parse_manifest(rows: tuple[NeutralSheetRow, ...]) -> EmployeeImportManifest:
    values: dict[str, object] = {}
    for row in rows:
        data = row.to_dict()
        key = data.get("key")
        value = data.get("value")
        if not isinstance(key, str) or key not in MANIFEST_KEYS:
            _fail("TEMPLATE_MANIFEST_INVALID", "Manifest memiliki key yang tidak didukung.")
        if key in values:
            _fail("TEMPLATE_MANIFEST_INVALID", "Manifest memiliki duplicate key.", details={"field": key})
        if value is None:
            _fail("TEMPLATE_MANIFEST_INVALID", "Nilai manifest wajib diisi.", details={"field": key})
        values[key] = value
    missing = [key for key in MANIFEST_KEYS if key not in values]
    if missing:
        _fail(
            "TEMPLATE_MANIFEST_MISSING",
            "Metadata manifest tidak lengkap.",
            details={"missing_keys": missing},
        )
    generated_at_text = _canonical_manifest_value("generated_at", values["generated_at"])
    expires_at_text = _canonical_manifest_value("expires_at", values["expires_at"])
    return EmployeeImportManifest(
        template_kind=_canonical_manifest_value("template_kind", values["template_kind"]),
        template_version=_canonical_manifest_value("template_version", values["template_version"]),
        schema_contract_version=_canonical_manifest_value(
            "schema_contract_version", values["schema_contract_version"]
        ),
        tenant_id=int(_canonical_manifest_value("tenant_id", values["tenant_id"])),
        generated_at=datetime.fromisoformat(generated_at_text.replace("Z", "+00:00")),
        generated_by_user_id=int(
            _canonical_manifest_value("generated_by_user_id", values["generated_by_user_id"])
        ),
        expires_at=datetime.fromisoformat(expires_at_text.replace("Z", "+00:00")),
        reference_snapshot_hash=_canonical_manifest_value(
            "reference_snapshot_hash", values["reference_snapshot_hash"]
        ),
        nonce=_canonical_manifest_value("nonce", values["nonce"]),
        signature=_canonical_manifest_value("signature", values["signature"]),
    )


def verify_employee_import_manifest(
    manifest: EmployeeImportManifest,
    *,
    secret: bytes,
    expected_tenant_id: int,
    contract: WorkbookContract = EMPLOYEE_IMPORT_V1_CONTRACT,
    now: datetime | None = None,
    allow_tenant_mismatch: bool = False,
    allow_signature_mismatch: bool = False,
) -> None:
    if manifest.template_kind != contract.template_kind:
        _fail("TEMPLATE_VERSION_UNSUPPORTED", "Jenis template tidak didukung.")
    if (
        manifest.template_version != contract.template_version
        or manifest.schema_contract_version != contract.schema_contract_version
    ):
        _fail("TEMPLATE_VERSION_UNSUPPORTED", "Versi template tidak didukung.")
    if manifest.tenant_id != int(expected_tenant_id) and not allow_tenant_mismatch:
        _fail("TEMPLATE_TENANT_MISMATCH", "Template tidak berlaku untuk tenant aktif.")
    if not employee_import_manifest_signature_matches(manifest, secret) and not allow_signature_mismatch:
        _fail("TEMPLATE_SIGNATURE_INVALID", "Signature template tidak valid.")
    if not re.fullmatch(r"[0-9a-f]{64}", manifest.reference_snapshot_hash):
        _fail("TEMPLATE_MANIFEST_INVALID", "Reference snapshot hash tidak valid.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", manifest.nonce):
        _fail("TEMPLATE_MANIFEST_INVALID", "Nonce manifest tidak valid.")
    if manifest.expires_at <= manifest.generated_at:
        _fail("TEMPLATE_MANIFEST_INVALID", "Rentang waktu manifest tidak valid.")
    if (manifest.expires_at - manifest.generated_at).total_seconds() > 30 * 24 * 60 * 60:
        _fail("TEMPLATE_MANIFEST_INVALID", "Masa berlaku template melebihi 30 hari.")
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        raise ValueError("Manifest verification time must be timezone-aware.")
    current_utc = current.astimezone(timezone.utc)
    if manifest.generated_at > current_utc + timedelta(minutes=5):
        _fail("TEMPLATE_MANIFEST_INVALID", "Waktu pembuatan template tidak valid.")
    if manifest.expires_at <= current_utc:
        _fail("TEMPLATE_EXPIRED", "Template sudah kedaluwarsa.")


def _normalize_cell(
    cell: Any,
    column: ColumnContract,
    *,
    sheet_name: str,
    limits: EmployeeImportParserLimits,
) -> NeutralValue:
    if cell.data_type == "f":
        _fail(
            "FORMULA_NOT_ALLOWED",
            "Formula tidak diizinkan pada workbook import.",
            sheet=sheet_name,
            row=cell.row,
            column=column.name,
        )
    if cell.data_type == "e":
        _fail(
            "XLSX_UNSAFE_CONTENT",
            "Cell error tidak didukung pada workbook import.",
            sheet=sheet_name,
            row=cell.row,
            column=column.name,
        )
    value = cell.value
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        if len(value) > limits.max_text_length:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Panjang text cell melewati batas aman.",
                sheet=sheet_name,
                row=cell.row,
                column=column.name,
                details={"limit": "text_length"},
            )
    kind = column.value_type
    if kind == "manifest":
        if isinstance(value, bool) or not isinstance(value, (str, int, Decimal, datetime, date)):
            _fail(
                "TEMPLATE_MANIFEST_INVALID",
                "Tipe nilai manifest tidak didukung.",
                sheet=sheet_name,
                row=cell.row,
                column=column.name,
            )
        return value
    if kind == "text":
        if not isinstance(value, str):
            _fail(
                "CELL_TYPE_INVALID",
                "Cell wajib menggunakan format text.",
                sheet=sheet_name,
                row=cell.row,
                column=column.name,
            )
        return value
    if kind == "boolean":
        if isinstance(value, bool):
            return value
        if isinstance(value, str) and value.casefold() in {"yes", "no"}:
            return value.casefold() == "yes"
        _fail(
            "CELL_TYPE_INVALID",
            "Cell boolean wajib berisi yes atau no.",
            sheet=sheet_name,
            row=cell.row,
            column=column.name,
        )
    if kind == "integer":
        if isinstance(value, bool):
            parsed_integer = None
        elif isinstance(value, int):
            parsed_integer = value
        elif isinstance(value, Decimal) and value == value.to_integral_value():
            parsed_integer = int(value)
        elif isinstance(value, str) and re.fullmatch(r"-?[0-9]+", value):
            parsed_integer = int(value)
        else:
            parsed_integer = None
        if parsed_integer is None:
            _fail(
                "CELL_TYPE_INVALID",
                "Cell wajib menggunakan format integer.",
                sheet=sheet_name,
                row=cell.row,
                column=column.name,
            )
        return parsed_integer
    if kind == "decimal":
        if isinstance(value, bool):
            parsed_decimal = None
        else:
            try:
                parsed_decimal = Decimal(str(value))
            except (InvalidOperation, ValueError):
                parsed_decimal = None
        if parsed_decimal is None or not parsed_decimal.is_finite():
            _fail(
                "CELL_TYPE_INVALID",
                "Cell wajib menggunakan format decimal bertitik.",
                sheet=sheet_name,
                row=cell.row,
                column=column.name,
            )
        return parsed_decimal
    if kind == "date":
        if isinstance(value, datetime):
            if value.time().isoformat() != "00:00:00":
                _fail(
                    "CELL_TYPE_INVALID",
                    "Cell tanggal tidak boleh memiliki komponen waktu.",
                    sheet=sheet_name,
                    row=cell.row,
                    column=column.name,
                )
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            try:
                return date.fromisoformat(value)
            except ValueError:
                pass
        _fail(
            "CELL_TYPE_INVALID",
            "Cell tanggal wajib menggunakan format YYYY-MM-DD.",
            sheet=sheet_name,
            row=cell.row,
            column=column.name,
        )
    _fail("XLSX_CORRUPT", "Kontrak tipe kolom parser tidak valid.")


def _parse_sheet(
    worksheet: Any,
    sheet_contract: SheetContract,
    *,
    structure: WorksheetXmlStats,
    limits: EmployeeImportParserLimits,
    started_at: float,
) -> tuple[ParsedSheet, WorksheetParseStats]:
    if len(sheet_contract.columns) > limits.max_columns:
        _fail(
            "XLSX_RESOURCE_LIMIT_EXCEEDED",
            "Jumlah kolom kontrak sheet melewati batas aman.",
            sheet=sheet_contract.name,
            details={"limit": "contract_columns"},
        )
    # ReadOnlyWorksheet trusts the optional OOXML <dimension> metadata. Resetting
    # only the in-memory bounds makes iteration follow actual row/cell nodes and
    # avoids both a None comparison and a forged/overstated dimension range. The
    # uploaded bytes and signed manifest are never rewritten.
    worksheet.reset_dimensions()
    iterator = worksheet.iter_rows()
    try:
        header_cells = next(iterator)
    except StopIteration:
        _fail("HEADER_MISMATCH", "Header sheet tidak ditemukan.", sheet=sheet_contract.name)
    actual_headers: list[str] = []
    for cell in header_cells:
        if cell.data_type == "f":
            _fail(
                "FORMULA_NOT_ALLOWED",
                "Formula tidak diizinkan pada header.",
                sheet=sheet_contract.name,
                row=1,
            )
        value = cell.value
        actual_headers.append(value if isinstance(value, str) else "")
    while actual_headers and actual_headers[-1] == "":
        actual_headers.pop()
    if len(set(actual_headers)) != len(actual_headers):
        _fail("HEADER_MISMATCH", "Duplicate header tidak diizinkan.", sheet=sheet_contract.name)
    expected_headers = sheet_contract.headers
    if tuple(actual_headers) != expected_headers:
        _fail(
            "HEADER_MISMATCH",
            "Header atau urutan kolom tidak sesuai kontrak.",
            sheet=sheet_contract.name,
            details={"expected_headers": list(expected_headers)},
        )

    parsed_rows: list[NeutralSheetRow] = []
    effective_cells = len(expected_headers)
    effective_rows = 1
    maximum_effective_row = 1
    maximum_effective_column = len(expected_headers)
    for cells in iterator:
        _check_deadline(started_at, limits)
        normalized: list[tuple[str, NeutralValue]] = []
        row_non_empty = 0
        row_number: int | None = None
        for index, column in enumerate(sheet_contract.columns):
            cell = cells[index] if index < len(cells) else None
            if cell is None:
                value = None
                normalized.append((column.name, value))
                continue
            value = _normalize_cell(cell, column, sheet_name=sheet_contract.name, limits=limits)
            if value is not None:
                row_non_empty += 1
                row_number = int(cell.row)
                maximum_effective_column = max(maximum_effective_column, index + 1)
            normalized.append((column.name, value))
        for index, cell in enumerate(cells[len(sheet_contract.columns):], start=len(sheet_contract.columns) + 1):
            if cell.data_type == "f":
                _fail(
                    "FORMULA_NOT_ALLOWED",
                    "Formula tidak diizinkan pada workbook import.",
                    sheet=sheet_contract.name,
                    row=getattr(cell, "row", None),
                    column=getattr(cell, "column_letter", None),
                )
            if cell.data_type == "e":
                _fail(
                    "XLSX_UNSAFE_CONTENT",
                    "Cell error tidak didukung pada workbook import.",
                    sheet=sheet_contract.name,
                    row=getattr(cell, "row", None),
                    column=getattr(cell, "column_letter", None),
                )
            value = cell.value
            if isinstance(value, str):
                value = value.strip()
            if value not in {None, ""}:
                _fail(
                    "CELL_OUTSIDE_CONTRACT",
                    "Cell berisi ditemukan di luar kolom kontrak sheet.",
                    sheet=sheet_contract.name,
                    row=getattr(cell, "row", None),
                    column=getattr(cell, "column_letter", str(index)),
                )
        effective_cells += row_non_empty
        if effective_cells > limits.max_non_empty_cells:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Jumlah cell terisi melewati batas aman.",
                sheet=sheet_contract.name,
                details={"limit": "non_empty_cells"},
            )
        if row_non_empty == 0:
            continue
        if row_number is None:
            _fail(
                "WORKSHEET_STRUCTURE_INVALID",
                "Nomor row berisi tidak dapat ditentukan.",
                sheet=sheet_contract.name,
            )
        if row_number > limits.max_rows_per_sheet:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Row berisi melewati batas input sheet.",
                sheet=sheet_contract.name,
                row=row_number,
                details={"limit": "effective_row_index"},
            )
        effective_rows += 1
        maximum_effective_row = max(maximum_effective_row, row_number)
        values = dict(normalized)
        if values.get("example_only") is True:
            continue
        normalized_without_marker = tuple(item for item in normalized if item[0] != "example_only")
        parsed_rows.append(NeutralSheetRow(row_number, normalized_without_marker))
    stats = WorksheetParseStats(
        sheet=sheet_contract.name,
        physical_rows=structure.row_nodes,
        physical_cells=structure.cell_nodes,
        effective_rows=effective_rows,
        effective_cells=effective_cells,
        maximum_effective_row=maximum_effective_row,
        maximum_effective_column=maximum_effective_column,
        dimension_reconstructed=structure.dimension_reconstructed,
        empty_formatted_rows_ignored=structure.empty_formatted_rows,
    )
    return ParsedSheet(sheet_contract.name, expected_headers, tuple(parsed_rows)), stats


def parse_employee_import_xlsx(
    payload: bytes,
    *,
    filename: str,
    secret: bytes,
    expected_tenant_id: int,
    content_type: str | None = XLSX_CONTENT_TYPE,
    contract: WorkbookContract | None = None,
    limits: EmployeeImportParserLimits = DEFAULT_LIMITS,
    now: datetime | None = None,
    allow_tenant_mismatch: bool = False,
    allow_signature_mismatch: bool = False,
) -> ParsedEmployeeWorkbook:
    """Return a deterministic neutral payload after file and manifest verification."""

    started_at = time.monotonic()
    preflight = preflight_employee_import_xlsx(
        payload,
        filename=filename,
        content_type=content_type,
        limits=limits,
    )
    _check_deadline(started_at, limits)
    workbook = None
    try:
        workbook = load_workbook(
            BytesIO(payload),
            read_only=True,
            data_only=False,
            keep_links=False,
        )
        if len(workbook.sheetnames) > limits.max_sheets:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Jumlah sheet melewati batas aman.",
                details={"limit": "sheets"},
            )
        actual_sheet_names = tuple(workbook.sheetnames)
        if contract is None:
            if actual_sheet_names == EMPLOYEE_IMPORT_V4_CONTRACT.sheet_names:
                workbook["__Manifest"].reset_dimensions()
                declared_version = next(
                    (
                        str(row[1].value).strip()
                        for row in workbook["__Manifest"].iter_rows(min_row=2, max_col=2)
                        if str(row[0].value or "").strip() == "template_version"
                    ),
                    "",
                )
                if declared_version == "5":
                    contract = EMPLOYEE_IMPORT_V5_CONTRACT
                elif declared_version == "4":
                    contract = EMPLOYEE_IMPORT_V4_CONTRACT
                else:
                    contract = EMPLOYEE_IMPORT_V3_CONTRACT
            elif actual_sheet_names == EMPLOYEE_IMPORT_V2_CONTRACT.sheet_names:
                contract = EMPLOYEE_IMPORT_V2_CONTRACT
            else:
                contract = EMPLOYEE_IMPORT_V1_CONTRACT
        expected_sheet_names = contract.sheet_names
        if actual_sheet_names != expected_sheet_names:
            missing = [name for name in expected_sheet_names if name not in actual_sheet_names]
            unexpected_count = len([name for name in actual_sheet_names if name not in expected_sheet_names])
            code = "SHEET_MISSING" if missing else "SHEET_UNEXPECTED"
            _fail(
                code,
                "Nama atau urutan sheet tidak sesuai kontrak.",
                details={"missing_sheets": missing, "unexpected_sheet_count": unexpected_count},
            )
        if workbook["__Manifest"].sheet_state != "veryHidden":
            _fail("TEMPLATE_MANIFEST_INVALID", "Sheet manifest wajib veryHidden.")

        parsed_sheets: list[ParsedSheet] = []
        sheet_parse_stats: list[WorksheetParseStats] = []
        parser_warnings: list[EmployeeImportParserWarning] = []
        effective_cells = 0
        total_effective_rows = 0
        employee_rows = 0
        child_rows = 0
        manifest_rows: tuple[NeutralSheetRow, ...] | None = None
        structures_by_path = {
            item.archive_path: item for item in preflight.worksheet_structures
        }
        for sheet_contract in contract.sheets:
            worksheet = workbook[sheet_contract.name]
            worksheet_path = str(getattr(worksheet, "_worksheet_path", ""))
            structure = structures_by_path.get(worksheet_path)
            if structure is None:
                _fail(
                    "WORKSHEET_STRUCTURE_INVALID",
                    "Worksheet tidak memiliki XML source yang dapat diverifikasi.",
                    sheet=sheet_contract.name,
                )
            parsed, parsed_stats = _parse_sheet(
                worksheet,
                sheet_contract,
                structure=structure,
                limits=limits,
                started_at=started_at,
            )
            sheet_parse_stats.append(parsed_stats)
            effective_cells += parsed_stats.effective_cells
            total_effective_rows += parsed_stats.effective_rows
            if effective_cells > limits.max_non_empty_cells:
                _fail(
                    "XLSX_RESOURCE_LIMIT_EXCEEDED",
                    "Total cell berisi workbook melewati batas aman.",
                    details={"limit": "non_empty_cells"},
                )
            if total_effective_rows > limits.max_total_rows:
                _fail(
                    "XLSX_RESOURCE_LIMIT_EXCEEDED",
                    "Total row berisi workbook melewati batas aman.",
                    details={"limit": "effective_rows"},
                )
            if parsed_stats.dimension_reconstructed:
                parser_warnings.append(EmployeeImportParserWarning(
                    code="WORKSHEET_DIMENSION_RECONSTRUCTED",
                    message=(
                        "Metadata dimension worksheet direkonstruksi di memory dari cell aktual; "
                        f"nilai workbook tidak diubah (physical rows {parsed_stats.physical_rows}; "
                        f"effective rows {parsed_stats.effective_rows})."
                    ),
                    sheet=sheet_contract.name,
                    recommended_action=(
                        "Tidak perlu mengubah nilai data; gunakan template resmi baru bila editor "
                        "terus menghapus atau mengecilkan dimension worksheet."
                    ),
                    details=(("physical_rows", parsed_stats.physical_rows),
                             ("effective_rows", parsed_stats.effective_rows)),
                ))
            if parsed_stats.empty_formatted_rows_ignored:
                parser_warnings.append(EmployeeImportParserWarning(
                    code="EMPTY_FORMATTED_ROWS_IGNORED",
                    message=(
                        f"{parsed_stats.empty_formatted_rows_ignored} row kosong berformat "
                        "diabaikan sebagai metadata visual; tidak dihitung sebagai data bisnis "
                        f"(physical rows {parsed_stats.physical_rows}; effective rows "
                        f"{parsed_stats.effective_rows})."
                    ),
                    sheet=sheet_contract.name,
                    recommended_action=(
                        "Tidak perlu menghapus row bila workbook valid; gunakan template resmi baru "
                        "jika jumlah row kosong terus bertambah setelah save."
                    ),
                    details=(("ignored_rows", parsed_stats.empty_formatted_rows_ignored),),
                ))
            if sheet_contract.category == "employee":
                employee_rows += len(parsed.rows)
            elif sheet_contract.category == "child":
                child_rows += len(parsed.rows)
            if sheet_contract.category == "manifest":
                manifest_rows = parsed.rows
            else:
                parsed_sheets.append(parsed)
        if employee_rows > limits.max_employee_rows:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Jumlah employee melewati batas batch.",
                details={"limit": "employee_rows"},
            )
        if child_rows > limits.max_child_rows:
            _fail(
                "XLSX_RESOURCE_LIMIT_EXCEEDED",
                "Jumlah child row melewati batas batch.",
                details={"limit": "child_rows"},
            )
        if manifest_rows is None:
            _fail("TEMPLATE_MANIFEST_MISSING", "Sheet manifest tidak ditemukan.")
        manifest = _parse_manifest(manifest_rows)
        verify_employee_import_manifest(
            manifest,
            secret=secret,
            expected_tenant_id=expected_tenant_id,
            contract=contract,
            now=now,
            allow_tenant_mismatch=allow_tenant_mismatch,
            allow_signature_mismatch=allow_signature_mismatch,
        )
        _check_deadline(started_at, limits)
        parsed_sheets = _normalize_contract_aliases(parsed_sheets, contract)
        parsed_sheets, duplicate_name_resolutions, superseded_candidates = _keep_latest_join_date_for_duplicate_names(parsed_sheets)
        physical_rows = sum(item.physical_rows for item in sheet_parse_stats)
        physical_cells = sum(item.physical_cells for item in sheet_parse_stats)
        empty_formatted_rows = sum(item.empty_formatted_rows_ignored for item in sheet_parse_stats)
        reconstructed_sheets = sum(item.dimension_reconstructed for item in sheet_parse_stats)
        parser_stats = EmployeeImportParserStats(
            physical_rows=physical_rows,
            physical_cells=physical_cells,
            effective_rows=total_effective_rows,
            effective_cells=effective_cells,
            employee_rows=employee_rows,
            child_rows=child_rows,
            safe_normalization_count=len(parser_warnings),
            reconstructed_dimension_sheets=reconstructed_sheets,
            empty_formatted_rows_ignored=empty_formatted_rows,
            rejection_class="accepted",
            sheets=tuple(sheet_parse_stats),
        )
        return ParsedEmployeeWorkbook(
            manifest=manifest,
            sheets=tuple(parsed_sheets),
            preflight=preflight,
            parse_seconds=round(time.monotonic() - started_at, 6),
            non_empty_cells=effective_cells,
            stats=parser_stats,
            warnings=tuple(parser_warnings),
            duplicate_name_resolutions=duplicate_name_resolutions,
            superseded_candidates=superseded_candidates,
        )
    except EmployeeImportParserError:
        raise
    except (InvalidFileException, zipfile.BadZipFile, DefusedXmlException):
        _fail("XLSX_CORRUPT", "Workbook tidak dapat dibaca dengan aman.")
    except Exception:
        _fail("XLSX_CORRUPT", "Workbook tidak dapat dibaca dengan aman.")
    finally:
        if workbook is not None:
            workbook.close()
