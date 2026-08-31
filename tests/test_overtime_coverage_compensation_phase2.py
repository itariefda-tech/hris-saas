from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import app as presensi
import pytest
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase4_apply import _apply, _setup_approved
from tests.test_duty_coverage_phase5_emergency import (
    _emergency_apply,
    _emergency_payload,
    _review,
    _setup_emergency,
)
from tests.test_duty_coverage_phase3_planned import _json_post


def _actor(context):
    return presensi.User(
        id=context["manager_id"],
        email=context["manager_email"],
        role="manager_operational",
        tenant_id=context["tenant_id"],
        tier="enterprise",
    )


def _apply_off_day_coverage(application, db_path, context):
    case_key, approved, _, candidates = _setup_approved(
        application, db_path, context, candidate_query="OffDay"
    )
    with application.test_client() as client:
        _login(client, context)
        response = _apply(
            client,
            case_key,
            int(approved["case"]["revision"]),
            approved["candidate"]["freshness_token"],
            "coverage-compensation-phase2-apply",
        )
    assert response.status_code == 200, response.get_json()
    return case_key, candidates["off_day"]


def _create_policy(context):
    actor = _actor(context)
    parent = presensi._create_overtime_policy(
        {
            "name": "Coverage parent",
            "effective_from": "2026-01-01",
            "minimum_eligible_minutes": 1,
            "rounding_minutes": 1,
            "maximum_daily_minutes": 480,
            "weekday_multiplier": 1,
            "rest_day_multiplier": 1,
            "holiday_multiplier": 1,
        },
        actor,
    )
    return presensi._create_overtime_coverage_compensation_policy(
        {
            "overtime_policy_id": parent["id"],
            "name": "Coverage fallback",
            "effective_from": "2026-01-01",
            "compensation_mode": "FULL_SHIFT_OVERTIME",
        },
        actor,
    )


def _persist_completed_attendance(candidate, tenant_id, *, checkout="15:00"):
    plan = presensi._resolve_employee_work_plan(candidate["user_id"], "2026-08-20")
    assert plan["ready"] is True
    contract = presensi._work_plan_contract(plan)
    assert contract["resolution_provenance"]["roster_source"] == "duty_coverage"
    context = {"work_plan": plan}
    conn = presensi._db_connect()
    try:
        for event_type, event_time in (("checkin", "2026-08-20 07:00:00"), ("checkout", f"2026-08-20 {checkout}:00")):
            event = presensi._attendance_event_contract_from_payload(
                {
                    "tenant_id": tenant_id,
                    "employee_id": candidate["employee_id"],
                    "employee_user_id": candidate["user_id"],
                    "assignment_id": candidate["assignment_id"],
                    "client_id": contract["client_id"],
                    "site_id": contract["site_id"],
                    "event_type": event_type,
                    "event_source": "system",
                    "event_time": event_time,
                    "work_date": "2026-08-20",
                    "source_request_id": f"coverage-phase2-{event_type}-{checkout}",
                },
                context=context,
            )
            presensi._insert_attendance_event_contract_with_conn(conn, event)
        conn.commit()
    finally:
        conn.close()
    result = presensi._canonical_attendance_calculation_run(
        employee_id=candidate["employee_id"],
        start_date="2026-08-20",
        end_date="2026-08-20",
        final=True,
    )
    assert result["ready_for_ds1"] is True
    return result["days"][0]


def _insert_prior_completed_days(candidate, tenant_id, count):
    conn = presensi._db_connect()
    try:
        target = date(2026, 8, 20)
        for offset in range(1, count + 1):
            work_date = (target - timedelta(days=offset)).isoformat()
            conn.execute(
                """
                INSERT INTO attendance_calculations (
                    calculation_key, result_version, calculation_version, tenant_id,
                    employee_id, employee_user_id, assignment_id, client_id, site_id,
                    work_date, source_system, status, lifecycle_status, actual_checkin,
                    actual_checkout, net_work_minutes, result_json, is_active, created_at
                ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, 'test', 'present', 'final',
                          '07:00', '15:00', 480, '{}', 1, ?)
                """,
                (
                    f"coverage-prior-{candidate['employee_id']}-{work_date}",
                    presensi.ATTENDANCE_CANONICAL_CALCULATION_VERSION,
                    tenant_id, candidate["employee_id"], candidate["user_id"],
                    candidate["assignment_id"], None, None,
                    work_date, presensi._now_ts(),
                ),
            )
        conn.commit()
    finally:
        conn.close()


def test_phase2_classifies_immutable_off_day_evidence_without_overtime_candidate(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    calculation = _persist_completed_attendance(candidate, tenant_id)

    result = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )

    assert result["eligible"] is True
    assert result["classification"] == "extra_duty"
    assert result["candidate_created"] is False
    assert result["evidence"]["classification_status"] == "eligible"
    assert result["evidence"]["attendance_calculation_id"] == calculation["id"]
    assert result["snapshot"]["net_work_minutes"] == 480
    assert result["snapshot"]["consecutive_work_days"] == 1
    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) AS total FROM overtime_requests").fetchone()["total"] == 0
        assert conn.execute("SELECT COUNT(*) AS total FROM overtime_calculations").fetchone()["total"] == 0
        with pytest.raises(Exception, match="immutable"):
            conn.execute(
                "UPDATE overtime_coverage_extra_duty_evidence SET classification_status = 'blocked' WHERE id = ?",
                (result["evidence"]["id"],),
            )
    finally:
        conn.close()


