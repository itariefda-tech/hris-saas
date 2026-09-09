from __future__ import annotations

from io import BytesIO
import re
import time
import tracemalloc
import zipfile

from openpyxl import load_workbook

from services.employee import (
    EMPLOYEE_IMPORT_V4_CONTRACT,
    EmployeeImportTemplateGenerator,
    EmployeeImportValidationService,
    parse_employee_import_xlsx,
)
from services.employee.import_parser import XLSX_CONTENT_TYPE
from services.employee.import_template import (
    DATA_ROW_END,
    IDENTIFIER_TEXT_FIELDS,
    employee_import_contract_hash,
)
from tests.test_employee_import_phase3_template_generator import (
    ACTOR,
    MANIFEST_SECRET,
    NOW,
    TENANT_ID,
    _result,
    template_conn,
)


V4_CONTRACT_HASH = "ed01503ec81e1ff95bbfbbe11fb510e394e8f1498ed6d9e2058dc6827df17cd9"


def _append_by_header(worksheet, values):
    worksheet.append([values.get(cell.value) for cell in worksheet[1]])


def _worksheet_xml(payload: bytes, sheet_index: int) -> str:
    with zipfile.ZipFile(BytesIO(payload), "r") as archive:
        return archive.read(f"xl/worksheets/sheet{sheet_index}.xml").decode("utf-8")


def _manifest_values(workbook):
    return {
        row[0].value: row[1].value
        for row in workbook["__Manifest"].iter_rows(min_row=2, max_col=2)
        if row[0].value
    }


def test_phase14_fresh_v4_is_bounded_visible_and_contract_stable(template_conn):
    tracemalloc.start()
    started_at = time.perf_counter()
    try:
        result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
        duration = time.perf_counter() - started_at
        _current, peak_memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert result.contract_hash == V4_CONTRACT_HASH
    assert employee_import_contract_hash(EMPLOYEE_IMPORT_V4_CONTRACT) == V4_CONTRACT_HASH
    assert len(result.payload) < 1_000_000
    assert duration < 10
    assert peak_memory < 32 * 1024 * 1024

    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        assert tuple(workbook.sheetnames) == EMPLOYEE_IMPORT_V4_CONTRACT.sheet_names
        instructions = {
            str(row[0].value): str(row[1].value)
            for row in workbook["Instructions"].iter_rows(min_row=2)
        }
        assert instructions["Template"] == "Employee Import Template v4; contract employee_import_v4."
        assert "email dan phone" in instructions["Perubahan v4"]
        assert workbook["Instructions"].protection.sheet is True
        assert workbook["References"].protection.sheet is True
        assert workbook["__Manifest"].protection.sheet is True
        assert workbook["__Manifest"].sheet_state == "veryHidden"

        for sheet_index, sheet_contract in enumerate(EMPLOYEE_IMPORT_V4_CONTRACT.sheets, 1):
            worksheet = workbook[sheet_contract.name]
            assert worksheet.freeze_panes == "A2"
            assert worksheet.sheet_view.zoomScale == 90
            if sheet_contract.category not in {"employee", "child"}:
                continue
            assert worksheet.max_row == 2
            assert worksheet.max_column == len(sheet_contract.columns)
            assert worksheet.calculate_dimension().endswith("2")
            assert worksheet.auto_filter.ref.endswith(str(DATA_ROW_END))
            assert worksheet.protection.sheet is False
            assert worksheet["A1"].comment is not None
            assert "Label:" in worksheet["A1"].comment.text
            assert "Format:" in worksheet["A1"].comment.text
            assert "Perbaikan:" in worksheet["A1"].comment.text

            xml = _worksheet_xml(result.payload, sheet_index)
            assert "<sheetProtection" not in xml
            assert f'<row r="{DATA_ROW_END}"' not in xml
            assert not re.search(rf'<c r="[A-Z]+{DATA_ROW_END}"', xml)
            dimension = re.search(r'<dimension ref="([^"]+)"', xml)
            assert dimension is not None and dimension.group(1).endswith("2")

        employees = workbook["Employees"]
        custom_rules = [rule for rule in employees.data_validations.dataValidation if rule.type == "custom"]
        assert len(custom_rules) >= 4
        assert all("COUNTA(" in str(rule.formula1) for rule in custom_rules)
        assert all(rule.allow_blank is True and rule.errorStyle == "stop" for rule in custom_rules)
        assert all(cell.data_type != "f" for worksheet in workbook.worksheets for row in worksheet for cell in row)

        for sheet_contract in EMPLOYEE_IMPORT_V4_CONTRACT.sheets:
            if sheet_contract.category not in {"employee", "child"}:
                continue
            worksheet = workbook[sheet_contract.name]
            for column_index, column in enumerate(sheet_contract.columns, 1):
                if column.name in IDENTIFIER_TEXT_FIELDS:
                    letter = worksheet.cell(1, column_index).column_letter
                    assert worksheet.column_dimensions[letter].number_format == "@"
                    assert "angka 0 di depan" in worksheet.cell(1, column_index).comment.text
    finally:
        workbook.close()

    with zipfile.ZipFile(BytesIO(result.payload), "r") as archive:
        names = tuple(info.filename.casefold() for info in archive.infolist())
        assert len(names) <= 256
        assert not any(
            token in name
            for name in names
            for token in ("vbaproject", "/activex/", "/embeddings/", "externallinks")
        )


