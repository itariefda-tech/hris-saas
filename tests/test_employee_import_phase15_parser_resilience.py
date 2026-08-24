from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path
import re
import sqlite3

from openpyxl import load_workbook
import pytest

from services.employee import (
    EmployeeImportParserError,
    EmployeeImportValidationService,
    parse_employee_import_xlsx,
)
from services.employee.import_parser import (
    EmployeeImportParserLimits,
    XLSX_CONTENT_TYPE,
)
from services.employee.import_validation import BoundedImportIssueList, ImportIssue
from tests.test_employee_import_phase12_forensic_audit import (
    _parse,
    _rewrite_worksheet_xml,
    _valid_v4_payload,
)
from tests.test_employee_import_phase3_template_generator import (
    ACTOR,
    MANIFEST_SECRET,
    NOW,
    TENANT_ID,
    template_conn,
)


def _without_dimensions(payload: bytes) -> bytes:
    return _rewrite_worksheet_xml(
        payload,
        lambda _name, content: re.sub(
            rb'<dimension\s+ref="[^"]+"\s*/>', b"", content, count=1,
        ),
    )


def _with_employee_row(payload: bytes, row_xml: bytes, *, dimension: bytes) -> bytes:
    def transform(name: str, content: bytes) -> bytes:
        if name != "xl/worksheets/sheet2.xml":
            return content
        content = re.sub(
            rb'<dimension\s+ref="[^"]+"\s*/>',
            b'<dimension ref="' + dimension + b'"/>',
            content,
            count=1,
        )
        return content.replace(b"</sheetData>", row_xml + b"</sheetData>", 1)

    return _rewrite_worksheet_xml(payload, transform)


def test_phase15_safe_formatting_noise_is_warning_only_and_semantic_identical(template_conn):
    filename, baseline = _valid_v4_payload(template_conn)
    parsed_baseline = _parse(filename, baseline)

    missing_dimension = _without_dimensions(baseline)
    parsed_missing = _parse(filename, missing_dimension)
    assert parsed_missing.sheets == parsed_baseline.sheets
    assert parsed_missing.manifest == parsed_baseline.manifest
    assert parsed_missing.preflight.file_sha256 == sha256(missing_dimension).hexdigest()
    assert parsed_missing.stats.reconstructed_dimension_sheets == 18
    assert parsed_missing.stats.safe_normalization_count == 18
    assert {warning.code for warning in parsed_missing.warnings} == {
        "WORKSHEET_DIMENSION_RECONSTRUCTED"
    }

    blank_row = b'<row r="3002"><c r="A3002" s="1" t="n"></c></row>'
    blank_styled = _with_employee_row(
        baseline, blank_row, dimension=b"A1:Z3002",
    )
    parsed_blank = _parse(filename, blank_styled)
    assert parsed_blank.sheets == parsed_baseline.sheets
    assert parsed_blank.manifest == parsed_baseline.manifest
    assert parsed_blank.stats.empty_formatted_rows_ignored == 1
    assert parsed_blank.stats.physical_rows == parsed_baseline.stats.physical_rows + 1
    assert parsed_blank.stats.effective_rows == parsed_baseline.stats.effective_rows
    assert [warning.code for warning in parsed_blank.warnings] == [
        "EMPTY_FORMATTED_ROWS_IGNORED"
    ]


