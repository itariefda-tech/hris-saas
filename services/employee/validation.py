from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import re

from .errors import EmployeeValidationError


GENDER_VALUES = {"male", "female"}
MARITAL_STATUS_VALUES = {"single", "married", "divorced", "widowed", "unknown"}
BLOOD_TYPE_VALUES = frozenset({
    "A", "A+", "A-", "B", "B+", "B-", "AB", "AB+", "AB-", "O", "O+", "O-", "UNKNOWN",
})
EMPLOYMENT_STATUS_VALUES = {
    "draft",
    "active",
    "probation",
    "contract",
    "permanent",
    "suspended",
    "resigned",
    "terminated",
    "retired",
    "inactive",
    "blacklisted",
}
EMPLOYMENT_TYPE_VALUES = {"permanent", "contract", "probation", "intern", "daily", "freelance", "outsourced"}
CONTRACT_STATUS_VALUES = {"draft", "active", "expired", "terminated", "archived"}
VERIFICATION_STATUS_VALUES = {"unverified", "pending", "verified", "rejected"}
PAYMENT_METHOD_VALUES = {"bank_transfer", "cash", "other"}
COMPLIANCE_STATUS_VALUES = {"valid", "expiring_soon", "expired", "not_required", "pending_verification"}
COMPLIANCE_TYPE_VALUES = {
    "ktp",
    "npwp",
    "bpjs_kesehatan",
    "bpjs_tk",
    "kta",
    "skck",
    "sim_a",
    "sim_b1",
    "sim_b2",
    "sim_c",
    "passport",
    "visa",
    "work_permit",
    "security_license",
    "medical_clearance",
    "other",
}
MEDICAL_CLEARANCE_STATUS_VALUES = {"unknown", "fit", "fit_with_restriction", "unfit", "pending"}
DOCUMENT_VERIFICATION_STATUS_VALUES = {"unverified", "pending", "verified", "rejected"}
DOCUMENT_TYPE_VALUES = {
    "profile_photo",
    "ktp",
    "kk",
    "npwp",
    "bpjs_health",
    "bpjs_employment",
    "bank_book",
    "diploma",
    "transcript",
    "certificate",
    "skck",
    "kta",
    "sim",
    "passport",
    "visa",
    "contract",
    "cv",
    "medical_document",
    "other",
}
DOCUMENT_ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/webp",
}
DOCUMENT_MAX_SIZE_BYTES = 10 * 1024 * 1024
ADDRESS_TYPE_VALUES = {"registered", "domicile", "other"}


@dataclass(frozen=True)
class PersonalProfilePayload:
    gender: str | None = None
    birth_place: str | None = None
    birth_date: str | None = None
    religion: str | None = None
    blood_type: str | None = None
    marital_status: str | None = None
    nationality: str | None = None
    primary_phone: str | None = None
    secondary_phone: str | None = None
    personal_email: str | None = None
    national_id_number: str | None = None
    tax_number: str | None = None


@dataclass(frozen=True)
class AddressPayload:
    address_type: str = "registered"
    address_line: str | None = None
    province: str | None = None
    city: str | None = None
    district: str | None = None
    subdistrict: str | None = None
    postal_code: str | None = None
    is_primary: bool = True
    is_same_as_registered: bool = False


@dataclass(frozen=True)
class EmergencyContactPayload:
    full_name: str | None = None
    relationship: str | None = None
    phone_number: str | None = None
    alternate_phone: str | None = None
    address: str | None = None
    priority_order: int = 1
    is_primary: bool = True


@dataclass(frozen=True)
class FamilyMemberPayload:
    relationship: str | None = None
    full_name: str | None = None
    gender: str | None = None
    birth_place: str | None = None
    birth_date: str | None = None
    birth_notes: str | None = None
    national_id_number: str | None = None
    phone_number: str | None = None
    is_dependent: bool = False
    sort_order: int = 0
    notes: str | None = None


@dataclass(frozen=True)
class EmploymentPayload:
    employment_status: str = "draft"
    employment_type: str | None = None
    join_date: str | None = None
    probation_start_date: str | None = None
    probation_end_date: str | None = None
    permanent_date: str | None = None
    last_working_date: str | None = None
    exit_reason: str | None = None
    work_email: str | None = None
    work_phone: str | None = None
    department_name: str | None = None
    position_name: str | None = None
    job_level_name: str | None = None
    project_or_division_name: str | None = None
    supervisor_employee_id: int | None = None
    manager_employee_id: int | None = None
    work_location_id: int | None = None
    department_id: int | None = None
    organization_unit_id: int | None = None
    position_id: int | None = None
    job_level_id: int | None = None
    grade_id: int | None = None
    reports_to_position_id: int | None = None


