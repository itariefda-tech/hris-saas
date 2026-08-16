from __future__ import annotations

import json
import sqlite3

import pytest

import app as presensi
from services.duty_coverage import DutyCoverageApplyService
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import (
    _advance_to_pending,
    _candidate_preview,
    _create_from_leave,
    _decision,
    _enable_phase3,
    _insert_absent_leave,
    _json_post,
)


def _setup_approved(application, db_path, context, *, candidate_query="Available"):
    _, candidates = _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    leave_id = _insert_absent_leave(conn, context, status="approved")
    conn.commit()
    conn.close()
    _enable_phase3(application, context["tenant_id"])
    with application.test_client() as client:
        _login(client, context)
        created = _create_from_leave(
            client, leave_id, request_key=f"phase4-{candidate_query.lower()}-create"
        )
        assert created.status_code == 201
        case_key = created.get_json()["data"]["case"]["case_key"]
        _advance_to_pending(
            client,
            case_key,
            candidate_query=candidate_query,
            prefix=f"phase4-{candidate_query.lower()}",
        )
        approved = _decision(
            client,
            case_key,
            5,
            "approve",
            f"phase4-{candidate_query.lower()}-approve",
        )
        assert approved.status_code == 200
        data = approved.get_json()["data"]
        assert data["case"]["status"] == "APPROVED"
        assert data["leave"]["ready_for_apply"] is True
    return case_key, data, leave_id, candidates


def _apply(client, case_key, revision, freshness, request_key):
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/apply",
        {
            "expected_revision": revision,
            "candidate_freshness_token": freshness,
            "request_key": request_key,
        },
    )


def _owner_snapshot(conn):
    tables = (
        "assignments",
        "leave_requests",
        "attendance_events",
        "attendance_calculations",
        "attendance",
        "timesheets",
        "overtime_requests",
        "payroll",
        "notifications",
    )
    return {
        table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")]
        for table in tables
    }


