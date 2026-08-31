from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_overtime_coverage_compensation_phase2 import (
    _actor,
    _apply_off_day_coverage,
    _create_policy,
    _persist_completed_attendance,
)
from tests.test_overtime_coverage_compensation_phase3 import (
    _employee_email,
    _set_overtime_rate,
)


PERIOD_START = "2026-08-01"
PERIOD_END = "2026-08-21"


def _closed_cycle(*_args, **_kwargs):
    return {
        "period": "2026-08",
        "period_start": PERIOD_START,
        "period_end": PERIOD_END,
        "pay_date": PERIOD_END,
        "cutoff_status": "CLOSED",
        "payroll_schedule": "MONTHLY",
        "payroll_scheme": "FULL_MONTHLY_DEDUCTION",
        "policy_id": None,
        "policy": presensi.DEFAULT_ATTENDANCE_POLICY.copy(),
    }


def _single_day_cycle(*_args, **_kwargs):
    payload = _closed_cycle()
    payload.update({"period_start": "2026-08-20", "period_end": "2026-08-20"})
    return payload


def _ensure_origin_assignment(context):
    conn = presensi._db_connect()
    try:
        row = conn.execute(
            "SELECT id FROM assignments WHERE employee_id = ? AND status = 'ACTIVE' LIMIT 1",
            (context["employee_id"],),
        ).fetchone()
        if row:
            return int(row["id"])
        cursor = conn.execute(
            """
            INSERT INTO assignments (
                employee_id, employee_user_id, tenant_id, client_id, site_id,
                job_title, start_date, status, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'Security Officer', '2026-01-01', 'ACTIVE', ?, ?)
            """,
            (
                context["employee_id"], context["employee_user_id"], context["tenant_id"],
                context["client_id"], context["site_id"], presensi._now_ts(), presensi._now_ts(),
            ),
        )
        conn.commit()
        return int(cursor.lastrowid)
    finally:
        conn.close()


