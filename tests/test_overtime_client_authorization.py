import json
from datetime import date, timedelta

import pytest

import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _employee() -> presensi.User:
    return presensi.User(
        id=50400,
        email="stage5@test.local",
        role="employee",
        name="Stage5 Worker",
        tenant_id=50100,
        client_id=50200,
        site_id=50300,
    )


def _client_pic() -> presensi.User:
    return presensi.User(
        id=50900,
        email="client.pic@test.local",
        role="client_admin",
        name="Client PIC",
        tenant_id=50100,
        client_id=50200,
        site_id=50300,
    )


def _prepare_authorization_db(tmp_path, monkeypatch):
    db_path = tmp_path / "overtime_client_authorization.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    employee = _employee()
    pic = _client_pic()
    today = presensi._attendance_business_date_for_user(employee)
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            "INSERT INTO users (id,email,name,role,password_hash,is_active,tenant_id,client_id,site_id,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (pic.id, pic.email, pic.name, pic.role, "hash", 1, pic.tenant_id, pic.client_id, pic.site_id, presensi._now_ts()),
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
        # The shared fixture contains today's roster. Use its site-local business date
        # in the attendance event used to authorize the Employee request.
        plan = presensi._resolve_employee_work_plan_with_conn(conn, employee.id, today, employee_id=50500)
        context = presensi._resolve_attendance_context_with_conn(conn, employee_id=50500, work_date=today)
        checkin_at = presensi._attendance_local_now("Asia/Jakarta") - presensi.timedelta(minutes=5)
        checkin = presensi._attendance_event_contract_from_payload(
            {
                "action": "checkin",
                "event_source": "self_service",
                "event_time": checkin_at.isoformat(timespec="seconds"),
                "work_date": today,
                "source_record_id": 990001,
            },
            context=context,
        )
        presensi._insert_attendance_event_contract_with_conn(conn, checkin)
        conn.commit()
    finally:
        conn.close()
    policy = presensi._create_overtime_policy(
        {
            "name": "Client Authorization Test",
            "effective_from": today,
            "minimum_eligible_minutes": 30,
            "rounding_minutes": 30,
            "maximum_daily_minutes": 240,
            "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2,
            "holiday_multiplier": 2,
        },
        presensi.User(id=50800, email="hr@test.local", role="hr_superadmin", tenant_id=50100),
    )
    return employee, pic, today, plan, policy


def test_client_approved_cap_is_captured_at_checkout_and_materialized_after_timesheet(
    tmp_path, monkeypatch
):
    employee, pic, today, plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    fixed_now = presensi.datetime.fromisoformat(f"{today}T16:55:00+07:00")
    monkeypatch.setattr(presensi, "_attendance_local_now", lambda _timezone=None: fixed_now)

    authorization = presensi._create_overtime_authorization(
        work_date=today,
        requested_minutes=120,
        reason="PIC meminta penyelesaian operasional tambahan.",
        actor=employee,
        idempotency_key="dsbev1-overtime-auth-001",
    )
    assert authorization["status"] == "submitted"
    assert authorization["lifecycle_stage"] == "awaiting_approval"
    with pytest.raises(ValueError, match="overtime_authorization_already_exists"):
        presensi._create_overtime_authorization(
            work_date=today,
            requested_minutes=180,
            reason="Duplikasi permintaan.",
            actor=employee,
            idempotency_key="dsbev1-overtime-auth-002",
        )

    approved = presensi._transition_overtime_authorization(
        authorization["id"], action="APPROVE", actor=pic
    )
    assert approved["status"] == "approved"
    assert approved["approved_minutes"] == 120
    assert approved["live_status"] == "awaiting_checkout"

    monkeypatch.setattr(
        presensi,
        "_attendance_local_now",
        lambda _timezone=None: presensi.datetime.fromisoformat(f"{today}T18:00:00+07:00"),
    )
    in_progress = presensi._get_overtime_authorization(authorization["id"], actor=employee)
    assert in_progress["live_status"] == "in_progress"
    assert in_progress["live_overtime_minutes"] == 60

    monkeypatch.setattr(
        presensi,
        "_attendance_local_now",
        lambda _timezone=None: presensi.datetime.fromisoformat(f"{today}T20:10:00+07:00"),
    )
    checkout_record = presensi._create_attendance_record(
        employee={"id": 50500, "name": employee.name, "email": employee.email, "tenant_id": 50100},
        employee_email=employee.email,
        action="checkout",
        method="gps",
        device_time=f"{today}T20:10:00+07:00",
        source="app",
        assignment=presensi._get_assignment_by_id(50700),
        site=presensi._get_site_by_id(50300),
        employee_user_id=employee.id,
        work_plan=plan,
        work_date=today,
        time_value_override="20:10",
        event_timestamp_override=f"{today}T20:10:00+07:00",
    )
    assert checkout_record["canonical_writer_event_id"]

    captured = presensi._get_overtime_authorization(authorization["id"], actor=employee)
    assert captured["observed_minutes"] == 190
    assert captured["actual_minutes"] == 120
    assert captured["over_cap_minutes"] == 70
    assert captured["lifecycle_stage"] == "over_cap"

    attendance = presensi._canonical_attendance_calculation_run(
        employee_id=50500, start_date=today, end_date=today, final=True
    )
    assert attendance["ready_for_ds1"] is True
    sheet = presensi._canonical_timesheet_generate(
        employee_id=50500, period_start=today, period_end=today, actor=pic
    )
    presensi._transition_timesheet(sheet["id"], action="SUBMIT", actor=pic)
    approved_sheet = presensi._transition_timesheet(sheet["id"], action="APPROVE", actor=pic)
    assert approved_sheet["status"] == "approved"

    finalized = presensi._get_overtime_authorization(authorization["id"], actor=employee)
    assert finalized["lifecycle_stage"] == "claim_created"
    assert finalized["claim_request_id"]
    assert finalized["claim"]["status"] == "approved"
    assert finalized["claim"]["calculation"]["eligible_minutes"] == 120
    authority = presensi._approved_overtime_for_timesheet(sheet["id"], actor=pic)
    assert authority["approved_minutes"] == 120
    assert authority["estimated_amount"] == pytest.approx(300000)


