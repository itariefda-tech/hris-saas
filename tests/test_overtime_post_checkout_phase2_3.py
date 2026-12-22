import json
import sqlite3
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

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


def _admin() -> presensi.User:
    return presensi.User(
        id=50800,
        email="hr@test.local",
        role="hr_superadmin",
        name="HR Admin",
        tenant_id=50100,
    )


def _csrf(client) -> str:
    with client.session_transaction() as sess:
        token = sess.get("csrf_token") or "csrf-phase2-3"
        sess["csrf_token"] = token
    return token


def _login_as(client, user: presensi.User) -> str:
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user.id,
            "email": user.email,
            "name": user.name,
            "role": user.role,
            "tenant_id": user.tenant_id,
            "client_id": user.client_id,
            "site_id": user.site_id,
        }
        sess["csrf_token"] = "csrf-phase2-3"
    return "csrf-phase2-3"


def _seed_attendance(conn, *, work_date: str, checkin_iso: str, checkout_iso: str, base_id: int = 991000):
    context = presensi._resolve_attendance_context_with_conn(conn, employee_id=50500, work_date=work_date)
    checkin = presensi._attendance_event_contract_from_payload(
        {
            "action": "checkin",
            "event_source": "self_service",
            "event_time": checkin_iso,
            "work_date": work_date,
            "source_record_id": base_id,
        },
        context=context,
    )
    checkout = presensi._attendance_event_contract_from_payload(
        {
            "action": "checkout",
            "event_source": "self_service",
            "event_time": checkout_iso,
            "work_date": work_date,
            "source_record_id": base_id + 1,
        },
        context=context,
    )
    presensi._insert_attendance_event_contract_with_conn(conn, checkin)
    presensi._insert_attendance_event_contract_with_conn(conn, checkout)


def _prepare_db(
    tmp_path,
    monkeypatch,
    *,
    allow_post_checkout: bool = True,
    minimum_eligible_minutes: int = 30,
    maximum_daily_minutes: int = 240,
    post_checkout_max_days: int = 3,
    post_checkout_sla_hours: int = 48,
    checkout_hhmm: str = "18:17",
    work_date_offset_days: int = 0,
):
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_path = tmp_path / "ot_post_checkout_p23.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret-post-checkout-p23")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    employee = _employee()
    pic = _client_pic()
    admin = _admin()
    base_today = datetime.strptime(presensi._attendance_business_date_for_user(employee), "%Y-%m-%d").date()
    work_date = (base_today + timedelta(days=work_date_offset_days)).isoformat()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        now = presensi._now_ts()
        conn.execute(
            "INSERT OR IGNORE INTO users (id,email,name,role,password_hash,is_active,tenant_id,created_at) VALUES (?,?,?,?,?,?,?,?)",
            (admin.id, admin.email, admin.name, admin.role, "hash", 1, admin.tenant_id, now),
        )
        conn.execute(
            "INSERT INTO users (id,email,name,role,password_hash,is_active,tenant_id,client_id,site_id,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (pic.id, pic.email, pic.name, pic.role, "hash", 1, pic.tenant_id, pic.client_id, pic.site_id, now),
        )
        conn.execute(
            "INSERT INTO payroll_employee_profiles (employee_id, client_id, site_id, salary_base, overtime_rate, created_at) VALUES (?,?,?,?,?,?)",
            (50500, 50200, 50300, 5000000, 100000, now),
        )
        if work_date_offset_days != 0:
            conn.execute(
                """INSERT INTO employee_rosters (
                    tenant_id, employee_id, employee_user_id, assignment_id, client_id, site_id,
                    shift_id, roster_date, status, source, work_mode, work_mode_policy_id,
                    work_mode_policy_version_id, created_at, updated_at
                ) SELECT tenant_id, employee_id, employee_user_id, assignment_id, client_id, site_id,
                         shift_id, ?, status, source, work_mode, work_mode_policy_id,
                         work_mode_policy_version_id, created_at, updated_at
                  FROM employee_rosters WHERE employee_id = 50500 LIMIT 1""",
                (work_date,),
            )
        _seed_attendance(
            conn,
            work_date=work_date,
            checkin_iso=f"{work_date}T08:00:00+07:00",
            checkout_iso=f"{work_date}T{checkout_hhmm}:00+07:00",
        )
        conn.commit()
    finally:
        conn.close()

    policy = presensi._create_overtime_policy(
        {
            "name": "Post Checkout Test Policy",
            "effective_from": work_date,
            "minimum_eligible_minutes": minimum_eligible_minutes,
            "rounding_minutes": 30,
            "maximum_daily_minutes": maximum_daily_minutes,
            "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2.0,
            "holiday_multiplier": 2.0,
            "holiday_duty_multiplier": 2.0,
            "allow_post_checkout_approval": allow_post_checkout,
            "post_checkout_max_days": post_checkout_max_days,
            "post_checkout_sla_hours": post_checkout_sla_hours,
        },
        admin,
    )
    return db_path, employee, pic, admin, work_date, policy


