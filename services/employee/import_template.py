"""Canonical Employee import XLSX template generator.

This module owns template construction and tenant-scoped reference reads. It does
not own upload, preview, import persistence, or Employee mutation.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
from io import BytesIO
import json
import re
import secrets
import sqlite3
from typing import Callable, Iterable, Mapping

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Protection, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from .errors import EmployeeServiceForbidden, EmployeeValidationError
from .import_parser import (
    EMPLOYEE_IMPORT_V1_CONTRACT,
    EMPLOYEE_IMPORT_V5_CONTRACT,
    EmployeeImportParserLimits,
    WorkbookContract,
    sign_employee_import_manifest,
)
from .permissions import EmployeeActor
from .validation import (
    ADDRESS_TYPE_VALUES,
    COMPLIANCE_TYPE_VALUES,
    EMPLOYMENT_TYPE_VALUES,
    GENDER_VALUES,
    BLOOD_TYPE_VALUES,
    MARITAL_STATUS_VALUES,
    PAYMENT_METHOD_VALUES,
)


TEMPLATE_DOWNLOAD_PERMISSIONS = {
    "manage_employees",
    "manage_employees_add",
    "employee.manage",
}
TEMPLATE_EXPIRY_DAYS = 7
TEMPLATE_PROTECTION_PASSWORD = "employee-import-v1"
DATA_ROW_END = 3001

REQUIRED_COLUMNS: Mapping[str, frozenset[str]] = {
    "Employees": frozenset(
        {
            "employee_number",
            "full_name",
            "work_email",
            "primary_phone",
            "gender",
            "marital_status",
        }
    ),
    "Addresses": frozenset(
        {
            "employee_number",
            "address_type",
            "address_line",
            "is_primary",
            "is_same_as_registered",
        }
    ),
    "Family_Members": frozenset({"employee_number", "relationship", "full_name"}),
    "Emergency_Contacts": frozenset(
        {"employee_number", "full_name", "relationship", "phone_number", "priority_order"}
    ),
    "Contracts": frozenset(
        {"employee_number", "contract_number", "contract_type", "start_date"}
    ),
    "Educations": frozenset({"employee_number", "institution_name"}),
    "Work_Experiences": frozenset({"employee_number", "company_name"}),
    "Certifications": frozenset({"employee_number", "certification_name"}),
    "Bank_Accounts": frozenset(
        {"employee_number", "bank_name_fallback", "account_number", "account_holder_name"}
    ),
    "Payroll_Finance": frozenset({"employee_number"}),
    "Legal_Compliance": frozenset(
        {"employee_number", "compliance_type", "document_number"}
    ),
    "Additional_Profile": frozenset({"employee_number"}),
    "Medical_Notes": frozenset({"employee_number"}),
    "Skills": frozenset({"employee_number", "skill_name"}),
    "Languages": frozenset({"employee_number", "language_name"}),
}


def required_columns_for_contract(
    contract: WorkbookContract, sheet_name: str,
) -> frozenset[str]:
    """Return template-facing required names without changing canonical validation."""

    required = REQUIRED_COLUMNS.get(sheet_name, frozenset())
    if contract.template_version in {"4", "5"} and sheet_name == "Employees":
        return frozenset(
            "email" if field == "work_email" else "phone" if field == "primary_phone" else field
            for field in required
        )
    return required


RESTRICTED_SHEETS = frozenset(
    {"Bank_Accounts", "Payroll_Finance", "Legal_Compliance", "Medical_Notes"}
)

STATIC_REFERENCES: Mapping[str, tuple[tuple[str, str], ...]] = {
    "address_type": tuple((value, value.replace("_", " ").title()) for value in sorted(ADDRESS_TYPE_VALUES)),
    "blood_type": tuple(
        (value.casefold() if value == "UNKNOWN" else value, value if value != "UNKNOWN" else "Tidak diketahui")
        for value in sorted(BLOOD_TYPE_VALUES)
    ),
    "compliance_type": tuple(
        (value, value.replace("_", " ").upper()) for value in sorted(COMPLIANCE_TYPE_VALUES)
    ),
    "employment_type": tuple(
        (value, value.replace("_", " ").title()) for value in sorted(EMPLOYMENT_TYPE_VALUES)
    ),
    "gender": tuple((value, "Laki-laki" if value == "male" else "Perempuan") for value in sorted(GENDER_VALUES)),
    "marital_status": tuple(
        (value, value.replace("_", " ").title()) for value in sorted(MARITAL_STATUS_VALUES)
    ),
    "payment_method": tuple(
        (value, value.replace("_", " ").title()) for value in sorted(PAYMENT_METHOD_VALUES)
    ),
    "medical_clearance_status": (
        ("unknown", "Unknown"),
        ("fit", "Fit"),
        ("fit_with_restriction", "Fit With Restriction"),
        ("unfit", "Unfit"),
        ("pending", "Pending"),
    ),
    "yes_no": (("no", "Tidak"), ("yes", "Ya")),
}

FIELD_REFERENCE_TYPES: Mapping[str, str] = {
    "address_type": "address_type",
    "blood_type": "blood_type",
    "compliance_type": "compliance_type",
    "employment_type": "employment_type",
    "gender": "gender",
    "marital_status": "marital_status",
    "payment_method": "payment_method",
    "medical_clearance_status": "medical_clearance_status",
    "organization_unit_code": "organization_unit_code",
    "position_code": "position_code",
    "reports_to_position_code": "position_code",
    "job_level_code": "job_level_code",
    "grade_code": "grade_code",
    "supervisor_employee_number": "employee_number",
    "manager_employee_number": "employee_number",
    "example_only": "yes_no",
    "is_primary": "yes_no",
    "is_same_as_registered": "yes_no",
    "is_dependent": "yes_no",
    "is_current": "yes_no",
}

IDENTIFIER_TEXT_FIELDS = frozenset({
    "employee_number",
    "supervisor_employee_number",
    "manager_employee_number",
    "phone",
    "primary_phone",
    "secondary_phone",
    "work_phone",
    "phone_number",
    "alternate_phone",
    "postal_code",
    "contract_number",
    "certificate_number",
    "bank_code",
    "account_number",
    "document_number",
    "notification_hook_key",
})

FIELD_LABELS: Mapping[str, str] = {
    "employee_number": "NIP / Employee Number",
    "full_name": "Nama Lengkap",
    "email": "Email Utama",
    "work_email": "Email Utama",
    "phone": "Telepon Utama",
    "primary_phone": "Telepon Utama",
    "gender": "Jenis Kelamin",
    "marital_status": "Status Pernikahan",
    "address_line": "Alamat Lengkap",
    "is_primary": "Data Utama",
    "is_same_as_registered": "Sama dengan Alamat Terdaftar",
    "example_only": "Penanda Contoh Sistem",
    "organization_unit_code": "Kode Department / Organization Unit",
    "position_code": "Kode Jabatan / Position",
    "job_level_code": "Kode Level Jabatan",
}

SHEET_PURPOSES: Mapping[str, str] = {
    "Employees": "satu row identitas Employee Master",
    "Addresses": "alamat registered/domicile/other milik Employee",
    "Family_Members": "anggota keluarga berulang milik Employee",
    "Emergency_Contacts": "kontak darurat berulang milik Employee",
    "Contracts": "riwayat kontrak draft/inactive milik Employee",
    "Educations": "riwayat pendidikan berulang milik Employee",
    "Work_Experiences": "riwayat pengalaman kerja berulang milik Employee",
    "Certifications": "sertifikasi berulang milik Employee",
    "Bank_Accounts": "rekening bank restricted milik Employee",
    "Payroll_Finance": "profil payroll-finance non-transaksional milik Employee",
    "Legal_Compliance": "identitas legal/compliance restricted milik Employee",
    "Additional_Profile": "profil tambahan milik Employee",
    "Medical_Notes": "catatan medis restricted milik Employee",
    "Skills": "skill berulang milik Employee",
    "Languages": "bahasa berulang milik Employee",
    "Instructions": "panduan operator template",
    "References": "kode exact aktif untuk tenant template",
    "__Manifest": "manifest signature sistem; jangan diedit",
}

_HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
_REQUIRED_FILL = PatternFill("solid", fgColor="FFF2CC")
_OPTIONAL_FILL = PatternFill("solid", fgColor="E2F0D9")
_RESTRICTED_FILL = PatternFill("solid", fgColor="FCE4D6")
_SYSTEM_FILL = PatternFill("solid", fgColor="D9E1F2")
_THIN_GREY = Side(style="thin", color="B7C9D6")
_CELL_BORDER = Border(left=_THIN_GREY, right=_THIN_GREY, top=_THIN_GREY, bottom=_THIN_GREY)
_SAFE_REFERENCE_CODE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


@dataclass(frozen=True, order=True)
class EmployeeImportReference:
    reference_type: str
    code: str
    label: str


@dataclass(frozen=True)
class EmployeeImportTemplateResult:
    payload: bytes
    filename: str
    tenant_id: int
    generated_at: datetime
    expires_at: datetime
    reference_snapshot_hash: str
    contract_hash: str
    file_sha256: str
    reference_count: int


def employee_import_manifest_secret(application_secret: str | bytes) -> bytes:
    """Derive a domain-separated 32-byte HMAC key from the application secret."""

    if isinstance(application_secret, str):
        raw_secret = application_secret.encode("utf-8")
    elif isinstance(application_secret, bytes):
        raw_secret = application_secret
    else:
        raise TypeError("Application secret must be text or bytes.")
    if not raw_secret:
        raise ValueError("Application secret must not be empty.")
    return hmac.new(raw_secret, b"employee-import-manifest-v1", "sha256").digest()


def employee_import_contract_hash(
    contract: WorkbookContract = EMPLOYEE_IMPORT_V1_CONTRACT,
) -> str:
    canonical = {
        "template_kind": contract.template_kind,
        "template_version": contract.template_version,
        "schema_contract_version": contract.schema_contract_version,
        "sheets": [
            {
                "name": sheet.name,
                "category": sheet.category,
                "columns": [
                    {"name": column.name, "value_type": column.value_type}
                    for column in sheet.columns
                ],
            }
            for sheet in contract.sheets
        ],
        "required_columns": {
            name: sorted(required_columns_for_contract(contract, name))
            for name in sorted(REQUIRED_COLUMNS)
            if name in contract.sheet_names
        },
        "restricted_sheets": sorted(name for name in RESTRICTED_SHEETS
                                     if name in contract.sheet_names),
    }
    encoded = json.dumps(
        canonical,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")
    return sha256(encoded).hexdigest()


def canonical_reference_snapshot_payload(
    references: Iterable[EmployeeImportReference],
) -> bytes:
    canonical = [
        {
            "reference_type": item.reference_type,
            "code": item.code,
            "label": item.label,
        }
        for item in sorted(references)
    ]
    return json.dumps(
        canonical,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def reference_snapshot_hash(references: Iterable[EmployeeImportReference]) -> str:
    return sha256(canonical_reference_snapshot_payload(references)).hexdigest()


def _clean_reference_text(value: object, *, field: str, maximum: int = 255) -> str:
    text = _CONTROL_CHARACTERS.sub("", str(value or "")).strip()
    if not text or len(text) > maximum:
        raise EmployeeValidationError(
            "Reference aktif memiliki nilai yang tidak valid.",
            details={"field": field},
        )
    return text


def _clean_reference_code(value: object, *, reference_type: str) -> str:
    code = _clean_reference_text(value, field="reference_code", maximum=128)
    if not _SAFE_REFERENCE_CODE.fullmatch(code):
        raise EmployeeValidationError(
            "Reference aktif memiliki kode yang tidak aman untuk template.",
            details={"reference_type": reference_type},
        )
    return code


class EmployeeImportReferenceResolver:
    """Resolve only active, exact-tenant references needed by import v1."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def resolve(self, *, tenant_id: int) -> tuple[EmployeeImportReference, ...]:
        resolved: list[EmployeeImportReference] = []
        for reference_type, values in STATIC_REFERENCES.items():
            for code, label in values:
                resolved.append(EmployeeImportReference(reference_type, code, label))

        resolved.extend(
            self._table_references(
                tenant_id=tenant_id,
                table="departments",
                reference_type="organization_unit_code",
                code_column="unit_code",
                label_column="name",
                order_by="sort_order, name, id",
                has_is_active=True,
            )
        )
        resolved.extend(
            self._table_references(
                tenant_id=tenant_id,
                table="positions",
                reference_type="position_code",
                code_column="position_code",
                label_column="name",
                order_by="sort_order, name, id",
                has_is_active=True,
            )
        )
        resolved.extend(
            self._table_references(
                tenant_id=tenant_id,
                table="job_levels",
                reference_type="job_level_code",
                code_column="level_code",
                label_column="name",
                order_by="hierarchy_rank, name, id",
                has_is_active=True,
            )
        )
        resolved.extend(
            self._table_references(
                tenant_id=tenant_id,
                table="grades",
                reference_type="grade_code",
                code_column="grade_code",
                label_column="grade_name",
                order_by="grade_rank, grade_name, id",
                has_is_active=False,
            )
        )
        resolved.extend(self._employee_references(tenant_id))

        unique: dict[tuple[str, str], EmployeeImportReference] = {}
        for item in resolved:
            key = (item.reference_type, item.code.casefold())
            if key in unique:
                raise EmployeeValidationError(
                    "Reference aktif memiliki duplicate code.",
                    details={"reference_type": item.reference_type},
                )
            unique[key] = item
        return tuple(sorted(unique.values()))

    def _table_references(
        self,
        *,
        tenant_id: int,
        table: str,
        reference_type: str,
        code_column: str,
        label_column: str,
        order_by: str,
        has_is_active: bool,
    ) -> list[EmployeeImportReference]:
        if not self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone():
            return []
        active_clause = "AND COALESCE(is_active, 1) = 1" if has_is_active else ""
        rows = self.conn.execute(
            f"""
            SELECT {code_column} AS code, {label_column} AS label
            FROM {table}
            WHERE tenant_id = ?
              AND deleted_at IS NULL
              AND upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'
              {active_clause}
              AND TRIM(COALESCE({code_column}, '')) != ''
            ORDER BY {order_by}
            """,
            (int(tenant_id),),
        ).fetchall()
        return [
            EmployeeImportReference(
                reference_type,
                _clean_reference_code(row["code"], reference_type=reference_type),
                _clean_reference_text(row["label"], field="reference_label"),
            )
            for row in rows
        ]

    def _employee_references(self, tenant_id: int) -> list[EmployeeImportReference]:
        rows = self.conn.execute(
            """
            SELECT employee_number AS code,
                   COALESCE(NULLIF(TRIM(full_name), ''), NULLIF(TRIM(name), ''), employee_number) AS label
            FROM employees
            WHERE tenant_id = ?
              AND deleted_at IS NULL
              AND COALESCE(is_active, 0) = 1
              AND TRIM(COALESCE(employee_number, '')) != ''
            ORDER BY COALESCE(NULLIF(TRIM(full_name), ''), NULLIF(TRIM(name), ''), employee_number), id
            """,
            (int(tenant_id),),
        ).fetchall()
        return [
            EmployeeImportReference(
                "employee_number",
                _clean_reference_code(row["code"], reference_type="employee_number"),
                _clean_reference_text(row["label"], field="employee_label"),
            )
            for row in rows
        ]


