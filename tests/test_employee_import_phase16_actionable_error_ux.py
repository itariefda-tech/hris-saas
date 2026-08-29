from __future__ import annotations

from io import BytesIO
from pathlib import Path
import sqlite3

from openpyxl import load_workbook

from services.employee import EmployeeImportValidationService
from services.employee.import_parser import XLSX_CONTENT_TYPE
from services.employee.import_validation import ImportIssue, _recommended_action_for_issue
from tests.test_employee_import_phase12_forensic_audit import _valid_v4_payload
from tests.test_employee_import_phase15_parser_resilience import _with_employee_row
from tests.test_employee_import_phase3_template_generator import (
    ACTOR, MANIFEST_SECRET, NOW, TENANT_ID, template_conn,
)


def test_phase16_actionable_issue_contract_reports_and_acknowledgement_are_safe(template_conn, tmp_path):
    filename, baseline = _valid_v4_payload(template_conn)
    warning_only = _with_employee_row(
        baseline,
        b'<row r="3002"><c r="A3002" s="1" t="n"></c></row>',
        dimension=b"A1:Z3002",
    )
    template_conn.execute(
        """CREATE TABLE IF NOT EXISTS employee_employments (
               id INTEGER PRIMARY KEY, employee_id INTEGER NOT NULL,
               supervisor_employee_id INTEGER, manager_employee_id INTEGER
           )"""
    )
    service = EmployeeImportValidationService(
        template_conn,
        storage_root=tmp_path / "phase16-private",
        manifest_secret=MANIFEST_SECRET,
        clock=lambda: NOW,
        review_buffer_enabled=True,
    )
    employee_before = template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
    batch = service.upload_and_validate(
        ACTOR, tenant_id=TENANT_ID, filename=filename,
        content_type=XLSX_CONTENT_TYPE, payload=warning_only,
    )
    template_conn.execute(
        """INSERT INTO employee_import_issues
           (tenant_id,batch_id,severity,code,sheet_name,row_number,column_name,safe_message,recommended_action,created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (TENANT_ID, batch["batch_id"], "warning", "SYNTHETIC_SAFE_REPORT",
         "Employees", 3, "employee_number", "=never-evaluate", "Perbaiki data uji.", NOW.isoformat()),
    )
    template_conn.execute(
        "UPDATE employee_import_batches SET issue_count=issue_count+1,warning_count=warning_count+1 WHERE batch_id=?",
        (batch["batch_id"],),
    )
    template_conn.commit()

    filtered = service.list_issues(
        ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"],
        severity="warning", sheet="Employees", code="SYNTHETIC_SAFE_REPORT",
    )
    detail_before = service.get_batch(ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"])
    acknowledged = service.acknowledge_warnings(ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"])
    xlsx = service.error_workbook(
        ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"], code="SYNTHETIC_SAFE_REPORT",
    )
    csv = service.error_csv(
        ACTOR, tenant_id=TENANT_ID, batch_id=batch["batch_id"], code="SYNTHETIC_SAFE_REPORT",
    )
    workbook = load_workbook(BytesIO(xlsx), data_only=False)
    try:
        values = list(workbook["Validation_Issues"].values)
    finally:
        workbook.close()

    assert detail_before["template_version"] == "4"
    assert detail_before["employee_count"] == 1
    assert detail_before["child_count"] == 1
    assert detail_before["reference_status"].startswith("Sesuai")
    assert detail_before["warnings_acknowledged"] is False
    assert len(filtered["items"]) == filtered["total"] == 1
    assert filtered["items"][0]["field_label"] == "NIP / Employee Number"
    assert filtered["items"][0]["recommended_action"] == "Perbaiki data uji."
    assert acknowledged["warnings_acknowledged"] is True
    assert acknowledged["warnings_acknowledged_at"]
    assert values[0] == ("severity", "code", "sheet", "row", "column", "field_label", "message", "recommended_action")
    assert values[1][5] == "NIP / Employee Number"
    assert values[1][6] == "'=never-evaluate"
    assert csv.startswith(b"\xef\xbb\xbfseverity,code,sheet,row,column,field_label,message,recommended_action\n")
    assert b"'=never-evaluate" in csv
    assert b"secret" not in csv.lower()
    assert template_conn.execute("SELECT COUNT(*) FROM employees").fetchone()[0] == employee_before


def test_phase16_workspace_declares_safe_repair_controls_and_reload_state_contract():
    template = Path("templates/dashboard/partials/employee_import_workspace.html").read_text()
    script = Path("static/js/employee_import_phase10.js").read_text()

    for token in (
        "Error wajib diperbaiki", "Warning dapat ditinjau", "Normalisasi teknis aman",
        "data-import-issue-sheet", "data-import-issue-code", "data-import-error-csv",
        "data-import-warning-ack", "data-import-download-fresh", "Langkah perbaikan",
    ):
        assert token in template
    for token in (
        "recommended_action", "field_label", "template_refresh_recommended",
        "warnings/acknowledgement", "pendingSelectionIds", "url.searchParams.set('selected'",
        "operator_warning_count", "operator_issue_count", "normalization_summary",
    ):
        assert token in script
    assert "data-import-normalization-notice" in template


def test_phase16_existing_employee_guidance_keeps_create_only_contract_clear_and_safe():
    action = _recommended_action_for_issue(ImportIssue("EMPLOYEE_ALREADY_EXISTS", "safe"))

    assert "tenant aktif" in action
    assert "create-only" in action
    assert "workflow update terpisah" in action
    assert "nomor aktual" not in action.casefold()


def test_phase16_acknowledgement_migration_is_additive_on_disposable_sqlite():
    connection = sqlite3.connect(":memory:")
    try:
        connection.executescript(Path("migrations/20260814_employee_import_phase4.sql").read_text())
        connection.executescript(Path("migrations/20260816_employee_import_phase10.sql").read_text())
        connection.executescript(Path("migrations/20260824_employee_import_phase15.sql").read_text())
        connection.executescript(Path("migrations/20260824_employee_import_phase16.sql").read_text())
        columns = {row[1] for row in connection.execute("PRAGMA table_info(employee_import_batches)")}
    finally:
        connection.close()
    assert {"warnings_acknowledged_at", "warnings_acknowledged_by_user_id"} <= columns
