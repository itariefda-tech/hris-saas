from __future__ import annotations

import sqlite3

from services.approval_routing import AbsenceCoverageRoutingService, SupervisorApprovalInbox
from tests.test_approval_routing_phase3_absence_coverage import (
    _coordinator_actor,
    _requester,
    _service,
    _setup,
)
from tests.test_duty_coverage_layered_dc_l2 import _actor
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app


def _supervisor_actor(context):
    return _actor(
        context["supervisor_id"],
        context["tenant_id"],
        "supervisor",
        "approval.workspace.view",
        "approval.routine.decide",
        "leave.approve",
    )


def test_phase3_supervisor_reads_sanitized_coordinator_bundle_after_replacement(
    duty_coverage_app,
):
    _, _db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, _, leave_id, fixtures = _setup(_db_path, context)
    try:
        service: AbsenceCoverageRoutingService = _service(conn, context)
        started = service.start(
            leave_id, request_key="phase3-dashboard-start", actor=_requester(context)
        )
        candidate = service.candidates(
            started["link_key"], actor=_coordinator_actor(context, coordinator), query="Available"
        )["candidates"][0]
        link = service.detail(started["link_key"])["link"]
        service.decide(
            started["link_key"],
            {
                "action": "APPROVE_WITH_REPLACEMENT",
                "candidate_key": candidate["candidate_key"],
                "freshness_token": candidate["freshness_token"],
                "consent_method": "phone",
                "consent_note": "Kandidat bersedia melalui telepon.",
                "expected_link_revision": link["revision"],
                "expected_routing_revision": link["routing_revision"],
                "request_key": "phase3-dashboard-coordinate-0001",
            },
            actor=_coordinator_actor(context, coordinator),
        )
        inbox = SupervisorApprovalInbox(conn, tenant_a, feature_enabled=True)
        task = inbox.list_for_supervisor(actor=_supervisor_actor(context))["tasks"][0]

        assert task["approval_type"] == "leave_absence"
        assert task["route_context"] == "after_coordinator"
        bundle = task["coordinator_bundle"]
        assert bundle["status"] == "COORDINATED"
        assert bundle["revision"] >= 2
        assert bundle["duty_date"] == "2026-08-20"
        assert bundle["route_key"] == "coordinator_then_supervisor"
        assert bundle["replacement_selected"] is True
        assert bundle["consent"]["recorded"] is True
        assert bundle["consent"]["method"] == "phone"
        assert bundle["consent"]["recorded_at"]
        assert bundle["coverage"]["case_present"] is True
        assert bundle["coverage"]["status"] == "PENDING_APPROVAL"
        assert bundle["coverage"]["revision"] >= 1
        assert bundle["escalation"] == {"active": False, "reason_code": None}
        assert bundle["guidance"] == "Kepala Regu telah menyelesaikan koordinasi; tinjau Leave dan Penggantian sesuai owner masing-masing."
        serialized = str(task)
        assert fixtures["available"]["email"] not in serialized
        assert "Kandidat bersedia melalui telepon." not in serialized
        assert "candidate_employee_id" not in serialized
    finally:
        conn.close()


def test_phase3_supervisor_sees_escalation_without_auto_rejecting_leave(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, _, leave_id, _fixtures = _setup(db_path, context)
    try:
        service = _service(conn, context)
        started = service.start(
            leave_id, request_key="phase3-dashboard-escalate-start", actor=_requester(context)
        )
        link = service.detail(started["link_key"])["link"]
        service.decide(
            started["link_key"],
            {
                "action": "ESCALATE_WITHOUT_REPLACEMENT",
                "reason_code": "NO_REPLACEMENT_AVAILABLE",
                "reason_note": "Tidak ada kandidat yang eligible.",
                "expected_link_revision": link["revision"],
                "expected_routing_revision": link["routing_revision"],
                "request_key": "phase3-dashboard-escalate-0001",
            },
            actor=_coordinator_actor(context, coordinator),
        )
        inbox = SupervisorApprovalInbox(conn, tenant_a, feature_enabled=True)
        task = inbox.list_for_supervisor(actor=_supervisor_actor(context))["tasks"][0]

        bundle = task["coordinator_bundle"]
        assert bundle["status"] == "ESCALATED_NO_REPLACEMENT"
        assert bundle["replacement_selected"] is False
        assert bundle["escalation"] == {
            "active": True,
            "reason_code": "NO_REPLACEMENT_AVAILABLE",
        }
        assert "Leave tidak ditolak otomatis" in bundle["guidance"]
        assert conn.execute(
            "SELECT status FROM leave_requests WHERE id = ?", (leave_id,)
        ).fetchone()[0] == "pending"
    finally:
        conn.close()
