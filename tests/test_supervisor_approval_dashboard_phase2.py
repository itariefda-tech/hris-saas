from __future__ import annotations

import sqlite3

import app as presensi
from services.approval_routing import ApprovalRoutingService, ensure_phase3_schema
from tests.test_duty_coverage_layered_dc_l2 import _actor
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase3_planned import _insert_absent_leave


def _enable_direct_supervisor(application, tenant_id):
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    permissions = presensi._default_role_permissions("supervisor")
    permissions.update(
        {
            "approval.workspace.view": True,
            "approval.routine.decide": True,
            "leave.approve": True,
        }
    )
    presensi._set_tenant_role_policy(tenant_id, "supervisor", permissions)


def _supervisor_email(db_path, context):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            "SELECT email FROM users WHERE id = ?", (context["supervisor_id"],)
        ).fetchone()[0]
    finally:
        conn.close()


def _configure_direct_leave(conn, context):
    routing = ApprovalRoutingService(conn, context["tenant_id"], feature_enabled=True)
    manager = _actor(
        context["manager_id"], context["tenant_id"], "manager_operational", "approval.routing.manage"
    )
    routing.create_assignment(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "step_type": "SUPERVISOR",
            "user_id": context["supervisor_id"],
            "assignment_role": "PRIMARY",
            "priority": 0,
            "effective_from": "2026-08-01",
        },
        actor=manager,
    )
    policy = routing.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "route_key": "supervisor_primary",
            "sla_minutes": 240,
            "takeover_after_sla": True,
            "risk_rules": {},
            "effective_from": "2026-08-01",
        },
        actor=manager,
    )
    routing.activate_policy(policy["policy_key"], actor=manager)


def test_phase2_direct_leave_without_duty_coverage_reaches_supervisor_and_owner_decides(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_direct_supervisor(application, tenant_a)
    manager_permissions = presensi._default_role_permissions("manager_operational")
    manager_permissions["approve_requests"] = True
    presensi._set_tenant_role_policy(tenant_a, "manager_operational", manager_permissions)
    application.config["DUTY_COVERAGE_ENABLED"] = False
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_phase3_schema(conn)
        _configure_direct_leave(conn, context)
        leave_id = _insert_absent_leave(conn, context)
        conn.commit()
        with application.app_context():
            started = presensi._start_leave_approval_routing_with_conn(
                conn,
                request_id=leave_id,
                employee_user_id=context["employee_user_id"],
            )
        conn.commit()
        assert started["routed"] is True
        assert started["task"]["route_key"] == "supervisor_primary"
        assert started["task"]["steps"][0]["step_type"] == "SUPERVISOR"
        assert started["task"]["steps"][0]["assigned_user_id"] == context["supervisor_id"]
    finally:
        conn.close()


def test_phase2_legacy_leave_decision_is_blocked_when_routing_task_is_active(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_direct_supervisor(application, tenant_a)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_phase3_schema(conn)
        _configure_direct_leave(conn, context)
        conn.execute(
            "INSERT INTO supervisor_sites(supervisor_user_id, site_id) VALUES (?, ?)",
            (context["supervisor_id"], context["site_id"]),
        )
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
        legacy = client.post(
            "/api/leave/approve",
            json={"id": leave_id, "action": "approve"},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert legacy.status_code == 409
        assert legacy.get_json()["code"] == "approval_routing_required"

    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute(
            "SELECT status FROM leave_requests WHERE id = ?", (leave_id,)
        ).fetchone()[0] == "pending"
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
        inbox = client.get("/api/supervisor/approvals?approval_type=leave_absence")
        assert inbox.status_code == 200
        task = inbox.get_json()["data"]["tasks"][0]
        assert task["label"] == "Izin Tidak Masuk"
        assert task["route_context"] == "direct"
        decision = client.post(
            f"/api/supervisor/approvals/{task['task_key']}/decision",
            json={
                "decision": "APPROVE",
                "expected_routing_revision": task["routing_revision"],
                "expected_domain_revision": task["domain_revision"],
                "request_key": "phase2-direct-leave-approve-0001",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert decision.status_code == 200
        assert decision.get_json()["data"]["next_action"] == "COMPLETED"

    conn = sqlite3.connect(db_path)
    try:
        assert conn.execute("SELECT status FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()[0] == "approved"
        assert conn.execute("SELECT COUNT(*) FROM duty_coverage_cases").fetchone()[0] == 0
    finally:
        conn.close()