def test_three_hour_approved_cap_checkout_1945_observed_in_client_and_admin(
    tmp_path, monkeypatch
):
    employee, pic, today, plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    monkeypatch.setattr(
        presensi, "_attendance_local_now",
        lambda _timezone=None: presensi.datetime.fromisoformat(f"{today}T16:55:00+07:00"),
    )
    authorization = presensi._create_overtime_authorization(
        work_date=today, requested_minutes=180,
        reason="Penyelesaian pekerjaan setelah jadwal.", actor=employee,
    )
    presensi._transition_overtime_authorization(authorization["id"], action="APPROVE", actor=pic)
    checkout = f"{today}T19:45:00+07:00"
    presensi._create_attendance_record(
        employee={"id": 50500, "name": employee.name, "email": employee.email, "tenant_id": 50100},
        employee_email=employee.email, action="checkout", method="gps", device_time=checkout,
        source="app", assignment=presensi._get_assignment_by_id(50700),
        site=presensi._get_site_by_id(50300), employee_user_id=employee.id,
        work_plan=plan, work_date=today, time_value_override="19:45",
        event_timestamp_override=checkout,
    )
    row = presensi._get_overtime_authorization(authorization["id"], actor=employee)
    assert row["scheduled_start"] == "09:00"
    assert row["scheduled_end"] == "18:00"
    assert row["approved_minutes"] == 180
    assert row["checkout_at"].endswith("19:45:00+07:00")
    assert row["actual_minutes"] == 105
    assert row["observed_minutes"] == 105
    assert row["over_cap_minutes"] == 0

    monkeypatch.setattr(presensi, "_current_user", lambda: pic)
    client_rows = presensi._list_overtime_authorizations(pic, limit=100)
    admin = presensi.User(id=50800, email="worktime.admin@test.local", role="hr_superadmin", tenant_id=50100)
    monkeypatch.setattr(presensi, "_current_user", lambda: admin)
    admin_rows = presensi._list_overtime_authorizations(admin, limit=100)
    for rows in (client_rows, admin_rows):
        observed = next(item for item in rows if item["id"] == authorization["id"])
        assert observed["actual_minutes"] == 105
        assert observed["approved_minutes"] == 180
        assert observed["checkout_at"].endswith("19:45:00+07:00")