def _seed_final_day(*, identity, work_date, status, is_off_day=False, leave_context=None):
    has_punches = status in {"present", "late"}
    snapshot = {
        "calculation_version": presensi.ATTENDANCE_CANONICAL_CALCULATION_VERSION,
        "tenant_id": identity["tenant_id"],
        "employee_id": identity["employee_id"],
        "employee_user_id": identity["employee_user_id"],
        "employee_email": identity["employee_email"],
        "assignment_id": identity["assignment_id"],
        "client_id": identity["client_id"],
        "site_id": identity["site_id"],
        "work_date": work_date,
        "source_system": "phase4_fixture",
        "status": status,
        "scheduled_start": "07:00" if not is_off_day else None,
        "scheduled_end": "15:00" if not is_off_day else None,
        "actual_checkin": "07:00" if has_punches else None,
        "actual_checkout": "15:00" if has_punches else None,
        "late_minutes": 0,
        "early_checkout_minutes": 0,
        "gross_work_minutes": 480 if has_punches else 0,
        "break_minutes": 0,
        "net_work_minutes": 480 if has_punches else 0,
        "day_type": "rest_day" if is_off_day else "leave" if status == "on_leave" else "work_day",
        "leave_context": leave_context,
        "work_plan_snapshot": {"is_off_day": is_off_day, "minimum_work_minutes": 480},
        "blockers": [],
        "warnings": [],
    }
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance_calculations (
                calculation_key, result_version, calculation_version, tenant_id,
                employee_id, employee_user_id, employee_email, assignment_id,
                client_id, site_id, work_date, source_system, status,
                lifecycle_status, scheduled_start, scheduled_end, actual_checkin,
                actual_checkout, gross_work_minutes, break_minutes, net_work_minutes,
                work_plan_snapshot_json, blockers_json, warnings_json, result_json,
                is_active, finalized_at, created_at
            ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'phase4_fixture', ?, 'final',
                      ?, ?, ?, ?, ?, 0, ?, ?, '[]', '[]', ?, 1, ?, ?)
            """,
            (
                f"phase4-{identity['employee_id']}-{work_date}",
                presensi.ATTENDANCE_CANONICAL_CALCULATION_VERSION,
                identity["tenant_id"], identity["employee_id"], identity["employee_user_id"],
                identity["employee_email"], identity["assignment_id"], identity["client_id"],
                identity["site_id"], work_date, status, snapshot["scheduled_start"],
                snapshot["scheduled_end"], snapshot["actual_checkin"], snapshot["actual_checkout"],
                snapshot["gross_work_minutes"], snapshot["net_work_minutes"],
                json.dumps(snapshot["work_plan_snapshot"], sort_keys=True),
                json.dumps(snapshot, sort_keys=True), presensi._now_ts(), presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _identity(context, *, candidate=None):
    if candidate:
        return {
            "tenant_id": context["tenant_id"], "employee_id": candidate["employee_id"],
            "employee_user_id": candidate["user_id"], "employee_email": candidate["email"],
            "assignment_id": candidate["assignment_id"], "client_id": context["client_id"],
            "site_id": context["site_id"],
        }
    return {
        "tenant_id": context["tenant_id"], "employee_id": context["employee_id"],
        "employee_user_id": context["employee_user_id"],
        "employee_email": f"duty-absent-a@test.local",
        "assignment_id": _ensure_origin_assignment(context), "client_id": context["client_id"],
        "site_id": context["site_id"],
    }


def _approve_timesheet(employee_id, actor):
    timesheet = presensi._canonical_timesheet_generate(
        employee_id=employee_id, period_start=PERIOD_START, period_end=PERIOD_END, actor=actor
    )
    assert timesheet["ready_for_ds3"] is True
    presensi._transition_timesheet(timesheet["id"], action="SUBMIT", actor=actor)
    return presensi._transition_timesheet(timesheet["id"], action="APPROVE", actor=actor)


def _set_profile(identity, *, scheme, overtime_rate=0):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO payroll_employee_profiles (
                employee_id, client_id, site_id, salary_base, overtime_rate,
                payroll_scheme, created_at
            ) VALUES (?, ?, ?, 5000000, ?, ?, ?)
            ON CONFLICT(employee_id) DO UPDATE SET
                salary_base = excluded.salary_base,
                overtime_rate = excluded.overtime_rate,
                payroll_scheme = excluded.payroll_scheme
            """,
            (
                identity["employee_id"], identity["client_id"], identity["site_id"],
                overtime_rate, scheme, presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _prepare_reconciliation(duty_coverage_app, *, scheme):
    application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    actor = _actor(context)
    case_key, candidate = _apply_off_day_coverage(application, db_path, context)
    _create_policy(context)
    _persist_completed_attendance(candidate, tenant_id)
    evidence = presensi._classify_overtime_coverage_extra_duty(
        tenant_id=tenant_id, case_key=case_key
    )["evidence"]

    origin = _identity(context)
    replacement = _identity(context, candidate=candidate)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE leave_requests SET status = 'rejected', updated_at = ? WHERE employee_id = ?",
            (presensi._now_ts(), origin["employee_id"]),
        )
        conn.commit()
    finally:
        conn.close()

    for offset in range(19):
        work_date = (date(2026, 8, 1) + timedelta(days=offset)).isoformat()
        _seed_final_day(identity=origin, work_date=work_date, status="present")
        _seed_final_day(identity=replacement, work_date=work_date, status="present")
    _seed_final_day(identity=origin, work_date="2026-08-20", status="absent")
    _seed_final_day(identity=origin, work_date="2026-08-21", status="off_day", is_off_day=True)
    _seed_final_day(identity=replacement, work_date="2026-08-21", status="present")

    origin_timesheet = _approve_timesheet(origin["employee_id"], actor)
    replacement_timesheet = _approve_timesheet(replacement["employee_id"], actor)
    _set_profile(origin, scheme=scheme)
    _set_profile(replacement, scheme=scheme, overtime_rate=100000)
    draft = presensi._create_overtime_coverage_candidate(evidence_id=evidence["id"], actor=actor)
    presensi._transition_overtime_request(draft["id"], action="SUBMIT", actor=actor)
    presensi._transition_overtime_request(draft["id"], action="APPROVE", actor=actor)
    presensi._transition_overtime_period(
        origin_timesheet["id"], action="LOCK", actor=actor, reason="No origin overtime."
    )
    presensi._transition_overtime_period(
        replacement_timesheet["id"], action="LOCK", actor=actor, reason="Coverage approved."
    )
    return actor, origin, replacement, origin_timesheet, replacement_timesheet, draft