def test_phase14_blank_v4_round_trips_without_business_rows(template_conn):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    parsed = parse_employee_import_xlsx(
        result.payload,
        filename=result.filename,
        content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET,
        expected_tenant_id=TENANT_ID,
        now=NOW,
    )
    assert parsed.manifest.template_version == "4"
    assert parsed.manifest.schema_contract_version == "employee_import_v4"
    assert all(
        not sheet.rows
        for sheet in parsed.sheets
        if sheet.name not in {"Instructions", "References"}
    )


def test_phase14_32_employee_roundtrip_preserves_text_identity_and_validates_ready(
    template_conn, tmp_path,
):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        for index in range(1, 33):
            number = f"00014{index:03d}"
            _append_by_header(workbook["Employees"], {
                "employee_number": number,
                "full_name": f"Synthetic Phase Fourteen {index:02d}",
                "email": f"phase14-{index:02d}@example.test",
                "phone": f"08121400{index:04d}",
                "gender": "male" if index % 2 else "female",
                "marital_status": "single",
                "employment_type": "permanent",
                "join_date": "2026-08-24",
                "example_only": "no",
            })
            _append_by_header(workbook["Addresses"], {
                "employee_number": number,
                "address_type": "registered",
                "address_line": f"Synthetic Address {index:02d}",
                "postal_code": f"0{1000 + index}",
                "is_primary": "yes",
                "is_same_as_registered": "no",
                "example_only": "no",
            })
        payload = BytesIO()
        workbook.save(payload)
    finally:
        workbook.close()

    parsed = parse_employee_import_xlsx(
        payload.getvalue(), filename=result.filename, content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET, expected_tenant_id=TENANT_ID, now=NOW,
    )
    assert len(parsed.sheet("Employees").rows) == 32
    assert len(parsed.sheet("Addresses").rows) == 32
    assert parsed.sheet("Employees").rows[0].to_dict()["employee_number"] == "00014001"
    assert parsed.sheet("Employees").rows[0].to_dict()["primary_phone"].startswith("0")
    assert parsed.sheet("Addresses").rows[0].to_dict()["postal_code"].startswith("0")

    template_conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_employments (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL,
            supervisor_employee_id INTEGER,
            manager_employee_id INTEGER
        )
        """
    )
    validation_service = EmployeeImportValidationService(
        template_conn,
        storage_root=tmp_path / "phase14-private",
        manifest_secret=MANIFEST_SECRET,
        clock=lambda: NOW,
    )
    before = template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    batch = validation_service.upload_and_validate(
        ACTOR, tenant_id=TENANT_ID, filename=result.filename,
        content_type=XLSX_CONTENT_TYPE, payload=payload.getvalue(),
    )
    after = template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    assert batch["status"] == "READY"
    assert batch["employee_count"] == 32
    assert batch["child_count"] == 32
    assert batch["error_count"] == 0
    assert before == after


def test_phase14_synthetic_examples_are_domain_valid_when_marker_is_disabled(
    template_conn, tmp_path,
):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        for sheet_contract in EMPLOYEE_IMPORT_V4_CONTRACT.sheets:
            if sheet_contract.category not in {"employee", "child"}:
                continue
            marker_column = sheet_contract.headers.index("example_only") + 1
            workbook[sheet_contract.name].cell(2, marker_column).value = "no"
        output = BytesIO()
        workbook.save(output)
    finally:
        workbook.close()

    template_conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_employments (
            id INTEGER PRIMARY KEY,
            employee_id INTEGER NOT NULL,
            supervisor_employee_id INTEGER,
            manager_employee_id INTEGER
        )
        """
    )
    actor = {
        **ACTOR,
        "permissions": {
            "manage_employees_add": True,
            "employee.sensitive.view": True,
        },
    }
    service = EmployeeImportValidationService(
        template_conn,
        storage_root=tmp_path / "phase14-example-private",
        manifest_secret=MANIFEST_SECRET,
        clock=lambda: NOW,
    )
    batch = service.upload_and_validate(
        actor, tenant_id=TENANT_ID, filename=result.filename,
        content_type=XLSX_CONTENT_TYPE, payload=output.getvalue(),
    )
    assert batch["status"] == "READY"
    assert batch["employee_count"] == 1
    assert batch["child_count"] == 14
    assert batch["error_count"] == 0
    assert batch["warning_count"] == 0


def test_phase14_manifest_semantics_survive_visual_roundtrip(template_conn):
    result = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    original = load_workbook(BytesIO(result.payload), data_only=False, keep_links=False)
    try:
        headers_before = {
            sheet.name: tuple(cell.value for cell in original[sheet.name][1])
            for sheet in EMPLOYEE_IMPORT_V4_CONTRACT.sheets
        }
        manifest_before = _manifest_values(original)
        output = BytesIO()
        original.save(output)
    finally:
        original.close()

    reopened = load_workbook(BytesIO(output.getvalue()), data_only=False, keep_links=False)
    try:
        assert {
            sheet.name: tuple(cell.value for cell in reopened[sheet.name][1])
            for sheet in EMPLOYEE_IMPORT_V4_CONTRACT.sheets
        } == headers_before
        assert _manifest_values(reopened) == manifest_before
    finally:
        reopened.close()

    parsed = parse_employee_import_xlsx(
        output.getvalue(), filename=result.filename, content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET, expected_tenant_id=TENANT_ID, now=NOW,
    )
    assert parsed.manifest.signature == manifest_before["signature"]