@dataclass(frozen=True)
class ContractPayload:
    contract_number: str | None = None
    contract_type: str | None = None
    contract_status: str = "draft"
    start_date: str | None = None
    end_date: str | None = None
    notes: str | None = None
    is_active: bool = False


@dataclass(frozen=True)
class EducationPayload:
    education_level: str | None = None
    institution_name: str | None = None
    major: str | None = None
    start_year: int | None = None
    graduation_year: int | None = None
    gpa: float | None = None
    certificate_number: str | None = None
    document_id: int | None = None
    notes: str | None = None
    sort_order: int = 0


@dataclass(frozen=True)
class WorkExperiencePayload:
    company_name: str | None = None
    position_name: str | None = None
    industry: str | None = None
    start_date: str | None = None
    end_date: str | None = None
    is_current: bool = False
    job_description: str | None = None
    reason_for_leaving: str | None = None
    reference_contact: str | None = None
    document_id: int | None = None
    sort_order: int = 0


@dataclass(frozen=True)
class CertificationPayload:
    certificate_type_id: int | None = None
    certification_name: str | None = None
    issuing_organization: str | None = None
    certificate_number: str | None = None
    issue_date: str | None = None
    expiry_date: str | None = None
    document_id: int | None = None
    notes: str | None = None
    sort_order: int = 0


@dataclass(frozen=True)
class BankAccountPayload:
    bank_id: int | None = None
    bank_name: str | None = None
    bank_branch: str | None = None
    account_number: str | None = None
    account_holder_name: str | None = None
    is_primary: bool = False
    verification_status: str = "unverified"
    document_id: int | None = None


@dataclass(frozen=True)
class PayrollFinanceProfilePayload:
    tax_number: str | None = None
    tax_status: str | None = None
    ptkp_status: str | None = None
    spouse_has_income: int = 0
    bpjs_health_number: str | None = None
    bpjs_employment_number: str | None = None
    bpjs_health_status: str | None = None
    bpjs_employment_status: str | None = None
    payroll_group_id: int | None = None
    salary_structure_id: int | None = None
    payment_method: str | None = None
    payroll_effective_date: str | None = None
    currency: str = "IDR"
    verification_status: str = "unverified"


@dataclass(frozen=True)
class CompliancePayload:
    compliance_type: str | None = None
    document_number: str | None = None
    issued_date: str | None = None
    expiry_date: str | None = None
    issuing_authority: str | None = None
    status: str = "pending_verification"
    document_id: int | None = None
    notes: str | None = None
    notification_hook_key: str | None = None


@dataclass(frozen=True)
class AdditionalProfilePayload:
    shirt_size: str | None = None
    pants_size: str | None = None
    jacket_size: str | None = None
    shoe_size: str | None = None
    helmet_size: str | None = None
    height_cm: float | None = None
    weight_kg: float | None = None
    general_notes: str | None = None
    internal_hr_notes: str | None = None
    special_requirements: str | None = None
    hobbies: str | None = None


@dataclass(frozen=True)
class MedicalNotesPayload:
    allergy_notes: str | None = None
    medical_condition_notes: str | None = None
    medication_notes: str | None = None
    work_restriction_notes: str | None = None
    last_medical_check_date: str | None = None
    medical_clearance_status: str = "unknown"


@dataclass(frozen=True)
class SkillPayload:
    skill_name: str | None = None
    skill_level: str | None = None
    notes: str | None = None
    sort_order: int = 0


@dataclass(frozen=True)
class LanguagePayload:
    language_name: str | None = None
    language_level: str | None = None
    notes: str | None = None
    sort_order: int = 0


@dataclass(frozen=True)
class DocumentPayload:
    document_type: str | None = None
    document_name: str | None = None
    document_number: str | None = None
    original_filename: str | None = None
    storage_key: str | None = None
    mime_type: str | None = None
    file_size: int = 0
    file_sha256: str | None = None
    issued_date: str | None = None
    expiry_date: str | None = None
    verification_status: str = "unverified"
    is_confidential: bool = False
    notes: str | None = None
    antivirus_status: str = "pending"