@pytest.mark.parametrize("scheme", ["PRORATED_ATTENDANCE", "FULL_MONTHLY_DEDUCTION"])
def test_phase4_reconciles_origin_19_of_20_and_replacement_base_plus_coverage_once(
    duty_coverage_app, monkeypatch, scheme
):
    actor, origin, replacement, origin_timesheet, replacement_timesheet, draft = (
        _prepare_reconciliation(duty_coverage_app, scheme=scheme)
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_cycle)

    origin_payroll_id = presensi._create_payroll_record(
        origin["employee_email"], "2026-08", 5_000_000, require_canonical=True, actor=actor
    )
    replacement_payroll_id = presensi._create_payroll_record(
        replacement["employee_email"], "2026-08", 5_000_000,
        advanced_config={"overtime_amount": 999_999_999}, require_canonical=True, actor=actor,
    )
    origin_payroll = presensi._get_payroll_by_id(origin_payroll_id)
    replacement_payroll = presensi._get_payroll_by_id(replacement_payroll_id)

    assert origin_timesheet["summary"]["scheduled_work_days"] == 20
    assert origin_timesheet["summary"]["present_days"] == 19
    assert origin_timesheet["summary"]["absent_days"] == 1
    assert origin_timesheet["summary"]["net_work_minutes"] == 19 * 480
    assert origin_payroll["attendance_days"] == 19
    assert origin_payroll["working_days"] == 20
    assert origin_payroll["gross_salary"] == pytest.approx(
        4_750_000 if scheme == "PRORATED_ATTENDANCE" else 5_000_000
    )
    assert origin_payroll["potongan_absen"] == pytest.approx(
        0 if scheme == "PRORATED_ATTENDANCE" else 250_000
    )
    assert origin_payroll["total_gaji"] == pytest.approx(4_750_000)

    assert replacement_timesheet["summary"]["scheduled_work_days"] == 21
    assert replacement_timesheet["summary"]["present_days"] == 21
    assert replacement_timesheet["summary"]["net_work_minutes"] == 21 * 480
    assert replacement_payroll["gross_salary"] == pytest.approx(5_000_000)
    assert replacement_payroll["breakdown"]["overtime"]["amount"] == pytest.approx(800_000)
    assert replacement_payroll["total_gaji"] == pytest.approx(5_800_000)
    assert replacement_payroll["payroll_authority"]["overtime_request_ids"] == [draft["id"]]
    assert replacement_payroll["official_calculation_source"] == "approved_timesheet_and_overtime"


@pytest.mark.parametrize(
    ("request_kind", "expected_attendance", "expected_absent"),
    [("annual_leave", 1, 0), ("unpaid_leave", 0, 1)],
)
def test_phase4_paid_leave_is_paid_but_unpaid_leave_remains_deductible(
    request_kind, expected_attendance, expected_absent
):
    summary = presensi._attendance_summary_contract_from_days(
        [
            {
                "status": "on_leave",
                "source_system": "leave_requests",
                "leave_context": {"leave_type": "izin", "request_kind": request_kind},
                "work_plan_snapshot": {"is_off_day": False},
                "blockers": [],
            }
        ]
    )
    assert summary["scheduled_work_days"] == 1
    assert summary["attendance_days"] == 0
    assert summary["absent_days"] == expected_absent
    paid_days = summary["paid_leave_days"]
    payroll_attendance_days = summary["attendance_days"] + paid_days
    assert payroll_attendance_days == expected_attendance


