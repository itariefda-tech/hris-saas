from __future__ import annotations

from datetime import datetime
import json
import sqlite3

import pytest

import app as presensi
from services.duty_coverage import DutyCoverageEmergencyService
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import (
    _candidate_preview,
    _enable_phase3,
    _json_post,
)
from tests.test_duty_coverage_phase4_apply import _owner_snapshot


def _create_emergency(client, context, *, request_suffix="base"):
    response = _json_post(
        client,
        "/dashboard/admin/rosters/duty-coverage/cases",
        {
            "original_roster_id": context["roster_id"],
            "mode": "emergency",
            "reason_code": "no_show",
            "reason_note": f"Emergency fixture {request_suffix}",
        },
    )
    assert response.status_code == 201
    data = response.get_json()["data"]
    assert data["mode"] == "emergency"
    assert data["status"] == "DRAFT"
    return data


def _lock_off_day_roster(db_path, context, candidate):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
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
            work_mode_resolution_provenance = 'phase5_locked_fixture',
            published_at = '2026-08-20 06:30:00',
            locked_at = '2026-08-20 06:45:00',
            updated_at = '2026-08-20 06:45:00'
        WHERE employee_id = ? AND roster_date = '2026-08-20'
        """,
        (*policy_contract, candidate["employee_id"]),
    )
    conn.commit()
    row = dict(
        conn.execute(
            """
            SELECT * FROM employee_rosters
            WHERE employee_id = ? AND roster_date = '2026-08-20'
            """,
            (candidate["employee_id"],),
        ).fetchone()
    )
    conn.close()
    return row


def _setup_emergency(
    application,
    db_path,
    context,
    *,
    candidate_query="Available",
    lock_off_day=False,
):
    _, candidates = _prepare_phase2(db_path, context, create_case=False)
    _enable_phase3(application, context["tenant_id"])
    with application.test_client() as client:
        _login(client, context)
        case = _create_emergency(client, context, request_suffix=candidate_query)
    locked_before = None
    if lock_off_day:
        locked_before = _lock_off_day_roster(
            db_path, context, candidates["off_day"]
        )
    with application.test_client() as client:
        _login(client, context)
        preview = _candidate_preview(client, case["case_key"], candidate_query)
    return case, preview, candidates, locked_before


def _emergency_payload(preview, *, request_key="phase5-emergency-apply-0001"):
    return {
        "expected_revision": 1,
        "candidate_key": preview["candidate_key"],
        "candidate_freshness_token": preview["freshness_token"],
        "confirmation_method": "phone",
        "confirmation_note": "Kandidat menyatakan bersedia via 081234567890.",
        "reason_code": "no_show",
        "reason_note": "Employee asal tidak hadir saat briefing darurat.",
        "explicit_confirmation": True,
        "request_key": request_key,
    }


def _emergency_apply(client, case_key, payload):
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/emergency-apply",
        payload,
    )


def _review(client, case_key, revision, *, request_key="phase5-review-0001", decision="approve"):
    return _json_post(
        client,
        f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/review",
        {
            "expected_revision": revision,
            "decision": decision,
            "review_note": "Evidence emergency telah diperiksa reviewer berbeda.",
            "request_key": request_key,
        },
    )


def test_phase5_locked_offday_override_is_atomic_replay_safe_and_retains_lock(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    case, preview, candidates, locked_before = _setup_emergency(
        application,
        db_path,
        context,
        candidate_query="OffDay",
        lock_off_day=True,
    )
    payload = _emergency_payload(preview)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    original_before = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?", (context["roster_id"],)
        ).fetchone()
    )
    owners_before = _owner_snapshot(conn)
    event_count_before = conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events"
    ).fetchone()[0]
    conn.close()

    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: False}, tenant_a
    )
    with application.test_client() as client:
        _login(client, context)
        feature_blocked = _emergency_apply(client, case["case_key"], payload)
        assert feature_blocked.status_code == 404
        assert feature_blocked.get_json()["code"] == "coverage_feature_disabled"
        history = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case['case_key']}/emergency"
        )
        assert history.status_code == 200
        assert history.get_json()["data"]["mutations_enabled"] is False
    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_a
    )

    with application.test_client() as client:
        _login(client, contexts[tenant_b])
        foreign = _emergency_apply(client, case["case_key"], payload)
        assert foreign.status_code == 404
        _login(
            client,
            context,
            role="admin_asistent",
            user_id=context["assistant_id"],
            email="duty-assistant@test.local",
        )
        denied = _emergency_apply(client, case["case_key"], payload)
        assert denied.status_code == 403
        _login(client, context)
        applied = _emergency_apply(client, case["case_key"], payload)
        assert applied.status_code == 200
        data = applied.get_json()["data"]
        assert data["case"]["status"] == "REVIEW_PENDING"
        assert data["case"]["revision"] == 4
        assert data["review"]["required"] is True
        assert data["idempotent_replay"] is False
        replay = _emergency_apply(client, case["case_key"], payload)
        assert replay.status_code == 200
        assert replay.get_json()["data"]["idempotent_replay"] is True
        competing_payload = dict(payload)
        competing_payload["request_key"] = "phase5-emergency-other-tab"
        competing = _emergency_apply(client, case["case_key"], competing_payload)
        assert competing.status_code == 409
        assert competing.get_json()["code"] == "coverage_stale_revision"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    persisted_case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?",
            (case["case_key"],),
        ).fetchone()
    )
    replacement = dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?",
            (persisted_case["replacement_roster_id"],),
        ).fetchone()
    )
    assert replacement["id"] == locked_before["id"]
    assert replacement["locked_at"] == locked_before["locked_at"]
    assert replacement["shift_id"] == context["shift_id"]
    assert replacement["assignment_id"] == candidates["off_day"]["assignment_id"]
    assert replacement["source"] == "duty_coverage"
    assert replacement["source_reference"] == case["case_key"]
    assert json.loads(persisted_case["replacement_before_snapshot_json"])[
        "locked_at"
    ] == locked_before["locked_at"]
    assert json.loads(persisted_case["replacement_after_snapshot_json"])[
        "locked_at"
    ] == locked_before["locked_at"]
    assert persisted_case["emergency_applied_by_user_id"] == context["manager_id"]
    assert persisted_case["review_due_at"] is not None
    assert dict(
        conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?", (context["roster_id"],)
        ).fetchone()
    ) == original_before
    assert _owner_snapshot(conn) == owners_before
    events = [
        row[0]
        for row in conn.execute(
            "SELECT event_type FROM duty_coverage_events WHERE case_id = ? ORDER BY id",
            (persisted_case["id"],),
        )
    ]
    assert events[-4:] == [
        "APPLY_CLAIMED",
        "OFF_DAY_ROSTER_EMERGENCY_OVERRIDDEN",
        "EMERGENCY_APPLIED",
        "REVIEW_REQUIRED",
    ]
    assert conn.execute("SELECT COUNT(*) FROM duty_coverage_events").fetchone()[0] == event_count_before + 4
    event_details = json.loads(
        conn.execute(
            """
            SELECT details_json FROM duty_coverage_events
            WHERE case_id = ? AND event_type = 'EMERGENCY_APPLIED'
            """,
            (persisted_case["id"],),
        ).fetchone()[0]
    )
    assert event_details["confirmation_note"] == "Kandidat menyatakan bersedia via [redacted-phone]."
    assert isinstance(event_details["time_to_shift_start_minutes"], int)
    conn.close()

    actor = presensi.User(
        id=context["manager_id"],
        email=context["manager_email"],
        role="manager_operational",
        tenant_id=tenant_a,
        tier="enterprise",
    )
    with pytest.raises(ValueError, match="locked"):
        presensi._upsert_employee_roster(
            {**replacement, "source": "manual", "notes": "generic edit attempt"},
            actor,
        )
    verify = sqlite3.connect(db_path)
    assert verify.execute(
        "SELECT source, source_reference, locked_at FROM employee_rosters WHERE id = ?",
        (replacement["id"],),
    ).fetchone() == ("duty_coverage", case["case_key"], locked_before["locked_at"])
    verify.close()


def test_phase5_inserted_emergency_roster_can_be_rejected_by_different_reviewer(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, preview, candidates, _ = _setup_emergency(application, db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    owners_before = _owner_snapshot(conn)
    roster_count_before = conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]
    reviewer = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier,
                          tenant_id, created_at)
        VALUES ('phase5-reject-reviewer@test.local', 'Phase 5 Reject Reviewer',
                'manager_operational', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    )
    reviewer_id = int(reviewer.lastrowid)
    conn.commit()
    conn.close()
    payload = _emergency_payload(preview, request_key="phase5-insert-emergency")
    with application.test_client() as client:
        _login(client, context)
        applied = _emergency_apply(client, case["case_key"], payload)
        assert applied.status_code == 200
        replacement = applied.get_json()["data"]["replacement_roster"]
        _login(
            client,
            context,
            role="manager_operational",
            user_id=reviewer_id,
            email="phase5-reject-reviewer@test.local",
        )
        rejected = _review(
            client,
            case["case_key"],
            4,
            request_key="phase5-review-reject",
            decision="reject",
        )
    assert rejected.status_code == 200
    result = rejected.get_json()["data"]
    assert result["case"]["status"] == "REVIEW_REJECTED"
    assert result["case"]["revision"] == 5
    assert result["replacement_roster"]["id"] == replacement["id"]

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == roster_count_before + 1
    stored = conn.execute(
        "SELECT * FROM employee_rosters WHERE id = ?", (replacement["id"],)
    ).fetchone()
    assert stored["employee_id"] == candidates["available"]["employee_id"]
    assert stored["assignment_id"] == candidates["available"]["assignment_id"]
    assert stored["locked_at"] is None
    assert _owner_snapshot(conn) == owners_before
    review_event = conn.execute(
        """
        SELECT details_json FROM duty_coverage_events
        WHERE case_id = (SELECT id FROM duty_coverage_cases WHERE case_key = ?)
          AND event_type = 'REVIEW_COMPLETED'
        """,
        (case["case_key"],),
    ).fetchone()
    assert json.loads(review_event[0])["decision"] == "reject"
    conn.close()

    plan = presensi._resolve_employee_work_plan(
        candidates["available"]["user_id"], "2026-08-20"
    )
    assert plan["source"] == "roster"
    assert plan["assignment_id"] == candidates["available"]["assignment_id"]


def test_phase5_review_enforces_separation_records_overdue_and_reports_anomaly(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, preview, _, _ = _setup_emergency(application, db_path, context)
    payload = _emergency_payload(preview, request_key="phase5-review-setup")
    with application.test_client() as client:
        _login(client, context)
        applied = _emergency_apply(client, case["case_key"], payload)
        assert applied.status_code == 200
        self_review = _review(client, case["case_key"], 4)
        assert self_review.status_code == 403
        assert self_review.get_json()["code"] == "coverage_review_self_denied"

    conn = sqlite3.connect(db_path)
    second_manager = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier,
                          tenant_id, created_at)
        VALUES ('phase5-reviewer@test.local', 'Phase 5 Reviewer',
                'manager_operational', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)
        """,
        (tenant_a,),
    )
    reviewer_id = int(second_manager.lastrowid)
    replacement_roster_id = conn.execute(
        "SELECT replacement_roster_id FROM duty_coverage_cases WHERE case_key = ?",
        (case["case_key"],),
    ).fetchone()[0]
    conn.execute(
        "UPDATE duty_coverage_cases SET review_due_at = '2026-08-15 00:00:00' WHERE case_key = ?",
        (case["case_key"],),
    )
    conn.execute(
        "UPDATE employee_rosters SET source_reference = 'tampered-reference' WHERE id = ?",
        (replacement_roster_id,),
    )
    conn.commit()
    conn.close()

    with application.test_client() as client:
        _login(
            client,
            context,
            role="manager_operational",
            user_id=reviewer_id,
            email="phase5-reviewer@test.local",
        )
        detail = client.get(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case['case_key']}/emergency"
        )
        assert detail.status_code == 200
        detail_data = detail.get_json()["data"]
        assert detail_data["review"]["overdue"] is True
        assert detail_data["review"]["effective_status"] == "REVIEW_OVERDUE"
        assert {item["code"] for item in detail_data["alerts"]} == {
            "coverage_review_overdue",
            "coverage_apply_anomaly",
        }
        reviewed = _review(client, case["case_key"], 4)
        assert reviewed.status_code == 200
        result = reviewed.get_json()["data"]
        assert result["case"]["status"] == "REVIEWED"
        assert result["case"]["revision"] == 6
        replay = _review(client, case["case_key"], 4)
        assert replay.status_code == 200
        assert replay.get_json()["data"]["idempotent_replay"] is True

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case["case_key"],)
    ).fetchone()
    assert row["reviewed_by_user_id"] == reviewer_id
    assert row["emergency_applied_by_user_id"] != reviewer_id
    events = [
        (item["event_type"], json.loads(item["details_json"]))
        for item in conn.execute(
            "SELECT event_type, details_json FROM duty_coverage_events WHERE case_id = ? ORDER BY id",
            (row["id"],),
        )
    ]
    assert [item[0] for item in events[-2:]] == ["REVIEW_OVERDUE", "REVIEW_COMPLETED"]
    assert events[-1][1]["decision"] == "approve"
    assert events[-1][1]["overdue"] is True
    assert "coverage_apply_anomaly" in events[-1][1]["alert_codes"]
    conn.close()