def clean_text(value: object) -> str | None:
    text = str(value or "").strip()
    return text or None


def normalize_email(value: object) -> str | None:
    text = clean_text(value)
    if text is None:
        return None
    lowered = text.lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", lowered):
        raise EmployeeValidationError("Email employee tidak valid.", details={"field": "email"})
    return lowered


def validate_iso_date(value: object, field: str) -> str | None:
    text = clean_text(value)
    if text is None:
        return None
    try:
        parsed = date.fromisoformat(text)
    except ValueError as exc:
        raise EmployeeValidationError(f"{field} wajib format YYYY-MM-DD.", details={"field": field}) from exc
    if field == "birth_date" and parsed > date.today():
        raise EmployeeValidationError("Tanggal lahir tidak boleh di masa depan.", details={"field": field})
    return text


def validate_optional_int(value: object, field: str) -> int | None:
    text = clean_text(value)
    if text is None:
        return None
    try:
        parsed = int(text)
    except (TypeError, ValueError) as exc:
        raise EmployeeValidationError(f"{field} wajib angka.", details={"field": field}) from exc
    if parsed <= 0:
        raise EmployeeValidationError(f"{field} wajib lebih dari 0.", details={"field": field})
    return parsed


def validate_sort_order(value: object) -> int:
    text = clean_text(value)
    if text is None:
        return 0
    try:
        return max(0, int(text))
    except (TypeError, ValueError) as exc:
        raise EmployeeValidationError("Sort order wajib angka.", details={"field": "sort_order"}) from exc


def validate_year(value: object, field: str) -> int | None:
    text = clean_text(value)
    if text is None:
        return None
    try:
        parsed = int(text)
    except (TypeError, ValueError) as exc:
        raise EmployeeValidationError(f"{field} wajib tahun angka.", details={"field": field}) from exc
    current_year = date.today().year + 10
    if parsed < 1900 or parsed > current_year:
        raise EmployeeValidationError(f"{field} di luar rentang valid.", details={"field": field})
    return parsed


def validate_decimal(value: object, field: str) -> float | None:
    text = clean_text(value)
    if text is None:
        return None
    try:
        parsed = float(text)
    except (TypeError, ValueError) as exc:
        raise EmployeeValidationError(f"{field} wajib angka desimal.", details={"field": field}) from exc
    if parsed < 0 or parsed > 4:
        raise EmployeeValidationError(f"{field} wajib antara 0 dan 4.", details={"field": field})
    return parsed


def validate_measurement(value: object, field: str, *, minimum: float, maximum: float) -> float | None:
    text = clean_text(value)
    if text is None:
        return None
    try:
        parsed = float(text)
    except (TypeError, ValueError) as exc:
        raise EmployeeValidationError(f"{field} wajib angka.", details={"field": field}) from exc
    if parsed < minimum or parsed > maximum:
        raise EmployeeValidationError(f"{field} di luar rentang valid.", details={"field": field})
    return parsed


def _assert_date_order(start: str | None, end: str | None, start_field: str, end_field: str) -> None:
    if start and end and date.fromisoformat(start) > date.fromisoformat(end):
        raise EmployeeValidationError(
            f"{start_field} tidak boleh setelah {end_field}.",
            details={"field": end_field, "start_field": start_field},
        )


def validate_personal_profile(payload: dict) -> PersonalProfilePayload:
    gender = clean_text(payload.get("gender"))
    if gender and gender not in GENDER_VALUES:
        raise EmployeeValidationError("Gender tidak valid.", details={"field": "gender", "allowed": sorted(GENDER_VALUES)})
    marital_status = clean_text(payload.get("marital_status"))
    if marital_status and marital_status not in MARITAL_STATUS_VALUES:
        raise EmployeeValidationError("Status nikah tidak valid.", details={"field": "marital_status", "allowed": sorted(MARITAL_STATUS_VALUES)})
    blood_type = clean_text(payload.get("blood_type"))
    if blood_type:
        blood_type = blood_type.upper()
        if blood_type not in BLOOD_TYPE_VALUES:
            raise EmployeeValidationError("Golongan darah tidak valid.", details={"field": "blood_type"})
    return PersonalProfilePayload(
        gender=gender,
        birth_place=clean_text(payload.get("birth_place")),
        birth_date=validate_iso_date(payload.get("birth_date"), "birth_date"),
        religion=clean_text(payload.get("religion")),
        blood_type=blood_type,
        marital_status=marital_status,
        nationality=clean_text(payload.get("nationality")) or "Indonesia",
        primary_phone=clean_text(payload.get("primary_phone")),
        secondary_phone=clean_text(payload.get("secondary_phone")),
        personal_email=normalize_email(payload.get("personal_email")) if clean_text(payload.get("personal_email")) else None,
        national_id_number=clean_text(payload.get("national_id_number")),
        tax_number=clean_text(payload.get("tax_number")),
    )