@pytest.mark.parametrize(
    ("request_kind", "expected_attendance", "expected_absent", "expected_total"),
    [("annual_leave", 1, 0, 5_000_000), ("unpaid_leave", 0, 1, 0)],
)
def test_phase4_approved_leave_pay_status_reaches_canonical_payroll(
    duty_coverage_app,
    monkeypatch,
    request_kind,
    expected_attendance,
    expected_absent,
    expected_total,
):
    _application, db_path, contexts, tenant_id, _ = duty_coverage_app
    context = contexts[tenant_id]
    _prepare_phase2(db_path, context, create_case=False)
    origin = _identity(context)
    actor = _actor(context)
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO leave_requests (
                employee_id, employee_user_id, assignment_id, employee_email,
                client_id, site_id, leave_type, request_kind, date_from, date_to,
                reason, status, approved_at, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 'izin', ?, '2026-08-20', '2026-08-20',
                      'Phase 4 approved leave fixture', 'approved', ?, ?, ?)
            """,
            (
                origin["employee_id"], origin["employee_user_id"], origin["assignment_id"],
                origin["employee_email"], origin["client_id"], origin["site_id"], request_kind,
                presensi._now_ts(), presensi._now_ts(), presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    attendance = presensi._canonical_attendance_calculation_run(
        employee_id=origin["employee_id"],
        start_date="2026-08-20",
        end_date="2026-08-20",
        final=True,
    )
    assert attendance["ready_for_ds1"] is True
    assert attendance["days"][0]["status"] == "on_leave"
    timesheet = presensi._canonical_timesheet_generate(
        employee_id=origin["employee_id"],
        period_start="2026-08-20",
        period_end="2026-08-20",
        actor=actor,
    )
    presensi._transition_timesheet(timesheet["id"], action="SUBMIT", actor=actor)
    approved = presensi._transition_timesheet(timesheet["id"], action="APPROVE", actor=actor)
    _set_profile(origin, scheme="FULL_MONTHLY_DEDUCTION")
    presensi._transition_overtime_period(
        approved["id"], action="LOCK", actor=actor, reason="No overtime."
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _single_day_cycle)

    payroll_id = presensi._create_payroll_record(
        origin["employee_email"], "2026-08", 5_000_000, require_canonical=True, actor=actor
    )
    payroll = presensi._get_payroll_by_id(payroll_id)
    assert payroll["attendance_days"] == expected_attendance
    assert payroll["absent_days"] == expected_absent
    assert payroll["total_gaji"] == pytest.approx(expected_total)
    assert payroll["payroll_authority"]["attendance_summary"]["paid_leave_days"] == (
        1 if request_kind == "annual_leave" else 0
    )
    assert payroll["payroll_authority"]["attendance_summary"]["unpaid_leave_days"] == (
        1 if request_kind == "unpaid_leave" else 0
    )


def test_phase4_reopen_invalidates_draft_authority_and_never_rewrites_approved_payroll(
    duty_coverage_app, monkeypatch
):
    actor, _origin, replacement, _origin_timesheet, replacement_timesheet, draft = (
        _prepare_reconciliation(duty_coverage_app, scheme="FULL_MONTHLY_DEDUCTION")
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_cycle)
    payroll_id = presensi._create_payroll_record(
        replacement["employee_email"], "2026-08", 5_000_000,
        advanced_config={"overtime_amount": 1}, require_canonical=True, actor=actor,
    )
    first = presensi._get_payroll_by_id(payroll_id)
    first_lock_version = first["payroll_authority"]["overtime_period_lock_version"]

    presensi._transition_overtime_period(
        replacement_timesheet["id"], action="REOPEN", actor=actor,
        reason="Payroll draft correction window.",
    )
    with pytest.raises(ValueError, match="canonical_payroll_authority_stale"):
        presensi._approve_payroll_record(payroll_id, actor)

    presensi._transition_overtime_period(
        replacement_timesheet["id"], action="LOCK", actor=actor,
        reason="Correction reviewed and settled.",
    )
    regenerated_id = presensi._create_payroll_record(
        replacement["employee_email"], "2026-08", 5_000_000,
        advanced_config={"overtime_amount": 777_777_777}, require_canonical=True, actor=actor,
    )
    assert regenerated_id == payroll_id
    regenerated = presensi._get_payroll_by_id(payroll_id)
    assert regenerated["payroll_authority"]["overtime_period_lock_version"] > first_lock_version
    assert regenerated["payroll_authority"]["overtime_request_ids"] == [draft["id"]]
    assert regenerated["breakdown"]["overtime"]["amount"] == pytest.approx(800_000)
    approved = presensi._approve_payroll_record(payroll_id, actor)
    approved_snapshot = json.dumps(approved["payroll_authority"], sort_keys=True)

    presensi._transition_overtime_period(
        replacement_timesheet["id"], action="REOPEN", actor=actor,
        reason="Post-payroll correction must preserve history.",
    )
    with pytest.raises(ValueError, match="Payroll approved tidak dapat digenerate ulang"):
        presensi._create_payroll_record(
            replacement["employee_email"], "2026-08", 5_000_000,
            require_canonical=True, actor=actor,
        )
    preserved = presensi._get_payroll_by_id(payroll_id)
    assert preserved["status"] == "approved"
    assert json.dumps(preserved["payroll_authority"], sort_keys=True) == approved_snapshot
    assert preserved["breakdown"]["overtime"]["amount"] == pytest.approx(800_000)
