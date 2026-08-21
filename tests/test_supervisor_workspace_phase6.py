from __future__ import annotations

import sqlite3

import app as presensi
from services.approval_routing import DutyCoveragePlannedApprovalAdapter, ensure_phase3_schema
from tests.test_duty_coverage_layered_dc_l2 import (
    _actor,
    _configure_supervisor_route,
    _pending_case,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app


def _enable_supervisor_workspace(application, tenant_id):
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    permissions = presensi._default_role_permissions("supervisor")
    permissions.update(
        {
            "approval.workspace.view": True,
            "approval.routine.decide": True,
            "duty_coverage.approve": True,
        }
    )
    presensi._set_tenant_role_policy(tenant_id, "supervisor", permissions)


def _task(application, db_path, context):
    case_key = _pending_case(application, db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    _configure_supervisor_route(conn, context)
    adapter = DutyCoveragePlannedApprovalAdapter(
        conn,
        context["tenant_id"],
        feature_enabled=True,
        identity_secret="phase6-supervisor-secret",
    )
    task = adapter.start(
        case_key,
        actor=_actor(context["manager_id"], context["tenant_id"], "manager_operational"),
    )["task"]
    conn.commit()
    conn.close()
    return task


def _supervisor_email(db_path, context):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute(
            "SELECT email FROM users WHERE id = ?", (context["supervisor_id"],)
        ).fetchone()[0]
    finally:
        conn.close()


def test_phase6_supervisor_workspace_scopes_inbox_detail_and_decision(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_supervisor_workspace(application, tenant_a)
    task = _task(application, db_path, context)

    with application.test_client() as client:
        _login(
            client,
            context,
            role="supervisor",
            user_id=context["supervisor_id"],
                email=_supervisor_email(db_path, context),
        )
        page = client.get("/dashboard/supervisor", follow_redirects=True)
        assert page.status_code == 200
        assert b"Kotak Persetujuan" in page.data
        inbox = client.get("/api/supervisor/approvals")
        assert inbox.status_code == 200
        tasks = inbox.get_json()["data"]["tasks"]
        assert [item["task_key"] for item in tasks] == [task["task_key"]]
        detail = client.get(f"/api/supervisor/approvals/{task['task_key']}")
        assert detail.status_code == 200
        payload = detail.get_json()["data"]
        assert payload["case_status"] == "PENDING_APPROVAL"
        decision = client.post(
            f"/api/supervisor/approvals/{task['task_key']}/decision",
            json={
                "decision": "APPROVE",
                "expected_routing_revision": payload["routing_revision"],
                "expected_domain_revision": payload["domain_revision"],
                "request_key": "phase6-supervisor-decision-0001",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert decision.status_code == 200
        assert decision.get_json()["data"]["ok"] is True
        assert client.get("/api/supervisor/approvals").get_json()["data"]["tasks"] == []


def test_phase6_supervisor_workspace_denies_admin_and_default_off(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_supervisor_workspace(application, tenant_a)
    _task(application, db_path, context)

    with application.test_client() as client:
        _login(client, context)
        assert client.get("/dashboard/supervisor/approvals").status_code == 403
        assert client.get("/api/supervisor/approvals").status_code == 403

    application.config["APPROVAL_ROUTING_ENABLED"] = False
    with application.test_client() as client:
        _login(
            client,
            context,
            role="supervisor",
            user_id=context["supervisor_id"],
                email=_supervisor_email(db_path, context),
        )
        landing = client.get("/dashboard/supervisor")
        assert landing.status_code == 200
        assert b"Workspace Persetujuan Belum Aktif" in landing.data
        assert b"belum diaktifkan oleh Admin" in landing.data
        assert client.get("/dashboard/supervisor/approvals").status_code == 404
        assert client.get("/api/supervisor/approvals").status_code == 404
