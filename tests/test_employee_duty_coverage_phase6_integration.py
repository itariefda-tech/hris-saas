from __future__ import annotations

import app as presensi
from tests.test_approval_routing_phase3_absence_coverage import (
    _coordinator_actor,
    _requester,
    _service,
    _setup,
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
