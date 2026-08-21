from __future__ import annotations

import sqlite3

import app as presensi
from services.approval_routing import SupervisorApprovalInbox
from tests.test_supervisor_approval_dashboard_phase2 import (
    _configure_direct_leave,
    _enable_direct_supervisor,
    _supervisor_email,
)
from tests.test_duty_coverage_layered_dc_l2 import _actor
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase3_planned import _insert_absent_leave


def test_phase5_supervisor_summary_and_history_are_scoped_read_only(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_direct_supervisor(application, tenant_a)
    application.config["DUTY_COVERAGE_ENABLED"] = False
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        from services.approval_routing import ensure_phase3_schema

        ensure_phase3_schema(conn)
        _configure_direct_leave(conn, context)
        leave_id = _insert_absent_leave(conn, context)
        conn.commit()
        with application.app_context():
            presensi._start_leave_approval_routing_with_conn(
                conn, request_id=leave_id, employee_user_id=context["employee_user_id"]
            )
        conn.commit()
    finally:
        conn.close()

    with application.test_client() as client:
        _login(
            client,
            context,
            role="supervisor",
            user_id=context["supervisor_id"],
            email=_supervisor_email(db_path, context),
        )
        summary = client.get("/api/supervisor/approvals/summary")
        assert summary.status_code == 200
        assert summary.get_json()["data"] == {
            "need_action": 1,
            "overdue": 0,
            "blocked": 0,
            "delegated": 0,
            "taken_over": 0,
        }
        task = client.get("/api/supervisor/approvals?approval_type=leave_absence").get_json()["data"]["tasks"][0]
        decided = client.post(
            f"/api/supervisor/approvals/{task['task_key']}/decision",
            json={
                "decision": "APPROVE",
                "expected_routing_revision": task["routing_revision"],
                "expected_domain_revision": task["domain_revision"],
                "request_key": "phase5-history-decision-0001",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert decided.status_code == 200
        history = client.get("/api/supervisor/approvals/history")
        assert history.status_code == 200
        row = history.get_json()["data"]["tasks"]
        assert len(row) == 1
        assert row[0]["approval_type"] == "leave_absence"
        assert row[0]["decision"] == "APPROVE"
        assert set(row[0]) == {
            "task_key", "approval_type", "label", "routing_status", "decision",
            "decided_at", "scope", "due_at",
        }

    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute("SELECT status FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()[0] == "approved"
        assert conn.execute("SELECT COUNT(*) FROM approval_delegations").fetchone()[0] == 0
    finally:
        conn.close()
