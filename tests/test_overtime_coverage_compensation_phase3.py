from __future__ import annotations

from pathlib import Path

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_overtime_coverage_compensation_phase2 import (
    _actor,
    _apply_off_day_coverage,
    _create_policy,
    _persist_completed_attendance,
)


def _approved_timesheet(candidate, context):
    actor = _actor(context)
    timesheet = presensi._canonical_timesheet_generate(
        employee_id=candidate["employee_id"],
        period_start="2026-08-20",
        period_end="2026-08-20",
        actor=actor,
    )
    presensi._transition_timesheet(timesheet["id"], action="SUBMIT", actor=actor)
    return presensi._transition_timesheet(timesheet["id"], action="APPROVE", actor=actor)


def _set_overtime_rate(candidate, context, rate=100000):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO payroll_employee_profiles (
                employee_id, client_id, site_id, salary_base, overtime_rate, created_at
            ) VALUES (?, ?, ?, 5000000, ?, ?)
            """,
            (candidate["employee_id"], context["client_id"], context["site_id"], rate, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()


def _employee_email(candidate):
    conn = presensi._db_connect()
    try:
        return str(
            conn.execute(
                "SELECT email FROM employees WHERE id = ?", (candidate["employee_id"],)
            ).fetchone()["email"]
        )
    finally:
        conn.close()


def _closed_day_cycle(*_args, **_kwargs):
    return {
        "period": "2026-08",
        "period_start": "2026-08-20",
        "period_end": "2026-08-20",
        "pay_date": "2026-08-20",
        "cutoff_status": "CLOSED",
        "payroll_schedule": "MONTHLY",
        "payroll_scheme": "FULL_MONTHLY_DEDUCTION",
        "policy_id": None,
        "policy": presensi.DEFAULT_ATTENDANCE_POLICY.copy(),
    }


def _prepare_coverage_draft(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )["evidence"]
    timesheet = _approved_timesheet(candidate, context)
    _set_overtime_rate(candidate, context)
    draft = presensi._create_overtime_coverage_candidate(
        evidence_id=evidence["id"], actor=_actor(context)
    )
    return context, candidate, evidence, timesheet, draft


def test_phase3_creates_one_full_shift_coverage_draft_from_eligible_evidence(duty_coverage_app):
    application, db_path, contexts, tenant_id, tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=case_key)["evidence"]
    _approved_timesheet(candidate, context)
    _set_overtime_rate(candidate, context)

    draft = presensi._create_overtime_coverage_candidate(evidence_id=evidence["id"], actor=_actor(context))

    assert draft["status"] == "draft"
    assert draft["source_type"] == "duty_coverage_full_shift"
    assert draft["coverage_evidence_id"] == evidence["id"]
    assert draft["requested_minutes"] == 480
    assert draft["calculation"]["evidence_minutes"] == 480
    assert draft["calculation"]["eligible_minutes"] == 480
    assert draft["calculation"]["eligibility_status"] == "eligible"
    assert draft["calculation"]["hourly_rate_snapshot"] == 100000
    assert draft["calculation"]["estimated_amount"] == 800000
    assert presensi._create_overtime_coverage_candidate(evidence_id=evidence["id"], actor=_actor(context))["id"] == draft["id"]
    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT COUNT(*) AS total FROM overtime_requests WHERE coverage_evidence_id = ?",
            (evidence["id"],),
        ).fetchone()["total"] == 1
        assert conn.execute(
            "SELECT COUNT(*) AS total FROM overtime_calculations WHERE overtime_request_id = ?",
            (draft["id"],),
        ).fetchone()["total"] == 1
    finally:
        conn.close()
    with pytest.raises(PermissionError, match="timesheet_tenant_scope_denied"):
        presensi._create_overtime_coverage_candidate(
            evidence_id=evidence["id"], actor=_actor(contexts[tenant_b])
        )


def test_phase3_standard_exact_schedule_still_has_zero_extra_minutes():
    assert presensi._overtime_evidence_minutes(
        {
            "scheduled_start": "07:00",
            "scheduled_end": "15:00",
            "actual_checkout": "15:00",
            "attendance_status": "present",
            "net_work_minutes": 480,
        },
        {"day_type": "weekday"},
    ) == 0


def test_phase3_requires_approved_locked_timesheet_and_never_auto_approves(duty_coverage_app):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(tenant_id=tenant_id, case_key=case_key)["evidence"]

    with pytest.raises(ValueError, match="timesheet_missing_or_ambiguous"):
        presensi._create_overtime_coverage_candidate(evidence_id=evidence["id"], actor=_actor(context))

    _approved_timesheet(candidate, context)
    draft = presensi._create_overtime_coverage_candidate(evidence_id=evidence["id"], actor=_actor(context))
    assert draft["status"] == "draft"
    assert draft["approved_at"] is None
    assert draft["locked_at"] is None
    assert draft["calculation"]["lifecycle_status"] == "candidate"


def test_phase3_approved_coverage_is_consumed_by_payroll_only_after_period_lock(
    duty_coverage_app, monkeypatch
):
    context, candidate, _evidence, timesheet, draft = _prepare_coverage_draft(
        duty_coverage_app
    )
    actor = _actor(context)
    employee_email = _employee_email(candidate)
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_day_cycle)

    submitted = presensi._transition_overtime_request(
        draft["id"], action="SUBMIT", actor=actor
    )
    assert submitted["status"] == "submitted"
    with pytest.raises(ValueError, match="locked_overtime_period_required_for_payroll"):
        presensi._canonical_payroll_authority(
            candidate["employee_id"], employee_email, "2026-08", actor=actor
        )

    approved = presensi._transition_overtime_request(
        draft["id"], action="APPROVE", actor=actor, note="Coverage verified."
    )
    assert approved["status"] == "approved"
    assert approved["locked_at"] is not None
    assert approved["calculation"]["lifecycle_status"] == "approved"
    assert approved["calculation"]["locked_at"] is not None
    presensi._transition_overtime_period(
        timesheet["id"], action="LOCK", actor=actor, reason="Payroll cut-off."
    )

    authority = presensi._canonical_payroll_authority(
        candidate["employee_id"], employee_email, "2026-08", actor=actor
    )
    assert authority["overtime_request_ids"] == [draft["id"]]
    assert authority["approved_overtime_minutes"] == 480
    assert authority["approved_overtime_amount"] == pytest.approx(800000)
    payroll_id = presensi._create_payroll_record(
        employee_email,
        "2026-08",
        5_000_000,
        advanced_config={"overtime_amount": 999_999_999},
        require_canonical=True,
        actor=actor,
    )
    payroll = presensi._get_payroll_by_id(payroll_id)
    assert payroll["payroll_authority"]["overtime_request_ids"] == [draft["id"]]
    assert payroll["breakdown"]["overtime"]["amount"] == pytest.approx(800000)

    presensi._transition_overtime_period(
        timesheet["id"], action="REOPEN", actor=actor, reason="Correction window."
    )
    with pytest.raises(ValueError, match="locked_overtime_period_required_for_payroll"):
        presensi._canonical_payroll_authority(
            candidate["employee_id"], employee_email, "2026-08", actor=actor
        )


@pytest.mark.parametrize("terminal_action", ["REJECT", "CANCEL"])
def test_phase3_rejected_or_cancelled_coverage_never_reaches_payroll(
    duty_coverage_app, monkeypatch, terminal_action
):
    context, candidate, _evidence, timesheet, draft = _prepare_coverage_draft(
        duty_coverage_app
    )
    actor = _actor(context)
    if terminal_action == "REJECT":
        presensi._transition_overtime_request(draft["id"], action="SUBMIT", actor=actor)
        terminal = presensi._transition_overtime_request(
            draft["id"], action="REJECT", actor=actor, note="Evidence rejected."
        )
    else:
        terminal = presensi._transition_overtime_request(
            draft["id"], action="CANCEL", actor=actor
        )
    assert terminal["status"] == terminal_action.lower() + ("ed" if terminal_action == "REJECT" else "led")
    presensi._transition_overtime_period(
        timesheet["id"], action="LOCK", actor=actor, reason="Settled without payable coverage."
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_day_cycle)
    authority = presensi._canonical_payroll_authority(
        candidate["employee_id"], _employee_email(candidate), "2026-08", actor=actor
    )
    assert authority["overtime_request_ids"] == []
    assert authority["approved_overtime_minutes"] == 0
    assert authority["approved_overtime_amount"] == 0


def test_phase3_attendance_correction_invalidates_old_coverage_before_approval(
    duty_coverage_app,
):
    context, candidate, _evidence, _timesheet, draft = _prepare_coverage_draft(
        duty_coverage_app
    )
    actor = _actor(context)
    plan = presensi._resolve_employee_work_plan(candidate["user_id"], "2026-08-20")
    conn = presensi._db_connect()
    try:
        correction = presensi._attendance_event_contract_from_payload(
            {
                "tenant_id": context["tenant_id"],
                "employee_id": candidate["employee_id"],
                "employee_user_id": candidate["user_id"],
                "assignment_id": candidate["assignment_id"],
                "client_id": plan["client_id"],
                "site_id": plan["site_id"],
                "event_type": "checkout",
                "event_source": "correction",
                "event_time": "2026-08-20 14:30:00",
                "work_date": "2026-08-20",
                "source_request_id": "coverage-phase3-correction-checkout",
                "metadata": {"correction_type": "update_event"},
            },
            context={"work_plan": plan},
        )
        presensi._insert_attendance_event_contract_with_conn(conn, correction)
        conn.commit()
    finally:
        conn.close()
    correction_result = presensi._canonical_attendance_calculation_run(
        employee_id=candidate["employee_id"],
        start_date="2026-08-20",
        end_date="2026-08-20",
        final=True,
        reopen_reason="Approved source corrected before Overtime approval.",
    )
    assert correction_result["ready_for_ds1"] is True
    corrected = correction_result["days"][0]
    assert corrected["status"] == "early_checkout"

    with pytest.raises(ValueError, match="overtime_coverage_evidence_stale_or_missing"):
        presensi._create_overtime_coverage_candidate(
            evidence_id=draft["coverage_evidence_id"], actor=actor
        )
    presensi._transition_overtime_request(draft["id"], action="SUBMIT", actor=actor)
    with pytest.raises(ValueError, match="overtime_coverage_evidence_stale_or_missing"):
        presensi._transition_overtime_request(
            draft["id"], action="APPROVE", actor=actor, note="Must fail closed."
        )


def test_phase3_migration_is_rerunnable(duty_coverage_app):
    migration = Path(
        "migrations/20260830_overtime_coverage_compensation_phase3.sql"
    ).read_text()
    conn = presensi._db_connect()
    try:
        conn.executescript(migration)
        conn.executescript(migration)
        indexes = {
            row["name"]
            for row in conn.execute("PRAGMA index_list(overtime_requests)").fetchall()
        }
        assert "uq_overtime_request_coverage_evidence" in indexes
    finally:
        conn.close()
