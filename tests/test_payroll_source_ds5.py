import pytest

import app as presensi
from tests.test_overtime_engine_ds4 import _prepare_ds4


def _day_cycle(*_args, **_kwargs):
    return {
        "period": "2026-07",
        "period_start": "2026-07-18",
        "period_end": "2026-07-18",
        "pay_date": "2026-07-18",
        "payroll_schedule": "MONTHLY",
        "payroll_scheme": "FULL_MONTHLY_DEDUCTION",
        "policy_id": None,
        "policy": presensi.DEFAULT_ATTENDANCE_POLICY.copy(),
    }


def _settled_authority(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=120,
        reason="Approved operational extension.",
        actor=actor,
        submit=True,
    )
    presensi._transition_overtime_request(
        request_row["id"],
        action="APPROVE",
        actor=actor,
        note="Verified.",
    )
    presensi._transition_overtime_period(
        timesheet["id"],
        action="LOCK",
        actor=actor,
        reason="Payroll cut-off.",
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _day_cycle)
    return timesheet, actor


def test_ds5_payroll_uses_only_locked_timesheet_and_overtime(tmp_path, monkeypatch):
    timesheet, actor = _settled_authority(tmp_path, monkeypatch)

    payroll_id = presensi._create_payroll_record(
        "stage5@test.local",
        "2026-07",
        5_000_000,
        advanced_config={"overtime_amount": 999_999_999},
        require_canonical=True,
        actor=actor,
    )
    payroll = presensi._get_payroll_by_id(payroll_id)

    assert payroll["official_calculation_source"] == "approved_timesheet_and_overtime"
    assert payroll["canonical_source_locked"] is True
    assert payroll["payroll_authority"]["contract_version"] == presensi.PAYROLL_SOURCE_VERSION
    assert payroll["payroll_authority"]["timesheet_id"] == timesheet["id"]
    assert payroll["payroll_authority"]["approved_overtime_minutes"] == 90
    assert payroll["payroll_authority"]["approved_overtime_amount"] == pytest.approx(225_000)
    assert payroll["breakdown"]["overtime"]["amount"] == pytest.approx(225_000)

    approved = presensi._approve_payroll_record(payroll_id, actor)
    assert approved["status"] == "approved"
    assert presensi._payroll_source_data_quality_report()["ready_for_ds5"] is True


def test_ds5_uses_verified_logistics_registration_installment_for_active_period(tmp_path, monkeypatch):
    timesheet, actor = _settled_authority(tmp_path, monkeypatch)
    from services import logistics_onboarding

    conn = presensi._db_connect()
    try:
        logistics_onboarding.ensure_schema(conn)
        checklist = logistics_onboarding.create_checklist(conn, {
            "tenant_id": 50100,
            "employee_id": 50500,
            "site_id": 50300,
            "assignment_id": 50300,
            "form_date": "2026-07-01",
            "registration_fee": {
                "total_fee": 1200,
                "down_payment": 0,
                "tenor_months": 3,
                "deduction_start_period": "2026-07-01",
            },
        }, user_id=actor.id)
        logistics_onboarding.sync_registration_fee_to_payroll(conn, checklist["id"], user_id=actor.id)
        conn.commit()
    finally:
        conn.close()

    active = presensi._payroll_logistics_registration_installments(50500, 50300, "2026-07", 50100)
    expired = presensi._payroll_logistics_registration_installments(50500, 50300, "2026-10", 50100)
    assert active["status"] == "ACTIVE"
    assert active["amount"] == pytest.approx(400)
    assert active["installments"][0]["installment_number"] == 1
    assert expired["status"] == "NO_ACTIVE_INSTALLMENT"

    monkeypatch.setattr(presensi, "_resolve_pay_cycle", lambda *a, **k: {**_day_cycle(), "site_id": 50300})
    payroll_id = presensi._create_payroll_record(
        "stage5@test.local", "2026-07", 5_000_000,
        require_canonical=True, actor=actor,
    )
    payroll = presensi._get_payroll_by_id(payroll_id)
    deductions = payroll["breakdown"]["deductions"]["custom"]["items"]
    assert deductions["logistics_registration"] == pytest.approx(400)


def test_ds5_fails_closed_until_overtime_period_is_locked(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _day_cycle)

    with pytest.raises(ValueError, match="locked_overtime_period_required_for_payroll"):
        presensi._create_payroll_record(
            "stage5@test.local",
            "2026-07",
            5_000_000,
            require_canonical=True,
            actor=actor,
        )

    presensi._transition_overtime_period(
        timesheet["id"],
        action="LOCK",
        actor=actor,
        reason="No overtime requests for this cut-off.",
    )
    payroll_id = presensi._create_payroll_record(
        "stage5@test.local",
        "2026-07",
        5_000_000,
        require_canonical=True,
        actor=actor,
    )
    assert payroll_id > 0


def test_ds5_legacy_payroll_cannot_be_approved(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _day_cycle)
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO payroll (
                employee_id, employee_email, period, salary_base, total_gaji,
                official_calculation_source, status, created_at
            ) VALUES (50500, 'stage5@test.local', '2026-07', 5000000, 5000000,
                      'attendance_summary_by_cycle', 'draft', ?)
            """,
            (presensi._now_ts(),),
        )
        payroll_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="canonical_payroll_authority_required"):
        presensi._approve_payroll_record(payroll_id, actor)

    report = presensi._payroll_source_data_quality_report()
    assert report["ready_for_ds5"] is True
    historical = presensi._get_payroll_by_id(payroll_id)
    assert historical["is_historical_legacy"] is True
    assert historical["read_only"] is True


def test_ds5_stale_authority_cannot_be_approved(tmp_path, monkeypatch):
    _timesheet, actor = _settled_authority(tmp_path, monkeypatch)
    payroll_id = presensi._create_payroll_record(
        "stage5@test.local",
        "2026-07",
        5_000_000,
        require_canonical=True,
        actor=actor,
    )

    presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        reopen_reason="Source correction after Payroll draft.",
        actor=actor,
    )

    with pytest.raises(ValueError, match="canonical_payroll_authority_stale"):
        presensi._approve_payroll_record(payroll_id, actor)