def test_phase5_requires_explicit_reason_and_blocks_committed_attendance_race(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, preview, candidates, _ = _setup_emergency(application, db_path, context)
    incomplete = _emergency_payload(preview, request_key="phase5-incomplete")
    incomplete["explicit_confirmation"] = False
    with application.test_client() as client:
        _login(client, context)
        denied = _emergency_apply(client, case["case_key"], incomplete)
    assert denied.status_code == 422
    assert denied.get_json()["code"] == "coverage_emergency_confirmation_required"

    conn = sqlite3.connect(db_path)
    conn.execute("BEGIN IMMEDIATE")
    conn.execute(
        """
        INSERT INTO attendance_events(
            idempotency_key, tenant_id, employee_id, employee_user_id,
            employee_email, assignment_id, client_id, site_id, event_type,
            event_source, event_time, work_date, event_status, raw_payload_json,
            created_at
        ) VALUES ('phase5-checkin-race', ?, ?, ?, ?, ?, ?, ?, 'checkin',
                  'mobile', '2026-08-20 06:59:59', '2026-08-20', 'accepted', '{}',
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
    competing = sqlite3.connect(db_path, timeout=0.05)
    with pytest.raises(sqlite3.OperationalError, match="locked"):
        competing.execute("BEGIN IMMEDIATE")
    competing.close()
    conn.commit()
    roster_before = [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")]
    leave_before = [tuple(row) for row in conn.execute("SELECT * FROM leave_requests ORDER BY id")]
    conn.close()

    payload = _emergency_payload(preview, request_key="phase5-attendance-race")
    with application.test_client() as client:
        _login(client, context)
        blocked = _emergency_apply(client, case["case_key"], payload)
    assert blocked.status_code == 409
    assert blocked.get_json()["code"] == "coverage_attendance_snapshot_locked"

    conn = sqlite3.connect(db_path)
    assert [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")] == roster_before
    assert [tuple(row) for row in conn.execute("SELECT * FROM leave_requests ORDER BY id")] == leave_before
    assert conn.execute(
        "SELECT COUNT(*) FROM attendance_events WHERE idempotency_key = 'phase5-checkin-race'"
    ).fetchone()[0] == 1
    assert conn.execute(
        "SELECT status, revision, replacement_roster_id FROM duty_coverage_cases WHERE case_key = ?",
        (case["case_key"],),
    ).fetchone() == ("DRAFT", 1, None)
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE case_id = (SELECT id FROM duty_coverage_cases WHERE case_key = ?) AND event_type = 'APPLY_CLAIMED'",
        (case["case_key"],),
    ).fetchone()[0] == 0
    conn.close()


def test_phase5_failure_injection_rolls_back_locked_override_at_every_boundary(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, preview, _, _ = _setup_emergency(
        application,
        db_path,
        context,
        candidate_query="OffDay",
        lock_off_day=True,
    )
    payload = _emergency_payload(preview, request_key="phase5-injection-base")
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    before_case = dict(
        conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE case_key = ?", (case["case_key"],)
        ).fetchone()
    )
    before_rosters = [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")]
    before_events = [tuple(row) for row in conn.execute("SELECT * FROM duty_coverage_events ORDER BY id")]
    steps = (
        "after_claim",
        "before_attendance_check",
        "after_roster_write",
        "after_case_applied",
        "after_emergency_event",
        "after_review_pending",
        "after_review_event",
    )
    for step in steps:
        conn.execute("BEGIN IMMEDIATE")
        service = DutyCoverageEmergencyService(
            conn,
            tenant_a,
            identity_secret=str(application.secret_key),
            now_provider=lambda: datetime(2026, 8, 20, 6, 55, 0),
        )

        def inject(current_step, *, target=step):
            if current_step == target:
                raise RuntimeError(f"injected:{target}")

        step_payload = dict(payload)
        step_payload["request_key"] = f"phase5-inject-{step}"
        with pytest.raises(RuntimeError, match=f"injected:{step}"):
            service.apply_emergency(
                case["case_key"],
                step_payload,
                actor_user_id=context["manager_id"],
                actor_role="manager_operational",
                failure_injector=inject,
            )
        conn.rollback()
        assert dict(
            conn.execute(
                "SELECT * FROM duty_coverage_cases WHERE case_key = ?",
                (case["case_key"],),
            ).fetchone()
        ) == before_case
        assert [tuple(row) for row in conn.execute("SELECT * FROM employee_rosters ORDER BY id")] == before_rosters
        assert [tuple(row) for row in conn.execute("SELECT * FROM duty_coverage_events ORDER BY id")] == before_events
    conn.close()
