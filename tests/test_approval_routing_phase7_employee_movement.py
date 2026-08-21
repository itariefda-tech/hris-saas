import sqlite3
from datetime import date

import app as presensi
from services.approval_routing import (
    ApprovalRoutingService,
    EmployeeMovementApprovalAdapter,
    EmployeeRehireApprovalAdapter,
)
from services.employee import MovementService, RehireService
from tests.test_employee_movement_status_rehire_phase3 import (
    _actor,
    _request_payload,
    movement_phase3_db,
)


def _routing_actor(user_id, role, *permissions):
    return {"user_id": user_id, "tenant_id": 1, "role": role, "permissions": set(permissions)}


def _activate_route(conn, approval_type, supervisor_id, admin_id):
    routing = ApprovalRoutingService(conn, 1, feature_enabled=True)
    manager = _routing_actor(admin_id, "hr_superadmin", "approval.routing.manage")
    for step_type, user_id in (("SUPERVISOR", supervisor_id), ("ADMIN", admin_id)):
        routing.create_assignment({"approval_type": approval_type, "scope_type": "TENANT", "scope_id": None, "step_type": step_type, "user_id": user_id, "assignment_role": "PRIMARY", "priority": 0, "effective_from": "2026-01-01"}, actor=manager)
    policy = routing.create_policy({"approval_type": approval_type, "scope_type": "TENANT", "scope_id": None, "route_key": "supervisor_then_admin", "sla_minutes": 1440, "takeover_after_sla": True, "risk_rules": {}, "effective_from": "2026-01-01"}, actor=manager)
    routing.activate_policy(policy["policy_key"], actor=manager)
    conn.commit()


def _owner_command(service, request_id, actor, note):
    def factory(row):
        expected_revision = int(row["approval_revision"])

        def command(conn, decision):
            current = conn.execute("SELECT approval_revision FROM employee_movement_requests WHERE id = ?", (request_id,)).fetchone()
            assert int(current["approval_revision"]) == expected_revision
            result = service.approve_request(actor, request_id) if decision == "APPROVE" else service.reject_request(actor, request_id, note or "Rejected")
            from services.approval_routing.foundation import material_checksum
            from services.approval_routing.employee_movement import _EmployeeMovementApprovalAdapter
            return {"committed": True, "domain_status": result["request_status"], "domain_revision": int(result["approval_revision"]), "material_checksum": material_checksum(_EmployeeMovementApprovalAdapter.material(result))}

        return command

    return factory


def test_phase7_movement_supervisor_then_admin_is_opt_in_and_atomic(movement_phase3_db):
    conn = sqlite3.connect(movement_phase3_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE users SET role = 'supervisor' WHERE id = 931")
        conn.execute("INSERT INTO users(id, email, name, role, password_hash, is_active, tier, tenant_id, created_at) VALUES (933, 'movement.routing.admin@test.local', 'Routing Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)")
        service = MovementService(conn)
        created = service.create_request(_actor(), _request_payload(movement_number="MOV-ROUTING-P7"))
        submitted = service.submit_request(_actor(), created["id"])
        adapter = EmployeeMovementApprovalAdapter(conn, 1, feature_enabled=True)
        assert adapter.start(created["id"], actor=_routing_actor(930, "tenant_admin"))["routed"] is False
        _activate_route(conn, "employee_movement", 931, 933)
        task = adapter.start(created["id"], actor=_routing_actor(930, "tenant_admin"))["task"]
        supervisor = _actor(931, role="supervisor", approve=True)
        first = adapter.decide(task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"], expected_domain_revision=submitted["approval_revision"], request_key="phase7-movement-supervisor-0001", reason_code=None, note="Supervisor review.", actor=_routing_actor(931, "supervisor", "approval.routine.decide", "employee_movement.approve"), domain_command_factory=_owner_command(service, created["id"], supervisor, "Supervisor review."))
        assert first["next_action"] == "WAITING_NEXT_STEP"
        task = adapter.routing.repository.task(task["task_key"])
        admin = _actor(933, role="hr_superadmin", approve=True)
        final = adapter.decide(task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"], expected_domain_revision=task["domain_revision"], request_key="phase7-movement-admin-0001", reason_code=None, note="Admin final.", actor=_routing_actor(933, "hr_superadmin", "approval.routine.decide", "employee_movement.approve"), domain_command_factory=_owner_command(service, created["id"], admin, "Admin final."))
        conn.commit()
        assert final["next_action"] == "COMPLETED"
        assert service.get_request(admin, created["id"])["request_status"] == "APPROVED"
    finally:
        conn.close()


def test_phase7_rehire_adapter_remains_opt_in(movement_phase3_db):
    conn = sqlite3.connect(movement_phase3_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE employees SET is_active = 0 WHERE id = 9301")
        conn.execute("UPDATE employee_employments SET employment_status = 'terminated' WHERE employee_id = 9301")
        service = RehireService(conn)
        draft = service.create_draft(_actor(), {"employee_id": 9301, "rehire_number": "REH-ROUTING-P7", "rehire_date": date.today().isoformat(), "reason": "Phase 7 routing proof", "employment_type": "contract"})
        submitted = service.submit_request(_actor(), draft["id"])
        adapter = EmployeeRehireApprovalAdapter(conn, 1, feature_enabled=True)
        result = adapter.start(draft["id"], actor=_routing_actor(930, "tenant_admin"))
        assert submitted["request_status"] == "PENDING_APPROVAL"
        assert result["routed"] is False
    finally:
        conn.close()
