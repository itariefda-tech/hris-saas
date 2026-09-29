"""Disposable bearer API coverage for the eight Android dashboard request actions."""
import base64
import io
from datetime import date, timedelta
from uuid import uuid4

import pytest
from PIL import Image

import app as h
from test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401


def _actor():
    return h.User(id=95000, email="uat-approver@test.local", role="hr_superadmin",
                  name="Synthetic approver", tier="enterprise", tenant_id=9501)


def _photo():
    stream = io.BytesIO()
    Image.new("RGB", (16, 16), "blue").save(stream, "PNG")
    return "data:image/png;base64," + base64.b64encode(stream.getvalue()).decode()


@pytest.mark.parametrize("kind,expected", [
    ("annual", "annual_leave"), ("izin", "permission"),
    ("sakit", "sick_leave"), ("special", "special_leave"),
])
def test_mobile_leave_types_receipt_attachment_and_decision(mobile_attendance_fixture, tmp_path, monkeypatch, kind, expected):
    f = mobile_attendance_fixture
    monkeypatch.setattr(h, "_upload_storage_root", lambda: str(tmp_path / "uploads"))
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    body = dict(client_event_id=str(uuid4()), permission_type=kind,
                date_from=f["today"], date_to=f["today"], reason="Synthetic UAT request",
                attachment_base64=_photo())
    endpoint = "/api/v1/mobile/leave/requests"
    response = client.post(endpoint, json=body, headers=headers)
    assert response.status_code == 201, response.get_json()
    receipt = response.get_json()["data"]
    assert receipt["request_kind"] == expected
    assert receipt["status"] == "pending"
    assert client.post(endpoint, json=body, headers=headers).get_json()["data"] == receipt
    assert client.post(endpoint, json={**body, "reason": "Changed"}, headers=headers).status_code == 409
    assert not h._list_leave_active_for_date(f["today"])
    conn = h._db_connect()
    try:
        rows = conn.execute("SELECT * FROM leave_requests WHERE employee_id=9901").fetchall()
        assert len(rows) == 1
        assert rows[0]["attachment_path"]
        assert list((tmp_path / "uploads").rglob("*.png"))
    finally:
        conn.close()
    assert h._update_leave_request_status(receipt["id"], "approved", _actor(), "Verified fixture")
    assert not h._update_leave_request_status(receipt["id"], "rejected", _actor(), "Stale decision")
    assert len(h._list_leave_active_for_date(f["today"])) == 1
    history = client.get(endpoint, headers=headers).get_json()["data"]["items"]
    assert history[0]["status"] == "approved"
    assert history[0]["request_kind"] == expected
    assert not {"attachment_base64", "attachment_path", "employee_email"} & history[0].keys()


@pytest.mark.parametrize("overnight", [False, True])
@pytest.mark.parametrize("kind,action,correction_type", [
    ("missing_checkin", "checkin", "missing_punch"),
    ("missing_checkout", "checkout", "missing_punch"),
    ("update_checkin", "checkin", "update_event"),
    ("update_checkout", "checkout", "update_event"),
])
def test_mobile_corrections_keep_direction_and_business_date(mobile_attendance_fixture, overnight, kind, action, correction_type):
    f = mobile_attendance_fixture
    if overnight:
        conn = h._db_connect()
        try:
            conn.execute("UPDATE shifts SET start_time='22:00',end_time='06:00',is_overnight=1 WHERE id=9881")
            conn.commit()
        finally:
            conn.close()
    if kind.startswith("update_"):
        conn = h._db_connect()
        try:
            initial_time = "10:00" if action == "checkin" else "18:00"
            conn.execute(
                """
                INSERT INTO attendance_events (
                    idempotency_key, tenant_id, employee_id, employee_user_id, employee_email,
                    site_id, event_type, event_source, work_date, event_time, raw_payload_json, created_at
                ) VALUES (?, 9501, 9901, 9801, ?, ?, ?, 'mobile', ?, ?, '{}', ?)
                """,
                (
                    str(uuid4()),
                    f["email"],
                    f["site_id"],
                    action,
                    f["today"],
                    f"{f['today']}T{initial_time}:00Z",
                    h._now_ts(),
                ),
            )
            conn.commit()
        finally:
            conn.close()
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    punch = ("22:00" if action == "checkin" else "06:00") if overnight else ("08:00" if action == "checkin" else "17:00")
    body = dict(client_event_id=str(uuid4()), regularization_type=kind, date=f["today"],
                time=punch, reason="Synthetic correction", attachment_base64=_photo())
    endpoint = "/api/v1/mobile/regularizations"
    response = client.post(endpoint, json=body, headers=headers)
    assert response.status_code == 201, response.get_json()
    receipt = response.get_json()["data"]
    for key, expected in (("regularization_type", kind), ("action", action), ("time", punch),
                          ("correction_type", correction_type), ("status", "PENDING")):
        assert receipt[key] == expected
    assert client.post(endpoint, json=body, headers=headers).get_json()["data"] == receipt
    assert client.post(endpoint, json={**body, "time": "09:01"}, headers=headers).status_code == 409
    conn = h._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM attendance_correction_requests").fetchone()[0] == 1
        expected_events = 1 if kind.startswith("update_") else 0
        assert conn.execute("SELECT COUNT(*) FROM attendance_events").fetchone()[0] == expected_events
    finally:
        conn.close()
    h._transition_attendance_correction_request(receipt["id"], action="APPROVE", actor=_actor(), note="Verified fixture")
    conn = h._db_connect()
    try:
        events = conn.execute("SELECT * FROM attendance_events WHERE event_source='correction'").fetchall()
        assert len(events) == 1
        event = events[0]
        expected_day = date.fromisoformat(f["today"]) + timedelta(days=int(overnight and action == "checkout"))
        assert event["event_time"].startswith(f"{expected_day}T{punch}")
        assert event["work_date"] == f["today"]
        assert event["event_type"] == action
        assert event["event_source"] == "correction"
        assert conn.execute("SELECT COUNT(*) FROM attendance").fetchone()[0] == 0
    finally:
        conn.close()
    history = client.get(endpoint, headers=headers).get_json()["data"]["items"]
    assert history[0]["status"] == "APPROVED"
    assert history[0]["regularization_type"] == kind
    assert history[0]["time"] == punch
    assert not {"after_json", "attachment_base64", "employee_email"} & history[0].keys()


