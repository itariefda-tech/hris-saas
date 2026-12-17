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


def test_client_dashboard_overtime_review_and_approved_history(tmp_path, monkeypatch):
    timesheet, tenant_actor = _prepare_ds4(tmp_path, monkeypatch)
    client_actor = presensi.User(
        id=59901,
        email="client.pic@test.local",
        role="client_admin",
        name="Client PIC",
        tier="enterprise",
        tenant_id=50100,
        client_id=50200,
        site_id=50300,
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at)
            VALUES (50301, 50100, 50200, 'Stage5 Site 2', 'Asia/Jakarta', 1, ?)
            """,
            (presensi._now_ts(),),
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, client_id, site_id, tier, created_at
            ) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
            """,
            (
                client_actor.id,
                client_actor.email,
                client_actor.name,
                client_actor.role,
                "hash",
                client_actor.tenant_id,
                client_actor.client_id,
                client_actor.site_id,
                client_actor.tier,
                presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._set_client_user_sites(client_actor.id, 50200, [50300, 50301])

    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=60,
        reason="Arahan PIC secara verbal; penambahan jam kerja.",
        actor=tenant_actor,
        overtime_type="hours",
        overtime_category="shift_extension",
        submit=True,
    )
    duty_request = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=480,
        reason="Arahan PIC secara verbal; duty pengganti.",
        actor=tenant_actor,
        overtime_type="duty",
        overtime_category="duty_replacement",
        evidence_source="admin_work_time",
        submit=True,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": client_actor.id,
                "email": client_actor.email,
                "name": client_actor.name,
                "role": client_actor.role,
                "tier": client_actor.tier,
                "tenant_id": client_actor.tenant_id,
                "client_id": client_actor.client_id,
                "site_id": client_actor.site_id,
            }
            session["client_active_site_id"] = 50300
            session["csrf_token"] = "csrf-client-overtime"

        inbox = client.get("/api/overtime/requests?limit=200")
        assert inbox.status_code == 200
        inbox_data = inbox.get_json()["data"]
        assert len(inbox_data) == 2
        assert {row["overtime_type"] for row in inbox_data} == {"hours", "duty"}
        assert all(row["employee_name"] == "Stage5 Worker" for row in inbox_data)
        assert next(row for row in inbox_data if row["id"] == request_row["id"])["overtime_category"] == "shift_extension"
        assert next(row for row in inbox_data if row["id"] == duty_request["id"])["overtime_category"] == "duty_replacement"
        assert all(row["allowed_actions"]["approve"] is True for row in inbox_data)
        assert all(row["allowed_actions"]["approval_routing_active"] is False for row in inbox_data)

        with monkeypatch.context() as patch:
            patch.setattr(presensi, "_overtime_has_active_routing_with_conn", lambda _conn, _id: True)
            routed = client.get("/api/overtime/requests?status=submitted")
            routed_action = routed.get_json()["data"][0]["allowed_actions"]
            assert routed_action["approval_routing_active"] is True
            assert routed_action["approve"] is False

        with client.session_transaction() as session:
            session["client_active_site_id"] = 50301
        other_site_inbox = client.get("/api/overtime/requests?limit=200")
        assert other_site_inbox.status_code == 200
        assert other_site_inbox.get_json()["data"] == []
        hidden_detail = client.get(f"/api/overtime/requests/{request_row['id']}")
        assert hidden_detail.status_code == 403

        forbidden_create = client.post(
            "/api/overtime/requests",
            headers={"X-CSRF-Token": "csrf-client-overtime"},
            json={"timesheet_id": timesheet["id"], "work_date": "2026-07-18", "requested_minutes": 60, "reason": "PIC"},
        )
        assert forbidden_create.status_code == 403

        with client.session_transaction() as session:
            session["client_active_site_id"] = 50300
        approved = client.post(
            f"/api/overtime/requests/{request_row['id']}/approve",
            headers={"X-CSRF-Token": "csrf-client-overtime"},
            json={"note": "Disetujui sesuai arahan PIC."},
        )
        assert approved.status_code == 200
        approved_data = approved.get_json()["data"]
        assert approved_data["status"] == "approved"
        assert approved_data["calculation"]["lifecycle_status"] == "approved"
        assert approved_data["calculation"]["locked_at"]
        assert approved_data["overtime_period_status"] == "open"

        history = client.get("/api/overtime/requests?status=approved&limit=8")
        assert history.status_code == 200
        history_data = history.get_json()["data"]
        assert [row["id"] for row in history_data] == [request_row["id"]]
        assert history_data[0]["overtime_period_status"] == "open"

        rejected_duty = client.post(
            f"/api/overtime/requests/{duty_request['id']}/reject",
            headers={"X-CSRF-Token": "csrf-client-overtime"},
            json={"note": "Duty pengganti belum memiliki konfirmasi operasional."},
        )
        assert rejected_duty.status_code == 200
        presensi._transition_overtime_period(
            timesheet["id"],
            action="LOCK",
            actor=tenant_actor,
            reason="Finalisasi periode Overtime test.",
        )
        locked_history = client.get("/api/overtime/requests?status=approved&limit=8")
        assert locked_history.status_code == 200
        locked_row = locked_history.get_json()["data"][0]
        assert locked_row["overtime_period_status"] == "locked"
        assert locked_row["overtime_period_lock_version"] == 1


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


