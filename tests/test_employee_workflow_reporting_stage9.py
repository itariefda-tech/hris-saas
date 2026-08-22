import csv
import io
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import RehireService
from test_employee_movement_status_rehire_phase6 import _actor, _rehire_payload, rehire_phase6_db
from test_employee_movement_status_rehire_phase7 import _complete_onboarding, _session_user


def test_workflow_analytics_calculates_duration_breach_and_tenant_scope(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(_actor(960), _rehire_payload())
        service.submit_request(_actor(960), draft["id"])
        service.approve_request(_actor(961, approve=True), draft["id"])
        conn.execute(
            """
            UPDATE employee_movement_requests
            SET requested_at = '2026-07-01 00:00:00',
                approval_due_at = '2026-07-01 02:00:00',
                approved_at = '2026-07-01 03:00:00'
            WHERE id = ?
            """,
            (draft["id"],),
        )
        conn.execute(
            """
            INSERT INTO employee_movement_requests (
                tenant_id, employee_id, movement_number, movement_type, request_status,
                effective_date, reason, requested_at, created_at, created_by_user_id
            ) VALUES (2, 9604, 'TENANT-2-HIDDEN', 'PROMOTION', 'PENDING_APPROVAL',
                      '2026-07-01', 'Other tenant', '2026-07-01 00:00:00', CURRENT_TIMESTAMP, 960)
            """
        )
        analytics = presensi._employee_workflow_analytics(
            conn,
            tenant_id=1,
            date_from="2026-07-01",
            date_to="2026-07-31",
        )
        assert analytics["summary"]["total"] == 1
        assert analytics["summary"]["sla_breached"] == 1
        assert analytics["summary"]["sla_breach_rate_percent"] == 100.0
        assert analytics["summary"]["avg_approval_hours"] == 3.0
        assert analytics["approvers"][0]["user_id"] == 961
        assert analytics["trend"][0] == {
            "date": "2026-07-01",
            "requested": 1,
            "decided": 1,
            "applied": 0,
            "breached": 1,
        }
        assert all(row["movement_number"] != "TENANT-2-HIDDEN" for row in analytics["rows"])
    finally:
        conn.close()


def test_workflow_analytics_json_and_csv_export(rehire_phase6_db):
    _complete_onboarding(rehire_phase6_db)
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(_actor(960), _rehire_payload())
        service.submit_request(_actor(960), draft["id"])
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client)
        report = client.get("/dashboard/admin/employees/workflow-analytics?date_from=2026-01-01&date_to=2026-12-31")
        exported = client.get("/dashboard/admin/employees/workflow-analytics/export.csv?date_from=2026-01-01&date_to=2026-12-31")
        page = client.get("/dashboard/admin/approvals?workflow_date_from=2026-01-01&workflow_date_to=2026-12-31")

    assert report.status_code == 200
    report_data = report.get_json()["data"]
    assert report_data["summary"]["total"] == 1
    assert "rows" not in report_data
    assert exported.status_code == 200
    assert "employee-workflow-audit-2026-01-01-2026-12-31.csv" in exported.headers["Content-Disposition"]
    csv_rows = list(csv.reader(io.StringIO(exported.get_data(as_text=True))))
    assert csv_rows[0][0:4] == ["request_id", "movement_number", "movement_type", "employee_number"]
    assert csv_rows[1][1] == draft["movement_number"]
    page_html = page.get_data(as_text=True)
    assert "Workflow Analytics" in page_html
    assert 'class="workflow-analytics-period-form"' in page_html
    assert 'aria-label="Filter periode Workflow Analytics"' in page_html
    assert ">Apply</button>" in page_html
    assert "Terapkan Periode" not in page_html
    assert "Export Audit CSV" in page_html
    assert "Rata-rata Approval" in page_html


def test_stage9_reporting_is_documented_as_read_only_ui():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/admin_approvals.html").read_text(encoding="utf-8")
    dashboard_css = (root / "static/css/dashboard.css").read_text(encoding="utf-8")
    assert 'data-tab="workflow-analytics"' in template
    assert "workflow_analytics.summary" in template
    assert "workflow_analytics.trend" in template
    assert "workflow_analytics.approvers" in template
    assert 'class="workflow-analytics-period-form"' in template
    assert ">Apply</button>" in template
    assert "Terapkan Periode" not in template
    assert ".workflow-analytics-period-form {" in dashboard_css
    assert "grid-template-columns: repeat(2, minmax(180px, 1fr)) max-content max-content;" in dashboard_css
