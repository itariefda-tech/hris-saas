from __future__ import annotations

import sqlite3

import pytest

from services.approval_routing import (
    ApprovalRoutingError,
    ApprovalRoutingService,
    DutyCoveragePlannedApprovalAdapter,
    ensure_phase3_schema,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import (
    _advance_to_pending,
    _create_from_leave,
    _enable_phase3,
    _insert_absent_leave,
)


def _actor(user_id, tenant_id, role, *permissions):
    return {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "permissions": set(permissions),
    }


def _configure_supervisor_route(conn, context, *, route_key="supervisor_primary"):
    service = ApprovalRoutingService(conn, context["tenant_id"], feature_enabled=True)
    admin = _actor(
        context["manager_id"],
        context["tenant_id"],
        "manager_operational",
        "approval.routing.manage",
    )
    service.create_assignment(
        {
            "approval_type": "duty_coverage_planned",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "step_type": "SUPERVISOR",
            "user_id": context["supervisor_id"],
            "assignment_role": "PRIMARY",
            "priority": 0,
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )
    if route_key == "supervisor_then_admin":
        service.create_assignment(
            {
                "approval_type": "duty_coverage_planned",
                "scope_type": "SITE",
                "scope_id": context["site_id"],
                "step_type": "ADMIN",
                "user_id": context["manager_id"],
                "assignment_role": "PRIMARY",
                "priority": 0,
                "effective_from": "2026-08-01",
            },
            actor=admin,
        )
    policy = service.create_policy(
        {
            "approval_type": "duty_coverage_planned",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "route_key": route_key,
            "sla_minutes": 240,
            "takeover_after_sla": True,
            "risk_rules": {},
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )
    service.activate_policy(policy["policy_key"], actor=admin)


def _pending_case(application, db_path, context):
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    leave_id = _insert_absent_leave(conn, context)
    conn.commit()
    conn.close()
    _enable_phase3(application, context["tenant_id"])
    with application.test_client() as client:
        _login(client, context)
        created = _create_from_leave(client, leave_id)
        assert created.status_code == 201
        case_key = created.get_json()["data"]["case"]["case_key"]
        _advance_to_pending(client, case_key, prefix="dc-l2")
    return case_key


def test_dc_l2_supervisor_primary_bridge_is_atomic_reload_safe_and_never_applies_roster(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    case_key = _pending_case(application, db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    _configure_supervisor_route(conn, context)
    adapter = DutyCoveragePlannedApprovalAdapter(
        conn, tenant_a, feature_enabled=True, identity_secret="dc-l2-routing-secret"
    )
    started = adapter.start(
        case_key, actor=_actor(context["manager_id"], tenant_a, "manager_operational")
    )
    task = started["task"]
    assert started["routed"] is True
    assert task["approval_type"] == "duty_coverage_planned"
    assert task["steps"][0]["step_type"] == "SUPERVISOR"
    assert task["steps"][0]["assigned_user_id"] == context["supervisor_id"]

    supervisor = _actor(
        context["supervisor_id"],
        tenant_a,
        "supervisor",
        "approval.workspace.view",
        "approval.routine.decide",
        "duty_coverage.approve",
    )
    projection = adapter.list_for_supervisor(actor=supervisor)
    assert projection == [
        {
            "task_key": task["task_key"],
            "approval_type": "duty_coverage_planned",
            "label": "Penggantian",
            "routing_status": "ACTIVE",
            "routing_revision": task["revision"],
            "domain_revision": task["domain_revision"],
            "scope": {"client_id": context["client_id"], "site_id": context["site_id"]},
            "duty_date": "2026-08-20",
            "case_key": case_key,
            "case_status": "PENDING_APPROVAL",
            "due_at": task["sla_due_at"],
            "action_available": True,
            "reload_safe": True,
        }
    ]
    with pytest.raises(ApprovalRoutingError) as denied:
        adapter.list_for_supervisor(
            actor=_actor(
                context["supervisor_id"],
                tenant_a,
                "supervisor",
                "approval.workspace.view",
                "approval.routine.decide",
            )
        )
    assert denied.value.code == "approval_permission_denied"
    with pytest.raises(ApprovalRoutingError) as cross_tenant:
        adapter.detail_for_supervisor(
            task["task_key"],
            actor=_actor(
                contexts[tenant_b]["employee_user_id"],
                tenant_b,
                "supervisor",
                "approval.workspace.view",
                "approval.routine.decide",
                "duty_coverage.approve",
            ),
        )
    assert cross_tenant.value.code == "approval_tenant_scope_denied"
    with pytest.raises(ApprovalRoutingError) as wrong_persona:
        adapter.decide(
            task["task_key"],
            decision="APPROVE",
            expected_routing_revision=task["revision"],
            expected_domain_revision=task["domain_revision"],
            request_key="dc-l2-wrong-persona-0001",
            actor=_actor(
                context["manager_id"],
                tenant_a,
                "manager_operational",
                "approval.workspace.view",
                "approval.routine.decide",
                "duty_coverage.approve",
            ),
        )
    assert wrong_persona.value.code == "approval_permission_denied"

    result = adapter.decide(
        task["task_key"],
        decision="APPROVE",
        expected_routing_revision=task["revision"],
        expected_domain_revision=task["domain_revision"],
        request_key="dc-l2-supervisor-approve-0001",
        actor=supervisor,
    )
    replay = adapter.decide(
        task["task_key"],
        decision="APPROVE",
        expected_routing_revision=task["revision"],
        expected_domain_revision=task["domain_revision"],
        request_key="dc-l2-supervisor-approve-0001",
        actor=supervisor,
    )
    conn.commit()

    assert result["ok"] is True
    assert replay["replayed"] is True
    routed = adapter.routing.repository.task(task["task_key"])
    assert routed["routing_status"] == "COMPLETED"
    assert routed["domain_status"] == "APPROVED"
    case = conn.execute(
        "SELECT status, approved_by_user_id FROM duty_coverage_cases WHERE case_key = ?",
        (case_key,),
    ).fetchone()
    assert tuple(case) == ("APPROVED", context["supervisor_id"])
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_rosters WHERE source_reference = ?", (case_key,)
    ).fetchone()[0] == 0
    assert conn.execute(
        "SELECT consistency_state FROM approval_instances WHERE task_key = ?", (task["task_key"],)
    ).fetchone()[0] == "CONSISTENT"
    case_id = conn.execute(
        "SELECT id FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()[0]
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_notification_outbox WHERE case_id = ?", (case_id,)
    ).fetchone()[0] == 2
    conn.close()


def test_dc_l2_feature_off_preserves_legacy_current_without_task_write(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key = _pending_case(application, db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    _configure_supervisor_route(conn, context)
    adapter = DutyCoveragePlannedApprovalAdapter(
        conn, tenant_a, feature_enabled=False, identity_secret="dc-l2-routing-secret"
    )
    result = adapter.start(
        case_key, actor=_actor(context["manager_id"], tenant_a, "manager_operational")
    )
    assert result == {
        "routed": False,
        "route_key": "legacy_current",
        "reason": "feature_disabled",
    }
    assert conn.execute(
        "SELECT COUNT(*) FROM approval_instances WHERE approval_type = 'duty_coverage_planned'"
    ).fetchone()[0] == 0
    assert conn.execute(
        "SELECT status FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()[0] == "PENDING_APPROVAL"
    conn.close()


def test_phase4_supervisor_then_admin_final_preserves_owner_until_terminal_step(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key = _pending_case(application, db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    _configure_supervisor_route(conn, context, route_key="supervisor_then_admin")
    adapter = DutyCoveragePlannedApprovalAdapter(
        conn, tenant_a, feature_enabled=True, identity_secret="phase4-routing-secret"
    )
    task = adapter.start(
        case_key, actor=_actor(context["manager_id"], tenant_a, "manager_operational")
    )["task"]
    supervisor = _actor(
        context["supervisor_id"], tenant_a, "supervisor",
        "approval.workspace.view", "approval.routine.decide", "duty_coverage.approve",
    )
    adapter.decide(
        task["task_key"], decision="APPROVE", expected_routing_revision=task["revision"],
        expected_domain_revision=task["domain_revision"], request_key="phase4-supervisor-0001",
        actor=supervisor,
    )
    after_supervisor = adapter.routing.repository.task(task["task_key"])
    assert after_supervisor["current_step_sequence"] == 2
    assert conn.execute(
        "SELECT status FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()[0] == "PENDING_APPROVAL"
    admin_actor = _actor(
        context["manager_id"], tenant_a, "manager_operational",
        "approval.routine.decide", "duty_coverage.approve",
    )
    result = adapter.decide(
        task["task_key"], decision="APPROVE",
        expected_routing_revision=after_supervisor["revision"],
        expected_domain_revision=after_supervisor["domain_revision"],
        request_key="phase4-admin-final-0001", actor=admin_actor,
    )
    conn.commit()
    assert result["ok"] is True
    assert adapter.routing.repository.task(task["task_key"])["routing_status"] == "COMPLETED"
    assert tuple(conn.execute(
        "SELECT status, approved_by_user_id FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()) == ("APPROVED", context["manager_id"])
    conn.close()
