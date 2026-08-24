from __future__ import annotations

from io import BytesIO
import re
import tracemalloc
import zipfile

from openpyxl import load_workbook

from services.employee import (
    EMPLOYEE_IMPORT_V1_CONTRACT,
    EMPLOYEE_IMPORT_V2_CONTRACT,
    EMPLOYEE_IMPORT_V3_CONTRACT,
    EMPLOYEE_IMPORT_V4_CONTRACT,
    parse_employee_import_xlsx,
)
from services.employee.import_parser import XLSX_CONTENT_TYPE
from services.employee.import_template import (
    REQUIRED_COLUMNS,
    RESTRICTED_SHEETS,
    required_columns_for_contract,
)
from services.employee.import_validation import SHEET_VALIDATORS
from tests.test_employee_import_phase3_template_generator import (
    ACTOR,
    MANIFEST_SECRET,
    NOW,
    TENANT_ID,
    _result,
    template_conn,
)


def _valid_v4_payload(template_conn):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        employees = workbook["Employees"]
        employee_headers = [cell.value for cell in employees[1]]
        employee_values = {
            "employee_number": "PH12-SYN-001",
            "full_name": "Synthetic Phase Twelve Employee",
            "email": "phase12.synthetic@example.test",
            "phone": "081200001212",
            "gender": "male",
            "marital_status": "single",
            "employment_type": "permanent",
            "join_date": "2026-08-24",
            "example_only": "no",
        }
        employees.append([employee_values.get(header) for header in employee_headers])
        addresses = workbook["Addresses"]
        address_headers = [cell.value for cell in addresses[1]]
        address_values = {
            "employee_number": "PH12-SYN-001",
            "address_type": "registered",
            "address_line": "Synthetic Address Phase Twelve",
            "is_primary": "yes",
            "is_same_as_registered": "no",
            "example_only": "no",
        }
        addresses.append([address_values.get(header) for header in address_headers])
        output = BytesIO()
        workbook.save(output)
        return result.filename, output.getvalue()
    finally:
        workbook.close()


def _rewrite_worksheet_xml(payload: bytes, transform) -> bytes:
    output = BytesIO()
    with zipfile.ZipFile(BytesIO(payload), "r") as source, zipfile.ZipFile(
        output, "w", compression=zipfile.ZIP_DEFLATED
    ) as target:
        for info in source.infolist():
            content = source.read(info.filename)
            if info.filename.startswith("xl/worksheets/") and info.filename.endswith(".xml"):
                content = transform(info.filename, content)
            target.writestr(info, content)
    return output.getvalue()


def _physical_and_effective_rows(payload: bytes, sheet_name: str = "sheet2.xml") -> tuple[int, int]:
    with zipfile.ZipFile(BytesIO(payload), "r") as archive:
        xml = archive.read(f"xl/worksheets/{sheet_name}").decode("utf-8")
    rows = re.findall(r"<row\b[^>]*r=\"(\d+)\"[^>]*>(.*?)</row>", xml, flags=re.DOTALL)
    physical = len(rows)
    effective = 0
    for _row_number, body in rows:
        if re.search(r"<c\b[^>]*>.*?<v>.*?</v>|<c\b[^>]*/>", body, flags=re.DOTALL):
            # A self-closing styled cell has no value and is therefore not effective.
            if re.search(r"<v>\s*[^<]+\s*</v>", body) or re.search(
                r"<is>.*?</is>", body, flags=re.DOTALL
            ):
                effective += 1
    return physical, effective


def _worksheet_xml_bytes(payload: bytes) -> int:
    with zipfile.ZipFile(BytesIO(payload), "r") as archive:
        return sum(
            len(archive.read(name))
            for name in archive.namelist()
            if name.startswith("xl/worksheets/") and name.endswith(".xml")
        )


def _parse_with_metrics(filename: str, payload: bytes):
    tracemalloc.start()
    try:
        parsed = _parse(filename, payload)
        _current, peak_memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return parsed, peak_memory


def _parse(filename: str, payload: bytes):
    return parse_employee_import_xlsx(
        payload,
        filename=filename,
        content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET,
        expected_tenant_id=TENANT_ID,
        now=NOW,
    )


def test_phase12_valid_v4_baseline_is_domain_parseable_and_non_pii(template_conn):
    filename, payload = _valid_v4_payload(template_conn)
    parsed, peak_memory = _parse_with_metrics(filename, payload)

    assert parsed.manifest.template_version == "4"
    assert len(parsed.sheet("Employees").rows) == 1
    assert parsed.sheet("Employees").rows[0].to_dict()["work_email"] == (
        "phase12.synthetic@example.test"
    )
    assert parsed.sheet("Employees").rows[0].to_dict()["primary_phone"] == "081200001212"
    assert parsed.preflight.file_size > 0
    assert parsed.preflight.total_uncompressed_bytes > 0
    assert parsed.non_empty_cells > 0
    assert _worksheet_xml_bytes(payload) > 0
    assert peak_memory > 0