def test_pic_approval_of_duty_authorization_materializes_requester_roster(tmp_path, monkeypatch):
    employee, pic, today, _plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    duty_date = (date.fromisoformat(today) + timedelta(days=1)).isoformat()
    authorization = presensi._create_overtime_duty_authorization(
        work_date=duty_date,
        duty_mode="addition",
        reason="PIC menyetujui tambahan satu hari duty.",
        actor=employee,
        idempotency_key="dsbev1-duty-approval-001",
    )
    assert authorization["status"] == "submitted"
    assert authorization["authorization_type"] == "duty"
    assert authorization["generated_roster_id"] is None

    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT 1 FROM employee_rosters WHERE employee_id = ? AND roster_date = ?",
            (50500, duty_date),
        ).fetchone() is None
    finally:
        conn.close()

    approved = presensi._transition_overtime_authorization(
        authorization["id"], action="APPROVE", actor=pic, duty_shift_id=50600,
    )
    assert approved["status"] == "approved"
    assert approved["generated_roster_id"]
    conn = presensi._db_connect()
    try:
        roster = conn.execute(
            "SELECT employee_id, site_id, shift_id, source, source_reference FROM employee_rosters WHERE id = ?",
            (approved["generated_roster_id"],),
        ).fetchone()
        assert roster is not None
        assert (roster["employee_id"], roster["site_id"], roster["shift_id"]) == (50500, 50300, 50600)
        assert roster["source"] == "overtime_authorization"
        assert roster["source_reference"]
    finally:
        conn.close()


def test_overtime_authorization_fails_closed_without_checkin_or_policy(tmp_path, monkeypatch):
    employee, _pic, today, _plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        conn.execute("DELETE FROM attendance_events WHERE employee_id = ? AND work_date = ?", (50500, today))
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(ValueError, match="overtime_authorization_checkin_required"):
        presensi._create_overtime_authorization(
            work_date=today, requested_minutes=60, reason="No check-in", actor=employee
        )


def test_overtime_authorization_rejects_future_checkin(tmp_path, monkeypatch):
    employee, _pic, today, _plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    monkeypatch.setattr(
        presensi,
        "_attendance_local_now",
        lambda _timezone=None: presensi.datetime.fromisoformat(f"{today}T10:00:00+07:00"),
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE employee_id = ? AND work_date = ? AND lower(event_type) = 'checkin'",
            (f"{today}T10:01:00", 50500, today),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="overtime_authorization_checkin_required"):
        presensi._create_overtime_authorization(
            work_date=today, requested_minutes=60, reason="Check-in future", actor=employee
        )


def test_client_cannot_approve_precheckout_authorization_after_checkout(tmp_path, monkeypatch):
    employee, pic, today, _plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    authorization = presensi._create_overtime_authorization(
        work_date=today,
        requested_minutes=60,
        reason="PIC meminta penyelesaian sebelum pengajuan overtime.",
        actor=employee,
    )
    conn = presensi._db_connect()
    try:
        context = presensi._resolve_attendance_context_with_conn(
            conn, employee_id=50500, work_date=today
        )
        checkout = presensi._attendance_event_contract_from_payload(
            {
                "action": "checkout",
                "event_source": "self_service",
                "event_time": f"{today}T19:00:00",
                "work_date": today,
                "source_record_id": 990003,
            },
            context=context,
        )
        presensi._insert_attendance_event_contract_with_conn(conn, checkout)
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="overtime_authorization_checkout_already_recorded"):
        presensi._transition_overtime_authorization(
            authorization["id"], action="APPROVE", actor=pic
        )