def validate_address(payload: dict) -> AddressPayload:
    address_type = clean_text(payload.get("address_type")) or "registered"
    if address_type not in ADDRESS_TYPE_VALUES:
        raise EmployeeValidationError("Tipe alamat tidak valid.", details={"field": "address_type", "allowed": sorted(ADDRESS_TYPE_VALUES)})
    postal_code = clean_text(payload.get("postal_code"))
    if postal_code and not re.match(r"^[0-9A-Za-z -]{3,12}$", postal_code):
        raise EmployeeValidationError("Kode pos tidak valid.", details={"field": "postal_code"})
    return AddressPayload(
        address_type=address_type,
        address_line=clean_text(payload.get("address_line")),
        province=clean_text(payload.get("province")),
        city=clean_text(payload.get("city")),
        district=clean_text(payload.get("district")),
        subdistrict=clean_text(payload.get("subdistrict")),
        postal_code=postal_code,
        is_primary=bool(payload.get("is_primary", True)),
        is_same_as_registered=bool(payload.get("is_same_as_registered", False)),
    )


def validate_emergency_contact(payload: dict) -> EmergencyContactPayload:
    priority_raw = payload.get("priority_order", 1)
    try:
        priority_order = max(1, int(priority_raw))
    except (TypeError, ValueError) as exc:
        raise EmployeeValidationError("Priority kontak darurat tidak valid.", details={"field": "priority_order"}) from exc
    return EmergencyContactPayload(
        full_name=clean_text(payload.get("full_name")),
        relationship=clean_text(payload.get("relationship")),
        phone_number=clean_text(payload.get("phone_number")),
        alternate_phone=clean_text(payload.get("alternate_phone")),
        address=clean_text(payload.get("address")),
        priority_order=priority_order,
        is_primary=bool(payload.get("is_primary", True)),
    )


def validate_family_member(payload: dict) -> FamilyMemberPayload:
    full_name = clean_text(payload.get("full_name"))
    if not full_name:
        raise EmployeeValidationError("Nama anggota keluarga wajib diisi.", details={"field": "full_name"})
    gender = clean_text(payload.get("gender"))
    if gender and gender not in GENDER_VALUES:
        raise EmployeeValidationError("Gender anggota keluarga tidak valid.", details={"field": "gender", "allowed": sorted(GENDER_VALUES)})
    return FamilyMemberPayload(
        relationship=clean_text(payload.get("relationship")),
        full_name=full_name,
        gender=gender,
        birth_place=clean_text(payload.get("birth_place")),
        birth_date=validate_iso_date(payload.get("birth_date"), "birth_date"),
        birth_notes=clean_text(payload.get("birth_notes")),
        national_id_number=clean_text(payload.get("national_id_number")),
        phone_number=clean_text(payload.get("phone_number")),
        is_dependent=bool(payload.get("is_dependent", False)),
        sort_order=validate_sort_order(payload.get("sort_order")),
        notes=clean_text(payload.get("notes")),
    )