class EmployeeImportTemplateGenerator:
    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        manifest_secret: bytes,
        clock: Callable[[], datetime] | None = None,
        nonce_factory: Callable[[], str] | None = None,
        contract: WorkbookContract = EMPLOYEE_IMPORT_V1_CONTRACT,
        limits: EmployeeImportParserLimits = EmployeeImportParserLimits(),
    ):
        if not isinstance(manifest_secret, bytes) or len(manifest_secret) < 32:
            raise ValueError("Manifest secret must contain at least 32 bytes.")
        self.conn = conn
        self.manifest_secret = manifest_secret
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.nonce_factory = nonce_factory or (lambda: secrets.token_urlsafe(24))
        self.contract = contract
        self.limits = limits

    def generate(
        self,
        actor: object,
        *,
        tenant_id: int,
    ) -> EmployeeImportTemplateResult:
        actor_user = self._authorize(actor, tenant_id=tenant_id)
        tenant = self._tenant(tenant_id)
        generated_at = self.clock()
        if generated_at.tzinfo is None:
            raise ValueError("Template generation clock must be timezone-aware.")
        generated_at = generated_at.astimezone(timezone.utc).replace(microsecond=0)
        expires_at = generated_at + timedelta(days=TEMPLATE_EXPIRY_DAYS)
        nonce = str(self.nonce_factory() or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{16,128}", nonce):
            raise ValueError("Template nonce must use 16-128 URL-safe characters.")

        references = EmployeeImportReferenceResolver(self.conn).resolve(tenant_id=int(tenant_id))
        snapshot_hash = reference_snapshot_hash(references)
        manifest_values: dict[str, object] = {
            "template_kind": self.contract.template_kind,
            "template_version": self.contract.template_version,
            "schema_contract_version": self.contract.schema_contract_version,
            "tenant_id": int(tenant_id),
            "generated_at": generated_at,
            "generated_by_user_id": int(actor_user.user_id or 0),
            "expires_at": expires_at,
            "reference_snapshot_hash": snapshot_hash,
            "nonce": nonce,
        }
        manifest_values["signature"] = sign_employee_import_manifest(
            manifest_values,
            self.manifest_secret,
        )
        payload = self._build_workbook(
            manifest_values=manifest_values,
            references=references,
            generated_at=generated_at,
        )
        if len(payload) > self.limits.max_file_bytes:
            raise EmployeeValidationError("Template melebihi batas ukuran XLSX.")
        tenant_slug = self._safe_tenant_slug(tenant["slug"], int(tenant_id))
        filename = (
            f"employee_import_template_{tenant_slug}_v{self.contract.template_version}_"
            f"{generated_at:%Y%m%d}.xlsx"
        )
        return EmployeeImportTemplateResult(
            payload=payload,
            filename=filename,
            tenant_id=int(tenant_id),
            generated_at=generated_at,
            expires_at=expires_at,
            reference_snapshot_hash=snapshot_hash,
            contract_hash=employee_import_contract_hash(self.contract),
            file_sha256=sha256(payload).hexdigest(),
            reference_count=len(references),
        )

    def _authorize(self, actor: object, *, tenant_id: int) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.user_id is None:
            raise EmployeeServiceForbidden("Actor template import tidak valid.")
        if not normalized.has_any(set(TEMPLATE_DOWNLOAD_PERMISSIONS)):
            raise EmployeeServiceForbidden(
                "Role tidak memiliki permission untuk mengunduh template import Employee."
            )
        if int(tenant_id or 0) <= 0:
            raise EmployeeServiceForbidden("Tenant context template import wajib tersedia.")
        if normalized.tenant_id is not None and int(normalized.tenant_id) != int(tenant_id):
            raise EmployeeServiceForbidden("Template import tidak boleh lintas tenant.")
        return normalized

    def _tenant(self, tenant_id: int) -> sqlite3.Row:
        row = self.conn.execute(
            "SELECT id, slug, status FROM tenants WHERE id = ? LIMIT 1",
            (int(tenant_id),),
        ).fetchone()
        if not row or str(row["status"] or "").strip().lower() not in {"active", "trial"}:
            raise EmployeeServiceForbidden("Tenant template import tidak aktif.")
        return row

    @staticmethod
    def _safe_tenant_slug(value: object, tenant_id: int) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", str(value or "").strip().lower()).strip("-")
        return (slug[:48].strip("-") or f"tenant-{tenant_id}")

    def _build_workbook(
        self,
        *,
        manifest_values: Mapping[str, object],
        references: tuple[EmployeeImportReference, ...],
        generated_at: datetime,
    ) -> bytes:
        workbook = Workbook()
        workbook.remove(workbook.active)
        workbook.properties.creator = "HRIS SaaS"
        workbook.properties.title = f"Employee Import Template v{self.contract.template_version}"
        workbook.properties.subject = "Create-only Employee Master import"
        workbook.properties.description = "Template resmi aplikasi; bukan export data Employee."
        workbook.properties.created = generated_at.replace(tzinfo=None)
        workbook.properties.modified = generated_at.replace(tzinfo=None)
        workbook.security.lockStructure = True
        workbook.security.set_workbook_password(TEMPLATE_PROTECTION_PASSWORD)
        workbook.calculation.fullCalcOnLoad = False
        workbook.calculation.forceFullCalc = False

        reference_ranges = self._reference_ranges(references)
        for sheet_contract in self.contract.sheets:
            worksheet = workbook.create_sheet(sheet_contract.name)
            self._write_header(worksheet, sheet_contract)
            if sheet_contract.name == "Instructions":
                self._write_instructions(worksheet, generated_at)
                self._protect_metadata_sheet(worksheet)
            elif sheet_contract.name == "References":
                self._write_references(worksheet, references)
                self._protect_metadata_sheet(worksheet)
            elif sheet_contract.name == "__Manifest":
                self._write_manifest(worksheet, manifest_values)
                self._protect_metadata_sheet(worksheet)
                worksheet.sheet_state = "veryHidden"
            else:
                self._write_data_sheet(worksheet, sheet_contract, reference_ranges)

        target = BytesIO()
        workbook.save(target)
        workbook.close()
        return target.getvalue()

    def _write_header(self, worksheet, sheet_contract) -> None:
        worksheet.freeze_panes = "A2"
        worksheet.sheet_view.showGridLines = False
        worksheet.sheet_view.zoomScale = 90
        worksheet.sheet_view.zoomScaleNormal = 100
        if sheet_contract.name in RESTRICTED_SHEETS:
            worksheet.sheet_properties.tabColor = "F4B084"
        elif sheet_contract.name == "Employees":
            worksheet.sheet_properties.tabColor = "5B9BD5"
        elif sheet_contract.category == "child":
            worksheet.sheet_properties.tabColor = "A9D18E"
        else:
            worksheet.sheet_properties.tabColor = "A5A5A5"
        worksheet.row_dimensions[1].height = 34
        for index, column in enumerate(sheet_contract.columns, 1):
            cell = worksheet.cell(1, index, column.name)
            cell.font = Font(color="FFFFFF", bold=True)
            if column.name == "example_only":
                cell.fill = _SYSTEM_FILL
                cell.font = Font(color="1F1F1F", bold=True)
            elif sheet_contract.name in RESTRICTED_SHEETS:
                cell.fill = _RESTRICTED_FILL
                cell.font = Font(color="7F2411", bold=True)
            elif column.name in required_columns_for_contract(self.contract, sheet_contract.name):
                cell.fill = _REQUIRED_FILL
                cell.font = Font(color="7F6000", bold=True)
            elif sheet_contract.category not in {"metadata", "manifest"}:
                cell.fill = _OPTIONAL_FILL
                cell.font = Font(color="375623", bold=True)
            else:
                cell.fill = _HEADER_FILL
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.border = _CELL_BORDER
            cell.protection = Protection(locked=True)
            required = column.name in required_columns_for_contract(self.contract, sheet_contract.name)
            sensitivity = "restricted" if sheet_contract.name in RESTRICTED_SHEETS else "standard"
            requirement = "required" if required else "optional"
            label = FIELD_LABELS.get(
                column.name,
                column.name.replace("_", " ").title(),
            )
            purpose = SHEET_PURPOSES.get(sheet_contract.name, "data Employee")
            if column.name in IDENTIFIER_TEXT_FIELDS:
                format_help = "Text; pertahankan angka 0 di depan dan jangan gunakan formula"
            elif column.name in FIELD_REFERENCE_TYPES:
                format_help = "Gunakan code exact dari sheet References"
            elif column.value_type == "date":
                format_help = "Tanggal YYYY-MM-DD"
            elif column.value_type == "boolean":
                format_help = "Boolean yes/no"
            elif column.value_type == "integer":
                format_help = "Bilangan bulat"
            elif column.value_type == "decimal":
                format_help = "Decimal memakai titik"
            else:
                format_help = "Text sesuai definisi field"
            if column.name == "example_only":
                corrective_action = (
                    "Row contoh memakai yes dan otomatis diabaikan; row data gunakan no atau kosong."
                )
                requirement = "system"
            elif required:
                corrective_action = "Isi field ini saat row digunakan; jangan membuat partial row."
            else:
                corrective_action = "Boleh kosong; bila diisi tetap wajib mengikuti format."
            cell.comment = Comment(
                (
                    f"Label: {label}. Sheet: {purpose}. Tipe: {column.value_type}. "
                    f"Status: {requirement}. Sensitivitas: {sensitivity}. "
                    f"Format: {format_help}. Perbaikan: {corrective_action}"
                ),
                "HRIS SaaS",
            )
            worksheet.column_dimensions[get_column_letter(index)].width = min(
                34,
                max(14, len(column.name) + 3),
            )

    def _write_instructions(self, worksheet, generated_at: datetime) -> None:
        rows = [
            ("Tujuan", "Template resmi create-only untuk membuat Employee Master berstatus draft; file ini bukan Export Data Employee."),
            ("Template", f"Employee Import Template v{self.contract.template_version}; contract {self.contract.schema_contract_version}."),
            ("Quick start", "Unduh template fresh -> isi Employees -> isi child sheet bila perlu -> simpan sebagai XLSX -> upload -> review kandidat. Jangan edit __Manifest."),
            ("Wajib", "Gunakan file ini; jangan rename, tambah, hapus, atau geser sheet/header. Jangan upload hasil Export Data Employee."),
            ("Parent key", "employee_number adalah NIP/business key dan wajib sama persis pada Employees serta setiap child sheet. Jangan gunakan database ID, email, atau nama sebagai parent key."),
            ("Baris kosong", "Kosongkan seluruh row yang tidak dipakai. Jangan membuat partial row: jika satu child row diisi, semua kolom wajib sheet tersebut harus diisi."),
            ("Format", "Tanggal YYYY-MM-DD, boolean yes/no, decimal memakai titik. Identifier tetap format Text agar angka 0 di depan tidak hilang."),
            ("Leading zero", "Pertahankan 0 di depan untuk NIP, telepon, KTP/NPWP/BPJS, kode pos, sertifikat, dan rekening; jangan mengubahnya menjadi angka atau formula."),
            ("Contoh", "Baris dengan example_only=yes adalah contoh sintetis, otomatis diabaikan validator, dan tidak perlu dihapus. Gunakan baris baru dengan example_only=no untuk data nyata."),
            ("Warna", "Kuning = required; hijau = optional; merah muda = restricted/permission khusus; biru = system marker. Optional tetap wajib mengikuti format dan reference yang ditentukan."),
            ("References", "Untuk kolom berkode, gunakan code exact dari sheet References; label manusia hanya informasi. Jangan mengetik pencocokan nama bebas."),
            ("Restricted", "Bank_Accounts, Payroll_Finance, Legal_Compliance, dan Medical_Notes memuat data restricted; hanya isi bila berwenang. Nilainya tidak ditampilkan pada preview/error report."),
            ("Keamanan", "Macro, formula, hyperlink sebagai data, image, dan embedded object dilarang. Jangan membuka atau mengubah __Manifest."),
            ("Create-only", "Employee existing tidak akan di-update, merge, revive, atau overwrite. Import tidak mengaktifkan Employee dan tidak membuat user, assignment, shift, roster, attendance, atau payroll run."),
            ("Status hasil", "Kandidat yang disetujui dibuat sebagai Employee inactive dengan employment draft; aktivasi dilakukan terpisah melalui workflow Employee."),
            ("Batas", "Maksimal 500 employee dan 2.500 child row per workbook."),
            ("Dibuat", generated_at.isoformat().replace("+00:00", "Z")),
        ]
        if self.contract.template_version in {"4", "5"}:
            rows[3:3] = [
                ("Field wajib", "Employees: employee_number, full_name, email, phone, gender, marital_status. Alamat registered primary wajib tepat satu per Employee."),
                ("Email dan telepon", "email adalah email utama seperti pada Add Employee; phone adalah nomor telepon utama. Template v4 tidak meminta personal_email terpisah."),
                ("Sheet opsional", "Employees wajib diisi. Child sheet boleh seluruhnya kosong, tetapi setiap row yang dipakai harus memiliki employee_number parent dan seluruh field wajib sheet tersebut."),
                ("Perubahan v4", "Primary contact memakai header email dan phone seperti Add Employee; personal_email tidak dipakai agar tidak ambigu."),
            ]
        if self.contract.template_version == "5":
            rows[3:3] = [
                ("Structure wajib", "Jika satu kolom Structure diisi, isi ketiganya: organization_unit_code, position_code, dan job_level_code. Kode harus berasal dari Structure aktif tenant ini."),
                ("Konsistensi Structure", "Position harus berada pada Organization Unit yang dipilih dan memakai Job Level yang sama. Import tidak membuat atau mengubah master Structure."),
                ("Urutan kerja", "Buat atau perbaiki Department/Organization Unit, Position, dan Job Level di menu Structure terlebih dahulu; unduh template baru setelah perubahan agar References selalu fresh."),
            ]
        for row in rows:
            worksheet.append(row)
        worksheet.auto_filter.ref = f"A1:B{worksheet.max_row}"
        worksheet.column_dimensions["A"].width = 22
        worksheet.column_dimensions["B"].width = 96
        for row in worksheet.iter_rows(min_row=2):
            row[0].font = Font(bold=True, color="1F4E78")
            for cell in row:
                cell.alignment = Alignment(vertical="top", wrap_text=True)
                cell.border = _CELL_BORDER

    def _write_references(
        self,
        worksheet,
        references: tuple[EmployeeImportReference, ...],
    ) -> None:
        for item in references:
            row_index = worksheet.max_row + 1
            for column_index, value in enumerate(
                (item.reference_type, item.code, item.label),
                1,
            ):
                cell = worksheet.cell(row_index, column_index)
                self._set_text(cell, value)
                cell.border = _CELL_BORDER
                cell.alignment = Alignment(vertical="top", wrap_text=True)
        worksheet.auto_filter.ref = f"A1:C{max(1, worksheet.max_row)}"
        worksheet.column_dimensions["A"].width = 28
        worksheet.column_dimensions["B"].width = 30
        worksheet.column_dimensions["C"].width = 48

    def _write_manifest(self, worksheet, values: Mapping[str, object]) -> None:
        for key in (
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
        ):
            value = values[key]
            if isinstance(value, datetime):
                value = value.astimezone(timezone.utc).isoformat(timespec="seconds").replace(
                    "+00:00", "Z"
                )
            row_index = worksheet.max_row + 1
            self._set_text(worksheet.cell(row_index, 1), key)
            self._set_text(worksheet.cell(row_index, 2), str(value))
        worksheet.column_dimensions["A"].width = 32
        worksheet.column_dimensions["B"].width = 76

    def _write_data_sheet(self, worksheet, sheet_contract, reference_ranges) -> None:
        example = self._example_row(sheet_contract)
        for index, column in enumerate(sheet_contract.columns, 1):
            cell = worksheet.cell(2, index)
            value = example.get(column.name)
            if column.value_type in {"text", "boolean"} and value is not None:
                self._set_text(cell, str(value))
            else:
                cell.value = value

        for column_index, column in enumerate(sheet_contract.columns, 1):
            letter = get_column_letter(column_index)
            column_dimension = worksheet.column_dimensions[letter]
            column_dimension.protection = Protection(locked=False)
            if column.name == "example_only":
                fill = _SYSTEM_FILL
            elif sheet_contract.name in RESTRICTED_SHEETS:
                fill = _RESTRICTED_FILL
            elif column.name in required_columns_for_contract(self.contract, sheet_contract.name):
                fill = _REQUIRED_FILL
            else:
                fill = _OPTIONAL_FILL
            column_dimension.fill = fill
            if column.value_type in {"text", "boolean"}:
                column_dimension.number_format = "@"
            elif column.value_type == "date":
                column_dimension.number_format = "yyyy-mm-dd"
            elif column.value_type == "integer":
                column_dimension.number_format = "0"
            elif column.value_type == "decimal":
                column_dimension.number_format = "0.00"

            example_cell = worksheet.cell(2, column_index)
            example_cell.protection = Protection(locked=False)
            example_cell.border = _CELL_BORDER
            example_cell.alignment = Alignment(vertical="top")
            example_cell.fill = fill
            example_cell.number_format = column_dimension.number_format

        worksheet.row_dimensions[2].height = 20

        for column_index, column in enumerate(sheet_contract.columns, 1):
            reference_type = FIELD_REFERENCE_TYPES.get(column.name)
            cell_range = reference_ranges.get(reference_type or "")
            if not cell_range:
                continue
            validation = DataValidation(
                type="list",
                formula1=f"'References'!$B${cell_range[0]}:$B${cell_range[1]}",
                allow_blank=column.name not in required_columns_for_contract(
                    self.contract, sheet_contract.name,
                ),
            )
            validation.error = "Pilih kode yang tersedia pada sheet References."
            validation.errorTitle = "Nilai tidak valid"
            validation.prompt = "Gunakan dropdown atau kode exact dari sheet References."
            validation.promptTitle = "Reference canonical"
            validation.errorStyle = "stop"
            validation.showErrorMessage = True
            validation.showInputMessage = True
            worksheet.add_data_validation(validation)
            validation.add(
                f"{get_column_letter(column_index)}2:{get_column_letter(column_index)}{DATA_ROW_END}"
            )

        if self.contract.template_version in {"4", "5"} and sheet_contract.name == "Employees":
            self._add_v4_primary_field_validations(worksheet, sheet_contract)

        worksheet.auto_filter.ref = (
            f"A1:{get_column_letter(len(sheet_contract.columns))}{DATA_ROW_END}"
        )
        # Data sheets must remain genuinely editable. Column-level Protection is
        # not inherited by fresh blank cells in Excel: A3 and subsequent input
        # rows were therefore locked while sheet protection was active. Parser,
        # manifest signature, and exact-contract validation remain the security
        # boundary; sheet protection is retained only for metadata sheets.
        worksheet.protection.sheet = False

    @staticmethod
    def _add_v4_primary_field_validations(worksheet, sheet_contract) -> None:
        columns = {column.name: index for index, column in enumerate(sheet_contract.columns, 1)}
        data_column_indexes = [
            index for name, index in columns.items() if name != "example_only"
        ]
        last_data_letter = get_column_letter(max(data_column_indexes))
        blank_row_formula = f"COUNTA($A2:${last_data_letter}2)=0"
        rules = {
            "employee_number": (1, 64, "NIP wajib 1-64 karakter."),
            "full_name": (2, 200, "Nama lengkap wajib 2-200 karakter."),
            "phone": (8, 32, "Telepon utama wajib diisi 8-32 karakter."),
        }
        for field, (minimum, maximum, message) in rules.items():
            letter = get_column_letter(columns[field])
            validation = DataValidation(
                type="custom",
                formula1=(
                    f'=OR({blank_row_formula},AND({letter}2<>"",'
                    f"LEN({letter}2)>={minimum},LEN({letter}2)<={maximum}))"
                ),
                allow_blank=True,
            )
            validation.error = message
            validation.errorTitle = "Field wajib tidak valid"
            validation.errorStyle = "stop"
            validation.showErrorMessage = True
            validation.prompt = f"{message} Row yang sepenuhnya kosong boleh dibiarkan."
            validation.showInputMessage = True
            worksheet.add_data_validation(validation)
            validation.add(f"{letter}2:{letter}{DATA_ROW_END}")

        email_letter = get_column_letter(columns["email"])
        email_validation = DataValidation(
            type="custom",
            formula1=(
                f'=OR({blank_row_formula},AND({email_letter}2<>"",'
                f'LEN({email_letter}2)<=320,ISNUMBER(SEARCH("@",{email_letter}2)),'
                f'ISNUMBER(SEARCH(".",{email_letter}2,SEARCH("@",{email_letter}2)+2))))'
            ),
            allow_blank=True,
        )
        email_validation.error = "Email utama wajib diisi dengan format email yang valid."
        email_validation.errorTitle = "Email tidak valid"
        email_validation.errorStyle = "stop"
        email_validation.showErrorMessage = True
        email_validation.prompt = (
            "Gunakan email utama seperti field Email pada Add Employee; row kosong boleh dibiarkan."
        )
        email_validation.showInputMessage = True
        worksheet.add_data_validation(email_validation)
        email_validation.add(f"{email_letter}2:{email_letter}{DATA_ROW_END}")

    @staticmethod
    def _set_text(cell, value: str) -> None:
        cell.value = value
        cell.data_type = "s"
        cell.number_format = "@"

    @staticmethod
    def _protect_metadata_sheet(worksheet) -> None:
        worksheet.protection.sheet = True
        worksheet.protection.set_password(TEMPLATE_PROTECTION_PASSWORD)
        worksheet.protection.selectLockedCells = True
        worksheet.protection.selectUnlockedCells = False

    @staticmethod
    def _reference_ranges(
        references: tuple[EmployeeImportReference, ...],
    ) -> dict[str, tuple[int, int]]:
        ranges: dict[str, tuple[int, int]] = {}
        for row_index, item in enumerate(references, 2):
            current = ranges.get(item.reference_type)
            ranges[item.reference_type] = (
                current[0] if current else row_index,
                row_index,
            )
        return ranges

    @staticmethod
    def _example_row(sheet_contract) -> dict[str, object]:
        defaults: dict[str, object] = {}
        for column in sheet_contract.columns:
            if column.value_type == "date":
                defaults[column.name] = "2026-01-01"
            elif column.value_type == "boolean":
                defaults[column.name] = "no"
            elif column.value_type == "integer":
                defaults[column.name] = 1
            elif column.value_type == "decimal":
                defaults[column.name] = "1.00"
            else:
                defaults[column.name] = None
        values: dict[str, object] = {
            "employee_number": "EXAMPLE-001",
            "full_name": "Contoh Employee",
            "work_email": "contoh.employee@example.invalid",
            "primary_phone": "081200000001",
            "email": "contoh.employee@example.invalid",
            "phone": "081200000001",
            "gender": "male",
            "marital_status": "single",
            "employment_type": "permanent",
            "address_type": "registered",
            "address_line": "Jl. Contoh No. 1",
            "relationship": "family",
            "phone_number": "081200000002",
            "contract_number": "CONTOH-001",
            "contract_type": "contract",
            "start_date": "2026-01-01",
            "end_date": "2026-12-31",
            "education_level": "sarjana",
            "institution_name": "Institusi Contoh",
            "major": "Bidang Contoh",
            "start_year": 2020,
            "graduation_year": 2024,
            "gpa": 3.5,
            "company_name": "Perusahaan Contoh",
            "position_name": "Posisi Contoh",
            "certification_name": "Sertifikasi Contoh",
            "issuing_organization": "Organisasi Contoh",
            "issue_date": "2026-01-01",
            "expiry_date": "2027-01-01",
            "bank_name_fallback": "Bank Contoh",
            "account_number": "000123456789",
            "account_holder_name": "Contoh Employee",
            "payment_method": "bank_transfer",
            "currency": "IDR",
            "compliance_type": "ktp",
            "document_number": "0000000000000000",
            "shirt_size": "M",
            "pants_size": "M",
            "jacket_size": "M",
            "shoe_size": "40",
            "helmet_size": "M",
            "height_cm": 170.0,
            "weight_kg": 65.0,
            "medical_clearance_status": "fit",
            "skill_name": "Komunikasi",
            "skill_level": "advanced",
            "language_name": "Bahasa Indonesia",
            "language_level": "native",
            "is_primary": "yes",
            "is_same_as_registered": "no",
            "example_only": "yes",
        }
        for key, value in values.items():
            if key in defaults:
                defaults[key] = value
        return defaults