def test_phase2_blocks_work_minutes_and_consecutive_days_before_candidate(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id, checkout="15:01")
    _insert_prior_completed_days(candidate, tenant_id, 24)

    result = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )

    assert result["eligible"] is False
    assert {item["code"] for item in result["blockers"]} >= {
        "coverage_maximum_work_minutes_exceeded",
        "coverage_maximum_consecutive_work_days_exceeded",
    }
    assert result["evidence"]["classification_status"] == "blocked"
    assert result["candidate_created"] is False


def test_phase2_requires_completed_emergency_review_before_classification(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case, preview, candidates, _ = _setup_emergency(
        application, db_path, context, candidate_query="OffDay"
    )
    conn = presensi._db_connect()
    try:
        reviewer_id = int(
            conn.execute(
                """
                INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, created_at)
                VALUES ('coverage-phase2-reviewer@test.local', 'Coverage Phase 2 Reviewer',
                        'manager_operational', 'hash', 1, 'enterprise', ?, ?)
                """,
                (tenant_id, presensi._now_ts()),
            ).lastrowid
        )
        conn.commit()
    finally:
        conn.close()
    with application.test_client() as client:
        _login(client, context)
        applied = _emergency_apply(client, case["case_key"], _emergency_payload(preview))
        assert applied.status_code == 200, applied.get_json()
        _login(
            client,
            context,
            role="manager_operational",
            user_id=reviewer_id,
            email="coverage-phase2-reviewer@test.local",
        )
        reviewed = _review(
            client,
            case["case_key"],
            applied.get_json()["data"]["case"]["revision"],
            request_key="coverage-compensation-phase2-emergency-review",
        )
    assert reviewed.status_code == 200, reviewed.get_json()
    assert reviewed.get_json()["data"]["case"]["status"] == "REVIEWED"
    _create_policy(context)
    _persist_completed_attendance(candidates["off_day"], tenant_id)

    result = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case["case_key"]
    )

    assert result["eligible"] is True
    assert result["evidence"]["classification_status"] == "eligible"


def test_phase2_blocks_stale_attendance_roster_provenance(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    calculation = _persist_completed_attendance(candidate, tenant_id)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE attendance_calculations SET work_plan_snapshot_json = ? WHERE id = ?",
            ('{"snapshot_source":"attendance_event","resolution_provenance":{"roster_id":999999,"roster_source":"duty_coverage"}}', calculation["id"]),
        )
        conn.commit()
    finally:
        conn.close()

    result = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )

    assert result["eligible"] is False
    assert result["evidence"]["blocker_code"] == "coverage_attendance_provenance_invalid"


def test_phase2_blocks_partial_shift_before_candidate(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id, checkout="14:30")

    partial = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )
    assert partial["eligible"] is False
    assert partial["evidence"]["blocker_code"] == "coverage_partial_shift_not_eligible"