def test_timesheet_snapshot_reconciles_corrected_checkout_minutes(tmp_path, monkeypatch):
    employee, pic, today, _plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    authorization = presensi._create_overtime_authorization(
        work_date=today,
        requested_minutes=120,
        reason="PIC meminta penyelesaian pekerjaan.",
        actor=employee,
    )
    presensi._transition_overtime_authorization(
        authorization["id"], action="APPROVE", actor=pic
    )

    conn = presensi._db_connect()
    try:
        context = presensi._resolve_attendance_context_with_conn(
            conn, employee_id=50500, work_date=today
        )
        checkout = presensi._attendance_event_contract_from_payload(
            {
                "action": "checkout",
                "event_source": "self_service",
                "event_time": f"{today}T19:30:00",
                "work_date": today,
                "source_record_id": 990004,
            },
            context=context,
        )
        event_id = presensi._insert_attendance_event_contract_with_conn(conn, checkout)
        presensi._record_overtime_authorization_checkout_with_conn(
            conn,
            attendance_event_id=event_id,
            employee_id=50500,
            tenant_id=50100,
            work_date=today,
        )
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE id = ?",
            (f"{today}T18:30:00", event_id),
        )
        conn.commit()
    finally:
        conn.close()

    presensi._canonical_attendance_calculation_run(
        employee_id=50500, start_date=today, end_date=today, final=True
    )
    sheet = presensi._canonical_timesheet_generate(
        employee_id=50500, period_start=today, period_end=today, actor=pic
    )
    presensi._transition_timesheet(sheet["id"], action="SUBMIT", actor=pic)
    presensi._transition_timesheet(sheet["id"], action="APPROVE", actor=pic)

    finalized = presensi._get_overtime_authorization(authorization["id"], actor=employee)
    assert finalized["observed_minutes"] == 90
    assert finalized["actual_minutes"] == 90
    assert finalized["over_cap_minutes"] == 0
    assert finalized["lifecycle_stage"] == "claim_created"
    assert finalized["claim"]["calculation"]["eligible_minutes"] == 90
    assert any(item["action"] == "TIMESHEET_EVIDENCE_RECONCILED" for item in finalized["history"])


def test_authorization_api_scopes_employee_and_client_and_rejects_unknown_roles(tmp_path, monkeypatch):
    employee, pic, today, _plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    authorization = presensi._create_overtime_authorization(
        work_date=today,
        requested_minutes=60,
        reason="PIC meminta penyelesaian pekerjaan.",
        actor=employee,
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) VALUES (?, ?, ?, ?, ?, 1, ?)",
            (50301, 50100, 50200, "Other Site", "Asia/Jakarta", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._set_client_user_sites(pic.id, pic.client_id, [pic.site_id, 50301])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": employee.id,
                "email": employee.email,
                "name": employee.name,
                "role": employee.role,
            }
        employee_dashboard = client.get("/dashboard/pegawai")
        assert employee_dashboard.status_code == 200
        employee_html = employee_dashboard.get_data(as_text=True)
        assert 'id="dsbOvertimeActiveBadge"' in employee_html
        assert 'id="dsbOvertimeForm"' in employee_html
        employee_list = client.get("/api/overtime/authorizations")
        assert employee_list.status_code == 200
        assert [item["id"] for item in employee_list.get_json()["data"]] == [authorization["id"]]

        with client.session_transaction() as session:
            session["user"] = {
                "id": pic.id,
                "email": pic.email,
                "name": pic.name,
                "role": pic.role,
                "tenant_id": pic.tenant_id,
                "client_id": pic.client_id,
                "site_id": pic.site_id,
            }
            session["client_active_site_id"] = pic.site_id
            session["csrf_token"] = "overtime-authorization-csrf"
        client_list = client.get("/api/overtime/authorizations")
        assert client_list.status_code == 200
        assert [item["id"] for item in client_list.get_json()["data"]] == [authorization["id"]]
        with client.session_transaction() as session:
            session["client_active_site_id"] = 50301
        other_site_list = client.get("/api/overtime/authorizations")
        assert other_site_list.status_code == 200
        assert other_site_list.get_json()["data"] == []
        with client.session_transaction() as session:
            session["client_active_site_id"] = pic.site_id
        approved = client.post(
            f"/api/overtime/authorizations/{authorization['id']}/approve",
            headers={"X-CSRF-Token": "overtime-authorization-csrf"},
            json={"note": "Setuju sesuai durasi yang diajukan."},
        )
        assert approved.status_code == 200
        assert approved.get_json()["data"]["approved_minutes"] == 60

        admin = presensi.User(
            id=50800,
            email="worktime.admin@test.local",
            role="hr_superadmin",
            tenant_id=50100,
        )
        monkeypatch.setattr(presensi, "_current_user", lambda: admin)
        admin_list = client.get("/api/overtime/authorizations")
        assert admin_list.status_code == 200
        assert admin_list.get_json()["data"][0]["status"] == "approved"
        assert admin_list.get_json()["data"][0]["approved_minutes"] == 60

        monkeypatch.setattr(presensi, "_current_user", lambda: presensi.User(
            id=70001, email="unrelated@test.local", role="candidate", tenant_id=50100
        ))
        forbidden = client.get("/api/overtime/authorizations")
        assert forbidden.status_code == 403