def test_phase4_insert_apply_is_atomic_idempotent_and_attendance_reads_canonical_roster(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, candidates = _setup_approved(application, db_path, context)
    freshness = approved["candidate"]["freshness_token"]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    original_before = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?", (context["roster_id"],)
        ).fetchone()
    )
    owners_before = _owner_snapshot(conn)
    roster_count_before = conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]
    conn.close()

    endpoint_key = "phase4-apply-insert-0001"
    with application.test_client() as client:
        _login(client, contexts[tenant_b])
        foreign = _apply(client, case_key, 6, freshness, endpoint_key)
        assert foreign.status_code == 404
        _login(
            client,
            context,
            role="admin_asistent",
            user_id=context["assistant_id"],
            email="duty-assistant@test.local",
        )
        denied = _apply(client, case_key, 6, freshness, endpoint_key)
        assert denied.status_code == 403
        _login(client, context)
        applied = _apply(client, case_key, 6, freshness, endpoint_key)
        assert applied.status_code == 200
        data = applied.get_json()["data"]
        assert data["case"]["status"] == "APPLIED"
        assert data["case"]["revision"] == 8
        assert data["canonical_source"] == "employee_rosters"
        assert data["idempotent_replay"] is False
        replay = _apply(client, case_key, 6, freshness, endpoint_key)
        assert replay.status_code == 200
        assert replay.get_json()["data"]["idempotent_replay"] is True
        competing = _apply(client, case_key, 6, freshness, "phase4-other-tab-0001")
        assert competing.status_code == 409
        assert competing.get_json()["code"] == "coverage_stale_revision"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()
    )
    roster = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?",
            (case["replacement_roster_id"],),
        ).fetchone()
    )
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == roster_count_before + 1
    assert dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?", (context["roster_id"],)
        ).fetchone()
    ) == original_before
    assert _owner_snapshot(conn) == owners_before
    assert roster["employee_id"] == candidates["available"]["employee_id"]
    assert roster["employee_user_id"] == candidates["available"]["user_id"]
    assert roster["assignment_id"] == candidates["available"]["assignment_id"]
    assert roster["assignment_id"] != original_before.get("assignment_id")
    assert roster["site_id"] == context["site_id"]
    assert roster["shift_id"] == context["shift_id"]
    assert roster["source"] == "duty_coverage"
    assert roster["source_reference"] == case_key
    assert roster["status"] == "scheduled"
    assert json.loads(roster["work_mode_policy_snapshot"])["key"] == "ONSITE"
    assert json.loads(case["replacement_before_snapshot_json"]) == {"state": "absent"}
    assert json.loads(case["replacement_after_snapshot_json"])["id"] == roster["id"]
    events = [
        row[0]
        for row in conn.execute(
            "SELECT event_type FROM duty_coverage_events WHERE case_id = ? ORDER BY id",
            (case["id"],),
        ).fetchall()
    ]
    assert events[-3:] == ["APPLY_CLAIMED", "ROSTER_CREATED", "PLANNED_APPLIED"]
    assert events.count("PLANNED_APPLIED") == 1
    conn.close()

    plan = presensi._resolve_employee_work_plan(
        candidates["available"]["user_id"], "2026-08-20"
    )
    assert plan["source"] == "roster"
    assert plan["ready"] is True
    assert plan["assignment_id"] == candidates["available"]["assignment_id"]
    assert plan["shift_id"] == context["shift_id"]
    assert plan["work_mode"] == "ONSITE"

    app_conn = presensi._db_connect()
    night_shift_id = app_conn.execute(
        "SELECT id FROM shifts WHERE tenant_id = ? AND code = 'DC-NIGHT'",
        (tenant_a,),
    ).fetchone()[0]
    app_conn.close()
    actor = presensi.User(
        id=context["manager_id"],
        email=context["manager_email"],
        role="manager_operational",
        tenant_id=tenant_a,
        tier="enterprise",
    )
    with pytest.raises(ValueError, match="existing"):
        presensi._upsert_employee_roster(
            {
                **roster,
                "shift_id": night_shift_id,
                "source": "bulk",
            },
            actor,
        )
    verify = sqlite3.connect(db_path)
    assert verify.execute(
        "SELECT shift_id FROM employee_rosters WHERE id = ?", (roster["id"],)
    ).fetchone()[0] == context["shift_id"]
    verify.close()


def test_phase4_unlocked_off_day_is_transformed_in_place_with_before_after_evidence(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, candidates = _setup_approved(
        application, db_path, context, candidate_query="OffDay"
    )
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    off_day_before = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE employee_id = ? AND roster_date = '2026-08-20'",
            (candidates["off_day"]["employee_id"],),
        ).fetchone()
    )
    count_before = conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]
    conn.close()
    with application.test_client() as client:
        _login(client, context)
        applied = _apply(
            client,
            case_key,
            6,
            approved["candidate"]["freshness_token"],
            "phase4-apply-offday-0001",
        )
    assert applied.status_code == 200
    result = applied.get_json()["data"]
    assert result["replacement_roster"]["id"] == off_day_before["id"]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == count_before
    case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()
    )
    after = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?", (off_day_before["id"],)
        ).fetchone()
    )
    before_snapshot = json.loads(case["replacement_before_snapshot_json"])
    after_snapshot = json.loads(case["replacement_after_snapshot_json"])
    assert before_snapshot["id"] == after_snapshot["id"] == off_day_before["id"]
    assert before_snapshot["shift_id"] == off_day_before["shift_id"]
    assert after_snapshot["shift_id"] == context["shift_id"]
    assert after["source"] == "duty_coverage"
    assert after["source_reference"] == case_key
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE case_id = ? AND event_type = 'OFF_DAY_ROSTER_REPLACED'",
        (case["id"],),
    ).fetchone()[0] == 1
    conn.close()