def test_phase15_validation_persists_safe_telemetry_and_never_rewrites_source(
    template_conn, tmp_path,
):
    filename, baseline = _valid_v4_payload(template_conn)
    blank_styled = _with_employee_row(
        baseline,
        b'<row r="3002"><c r="A3002" s="1" t="n"></c></row>',
        dimension=b"A1:Z3002",
    )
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
    service = EmployeeImportValidationService(
        template_conn,
        storage_root=tmp_path / "phase15-private",
        manifest_secret=MANIFEST_SECRET,
        clock=lambda: NOW,
    )
    employees_before = template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]

    batch = service.upload_and_validate(
        ACTOR,
        tenant_id=TENANT_ID,
        filename=filename,
        content_type=XLSX_CONTENT_TYPE,
        payload=blank_styled,
    )
    persisted = template_conn.execute(
        """SELECT storage_key,parser_duration_ms,parser_physical_rows,parser_physical_cells,
                  parser_effective_rows,parser_effective_cells,parser_employee_rows,
                  parser_child_rows,parser_normalization_count,parser_rejection_class
             FROM employee_import_batches WHERE batch_id=?""",
        (batch["batch_id"],),
    ).fetchone()
    operator_issues = service.list_issues(
        ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"], per_page=100,
    )
    issues = service.list_issues(
        ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"], per_page=100,
        include_normalizations=True,
    )["items"]
    staged = service._storage_path(persisted["storage_key"])

    assert batch["status"] == "READY"
    assert batch["error_count"] == 0
    assert batch["warning_count"] == 1
    assert batch["operator_warning_count"] == 0
    assert batch["operator_issue_count"] == 0
    assert batch["normalization_summary"] == {
        "count": 1,
        "sheet_count": 1,
        "codes": ["EMPTY_FORMATTED_ROWS_IGNORED"],
        "accepted": True,
        "message": "1 normalisasi teknis aman diterapkan pada 1 sheet; nilai data bisnis tidak diubah dan file tetap dapat diproses.",
    }
    assert operator_issues["items"] == []
    assert operator_issues["total"] == 0
    assert issues[0]["code"] == "EMPTY_FORMATTED_ROWS_IGNORED"
    assert issues[0]["severity"] == "warning"
    assert issues[0]["sheet"] == "Employees"
    assert issues[0]["row"] == 1
    assert issues[0]["column"] == "structure"
    assert "physical rows" in issues[0]["message"]
    assert "effective rows" in issues[0]["message"]
    assert issues[0]["recommended_action"]
    report = load_workbook(BytesIO(service.error_workbook(
        ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"],
    )), read_only=True)
    try:
        assert list(report["Validation_Issues"].values) == [
            ("severity", "code", "sheet", "row", "column", "field_label", "message", "recommended_action")
        ]
    finally:
        report.close()
    assert persisted["parser_duration_ms"] >= 0
    assert persisted["parser_physical_rows"] > persisted["parser_effective_rows"]
    assert persisted["parser_physical_cells"] > persisted["parser_effective_cells"]
    assert persisted["parser_employee_rows"] == 1
    assert persisted["parser_child_rows"] == 1
    assert persisted["parser_normalization_count"] == 1
    assert persisted["parser_rejection_class"] == "accepted"
    assert staged.read_bytes() == blank_styled
    assert template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == employees_before


def test_phase15_nonempty_sparse_and_outside_contract_cells_remain_blocked(template_conn):
    filename, baseline = _valid_v4_payload(template_conn)

    sparse = _with_employee_row(
        baseline,
        b'<row r="3002"><c r="A3002" t="inlineStr"><is><t>OUTSIDE-ROW</t></is></c></row>',
        dimension=b"A1:Z3002",
    )
    with pytest.raises(EmployeeImportParserError) as sparse_error:
        _parse(filename, sparse)
    assert sparse_error.value.code == "XLSX_RESOURCE_LIMIT_EXCEEDED"
    assert sparse_error.value.details["limit"] == "effective_row_index"
    assert sparse_error.value.rejection_class == "resource"
    assert sparse_error.value.recommended_action

    def add_outside_contract(name: str, content: bytes) -> bytes:
        if name != "xl/worksheets/sheet2.xml":
            return content
        content = re.sub(
            rb'<dimension\s+ref="[^"]+"\s*/>',
            b'<dimension ref="A1:AA3"/>',
            content,
            count=1,
        )
        return re.sub(
            rb'(<row r="3"[^>]*>.*?)(</row>)',
            rb'\1<c r="AA3" t="inlineStr"><is><t>OUTSIDE-COLUMN</t></is></c>\2',
            content,
            count=1,
        )

    outside_contract = _rewrite_worksheet_xml(baseline, add_outside_contract)
    with pytest.raises(EmployeeImportParserError) as outside_error:
        _parse(filename, outside_contract)
    assert outside_error.value.code == "CELL_OUTSIDE_CONTRACT"
    assert outside_error.value.details == {
        "sheet": "Employees", "row": 3, "column": "AA",
    }
    assert outside_error.value.rejection_class == "workbook_structure"


