from __future__ import annotations

import app as presensi
from tests.test_approval_routing_phase3_absence_coverage import (
    _add_coordinator,
    _coordinator_actor,
    _configure_danru_final,
    _insert_absent_leave,
    _prepare_phase2,
    _requester,
    _service,
    _setup,
)
from services.approval_routing import ensure_phase3_schema
from services.approval_routing import (
    ApprovalRoutingService,
    DirectLeaveSupervisorApprovalAdapter,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase3_planned import _enable_phase3


def _enable_employee_coordinator(application, tenant_id):
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    permissions = presensi._default_role_permissions("employee")
    permissions.update({"approval.routine.decide": True, "leave.approve": True})
    presensi._set_tenant_role_policy(tenant_id, "employee", permissions)


def test_phase6_employee_coordinator_inbox_is_effective_scope_only(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_employee_coordinator(application, tenant_a)
    _enable_phase3(application, tenant_a)
    conn, coordinator, _, leave_id, _ = _setup(db_path, context)
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="phase6-employee-inbox-start", actor=_requester(context)
    )
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(
            client, context, role="employee", user_id=coordinator["user_id"], email=coordinator["email"]
        )
        page = client.get("/dashboard/employee/duty-coverage/approvals")
        assert page.status_code == 200
        assert b"Persetujuan Regu" in page.data
        inbox = client.get("/api/employee/duty-coverage/approvals")
        assert inbox.status_code == 200
        assert [task["link_key"] for task in inbox.get_json()["data"]["tasks"]] == [started["link_key"]]
        detail = client.get(f"/api/employee/duty-coverage/approvals/{started['link_key']}")
        assert detail.status_code == 200

    with application.test_client() as client:
        _login(client, context, role="employee", user_id=context["employee_user_id"])
        assert client.get("/api/employee/duty-coverage/approvals").get_json()["data"]["tasks"] == []
        assert client.get(f"/api/employee/duty-coverage/approvals/{started['link_key']}").status_code == 404


def test_phase6_employee_coordinator_candidates_escalate_and_stale_denial(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_employee_coordinator(application, tenant_a)
    _enable_phase3(application, tenant_a)
    conn, coordinator, _, leave_id, _ = _setup(db_path, context)
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="phase6-employee-escalate-start", actor=_requester(context)
    )
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(client, context, role="employee", user_id=coordinator["user_id"], email=coordinator["email"])
        detail = client.get(f"/api/employee/duty-coverage/approvals/{started['link_key']}").get_json()["data"]["link"]
        candidates = client.get(
            f"/api/employee/duty-coverage/approvals/{started['link_key']}/candidates",
            query_string={"q": "Available"},
        )
        assert candidates.status_code == 200
        assert len(candidates.get_json()["data"]["candidates"]) == 1
        stale = client.post(
            f"/api/employee/duty-coverage/approvals/{started['link_key']}/decision",
            json={
                "action": "ESCALATE_WITHOUT_REPLACEMENT",
                "reason_code": "NO_REPLACEMENT_AVAILABLE",
                "reason_note": "Kandidat belum tersedia.",
                "expected_link_revision": detail["revision"] + 1,
                "expected_routing_revision": detail["routing_revision"],
                "request_key": "phase6-employee-stale-0001",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert stale.status_code == 409
        decision = client.post(
            f"/api/employee/duty-coverage/approvals/{started['link_key']}/decision",
            json={
                "action": "ESCALATE_WITHOUT_REPLACEMENT",
                "reason_code": "NO_REPLACEMENT_AVAILABLE",
                "reason_note": "Kandidat belum tersedia.",
                "expected_link_revision": detail["revision"],
                "expected_routing_revision": detail["routing_revision"],
                "request_key": "phase6-employee-escalate-0001",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert decision.status_code == 200
        assert decision.get_json()["data"]["link_status"] == "ESCALATED_NO_REPLACEMENT"


def test_batch1_mobile_employee_dashboard_exposes_danru_final_inbox(
    duty_coverage_app, monkeypatch
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    monkeypatch.setenv("MOBILE_API_ENABLED", "1")
    _enable_employee_coordinator(application, tenant_a)
    _enable_phase3(application, tenant_a)
    _prepare_phase2(db_path, context, create_case=False)
    conn = presensi.sqlite3.connect(db_path)
    conn.row_factory = presensi.sqlite3.Row
    ensure_phase3_schema(conn)
    coordinator = _add_coordinator(conn, context)
    _configure_danru_final(conn, context, coordinator)
    leave_id = _insert_absent_leave(conn, context)
    conn.execute(
        "DELETE FROM employee_rosters WHERE tenant_id = ? AND employee_id = ? AND roster_date = '2026-08-20'",
        (tenant_a, context["employee_id"]),
    )
    service = _service(conn, context)
    started = service.start(
        leave_id,
        request_key="batch1-mobile-danru-final-start",
        actor=_requester(context),
    )
    conn.commit()
    employee = dict(
        conn.execute(
            "SELECT * FROM employees WHERE id = ?", (coordinator["employee_id"],)
        ).fetchone()
    )
    conn.close()
    user = presensi.User(
        id=coordinator["user_id"],
        email=coordinator["email"],
        role="employee",
        name="DANRU Mobile",
        tier="enterprise",
        tenant_id=tenant_a,
    )
    monkeypatch.setattr(
        presensi,
        "_mobile_bearer_identity",
        lambda: ((user, employee, tenant_a), {}, None),
    )
    mobile_headers = {
        "X-Mobile-API-Version": "1",
        "X-Mobile-App-Version": "1.2.0",
        "X-Mobile-Build": "12",
        "X-Mobile-Platform": "android",
    }

    with application.test_client() as client:
        bootstrap = client.get("/api/v1/mobile/bootstrap", headers=mobile_headers)
        assert bootstrap.status_code == 200, bootstrap.get_json()
        assert bootstrap.get_json()["data"]["authorization"]["capabilities"][
            "team_approvals"
        ]["enabled"] is True
        assert bootstrap.get_json()["data"]["authorization"]["capabilities"][
            "shift_swaps"
        ]["enabled"] is True
        inbox = client.get(
            "/api/v1/mobile/employee/team-approvals", headers=mobile_headers
        )
        assert inbox.status_code == 200
        assert inbox.get_json()["data"]["items"][0]["link_key"] == started["link_key"]
        detail = client.get(
            f"/api/v1/mobile/employee/team-approvals/{started['link_key']}",
            headers=mobile_headers,
        )
        assert detail.status_code == 200
        link = detail.get_json()["data"]["link"]
        decision = client.post(
            f"/api/v1/mobile/employee/team-approvals/{started['link_key']}/decision",
            json={
                "action": "APPROVE_NO_COVERAGE",
                "expected_link_revision": link["revision"],
                "expected_routing_revision": link["routing_revision"],
                "request_key": "batch1-mobile-danru-final-decision",
            },
            headers=mobile_headers,
        )
        assert decision.status_code == 200, decision.get_json()
        assert decision.get_json()["data"]["leave_status"] == "approved"
        assert client.get(
            "/api/v1/mobile/employee/team-approvals", headers=mobile_headers
        ).get_json()[
            "data"
        ]["items"] == []


def test_batch1_site_without_danru_uses_assigned_central_fallback(
    duty_coverage_app, monkeypatch,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    permissions = presensi._default_role_permissions("manager_operational")
    permissions.update(
        {
            "approve_requests": True,
            "approval.routine.decide": True,
            "leave.approve": True,
        }
    )
    presensi._set_tenant_role_policy(tenant_a, "manager_operational", permissions)
    _prepare_phase2(db_path, context, create_case=False)
    conn = presensi.sqlite3.connect(db_path)
    conn.row_factory = presensi.sqlite3.Row
    ensure_phase3_schema(conn)
    routing = ApprovalRoutingService(conn, tenant_a, feature_enabled=True)
    admin_actor = {
        "user_id": context["manager_id"],
        "tenant_id": tenant_a,
        "role": "manager_operational",
        "permissions": {"approval.routing.manage"},
    }
    routing.create_assignment(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "step_type": "ADMIN",
            "user_id": context["manager_id"],
            "assignment_role": "PRIMARY",
            "priority": 0,
            "effective_from": "2026-08-01",
        },
        actor=admin_actor,
    )
    policy = routing.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "route_key": "admin_direct",
            "sla_minutes": 240,
            "takeover_after_sla": True,
            "risk_rules": {"fallback_reason": "NO_DANRU"},
            "effective_from": "2026-08-01",
        },
        actor=admin_actor,
    )
    routing.activate_policy(policy["policy_key"], actor=admin_actor)
    leave_id = _insert_absent_leave(conn, context)
    started = DirectLeaveSupervisorApprovalAdapter(
        conn, tenant_a, feature_enabled=True
    ).start(leave_id, actor=_requester(context))
    conn.commit()
    assert started["task"]["route_key"] == "admin_direct"
    assert started["task"]["steps"][0]["assigned_user_id"] == context["manager_id"]
    conn.close()
    manager = presensi.User(
        id=context["manager_id"],
        email=context["manager_email"],
        role="manager_operational",
        name="Manager Ops Area",
        tier="enterprise",
        client_id=context["client_id"],
        tenant_id=tenant_a,
    )
    monkeypatch.setattr(presensi, "_current_user", lambda: manager)

    with application.test_client() as client:
        _login(client, context)
        response = client.post(
            "/api/leave/approve",
            json={"id": leave_id, "action": "approve", "note": "Fallback pusat."},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert response.status_code == 200, response.get_json()
        assert response.get_json()["data"]["next_action"] == "COMPLETED"

    conn = presensi.sqlite3.connect(db_path)
    assert conn.execute(
        "SELECT status FROM leave_requests WHERE id = ?", (leave_id,)
    ).fetchone()[0] == "approved"
    assert conn.execute(
        "SELECT routing_status FROM approval_instances WHERE task_key = ?",
        (started["task"]["task_key"],),
    ).fetchone()[0] == "COMPLETED"
    conn.close()