def validate_employment(payload: dict) -> EmploymentPayload:
    employment_status = clean_text(payload.get("employment_status")) or "draft"
    if employment_status not in EMPLOYMENT_STATUS_VALUES:
        raise EmployeeValidationError("Status employment tidak valid.", details={"field": "employment_status", "allowed": sorted(EMPLOYMENT_STATUS_VALUES)})
    employment_type = clean_text(payload.get("employment_type"))
    if employment_type and employment_type not in EMPLOYMENT_TYPE_VALUES:
        raise EmployeeValidationError("Tipe employment tidak valid.", details={"field": "employment_type", "allowed": sorted(EMPLOYMENT_TYPE_VALUES)})
    join_date = validate_iso_date(payload.get("join_date"), "join_date")
    probation_start_date = validate_iso_date(payload.get("probation_start_date"), "probation_start_date")
    probation_end_date = validate_iso_date(payload.get("probation_end_date"), "probation_end_date")
    permanent_date = validate_iso_date(payload.get("permanent_date"), "permanent_date")
    last_working_date = validate_iso_date(payload.get("last_working_date"), "last_working_date")
    _assert_date_order(probation_start_date, probation_end_date, "probation_start_date", "probation_end_date")
    _assert_date_order(join_date, permanent_date, "join_date", "permanent_date")
    _assert_date_order(join_date, last_working_date, "join_date", "last_working_date")
    return EmploymentPayload(
        employment_status=employment_status,
        employment_type=employment_type,
        join_date=join_date,
        probation_start_date=probation_start_date,
        probation_end_date=probation_end_date,
        permanent_date=permanent_date,
        last_working_date=last_working_date,
        exit_reason=clean_text(payload.get("exit_reason")),
        work_email=normalize_email(payload.get("work_email")) if clean_text(payload.get("work_email")) else None,
        work_phone=clean_text(payload.get("work_phone")),
        department_name=clean_text(payload.get("department_name")),
        position_name=clean_text(payload.get("position_name")),
        job_level_name=clean_text(payload.get("job_level_name")),
        project_or_division_name=clean_text(payload.get("project_or_division_name")),
        supervisor_employee_id=validate_optional_int(payload.get("supervisor_employee_id"), "supervisor_employee_id"),
        manager_employee_id=validate_optional_int(payload.get("manager_employee_id"), "manager_employee_id"),
        work_location_id=validate_optional_int(payload.get("work_location_id"), "work_location_id"),
        department_id=validate_optional_int(payload.get("department_id"), "department_id"),
        organization_unit_id=validate_optional_int(payload.get("organization_unit_id"), "organization_unit_id"),
        position_id=validate_optional_int(payload.get("position_id"), "position_id"),
        job_level_id=validate_optional_int(payload.get("job_level_id"), "job_level_id"),
        grade_id=validate_optional_int(payload.get("grade_id"), "grade_id"),
        reports_to_position_id=validate_optional_int(payload.get("reports_to_position_id"), "reports_to_position_id"),
    )


def validate_contract(payload: dict) -> ContractPayload:
    contract_status = clean_text(payload.get("contract_status")) or "draft"
    if contract_status not in CONTRACT_STATUS_VALUES:
        raise EmployeeValidationError("Status kontrak tidak valid.", details={"field": "contract_status", "allowed": sorted(CONTRACT_STATUS_VALUES)})
    contract_type = clean_text(payload.get("contract_type"))
    if str(contract_type or "").casefold() == "pkwt":
        raise EmployeeValidationError(
            "Kontrak PKWT wajib dibuat melalui layanan PKWT canonical.",
            details={"field": "contract_type", "code": "PKWT_CANONICAL_SERVICE_REQUIRED"},
        )
    start_date = validate_iso_date(payload.get("start_date"), "start_date")
    end_date = validate_iso_date(payload.get("end_date"), "end_date")
    _assert_date_order(start_date, end_date, "start_date", "end_date")
    return ContractPayload(
        contract_number=clean_text(payload.get("contract_number")),
        contract_type=contract_type,
        contract_status=contract_status,
        start_date=start_date,
        end_date=end_date,
        notes=clean_text(payload.get("notes")),
        is_active=bool(payload.get("is_active", False)),
    )


def validate_education(payload: dict) -> EducationPayload:
    institution_name = clean_text(payload.get("institution_name"))
    if not institution_name:
        raise EmployeeValidationError("Nama institusi wajib diisi.", details={"field": "institution_name"})
    start_year = validate_year(payload.get("start_year"), "start_year")
    graduation_year = validate_year(payload.get("graduation_year"), "graduation_year")
    if start_year and graduation_year and start_year > graduation_year:
        raise EmployeeValidationError("Start year tidak boleh setelah graduation year.", details={"field": "graduation_year"})
    return EducationPayload(
        education_level=clean_text(payload.get("education_level")),
        institution_name=institution_name,
        major=clean_text(payload.get("major")),
        start_year=start_year,
        graduation_year=graduation_year,
        gpa=validate_decimal(payload.get("gpa"), "gpa"),
        certificate_number=clean_text(payload.get("certificate_number")),
        document_id=validate_optional_int(payload.get("document_id"), "document_id"),
        notes=clean_text(payload.get("notes")),
        sort_order=validate_sort_order(payload.get("sort_order")),
    )


