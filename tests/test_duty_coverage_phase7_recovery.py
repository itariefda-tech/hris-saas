from __future__ import annotations

import json
import sqlite3

import pytest

import app as presensi
from services.duty_coverage import DutyCoverageRecoveryService
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase4_apply import _apply, _setup_approved
from tests.test_duty_coverage_phase5_emergency import (
    _emergency_apply,
    _emergency_payload,
    _review,
    _setup_emergency,
)
from tests.test_duty_coverage_phase3_planned import _json_post


def _recovery(client, case_key: str, revision: int, request_key: str):
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/recovery",
        {
            "expected_revision": revision,
            "reason_note": "Roster pengganti dipilih keliru sebelum presensi dimulai.",
            "explicit_confirmation": True,
            "request_key": request_key,
        },
    )


def _apply_approved(client, case_key: str, approved: dict, request_key: str) -> dict:
    response = _apply(
        client,
        case_key,
        int(approved["case"]["revision"]),
        approved["candidate"]["freshness_token"],
        request_key,
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()["data"]


def test_phase7_pre_apply_cancel_remains_non_destructive(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    conn = sqlite3.connect(db_path)
    roster_before = [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")]
    conn.close()

    with application.test_client() as client:
        _login(client, context)
        cancelled = _json_post(
            client,
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/cancel",
            {
                "expected_revision": approved["case"]["revision"],
                "reason_note": "Employee asal kembali dapat bertugas.",
                "request_key": "phase7-pre-apply-cancel",
            },
        )
    assert cancelled.status_code == 200
    assert cancelled.get_json()["data"]["case"]["status"] == "CANCELLED"
    conn = sqlite3.connect(db_path)
    assert [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")] == roster_before
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE event_type = 'CANCELLED'"
    ).fetchone()[0] == 1
    conn.close()


def test_phase7_inserted_roster_recovery_is_exact_atomic_idempotent_and_permission_bound(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, candidates = _setup_approved(application, db_path, context)
    conn = sqlite3.connect(db_path)
    roster_count_before = conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]
    conn.close()

    with application.test_client() as client:
        _login(client, context)
        applied = _apply_approved(client, case_key, approved, "phase7-insert-apply")
        replacement_id = int(applied["replacement_roster"]["id"])
        replacement_user_id = int(applied["replacement_roster"]["employee_user_id"])
        plan = presensi._resolve_employee_work_plan(replacement_user_id, "2026-08-20")
        assert plan["ready"] is True
        assert plan["source"] == "roster"
        assert plan["resolution_provenance"]["roster_source"] == "duty_coverage"

        detail = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned"
        )
        assert detail.status_code == 200
        assert detail.get_json()["data"]["recovery"]["eligible"] is True

        presensi._set_owner_console_independent_features(
            {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_b
        )
        _login(client, contexts[tenant_b])
        foreign = _recovery(
            client, case_key, applied["case"]["revision"], "phase7-foreign-recovery"
        )
        assert foreign.status_code == 404
        assert foreign.get_json()["code"] == "coverage_case_not_found"

        _login(
            client,
            context,
            role="admin_asistent",
            user_id=context["assistant_id"],
            email="duty-assistant@test.local",
        )
        denied = _recovery(
            client, case_key, applied["case"]["revision"], "phase7-insert-recover"
        )
        assert denied.status_code == 403
        assert denied.get_json()["code"] == "coverage_recovery_apply_permission_required"

        _login(client, context)
        recovered = _recovery(
            client, case_key, applied["case"]["revision"], "phase7-insert-recover"
        )
        assert recovered.status_code == 200, recovered.get_json()
        result = recovered.get_json()["data"]
        assert result["case"]["status"] == "CLOSED"
        assert result["case"]["revision"] == applied["case"]["revision"] + 2
        assert result["case"]["replacement_roster_id"] is None
        assert result["recovery"]["exact_before_state_restored"] is True
        replay = _recovery(
            client, case_key, applied["case"]["revision"], "phase7-insert-recover"
        )
        assert replay.status_code == 200
        assert replay.get_json()["data"]["idempotent_replay"] is True

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == roster_count_before
    assert conn.execute(
        "SELECT 1 FROM employee_rosters WHERE id = ?", (replacement_id,)
    ).fetchone() is None
    case = conn.execute(
        "SELECT id FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()
    events = [
        row[0]
        for row in conn.execute(
            "SELECT event_type FROM duty_coverage_events WHERE case_id = ? ORDER BY id",
            (case["id"],),
        )
    ]
    assert events[-2:] == ["RECOVERY_REQUESTED", "RECOVERY_COMPLETED"]
    assert events.count("RECOVERY_COMPLETED") == 1
    completed = json.loads(
        conn.execute(
            "SELECT details_json FROM duty_coverage_events WHERE case_id = ? AND event_type = 'RECOVERY_COMPLETED'",
            (case["id"],),
        ).fetchone()[0]
    )
    assert completed["operation"] == "delete_inserted_roster"
    assert completed["event_history_retained"] is True
    assert completed["official_calculation_source_changed"] is False
    conn.close()
    assert candidates["available"]["user_id"] == replacement_user_id


def test_phase7_replaced_offday_recovery_restores_exact_before_row(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, candidates = _setup_approved(
        application, db_path, context, candidate_query="OffDay"
    )
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    before = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE employee_id = ? AND roster_date = '2026-08-20'",
            (candidates["off_day"]["employee_id"],),
        ).fetchone()
    )
    count_before = conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]
    conn.close()

    with application.test_client() as client:
        _login(client, context)
        applied = _apply_approved(client, case_key, approved, "phase7-offday-apply")
        recovered = _recovery(
            client, case_key, applied["case"]["revision"], "phase7-offday-recovery"
        )
    assert recovered.status_code == 200, recovered.get_json()
    result = recovered.get_json()["data"]
    assert result["case"]["status"] == "CLOSED"
    assert result["case"]["replacement_roster_id"] == before["id"]

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    after = dict(
        conn.execute("SELECT * FROM employee_rosters WHERE id = ?", (before["id"],)).fetchone()
    )
    assert after == before
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == count_before
    details = json.loads(
        conn.execute(
            "SELECT details_json FROM duty_coverage_events WHERE event_type = 'RECOVERY_COMPLETED'"
        ).fetchone()[0]
    )
    assert details["operation"] == "restore_replaced_roster"
    conn.close()


@pytest.mark.parametrize(
    "failure_step",
    ("after_recovery_claim", "after_roster_recovery", "after_recovery_event"),
)
def test_phase7_recovery_failure_boundaries_roll_back_all_mutations(
    duty_coverage_app, failure_step
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    with application.test_client() as client:
        _login(client, context)
        applied = _apply_approved(
            client, case_key, approved, f"phase7-rollback-apply-{failure_step}"
        )

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    before = {
        table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")]
        for table in ("employee_rosters", "duty_coverage_cases", "duty_coverage_events")
    }
    conn.execute("BEGIN IMMEDIATE")
    service = DutyCoverageRecoveryService(conn, tenant_a)

    def fail(step):
        if step == failure_step:
            raise RuntimeError(step)

    with pytest.raises(RuntimeError, match=failure_step):
        service.recover(
            case_key,
            {
                "expected_revision": applied["case"]["revision"],
                "reason_note": "Failure injection recovery Phase 7.",
                "explicit_confirmation": True,
                "request_key": f"phase7-rollback-recovery-{failure_step}",
            },
            actor_user_id=context["manager_id"],
            actor_role="manager_operational",
            failure_injector=fail,
        )
    conn.rollback()
    after = {
        table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")]
        for table in ("employee_rosters", "duty_coverage_cases", "duty_coverage_events")
    }
    assert after == before
    conn.close()


def _seed_downstream_blocker(conn: sqlite3.Connection, kind: str, context: dict, case: dict):
    employee_id = int(case["replacement_employee_id"])
    user_id = int(case["replacement_employee_user_id"])
    if kind == "attendance":
        conn.execute(
            """
            INSERT INTO attendance_events(
                idempotency_key, tenant_id, employee_id, employee_user_id,
                event_type, event_source, work_date, event_status,
                raw_payload_json, created_at
            ) VALUES ('phase7-attendance', ?, ?, ?, 'checkin', 'manual',
                      '2026-08-20', 'accepted', '{}', CURRENT_TIMESTAMP)
            """,
            (context["tenant_id"], employee_id, user_id),
        )
    elif kind == "timesheet":
        sheet = conn.execute(
            """
            INSERT INTO timesheets(
                timesheet_key, timesheet_version, contract_version, tenant_id,
                employee_id, employee_user_id, period_start, period_end, status,
                attendance_calculation_version, summary_json,
                source_calculation_ids_json, is_active, created_at
            ) VALUES ('phase7-sheet', 1, 'ds3.canonical_timesheet.v1', ?, ?, ?,
                      '2026-08-01', '2026-08-31', 'approved',
                      'ds1.canonical_attendance.v1', '{}', '[]', 1,
                      CURRENT_TIMESTAMP)
            """,
            (context["tenant_id"], employee_id, user_id),
        )
        conn.execute(
            """
            INSERT INTO timesheet_entries(
                timesheet_id, attendance_calculation_id,
                attendance_result_version, work_date, attendance_status,
                lifecycle_status, source_snapshot_json, created_at
            ) VALUES (?, 990001, 1, '2026-08-20', 'present', 'approved', '{}',
                      CURRENT_TIMESTAMP)
            """,
            (int(sheet.lastrowid),),
        )
    elif kind == "overtime":
        sheet = conn.execute(
            """
            INSERT INTO timesheets(
                timesheet_key, timesheet_version, contract_version, tenant_id,
                employee_id, employee_user_id, period_start, period_end, status,
                attendance_calculation_version, summary_json,
                source_calculation_ids_json, is_active, created_at
            ) VALUES ('phase7-overtime-sheet', 1, 'ds3.canonical_timesheet.v1', ?, ?, ?,
                      '2026-08-01', '2026-08-31', 'approved',
                      'ds1.canonical_attendance.v1', '{}', '[]', 1,
                      CURRENT_TIMESTAMP)
            """,
            (context["tenant_id"], employee_id, user_id),
        )
        conn.execute(
            """
            INSERT INTO overtime_period_locks(
                timesheet_id, tenant_id, employee_id, period_start, period_end,
                lock_version, status, is_active, reason, locked_at, created_at
            ) VALUES (?, ?, ?, '2026-08-01', '2026-08-31', 1, 'locked', 1,
                      'Phase 7 lock', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (int(sheet.lastrowid), context["tenant_id"], employee_id),
        )
    elif kind == "payroll":
        conn.execute(
            """
            INSERT INTO payroll(
                employee_id, employee_email, period, salary_base, total_gaji,
                period_start, period_end, official_calculation_source,
                status, created_at
            ) VALUES (?, 'phase7-replacement@test.local', '2026-08', 0, 0,
                      '2026-08-01', '2026-08-31',
                      'approved_timesheet_and_overtime', 'draft', CURRENT_TIMESTAMP)
            """,
            (employee_id,),
        )
    else:
        raise AssertionError(kind)


@pytest.mark.parametrize(
    ("kind", "expected_code"),
    (
        ("attendance", "coverage_recovery_attendance_evidence"),
        ("timesheet", "coverage_recovery_timesheet_evidence"),
        ("overtime", "coverage_recovery_overtime_evidence"),
        ("payroll", "coverage_recovery_payroll_evidence"),
    ),
)
def test_phase7_downstream_evidence_blocks_recovery_with_actionable_guidance(
    duty_coverage_app, kind, expected_code
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    with application.test_client() as client:
        _login(client, context)
        applied = _apply_approved(client, case_key, approved, f"phase7-{kind}-apply")

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
        ).fetchone()
    )
    _seed_downstream_blocker(conn, kind, context, case)
    conn.commit()
    roster_before = tuple(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?",
            (case["replacement_roster_id"],),
        ).fetchone()
    )
    conn.close()

    with application.test_client() as client:
        _login(client, context)
        detail = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned"
        )
        assert detail.status_code == 200
        readiness = detail.get_json()["data"]["recovery"]
        assert readiness["eligible"] is False
        assert expected_code in {item["code"] for item in readiness["blockers"]}
        blocked = _recovery(
            client, case_key, applied["case"]["revision"], f"phase7-{kind}-recovery"
        )
    assert blocked.status_code == 409
    assert blocked.get_json()["code"] == expected_code
    assert any(
        word in blocked.get_json()["message"]
        for word in ("Correction", "Reopen", "correction")
    )
    conn = sqlite3.connect(db_path)
    assert conn.execute(
        "SELECT status FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()[0] == "APPLIED"
    assert tuple(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?",
            (case["replacement_roster_id"],),
        ).fetchone()
    ) == roster_before
    conn.close()


def test_phase7_emergency_must_finish_review_before_safe_recovery(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, preview, _, _ = _setup_emergency(application, db_path, context)
    with application.test_client() as client:
        _login(client, context)
        applied_response = _emergency_apply(
            client,
            case["case_key"],
            _emergency_payload(preview, request_key="phase7-emergency-apply"),
        )
        assert applied_response.status_code == 200
        applied = applied_response.get_json()["data"]
        blocked = _recovery(
            client,
            case["case_key"],
            applied["case"]["revision"],
            "phase7-emergency-early-recovery",
        )
        assert blocked.status_code == 409
        assert blocked.get_json()["code"] == "coverage_recovery_review_required"

    conn = sqlite3.connect(db_path)
    reviewer = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier,
                          tenant_id, created_at)
        VALUES ('phase7-reviewer@test.local', 'Phase 7 Reviewer',
                'manager_operational', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    )
    reviewer_id = int(reviewer.lastrowid)
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(
            client,
            context,
            user_id=reviewer_id,
            email="phase7-reviewer@test.local",
        )
        reviewed_response = _review(
            client,
            case["case_key"],
            applied["case"]["revision"],
            request_key="phase7-emergency-review",
            decision="reject",
        )
        assert reviewed_response.status_code == 200
        reviewed = reviewed_response.get_json()["data"]
        assert reviewed["case"]["status"] == "REVIEW_REJECTED"
        assert reviewed["recovery"]["eligible"] is True
        recovered = _recovery(
            client,
            case["case_key"],
            reviewed["case"]["revision"],
            "phase7-emergency-recovery",
        )
    assert recovered.status_code == 200, recovered.get_json()
    assert recovered.get_json()["data"]["case"]["status"] == "CLOSED"


def test_phase7_reviewed_emergency_locked_offday_restores_exact_lock_and_before_state(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, preview, _, locked_before = _setup_emergency(
        application,
        db_path,
        context,
        candidate_query="OffDay",
        lock_off_day=True,
    )
    with application.test_client() as client:
        _login(client, context)
        applied_response = _emergency_apply(
            client,
            case["case_key"],
            _emergency_payload(preview, request_key="phase7-locked-emergency-apply"),
        )
        assert applied_response.status_code == 200
        applied = applied_response.get_json()["data"]

    conn = sqlite3.connect(db_path)
    reviewer = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier,
                          tenant_id, created_at)
        VALUES ('phase7-locked-reviewer@test.local', 'Phase 7 Locked Reviewer',
                'manager_operational', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    )
    reviewer_id = int(reviewer.lastrowid)
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(
            client,
            context,
            user_id=reviewer_id,
            email="phase7-locked-reviewer@test.local",
        )
        reviewed_response = _review(
            client,
            case["case_key"],
            applied["case"]["revision"],
            request_key="phase7-locked-emergency-review",
        )
        assert reviewed_response.status_code == 200
        reviewed = reviewed_response.get_json()["data"]
        recovered = _recovery(
            client,
            case["case_key"],
            reviewed["case"]["revision"],
            "phase7-locked-emergency-recovery",
        )
    assert recovered.status_code == 200, recovered.get_json()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    restored = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?", (locked_before["id"],)
        ).fetchone()
    )
    assert restored == locked_before
    assert restored["locked_at"] == "2026-08-20 06:45:00"
    conn.close()


def test_phase7_approved_leave_and_no_show_precedence_remain_owned_by_attendance(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)
    with application.test_client() as client:
        _login(client, context)
        _apply_approved(client, case_key, approved, "phase7-attendance-planned")

    leave_result = presensi._canonical_attendance_calculation_run(
        employee_id=context["employee_id"],
        start_date="2026-08-20",
        end_date="2026-08-20",
    )
    assert leave_result["days"][0]["status"] == "on_leave"
    assert leave_result["days"][0]["precedence_source"] == "leave_requests"

    conn = sqlite3.connect(db_path)
    conn.execute(
        "DELETE FROM attendance_calculations WHERE employee_id = ? AND work_date = '2026-08-20'",
        (context["employee_id"],),
    )
    conn.execute(
        "UPDATE leave_requests SET status = 'cancelled' WHERE employee_id = ?",
        (context["employee_id"],),
    )
    conn.commit()
    conn.close()
    no_show_result = presensi._canonical_attendance_calculation_run(
        employee_id=context["employee_id"],
        start_date="2026-08-20",
        end_date="2026-08-20",
    )
    assert no_show_result["days"][0]["status"] == "absent"
    assert no_show_result["days"][0]["precedence_source"] == "attendance_expectation"


def test_phase7_replacement_overnight_roster_drives_attendance_date_boundary(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE shifts SET start_time = '23:00', end_time = '08:00', is_overnight = 1 WHERE id = ?",
        (context["shift_id"],),
    )
    conn.commit()
    conn.close()
    case_key, approved, _, candidates = _setup_approved(application, db_path, context)
    with application.test_client() as client:
        _login(client, context)
        _apply_approved(client, case_key, approved, "phase7-overnight-apply")

    candidate = candidates["available"]
    conn = presensi._db_connect()
    try:
        attendance_context = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=candidate["employee_id"],
            work_date="2026-08-20",
        )
        assert attendance_context["work_plan"]["source"] == "roster"
        assert attendance_context["work_plan"]["is_overnight"] is True
        for action, event_time in (
            ("checkin", "2026-08-20 23:00:00"),
            ("checkout", "2026-08-21 08:00:00"),
        ):
            event = presensi._attendance_event_contract_from_payload(
                {
                    "action": action,
                    "event_source": "device",
                    "event_time": event_time,
                    "work_date": "2026-08-20",
                },
                context=attendance_context,
            )
            presensi._insert_attendance_event_contract_with_conn(conn, event)
        conn.commit()
    finally:
        conn.close()

    result = presensi._canonical_attendance_calculation_run(
        employee_id=candidate["employee_id"],
        start_date="2026-08-20",
        end_date="2026-08-20",
    )
    day = result["days"][0]
    assert day["is_overnight"] is True
    assert day["scheduled_start"] == "23:00"
    assert day["scheduled_end"] == "08:00"
    assert day["actual_checkin"] == "23:00"
    assert day["actual_checkout"] == "08:00"
    assert day["gross_work_minutes"] == 540
