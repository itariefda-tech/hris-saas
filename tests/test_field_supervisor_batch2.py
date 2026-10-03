from __future__ import annotations

import sqlite3

import app as presensi
from services.approval_routing import (
    AbsenceCoverageRoutingService,
    ApprovalRoutingService,
    CoordinatorResponsibilityService,
    ensure_phase3_schema,
)
from services.field_supervisor_report import FieldSupervisorCaseReportService
from tests.test_approval_routing_phase3_absence_coverage import (
    _actor,
    _add_coordinator,
    _coordinator_actor,
    _requester,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import _insert_absent_leave


def _configure_dynamic(conn, context, coordinator=None):
    routing = ApprovalRoutingService(conn, context["tenant_id"], feature_enabled=True)
    admin = _actor(
        context["manager_id"], context["tenant_id"], "manager_operational",
        "approval.routing.manage",
    )
    routing.create_assignment(
        {
            "approval_type": "leave_absence", "scope_type": "SITE",
            "scope_id": context["site_id"], "step_type": "ADMIN",
            "user_id": context["manager_id"], "assignment_role": "PRIMARY",
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )
    policy = routing.create_policy(
        {
            "approval_type": "leave_absence", "scope_type": "SITE",
            "scope_id": context["site_id"], "route_key": "coordinator_or_admin",
            "sla_minutes": 240, "takeover_after_sla": True,
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )
    routing.activate_policy(policy["policy_key"], actor=admin)
    responsibility = None
    if coordinator:
        responsibility = CoordinatorResponsibilityService(
            conn, context["tenant_id"], feature_enabled=True
        ).create(
            {
                "scope_type": "SITE", "scope_id": context["site_id"],
                "employee_id": coordinator["employee_id"],
                "user_id": coordinator["user_id"],
                "assignment_id": coordinator["assignment_id"],
                "effective_from": "2026-08-01",
            },
            actor=admin,
        )
    return routing, responsibility


def _service(conn, context):
    return AbsenceCoverageRoutingService(
        conn, context["tenant_id"], feature_enabled=True,
        identity_secret="batch2-field-supervisor-secret",
    )


def test_batch2_missing_danru_routes_to_configured_central_assignment(duty_coverage_app):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    _configure_dynamic(conn, context)
    leave_id = _insert_absent_leave(conn, context)
    result = _service(conn, context).start(
        leave_id, request_key="batch2-central-fallback", actor=_requester(context)
    )
    task = ApprovalRoutingService(conn, tenant_id, feature_enabled=True).repository.task(
        result["task"]["task_key"]
    )
    assert result["routed"] is True
    assert result["task"]["route_key"] == "coordinator_or_admin"
    assert [(step["step_type"], step["assigned_user_id"]) for step in task["steps"]] == [
        ("ADMIN", context["manager_id"])
    ]
    assert conn.execute("SELECT COUNT(*) FROM leave_duty_coverage_links").fetchone()[0] == 0
    conn.close()


def test_batch2_danru_own_request_routes_to_central_without_link(duty_coverage_app):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    assignment_id = int(
        conn.execute(
            """INSERT INTO assignments(
                 employee_id, employee_user_id, tenant_id, client_id, site_id,
                 branch_id, job_title, start_date, status, created_at, updated_at
               ) VALUES (?, ?, ?, ?, ?, ?, 'DANRU', '2026-01-01', 'ACTIVE',
                         CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
            (
                context["employee_id"], context["employee_user_id"], tenant_id,
                context["client_id"], context["site_id"], context["site_id"],
            ),
        ).lastrowid
    )
    _configure_dynamic(
        conn,
        context,
        {
            "employee_id": context["employee_id"],
            "user_id": context["employee_user_id"],
            "assignment_id": assignment_id,
        },
    )
    leave_id = _insert_absent_leave(conn, context)
    result = _service(conn, context).start(
        leave_id, request_key="batch2-danru-self-fallback", actor=_requester(context)
    )
    assert result["task"]["steps"][0]["step_type"] == "ADMIN"
    assert result["task"]["steps"][0]["assigned_user_id"] == context["manager_id"]
    assert conn.execute("SELECT COUNT(*) FROM leave_duty_coverage_links").fetchone()[0] == 0
    conn.close()


def test_batch2_revoke_then_new_request_falls_back_and_existing_task_can_be_taken_over(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    coordinator = _add_coordinator(conn, context)
    routing, responsibility = _configure_dynamic(conn, context, coordinator)
    leave_id = _insert_absent_leave(conn, context)
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="batch2-takeover-start", actor=_requester(context)
    )
    task = routing.repository.task(started["task_key"])
    conn.execute(
        "UPDATE approval_instances SET takeover_after_at = '2020-01-01 00:00:00' WHERE task_key = ?",
        (started["task_key"],),
    )
    central = _actor(
        context["manager_id"], tenant_id, "manager_operational",
        "approval.routing.manage", "approval.takeover",
        "approval.routine.decide", "leave.approve",
    )
    taken = routing.takeover(
        started["task_key"], expected_routing_revision=task["revision"],
        reason_code="DANRU_UNAVAILABLE", note="DANRU tidak tersedia.", actor=central,
    )
    detail = service.detail(started["link_key"])["link"]
    decided = service.decide(
        started["link_key"],
        {
            "action": "REJECT", "reason_code": "CENTRAL_TAKEOVER",
            "reason_note": "Diputuskan pusat setelah takeover.",
            "expected_link_revision": detail["revision"],
            "expected_routing_revision": taken["revision"],
            "request_key": "batch2-takeover-decision",
        },
        actor=central,
    )
    assert decided["leave_status"] == "rejected"

    revoked = CoordinatorResponsibilityService(
        conn, tenant_id, feature_enabled=True
    ).revoke(
        responsibility["responsibility_key"],
        reason="DANRU tidak tersedia untuk pengajuan baru.",
        actor=central,
    )
    assert revoked["status"] == "REVOKED"
    next_leave = _insert_absent_leave(conn, context, date_from="2026-08-21", date_to="2026-08-21")
    fallback = service.start(
        next_leave, request_key="batch2-after-revoke", actor=_requester(context)
    )
    assert fallback["task"]["steps"][0]["step_type"] == "ADMIN"
    conn.close()


def test_batch2_report_classifies_no_prior_request_and_reconstructs_timeline(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case, _ = _prepare_phase2(db_path, context, create_case=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    report = FieldSupervisorCaseReportService(conn, tenant_id)
    payload = report.list()
    row = next(item for item in payload["rows"] if item["case_key"] == case["case_key"])
    assert row["classification"] == "NO_PRIOR_REQUEST"
    assert row["state"] == "PENDING"
    timeline = report.timeline(case["case_key"])
    assert timeline["event_count"] >= 1
    assert timeline["events"][0]["source"] == "DUTY_COVERAGE"
    conn.close()


def test_batch2_admin_fallback_returns_coverage_handoff_and_repeatable_report(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    application.config["DUTY_COVERAGE_ENABLED"] = True
    with application.app_context():
        presensi._set_owner_console_independent_features(
            {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_id
        )
    permissions = presensi._default_role_permissions("manager_operational")
    permissions.update(
        {
            "approval.routing.manage": True,
            "approval.takeover": True,
            "approval.routine.decide": True,
            "leave.approve": True,
            "duty_coverage.coordinate": True,
        }
    )
    presensi._set_tenant_role_policy(tenant_id, "manager_operational", permissions)
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    _configure_dynamic(conn, context)
    leave_id = _insert_absent_leave(conn, context)
    conn.execute(
        "INSERT OR IGNORE INTO supervisor_sites(supervisor_user_id, site_id) VALUES (?, ?)",
        (context["manager_id"], context["site_id"]),
    )
    conn.execute(
        "UPDATE leave_requests SET created_at = '2026-08-19 10:00:00' WHERE id = ?",
        (leave_id,),
    )
    _service(conn, context).start(
        leave_id, request_key="batch2-admin-api-fallback", actor=_requester(context)
    )
    conn.commit()
    conn.close()

    lookup = sqlite3.connect(db_path)
    try:
        manager_email = lookup.execute(
            "SELECT email FROM users WHERE id = ?", (context["manager_id"],)
        ).fetchone()[0]
    finally:
        lookup.close()
    with application.test_client() as client:
        _login(
            client, context, role="manager_operational",
            user_id=context["manager_id"], email=manager_email,
        )
        approved = client.post(
            "/api/leave/approve",
            json={"id": leave_id, "action": "approve"},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert approved.status_code == 200, approved.get_json()
        assert approved.get_json()["coverage_url"].endswith(
            f"leave_request_id={leave_id}&duty_date=2026-08-20"
        )
        report = client.get("/dashboard/admin/approval-routing/api/field-reports")
        exported = client.get("/dashboard/admin/approval-routing/field-reports.csv")
        assert report.status_code == 200
        report_row = next(
            item for item in report.get_json()["data"]["rows"]
            if item["leave_request_id"] == leave_id
        )
        assert report_row["classification"] == "PRIOR_REQUEST"
        assert report_row["state"] == "PENDING"
        assert exported.status_code == 200
        assert "text/csv" in exported.content_type