def test_phase4_revalidation_blocks_attendance_leave_stale_candidate_and_locked_offday(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, leave_id, candidates = _setup_approved(application, db_path, context)
    freshness = approved["candidate"]["freshness_token"]
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        INSERT INTO attendance_events(
            idempotency_key, tenant_id, employee_id, employee_user_id,
            employee_email, assignment_id, client_id, site_id, event_type,
            event_source, event_time, work_date, event_status, raw_payload_json,
            created_at
        ) VALUES ('phase4-race-attendance', ?, ?, ?, ?, ?, ?, ?, 'checkin',
                  'manual', '2026-08-20 06:59:00', '2026-08-20', 'accepted', '{}',
                  CURRENT_TIMESTAMP)
        """,
        (
            tenant_a,
            candidates["available"]["employee_id"],
            candidates["available"]["user_id"],
            candidates["available"]["email"],
            candidates["available"]["assignment_id"],
            context["client_id"],
            context["site_id"],
        ),
    )
    conn.commit()
    conn.close()
    with application.test_client() as client:
        _login(client, context)
        attendance_block = _apply(
            client, case_key, 6, freshness, "phase4-block-attendance"
        )
    assert attendance_block.status_code == 409
    assert attendance_block.get_json()["code"] == "coverage_candidate_attendance_conflict"

    conn = sqlite3.connect(db_path)
    conn.execute("DELETE FROM attendance_events WHERE idempotency_key = 'phase4-race-attendance'")
    conn.execute("UPDATE leave_requests SET status = 'pending' WHERE id = ?", (leave_id,))
    conn.commit()
    conn.close()
    with application.test_client() as client:
        _login(client, context)
        leave_block = _apply(client, case_key, 6, freshness, "phase4-block-leave")
    assert leave_block.status_code == 409
    assert leave_block.get_json()["code"] == "coverage_leave_not_ready"

    conn = sqlite3.connect(db_path)
    conn.execute("UPDATE leave_requests SET status = 'approved' WHERE id = ?", (leave_id,))
    conn.execute(
        "UPDATE assignments SET updated_at = '2026-08-20 12:00:00' WHERE id = ?",
        (candidates["available"]["assignment_id"],),
    )
    conn.commit()
    conn.close()
    with application.test_client() as client:
        _login(client, context)
        stale = _apply(client, case_key, 6, freshness, "phase4-block-stale")
    assert stale.status_code == 409
    assert stale.get_json()["code"] == "coverage_candidate_stale"
    conn = sqlite3.connect(db_path)
    case = conn.execute(
        "SELECT status, revision, apply_claim_token, replacement_roster_id FROM duty_coverage_cases WHERE case_key = ?",
        (case_key,),
    ).fetchone()
    assert tuple(case) == ("APPROVED", 6, None, None)
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE event_type = 'APPLY_CLAIMED'"
    ).fetchone()[0] == 0
    conn.close()

def test_phase4_locked_offday_is_reserved_for_phase5(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, candidates = _setup_approved(
        application, db_path, context, candidate_query="OffDay"
    )
    conn = sqlite3.connect(db_path)
    policy_contract = conn.execute(
        """
        SELECT work_mode_policy_id, work_mode_policy_version_id,
               work_mode, work_mode_policy_snapshot
        FROM employee_rosters WHERE id = ?
        """,
        (context["roster_id"],),
    ).fetchone()
    conn.execute(
        """
        UPDATE employee_rosters
        SET work_mode_policy_id = ?, work_mode_policy_version_id = ?,
            work_mode = ?, work_mode_policy_snapshot = ?,
            work_mode_resolution_provenance = 'phase4_locked_fixture',
            published_at = CURRENT_TIMESTAMP, locked_at = CURRENT_TIMESTAMP
        WHERE employee_id = ? AND roster_date = '2026-08-20'
        """,
        (*policy_contract, candidates["off_day"]["employee_id"]),
    )
    conn.commit()
    before = [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")]
    conn.close()
    with application.test_client() as client:
        _login(client, context)
        refreshed_candidate = _candidate_preview(client, case_key, "OffDay")
        blocked = _apply(
            client,
            case_key,
            6,
            refreshed_candidate["freshness_token"],
            "phase4-locked-offday",
        )
    assert blocked.status_code == 409
    assert blocked.get_json()["code"] == "coverage_roster_locked_permission_required"
    conn = sqlite3.connect(db_path)
    assert [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")] == before
    assert conn.execute(
        "SELECT status FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()[0] == "APPROVED"
    conn.close()


def test_phase4_never_adopts_cross_tenant_compatibility_roster(duty_coverage_app):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, candidates = _setup_approved(application, db_path, context)
    candidate = candidates["available"]
    foreign_context = contexts[tenant_b]
    conn = sqlite3.connect(db_path)
    conn.execute(
        """
        INSERT INTO employee_rosters(
            tenant_id, employee_id, employee_user_id, assignment_id,
            client_id, site_id, shift_id, roster_date, status, source,
            notes, created_by_user_id, updated_by_user_id, created_at, updated_at
        ) VALUES (?, NULL, ?, NULL, ?, ?, ?, '2026-08-20', 'scheduled',
                  'manual', 'foreign tenant compatibility fixture', ?, ?,
                  CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (
            tenant_b,
            candidate["user_id"],
            foreign_context["client_id"],
            foreign_context["site_id"],
            foreign_context["shift_id"],
            foreign_context["manager_id"],
            foreign_context["manager_id"],
        ),
    )
    conn.commit()
    foreign_before = conn.execute(
        "SELECT * FROM employee_rosters WHERE tenant_id = ? AND employee_user_id = ?",
        (tenant_b, candidate["user_id"]),
    ).fetchone()
    conn.close()

    with application.test_client() as client:
        _login(client, context)
        blocked = _apply(
            client,
            case_key,
            6,
            approved["candidate"]["freshness_token"],
            "phase4-cross-tenant-roster",
        )
    assert blocked.status_code == 409
    assert blocked.get_json()["code"] == "coverage_candidate_roster_race"

    conn = sqlite3.connect(db_path)
    assert conn.execute(
        "SELECT * FROM employee_rosters WHERE tenant_id = ? AND employee_user_id = ?",
        (tenant_b, candidate["user_id"]),
    ).fetchone() == foreign_before
    assert conn.execute(
        "SELECT status, revision, replacement_roster_id FROM duty_coverage_cases WHERE case_key = ?",
        (case_key,),
    ).fetchone() == ("APPROVED", 6, None)
    conn.close()


def test_phase4_failure_injection_rolls_back_every_mutation_boundary(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    freshness = approved["candidate"]["freshness_token"]
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    before_case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()
    )
    before_rosters = [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")]
    before_events = [tuple(row) for row in conn.execute("SELECT * FROM duty_coverage_events ORDER BY id")]
    steps = (
        "after_claim",
        "after_roster_write",
        "after_case_update",
        "after_roster_event",
        "after_applied_event",
    )
    for step in steps:
        conn.execute("BEGIN IMMEDIATE")
        service = DutyCoverageApplyService(
            conn, tenant_a, identity_secret=str(application.secret_key)
        )

        def inject(current_step, *, target=step):
            if current_step == target:
                raise RuntimeError(f"injected:{target}")

        with pytest.raises(RuntimeError, match=f"injected:{step}"):
            service.apply_planned(
                case_key,
                {
                    "expected_revision": 6,
                    "candidate_freshness_token": freshness,
                    "request_key": f"phase4-inject-{step}",
                },
                actor_user_id=context["manager_id"],
                actor_role="manager_operational",
                failure_injector=inject,
            )
        conn.rollback()
        assert dict(
            conn.execute(
                "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
            ).fetchone()
        ) == before_case
        assert [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")] == before_rosters
        assert [tuple(row) for row in conn.execute("SELECT * FROM duty_coverage_events ORDER BY id")] == before_events
    conn.close()