def test_mobile_invalid_requests_and_rejection_do_not_create_events(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    tomorrow = (date.fromisoformat(f["today"]) + timedelta(days=1)).isoformat()
    invalid = dict(client_event_id=str(uuid4()), permission_type="annual", date_from=tomorrow,
                   date_to=f["today"], reason="Invalid range")
    assert client.post("/api/v1/mobile/leave/requests", json=invalid, headers=headers).status_code == 422
    correction = dict(client_event_id=str(uuid4()), regularization_type="missing_checkout",
                      date=f["today"], time="25:00", reason="Synthetic correction")
    endpoint = "/api/v1/mobile/regularizations"
    assert client.post(endpoint, json=correction, headers=headers).status_code == 422
    correction.update(client_event_id=str(uuid4()), time="17:00")
    response = client.post(endpoint, json=correction, headers=headers)
    assert response.status_code == 201, response.get_json()
    request_id = response.get_json()["data"]["id"]
    h._transition_attendance_correction_request(request_id, action="REJECT", actor=_actor(), note="Synthetic rejection")
    assert client.get(endpoint, headers=headers).get_json()["data"]["items"][0]["status"] == "REJECTED"
    conn = h._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM attendance_events").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM leave_requests").fetchone()[0] == 0
    finally:
        conn.close()