def validate_work_experience(payload: dict) -> WorkExperiencePayload:
    company_name = clean_text(payload.get("company_name"))
    if not company_name:
        raise EmployeeValidationError("Nama perusahaan wajib diisi.", details={"field": "company_name"})
    start_date = validate_iso_date(payload.get("start_date"), "start_date")
    end_date = validate_iso_date(payload.get("end_date"), "end_date")
    is_current = bool(payload.get("is_current", False))
    if is_current:
        end_date = None
    _assert_date_order(start_date, end_date, "start_date", "end_date")
    return WorkExperiencePayload(
        company_name=company_name,
        position_name=clean_text(payload.get("position_name")),
        industry=clean_text(payload.get("industry")),
        start_date=start_date,
        end_date=end_date,
        is_current=is_current,
        job_description=clean_text(payload.get("job_description")),
        reason_for_leaving=clean_text(payload.get("reason_for_leaving")),
        reference_contact=clean_text(payload.get("reference_contact")),
        document_id=validate_optional_int(payload.get("document_id"), "document_id"),
        sort_order=validate_sort_order(payload.get("sort_order")),
    )


def validate_certification(payload: dict) -> CertificationPayload:
    certificate_type_id = validate_optional_int(payload.get("certificate_type_id"), "certificate_type_id")
    certification_name = clean_text(payload.get("certification_name"))
    if not certification_name and not certificate_type_id:
        raise EmployeeValidationError("Jenis sertifikat wajib dipilih.", details={"field": "certificate_type_id"})
    issue_date = validate_iso_date(payload.get("issue_date"), "issue_date")
    expiry_date = validate_iso_date(payload.get("expiry_date"), "expiry_date")
    _assert_date_order(issue_date, expiry_date, "issue_date", "expiry_date")
    return CertificationPayload(
        certificate_type_id=certificate_type_id,
        certification_name=certification_name,
        issuing_organization=clean_text(payload.get("issuing_organization")),
        certificate_number=clean_text(payload.get("certificate_number")),
        issue_date=issue_date,
        expiry_date=expiry_date,
        document_id=validate_optional_int(payload.get("document_id"), "document_id"),
        notes=clean_text(payload.get("notes")),
        sort_order=validate_sort_order(payload.get("sort_order")),
    )


def _validate_financial_number(value: object, field: str, *, required: bool = False) -> str | None:
    text = clean_text(value)
    if text is None:
        if required:
            raise EmployeeValidationError(f"{field} wajib diisi.", details={"field": field})
        return None
    if text.startswith("'"):
        text = text[1:]
    normalized = re.sub(r"[\s.-]", "", text)
    if not re.match(r"^[0-9A-Za-z]{4,40}$", normalized):
        raise EmployeeValidationError(f"{field} tidak valid.", details={"field": field})
    return normalized


def _validate_verification_status(value: object, field: str = "verification_status") -> str:
    status = clean_text(value) or "unverified"
    if status not in VERIFICATION_STATUS_VALUES:
        raise EmployeeValidationError("Status verifikasi tidak valid.", details={"field": field, "allowed": sorted(VERIFICATION_STATUS_VALUES)})
    return status


def validate_bank_account(payload: dict) -> BankAccountPayload:
    account_number = _validate_financial_number(payload.get("account_number"), "account_number", required=True)
    holder = clean_text(payload.get("account_holder_name"))
    if not holder:
        raise EmployeeValidationError("Nama pemilik rekening wajib diisi.", details={"field": "account_holder_name"})
    return BankAccountPayload(
        bank_id=validate_optional_int(payload.get("bank_id"), "bank_id"),
        bank_name=clean_text(payload.get("bank_name")),
        bank_branch=clean_text(payload.get("bank_branch")),
        account_number=account_number,
        account_holder_name=holder,
        is_primary=bool(payload.get("is_primary", False)),
        verification_status=_validate_verification_status(payload.get("verification_status")),
        document_id=validate_optional_int(payload.get("document_id"), "document_id"),
    )


