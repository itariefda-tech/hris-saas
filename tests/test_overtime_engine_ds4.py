import pytest

import app as presensi
from tests.test_attendance_calculation_stage5 import (
    _seed_stage5_attendance_events,
    _seed_stage5_base,
)


def _actor(*, tenant_id: int = 50100) -> presensi.User:
    return presensi.User(
        id=59900,
        email="ds4.approver@test.local",
        role="hr_superadmin",
        name="DS4 Approver",
        tier="enterprise",
        tenant_id=tenant_id,
    )


def _prepare_ds4(tmp_path, monkeypatch, *, create_policy: bool = True) -> tuple[dict, presensi.User]:
    db_path = tmp_path / "overtime_engine_ds4.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    actor = _actor()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        _seed_stage5_attendance_events(conn)
        conn.execute(
            """
            UPDATE attendance_events
            SET event_time = '2026-07-18 18:35:00'
            WHERE employee_id = 50500 AND event_type = 'checkout'
            """
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, tier, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                actor.id,
                actor.email,
                actor.name,
                actor.role,
                "hash",
                1,
                actor.tenant_id,
                actor.tier,
                presensi._now_ts(),
            ),
        )
        conn.execute(
            """
            INSERT INTO payroll_employee_profiles (
                employee_id, client_id, site_id, salary_base, overtime_rate,
                created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (50500, 50200, 50300, 5000000, 100000, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    if create_policy:
        presensi._create_overtime_policy(
            {
                "name": "Standard DS4",
                "effective_from": "2026-01-01",
                "minimum_eligible_minutes": 30,
                "rounding_minutes": 30,
                "maximum_daily_minutes": 240,
                "weekday_multiplier": 1.5,
                "rest_day_multiplier": 2,
                "holiday_multiplier": 2,
            },
            actor,
        )
    attendance = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        final=True,
    )
    assert attendance["ready_for_ds1"] is True
    timesheet = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
        actor=actor,
    )
    presensi._transition_timesheet(timesheet["id"], action="SUBMIT", actor=actor)
    approved = presensi._transition_timesheet(
        timesheet["id"],
        action="APPROVE",
        actor=actor,
    )
    return approved, actor


def test_ds4_late_checkout_is_candidate_only_until_explicit_approval(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)

    before = presensi._approved_overtime_for_timesheet(timesheet["id"], actor=actor)
    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=120,
        reason="Approved operational extension.",
        actor=actor,
    )

    assert before["approved_minutes"] == 0
    assert request_row["status"] == "draft"
    assert request_row["calculation"]["evidence_minutes"] == 95
    assert request_row["calculation"]["requested_minutes"] == 120
    assert request_row["calculation"]["eligible_minutes"] == 90
    assert request_row["calculation"]["multiplier"] == pytest.approx(1.5)
    assert request_row["calculation"]["estimated_amount"] == pytest.approx(225000)
    assert presensi._approved_overtime_for_timesheet(timesheet["id"], actor=actor)["approved_minutes"] == 0

    presensi._transition_overtime_request(request_row["id"], action="SUBMIT", actor=actor)
    approved = presensi._transition_overtime_request(
        request_row["id"],
        action="APPROVE",
        actor=actor,
        note="Supervisor verified operational need.",
    )
    authority = presensi._approved_overtime_for_timesheet(timesheet["id"], actor=actor)

    assert approved["status"] == "approved"
    assert approved["locked_at"]
    assert approved["calculation"]["lifecycle_status"] == "approved"
    assert approved["calculation"]["locked_at"]
    assert authority["approved_minutes"] == 90
    assert authority["estimated_amount"] == pytest.approx(225000)


def test_ds4_ineligible_request_cannot_be_approved(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=20,
        reason="Short extension.",
        actor=actor,
        submit=True,
    )

    assert request_row["calculation"]["eligibility_status"] == "ineligible"
    assert request_row["calculation"]["eligible_minutes"] == 0
    assert {
        reason["code"] for reason in request_row["calculation"]["reasons"]
    } >= {"requested_below_minimum", "eligible_below_minimum"}

    with pytest.raises(ValueError, match="overtime_request_ineligible"):
        presensi._transition_overtime_request(
            request_row["id"],
            action="APPROVE",
            actor=actor,
        )

    assert presensi._get_overtime_request(request_row["id"], actor=actor)["status"] == "submitted"


def test_ds4_missing_policy_fails_closed_without_request_row(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch, create_policy=False)

    with pytest.raises(ValueError, match="overtime_policy_missing"):
        presensi._create_overtime_request(
            timesheet_id=timesheet["id"],
            work_date="2026-07-18",
            requested_minutes=60,
            reason="No policy configured.",
            actor=actor,
        )

    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) AS total FROM overtime_requests").fetchone()["total"] == 0
    finally:
        conn.close()


def test_ds4_period_lock_requires_settlement_and_blocks_mutation(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=60,
        reason="Operational extension.",
        actor=actor,
        submit=True,
    )

    with pytest.raises(ValueError, match="overtime_period_has_unsettled_requests"):
        presensi._transition_overtime_period(
            timesheet["id"],
            action="LOCK",
            actor=actor,
            reason="Close period.",
        )

    presensi._transition_overtime_request(
        request_row["id"],
        action="REJECT",
        actor=actor,
        note="Not authorized.",
    )
    locked = presensi._transition_overtime_period(
        timesheet["id"],
        action="LOCK",
        actor=actor,
        reason="All requests settled.",
    )
    assert locked["status"] == "locked"

    with pytest.raises(ValueError, match="overtime_period_locked"):
        presensi._transition_overtime_request(
            request_row["id"],
            action="SUBMIT",
            actor=actor,
        )

    reopened = presensi._transition_overtime_period(
        timesheet["id"],
        action="REOPEN",
        actor=actor,
        reason="New supporting evidence.",
    )
    resubmitted = presensi._transition_overtime_request(
        request_row["id"],
        action="SUBMIT",
        actor=actor,
    )

    assert reopened["status"] == "open"
    assert reopened["lock_version"] == 2
    assert resubmitted["status"] == "submitted"


def test_ds4_tenant_scope_and_data_quality(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=60,
        reason="Operational extension.",
        actor=actor,
    )

    with pytest.raises(PermissionError, match="timesheet_tenant_scope_denied"):
        presensi._get_overtime_request(request_row["id"], actor=_actor(tenant_id=59999))

    report = presensi._overtime_data_quality_report()

    assert report["contract_version"] == presensi.OVERTIME_VERSION
    assert report["ready_for_ds4"] is True
    assert report["blocker_count"] == 0


def test_ds4_api_lists_scoped_overtime_requests(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=60,
        reason="Operational extension.",
        actor=actor,
        submit=True,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    client = flask_app.test_client()
    with client.session_transaction() as session:
        session["user"] = {
            "id": actor.id,
            "email": actor.email,
            "name": actor.name,
            "role": actor.role,
            "tenant_id": actor.tenant_id,
            "tier": actor.tier,
        }

    response = client.get("/api/overtime/requests?status=submitted")
    detail = client.get(f"/api/overtime/requests/{request_row['id']}")

    assert response.status_code == 200
    assert response.get_json()["data"][0]["id"] == request_row["id"]
    assert detail.status_code == 200
    assert detail.get_json()["data"]["calculation"]["eligible_minutes"] == 60


def test_ds4_four_overtime_variables_and_holiday_integration(tmp_path, monkeypatch):
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)

    # 1. Regular hours overtime on 2026-07-18
    req_hours = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=60,
        reason="Lembur jam kerja biasa",
        actor=actor,
        overtime_type="hours",
        submit=True,
    )
    assert req_hours["overtime_type"] == "hours"
    assert req_hours["calculation"]["day_type"] == "weekday"
    assert req_hours["calculation"]["multiplier"] == 1.5

    # 2. Insert holiday on 2026-07-18 and evaluate duty overtime with holiday detection
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO holidays (
                tenant_id, name, holiday_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?)
            """,
            (actor.tenant_id, "Tahun Baru Islam", "2026-07-18", "active", presensi._now_ts()),
        )
        conn.execute(
            "UPDATE overtime_requests SET overtime_type = 'duty', requested_minutes = 480 WHERE id = ?",
            (req_hours["id"],),
        )
        req_row = conn.execute("SELECT * FROM overtime_requests WHERE id = ?", (req_hours["id"],)).fetchone()
        calc = presensi._evaluate_overtime_request_with_conn(conn, req_row, actor=actor)
        conn.commit()
    finally:
        conn.close()

    assert calc["day_type"] == "holiday"
    assert calc["overtime_type"] == "duty"
    assert calc["multiplier"] == 2.0
    evidence = presensi._safe_json_loads(calc["evidence_snapshot_json"], {})
    assert evidence["is_holiday"] is True
    assert evidence["holiday_name"] == "Tahun Baru Islam"
    assert evidence["overtime_type"] == "duty"

    # Lock and approve request
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        conn.execute(
            "UPDATE overtime_requests SET status = 'approved', locked_at = ? WHERE timesheet_id = ?",
            (now, timesheet["id"]),
        )
        conn.execute(
            "UPDATE overtime_calculations SET lifecycle_status = 'approved', locked_at = ? WHERE timesheet_id = ?",
            (now, timesheet["id"]),
        )
        conn.commit()
    finally:
        conn.close()

    # Verify _approved_overtime_for_timesheet aggregates the 4 canonical variables
    ot_summary = presensi._approved_overtime_for_timesheet(timesheet["id"], actor=actor)
    assert ot_summary["duty_holiday"] == 1
    assert ot_summary["amount_duty_holiday"] > 0
    assert ot_summary["hours"] == 0.0
    assert ot_summary["duty_days"] == 0
    assert ot_summary["hours_holiday"] == 0.0

    # Verify payroll engine supports all 4 variables
    from payroll_engine import calculate_overtime
    calc_res = calculate_overtime({
        "overtime_hours": 2.5,
        "overtime_duty_days": 1,
        "overtime_hours_holiday": 1.5,
        "overtime_duty_holiday": 1,
        "overtime_rate": 50000,
        "overtime_duty_rate": 200000,
        "overtime_amount": 550000,
    })
    assert calc_res["hours"] == 2.5
    assert calc_res["duty_days"] == 1
    assert calc_res["hours_holiday"] == 1.5
    assert calc_res["duty_holiday"] == 1
    assert calc_res["amount"] == 550000