def test_overtime_pp35_salary_basis_toggle(tmp_path, monkeypatch) -> None:
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch, create_policy=False)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE payroll_employee_profiles SET salary_base = 5000000, tunjangan = 1000000 WHERE employee_id = 50500"
        )
        conn.commit()
    finally:
        conn.close()

    presensi._create_overtime_policy(
        {
            "name": "PP35 Base Only",
            "effective_from": "2026-07-01",
            "minimum_eligible_minutes": 30,
            "rounding_minutes": 30,
            "maximum_daily_minutes": 240,
            "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2.0,
            "holiday_multiplier": 2.0,
            "calculation_mode": "GOVERNMENT_PP35",
            "pp35_salary_basis": "base_salary_only",
            "pp35_work_pattern": "5_days",
        },
        actor,
    )
    req = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=90,
        reason="PP35 base only test",
        actor=actor,
        overtime_type="hours",
    )
    calc_base = req["calculation"]
    assert calc_base["eligible_minutes"] == 90
    assert calc_base["hourly_rate_snapshot"] == round(5000000 / 173.0, 2)
    assert calc_base["estimated_amount"] == round(2.5 * round(5000000 / 173.0, 2), 2)

    presensi._create_overtime_policy(
        {
            "name": "PP35 Base + Fixed Allowances",
            "effective_from": "2026-07-01",
            "minimum_eligible_minutes": 30,
            "rounding_minutes": 30,
            "maximum_daily_minutes": 240,
            "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2.0,
            "holiday_multiplier": 2.0,
            "calculation_mode": "GOVERNMENT_PP35",
            "pp35_salary_basis": "base_plus_fixed_allowances",
            "pp35_work_pattern": "5_days",
        },
        actor,
    )
    conn = presensi._db_connect()
    try:
        req_row = conn.execute("SELECT * FROM overtime_requests WHERE id = ?", (req["id"],)).fetchone()
        calc_plus = presensi._evaluate_overtime_request_with_conn(conn, req_row, actor=actor)
        conn.commit()
    finally:
        conn.close()
    assert calc_plus["hourly_rate_snapshot"] == round(6000000 / 173.0, 2)
    assert calc_plus["estimated_amount"] == round(2.5 * round(6000000 / 173.0, 2), 2)


