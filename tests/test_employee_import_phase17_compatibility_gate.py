from __future__ import annotations

from io import BytesIO
import re
import time
import tracemalloc

import pytest
from openpyxl import load_workbook

from services.employee import (
    EMPLOYEE_IMPORT_V1_CONTRACT,
    EMPLOYEE_IMPORT_V2_CONTRACT,
    EMPLOYEE_IMPORT_V3_CONTRACT,
    EMPLOYEE_IMPORT_V4_CONTRACT,
    EmployeeImportValidationService,
    parse_employee_import_xlsx,
)
from services.employee.import_parser import XLSX_CONTENT_TYPE
from tests.test_employee_import_phase3_template_generator import (
    ACTOR, MANIFEST_SECRET, NOW, TENANT_ID, _result, template_conn,
)
from tests.test_employee_import_phase12_forensic_audit import (
    _rewrite_worksheet_xml, _valid_v4_payload,
)


CONTRACTS = (
    EMPLOYEE_IMPORT_V1_CONTRACT,
    EMPLOYEE_IMPORT_V2_CONTRACT,
    EMPLOYEE_IMPORT_V3_CONTRACT,
    EMPLOYEE_IMPORT_V4_CONTRACT,
)


def _manifest(workbook):
    return {
        row[0].value: row[1].value
        for row in workbook["__Manifest"].iter_rows(min_row=2, max_col=2)
        if row[0].value
    }


@pytest.mark.parametrize("contract", CONTRACTS, ids=lambda item: f"v{item.template_version}")
def test_phase17_generator_v1_to_v4_openpyxl_roundtrip_preserves_contract_semantics(template_conn, contract):
    generated = _result(template_conn, contract=contract)
    original = load_workbook(BytesIO(generated.payload), data_only=False, keep_links=False)
    try:
        headers = {
            sheet.name: tuple(cell.value for cell in original[sheet.name][1])
            for sheet in contract.sheets
        }
        manifest = _manifest(original)
        protections = {
            sheet.name: (original[sheet.name].protection.sheet, original[sheet.name].sheet_state)
            for sheet in contract.sheets
        }
        validation_counts = {
            sheet.name: len(original[sheet.name].data_validations.dataValidation)
            for sheet in contract.sheets
            if sheet.category in {"employee", "child"}
        }
        output = BytesIO()
        original.save(output)
    finally:
        original.close()

    reopened = load_workbook(BytesIO(output.getvalue()), data_only=False, keep_links=False)
    try:
        assert {sheet.name: tuple(cell.value for cell in reopened[sheet.name][1]) for sheet in contract.sheets} == headers
        assert _manifest(reopened) == manifest
        assert {sheet.name: (reopened[sheet.name].protection.sheet, reopened[sheet.name].sheet_state) for sheet in contract.sheets} == protections
        assert {sheet.name: len(reopened[sheet.name].data_validations.dataValidation) for sheet in contract.sheets if sheet.category in {"employee", "child"}} == validation_counts
    finally:
        reopened.close()

    parsed = parse_employee_import_xlsx(
        output.getvalue(), filename=generated.filename, content_type=XLSX_CONTENT_TYPE,
        secret=MANIFEST_SECRET, expected_tenant_id=TENANT_ID, now=NOW,
    )
    assert parsed.manifest.template_version == contract.template_version
    assert parsed.manifest.schema_contract_version == contract.schema_contract_version
    assert tuple(sheet.name for sheet in parsed.sheets) == tuple(
        name for name in contract.sheet_names if name != "__Manifest"
    )


def _append_by_header(worksheet, values):
    worksheet.append([values.get(cell.value) for cell in worksheet[1]])