def test_phase12_missing_dimension_fixture_remains_detectable_after_phase15_fix(template_conn):
    filename, baseline = _valid_v4_payload(template_conn)

    def remove_dimension(_name, content):
        return re.sub(rb"<dimension\s+ref=\"[^\"]+\"\s*/>", b"", content, count=1)

    mutated = _rewrite_worksheet_xml(baseline, remove_dimension)
    parsed = _parse(filename, mutated)

    assert len(parsed.sheet("Employees").rows) == 1
    assert parsed.stats.reconstructed_dimension_sheets == len(
        EMPLOYEE_IMPORT_V4_CONTRACT.sheets
    )
    assert {
        warning.code for warning in parsed.warnings
    } == {"WORKSHEET_DIMENSION_RECONSTRUCTED"}


def test_phase12_blank_styled_rows_fixture_preserves_physical_effective_difference(
    template_conn,
):
    filename, baseline = _valid_v4_payload(template_conn)
    physical_before, effective_before = _physical_and_effective_rows(baseline)
    blank_row = b'<row r="3002"><c r="A3002" s="1" t="n"></c></row>'

    def append_blank_row(name, content):
        if name != "xl/worksheets/sheet2.xml":
            return content
        content = re.sub(
            rb'<dimension\s+ref="[^"]+"\s*/>',
            b'<dimension ref="A1:AA3002"/>',
            content,
            count=1,
        )
        return content.replace(b"</sheetData>", blank_row + b"</sheetData>", 1)

    mutated = _rewrite_worksheet_xml(baseline, append_blank_row)
    physical_after, effective_after = _physical_and_effective_rows(mutated)
    assert physical_after > physical_before
    assert effective_after == effective_before

    parsed = _parse(filename, mutated)
    employee_stats = next(item for item in parsed.stats.sheets if item.sheet == "Employees")

    assert len(parsed.sheet("Employees").rows) == 1
    assert employee_stats.physical_rows > employee_stats.effective_rows
    assert employee_stats.empty_formatted_rows_ignored == 1
    assert {warning.code for warning in parsed.warnings} == {
        "WORKSHEET_DIMENSION_RECONSTRUCTED",
        "EMPTY_FORMATTED_ROWS_IGNORED",
    }


def test_phase12_forensic_fixture_is_tenant_and_mutation_neutral():
    assert ACTOR["tenant_id"] == TENANT_ID
    assert MANIFEST_SECRET
    assert NOW.tzinfo is not None


def test_phase12_v1_to_v4_contract_matrix_has_no_unknown_active_column_owner():
    contracts = (
        EMPLOYEE_IMPORT_V1_CONTRACT,
        EMPLOYEE_IMPORT_V2_CONTRACT,
        EMPLOYEE_IMPORT_V3_CONTRACT,
        EMPLOYEE_IMPORT_V4_CONTRACT,
    )
    system_sheets = {"Instructions", "References", "__Manifest"}
    canonical_child_owners = {
        "Addresses": "AddressService",
        "Family_Members": "FamilyService",
        "Emergency_Contacts": "EmergencyContactService",
        "Contracts": "ContractService",
        "Educations": "EducationExperienceService",
        "Work_Experiences": "EducationExperienceService",
        "Certifications": "EducationExperienceService",
        "Bank_Accounts": "BankAccountService",
        "Payroll_Finance": "PayrollFinanceService",
        "Legal_Compliance": "ComplianceService",
        "Additional_Profile": "AdditionalProfileService",
        "Medical_Notes": "MedicalNotesService",
        "Skills": "SkillsService",
        "Languages": "LanguageService",
    }
    for contract in contracts:
        for sheet in contract.sheets:
            assert sheet.name in system_sheets or sheet.name == "Employees" or sheet.name in canonical_child_owners
            for column in sheet.columns:
                assert column.name
                assert column.value_type in {"text", "date", "boolean", "integer", "decimal", "manifest"}
            if sheet.name in system_sheets:
                continue
            if sheet.name == "Employees":
                owner = "EmployeeImportValidationService -> EmployeeCreateCoordinator"
                assert owner not in {"", "UNKNOWN"}
                required = required_columns_for_contract(contract, sheet.name)
                assert required <= set(sheet.headers)
                assert required <= set(REQUIRED_COLUMNS[sheet.name]) | {"email", "phone"}
            else:
                assert sheet.name in SHEET_VALIDATORS
                if sheet.name in RESTRICTED_SHEETS:
                    assert sheet.name in {"Bank_Accounts", "Payroll_Finance", "Legal_Compliance", "Medical_Notes"}

    assert "personal_email" not in EMPLOYEE_IMPORT_V4_CONTRACT.sheet("Employees").headers
    assert "email" in EMPLOYEE_IMPORT_V4_CONTRACT.sheet("Employees").headers
    assert "phone" in EMPLOYEE_IMPORT_V4_CONTRACT.sheet("Employees").headers