def test_mobile_correction_reaches_assigned_admin_approval_api(mobile_attendance_fixture, monkeypatch):
    from services.approval_routing import ApprovalRoutingService

    f = mobile_attendance_fixture
    f["app"].config[h.APPROVAL_ROUTING_ENABLED_CONFIG] = True
    admin = _actor()
    conn = h._db_connect()
    try:
        conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tenant_id,tier,created_at) "
                     "VALUES (?,?,?,?,?,1,?,'enterprise',?)",
                     (admin.id, admin.email, admin.name, admin.role, "fixture-only", admin.tenant_id, h._now_ts()))
        actor = dict(user_id=admin.id, tenant_id=admin.tenant_id, role=admin.role,
                     permissions={"approval.routing.manage"})
        routing = ApprovalRoutingService(conn, admin.tenant_id, feature_enabled=True)
        routing.create_assignment(dict(approval_type="attendance_regularization", scope_type="SITE",
            scope_id=f["site_id"], step_type="ADMIN", user_id=admin.id, assignment_role="PRIMARY",
            priority=0, effective_from="2025-01-01"), actor=actor)
        policy = routing.create_policy(dict(approval_type="attendance_regularization", scope_type="SITE",
            scope_id=f["site_id"], route_key="admin_direct", sla_minutes=240, takeover_after_sla=True,
            risk_rules={}, effective_from="2025-01-01"), actor=actor)
        routing.activate_policy(policy["policy_key"], actor=actor)
        conn.commit()
    finally:
        conn.close()
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    response = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="missing_checkout", date=f["today"],
        time="17:00", reason="Synthetic routed correction"))
    assert response.status_code == 201, response.get_json()
    approver = f["app"].test_client()
    monkeypatch.setattr(h, "_current_user", lambda: admin)
    with approver.session_transaction() as session:
        session["user"] = dict(id=admin.id, role=admin.role, email=admin.email)
        session["csrf_token"] = "uat-csrf"
    endpoint = "/api/admin/attendance-regularizations/approvals"
    inbox = approver.get(endpoint)
    assert inbox.status_code == 200, inbox.get_json()
    tasks = inbox.get_json()["data"]["tasks"]
    assert len(tasks) == 1
    task = tasks[0]
    decision = approver.post(f"{endpoint}/{task['task_key']}/decision", headers={"X-CSRF-Token": "uat-csrf"}, json=dict(
        decision="APPROVE", expected_routing_revision=task["routing_revision"],
        expected_domain_revision=task["domain_revision"], request_key=str(uuid4()), note="Verified fixture"))
    assert decision.status_code == 200, decision.get_json()
    assert decision.get_json()["data"]["next_action"] == "COMPLETED"
    assert approver.get(endpoint).get_json()["data"]["tasks"] == []
    history = client.get("/api/v1/mobile/regularizations", headers=headers).get_json()["data"]["items"]
    assert history[0]["status"] == "APPROVED"
    conn = h._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM attendance_events WHERE event_source='correction'").fetchone()[0] == 1
    finally:
        conn.close()


def test_mobile_error_in_and_correct_in_prerequisite_contracts(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])

    # 1. Correct-In (update_checkin) must fail if employee has not checked in yet
    res = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="update_checkin",
        date=f["today"], time="08:00", reason="Mau koreksi tapi belum check-in"
    ))
    assert res.status_code == 422
    assert "Belum ada catatan check-in" in res.get_json()["message"]

    # 2. Insert check-in punch (e.g. employee check-in alakadarnya jam 10:00)
    conn = h._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance_events (
                idempotency_key, tenant_id, employee_id, employee_user_id, employee_email,
                site_id, event_type, event_source, work_date, event_time, raw_payload_json, created_at
            ) VALUES (?, 9501, 9901, 9801, ?, ?, 'checkin', 'mobile', ?, ?, '{}', ?)
            """,
            (str(uuid4()), f["email"], f["site_id"], f["today"], f"{f['today']}T10:00:00Z", h._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    # 3. Error-In (missing_checkin) must now fail because check-in is already recorded
    res_err = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="missing_checkin",
        date=f["today"], time="08:00", reason="Mau error-in tapi sudah ada check-in"
    ))
    assert res_err.status_code == 422
    assert "Check-in sudah tercatat" in res_err.get_json()["message"]

    # 4. Correct-In (update_checkin) now succeeds because employee already checked in
    res_corr = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="update_checkin",
        date=f["today"], time="08:00", reason="Koreksi jam masuk yang sebenarnya"
    ))
    assert res_corr.status_code == 201


def test_mobile_error_out_and_correct_out_prerequisite_contracts(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])

    # 1. Correct-Out (update_checkout) must fail if employee has not checked out yet
    res = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="update_checkout",
        date=f["today"], time="17:00", reason="Mau koreksi tapi belum check-out"
    ))
    assert res.status_code == 422
    assert "Belum ada catatan check-out" in res.get_json()["message"]

    # 2. Insert check-out punch (e.g. employee check-out jam 18:00)
    conn = h._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance_events (
                idempotency_key, tenant_id, employee_id, employee_user_id, employee_email,
                site_id, event_type, event_source, work_date, event_time, raw_payload_json, created_at
            ) VALUES (?, 9501, 9901, 9801, ?, ?, 'checkout', 'mobile', ?, ?, '{}', ?)
            """,
            (str(uuid4()), f["email"], f["site_id"], f["today"], f"{f['today']}T18:00:00Z", h._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    # 3. Error-Out (missing_checkout) must now fail because check-out is already recorded
    res_err = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="missing_checkout",
        date=f["today"], time="17:00", reason="Mau error-out tapi sudah ada check-out"
    ))
    assert res_err.status_code == 422
    assert "Check-out sudah tercatat" in res_err.get_json()["message"]

    # 4. Correct-Out (update_checkout) now succeeds because employee already checked out
    res_corr = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="update_checkout",
        date=f["today"], time="17:00", reason="Koreksi jam pulang yang sebenarnya"
    ))
    assert res_corr.status_code == 201


