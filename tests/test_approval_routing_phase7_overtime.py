import sqlite3

import pytest

import app as presensi
from services.approval_routing import ApprovalRoutingService, OvertimeRequestApprovalAdapter
from tests.test_overtime_engine_ds4 import _prepare_ds4


def _routing_actor(user_id, tenant_id, role, *permissions):
    return {"user_id": user_id, "tenant_id": tenant_id, "role": role, "permissions": set(permissions)}


def _activate_policy(conn, actor, supervisor, *, route_key, risk_rules, admin_reviewer=None):
    routing = ApprovalRoutingService(conn, 50100, feature_enabled=True)
    manager = _routing_actor(actor.id, 50100, actor.role, "approval.routing.manage")
    routing.create_assignment({"approval_type": "overtime_request", "scope_type": "SITE", "scope_id": 50300, "step_type": "SUPERVISOR", "user_id": supervisor.id, "assignment_role": "PRIMARY", "priority": 0, "effective_from": "2026-07-01"}, actor=manager)
    if route_key == "supervisor_then_admin":
        routing.create_assignment({"approval_type": "overtime_request", "scope_type": "SITE", "scope_id": 50300, "step_type": "ADMIN", "user_id": admin_reviewer.id, "assignment_role": "PRIMARY", "priority": 0, "effective_from": "2026-07-01"}, actor=manager)
    policy = routing.create_policy({"approval_type": "overtime_request", "scope_type": "SITE", "scope_id": 50300, "route_key": route_key, "sla_minutes": 240, "takeover_after_sla": True, "risk_rules": risk_rules, "effective_from": "2026-07-01"}, actor=manager)
    routing.activate_policy(policy["policy_key"], actor=manager)
    conn.commit()


def test_phase7_overtime_normal_is_opt_in_exclusive_and_atomic(tmp_path, monkeypatch):
    _, admin = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        supervisor = presensi.User(id=59007, email="phase7.supervisor@test.local", role="supervisor", name="Supervisor", tier="enterprise", tenant_id=50100)
        conn.execute("INSERT INTO users(id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at) VALUES (?, ?, ?, ?, 'hash', 1, ?, ?, ?, ?)", (supervisor.id, supervisor.email, supervisor.name, supervisor.role, 50100, 50200, 50300, presensi._now_ts()))
        conn.commit()
        adapter = OvertimeRequestApprovalAdapter(conn, 50100, feature_enabled=True)
        request_row = presensi._create_overtime_request(timesheet_id=1, work_date="2026-07-18", requested_minutes=120, reason="Routing normal proof.", actor=admin, submit=True)
        assert adapter.start(request_row["request_key"], actor=_routing_actor(admin.id, 50100, admin.role))["routed"] is False
        _activate_policy(conn, admin, supervisor, route_key="supervisor_primary", risk_rules={"high_risk_min_minutes": 180})
        task = adapter.start(request_row["request_key"], actor=_routing_actor(admin.id, 50100, admin.role))["task"]
        assert presensi._overtime_has_active_routing_with_conn(conn, request_row["id"])
        result = adapter.decide(task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"], expected_domain_revision=task["domain_revision"], request_key="phase7-overtime-normal-approve-0001", reason_code=None, note="Supervisor confirmed.", actor=_routing_actor(supervisor.id, 50100, supervisor.role, "approval.routine.decide", "overtime.approve"), domain_command_factory=lambda row: presensi._overtime_routing_decision_command(row, actor=supervisor, note="Supervisor confirmed."))
        conn.commit()
        assert result["next_action"] == "COMPLETED"
        assert conn.execute("SELECT status, locked_at FROM overtime_requests WHERE id = ?", (request_row["id"],)).fetchone()["status"] == "approved"
    finally:
        conn.close()


def test_phase7_overtime_high_risk_requires_threshold_and_second_actor(tmp_path, monkeypatch):
    _, admin = _prepare_ds4(tmp_path, monkeypatch)
    reviewer = presensi.User(id=59008, email="phase7.reviewer@test.local", role="hr_superadmin", name="Reviewer", tier="enterprise", tenant_id=50100)
    supervisor = presensi.User(id=59007, email="phase7.supervisor@test.local", role="supervisor", name="Supervisor", tier="enterprise", tenant_id=50100)
    conn = presensi._db_connect()
    try:
        conn.execute("INSERT INTO users(id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at) VALUES (?, ?, ?, ?, 'hash', 1, ?, ?, ?, ?)", (reviewer.id, reviewer.email, reviewer.name, reviewer.role, 50100, 50200, 50300, presensi._now_ts()))
        conn.execute("INSERT INTO users(id, email, name, role, password_hash, is_active, tenant_id, client_id, site_id, created_at) VALUES (?, ?, ?, ?, 'hash', 1, ?, ?, ?, ?)", (supervisor.id, supervisor.email, supervisor.name, supervisor.role, 50100, 50200, 50300, presensi._now_ts()))
        conn.commit()
        _activate_policy(conn, admin, supervisor, route_key="supervisor_then_admin", risk_rules={"high_risk_min_minutes": 60}, admin_reviewer=reviewer)
        adapter = OvertimeRequestApprovalAdapter(conn, 50100, feature_enabled=True)
        request_row = presensi._create_overtime_request(timesheet_id=1, work_date="2026-07-18", requested_minutes=120, reason="Routing high-risk proof.", actor=admin, submit=True)
        task = adapter.routing.repository.task(adapter.start(request_row["request_key"], actor=_routing_actor(admin.id, 50100, admin.role))["task"]["task_key"])
        first = adapter.decide(task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"], expected_domain_revision=task["domain_revision"], request_key="phase7-overtime-high-risk-0001", reason_code=None, note="First review.", actor=_routing_actor(supervisor.id, 50100, supervisor.role, "approval.routine.decide", "overtime.approve"), domain_command_factory=lambda row: presensi._overtime_routing_decision_command(row, actor=supervisor, note="First review."))
        assert first["next_action"] == "WAITING_NEXT_STEP"
        task = adapter.routing.repository.task(task["task_key"])
        final = adapter.decide(task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"], expected_domain_revision=task["domain_revision"], request_key="phase7-overtime-high-risk-0002", reason_code=None, note="Admin final review.", actor=_routing_actor(reviewer.id, 50100, reviewer.role, "approval.routine.decide", "overtime.approve"), domain_command_factory=lambda row: presensi._overtime_routing_decision_command(row, actor=reviewer, note="Admin final review."))
        conn.commit()
        assert final["next_action"] == "COMPLETED"
        assert conn.execute("SELECT status FROM overtime_requests WHERE id = ?", (request_row["id"],)).fetchone()["status"] == "approved"
    finally:
        conn.close()