def test_phase2_blocks_holiday_before_candidate(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO holidays (
                tenant_id, client_id, site_id, holiday_date, name,
                holiday_type, pay_status, status, created_at
            ) VALUES (?, ?, ?, '2026-08-20', 'Synthetic Holiday', 'public', 'paid', 'active', ?)
            """,
            (tenant_id, context["client_id"], context["site_id"], presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    _persist_completed_attendance(candidate, tenant_id)

    holiday = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )
    assert holiday["eligible"] is False
    assert holiday["evidence"]["blocker_code"] == "coverage_attendance_not_completed"


def test_phase2_classifies_completed_overnight_shift_within_fallback_limit(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE shifts SET start_time = '22:00', end_time = '06:00', is_overnight = 1 WHERE id = ?",
            (context["shift_id"],),
        )
        conn.commit()
    finally:
        conn.close()
    plan = presensi._resolve_employee_work_plan(candidate["user_id"], "2026-08-20")
    context_snapshot = {"work_plan": plan}
    conn = presensi._db_connect()
    try:
        for event_type, event_time in (("checkin", "2026-08-20 22:00:00"), ("checkout", "2026-08-20 06:00:00")):
            event = presensi._attendance_event_contract_from_payload(
                {
                    "tenant_id": tenant_id,
                    "employee_id": candidate["employee_id"],
                    "employee_user_id": candidate["user_id"],
                    "assignment_id": candidate["assignment_id"],
                    "client_id": plan["client_id"],
                    "site_id": plan["site_id"],
                    "event_type": event_type,
                    "event_source": "system",
                    "event_time": event_time,
                    "work_date": "2026-08-20",
                    "source_request_id": f"coverage-overnight-{event_type}",
                },
                context=context_snapshot,
            )
            presensi._insert_attendance_event_contract_with_conn(conn, event)
        conn.commit()
    finally:
        conn.close()
    attendance = presensi._canonical_attendance_calculation_run(
        employee_id=candidate["employee_id"], start_date="2026-08-20", end_date="2026-08-20", final=True
    )
    assert attendance["ready_for_ds1"] is True
    assert attendance["days"][0]["net_work_minutes"] == 480

    result = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )
    assert result["eligible"] is True
    assert result["snapshot"]["net_work_minutes"] == 480


def test_phase2_classifies_reviewed_locked_off_day_emergency(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case, preview, candidates, locked_before = _setup_emergency(
        application, db_path, context, candidate_query="OffDay", lock_off_day=True
    )
    conn = presensi._db_connect()
    try:
        reviewer_id = int(conn.execute(
            """
            INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES ('coverage-phase2-locked-reviewer@test.local', 'Locked Coverage Reviewer',
                    'manager_operational', 'hash', 1, 'enterprise', ?, ?)
            """,
            (tenant_id, presensi._now_ts()),
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()
    with application.test_client() as client:
        _login(client, context)
        applied = _emergency_apply(client, case["case_key"], _emergency_payload(preview, request_key="coverage-phase2-locked-apply"))
        assert applied.status_code == 200, applied.get_json()
        _login(client, context, role="manager_operational", user_id=reviewer_id, email="coverage-phase2-locked-reviewer@test.local")
        reviewed = _review(client, case["case_key"], applied.get_json()["data"]["case"]["revision"], request_key="coverage-phase2-locked-review")
    assert reviewed.status_code == 200, reviewed.get_json()
    _create_policy(context)
    _persist_completed_attendance(candidates["off_day"], tenant_id)

    result = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=case["case_key"])
    assert result["eligible"] is True
    assert result["snapshot"]["replacement_roster_id"] == locked_before["id"]


def test_phase2_correction_reclassifies_new_attendance_version_without_rewriting_history(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    first_calculation = _persist_completed_attendance(candidate, tenant_id)
    first = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=case_key)
    assert first["eligible"] is True

    plan = presensi._resolve_employee_work_plan(candidate["user_id"], "2026-08-20")
    conn = presensi._db_connect()
    try:
        correction = presensi._attendance_event_contract_from_payload(
            {
                "tenant_id": tenant_id,
                "employee_id": candidate["employee_id"],
                "employee_user_id": candidate["user_id"],
                "assignment_id": candidate["assignment_id"],
                "client_id": plan["client_id"],
                "site_id": plan["site_id"],
                "event_type": "checkout",
                "event_source": "correction",
                "event_time": "2026-08-20 14:30:00",
                "work_date": "2026-08-20",
                "source_request_id": "coverage-phase2-correction-checkout",
                "metadata": {"correction_type": "update_event"},
            },
            context={"work_plan": plan},
        )
        presensi._insert_attendance_event_contract_with_conn(conn, correction)
        conn.commit()
    finally:
        conn.close()
    recalculated = presensi._canonical_attendance_calculation_run(
        employee_id=candidate["employee_id"], start_date="2026-08-20", end_date="2026-08-20", final=True
    )["days"][0]
    assert recalculated["id"] != first_calculation["id"]
    assert recalculated["status"] == "early_checkout"

    corrected = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=case_key)
    assert corrected["eligible"] is False
    assert corrected["evidence"]["attendance_calculation_id"] == recalculated["id"]
    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            "SELECT attendance_calculation_id, classification_status FROM overtime_coverage_extra_duty_evidence ORDER BY id"
        ).fetchall()
        assert [(row["attendance_calculation_id"], row["classification_status"]) for row in rows] == [
            (first_calculation["id"], "eligible"),
            (recalculated["id"], "blocked"),
        ]
    finally:
        conn.close()


def test_phase2_exact_replay_is_idempotent_and_never_duplicates_evidence(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)

    first = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=case_key)
    replay = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=case_key)
    assert replay["evidence"]["id"] == first["evidence"]["id"]
    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) AS total FROM overtime_coverage_extra_duty_evidence").fetchone()["total"] == 1
    finally:
        conn.close()


def test_phase2_uat_endpoint_records_evidence_without_overtime_candidate(duty_coverage_app):
    application, db_path, contexts, tenant_id, tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    url = f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/compensation-evidence"

    with application.test_client() as client:
        _login(client, context)
        response = _json_post(client, url, {})
        assert response.status_code == 200, response.get_json()
        data = response.get_json()["data"]
        assert data["eligible"] is True
        assert data["candidate_created"] is False
        _login(client, contexts[tenant_b])
        foreign = _json_post(client, url, {})
    assert foreign.status_code == 404
    assert foreign.get_json()["code"] == "coverage_case_not_found"


def test_phase2_migration_is_rerunnable(tmp_path, monkeypatch):
    db_path = tmp_path / "coverage-compensation-phase2.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        migration = Path("migrations/20260830_overtime_coverage_compensation_phase2.sql").read_text()
        conn.executescript(migration)
        conn.executescript(migration)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(overtime_coverage_extra_duty_evidence)")}
        assert {"coverage_case_key", "attendance_calculation_id", "classification_status", "evidence_snapshot_json"} <= columns
    finally:
        conn.close()