def test_post_checkout_disabled_hides_candidates_and_rejects_submit(tmp_path, monkeypatch):
    _db, employee, _pic, _admin_user, work_date, _policy = _prepare_db(
        tmp_path, monkeypatch, allow_post_checkout=False
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)
        cand = client.get("/api/overtime/authorizations/post-checkout-candidates")
        assert cand.status_code == 200
        cand_json = cand.get_json()
        assert cand_json["data"] == []
        assert cand_json["policy"]["enabled"] is False
        assert "belum mengizinkan" in cand_json["policy"]["empty_reason"]

        resp = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date,
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Pak Budi",
                "instructed_by_role": "PIC Client",
                "instruction_channel": "whatsapp",
                "reason": "Tutup laporan malam",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert resp.status_code == 409
        assert resp.get_json()["code"] == "overtime_post_checkout_disabled"


def test_post_checkout_full_flow_validation_idempotency_client_only_and_materialize(tmp_path, monkeypatch):
    db_path, employee, pic, admin, work_date, policy = _prepare_db(
        tmp_path, monkeypatch, allow_post_checkout=True, checkout_hhmm="18:17"
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)

        # Candidate available with exact non-30-min actual duration (77 min)
        cand_resp = client.get("/api/overtime/authorizations/post-checkout-candidates")
        assert cand_resp.status_code == 200
        candidates = cand_resp.get_json()["data"]
        assert len(candidates) == 1
        assert candidates[0]["work_date"] == work_date
        assert candidates[0]["observed_minutes"] == 77
        assert candidates[0]["eligible"] is True
        assert candidates[0]["exceeds_policy_max"] is False

        # Missing explicit confirmation rejected
        no_confirm = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date,
                "employee_instruction_confirmed": False,
                "instructed_by_name": "Pak Budi",
                "instructed_by_role": "PIC Client",
                "instruction_channel": "verbal",
                "reason": "Beresin inventori",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert no_confirm.status_code == 409
        assert no_confirm.get_json()["code"] == "overtime_instruction_confirmation_required"

        # Valid submit ignores client-supplied requested_minutes=999
        create_resp = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date,
                "requested_minutes": 999,
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Pak Budi",
                "instructed_by_role": "PIC Client",
                "instruction_channel": "whatsapp",
                "reason": "Menyelesaikan serah terima operasional",
            },
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "pc-idem-001"},
        )
        assert create_resp.status_code == 201, create_resp.get_data(as_text=True)
        created = create_resp.get_json()["data"]
        auth_id = int(created["id"])
        assert created["approval_timing"] == "post_checkout"
        assert created["observed_minutes"] == 77
        assert created["requested_minutes"] == 77
        assert created["approved_minutes"] == 0
        assert created["policy_id"] == int(policy["id"])
        assert created["policy_version"] == str(policy["policy_version"])
        assert created["instructed_by_name"] == "Pak Budi"
        assert created["instruction_channel"] == "whatsapp"
        assert created["status"] == "submitted"
        assert created["sla_hours"] == 48
        assert created["is_overdue"] is False

        # Idempotent retry returns 200 with same record
        retry = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date,
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Pak Budi",
                "instructed_by_role": "PIC Client",
                "instruction_channel": "whatsapp",
                "reason": "Menyelesaikan serah terima operasional",
            },
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "pc-idem-001"},
        )
        assert retry.status_code == 200
        assert retry.get_json()["data"]["idempotent"] is True
        assert retry.get_json()["data"]["id"] == auth_id

        # Duplicate active auth blocked
        dup = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date,
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Pak Budi",
                "instructed_by_role": "PIC Client",
                "instruction_channel": "verbal",
                "reason": "Duplikat",
            },
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "pc-idem-002"},
        )
        assert dup.status_code == 409
        assert dup.get_json()["code"] == "overtime_authorization_already_exists"

        # Toggle policy OFF after submit does NOT block pending approval
        conn = sqlite3.connect(str(db_path))
        try:
            conn.execute("UPDATE overtime_policies SET allow_post_checkout_approval = 0 WHERE id = ?", (policy["id"],))
            conn.execute(
                "UPDATE overtime_authorizations SET submitted_at = ? WHERE id = ?",
                ((datetime.now() - timedelta(hours=60)).strftime("%Y-%m-%d %H:%M:%S"), auth_id),
            )
            conn.commit()
        finally:
            conn.close()

        # Admin CANNOT approve post_checkout (Client-only)
        csrf = _login_as(client, admin)
        admin_approve = client.post(
            f"/api/overtime/authorizations/{auth_id}/approve",
            json={"note": "Admin coba approve"},
            headers={"X-CSRF-Token": csrf},
        )
        assert admin_approve.status_code == 403

        # Filter by approval_timing works and shows overdue SLA read-only indicator
        admin_list = client.get("/api/overtime/authorizations?approval_timing=post_checkout")
        assert admin_list.status_code == 200
        rows = admin_list.get_json()["data"]
        assert len(rows) == 1
        assert rows[0]["is_overdue"] is True
        assert rows[0]["allowed_actions"]["approve"] is False

        pre_list = client.get("/api/overtime/authorizations?approval_timing=pre_checkout")
        assert pre_list.status_code == 200
        assert pre_list.get_json()["data"] == []

        # Client PIC approves full actual duration even with policy toggle now OFF
        csrf = _login_as(client, pic)
        pic_approve = client.post(
            f"/api/overtime/authorizations/{auth_id}/approve",
            json={"note": "Disetujui penuh"},
            headers={"X-CSRF-Token": csrf},
        )
        assert pic_approve.status_code == 200, pic_approve.get_data(as_text=True)
        approved = pic_approve.get_json()["data"]
        assert approved["status"] == "approved"
        assert approved["approved_minutes"] == 77
        assert approved["actual_minutes"] == 77
        assert approved["over_cap_minutes"] == 0
        assert approved["lifecycle_stage"] == "checkout_recorded"
        assert approved["is_overdue"] is False

    # Verify Timesheet materialization preserves post_checkout provenance in source_snapshot
    attendance = presensi._canonical_attendance_calculation_run(
        employee_id=50500, start_date=work_date, end_date=work_date, final=True
    )
    assert attendance["ready_for_ds1"] is True
    ts = presensi._canonical_timesheet_generate(
        employee_id=50500, period_start=work_date, period_end=work_date, actor=pic
    )
    presensi._transition_timesheet(ts["id"], action="SUBMIT", actor=pic)
    approved_ts = presensi._transition_timesheet(ts["id"], action="APPROVE", actor=pic)
    assert approved_ts["status"] == "approved"

    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    try:
        auth_after = conn.execute("SELECT * FROM overtime_authorizations WHERE id = ?", (auth_id,)).fetchone()
        assert auth_after["claim_request_id"] is not None
        req = conn.execute("SELECT * FROM overtime_requests WHERE id = ?", (auth_after["claim_request_id"],)).fetchone()
        snap = json.loads(req["source_snapshot_json"])
        assert snap["approval_timing"] == "post_checkout"
        assert snap["policy_id"] == int(policy["id"])
        assert snap["policy_version"] == str(policy["policy_version"])
        assert snap["instructed_by_name"] == "Pak Budi"
        assert snap["instructed_by_role"] == "PIC Client"
        assert snap["instruction_channel"] == "whatsapp"
    finally:
        conn.close()


