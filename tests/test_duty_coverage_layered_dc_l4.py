from __future__ import annotations

import sqlite3

import app as presensi
from tests.test_duty_coverage_layered_dc_l2 import _actor, _configure_supervisor_route
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_supervisor_workspace_phase6 import _task


def _enable_admin_control_plane(application, tenant_id):
    application.config["APPROVAL_ROUTING_ENABLED"] = True
    permissions = presensi._default_role_permissions("manager_operational")
    permissions.update({"approval.routing.manage": True, "approval.takeover": True})
    presensi._set_tenant_role_policy(tenant_id, "manager_operational", permissions)


def _manager_email(db_path, context):
    conn = sqlite3.connect(db_path)
    try:
        return conn.execute("SELECT email FROM users WHERE id = ?", (context["manager_id"],)).fetchone()[0]
    finally:
        conn.close()


def test_dc_l4_admin_control_plane_policy_activation_and_takeover_guard(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_admin_control_plane(application, tenant_a)
    task = _task(application, db_path, context)

    with application.test_client() as client:
        _login(client, context, role="manager_operational", user_id=context["manager_id"], email=_manager_email(db_path, context))
        page = client.get("/dashboard/admin/approval-routing")
        assert page.status_code == 200
        assert b"Routing Penggantian" in page.data
        overview = client.get("/dashboard/admin/approval-routing/api")
        assert overview.status_code == 200
        assert task["task_key"] in {item["task_key"] for item in overview.get_json()["data"]["takeovers"]}

        blocked = client.post(
            f"/dashboard/admin/approval-routing/api/tasks/{task['task_key']}/takeover",
            json={"expected_routing_revision": task["revision"], "reason_code": "SLA_BREACH", "note": "Belum jatuh tempo."},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert blocked.status_code == 409
        assert blocked.get_json()["code"] == "approval_task_blocked"

        assignment = client.post(
            "/dashboard/admin/approval-routing/api/assignments",
            json={
                "scope_type": "CLIENT", "scope_id": context["client_id"], "step_type": "ADMIN",
                "user_id": context["manager_id"], "effective_from": "2026-08-01",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert assignment.status_code == 201
        draft = client.post(
            "/dashboard/admin/approval-routing/api/policies",
            json={
                "scope_type": "CLIENT", "scope_id": context["client_id"], "route_key": "admin_direct",
                "sla_minutes": 240, "takeover_after_sla": True, "effective_from": "2026-08-01",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert draft.status_code == 201
        preview = client.get(
            f"/dashboard/admin/approval-routing/api/policies/{draft.get_json()['data']['policy_key']}/preview"
        )
        assert preview.status_code == 200
        preview_data = preview.get_json()["data"]
        assert preview_data["dry_run"] is True
        assert preview_data["ready"] is True
        assert preview_data["policy"]["status"] == "DRAFT"
        assert preview_data["route_context"] == "direct"
        assert preview_data["target_steps"] == [
            {
                "step_type": "ADMIN",
                "assignment_key": assignment.get_json()["data"]["assignment_key"],
                "user_id": context["manager_id"],
                "status": "READY",
                "backup_count": 0,
            }
        ]
        conn = sqlite3.connect(db_path)
        try:
            assert conn.execute(
                "SELECT status FROM approval_routing_policies WHERE policy_key = ?",
                (draft.get_json()["data"]["policy_key"],),
            ).fetchone()[0] == "DRAFT"
            assert conn.execute("SELECT COUNT(*) FROM approval_instances").fetchone()[0] == 1
        finally:
            conn.close()
        activated = client.post(
            f"/dashboard/admin/approval-routing/api/policies/{draft.get_json()['data']['policy_key']}/activate",
            json={}, headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert activated.status_code == 200
        assert activated.get_json()["data"]["status"] == "ACTIVE"


def test_dc_l4_admin_control_plane_is_not_employee_surface(duty_coverage_app):
    application, _db_path, contexts, tenant_a, _ = duty_coverage_app
    _enable_admin_control_plane(application, tenant_a)
    context = contexts[tenant_a]
    with application.test_client() as client:
        _login(client, context, role="employee", user_id=context["employee_user_id"])
        assert client.get("/dashboard/admin/approval-routing").status_code == 403
        assert client.get("/dashboard/admin/approval-routing/api").status_code == 403


def test_admin_control_plane_creates_previews_and_activates_direct_leave_policy(
    duty_coverage_app,
):
    application, _db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_admin_control_plane(application, tenant_a)

    with application.test_client() as client:
        _login(
            client,
            context,
            role="manager_operational",
            user_id=context["manager_id"],
            email=_manager_email(_db_path, context),
        )
        assignment = client.post(
            "/dashboard/admin/approval-routing/api/assignments",
            json={
                "approval_type": "leave_absence",
                "scope_type": "SITE",
                "scope_id": context["site_id"],
                "step_type": "SUPERVISOR",
                "user_id": context["supervisor_id"],
                "effective_from": "2026-08-01",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert assignment.status_code == 201
        draft = client.post(
            "/dashboard/admin/approval-routing/api/policies",
            json={
                "approval_type": "leave_absence",
                "scope_type": "SITE",
                "scope_id": context["site_id"],
                "route_key": "supervisor_primary",
                "sla_minutes": 240,
                "takeover_after_sla": True,
                "effective_from": "2026-08-01",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert draft.status_code == 201
        policy_key = draft.get_json()["data"]["policy_key"]
        preview = client.get(f"/dashboard/admin/approval-routing/api/policies/{policy_key}/preview")
        assert preview.status_code == 200
        preview_data = preview.get_json()["data"]
        assert preview_data["ready"] is True
        assert preview_data["route_context"] == "direct"
        assert preview_data["target_steps"][0]["user_id"] == context["supervisor_id"]
        activated = client.post(
            f"/dashboard/admin/approval-routing/api/policies/{policy_key}/activate",
            json={},
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        assert activated.status_code == 200
        assert activated.get_json()["data"]["status"] == "ACTIVE"