def validate_payroll_finance_profile(payload: dict) -> PayrollFinanceProfilePayload:
    payment_method = clean_text(payload.get("payment_method"))
    if payment_method and payment_method not in PAYMENT_METHOD_VALUES:
        raise EmployeeValidationError("Payment method tidak valid.", details={"field": "payment_method", "allowed": sorted(PAYMENT_METHOD_VALUES)})
    currency = clean_text(payload.get("currency")) or "IDR"
    if not re.match(r"^[A-Z]{3}$", currency):
        raise EmployeeValidationError("Currency wajib ISO 4217 tiga huruf.", details={"field": "currency"})
    spouse_val = payload.get("spouse_has_income")
    spouse_has_income = 1 if str(spouse_val or "").strip() in ("1", "true", "True", "ya", "Ya") else 0
    return PayrollFinanceProfilePayload(
        tax_number=_validate_financial_number(payload.get("tax_number"), "tax_number"),
        tax_status=clean_text(payload.get("tax_status")),
        ptkp_status=clean_text(payload.get("ptkp_status")),
        spouse_has_income=spouse_has_income,
        bpjs_health_number=_validate_financial_number(payload.get("bpjs_health_number"), "bpjs_health_number"),
        bpjs_employment_number=_validate_financial_number(payload.get("bpjs_employment_number"), "bpjs_employment_number"),
        bpjs_health_status=clean_text(payload.get("bpjs_health_status")),
        bpjs_employment_status=clean_text(payload.get("bpjs_employment_status")),
        payroll_group_id=validate_optional_int(payload.get("payroll_group_id"), "payroll_group_id"),
        salary_structure_id=validate_optional_int(payload.get("salary_structure_id"), "salary_structure_id"),
        payment_method=payment_method,
        payroll_effective_date=validate_iso_date(payload.get("payroll_effective_date"), "payroll_effective_date"),
        currency=currency,
        verification_status=_validate_verification_status(payload.get("verification_status")),
    )


def validate_compliance(payload: dict) -> CompliancePayload:
    compliance_type = clean_text(payload.get("compliance_type"))
    if not compliance_type:
        raise EmployeeValidationError("Compliance type wajib diisi.", details={"field": "compliance_type"})
    compliance_type = compliance_type.lower().replace("-", "_")
    if compliance_type not in COMPLIANCE_TYPE_VALUES:
        raise EmployeeValidationError("Compliance type tidak valid.", details={"field": "compliance_type", "allowed": sorted(COMPLIANCE_TYPE_VALUES)})
    status = clean_text(payload.get("status")) or "pending_verification"
    if status not in COMPLIANCE_STATUS_VALUES:
        raise EmployeeValidationError("Status compliance tidak valid.", details={"field": "status", "allowed": sorted(COMPLIANCE_STATUS_VALUES)})
    issued_date = validate_iso_date(payload.get("issued_date"), "issued_date")
    expiry_date = validate_iso_date(payload.get("expiry_date"), "expiry_date")
    _assert_date_order(issued_date, expiry_date, "issued_date", "expiry_date")
    return CompliancePayload(
        compliance_type=compliance_type,
        document_number=clean_text(payload.get("document_number")),
        issued_date=issued_date,
        expiry_date=expiry_date,
        issuing_authority=clean_text(payload.get("issuing_authority")),
        status=status,
        document_id=validate_optional_int(payload.get("document_id"), "document_id"),
        notes=clean_text(payload.get("notes")),
        notification_hook_key=clean_text(payload.get("notification_hook_key")),
    )


def validate_additional_profile(payload: dict) -> AdditionalProfilePayload:
    return AdditionalProfilePayload(
        shirt_size=clean_text(payload.get("shirt_size")),
        pants_size=clean_text(payload.get("pants_size")),
        jacket_size=clean_text(payload.get("jacket_size")),
        shoe_size=clean_text(payload.get("shoe_size")),
        helmet_size=clean_text(payload.get("helmet_size")),
        height_cm=validate_measurement(payload.get("height_cm"), "height_cm", minimum=30, maximum=260),
        weight_kg=validate_measurement(payload.get("weight_kg"), "weight_kg", minimum=2, maximum=350),
        general_notes=clean_text(payload.get("general_notes")),
        internal_hr_notes=clean_text(payload.get("internal_hr_notes")),
        special_requirements=clean_text(payload.get("special_requirements")),
        hobbies=clean_text(payload.get("hobbies")),
    )