def test_phase15_structural_limits_and_formula_security_remain_fail_closed(template_conn):
    filename, baseline = _valid_v4_payload(template_conn)
    excessive_blank_index = _with_employee_row(
        baseline,
        b'<row r="10001"><c r="A10001" s="1" t="n"></c></row>',
        dimension=b"A1:Z10001",
    )
    with pytest.raises(EmployeeImportParserError) as structural_error:
        _parse(filename, excessive_blank_index)
    assert structural_error.value.code == "XLSX_RESOURCE_LIMIT_EXCEEDED"
    assert structural_error.value.details["limit"] == "structural_row_index"

    def mismatch_row_reference(name: str, content: bytes) -> bytes:
        if name != "xl/worksheets/sheet2.xml":
            return content
        return content.replace(b'<row r="3">', b'<row r="4">', 1)

    mismatched = _rewrite_worksheet_xml(baseline, mismatch_row_reference)
    with pytest.raises(EmployeeImportParserError) as mismatch_error:
        _parse(filename, mismatched)
    assert mismatch_error.value.code == "WORKSHEET_STRUCTURE_INVALID"
    assert mismatch_error.value.details["unsafe_component"] == "cell_row_mismatch"

    with pytest.raises(EmployeeImportParserError) as node_error:
        parse_employee_import_xlsx(
            baseline,
            filename=filename,
            content_type=XLSX_CONTENT_TYPE,
            secret=MANIFEST_SECRET,
            expected_tenant_id=TENANT_ID,
            now=NOW,
            limits=EmployeeImportParserLimits(max_structural_rows_per_sheet=2),
        )
    assert node_error.value.code == "XLSX_RESOURCE_LIMIT_EXCEEDED"
    assert node_error.value.details["limit"] == "structural_rows_per_sheet"

    workbook = load_workbook(BytesIO(baseline), data_only=False, keep_links=False)
    try:
        workbook["Employees"]["B3"] = '=HYPERLINK("https://invalid.test","unsafe")'
        target = BytesIO()
        workbook.save(target)
    finally:
        workbook.close()
    with pytest.raises(EmployeeImportParserError) as formula_error:
        _parse(filename, target.getvalue())
    error_payload = formula_error.value.to_dict()
    assert error_payload["code"] == "FORMULA_NOT_ALLOWED"
    assert error_payload["rejection_class"] == "security"
    assert error_payload["recommended_action"]
    assert set(error_payload) >= {"ok", "code", "message", "details"}


def test_phase15_parser_rejection_taxonomy_is_persisted_without_employee_mutation(
    template_conn, tmp_path,
):
    filename, baseline = _valid_v4_payload(template_conn)
    workbook = load_workbook(BytesIO(baseline), data_only=False, keep_links=False)
    try:
        workbook["Employees"]["B3"] = "=1+1"
        target = BytesIO()
        workbook.save(target)
    finally:
        workbook.close()
    template_conn.execute(
        """CREATE TABLE IF NOT EXISTS employee_employments (
               id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL,
               supervisor_employee_id INTEGER, manager_employee_id INTEGER
           )"""
    )
    service = EmployeeImportValidationService(
        template_conn,
        storage_root=tmp_path / "phase15-rejected-private",
        manifest_secret=MANIFEST_SECRET,
        clock=lambda: NOW,
    )
    before = template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    result = service.upload_and_validate(
        ACTOR,
        tenant_id=TENANT_ID,
        filename=filename,
        content_type=XLSX_CONTENT_TYPE,
        payload=target.getvalue(),
    )
    row = template_conn.execute(
        "SELECT parser_rejection_class FROM employee_import_batches WHERE batch_id=?",
        (result["batch_id"],),
    ).fetchone()
    issue = service.list_issues(
        ACTOR, tenant_id=TENANT_ID, batch_id=result["batch_id"], per_page=10,
    )["items"][0]

    assert result["status"] == "INVALID"
    assert row["parser_rejection_class"] == "security"
    assert issue["code"] == "FORMULA_NOT_ALLOWED"
    assert issue["recommended_action"]
    assert template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == before


def test_phase15_issue_collection_is_bounded_and_keeps_repair_action():
    issues = BoundedImportIssueList(maximum=4)
    for index in range(10):
        issues.append(ImportIssue(
            f"SYNTHETIC_{index}", "Safe synthetic issue.",
            sheet="Employees", row=index + 2, column="employee_number",
        ))
    finalized = issues.finalize()

    assert len(finalized) == 4
    assert finalized[-1].code == "ISSUE_COLLECTION_LIMIT_REACHED"
    assert finalized[-1].recommended_action
    assert issues.truncated_count == 7


def test_phase15_additive_migration_rehearses_on_disposable_sqlite():
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(
            Path("migrations/20260814_employee_import_phase4.sql").read_text()
        )
        connection.executescript(
            Path("migrations/20260816_employee_import_phase10.sql").read_text()
        )
        connection.executescript(
            Path("migrations/20260824_employee_import_phase15.sql").read_text()
        )
        batch_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(employee_import_batches)")
        }
        issue_columns = {
            row[1] for row in connection.execute("PRAGMA table_info(employee_import_issues)")
        }
    finally:
        connection.close()

    assert {
        "parser_duration_ms",
        "parser_physical_rows",
        "parser_physical_cells",
        "parser_effective_rows",
        "parser_effective_cells",
        "parser_employee_rows",
        "parser_child_rows",
        "parser_normalization_count",
        "parser_rejection_class",
    } <= batch_columns
    assert "recommended_action" in issue_columns
