from __future__ import annotations

import sqlite3

import pytest

from services.approval_routing import (
    ApprovalRoutingError,
    ApprovalRoutingService,
    DutyCoveragePlannedApprovalAdapter,
    LeaveAbsenceApprovalAdapter,
    SupervisorApprovalInbox,
    ensure_phase3_schema,
)
from tests.test_duty_coverage_layered_dc_l2 import (
    _actor,
    _configure_supervisor_route,
    _pending_case,
)
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_duty_coverage_phase3_planned import _insert_absent_leave


def _supervisor_actor(context, *permissions):
    return _actor(
        context["supervisor_id"], context["tenant_id"], "supervisor", *permissions
    )


def _manager_actor(context, *permissions):
    return _actor(
        context["manager_id"],
        context["tenant_id"],
        "manager_operational",
        *permissions,
    )


def _start_direct_leave_task(conn, context):
    leave_id = _insert_absent_leave(conn, context)
    leave_adapter = LeaveAbsenceApprovalAdapter(conn, context["tenant_id"])
    leave = leave_adapter.prepare_reference(leave_id)
    routing = ApprovalRoutingService(conn, context["tenant_id"], feature_enabled=True)
    manager = _manager_actor(context, "approval.routing.manage")
    routing.create_assignment(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "step_type": "SUPERVISOR",
            "user_id": context["supervisor_id"],
            "assignment_role": "PRIMARY",
            "priority": 0,
            "effective_from": "2026-08-01",
        },
        actor=manager,
    )
    policy = routing.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "route_key": "supervisor_primary",
            "sla_minutes": 240,
            "takeover_after_sla": True,
            "risk_rules": {},
            "effective_from": "2026-08-01",
        },
        actor=manager,
    )
    routing.activate_policy(policy["policy_key"], actor=manager)
    return routing.create_instance(
        approval_type="leave_absence",
        domain_reference=str(leave["approval_reference"]),
        domain_status="pending",
        domain_revision=int(leave["approval_revision"]),
        material_payload=leave_adapter.material(leave),
        on_date=str(leave["date_from"]),
        actor=manager,
        requester_user_id=int(leave["employee_user_id"]),
        client_id=int(leave["client_id"]),
        site_id=int(leave["site_id"]),
    )["task"]


def _start_coverage_task(application, db_path, context):
    case_key = _pending_case(application, db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    _configure_supervisor_route(conn, context)
    adapter = DutyCoveragePlannedApprovalAdapter(
        conn,
        context["tenant_id"],
        feature_enabled=True,
        identity_secret="phase1-supervisor-inbox-secret",
    )
    task = adapter.start(
        case_key,
        actor=_manager_actor(context),
    )["task"]
    conn.commit()
    return conn, task


def test_phase1_supervisor_inbox_projects_direct_leave_and_coverage_minimally(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_phase3_schema(conn)
        leave_task = _start_direct_leave_task(conn, context)
        conn.commit()
    finally:
        conn.close()

    coverage_conn, coverage_task = _start_coverage_task(application, db_path, context)
    try:
        inbox = SupervisorApprovalInbox(coverage_conn, tenant_a, feature_enabled=True)
        actor = _supervisor_actor(
            context,
            "approval.workspace.view",
            "approval.routine.decide",
            "leave.approve",
            "duty_coverage.approve",
        )

        result = inbox.list_for_supervisor(actor=actor)

        assert {item["task_key"] for item in result["tasks"]} == {
            leave_task["task_key"],
            coverage_task["task_key"],
        }
        by_type = {item["approval_type"]: item for item in result["tasks"]}
        leave = by_type["leave_absence"]
        coverage = by_type["duty_coverage_planned"]
        assert leave["owner"] == "leave"
        assert leave["label"] == "Izin Tidak Masuk"
        assert leave["route_context"] == "direct"
        assert leave["summary"] == {
            "request_kind": "permission",
            "coverage_linked": False,
        }
        assert leave["workflow"] == {
            "blocked": False,
            "delegated": False,
            "taken_over": False,
        }
        assert leave["timeline"]
        assert coverage["owner"] == "duty_coverage"
        assert coverage["label"] == "Penggantian"
        assert coverage["summary"]["replacement_selected"] is True
        assert {"reason", "employee_email", "replacement_employee_id", "original_roster_id"}.isdisjoint(
            set(leave) | set(coverage)
        )
        assert inbox.detail_for_supervisor(leave_task["task_key"], actor=actor) == leave
        filtered = inbox.list_for_supervisor(
            actor=actor,
            approval_type="leave_absence",
            client_id=context["client_id"],
            site_id=context["site_id"],
            sla_state="ALL",
            limit=1,
        )
        assert [item["task_key"] for item in filtered["tasks"]] == [leave_task["task_key"]]
        assert inbox.list_for_supervisor(
            actor=actor, site_id=context["site_id"] + 1
        )["tasks"] == []
    finally:
        coverage_conn.close()


def test_phase1_supervisor_inbox_filters_domain_permission_and_fails_closed(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        ensure_phase3_schema(conn)
        leave_task = _start_direct_leave_task(conn, context)
        conn.commit()
    finally:
        conn.close()

    coverage_conn, coverage_task = _start_coverage_task(application, db_path, context)
    try:
        inbox = SupervisorApprovalInbox(coverage_conn, tenant_a, feature_enabled=True)
        leave_only_actor = _supervisor_actor(
            context,
            "approval.workspace.view",
            "approval.routine.decide",
            "leave.approve",
        )

        result = inbox.list_for_supervisor(actor=leave_only_actor)

        assert [item["task_key"] for item in result["tasks"]] == [leave_task["task_key"]]
        with pytest.raises(ApprovalRoutingError) as denied:
            inbox.detail_for_supervisor(coverage_task["task_key"], actor=leave_only_actor)
        assert denied.value.code == "approval_permission_denied"
        with pytest.raises(ApprovalRoutingError) as unknown_type:
            inbox.list_for_supervisor(actor=leave_only_actor, approval_type="payroll_final")
        assert unknown_type.value.code == "approval_task_not_found"
        with pytest.raises(ApprovalRoutingError) as invalid_status:
            inbox.list_for_supervisor(actor=leave_only_actor, routing_status="COMPLETED")
        assert invalid_status.value.code == "approval_invalid_payload"
        with pytest.raises(ApprovalRoutingError) as invalid_scope:
            inbox.list_for_supervisor(actor=leave_only_actor, site_id=0)
        assert invalid_scope.value.code == "approval_invalid_payload"
    finally:
        coverage_conn.close()
