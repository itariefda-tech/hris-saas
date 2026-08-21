import app as presensi
from services.approval_routing import ApprovalRoutingService, AttendanceRegularizationApprovalAdapter
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _actor(user_id, tenant_id, role, *permissions):
    return {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "permissions": set(permissions),
    }


def test_phase7_attendance_regularization_admin_direct_is_atomic_and_opt_in(tmp_path, monkeypatch):
    db_path = tmp_path / "phase7_attendance_routing.db"
    monkeypatch.setenv("FLASK_SECRET", "phase7-test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    employee = presensi.User(
        id=50400, email="stage5@test.local", role="employee", name="Worker",
        tier="enterprise", tenant_id=50100,
    )
    admin = presensi.User(
        id=59007, email="phase7.admin@test.local", role="hr_superadmin", name="Admin",
        tier="enterprise", tenant_id=50100,
    )
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            """INSERT INTO users(id, email, name, role, password_hash, is_active, tenant_id,
               client_id, site_id, created_at) VALUES (?, ?, ?, ?, 'hash', 1, ?, ?, ?, ?)""",
            (admin.id, admin.email, admin.name, admin.role, 50100, 50200, 50300, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    correction = presensi._create_attendance_correction_request(
        {
            "employee_user_id": employee.id,
            "employee_email": employee.email,
            "work_date": "2026-07-18",
            "correction_type": "missing_punch",
            "after": {"checkout": "17:00"},
            "reason": "Phase 7 routing proof.",
        },
        employee,
        submit=True,
    )

    conn = presensi._db_connect()
    try:
        adapter = AttendanceRegularizationApprovalAdapter(conn, 50100, feature_enabled=True)
        requester = _actor(employee.id, 50100, "employee")
        assert adapter.start(correction["correction_key"], actor=requester)["routed"] is False
        assert conn.execute("SELECT COUNT(*) FROM approval_instances").fetchone()[0] == 0

        routing = ApprovalRoutingService(conn, 50100, feature_enabled=True)
        manager = _actor(admin.id, 50100, "hr_superadmin", "approval.routing.manage")
        routing.create_assignment(
            {
                "approval_type": "attendance_regularization", "scope_type": "SITE",
                "scope_id": 50300, "step_type": "ADMIN", "user_id": admin.id,
                "assignment_role": "PRIMARY", "priority": 0, "effective_from": "2026-07-01",
            }, actor=manager,
        )
        policy = routing.create_policy(
            {
                "approval_type": "attendance_regularization", "scope_type": "SITE",
                "scope_id": 50300, "route_key": "admin_direct", "sla_minutes": 240,
                "takeover_after_sla": True, "risk_rules": {}, "effective_from": "2026-07-01",
            }, actor=manager,
        )
        routing.activate_policy(policy["policy_key"], actor=manager)
        task = adapter.start(correction["correction_key"], actor=requester)["task"]
        assert task["approval_type"] == "attendance_regularization"

        decision_actor = _actor(
            admin.id, 50100, admin.role, "approval.routine.decide", "attendance.regularization.approve"
        )
        result = adapter.decide(
            task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"],
            expected_domain_revision=task["domain_revision"], request_key="phase7-attendance-approve-0001",
            reason_code=None, note="Attendance evidence confirmed.", actor=decision_actor,
            domain_command_factory=lambda row: presensi._attendance_regularization_decision_command(
                row, actor=admin, note="Attendance evidence confirmed."
            ),
        )
        conn.commit()
        assert result["next_action"] == "COMPLETED"
        assert result["domain_revision"] == 2
        assert conn.execute(
            "SELECT status FROM attendance_correction_requests WHERE id = ?", (correction["id"],)
        ).fetchone()[0] == "APPROVED"
        assert conn.execute(
            "SELECT COUNT(*) FROM attendance_events WHERE source_request_id LIKE ?",
            (f"correction:{correction['id']}:%",),
        ).fetchone()[0] == 1
    finally:
        conn.close()
