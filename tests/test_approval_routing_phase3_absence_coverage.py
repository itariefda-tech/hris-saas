from __future__ import annotations

from pathlib import Path
import shutil
import sqlite3

import pytest

from services.approval_routing import (
    AbsenceCoverageRoutingService,
    ApprovalRoutingError,
    ApprovalRoutingService,
    CoordinatorResponsibilityService,
    ensure_phase3_schema,
)
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import _insert_absent_leave


def _actor(user_id, tenant_id, role, *permissions):
    return {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "role": role,
        "permissions": set(permissions),
    }


def _add_coordinator(conn, context):
    email = f"phase3-coordinator-{context['tenant_id']}@test.local"
    user = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier,
                          tenant_id, client_id, site_id, created_at)
        VALUES (?, 'Kepala Regu Phase 3', 'employee', 'hash', 1, 'enterprise',
                ?, ?, ?, CURRENT_TIMESTAMP)
        """,
        (email, context["tenant_id"], context["client_id"], context["site_id"]),
    )
    user_id = int(user.lastrowid)
    employee = conn.execute(
        """
        INSERT INTO employees(
          nik, name, email, no_hp, address, gender, status_nikah, is_active,
          tenant_id, client_id, site_id, created_at, updated_at
        ) VALUES (?, 'Kepala Regu Phase 3', ?, '080011112222', 'Test address',
                  'male', 'single', 1, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            f"COORD-{context['tenant_id']}",
            email,
            context["tenant_id"],
            context["client_id"],
            context["site_id"],
        ),
    )
    assignment = conn.execute(
        """
        INSERT INTO assignments(
          employee_id, employee_user_id, tenant_id, client_id, site_id, branch_id, job_title,
          start_date, status, created_at, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, 'Security Officer', '2026-01-01', 'ACTIVE',
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            int(employee.lastrowid),
            user_id,
            context["tenant_id"],
            context["client_id"],
            context["site_id"],
            context["site_id"],
        ),
    )
    return {
        "user_id": user_id,
        "employee_id": int(employee.lastrowid),
        "assignment_id": int(assignment.lastrowid),
        "email": email,
    }


def _configure_layered(conn, context, coordinator):
    enabled = ApprovalRoutingService(conn, context["tenant_id"], feature_enabled=True)
    admin = _actor(
        context["manager_id"],
        context["tenant_id"],
        "manager_operational",
        "approval.routing.manage",
    )
    enabled.create_assignment(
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
        actor=admin,
    )
    policy = enabled.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "route_key": "coordinator_then_supervisor",
            "sla_minutes": 240,
            "takeover_after_sla": True,
            "risk_rules": {"coverage_required_source": "canonical_roster"},
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )
    enabled.activate_policy(policy["policy_key"], actor=admin)
    responsibility = CoordinatorResponsibilityService(
        conn, context["tenant_id"], feature_enabled=True
    ).create(
        {
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "employee_id": coordinator["employee_id"],
            "user_id": coordinator["user_id"],
            "assignment_id": coordinator["assignment_id"],
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )
    return responsibility


def _configure_danru_final(conn, context, coordinator):
    enabled = ApprovalRoutingService(conn, context["tenant_id"], feature_enabled=True)
    admin = _actor(
        context["manager_id"], context["tenant_id"], "manager_operational",
        "approval.routing.manage",
    )
    policy = enabled.create_policy(
        {
            "approval_type": "leave_absence",
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "route_key": "coordinator_primary",
            "sla_minutes": 240,
            "takeover_after_sla": True,
            "risk_rules": {"coverage_required_source": "canonical_roster"},
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )
    enabled.activate_policy(policy["policy_key"], actor=admin)
    return CoordinatorResponsibilityService(
        conn, context["tenant_id"], feature_enabled=True
    ).create(
        {
            "scope_type": "SITE",
            "scope_id": context["site_id"],
            "employee_id": coordinator["employee_id"],
            "user_id": coordinator["user_id"],
            "assignment_id": coordinator["assignment_id"],
            "effective_from": "2026-08-01",
        },
        actor=admin,
    )


def _setup(db_path, context):
    _, candidates = _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    coordinator = _add_coordinator(conn, context)
    responsibility = _configure_layered(conn, context, coordinator)
    leave_id = _insert_absent_leave(conn, context)
    conn.commit()
    return conn, coordinator, responsibility, leave_id, candidates


def _service(conn, context):
    return AbsenceCoverageRoutingService(
        conn,
        context["tenant_id"],
        feature_enabled=True,
        identity_secret="phase3-absence-coverage-secret",
    )


def _requester(context):
    return _actor(
        context["employee_user_id"], context["tenant_id"], "employee"
    )


def _coordinator_actor(context, coordinator):
    return _actor(
        coordinator["user_id"],
        context["tenant_id"],
        "employee",
        "approval.routine.decide",
        "leave.approve",
    )


def test_phase3_schema_is_additive_idempotent_immutable_and_default_empty(
    duty_coverage_app, tmp_path
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    ensure_phase3_schema(conn)
    tables = {
        row["name"]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name IN "
            "('duty_coverage_coordinator_assignments','leave_duty_coverage_links','leave_duty_coverage_link_events')"
        )
    }
    assert tables == {
        "duty_coverage_coordinator_assignments",
        "leave_duty_coverage_links",
        "leave_duty_coverage_link_events",
    }
    assert all(
        conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 0
        for table in tables
    )
    assert conn.execute("SELECT COUNT(*) FROM approval_routing_policies").fetchone()[0] == 0
    leave_columns = {row["name"] for row in conn.execute("PRAGMA table_info(leave_requests)")}
    assert {"request_kind", "approval_reference", "approval_revision"}.issubset(leave_columns)
    assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []

    coordinator = _add_coordinator(conn, contexts[tenant_a])
    responsibility = _configure_layered(conn, contexts[tenant_a], coordinator)
    leave_id = _insert_absent_leave(conn, contexts[tenant_a])
    conn.commit()
    service = _service(conn, contexts[tenant_a])
    started = service.start(
        leave_id, request_key="phase3-schema-start", actor=_requester(contexts[tenant_a])
    )
    conn.commit()
    event_id = conn.execute(
        "SELECT id FROM leave_duty_coverage_link_events WHERE link_id = "
        "(SELECT id FROM leave_duty_coverage_links WHERE link_key = ?)",
        (started["link_key"],),
    ).fetchone()[0]
    with pytest.raises(sqlite3.IntegrityError, match="immutable"):
        conn.execute(
            "UPDATE leave_duty_coverage_link_events SET event_type = 'TAMPERED' WHERE id = ?",
            (event_id,),
        )
    conn.rollback()
    with pytest.raises(sqlite3.IntegrityError, match="cannot be deleted"):
        conn.execute(
            "DELETE FROM duty_coverage_coordinator_assignments WHERE id = ?",
            (responsibility["id"],),
        )
    conn.rollback()

    backup_path = tmp_path / "phase3-backup.db"
    backup = sqlite3.connect(backup_path)
    conn.backup(backup)
    backup.close()
    restored_path = tmp_path / "phase3-restored.db"
    shutil.copy2(backup_path, restored_path)
    restored = sqlite3.connect(restored_path)
    assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert restored.execute(
        "SELECT COUNT(*) FROM leave_duty_coverage_links"
    ).fetchone()[0] == 1
    restored.close()
    conn.close()
    assert Path("migrations/20260817_approval_routing_phase3.sql").is_file()


def test_phase3_start_is_exactly_once_and_preserves_owner_state(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, _, leave_id, _ = _setup(db_path, context)
    service = _service(conn, context)
    before_roster = dict(
        conn.execute("SELECT * FROM employee_rosters WHERE id = ?", (context["roster_id"],)).fetchone()
    )
    result = service.start(
        leave_id, request_key="phase3-start-once", actor=_requester(context)
    )
    replay = service.start(
        leave_id, request_key="phase3-start-retry", actor=_requester(context)
    )
    conn.commit()
    assert result["coverage_required"] is True
    assert result["case_key"]
    assert replay["replayed"] is True
    assert conn.execute("SELECT COUNT(*) FROM leave_duty_coverage_links").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM duty_coverage_cases").fetchone()[0] == 1
    assert conn.execute("SELECT COUNT(*) FROM approval_instances").fetchone()[0] == 1
    leave = conn.execute("SELECT * FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()
    assert leave["status"] == "pending"
    assert leave["approval_reference"].startswith("leave_")
    assert int(leave["approval_revision"]) == 1
    assert dict(conn.execute("SELECT * FROM employee_rosters WHERE id = ?", (context["roster_id"],)).fetchone()) == before_roster
    detail = service.detail(result["link_key"])
    assert detail["reload_safe"] is True
    assert detail["link"]["status"] == "PENDING_COORDINATOR"
    assert detail["link"]["routing_status"] == "ACTIVE"
    assert coordinator["user_id"] == detail["link"]["coordinator_user_id"]
    conn.close()


def test_phase3_coordinator_selects_canonical_replacement_and_advances_atomically(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, _, leave_id, fixtures = _setup(db_path, context)
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="phase3-flow-start", actor=_requester(context)
    )
    actor = _coordinator_actor(context, coordinator)
    preview = service.candidates(started["link_key"], actor=actor, query="Available")
    assert preview["read_only"] is True
    assert len(preview["candidates"]) == 1
    candidate = preview["candidates"][0]
    detail = service.detail(started["link_key"])["link"]
    result = service.decide(
        started["link_key"],
        {
            "action": "APPROVE_WITH_REPLACEMENT",
            "candidate_key": candidate["candidate_key"],
            "freshness_token": candidate["freshness_token"],
            "consent_method": "phone",
            "consent_note": "Kandidat bersedia melalui telepon.",
            "expected_link_revision": detail["revision"],
            "expected_routing_revision": detail["routing_revision"],
            "request_key": "phase3-flow-decision",
        },
        actor=actor,
    )
    replay = service.decide(
        started["link_key"],
        {
            "action": "APPROVE_WITH_REPLACEMENT",
            "candidate_key": candidate["candidate_key"],
            "freshness_token": candidate["freshness_token"],
            "consent_method": "phone",
            "consent_note": "Kandidat bersedia melalui telepon.",
            "expected_link_revision": detail["revision"],
            "expected_routing_revision": detail["routing_revision"],
            "request_key": "phase3-flow-decision",
        },
        actor=actor,
    )
    conn.commit()
    assert result["link_status"] == "COORDINATED"
    assert result["duty_coverage_status"] == "PENDING_APPROVAL"
    assert result["leave_status"] == "pending"
    assert result["routing"]["next_action"] == "WAITING_NEXT_STEP"
    assert replay["replayed"] is True
    assert result["notification_outbox"]["inserted"] == 3
    linked = conn.execute(
        "SELECT * FROM leave_duty_coverage_links WHERE link_key = ?", (started["link_key"],)
    ).fetchone()
    assert linked["candidate_employee_id"] == fixtures["available"]["employee_id"]
    assert linked["candidate_assignment_id"] == fixtures["available"]["assignment_id"]
    assert len(linked["candidate_checksum"]) == 64
    assert linked["consent_method"] == "phone"
    case = conn.execute(
        "SELECT * FROM duty_coverage_cases WHERE id = ?", (linked["duty_coverage_case_id"],)
    ).fetchone()
    assert case["status"] == "PENDING_APPROVAL"
    assert case["replacement_employee_id"] == fixtures["available"]["employee_id"]
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_notification_outbox WHERE case_id = ?",
        (linked["duty_coverage_case_id"],),
    ).fetchone()[0] == 3
    assert conn.execute("SELECT status FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()[0] == "pending"
    assert conn.execute(
        "SELECT status FROM approval_steps WHERE instance_id = ? AND sequence = 1",
        (linked["approval_instance_id"],),
    ).fetchone()[0] == "APPROVED"
    assert conn.execute(
        "SELECT status FROM approval_steps WHERE instance_id = ? AND sequence = 2",
        (linked["approval_instance_id"],),
    ).fetchone()[0] == "PENDING"
    conn.close()


def test_phase3_candidate_failure_rolls_back_without_false_success(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, _, leave_id, _ = _setup(db_path, context)
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="phase3-failure-start", actor=_requester(context)
    )
    detail = service.detail(started["link_key"])["link"]
    before_events = conn.execute("SELECT COUNT(*) FROM duty_coverage_events").fetchone()[0]
    with pytest.raises(Exception) as error:
        service.decide(
            started["link_key"],
            {
                "action": "APPROVE_WITH_REPLACEMENT",
                "candidate_key": "dc_candidate_invalid-but-bounded",
                "freshness_token": "dc_freshness_invalid-but-bounded",
                "consent_method": "phone",
                "consent_note": "Tidak boleh tersimpan.",
                "expected_link_revision": detail["revision"],
                "expected_routing_revision": detail["routing_revision"],
                "request_key": "phase3-failure-decision",
            },
            actor=_coordinator_actor(context, coordinator),
        )
    assert getattr(error.value, "code", "") in {
        "coverage_candidate_identity_invalid",
        "coverage_candidate_not_found",
    }
    linked = conn.execute(
        "SELECT * FROM leave_duty_coverage_links WHERE link_key = ?", (started["link_key"],)
    ).fetchone()
    case = conn.execute(
        "SELECT * FROM duty_coverage_cases WHERE id = ?", (linked["duty_coverage_case_id"],)
    ).fetchone()
    assert linked["status"] == "PENDING_COORDINATOR"
    assert int(linked["revision"]) == 1
    assert case["status"] == "DRAFT"
    assert case["replacement_employee_id"] is None
    assert conn.execute("SELECT COUNT(*) FROM duty_coverage_events").fetchone()[0] == before_events
    assert conn.execute(
        "SELECT status FROM approval_steps WHERE instance_id = ? AND sequence = 1",
        (linked["approval_instance_id"],),
    ).fetchone()[0] == "PENDING"
    assert conn.execute("SELECT status FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()[0] == "pending"
    conn.close()


@pytest.mark.parametrize(
    ("action", "expected_link", "expected_leave", "expected_case"),
    [
        ("REJECT", "REJECTED", "rejected", "CANCELLED"),
        (
            "ESCALATE_WITHOUT_REPLACEMENT",
            "ESCALATED_NO_REPLACEMENT",
            "pending",
            "DRAFT",
        ),
    ],
)
def test_phase3_reject_or_escalate_has_explicit_separate_owner_outcome(
    duty_coverage_app, action, expected_link, expected_leave, expected_case
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, _, leave_id, _ = _setup(db_path, context)
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key=f"phase3-{action.lower()}-start", actor=_requester(context)
    )
    detail = service.detail(started["link_key"])["link"]
    result = service.decide(
        started["link_key"],
        {
            "action": action,
            "reason_code": "NO_REPLACEMENT_AVAILABLE" if action.startswith("ESCALATE") else "REQUEST_INVALID",
            "reason_note": "Tidak ada kandidat yang dapat memenuhi duty ini.",
            "expected_link_revision": detail["revision"],
            "expected_routing_revision": detail["routing_revision"],
            "request_key": f"phase3-{action.lower()}-decision",
        },
        actor=_coordinator_actor(context, coordinator),
    )
    conn.commit()
    assert result["link_status"] == expected_link
    assert result["leave_status"] == expected_leave
    assert result["duty_coverage_status"] == expected_case
    assert result["routing"]["next_action"] == (
        "COMPLETED" if action == "REJECT" else "WAITING_NEXT_STEP"
    )
    conn.close()


def test_phase3_material_change_invalidates_link_task_and_coverage(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, _, leave_id, _ = _setup(db_path, context)
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="phase3-invalidate-start", actor=_requester(context)
    )
    conn.execute(
        "UPDATE leave_requests SET reason = 'Material changed', approval_revision = approval_revision + 1 WHERE id = ?",
        (leave_id,),
    )
    result = service.invalidate_if_material_changed(
        started["link_key"], actor=_coordinator_actor(context, coordinator)
    )
    conn.commit()
    assert result["invalidated"] is True
    detail = result["link"]
    assert detail["status"] == "INVALIDATED"
    assert detail["routing_status"] == "INVALIDATED"
    assert detail["duty_coverage_status"] == "CANCELLED"
    assert conn.execute("SELECT status FROM leave_requests WHERE id = ?", (leave_id,)).fetchone()[0] == "pending"
    conn.close()


def test_phase3_tenant_scope_overlap_expiry_and_self_decision_denials(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, responsibility, leave_id, _ = _setup(db_path, context)
    admin = _actor(
        context["manager_id"], tenant_a, "manager_operational", "approval.routing.manage"
    )
    responsibilities = CoordinatorResponsibilityService(conn, tenant_a, feature_enabled=True)
    with pytest.raises(ApprovalRoutingError) as overlap:
        responsibilities.create(
            {
                "scope_type": "SITE",
                "scope_id": context["site_id"],
                "employee_id": coordinator["employee_id"],
                "user_id": coordinator["user_id"],
                "assignment_id": coordinator["assignment_id"],
                "effective_from": "2026-08-10",
            },
            actor=admin,
        )
    assert overlap.value.code == "approval_assignment_ambiguous"
    foreign = contexts[tenant_b]
    with pytest.raises(ApprovalRoutingError) as cross_tenant:
        responsibilities.create(
            {
                "scope_type": "SITE",
                "scope_id": context["site_id"],
                "employee_id": foreign["employee_id"],
                "user_id": foreign["employee_user_id"],
                "assignment_id": 999999,
                "effective_from": "2026-08-01",
            },
            actor=admin,
        )
    assert cross_tenant.value.code == "approval_assignment_required"

    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="phase3-security-start", actor=_requester(context)
    )
    conn.execute(
        "UPDATE duty_coverage_coordinator_assignments SET effective_to = '2026-08-19' WHERE id = ?",
        (responsibility["id"],),
    )
    with pytest.raises(ApprovalRoutingError) as expired:
        service.candidates(
            started["link_key"], actor=_coordinator_actor(context, coordinator)
        )
    assert expired.value.code == "approval_assignment_required"
    conn.rollback()

    conn.execute(
        "UPDATE leave_requests SET employee_user_id = ? WHERE id = ?",
        (coordinator["user_id"], leave_id),
    )
    conn.execute(
        "UPDATE approval_instances SET requester_user_id = ? WHERE domain_reference = "
        "(SELECT approval_reference FROM leave_requests WHERE id = ?)",
        (coordinator["user_id"], leave_id),
    )
    with pytest.raises(ApprovalRoutingError) as self_decision:
        service.candidates(
            started["link_key"], actor=_coordinator_actor(context, coordinator)
        )
    assert self_decision.value.code == "approval_self_decision_denied"
    conn.close()


def test_phase3_feature_off_and_non_coordinator_policy_write_nothing(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    leave_id = _insert_absent_leave(conn, context)
    conn.commit()
    before = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in (
            "approval_instances",
            "duty_coverage_cases",
            "leave_duty_coverage_links",
            "leave_duty_coverage_link_events",
        )
    }
    disabled = AbsenceCoverageRoutingService(
        conn,
        tenant_a,
        feature_enabled=False,
        identity_secret="phase3-disabled-secret",
    )
    result = disabled.start(
        leave_id, request_key="phase3-disabled-start", actor=_requester(context)
    )
    after = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in before
    }
    assert result == {
        "routed": False,
        "route_key": "legacy_current",
        "reason": "feature_disabled",
    }
    assert after == before
    assert conn.execute(
        "SELECT approval_reference FROM leave_requests WHERE id = ?", (leave_id,)
    ).fetchone()[0] is None
    conn.close()


def test_dc_l3_coordinator_cannot_select_self_as_canonical_replacement(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn, coordinator, responsibility, leave_id, fixtures = _setup(db_path, context)
    candidate = fixtures["available"]
    conn.execute(
        """
        UPDATE duty_coverage_coordinator_assignments
        SET employee_id = ?, user_id = ?, assignment_id = ?
        WHERE id = ?
        """,
        (
            candidate["employee_id"],
            candidate["user_id"],
            candidate["assignment_id"],
            responsibility["id"],
        ),
    )
    conn.commit()
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="dc-l3-self-replacement-start", actor=_requester(context)
    )
    actor = _actor(
        candidate["user_id"],
        tenant_a,
        "employee",
        "approval.routine.decide",
        "leave.approve",
    )
    preview = service.candidates(started["link_key"], actor=actor, query="Available")
    selected = preview["candidates"][0]
    detail = service.detail(started["link_key"])["link"]
    with pytest.raises(ApprovalRoutingError) as denied:
        service.decide(
            started["link_key"],
            {
                "action": "APPROVE_WITH_REPLACEMENT",
                "candidate_key": selected["candidate_key"],
                "freshness_token": selected["freshness_token"],
                "consent_method": "phone",
                "consent_note": "Tidak boleh tersimpan.",
                "expected_link_revision": detail["revision"],
                "expected_routing_revision": detail["routing_revision"],
                "request_key": "dc-l3-self-replacement-decision",
            },
            actor=actor,
        )
    assert denied.value.code == "approval_separation_of_duties_denied"
    link = conn.execute(
        "SELECT status, revision FROM leave_duty_coverage_links WHERE link_key = ?",
        (started["link_key"],),
    ).fetchone()
    assert tuple(link) == ("PENDING_COORDINATOR", 1)
    assert conn.execute(
        "SELECT status FROM leave_requests WHERE id = ?", (leave_id,)
    ).fetchone()[0] == "pending"
    conn.close()


def test_batch1_danru_final_route_commits_leave_without_second_approver(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    coordinator = _add_coordinator(conn, context)
    responsibility = _configure_danru_final(conn, context, coordinator)
    leave_id = _insert_absent_leave(conn, context)
    conn.execute(
        "DELETE FROM employee_rosters WHERE tenant_id = ? AND employee_id = ? AND roster_date = '2026-08-20'",
        (tenant_a, context["employee_id"]),
    )
    conn.commit()
    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="batch1-danru-final-start", actor=_requester(context)
    )
    assert started["routed"] is True
    detail = service.detail(started["link_key"])["link"]
    assert detail["route_key_snapshot"] == "coordinator_primary"
    actor = _coordinator_actor(context, coordinator)
    decided = service.decide(
        started["link_key"],
        {
            "action": "APPROVE_NO_COVERAGE",
            "expected_link_revision": detail["revision"],
            "expected_routing_revision": detail["routing_revision"],
            "request_key": "batch1-danru-final-decision",
        },
        actor=actor,
    )
    assert decided["leave_status"] == "approved"
    assert decided["routing"]["next_action"] == "COMPLETED"
    task = ApprovalRoutingService(
        conn, tenant_a, feature_enabled=True
    ).repository.task(started["task_key"])
    assert task["routing_status"] == "COMPLETED"
    assert len(task["steps"]) == 1
    assert task["steps"][0]["step_type"] == "COORDINATOR"
    assert task["steps"][0]["decided_by_user_id"] == coordinator["user_id"]
    assert int(detail["coordinator_responsibility_id"]) == int(responsibility["id"])
    conn.close()


def test_batch1_danru_final_route_applies_replacement_roster_atomically(
    duty_coverage_app,
):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _, candidates = _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    ensure_phase3_schema(conn)
    coordinator = _add_coordinator(conn, context)
    _configure_danru_final(conn, context, coordinator)
    leave_id = _insert_absent_leave(conn, context)
    conn.commit()

    service = _service(conn, context)
    started = service.start(
        leave_id, request_key="batch1-danru-coverage-start", actor=_requester(context)
    )
    actor = _coordinator_actor(context, coordinator)
    preview = service.candidates(started["link_key"], actor=actor, query="Available")
    candidate = preview["candidates"][0]
    detail = service.detail(started["link_key"])["link"]
    decided = service.decide(
        started["link_key"],
        {
            "action": "APPROVE_WITH_REPLACEMENT",
            "candidate_key": candidate["candidate_key"],
            "freshness_token": candidate["freshness_token"],
            "consent_method": "phone",
            "consent_note": "Pengganti bersedia melalui telepon.",
            "expected_link_revision": detail["revision"],
            "expected_routing_revision": detail["routing_revision"],
            "request_key": "batch1-danru-coverage-decision",
        },
        actor=actor,
    )
    conn.commit()

    assert decided["leave_status"] == "approved"
    assert decided["link_status"] == "COMPLETED"
    assert decided["duty_coverage_status"] == "APPLIED"
    replacement = candidates["available"]
    roster = conn.execute(
        """
        SELECT * FROM employee_rosters
        WHERE tenant_id = ? AND employee_id = ? AND roster_date = '2026-08-20'
        """,
        (tenant_a, replacement["employee_id"]),
    ).fetchone()
    assert roster is not None
    assert roster["source"] == "duty_coverage"
    assert roster["source_reference"] == started["case_key"]
    assert conn.execute(
        "SELECT status FROM leave_duty_coverage_links WHERE link_key = ?",
        (started["link_key"],),
    ).fetchone()[0] == "COMPLETED"
    conn.close()
