import sqlite3

import app as presensi
from services.approval_routing import ApprovalRoutingService, TimesheetPeriodApprovalAdapter
from tests.test_canonical_timesheet_ds3 import _actor, _prepare_database


def _routing_actor(user_id, tenant_id, role, *permissions):
    return {"user_id": user_id, "tenant_id": tenant_id, "role": role, "permissions": set(permissions)}


def test_phase7_timesheet_admin_direct_is_exclusive_and_locks_owner_source(tmp_path, monkeypatch):
    db_path = _prepare_database(tmp_path, monkeypatch)
    admin = _actor()
    sheet = presensi._canonical_timesheet_generate(employee_id=50500, period_start="2026-07-18", period_end="2026-07-18", actor=admin)
    presensi._transition_timesheet(sheet["id"], action="SUBMIT", actor=admin)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        adapter = TimesheetPeriodApprovalAdapter(conn, 50100, feature_enabled=True)
        requester = _routing_actor(admin.id, 50100, admin.role)
        assert adapter.start(sheet["id"], actor=requester)["routed"] is False
        routing = ApprovalRoutingService(conn, 50100, feature_enabled=True)
        manager = _routing_actor(admin.id, 50100, admin.role, "approval.routing.manage")
        routing.create_assignment({"approval_type": "timesheet_period", "scope_type": "SITE", "scope_id": 50300, "step_type": "ADMIN", "user_id": admin.id, "assignment_role": "PRIMARY", "priority": 0, "effective_from": "2026-07-01"}, actor=manager)
        policy = routing.create_policy({"approval_type": "timesheet_period", "scope_type": "SITE", "scope_id": 50300, "route_key": "admin_direct", "sla_minutes": 240, "takeover_after_sla": True, "risk_rules": {}, "effective_from": "2026-07-01"}, actor=manager)
        routing.activate_policy(policy["policy_key"], actor=manager)
        task = adapter.start(sheet["id"], actor=requester)["task"]
        assert presensi._timesheet_has_active_routing_with_conn(conn, sheet["id"]) is True
        actor = _routing_actor(admin.id, 50100, admin.role, "approval.routine.decide", "timesheet.approve")
        result = adapter.decide(task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"], expected_domain_revision=task["domain_revision"], request_key="phase7-timesheet-approve-0001", reason_code=None, note="Reviewed.", actor=actor, domain_command_factory=lambda row: presensi._timesheet_routing_decision_command(row, actor=admin, note="Reviewed."))
        conn.commit()
        assert result["next_action"] == "COMPLETED"
        source = conn.execute("SELECT lifecycle_status, locked_at FROM attendance_calculations").fetchone()
        assert source["lifecycle_status"] == "locked" and source["locked_at"]
    finally:
        conn.close()
