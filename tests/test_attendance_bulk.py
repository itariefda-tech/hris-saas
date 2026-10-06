import io
import json
from datetime import date, timedelta
from uuid import uuid4

import pytest
from PIL import Image

import app as r
from services.attendance_bulk import BulkError
from tests.test_attendance_calculation_stage5 import _seed_stage5_base
from tests.test_attendance_correction_stage6 import _stage6_actor, _stage6_employee


def photo_bytes():
    stream = io.BytesIO()
    Image.new("RGB", (16, 16), "blue").save(stream, "PNG")
    return stream.getvalue()


@pytest.fixture
def bulk_env(tmp_path, monkeypatch):
    monkeypatch.setenv("ENABLE_SEED_DATA", "0")
    monkeypatch.setenv("ALLOW_DEMO_FALLBACK", "0")
    monkeypatch.setenv("FLASK_SECRET", "bulk-test-disposable")
    monkeypatch.setattr(r, "DB_PATH", str(tmp_path / "bulk.db"))
    monkeypatch.setattr(r, "_upload_storage_root", lambda: str(tmp_path / "uploads"))
    monkeypatch.setattr(r, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    monkeypatch.setattr(r, "_require_subscription_status", lambda *_a, **_k: None)
    r._init_db()
    conn = r._db_connect()
    _seed_stage5_base(conn)
    roster = dict(conn.execute("SELECT * FROM employee_rosters WHERE roster_date='2026-07-18'").fetchone())
    roster.pop("id")
    for offset in range(1, 10):
        day = (date(2026, 7, 18) + timedelta(days=offset)).isoformat()
        if not conn.execute("SELECT 1 FROM employee_rosters WHERE employee_id=50500 AND roster_date=?", (day,)).fetchone():
            roster["roster_date"] = day
            conn.execute(f"INSERT INTO employee_rosters ({','.join(roster)}) VALUES ({','.join('?' for _ in roster)})", tuple(roster.values()))
    conn.commit()
    conn.close()
    actor = [_stage6_employee()]
    monkeypatch.setattr(r, "_current_user", lambda: actor[0])
    app = r.create_app()
    app.config.update(TESTING=True, ATTENDANCE_BULK_EVIDENCE_ROOT=str(tmp_path / "private"))
    client = app.test_client()
    with client.session_transaction() as session:
        session["user"] = {"id": actor[0].id, "role": actor[0].role, "email": actor[0].email}
        session["csrf_token"] = "bulk-csrf"
    return {"client": client, "actor": actor, "app": app, "tmp": tmp_path, "headers": {"X-CSRF-Token": "bulk-csrf"}}


def preview(env, **changes):
    data = {"date_from": "2026-07-18", "date_to": "2026-07-22", "kind": "missing_day", **changes}
    return env["client"].post("/api/attendance/bulk/preview", json=data, headers=env["headers"])


def submission(env, **changes):
    checked = preview(env).get_json()
    assert checked["ok"], checked
    return {"date_from": "2026-07-18", "date_to": "2026-07-22", "kind": "missing_day",
            "request_key": str(uuid4()), "preview_token": checked["data"]["preview_token"],
            "days": json.dumps(checked["data"]["days"]), "reason": "Ponsel rusak; tetap bertugas lima hari.", **changes}


def submit(env, data=None, photo=None):
    return env["client"].post("/api/attendance/bulk", data={**(data or submission(env)),
        "csrf_token": "bulk-csrf",
        "attachment": (io.BytesIO(photo if photo is not None else photo_bytes()), "bukti.png")}, headers=env["headers"])


def decide(env, batch, action="APPROVE", **changes):
    env["actor"][0] = _stage6_actor()
    return env["client"].post(f"/api/attendance/bulk/{batch['key']}/decision", json={"action": action,
        "note": "Diverifikasi oleh supervisor.", "revisions": {str(day["id"]): day["revision"] for day in batch["days"]},
        "routing_revisions": {str(day["id"]): day.get("routing_revision") for day in batch["days"]}, **changes}, headers=env["headers"])


def counts():
    conn = r._db_connect()
    result = {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in
              ("attendance_correction_requests", "attendance_events", "attendance_calculations", "attendance_correction_histories")}
    conn.close()
    return result


def test_five_day_submission_retry_approval_and_canonical_downstream(bulk_env, monkeypatch):
    env = bulk_env
    data = submission(env)
    response = submit(env, data)
    assert response.status_code == 201, response.get_json()
    batch = response.get_json()["data"]
    assert len(batch["days"]) == 5
    assert counts()["attendance_events"] == 0
    retry = submit(env, data)
    assert retry.status_code == 200
    assert counts()["attendance_correction_requests"] == 5
    assert submit(env, {**data, "reason": "Different reason"}).status_code == 409
    assert env["client"].get(batch["evidence_url"]).status_code == 200
    result = decide(env, batch)
    assert result.status_code == 200, result.get_json()
    assert counts() == {"attendance_correction_requests": 5, "attendance_events": 10,
                        "attendance_calculations": 5, "attendance_correction_histories": 10}
    assert decide(env, batch).status_code == 409
    env["actor"][0] = _stage6_employee()
    history = env["client"].get("/api/attendance/bulk").get_json()["data"]
    assert history[0]["status"] == "APPROVED"
    conn = r._db_connect()
    days = conn.execute("SELECT * FROM attendance_calculations WHERE is_active=1 ORDER BY work_date").fetchall()
    assert all(day["actual_checkin"] and day["actual_checkout"] and day["net_work_minutes"] > 0 for day in days)
    assert {day["employee_id"] for day in days} == {50500}
    assert {day["tenant_id"] for day in days} == {50100}
    conn.close()
    finalized = r._canonical_attendance_calculation_run(employee_id=50500, start_date="2026-07-18", end_date="2026-07-22", final=True)
    assert finalized["persisted"]
    actor = _stage6_actor()
    timesheet = r._canonical_timesheet_generate(employee_id=50500, period_start="2026-07-18", period_end="2026-07-22", actor=actor)
    assert timesheet["ready_for_ds3"] and len(timesheet["entries"]) == 5, timesheet.get("blockers")
    r._transition_timesheet(timesheet["id"], action="SUBMIT", actor=actor)
    r._transition_timesheet(timesheet["id"], action="APPROVE", actor=actor, note="Verified five corrected days")
    r._transition_overtime_period(timesheet["id"], action="LOCK", actor=actor, reason="No overtime this period")
    monkeypatch.setattr(r, "_resolve_pay_cycle", lambda *_a, **_k: {
        "period": "2026-07", "period_start": "2026-07-18", "period_end": "2026-07-22", "pay_date": "2026-07-22",
        "payroll_schedule": "MONTHLY", "payroll_scheme": "FULL_MONTHLY_DEDUCTION", "policy_id": None, "policy": r.DEFAULT_ATTENDANCE_POLICY.copy()})
    payroll_id = r._create_payroll_record("stage5@test.local", "2026-07", 5_000_000, require_canonical=True, actor=actor)
    payroll = r._get_payroll_by_id(payroll_id)
    assert payroll["official_calculation_source"] == "approved_timesheet_and_overtime"
    assert payroll["payroll_authority"]["timesheet_id"] == timesheet["id"]


def test_ten_day_backdated_sickness_uses_existing_leave_owner(bulk_env):
    env = bulk_env
    response = env["client"].post("/api/leave/request", data={"permission_type": "sakit",
        "csrf_token": "bulk-csrf",
        "date_from": "2026-07-18", "date_to": "2026-07-27", "reason": "Rawat inap 10 hari; baru mampu mengajukan setelah keluar RS.",
        "attachment": (io.BytesIO(photo_bytes()), "surat-dokter.png")}, headers=env["headers"])
    assert response.status_code == 200, response.get_json()
    leave = response.get_json()["data"]
    assert leave["status"] == "pending" and leave["attachment_path"]
    assert leave["date_from"] == "2026-07-18" and leave["date_to"] == "2026-07-27"
    assert counts()["attendance_events"] == 0
    env["actor"][0] = _stage6_actor()
    approval = env["client"].post("/api/leave/approve", json={"id": leave["id"], "action": "approve"}, headers=env["headers"])
    assert approval.status_code == 200, approval.get_json()
    for offset in range(10):
        day = (date(2026, 7, 18) + timedelta(days=offset)).isoformat()
        assert r._approved_leave_for_user_date(50400, day)


@pytest.mark.parametrize("changes", [
    {"date_from": "bad"}, {"date_to": "2026-07-17"}, {"date_to": "2026-09-30"},
    {"date_from": "2099-01-01", "date_to": "2099-01-02"}, {"kind": "bad"},
])
def test_invalid_ranges_write_nothing(bulk_env, changes):
    assert preview(bulk_env, **changes).status_code == 400
    assert counts()["attendance_correction_requests"] == 0


@pytest.mark.parametrize("content", [b"not-a-photo", b"", b"x" * (2 * 1024 * 1024 + 1)], ids=["invalid", "empty", "oversize"])
def test_invalid_evidence_rejected(bulk_env, content):
    assert submit(bulk_env, photo=content).status_code == 400
    assert counts()["attendance_correction_requests"] == 0


def test_missing_roster_and_overlapping_requests_block_all_days(bulk_env):
    response = submit(bulk_env)
    assert response.status_code == 201
    assert preview(bulk_env).status_code == 409
    assert preview(bulk_env, date_to="2026-07-28", date_from="2026-07-28").status_code == 400


def test_rejection_requires_note_and_preserves_no_attendance(bulk_env):
    batch = submit(bulk_env).get_json()["data"]
    assert decide(bulk_env, batch, "REJECT", note="").status_code == 400
    assert decide(bulk_env, batch, "REJECT").status_code == 200
    assert counts()["attendance_events"] == 0
    assert counts()["attendance_calculations"] == 0


def test_tenant_self_approval_evidence_and_csrf_guards(bulk_env):
    env = bulk_env
    batch = submit(env).get_json()["data"]
    assert env["client"].post(f"/api/attendance/bulk/{batch['key']}/decision", json={}, headers=env["headers"]).status_code == 403
    assert env["client"].post("/api/attendance/bulk/preview", json={}).status_code in {400, 403}
    env["actor"][0] = r.User(id=60000, email="other@test.local", role="employee", name="Other", tier="enterprise", tenant_id=50100)
    assert env["client"].get(batch["evidence_url"]).status_code == 404
    assert env["client"].get("/api/attendance/bulk").get_json()["data"] == []
    env["actor"][0] = r.User(id=60000, email="foreign@test.local", role="hr_superadmin", name="Other", tier="enterprise", tenant_id=60100)
    assert env["client"].get(batch["evidence_url"]).status_code == 404
    assert env["client"].get("/api/attendance/bulk?review=1").get_json()["data"] == []
    public = "/uploads/attendance-bulk/50100/50400/" + batch["key"].split("-", 2)[2] + ".png"
    assert env["client"].get(public).status_code == 404


def test_creation_failure_rolls_back_every_day_and_photo(bulk_env, monkeypatch):
    original = r._create_attendance_correction_request
    calls = []
    def fail_second(*args, **kwargs):
        calls.append(1)
        if len(calls) == 2:
            raise BulkError("Injected failure", 409)
        return original(*args, **kwargs)
    monkeypatch.setattr(r, "_create_attendance_correction_request", fail_second)
    assert submit(bulk_env).status_code == 409
    assert all(value == 0 for value in counts().values())
    assert not list((bulk_env["tmp"] / "private").rglob("*.png"))


def test_decision_failure_rolls_back_events_calculations_status_and_history(bulk_env, monkeypatch):
    batch = submit(bulk_env).get_json()["data"]
    original = r._materialize_attendance_correction_with_conn
    def fail_second(conn, row, actor):
        if row["work_date"] == "2026-07-19":
            raise BulkError("Injected approval failure", 409)
        return original(conn, row, actor)
    monkeypatch.setattr(r, "_materialize_attendance_correction_with_conn", fail_second)
    assert decide(bulk_env, batch).status_code == 409
    assert counts() == {"attendance_correction_requests": 5, "attendance_events": 0,
                        "attendance_calculations": 0, "attendance_correction_histories": 5}


def test_roster_change_after_preview_or_submission_blocks_stale_write(bulk_env):
    data = submission(bulk_env)
    conn = r._db_connect()
    conn.execute("UPDATE shifts SET end_time='18:00' WHERE id=50600")
    conn.commit()
    conn.close()
    assert submit(bulk_env, data).status_code == 409
    batch = submit(bulk_env).get_json()["data"]
    conn = r._db_connect()
    conn.execute("UPDATE shifts SET end_time='19:00' WHERE id=50600")
    conn.commit()
    conn.close()
    assert decide(bulk_env, batch).status_code == 409
    assert counts()["attendance_events"] == 0


def test_locked_calculation_after_submission_blocks_approval(bulk_env):
    batch = submit(bulk_env).get_json()["data"]
    result = r._canonical_attendance_calculation_run(employee_id=50500, start_date="2026-07-20", end_date="2026-07-20", final=True, lock=True)
    assert result["persisted"]
    assert decide(bulk_env, batch).status_code == 409
    assert counts()["attendance_events"] == 0


def test_desktop_mobile_pages_render(bulk_env):
    assert bulk_env["client"].get("/dashboard/employee/attendance-bulk").status_code == 200
    bulk_env["actor"][0] = _stage6_actor()
    response = bulk_env["client"].get("/dashboard/approvals/attendance-bulk")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard/admin/approvals") or "/dashboard/admin/approvals" in response.headers["Location"]
    assert bulk_env["client"].get("/dashboard/admin/approvals").status_code == 200


def test_bulk_tab_visible_with_manage_attendance_permission(bulk_env, monkeypatch):
    bulk_env["actor"][0] = _stage6_actor()
    original_permissions = r._effective_permissions_for
    monkeypatch.setattr(r, "_effective_permissions_for", lambda user: {
        **original_permissions(user), "approve_requests": False, "manage_attendance": True,
    })
    page = bulk_env["client"].get("/dashboard/admin/approvals")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert 'href="/dashboard/admin/approvals' in html or 'href="/dashboard/admin/approvals"' in html
    assert '<span class="hr-binder-tab__label">Manual Approval</span>' in html
    assert 'data-bulk-actions="attendance"' in html


def test_bulk_review_lists_all_scoped_projects_from_last_seven_submission_days(bulk_env):
    env = bulk_env
    batches = []
    for start, end in ((18, 20), (21, 23), (24, 26)):
        from_day = f"2026-07-{start}"
        to_day = f"2026-07-{end}"
        planned = preview(env, date_from=from_day, date_to=to_day).get_json()["data"]
        data = {"date_from": from_day, "date_to": to_day, "kind": "missing_day",
                "request_key": str(uuid4()), "preview_token": planned["preview_token"],
                "days": json.dumps(planned["days"]), "reason": "Bukti lintas Project"}
        response = submit(env, data)
        assert response.status_code == 201, response.get_json()
        batches.append(response.get_json()["data"])

    today = date.today()
    conn = r._db_connect()
    try:
        conn.execute("INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
                     "VALUES (50901, 50100, 50200, 'Project Kedua', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)")
        for batch, submitted, site_id in zip(
            batches,
            (today - timedelta(days=7), today - timedelta(days=6), today),
            (50300, 50300, 50901),
        ):
            conn.execute("UPDATE attendance_correction_requests SET created_at = ?, site_id = ? "
                         "WHERE correction_key LIKE ?",
                         (submitted.isoformat() + " 10:00:00", site_id, "bulk:" + batch["key"] + ":%"))
        conn.commit()
    finally:
        conn.close()

    env["actor"][0] = _stage6_actor()
    redirect_resp = env["client"].get("/dashboard/approvals/attendance-bulk")
    assert redirect_resp.status_code == 302
    page = env["client"].get("/dashboard/admin/approvals")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Manual Approval" in html
    assert 'data-bulk-actions="attendance"' in html
    listed = env["client"].get("/api/attendance/bulk?review=1")
    assert listed.status_code == 200
    rows = listed.get_json()["data"]
    assert {row["key"] for row in rows} == {batches[1]["key"], batches[2]["key"]}
    assert {day["site_id"] for row in rows for day in row["days"]} == {50300, 50901}
    recent = env["client"].get("/api/attendance/approvals/recent")
    assert recent.status_code == 200
    table_rows = recent.get_json()["data"]
    assert {row["id"] for row in table_rows} == {batches[1]["key"], batches[2]["key"]}
    assert {row["project_name"] for row in table_rows} == {"Stage5 Site", "Project Kedua"}
    assert all(row["request_kind"] == "bulk" and row["batch"]["days"] for row in table_rows)


def test_recent_approvals_include_regular_requests_across_projects(bulk_env):
    env = bulk_env
    conn = r._db_connect()
    try:
        conn.execute("INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
                     "VALUES (50901, 50100, 50200, 'Project Kedua', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)")
        today = date.today()
        for index, (site_id, created_at) in enumerate((
            (50300, today - timedelta(days=7)),
            (50300, today - timedelta(days=6)),
            (50901, today),
        )):
            conn.execute(
                "INSERT INTO attendance_correction_requests "
                "(correction_key, correction_version, tenant_id, employee_id, employee_user_id, "
                "employee_email, site_id, work_date, correction_type, status, before_json, "
                "after_json, reason, requested_at, created_at) "
                "VALUES (?, ?, 50100, 50500, 50400, 'stage5@test.local', ?, '2026-07-18', "
                "'missing_punch', 'PENDING', '{}', '{\"checkin\":\"08:00\"}', ?, ?, ?)",
                (f"recent-proof-{index}", r.ATTENDANCE_CORRECTION_VERSION, site_id,
                 f"Recent approval {index}", created_at.isoformat() + " 10:00:00",
                 created_at.isoformat() + " 10:00:00"),
            )
        conn.commit()
    finally:
        conn.close()
    env["actor"][0] = _stage6_actor()
    response = env["client"].get("/api/attendance/approvals/recent")
    assert response.status_code == 200
    rows = response.get_json()["data"]
    assert {row["reason"] for row in rows} == {"Recent approval 1", "Recent approval 2"}
    assert {row["project_name"] for row in rows} == {"Stage5 Site", "Project Kedua"}
    assert all(row["request_kind"] == "correction" for row in rows)


def test_recent_manual_approval_uses_historical_site_after_assignment_ends(bulk_env):
    conn = r._db_connect()
    try:
        conn.execute("INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
                     "VALUES (50901, 50100, 50200, 'Former Project', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)")
        conn.execute("UPDATE assignments SET site_id = 50901, status = 'ENDED', end_date = '2026-07-31' "
                     "WHERE id = 50700")
        conn.execute("INSERT INTO manual_attendance_requests "
                     "(employee_id, client_id, branch_id, employee_name, employee_email, date, time, "
                     "action, reason, status, created_by_user_id, created_by_email, created_by_role, created_at) "
                     "VALUES (50500, 50200, 50300, 'Stage5 Worker', 'stage5@test.local', '2026-07-18', "
                     "'08:00', 'checkin', 'Historical placement', 'PENDING', 50400, 'stage5@test.local', "
                     "'employee', ?)", (date.today().isoformat() + " 10:00:00",))
        conn.commit()
    finally:
        conn.close()

    bulk_env["actor"][0] = _stage6_actor()
    response = bulk_env["client"].get("/api/attendance/approvals/recent")
    assert response.status_code == 200
    rows = response.get_json()["data"]
    assert len(rows) == 1
    assert rows[0]["project_name"] == "Former Project"
    assert rows[0]["site_id"] == 50901


def test_recent_manual_approval_keeps_legacy_employee_site_without_assignment(bulk_env):
    conn = r._db_connect()
    try:
        conn.execute("UPDATE assignments SET status = 'CANCELLED' WHERE id = 50700")
        conn.execute("INSERT INTO manual_attendance_requests "
                     "(employee_id, employee_name, employee_email, date, time, action, reason, status, "
                     "created_by_user_id, created_by_email, created_by_role, created_at) "
                     "VALUES (50500, 'Stage5 Worker', 'stage5@test.local', '2026-07-18', '08:00', "
                     "'checkin', 'Legacy employee site', 'PENDING', 50400, 'stage5@test.local', "
                     "'employee', ?)", (date.today().isoformat() + " 10:00:00",))
        conn.commit()
    finally:
        conn.close()

    bulk_env["actor"][0] = _stage6_actor()
    response = bulk_env["client"].get("/api/attendance/approvals/recent")
    assert response.status_code == 200
    rows = response.get_json()["data"]
    assert len(rows) == 1
    assert rows[0]["site_id"] == 50300


@pytest.mark.parametrize("actual_checkin, expected_minutes, checkin_day", [("22:00", 480, "2026-07-18"), ("01:00", 300, "2026-07-19")])
def test_overnight_shift_keeps_business_date_and_next_day_checkout(bulk_env, actual_checkin, expected_minutes, checkin_day):
    conn = r._db_connect()
    conn.execute("UPDATE shifts SET start_time='22:00', end_time='06:00', is_overnight=1 WHERE id=50600")
    conn.commit()
    conn.close()
    data = submission(bulk_env)
    days = json.loads(data["days"])
    for day in days:
        day["checkin"] = actual_checkin
    data["days"] = json.dumps(days)
    batch = submit(bulk_env, data).get_json()["data"]
    result = decide(bulk_env, batch)
    assert result.status_code == 200, result.get_json()
    conn = r._db_connect()
    event = conn.execute("SELECT * FROM attendance_events WHERE work_date='2026-07-18' AND event_type='checkout'").fetchone()
    assert event["event_time"].startswith("2026-07-19")
    calculation = conn.execute("SELECT * FROM attendance_calculations WHERE work_date='2026-07-18' AND is_active=1").fetchone()
    assert calculation["is_overnight"] == 1
    checkin = conn.execute("SELECT event_time FROM attendance_events WHERE work_date='2026-07-18' AND event_type='checkin'").fetchone()
    assert checkin["event_time"].startswith(checkin_day)
    assert calculation["gross_work_minutes"] == expected_minutes
    conn.close()


def test_overnight_rejects_checkout_before_after_midnight_checkin(bulk_env):
    conn = r._db_connect()
    conn.execute("UPDATE shifts SET start_time='22:00', end_time='06:00', is_overnight=1 WHERE id=50600")
    conn.commit()
    conn.close()
    data = submission(bulk_env)
    days = json.loads(data["days"])
    days[0].update(checkin="01:00", checkout="23:00")
    data["days"] = json.dumps(days)
    assert submit(bulk_env, data).status_code == 400
    assert counts()["attendance_correction_requests"] == 0


def test_missing_checkin_preserves_existing_checkout(bulk_env):
    env = bulk_env
    original = r._create_attendance_correction_request({"employee_user_id": 50400, "work_date": "2026-07-18",
        "correction_type": "missing_punch", "after": {"checkout": "17:00"}, "reason": "Existing checkout"}, _stage6_employee(), submit=True)
    r._transition_attendance_correction_request(original["id"], action="APPROVE", actor=_stage6_actor())
    data = {"date_from": "2026-07-18", "date_to": "2026-07-18", "kind": "missing_checkin"}
    checked = preview(env, **data).get_json()["data"]
    invalid_days = [{**day, "checkin": "18:00"} for day in checked["days"]]
    invalid = submit(env, {**data, "request_key": str(uuid4()), "preview_token": checked["preview_token"],
        "days": json.dumps(invalid_days), "reason": "Jam masuk setelah pulang"})
    assert invalid.status_code == 409
    response = submit(env, {**data, "request_key": str(uuid4()), "preview_token": checked["preview_token"],
        "days": json.dumps(checked["days"]), "reason": "Check-in hilang"})
    assert response.status_code == 201, response.get_json()
    assert decide(env, response.get_json()["data"]).status_code == 200
    assert counts()["attendance_events"] == 2


def test_missing_photo_file_blocks_approval(bulk_env):
    batch = submit(bulk_env).get_json()["data"]
    for photo in (bulk_env["tmp"] / "private").rglob("*.png"):
        photo.unlink()  # Only this test's disposable photo.
    assert decide(bulk_env, batch).status_code == 409
    assert counts()["attendance_events"] == 0


def test_permission_denial_blocks_review(bulk_env, monkeypatch):
    bulk_env["actor"][0] = _stage6_actor()
    monkeypatch.setattr(r, "_require_permission", lambda *_a, **_k: (r.jsonify(ok=False), 403))
    assert bulk_env["client"].get("/api/attendance/bulk?review=1").status_code == 403


@pytest.mark.parametrize("action", ["APPROVE", "REJECT", "CANCEL"])
def test_routed_batches_use_assigned_adapter_and_do_not_bypass_permissions(bulk_env, monkeypatch, action):
    from services.approval_routing import ApprovalRoutingService
    env = bulk_env
    admin = _stage6_actor()
    conn = r._db_connect()
    conn.execute("""INSERT INTO users(id,email,name,role,password_hash,is_active,tenant_id,client_id,site_id,created_at)
        VALUES(?,?,?,?, 'test',1,50100,50200,50300,?)""", (admin.id, admin.email, admin.name, admin.role, r._now_ts()))
    routing = ApprovalRoutingService(conn, 50100, feature_enabled=True)
    actor = {"user_id": admin.id, "tenant_id": 50100, "role": admin.role, "permissions": {"approval.routing.manage"}}
    routing.create_assignment({"approval_type": "attendance_regularization", "scope_type": "SITE", "scope_id": 50300,
        "step_type": "ADMIN", "user_id": admin.id, "assignment_role": "PRIMARY", "priority": 0, "effective_from": "2026-07-01"}, actor=actor)
    policy = routing.create_policy({"approval_type": "attendance_regularization", "scope_type": "SITE", "scope_id": 50300,
        "route_key": "admin_direct", "sla_minutes": 240, "takeover_after_sla": True, "risk_rules": {}, "effective_from": "2026-07-01"}, actor=actor)
    routing.activate_policy(policy["policy_key"], actor=actor)
    conn.commit()
    conn.close()
    env["app"].config[r.APPROVAL_ROUTING_ENABLED_CONFIG] = True
    response = submit(env)
    assert response.status_code == 201, response.get_json()
    batch = response.get_json()["data"]
    assert all(day["routing_revision"] for day in batch["days"])
    if action == "CANCEL":
        result = env["client"].post(f"/api/attendance/bulk/{batch['key']}/cancel",
            json={"revisions": {str(day["id"]): day["revision"] for day in batch["days"]}}, headers=env["headers"])
        assert result.status_code == 200, result.get_json()
        conn = r._db_connect()
        assert conn.execute("SELECT COUNT(*) FROM approval_instances WHERE routing_status='INVALIDATED'").fetchone()[0] == 5
        conn.close()
        assert counts()["attendance_events"] == 0
        return
    with monkeypatch.context() as denied:
        denied.setattr(r, "_tenant_user_has_permission", lambda *_args: False)
        assert decide(env, batch).status_code == 403
    result = decide(env, batch, action)
    assert result.status_code == 200, result.get_json()
    conn = r._db_connect()
    domain_status = "APPROVED" if action == "APPROVE" else "REJECTED"
    assert conn.execute("SELECT COUNT(*) FROM approval_instances WHERE routing_status='COMPLETED' AND domain_status=?", (domain_status,)).fetchone()[0] == 5
    assert conn.execute("SELECT COUNT(*) FROM approval_steps WHERE status=?", (domain_status,)).fetchone()[0] == 5
    conn.close()
    assert counts()["attendance_events"] == (10 if action == "APPROVE" else 0)


def test_off_day_is_excluded_without_creating_attendance(bulk_env):
    conn = r._db_connect()
    shift = dict(conn.execute("SELECT * FROM shifts WHERE id=50600").fetchone())
    shift.update(id=50601, code="OFF", name="Off day", is_off_day=1)
    conn.execute(f"INSERT INTO shifts ({','.join(shift)}) VALUES ({','.join('?' for _ in shift)})", tuple(shift.values()))
    conn.execute("UPDATE employee_rosters SET shift_id=50601 WHERE roster_date='2026-07-20'")
    conn.commit()
    conn.close()
    checked = preview(bulk_env).get_json()
    assert checked["ok"], checked
    assert checked["data"]["skipped_dates"] == ["2026-07-20"]
    batch = submit(bulk_env).get_json()["data"]
    assert len(batch["days"]) == 4
    assert decide(bulk_env, batch).status_code == 200
    assert counts()["attendance_events"] == 8


def test_cancel_entire_batch_and_resubmit_without_duplicates(bulk_env):
    env = bulk_env
    batch = submit(env).get_json()["data"]
    revisions = {str(day["id"]): day["revision"] for day in batch["days"]}
    assert env["client"].get("/api/attendance/regularizations").get_json()["data"] == []
    assert env["client"].post(f"/api/attendance/regularizations/{batch['days'][0]['id']}/cancel", json={}, headers=env["headers"]).status_code == 404
    response = env["client"].post(f"/api/attendance/bulk/{batch['key']}/cancel", json={"revisions": revisions}, headers=env["headers"])
    assert response.status_code == 200
    assert env["client"].get("/api/attendance/bulk").get_json()["data"][0]["status"] == "CANCELLED"
    assert decide(env, batch).status_code == 409
    assert counts()["attendance_events"] == 0
    env["actor"][0] = _stage6_employee()
    assert submit(env).status_code == 201


def test_partial_decision_reloads_and_processes_remaining_pending_days(bulk_env):
    env = bulk_env
    batch = submit(env).get_json()["data"]
    r._transition_attendance_correction_request(batch["days"][0]["id"], action="REJECT", actor=_stage6_actor(), note="First day unsupported")
    assert decide(env, batch).status_code == 409
    refreshed = env["client"].get("/api/attendance/bulk?review=1").get_json()["data"][0]
    assert refreshed["status"] == "PARTIAL"
    assert decide(env, refreshed).status_code == 200
    assert counts()["attendance_events"] == 8


def test_approved_payroll_blocks_new_corrections(bulk_env):
    conn = r._db_connect()
    conn.execute("""INSERT INTO payroll(employee_id,employee_email,period,status,created_at)
        VALUES(50500,'stage5@test.local','2026-07','approved',?)""", (r._now_ts(),))
    conn.commit()
    conn.close()
    assert preview(bulk_env).status_code == 409
    assert counts()["attendance_correction_requests"] == 0