def test_superadmin_can_view_and_approve_mobile_regularizations(mobile_attendance_fixture, monkeypatch):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])

    # Mobile employee submits Error-In
    res = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="missing_checkin",
        date=f["today"], time="08:00", reason="Device error saat masuk"
    ))
    assert res.status_code == 201
    req_id = res.get_json()["data"]["id"]

    # Superadmin logs in to web dashboard
    admin = _actor()
    conn = h._db_connect()
    try:
        conn.execute("INSERT OR IGNORE INTO users(id,email,name,role,password_hash,is_active,tenant_id,tier,created_at) "
                     "VALUES (?,?,?,?,?,1,?,'enterprise',?)",
                     (admin.id, admin.email, admin.name, admin.role, "fixture-only", admin.tenant_id, h._now_ts()))
        conn.commit()
    finally:
        conn.close()

    superadmin_client = f["app"].test_client()
    monkeypatch.setattr(h, "_current_user", lambda: admin)
    with superadmin_client.session_transaction() as session:
        session["user"] = dict(id=admin.id, role=admin.role, email=admin.email)
        session["csrf_token"] = "uat-csrf"

    # Superadmin fetches pending attendance approvals
    pending_res = superadmin_client.get("/api/attendance/pending?status=pending")
    assert pending_res.status_code == 200
    pending_items = pending_res.get_json()["data"]
    matched = [item for item in pending_items if item["id"] == req_id and item["request_kind"] == "correction"]
    assert len(matched) == 1
    assert matched[0]["action"] == "Error-In"
    assert matched[0]["status"] == "PENDING"

    # Superadmin approves the request via POST /api/attendance/approve
    approve_res = superadmin_client.post(
        "/api/attendance/approve",
        headers={"X-CSRF-Token": "uat-csrf"},
        json={"id": req_id, "request_kind": "correction", "note": "Disetujui superadmin"},
    )
    assert approve_res.status_code == 200
    assert approve_res.get_json()["ok"] is True

    # Attendance event is materialized
    conn = h._db_connect()
    try:
        event = conn.execute("SELECT * FROM attendance_events WHERE event_source='correction' AND work_date=?", (f["today"],)).fetchone()
        assert event is not None
        assert event["event_type"] == "checkin"
    finally:
        conn.close()

    # Mobile history reflects APPROVED
    history = client.get("/api/v1/mobile/regularizations", headers=headers).get_json()["data"]["items"]
    assert history[0]["status"] == "APPROVED"


def test_superadmin_can_reject_mobile_regularizations(mobile_attendance_fixture, monkeypatch):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])

    # Mobile employee submits Error-Out
    res = client.post("/api/v1/mobile/regularizations", headers=headers, json=dict(
        client_event_id=str(uuid4()), regularization_type="missing_checkout",
        date=f["today"], time="17:00", reason="Lupa checkout"
    ))
    assert res.status_code == 201
    req_id = res.get_json()["data"]["id"]

    admin = _actor()
    conn = h._db_connect()
    try:
        conn.execute("INSERT OR IGNORE INTO users(id,email,name,role,password_hash,is_active,tenant_id,tier,created_at) "
                     "VALUES (?,?,?,?,?,1,?,'enterprise',?)",
                     (admin.id, admin.email, admin.name, admin.role, "fixture-only", admin.tenant_id, h._now_ts()))
        conn.commit()
    finally:
        conn.close()

    superadmin_client = f["app"].test_client()
    monkeypatch.setattr(h, "_current_user", lambda: admin)
    with superadmin_client.session_transaction() as session:
        session["user"] = dict(id=admin.id, role=admin.role, email=admin.email)
        session["csrf_token"] = "uat-csrf"

    # Superadmin rejects the request via POST /api/attendance/reject
    reject_res = superadmin_client.post(
        "/api/attendance/reject",
        headers={"X-CSRF-Token": "uat-csrf"},
        json={"id": req_id, "request_kind": "correction", "note": "Tidak dapat diverifikasi"},
    )
    assert reject_res.status_code == 200
    assert reject_res.get_json()["ok"] is True

    # No attendance event was created
    conn = h._db_connect()
    try:
        event = conn.execute("SELECT * FROM attendance_events WHERE event_source='correction' AND work_date=?", (f["today"],)).fetchone()
        assert event is None
    finally:
        conn.close()

    # Mobile history reflects REJECTED
    history = client.get("/api/v1/mobile/regularizations", headers=headers).get_json()["data"]["items"]
    assert history[0]["status"] == "REJECTED"