def test_overtime_admin_work_time_off_day_hours(tmp_path, monkeypatch) -> None:
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch, create_policy=False)
    presensi._create_overtime_policy(
        {
            "name": "PP35 Off Day",
            "effective_from": "2026-07-01",
            "minimum_eligible_minutes": 30,
            "rounding_minutes": 30,
            "maximum_daily_minutes": 480,
            "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2.0,
            "holiday_multiplier": 2.0,
            "calculation_mode": "GOVERNMENT_PP35",
            "pp35_salary_basis": "base_salary_only",
            "pp35_work_pattern": "5_days",
        },
        actor,
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            UPDATE timesheet_entries
            SET attendance_status = 'off_day', net_work_minutes = 0,
                scheduled_start = NULL, scheduled_end = NULL,
                actual_checkin = NULL, actual_checkout = NULL,
                source_snapshot_json = '{"day_type": "off_day"}'
            WHERE timesheet_id = ? AND work_date = '2026-07-18'
            """,
            (timesheet["id"],),
        )
        conn.commit()
    finally:
        conn.close()

    req = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=240,
        reason="Instruksi lembur 4 jam saat off",
        actor=actor,
        overtime_type="hours",
        overtime_category="off_day_hours",
        evidence_source="admin_work_time",
    )
    assert req["overtime_category"] == "off_day_hours"
    assert req["evidence_source"] == "admin_work_time"
    assert req["calculation"]["eligibility_status"] == "eligible"
    assert req["calculation"]["eligible_minutes"] == 240
    assert req["calculation"]["day_type"] == "rest_day"
    hourly = round(5000000 / 173.0, 2)
    assert req["calculation"]["estimated_amount"] == round(4.0 * 2.0 * hourly, 2)


def test_overtime_same_day_duty_plus_hours(tmp_path, monkeypatch) -> None:
    timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE payroll_employee_profiles SET overtime_duty_rate = 250000 WHERE employee_id = 50500"
        )
        conn.commit()
    finally:
        conn.close()

    duty_req = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=480,
        reason="Penebalan personil 1 shift",
        actor=actor,
        overtime_type="duty",
        overtime_category="duty_reinforcement",
        evidence_source="admin_work_time",
        submit=True,
    )
    hours_req = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=120,
        reason="Tambahan 2 jam setelah duty",
        actor=actor,
        overtime_type="hours",
        overtime_category="shift_extension",
        evidence_source="admin_work_time",
        submit=True,
    )
    assert duty_req["id"] != hours_req["id"]
    assert duty_req["calculation"]["eligible_minutes"] == 480
    assert hours_req["calculation"]["eligible_minutes"] == 120

    presensi._transition_overtime_request(duty_req["id"], action="APPROVE", actor=actor, note="OK")
    presensi._transition_overtime_request(hours_req["id"], action="APPROVE", actor=actor, note="OK")
    presensi._transition_overtime_period(timesheet["id"], action="LOCK", actor=actor, reason="Lock payroll")

    summary = presensi._approved_overtime_for_timesheet(timesheet["id"], actor=actor)
    assert summary["duty_days"] == 1
    assert summary["hours"] == 2.0
    assert summary["amount_duty"] == 500000.0
    assert summary["amount_hours"] == 300000.0


def test_overtime_legacy_unique_key_migration(tmp_path) -> None:
    import sqlite3

    db_path = tmp_path / "legacy_ot.db"
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("CREATE TABLE timesheets (id INTEGER PRIMARY KEY)")
        conn.execute("CREATE TABLE timesheet_entries (id INTEGER PRIMARY KEY)")
        conn.execute("CREATE TABLE duty_coverage_cases (id INTEGER PRIMARY KEY)")
        conn.execute("CREATE TABLE employee_rosters (id INTEGER PRIMARY KEY)")
        conn.execute("CREATE TABLE attendance_calculations (id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO timesheets (id) VALUES (1)")
        conn.execute("INSERT INTO timesheet_entries (id) VALUES (10)")
        conn.execute(
            """
            CREATE TABLE overtime_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_key TEXT NOT NULL UNIQUE,
                contract_version TEXT NOT NULL,
                tenant_id INTEGER NOT NULL,
                timesheet_id INTEGER NOT NULL,
                timesheet_entry_id INTEGER NOT NULL,
                employee_id INTEGER NOT NULL,
                work_date TEXT NOT NULL,
                requested_minutes INTEGER NOT NULL,
                overtime_type TEXT NOT NULL DEFAULT 'hours',
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'draft',
                source_snapshot_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                UNIQUE(timesheet_id, work_date)
            )
            """
        )
        conn.execute(
            """
            INSERT INTO overtime_requests (
                request_key, contract_version, tenant_id, timesheet_id, timesheet_entry_id,
                employee_id, work_date, requested_minutes, overtime_type, reason, status,
                source_snapshot_json, created_at
            ) VALUES ('k1', 'v1', 1, 1, 10, 5, '2026-07-18', 120, 'hours', 'Legacy', 'draft', '{}', '2026-07-18')
            """
        )
        presensi._ensure_overtime_schema(conn)
        conn.execute(
            """
            INSERT INTO overtime_requests (
                request_key, contract_version, tenant_id, timesheet_id, timesheet_entry_id,
                employee_id, work_date, requested_minutes, overtime_type, reason, status,
                source_snapshot_json, created_at
            ) VALUES ('k2', 'v1', 1, 1, 10, 5, '2026-07-18', 480, 'duty', 'New duty', 'draft', '{}', '2026-07-18')
            """
        )
        count = conn.execute("SELECT COUNT(*) FROM overtime_requests").fetchone()[0]
        assert count == 2
    finally:
        conn.close()