def test_post_checkout_blockers_exceeds_max_below_min_and_evidence_drift(tmp_path, monkeypatch):
    # Case 1: below minimum_eligible_minutes rejected
    _db, employee, pic, admin, work_date, _policy = _prepare_db(
        tmp_path / "min", monkeypatch, minimum_eligible_minutes=30, checkout_hhmm="17:20"
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)
        cand = client.get("/api/overtime/authorizations/post-checkout-candidates").get_json()["data"]
        assert len(cand) == 1
        assert cand[0]["observed_minutes"] == 20
        assert cand[0]["eligible"] is False
        assert any(b["code"] == "below_minimum_eligible_minutes" for b in cand[0]["blockers"])
        resp = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date,
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Pak Budi",
                "instructed_by_role": "PIC",
                "instruction_channel": "verbal",
                "reason": "Lewat sedikit",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert resp.status_code == 409
        assert resp.get_json()["code"] == "overtime_post_checkout_below_minimum"

    # Case 2: exceeds maximum_daily_minutes allowed with warning, then evidence drift blocks approve
    db2, employee2, pic2, _admin2, work_date2, _policy2 = _prepare_db(
        tmp_path / "drift", monkeypatch, maximum_daily_minutes=60, checkout_hhmm="19:15"
    )
    flask_app2 = presensi.create_app()
    flask_app2.config.update(TESTING=True)
    with flask_app2.test_client() as client:
        csrf = _login_as(client, employee2)
        resp = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date2,
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Bu Sari",
                "instructed_by_role": "Supervisor Client",
                "instruction_channel": "email",
                "reason": "Pemulihan sistem malam",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert resp.status_code == 201
        created = resp.get_json()["data"]
        assert created["observed_minutes"] == 135
        assert created["exceeds_policy_max"] is True

        # Mutate checkout timestamp -> drift check must block approval with 409 overtime_evidence_changed
        conn = sqlite3.connect(str(db2))
        try:
            conn.execute(
                "UPDATE attendance_events SET event_time = ? WHERE id = ?",
                (f"{work_date2}T18:45:00+07:00", created["checkout_event_id"]),
            )
            conn.commit()
        finally:
            conn.close()

        csrf = _login_as(client, pic2)
        approve = client.post(
            f"/api/overtime/authorizations/{created['id']}/approve",
            json={"note": "Coba setujui"},
            headers={"X-CSRF-Token": csrf},
        )
        assert approve.status_code == 409
        assert approve.get_json()["code"] == "overtime_evidence_changed"

    # Case 3: open attendance correction blocks submit
    db3, employee3, _pic3, _admin3, work_date3, _policy3 = _prepare_db(
        tmp_path / "corr", monkeypatch, checkout_hhmm="18:30"
    )
    conn = sqlite3.connect(str(db3))
    try:
        presensi._ensure_attendance_correction_schema(conn)
        conn.execute(
            """INSERT INTO attendance_correction_requests (
                correction_key, correction_version, tenant_id, employee_id, employee_user_id,
                employee_email, work_date, correction_type, status, before_json, after_json,
                reason, created_at
            ) VALUES ('corr-open-1', 'v1', 50100, 50500, 50400, 'stage5@test.local', ?, 'missing_checkout', 'PENDING', '{}', '{}', 'Test', ?)""",
            (work_date3, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app3 = presensi.create_app()
    flask_app3.config.update(TESTING=True)
    with flask_app3.test_client() as client:
        csrf = _login_as(client, employee3)
        resp = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "hours",
                "approval_timing": "post_checkout",
                "work_date": work_date3,
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Pak Budi",
                "instructed_by_role": "PIC",
                "instruction_channel": "verbal",
                "reason": "Koreksi masih terbuka",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert resp.status_code == 409
        assert resp.get_json()["code"] == "open_attendance_correction"


def test_post_checkout_overnight_shift_and_ui_renders(tmp_path, monkeypatch):
    db_path, employee, pic, admin, work_date, _policy = _prepare_db(
        tmp_path, monkeypatch, checkout_hhmm="18:00"
    )
    # Turn shift into overnight 22:00-06:00 and checkout D+1 07:45 -> 105 minutes
    next_date = (datetime.strptime(work_date, "%Y-%m-%d").date() + timedelta(days=1)).isoformat()
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute("UPDATE shifts SET start_time = '22:00', end_time = '06:00', is_overnight = 1")
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE lower(event_type) = 'checkin'",
            (f"{work_date}T22:00:00+07:00",),
        )
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE lower(event_type) = 'checkout'",
            (f"{next_date}T07:45:00+07:00",),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)
        cands = client.get("/api/overtime/authorizations/post-checkout-candidates").get_json()["data"]
        assert len(cands) == 1
        assert cands[0]["observed_minutes"] == 105
        assert cands[0]["is_overnight"] is True

        # Admin UI render assertions
        monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
        _login_as(client, admin)
        admin_html = client.get("/dashboard/admin/overtime").get_data(as_text=True)
        assert "data-tso-authorization-timing" in admin_html
        assert "Post-checkout" in admin_html

        # Client UI render assertions (enable izin_overtime policy for this test client)
        monkeypatch.setattr(
            presensi,
            "_get_client_dashboard_policy",
            lambda _cid: {"izin_overtime": True, "izin_kehadiran": True, "edit_policy": False},
        )
        _login_as(client, pic)
        client_page = client.get("/dashboard/client")
        assert client_page.status_code == 200
        client_html = client_page.get_data(as_text=True)
        assert "Lembur Aktual (Setelah Check-out)" in client_html
        assert "clientOvertimePostCheckoutRows" in client_html
        assert "overtimeRejectPresets" in client_html
        assert "Lupa check-out" in client_html

        # DSBEV1 UI render assertions
        _login_as(client, employee)
        emp_page = client.get("/dashboard/pegawai")
        assert emp_page.status_code == 200
        emp_html = emp_page.get_data(as_text=True)
        assert 'data-overtime-kind="post_checkout"' in emp_html
        assert "overtimePostCheckoutFields" in emp_html
        assert "overtimePostCheckoutEmpty" in emp_html
        assert "overtimePostCheckoutFormBody" in emp_html
        assert "overtimePostCheckoutConfirm" in emp_html
        assert "overtimeInstructedByName" in emp_html
        assert "dsbPostCheckoutPrompt" in emp_html

        # Verify policy ON with 0 candidates still reports policy.enabled=True & empty_reason
        conn = sqlite3.connect(str(db_path))
        try:
            conn.execute("DELETE FROM attendance_events WHERE lower(event_type) = 'checkout'")
            conn.commit()
        finally:
            conn.close()
        empty_resp = client.get("/api/overtime/authorizations/post-checkout-candidates").get_json()
        assert empty_resp["data"] == []
        assert empty_resp["policy"]["enabled"] is True
        assert empty_resp["policy"]["policy_name"] == "Post Checkout Test Policy"
        assert empty_resp["policy"]["empty_reason"]
