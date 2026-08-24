from __future__ import annotations

from io import BytesIO

from openpyxl import load_workbook

from services.employee.import_parser import EMPLOYEE_IMPORT_V4_CONTRACT
from services.employee.import_template import (
    EmployeeImportTemplateGenerator,
    RESTRICTED_SHEETS,
    REQUIRED_COLUMNS,
    employee_import_contract_hash,
    required_columns_for_contract,
)
from tests.test_employee_import_phase3_template_generator import (
    MANIFEST_SECRET,
    NOW,
    TENANT_ID,
    _result,
    template_conn,
)


SHEET_POLICIES = {
    "Instructions": ("template generator", "one metadata sheet", "system", "no"),
    "Employees": (
        "EmployeeImportValidationService -> EmployeeCreateCoordinator",
        "one row per Employee",
        "employee_number parent",
        "no",
    ),
    "Addresses": ("AddressService", "zero or more rows per Employee", "validate_address", "no"),
    "Family_Members": ("FamilyService", "zero or more rows per Employee", "validate_family_member", "no"),
    "Emergency_Contacts": (
        "EmergencyContactService",
        "zero or more rows per Employee",
        "validate_emergency_contact",
        "no",
    ),
    "Contracts": ("ContractService", "zero or more rows per Employee", "validate_contract", "no"),
    "Educations": (
        "EducationExperienceService",
        "zero or more rows per Employee",
        "validate_education",
        "no",
    ),
    "Work_Experiences": (
        "EducationExperienceService",
        "zero or more rows per Employee",
        "validate_work_experience",
        "no",
    ),
    "Certifications": (
        "EducationExperienceService",
        "zero or more rows per Employee",
        "validate_certification",
        "no",
    ),
    "Bank_Accounts": (
        "BankAccountService",
        "zero or more rows per Employee",
        "validate_bank_account",
        "restricted",
    ),
    "Payroll_Finance": (
        "PayrollFinanceService",
        "zero or one profile per Employee",
        "validate_payroll_finance_profile",
        "restricted",
    ),
    "Legal_Compliance": (
        "ComplianceService",
        "zero or more rows per Employee",
        "validate_compliance",
        "restricted",
    ),
    "Additional_Profile": (
        "AdditionalProfileService",
        "zero or one profile per Employee",
        "validate_additional_profile",
        "no",
    ),
    "Medical_Notes": (
        "MedicalNotesService",
        "zero or one profile per Employee",
        "validate_medical_notes",
        "restricted",
    ),
    "Skills": ("SkillsService", "zero or more rows per Employee", "validate_skill", "no"),
    "Languages": ("LanguageService", "zero or more rows per Employee", "validate_language", "no"),
    "References": ("EmployeeImportReferenceResolver", "one tenant snapshot", "exact code", "system"),
    "__Manifest": ("signed template boundary", "one signed manifest", "HMAC verification", "system"),
}


def _instructions(workbook):
    return {str(row[0].value): str(row[1].value) for row in workbook["Instructions"].iter_rows(min_row=2)}


def test_phase13_v4_add_employee_parity_and_intentional_boundaries(template_conn):
    assert employee_import_contract_hash(EMPLOYEE_IMPORT_V4_CONTRACT) == (
        "ed01503ec81e1ff95bbfbbe11fb510e394e8f1498ed6d9e2058dc6827df17cd9"
    )
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        headers = tuple(cell.value for cell in workbook["Employees"][1])
        required = required_columns_for_contract(EMPLOYEE_IMPORT_V4_CONTRACT, "Employees")
        assert {"employee_number", "full_name", "email", "phone", "gender", "marital_status"} <= set(headers)
        assert required == {"employee_number", "full_name", "email", "phone", "gender", "marital_status"}
        assert "personal_email" not in headers
        assert required_columns_for_contract(EMPLOYEE_IMPORT_V4_CONTRACT, "Addresses") == {
            "employee_number", "address_type", "address_line", "is_primary", "is_same_as_registered"
        }
    finally:
        workbook.close()

    add_form = open("templates/dashboard/partials/employee_create_form.html", encoding="utf-8").read()
    for field in ("employee_number", "name", "email", "phone", "gender", "marital_status", "address"):
        assert f'name="{field}"' in add_form
    for forbidden in ("assignment_id", "deployment_id", "shift_id", "roster_id", "attendance_id", "payroll_run_id"):
        assert forbidden not in EMPLOYEE_IMPORT_V4_CONTRACT.sheet("Employees").headers


def test_phase13_sheet_owner_cardinality_validator_and_permission_matrix_is_complete():
    contract_sheets = {sheet.name: sheet for sheet in EMPLOYEE_IMPORT_V4_CONTRACT.sheets}
    assert set(contract_sheets) == set(SHEET_POLICIES)
    for sheet_name, sheet in contract_sheets.items():
        owner, cardinality, validator, permission = SHEET_POLICIES[sheet_name]
        assert owner and cardinality and validator and permission
        assert all(column.name and column.value_type in {"text", "date", "boolean", "integer", "decimal", "manifest"}
                   for column in sheet.columns)
        if sheet_name not in {"Instructions", "References", "__Manifest"}:
            assert "employee_number" in sheet.headers
            assert "example_only" in sheet.headers
            assert sheet_name in REQUIRED_COLUMNS
            assert required_columns_for_contract(EMPLOYEE_IMPORT_V4_CONTRACT, sheet_name) <= set(sheet.headers)
            assert (sheet_name in RESTRICTED_SHEETS) == (permission == "restricted")


def test_phase13_instructions_remove_operator_ambiguity(template_conn):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        instructions = _instructions(workbook)
    finally:
        workbook.close()

    expected_sections = {
        "Tujuan", "Quick start", "Wajib", "Parent key", "Baris kosong", "Format",
        "Leading zero", "Contoh", "Warna", "References", "Restricted", "Keamanan",
        "Create-only", "Status hasil", "Batas", "Field wajib", "Email dan telepon",
        "Sheet opsional", "Dibuat",
    }
    assert expected_sections <= set(instructions)
    assert "database ID" in instructions["Parent key"]
    assert "partial row" in instructions["Baris kosong"]
    assert "tidak perlu dihapus" in instructions["Contoh"]
    assert "Export Data Employee" in instructions["Wajib"]
    assert "restricted" in instructions["Restricted"]
    assert "assignment" in instructions["Create-only"]


def test_phase13_every_data_sheet_has_one_synthetic_example_and_no_real_contact(template_conn):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        for sheet in EMPLOYEE_IMPORT_V4_CONTRACT.sheets:
            if sheet.category not in {"employee", "child"}:
                continue
            example = EmployeeImportTemplateGenerator._example_row(sheet)
            assert example["example_only"] == "yes"
            assert example.get("email", example.get("work_email")) in {None, "contoh.employee@example.invalid"}
            assert example.get("phone", example.get("primary_phone")) in {None, "081200000001"}
            headers = tuple(cell.value for cell in workbook[sheet.name][1])
            assert set(example) == set(headers)
    finally:
        workbook.close()