def test_phase17_32_employee_all_child_sheet_fixture_is_exact_ready_and_bounded(template_conn, tmp_path):
    generated = _result(template_conn, contract=EMPLOYEE_IMPORT_V4_CONTRACT)
    workbook = load_workbook(BytesIO(generated.payload), data_only=False, keep_links=False)
    try:
        for index in range(1, 33):
            number = f"PH17-{index:04d}"
            _append_by_header(workbook["Employees"], {
                "employee_number": number,
                "full_name": f"Synthetic Phase Seventeen {index:02d}",
                "email": f"phase17-{index:02d}@example.test",
                "phone": f"081217{index:04d}",
                "gender": "female" if index % 2 else "male",
                "marital_status": "single",
                "employment_type": "permanent",
                "join_date": "2026-08-24",
                "example_only": "no",
            })
            for sheet_contract in EMPLOYEE_IMPORT_V4_CONTRACT.sheets:
                if sheet_contract.category != "child":
                    continue
                source = {cell.value: workbook[sheet_contract.name].cell(2, position + 1).value for position, cell in enumerate(workbook[sheet_contract.name][1])}
                source.update({"employee_number": number, "example_only": "no"})
                _append_by_header(workbook[sheet_contract.name], source)
        output = BytesIO()
        workbook.save(output)
    finally:
        workbook.close()

    payload = output.getvalue()
    tracemalloc.start(); started = time.monotonic()
    try:
        parsed = parse_employee_import_xlsx(
            payload, filename=generated.filename, content_type=XLSX_CONTENT_TYPE,
            secret=MANIFEST_SECRET, expected_tenant_id=TENANT_ID, now=NOW,
        )
        _current, peak_memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert len(parsed.sheet("Employees").rows) == 32
    expected_children = 32 * len([sheet for sheet in EMPLOYEE_IMPORT_V4_CONTRACT.sheets if sheet.category == "child"])
    assert sum(len(sheet.rows) for sheet in parsed.sheets if sheet.name not in {"Employees", "Instructions", "References"}) == expected_children
    assert parsed.stats.employee_rows == 32 and parsed.stats.child_rows == expected_children
    assert peak_memory < 128 * 1024 * 1024
    assert time.monotonic() - started < 30

    template_conn.execute(
        """CREATE TABLE IF NOT EXISTS employee_employments (
               id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL,
               supervisor_employee_id INTEGER, manager_employee_id INTEGER
           )"""
    )
    actor = {**ACTOR, "permissions": {"manage_employees_add": True, "employee.sensitive.view": True}}
    service = EmployeeImportValidationService(
        template_conn, storage_root=tmp_path / "phase17-private",
        manifest_secret=MANIFEST_SECRET, clock=lambda: NOW,
    )
    before = template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    batch = service.upload_and_validate(
        actor, tenant_id=TENANT_ID, filename=generated.filename,
        content_type=XLSX_CONTENT_TYPE, payload=payload,
    )
    assert batch["status"] == "READY", service.list_issues(actor, tenant_id=TENANT_ID, batch_id=batch["batch_id"], per_page=100)
    assert batch["employee_count"] == 32 and batch["child_count"] == expected_children
    assert batch["error_count"] == batch["warning_count"] == 0
    assert template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == before


def test_phase17_missing_dimension_with_20k_blank_styled_rows_is_bounded_warning_only(template_conn):
    filename, baseline = _valid_v4_payload(template_conn)
    blank_rows = b"".join(
        f'<row r="{row}"><c r="A{row}" s="1" t="n"></c></row>'.encode()
        for row in range(3002, 8002)
    )

    def transform(name, content):
        content = re.sub(rb'<dimension\s+ref="[^"]+"\s*/>', b"", content, count=1)
        if name in {f"xl/worksheets/sheet{index}.xml" for index in range(2, 6)}:
            return content.replace(b"</sheetData>", blank_rows + b"</sheetData>", 1)
        return content

    noisy = _rewrite_worksheet_xml(baseline, transform)
    tracemalloc.start(); started = time.monotonic()
    try:
        parsed = parse_employee_import_xlsx(
            noisy, filename=filename, content_type=XLSX_CONTENT_TYPE,
            secret=MANIFEST_SECRET, expected_tenant_id=TENANT_ID, now=NOW,
        )
        _current, peak_memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()

    assert len(parsed.sheet("Employees").rows) == 1
    assert len(parsed.sheet("Addresses").rows) == 1
    assert parsed.stats.empty_formatted_rows_ignored == 20_000
    assert parsed.stats.reconstructed_dimension_sheets == len(EMPLOYEE_IMPORT_V4_CONTRACT.sheets)
    assert {warning.code for warning in parsed.warnings} == {
        "WORKSHEET_DIMENSION_RECONSTRUCTED", "EMPTY_FORMATTED_ROWS_IGNORED",
    }
    assert parsed.stats.physical_rows > parsed.stats.effective_rows
    assert peak_memory < 128 * 1024 * 1024
    assert time.monotonic() - started < 30