def validate_medical_notes(payload: dict) -> MedicalNotesPayload:
    status = clean_text(payload.get("medical_clearance_status")) or "unknown"
    if status not in MEDICAL_CLEARANCE_STATUS_VALUES:
        raise EmployeeValidationError("Status medical clearance tidak valid.", details={"field": "medical_clearance_status", "allowed": sorted(MEDICAL_CLEARANCE_STATUS_VALUES)})
    return MedicalNotesPayload(
        allergy_notes=clean_text(payload.get("allergy_notes")),
        medical_condition_notes=clean_text(payload.get("medical_condition_notes")),
        medication_notes=clean_text(payload.get("medication_notes")),
        work_restriction_notes=clean_text(payload.get("work_restriction_notes")),
        last_medical_check_date=validate_iso_date(payload.get("last_medical_check_date"), "last_medical_check_date"),
        medical_clearance_status=status,
    )


def validate_skill(payload: dict) -> SkillPayload:
    skill_name = clean_text(payload.get("skill_name"))
    if not skill_name:
        raise EmployeeValidationError("Skill wajib diisi.", details={"field": "skill_name"})
    return SkillPayload(
        skill_name=skill_name,
        skill_level=clean_text(payload.get("skill_level")),
        notes=clean_text(payload.get("notes")),
        sort_order=validate_sort_order(payload.get("sort_order")),
    )


def validate_language(payload: dict) -> LanguagePayload:
    language_name = clean_text(payload.get("language_name"))
    if not language_name:
        raise EmployeeValidationError("Language wajib diisi.", details={"field": "language_name"})
    return LanguagePayload(
        language_name=language_name,
        language_level=clean_text(payload.get("language_level")),
        notes=clean_text(payload.get("notes")),
        sort_order=validate_sort_order(payload.get("sort_order")),
    )


def validate_document_metadata(payload: dict) -> DocumentPayload:
    document_type = clean_text(payload.get("document_type")) or "other"
    document_type = document_type.lower().replace("-", "_")
    if document_type not in DOCUMENT_TYPE_VALUES:
        raise EmployeeValidationError("Document type tidak valid.", details={"field": "document_type", "allowed": sorted(DOCUMENT_TYPE_VALUES)})
    document_name = clean_text(payload.get("document_name"))
    if not document_name:
        raise EmployeeValidationError("Document name wajib diisi.", details={"field": "document_name"})
    storage_key = clean_text(payload.get("storage_key"))
    if not storage_key:
        raise EmployeeValidationError("Storage key wajib diisi.", details={"field": "storage_key"})
    mime_type = (clean_text(payload.get("mime_type")) or "").lower()
    if mime_type not in DOCUMENT_ALLOWED_MIME_TYPES:
        raise EmployeeValidationError("MIME type dokumen tidak diizinkan.", details={"field": "mime_type", "allowed": sorted(DOCUMENT_ALLOWED_MIME_TYPES)})
    try:
        file_size = int(payload.get("file_size") or 0)
    except (TypeError, ValueError) as exc:
        raise EmployeeValidationError("Ukuran file tidak valid.", details={"field": "file_size"}) from exc
    if file_size <= 0 or file_size > DOCUMENT_MAX_SIZE_BYTES:
        raise EmployeeValidationError("Ukuran file dokumen tidak valid.", details={"field": "file_size", "max_size": DOCUMENT_MAX_SIZE_BYTES})
    verification_status = clean_text(payload.get("verification_status")) or "unverified"
    if verification_status not in DOCUMENT_VERIFICATION_STATUS_VALUES:
        raise EmployeeValidationError("Status verifikasi dokumen tidak valid.", details={"field": "verification_status"})
    issued_date = validate_iso_date(payload.get("issued_date"), "issued_date")
    expiry_date = validate_iso_date(payload.get("expiry_date"), "expiry_date")
    _assert_date_order(issued_date, expiry_date, "issued_date", "expiry_date")
    return DocumentPayload(
        document_type=document_type,
        document_name=document_name,
        document_number=clean_text(payload.get("document_number")),
        original_filename=clean_text(payload.get("original_filename")),
        storage_key=storage_key,
        mime_type=mime_type,
        file_size=file_size,
        file_sha256=clean_text(payload.get("file_sha256")),
        issued_date=issued_date,
        expiry_date=expiry_date,
        verification_status=verification_status,
        is_confidential=bool(payload.get("is_confidential", False)),
        notes=clean_text(payload.get("notes")),
        antivirus_status=clean_text(payload.get("antivirus_status")) or "pending",
    )
