import json
from datetime import datetime, timedelta
from pathlib import Path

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
        sess["csrf_token"] = "csrf-post-duty-test"
    return "csrf-post-duty-test"


def _seed_emergency_base(
    tmp_path,
    monkeypatch,
    *,
    allow_post_duty: bool = True,
    allow_emergency_checkin: bool = True,
    duty_shortfall_tolerance_minutes: int = 90,
    duty_maximum_minutes: int = 720,
    duty_below_minimum_behavior: str = "hourly_fallback",
    remove_roster: bool = True,
    mark_off_day: bool = False,
    overtime_duty_rate: float = 250000.0,
    overtime_rate: float = 40000.0,
):
    tmp_path.mkdir(parents=True, exist_ok=True)
    db_path = tmp_path / "ot_post_duty_p14.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret-post-duty-p14")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    employee = _employee()
    pic = _client_pic()
    admin = _admin()
    today_date = presensi._attendance_business_date_for_user(employee)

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
            "UPDATE sites SET latitude = -6.2000, longitude = 106.8166, radius_meters = 500 WHERE id = 50300",
        )
        conn.execute(
            "UPDATE shifts SET start_time = '08:00', end_time = '16:00' WHERE id = 50600",
        )
        presensi._ensure_attendance_rule_schema(conn)
        conn.execute(
            """INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, client_id, site_id, effective_from,
                allow_gps, allow_qr, require_selfie, strict_proof_required, created_at
            ) VALUES (50100, 'SITE', 50200, 50300, '2026-01-01', 1, 0, 0, 0, ?)""",
            (now,),
        )
        conn.execute(
            """INSERT INTO payroll_employee_profiles (
                employee_id, client_id, site_id, salary_base, overtime_rate, overtime_duty_rate, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (50500, 50200, 50300, 5000000, overtime_rate, overtime_duty_rate, now),
        )
        if remove_roster:
            conn.execute("DELETE FROM employee_rosters WHERE employee_id = 50500 AND roster_date = ?", (today_date,))
        elif mark_off_day:
            conn.execute(
                """INSERT INTO shifts (
                    id, tenant_id, scope_type, site_id, client_id, name, code,
                    start_time, end_time, grace_minutes, minimum_work_minutes,
                    is_overnight, is_off_day, is_active, created_at, updated_at
                ) VALUES (?, ?, 'SITE', ?, NULL, 'Off Day Shift', 'OFF50', '', '', 0, 0, 0, 1, 1, ?, ?)""",
                (50799, 50100, 50300, now, now),
            )
            conn.execute(
                "UPDATE employee_rosters SET shift_id = 50799 WHERE employee_id = 50500 AND roster_date = ?",
                (today_date,),
            )
        conn.commit()
    finally:
        conn.close()

    policy = presensi._create_overtime_policy(
        {
            "name": "Post Duty Emergency Policy",
            "effective_from": (datetime.strptime(today_date, "%Y-%m-%d").date() - timedelta(days=7)).isoformat(),
            "minimum_eligible_minutes": 30,
            "rounding_minutes": 30,
            "maximum_daily_minutes": 240,
            "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2.0,
            "holiday_multiplier": 2.0,
            "holiday_duty_multiplier": 2.0,
            "allow_post_checkout_approval": True,
            "post_checkout_max_days": 5,
            "post_checkout_sla_hours": 48,
            "allow_post_duty_approval": allow_post_duty,
            "allow_emergency_unscheduled_checkin": allow_emergency_checkin,
            "duty_shortfall_tolerance_minutes": duty_shortfall_tolerance_minutes,
            "duty_maximum_minutes": duty_maximum_minutes,
            "duty_below_minimum_behavior": duty_below_minimum_behavior,
        },
        admin,
    )
    return db_path, employee, pic, admin, today_date, policy


def _materialize_via_canonical_timesheet(work_date: str, *, actor: presensi.User):
    att = presensi._canonical_attendance_calculation_run(
        employee_id=50500, start_date=work_date, end_date=work_date, final=True
    )
    assert att["ready_for_ds1"] is True, att
    ts = presensi._canonical_timesheet_generate(
        employee_id=50500, period_start=work_date, period_end=work_date, actor=actor
    )
    presensi._transition_timesheet(ts["id"], action="SUBMIT", actor=actor)
    approved_ts = presensi._transition_timesheet(ts["id"], action="APPROVE", actor=actor)
    assert approved_ts["status"] == "approved"
    conn = presensi._db_connect()
    try:
        req = conn.execute(
            "SELECT * FROM overtime_requests WHERE timesheet_id = ? AND work_date = ? AND overtime_type = 'duty'",
            (ts["id"], work_date),
        ).fetchone()
        return ts["id"], dict(req) if req else None
    finally:
        conn.close()


def test_post_duty_policy_defaults_bounds_and_audit(tmp_path, monkeypatch):
    _db, _emp, _pic, admin, _date, _policy = _seed_emergency_base(
        tmp_path, monkeypatch, allow_post_duty=False, allow_emergency_checkin=False
    )
    # Default options test
    defaults = presensi._normalize_overtime_post_checkout_policy_options({})
    assert defaults == {
        "allow_post_checkout_approval": 0,
        "post_checkout_max_days": 3,
        "post_checkout_sla_hours": 48,
        "allow_post_duty_approval": 0,
        "allow_emergency_unscheduled_checkin": 0,
        "duty_shortfall_tolerance_minutes": 90,
        "duty_maximum_minutes": 720,
        "duty_below_minimum_behavior": "hourly_fallback",
    }

    with pytest.raises(ValueError, match="invalid_duty_shortfall_tolerance_minutes"):
        presensi._normalize_overtime_post_checkout_policy_options({"duty_shortfall_tolerance_minutes": 600})
    with pytest.raises(ValueError, match="invalid_duty_maximum_minutes"):
        presensi._normalize_overtime_post_checkout_policy_options({"duty_maximum_minutes": 30})
    with pytest.raises(ValueError, match="invalid_duty_below_minimum_behavior"):
        presensi._normalize_overtime_post_checkout_policy_options({"duty_below_minimum_behavior": "unknown"})

    # Parent OFF must force allow_emergency_unscheduled_checkin back to 0 (no contradictory persistence)
    forced_off = presensi._normalize_overtime_post_checkout_policy_options({
        "allow_post_duty_approval": False,
        "allow_emergency_unscheduled_checkin": True,
    })
    assert forced_off["allow_post_duty_approval"] == 0
    assert forced_off["allow_emergency_unscheduled_checkin"] == 0

    # Audit trail captures updates via PUT /api/overtime/policies/<id>
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        csrf = _login_as(client, admin)
        policies = client.get("/api/overtime/policies").get_json()["data"]
        pid = policies[0]["id"]
        put_resp = client.put(
            f"/api/overtime/policies/{pid}",
            json={
                "allow_post_duty_approval": True,
                "allow_emergency_unscheduled_checkin": True,
                "duty_shortfall_tolerance_minutes": 75,
                "duty_maximum_minutes": 720,
                "duty_below_minimum_behavior": "reject",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert put_resp.status_code == 200
        updated = put_resp.get_json()["data"]
        assert updated["allow_post_duty_approval"] == 1
        assert updated["allow_emergency_unscheduled_checkin"] == 1
        assert updated["duty_shortfall_tolerance_minutes"] == 75
        assert updated["duty_below_minimum_behavior"] == "reject"

        audit_logs = client.get(f"/api/overtime/policies/audit?policy_id={pid}").get_json()["data"]
        assert any("allow_post_duty_approval" in (entry.get("changed_fields") or {}) for entry in audit_logs)


def test_emergency_checkin_blocked_when_policy_disabled(tmp_path, monkeypatch):
    _db, employee, _pic, _admin, today_date, _policy = _seed_emergency_base(
        tmp_path, monkeypatch, allow_post_duty=False, allow_emergency_checkin=False, remove_roster=True
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)
        readiness = client.get("/api/attendance/readiness?action=checkin&method=gps&emergency_duty=1").get_json()["data"]
        assert readiness["ready"] is False
        assert readiness["emergency_duty"]["enabled_by_policy"] is False
        assert readiness["emergency_duty"]["eligible_now"] is False

        resp = client.post(
            "/api/attendance/checkin",
            data={"method": "gps", "lat": "-6.2000", "lng": "106.8166", "emergency_duty": "1"},
            headers={"X-CSRF-Token": csrf},
        )
        assert resp.status_code == 409
        assert resp.get_json()["code"] == "emergency_duty_disabled"

        cand = client.get("/api/overtime/authorizations/post-duty-candidates").get_json()
        assert cand["data"] == []
        assert cand["policy"]["enabled"] is False


def test_emergency_checkin_checkout_post_duty_submit_and_client_approve_preserves_adr004(tmp_path, monkeypatch):
    db_path, employee, pic, admin, today_date, _policy = _seed_emergency_base(
        tmp_path, monkeypatch, allow_post_duty=True, allow_emergency_checkin=True, remove_roster=True
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        # 1. Employee checks readiness + legacy state with emergency_duty=1
        csrf = _login_as(client, employee)
        legacy = client.get("/api/employee/legacy-state?method=gps&emergency_duty=1").get_json()["data"]
        emg_meta = legacy["readiness"]["checkin"]["emergency_duty"]
        assert emg_meta["eligible_now"] is True
        assert emg_meta["active"] is True
        assert legacy["readiness"]["checkin"]["ready"] is True

        # 2. Issue GPS proof and perform emergency check-in
        proof_resp = client.get("/api/attendance/proof?action=checkin&method=gps&emergency_duty=1")
        assert proof_resp.status_code == 200
        proof_val = proof_resp.get_json()["data"]["attendance_proof"]

        checkin_resp = client.post(
            "/api/attendance/checkin",
            data={
                "method": "gps",
                "lat": "-6.2000",
                "lng": "106.8166",
                "accuracy": "12",
                "attendance_proof": proof_val,
                "emergency_duty": "1",
                "work_context": "Penebalan kerusuhan gerbang utara",
            },
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "emg-ci-1"},
        )
        assert checkin_resp.status_code == 200, checkin_resp.get_json()

        # ADR-004 check: emergency check-in does NOT insert any employee_rosters row
        conn = presensi._db_connect()
        try:
            roster_count = conn.execute(
                "SELECT COUNT(*) FROM employee_rosters WHERE employee_id = 50500 AND roster_date = ?",
                (today_date,),
            ).fetchone()[0]
            assert roster_count == 0
        finally:
            conn.close()

        # 3. Same-day checkout works using immutable emergency_unscheduled snapshot
        legacy_after_ci = client.get("/api/employee/legacy-state?method=gps").get_json()["data"]
        assert legacy_after_ci["active_action"] == "checkout"
        assert legacy_after_ci["readiness"]["checkout"]["ready"] is True

        co_proof = client.get("/api/attendance/proof?action=checkout&method=gps").get_json()["data"]["attendance_proof"]
        checkout_resp = client.post(
            "/api/attendance/checkout",
            data={
                "method": "gps",
                "lat": "-6.2000",
                "lng": "106.8166",
                "accuracy": "12",
                "attendance_proof": co_proof,
            },
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "emg-co-1"},
        )
        assert checkout_resp.status_code == 200, checkout_resp.get_json()

    # Adjust event_time in DB to exact 08:00 -> 14:45 (405 minutes = 6h 45m) to test 90m tolerance cleanly!
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE employee_id = 50500 AND work_date = ? AND lower(event_type) = 'checkin'",
            (f"{today_date}T08:00:00+07:00", today_date),
        )
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE employee_id = 50500 AND work_date = ? AND lower(event_type) = 'checkout'",
            (f"{today_date}T14:45:00+07:00", today_date),
        )
        conn.commit()
    finally:
        conn.close()

    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)
        # 4. Candidate appears in /api/overtime/authorizations/post-duty-candidates
        cand_resp = client.get("/api/overtime/authorizations/post-duty-candidates")
        assert cand_resp.status_code == 200
        cand_json = cand_resp.get_json()
        assert cand_json["policy"]["enabled"] is True
        assert cand_json["policy"]["duty_shortfall_tolerance_minutes"] == 90
        assert len(cand_json["data"]) == 1
        assert cand_json["data"][0]["work_date"] == today_date
        assert cand_json["data"][0]["observed_minutes"] == 405
        assert cand_json["data"][0]["day_source"] == "emergency_unscheduled"
        assert cand_json["data"][0]["eligible"] is True

        # 5. Submit Post-Duty authorization (with idempotency key)
        submit_payload = {
            "authorization_type": "duty",
            "approval_timing": "post_checkout",
            "work_date": today_date,
            "duty_mode": "addition",
            "employee_instruction_confirmed": True,
            "instructed_by_name": "Komandan Bambang",
            "instructed_by_role": "Security Manager",
            "instruction_channel": "whatsapp",
            "incident_reference": "INC-2026-KERUSUHAN-01",
            "reason": "Penebalan mendadak pengamanan gerbang utara saat unjuk rasa.",
        }
        sub_1 = client.post(
            "/api/overtime/authorizations",
            json=submit_payload,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "post-duty-sub-1"},
        )
        assert sub_1.status_code == 201, sub_1.get_json()
        auth_data = sub_1.get_json()["data"]
        auth_id = auth_data["id"]
        assert auth_data["authorization_type"] == "duty"
        assert auth_data["approval_timing"] == "post_checkout"
        assert auth_data["is_post_duty"] is True
        assert auth_data["observed_minutes"] == 405
        assert auth_data["incident_reference"] == "INC-2026-KERUSUHAN-01"

        sub_2 = client.post(
            "/api/overtime/authorizations",
            json=submit_payload,
            headers={"X-CSRF-Token": csrf, "Idempotency-Key": "post-duty-sub-1"},
        )
        assert sub_2.status_code == 200
        assert sub_2.get_json()["data"]["id"] == auth_id

        # 6. Admin cannot approve post-duty (client-only rule)
        csrf_admin = _login_as(client, admin)
        admin_try = client.post(
            f"/api/overtime/authorizations/{auth_id}/approve",
            json={"duty_shift_id": 50600, "note": "Admin try"},
            headers={"X-CSRF-Token": csrf_admin},
        )
        assert admin_try.status_code == 403

        # 7. Client approves by choosing reference shift 50600 (Day Shift 08:00-16:00 = 480m)
        csrf_pic = _login_as(client, pic)
        pic_approve = client.post(
            f"/api/overtime/authorizations/{auth_id}/approve",
            json={"duty_shift_id": 50600, "note": "Validasi instruksi penebalan gerbang utara"},
            headers={"X-CSRF-Token": csrf_pic},
        )
        assert pic_approve.status_code == 200, pic_approve.get_json()
        approved = pic_approve.get_json()["data"]
        assert approved["status"] == "approved"
        assert approved["duty_reference_shift_id"] == 50600
        assert approved["approved_minutes"] == 480
        assert approved["observed_minutes"] == 405
        assert approved["generated_roster_id"] is None  # ADR-004: NO retroactive roster mutation!

    # 8. Materialize via canonical Attendance Calculation + Timesheet Approve -> 405m >= (480 - 90 = 390m) -> Full 1-Day Duty!
    ts_id, req = _materialize_via_canonical_timesheet(today_date, actor=pic)
    assert req is not None
    assert req["overtime_type"] == "duty"
    conn = presensi._db_connect()
    try:
        calc = conn.execute(
            "SELECT * FROM overtime_calculations WHERE overtime_request_id = ? AND is_active = 1",
            (req["id"],),
        ).fetchone()
        assert calc["eligibility_status"] == "eligible"
        # Full 1-day duty: overtime_duty_rate (250,000) * rest_day_multiplier (2.0) = 500,000
        assert calc["estimated_amount"] == 500000.0
        ev_snap = json.loads(calc["evidence_snapshot_json"])
        assert ev_snap["is_post_duty"] is True
        assert ev_snap["duty_target_minutes"] == 480
        assert ev_snap["duty_shortfall_tolerance_minutes"] == 90
        assert ev_snap["required_duty_minutes"] == 390
        assert ev_snap["duty_fallback_applied"] is False
        assert ev_snap["incident_reference"] == "INC-2026-KERUSUHAN-01"
    finally:
        conn.close()


def test_post_duty_off_day_checkin_drift_guard_and_below_tolerance_behaviors(tmp_path, monkeypatch):
    # Test Off-day emergency check-in + drift guard + hourly_fallback vs reject + 720m cap
    _db, employee, pic, admin, today_date, _policy = _seed_emergency_base(
        tmp_path,
        monkeypatch,
        allow_post_duty=True,
        allow_emergency_checkin=True,
        duty_shortfall_tolerance_minutes=90,
        duty_maximum_minutes=720,
        duty_below_minimum_behavior="hourly_fallback",
        remove_roster=False,
        mark_off_day=True,
        overtime_duty_rate=0.0,  # Force hourly rate calculation to test 720m cap too
        overtime_rate=50000.0,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)
        readiness = client.get("/api/attendance/readiness?action=checkin&method=gps").get_json()["data"]
        assert readiness["emergency_duty"]["eligible_now"] is True
        assert readiness["emergency_duty"]["reason"] == "off_day"

        proof = client.get("/api/attendance/proof?action=checkin&method=gps&emergency_duty=1").get_json()["data"]["attendance_proof"]
        ci = client.post(
            "/api/attendance/checkin",
            data={"method": "gps", "lat": "-6.2000", "lng": "106.8166", "attendance_proof": proof, "emergency_duty": "1"},
            headers={"X-CSRF-Token": csrf},
        )
        assert ci.status_code == 200
        co_proof = client.get("/api/attendance/proof?action=checkout&method=gps").get_json()["data"]["attendance_proof"]
        co = client.post(
            "/api/attendance/checkout",
            data={"method": "gps", "lat": "-6.2000", "lng": "106.8166", "attendance_proof": co_proof},
            headers={"X-CSRF-Token": csrf},
        )
        assert co.status_code == 200

    # Set checkout to 12:00 (240m = 4 hours -> below 390m required threshold)
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE employee_id = 50500 AND work_date = ? AND lower(event_type) = 'checkin'",
            (f"{today_date}T08:00:00+07:00", today_date),
        )
        conn.execute(
            "UPDATE attendance_events SET event_time = ? WHERE employee_id = 50500 AND work_date = ? AND lower(event_type) = 'checkout'",
            (f"{today_date}T12:00:00+07:00", today_date),
        )
        conn.commit()
    finally:
        conn.close()

    with flask_app.test_client() as client:
        csrf = _login_as(client, employee)
        sub = client.post(
            "/api/overtime/authorizations",
            json={
                "authorization_type": "duty",
                "approval_timing": "post_checkout",
                "work_date": today_date,
                "duty_mode": "addition",
                "employee_instruction_confirmed": True,
                "instructed_by_name": "Pak Danru",
                "instructed_by_role": "Supervisor",
                "instruction_channel": "verbal",
                "reason": "Masuk di hari off",
            },
            headers={"X-CSRF-Token": csrf},
        )
        assert sub.status_code == 201
        auth_id = sub.get_json()["data"]["id"]

        # Tamper checkout evidence -> drift guard blocks Client approval
        conn = presensi._db_connect()
        try:
            conn.execute(
                "UPDATE attendance_events SET event_time = ? WHERE employee_id = 50500 AND work_date = ? AND lower(event_type) = 'checkout'",
                (f"{today_date}T13:00:00+07:00", today_date),
            )
            conn.commit()
        finally:
            conn.close()

        csrf_pic = _login_as(client, pic)
        drift_resp = client.post(
            f"/api/overtime/authorizations/{auth_id}/approve",
            json={"duty_shift_id": 50600, "note": "Approve"},
            headers={"X-CSRF-Token": csrf_pic},
        )
        assert drift_resp.status_code == 409
        assert drift_resp.get_json()["code"] == "overtime_evidence_changed"

        # Restore checkout time so approval succeeds cleanly
        conn = presensi._db_connect()
        try:
            conn.execute(
                "UPDATE attendance_events SET event_time = ? WHERE employee_id = 50500 AND work_date = ? AND lower(event_type) = 'checkout'",
                (f"{today_date}T12:00:00+07:00", today_date),
            )
            conn.commit()
        finally:
            conn.close()

        ok_approve = client.post(
            f"/api/overtime/authorizations/{auth_id}/approve",
            json={"duty_shift_id": 50600, "note": "Valid setelah bukti diverifikasi"},
            headers={"X-CSRF-Token": csrf_pic},
        )
        assert ok_approve.status_code == 200

    # Check hourly_fallback (240m < 390m -> 4 hours * 50,000 * 2.0 = 400,000) AND reject behavior
    ts_id, req = _materialize_via_canonical_timesheet(today_date, actor=pic)
    assert req is not None
    conn = presensi._db_connect()
    try:
        calc_fb = conn.execute(
            "SELECT * FROM overtime_calculations WHERE overtime_request_id = ? AND is_active = 1",
            (req["id"],),
        ).fetchone()
        assert calc_fb["eligibility_status"] == "eligible"
        assert calc_fb["eligible_minutes"] == 240
        assert calc_fb["estimated_amount"] == 400000.0
        fb_snap = json.loads(calc_fb["evidence_snapshot_json"])
        assert fb_snap["duty_fallback_applied"] is True
        assert fb_snap["rate_source_used"] == "duty_shortfall_hourly_fallback"

        # Now flip policy to reject and re-evaluate -> ineligible!
        conn.execute("UPDATE overtime_policies SET duty_below_minimum_behavior = 'reject'")
        req_row = conn.execute("SELECT * FROM overtime_requests WHERE id = ?", (req["id"],)).fetchone()
        calc_rej = presensi._evaluate_overtime_request_with_conn(conn, req_row, actor=admin)
        assert calc_rej["eligibility_status"] == "ineligible"
        assert calc_rej["eligible_minutes"] == 0
        assert any(r["code"] == "duty_below_minimum_with_tolerance" for r in json.loads(calc_rej["reasons_json"]))

        # Now simulate 12h shift (720m) -> capped to duty_maximum_minutes=720 (not 480!)
        conn.execute(
            "UPDATE overtime_requests SET requested_minutes = 720 WHERE id = ?",
            (req["id"],),
        )
        conn.execute(
            "UPDATE timesheet_entries SET net_work_minutes = 720 WHERE timesheet_id = ? AND work_date = ?",
            (ts_id, today_date),
        )
        req_12h = conn.execute("SELECT * FROM overtime_requests WHERE id = ?", (req["id"],)).fetchone()
        calc_12h = presensi._evaluate_overtime_request_with_conn(conn, req_12h, actor=admin)
        assert calc_12h["eligibility_status"] == "eligible"
        assert calc_12h["capped_minutes"] == 720
        assert calc_12h["eligible_minutes"] == 720
        conn.commit()
    finally:
        conn.close()


def test_post_duty_ui_markers_render_across_admin_client_and_dsbev1(tmp_path, monkeypatch):
    _db, employee, pic, admin, _date, _policy = _seed_emergency_base(
        tmp_path, monkeypatch, allow_post_duty=True, allow_emergency_checkin=True
    )
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_as(client, admin)
        admin_html = client.get("/dashboard/admin/overtime").get_data(as_text=True)
        assert "data-tso-postduty-toggle" in admin_html
        assert "allow_emergency_unscheduled_checkin" in admin_html
        assert "duty_shortfall_tolerance_minutes" in admin_html
        assert "duty_maximum_minutes" in admin_html
        assert "duty_below_minimum_behavior" in admin_html
        assert 'value="post_duty"' in admin_html
        assert 'data-tso-policy-sim-panel hidden' in admin_html
        sim_resp = client.get("/api/overtime/policies/simulate?work_date=2026-12-22&employee_id=50500&site_id=50300")
        assert sim_resp.status_code == 200
        sim_data = sim_resp.get_json()["data"]
        assert sim_data["resolved_scope"]["employee_id"] == 50500
        assert sim_data["resolved_scope"]["site_id"] == 50300
        assert sim_data["effective_policy"]["id"] == _policy["id"]

        monkeypatch.setattr(
            presensi,
            "_get_client_dashboard_policy",
            lambda _cid: {"izin_overtime": True, "izin_kehadiran": True, "edit_policy": False},
        )
        _login_as(client, pic)
        client_html = client.get("/dashboard/client").get_data(as_text=True)
        assert "Lembur Aktual (Setelah Check-out)" in client_html
        assert "Duty Darurat" in client_html
        assert "Tidak ada perintah penebalan" in client_html
        assert "client-dashboard-v2-20261222-postduty" in client_html

        _login_as(client, employee)
        emp_html = client.get("/dashboard/pegawai").get_data(as_text=True)
        assert "dsbEmergencyCheckinCard" in emp_html
        assert "dsbPostDutyPrompt" in emp_html
        assert 'data-overtime-kind="post_duty"' in emp_html
        assert "dsbev1-mobile-20261222-postduty" in emp_html
