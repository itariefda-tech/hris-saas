import json
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import RehireService
from test_employee_movement_status_rehire_phase6 import _actor, _rehire_payload, rehire_phase6_db
from test_employee_movement_status_rehire_phase7 import _complete_onboarding, _session_user


def _indexes(conn, table):
    return {row[1] for row in conn.execute(f"PRAGMA index_list({table})").fetchall()}


def test_stage10_schema_indices_and_dedicated_export_permission(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    try:
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        assert {
            "idx_employee_workflow_reporting_tenant_requested",
            "idx_employee_workflow_sla_pending",
            "idx_employee_workflow_approver_decision",
        } <= _indexes(conn, "employee_movement_requests")
        assert presensi._table_exists(conn, "employee_workflow_job_runs")
        assert "employee_workflow.export" in presensi.ROLE_PERMISSION_KEYS
        assert presensi.ROLE_PERMISSION_LABELS["employee_workflow.export"] == "Movement/Rehire: Export Audit"
    finally:
        conn.close()


def test_paginated_audit_is_tenant_scoped_and_capped(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(_actor(960), _rehire_payload())
        service.submit_request(_actor(960), draft["id"])
        page = presensi._employee_workflow_audit_page(
            conn,
            tenant_id=1,
            date_from="2026-01-01",
            date_to="2026-12-31",
            page=1,
            limit=999,
        )
        assert page["pagination"]["limit"] == 200
        assert page["pagination"]["total"] == 1
        assert page["items"][0]["id"] == draft["id"]
    finally:
        conn.close()


def test_retention_deletes_only_expired_technical_data(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(_actor(960), _rehire_payload())
        conn.execute(
            "INSERT INTO employee_workflow_idempotency (tenant_id,user_id,action_scope,idempotency_key,response_json,created_at) VALUES (1,960,'x','old-key','{}','2020-01-01')"
        )
        conn.execute(
            "INSERT INTO notifications (user_id,title,message,notification_type,type,is_read,created_at,read_at) VALUES (960,'Movement old','old','info','info',1,'2020-01-01','2020-01-02')"
        )
        conn.execute(
            "INSERT INTO employee_workflow_job_runs (job_name,status,started_at,completed_at) VALUES ('approval_sla','SUCCESS','2020-01-01','2020-01-01')"
        )
        result = presensi._employee_workflow_retention_cleanup(conn)
        assert result == {"idempotency_deleted": 1, "read_notifications_deleted": 1, "job_runs_deleted": 1}
        assert conn.execute("SELECT COUNT(*) FROM employee_movement_requests WHERE id = ?", (draft["id"],)).fetchone()[0] == 1
    finally:
        conn.close()


def test_sla_job_run_is_observable_and_health_reports_latest_run(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        result = presensi._run_employee_workflow_sla_job(conn)
        health = presensi._employee_workflow_job_health(conn, tenant_id=1)
        assert result["status"] == "SUCCESS"
        assert result["job_run_id"]
        assert health["status"] == "HEALTHY"
        assert health["latest_run"]["id"] == result["job_run_id"]
        assert health["latest_run"]["status"] == "SUCCESS"
    finally:
        conn.close()


def test_export_requires_specific_permission_and_writes_audit_log(rehire_phase6_db):
    _complete_onboarding(rehire_phase6_db)
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        service.create_draft(_actor(960), _rehire_payload())
        permissions = presensi._default_role_permissions("hr_superadmin")
        permissions["employee_workflow.export"] = False
        conn.execute(
            "INSERT OR REPLACE INTO role_permissions (role, permissions_json, updated_at) VALUES ('hr_superadmin', ?, CURRENT_TIMESTAMP)",
            (json.dumps(permissions),),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    export_url = "/dashboard/admin/employees/workflow-analytics/export.csv?date_from=2026-01-01&date_to=2026-12-31"
    with flask_app.test_client() as client:
        _session_user(client)
        denied = client.get(export_url)
    assert denied.status_code in {302, 403}

    conn = sqlite3.connect(rehire_phase6_db)
    try:
        permissions["employee_workflow.export"] = True
        conn.execute("UPDATE role_permissions SET permissions_json = ?, updated_at = CURRENT_TIMESTAMP WHERE role = 'hr_superadmin'", (json.dumps(permissions),))
        conn.commit()
    finally:
        conn.close()
    with flask_app.test_client() as client:
        _session_user(client)
        exported = client.get(export_url)
        too_wide = client.get("/dashboard/admin/employees/workflow-analytics?date_from=2020-01-01&date_to=2026-12-31")
    assert exported.status_code == 200
    assert too_wide.status_code == 422
    conn = sqlite3.connect(rehire_phase6_db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action = 'employee_workflow_audit_export'").fetchone()[0] == 1
    finally:
        conn.close()
