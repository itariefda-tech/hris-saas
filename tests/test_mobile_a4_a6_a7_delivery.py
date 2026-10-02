"""Focused disposable integration checks for the new delivery and ESS slice."""
import json
import uuid
from datetime import datetime, timezone

import app as h
from services.mobile_api import MobileIdempotencyService, request_digest
from test_mobile_api_attendance import mobile_attendance_fixture, _login_mobile


def test_qr_validation_and_lost_receipt_recovery(mobile_attendance_fixture, monkeypatch):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    monkeypatch.setattr(h, "_qr_secret_for_client", lambda *args: "synthetic-qr-key")
    def submit(qr, event=None):
        return client.post("/api/v1/mobile/attendance/checkin", headers=headers,
            json={"client_event_id": event or str(uuid.uuid4()), "method": "qr", "qr_data": qr})
    for raw in ("", "garbage", h._build_qr_payload(9601, action="checkout", site_id=9701),
                h._build_qr_payload(9601, action="checkin", site_id=9702)):
        response = submit(raw)
        assert response.status_code == 422, response.get_json()
        assert response.get_json()["code"] == "QR_INVALID"
    valid = h._build_qr_payload(9601, action="checkin", site_id=9701)
    event = str(uuid.uuid4())
    accepted = submit(valid, event)
    assert accepted.status_code == 201, accepted.get_json()
    conn = h._db_connect()
    try:
        conn.execute("UPDATE mobile_idempotency_records SET status='processing',response_json=NULL,response_status=NULL WHERE client_event_id=?", (event,))
        conn.commit()
    finally:
        conn.close()
    recovered = submit(valid, event)
    assert recovered.status_code == 200
    assert recovered.get_json()["data"]["status"] == "accepted"
    assert recovered.get_json()["data"]["client_event_id"] == event
    assert submit(valid + "tampered", event).status_code == 409


def test_queue_processing_and_capture_bounds(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    payload = {"client_event_id": str(uuid.uuid4()), "method": "gps", "lat": f["site_lat"], "lon": f["site_lng"],
        "delivery_version": 1, "device_timestamp": datetime.now(timezone.utc).isoformat(), "site_id": f["site_id"], "business_date": f["today"]}
    conn = h._db_connect()
    try:
        MobileIdempotencyService(conn).reserve(tenant_id=9501, user_id=9801, operation_type="attendance.checkin",
            client_event_id=payload["client_event_id"], digest=request_digest(payload))
        conn.commit()
    finally:
        conn.close()
    pending = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=headers)
    assert pending.status_code == 409
    assert pending.get_json()["ok"] is False and pending.get_json()["retryable"] is True
    payload["client_event_id"] = str(uuid.uuid4())
    payload["business_date"] = "2020-01-01"
    expired = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=headers)
    assert expired.status_code == 422
    assert expired.get_json()["code"] == "CAPTURE_EXPIRED"
    replay = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=headers)
    assert replay.get_json()["ok"] is False


def test_mobile_leave_preserves_capability_disabled_contract(mobile_attendance_fixture, monkeypatch):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "1")
    conn = h._db_connect()
    try:
        setting_id = conn.execute(
            """
            INSERT INTO employee_capability_settings
                (tenant_id, scope_type, effective_from, status, revision, created_at)
            VALUES (9501, 'TENANT', '2025-01-01', 'active', 1, ?)
            """,
            (h._now_ts(),),
        ).lastrowid
        conn.execute(
            "INSERT INTO employee_capability_values (setting_id, capability_key, enabled, updated_at) VALUES (?, 'leave.permission', 0, ?)",
            (setting_id, h._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    payload = {
        "client_event_id": str(uuid.uuid4()),
        "permission_type": "permission",
        "date_from": f["today"],
        "date_to": f["today"],
        "reason": "Capability contract test",
    }
    blocked = client.post("/api/v1/mobile/leave/requests", json=payload, headers=headers)
    assert blocked.status_code == 403
    assert blocked.get_json()["code"] == "CAPABILITY_DISABLED"
    assert blocked.get_json()["data"]["capability_key"] == "leave.permission"
    replay = client.post("/api/v1/mobile/leave/requests", json=payload, headers=headers)
    assert replay.status_code == 403
    assert replay.get_json()["code"] == "CAPABILITY_DISABLED"


def test_mobile_bootstrap_exposes_leave_request_parent_as_disabled(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    conn = h._db_connect()
    try:
        setting_id = conn.execute(
            """
            INSERT INTO employee_capability_settings
                (tenant_id, scope_type, effective_from, status, revision, created_at)
            VALUES (9501, 'TENANT', '2025-01-01', 'active', 1, ?)
            """,
            (h._now_ts(),),
        ).lastrowid
        conn.execute(
            "INSERT INTO employee_capability_values (setting_id, capability_key, enabled, updated_at) VALUES (?, 'leave.request', 0, ?)",
            (setting_id, h._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    bootstrap = client.get("/api/v1/mobile/bootstrap", headers=headers)
    assert bootstrap.status_code == 200
    leave = bootstrap.get_json()["data"]["authorization"]["capabilities"]["leave"]
    assert leave["enabled"] is False
    assert leave["reason"] == "disabled_by_tenant"


def test_mobile_attendance_capability_rejects_checkin_and_replays_code(mobile_attendance_fixture, monkeypatch):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "1")
    conn = h._db_connect()
    try:
        setting_id = conn.execute(
            """
            INSERT INTO employee_capability_settings
                (tenant_id, scope_type, effective_from, status, revision, created_at)
            VALUES (9501, 'TENANT', '2025-01-01', 'active', 1, ?)
            """,
            (h._now_ts(),),
        ).lastrowid
        conn.execute(
            "INSERT INTO employee_capability_values (setting_id, capability_key, enabled, updated_at) VALUES (?, 'attendance.gps', 0, ?)",
            (setting_id, h._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    payload = {
        "client_event_id": str(uuid.uuid4()),
        "method": "gps",
        "lat": f["site_lat"],
        "lon": f["site_lng"],
    }
    blocked = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=headers)
    assert blocked.status_code == 403
    assert blocked.get_json()["code"] == "CAPABILITY_DISABLED"
    replay = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=headers)
    assert replay.status_code == 403
    assert replay.get_json()["code"] == "CAPABILITY_DISABLED"


def test_mobile_checkout_closes_open_attendance_after_capability_disabled(mobile_attendance_fixture, monkeypatch):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    monkeypatch.delenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", raising=False)
    checkin = client.post(
        "/api/v1/mobile/attendance/checkin",
        json={
            "client_event_id": str(uuid.uuid4()),
            "method": "gps",
            "lat": f["site_lat"],
            "lon": f["site_lng"],
        },
        headers=headers,
    )
    assert checkin.status_code == 201, checkin.get_json()
    conn = h._db_connect()
    try:
        setting_id = conn.execute(
            """
            INSERT INTO employee_capability_settings
                (tenant_id, scope_type, effective_from, status, revision, created_at)
            VALUES (9501, 'TENANT', '2025-01-01', 'active', 1, ?)
            """,
            (h._now_ts(),),
        ).lastrowid
        conn.execute(
            "INSERT INTO employee_capability_values (setting_id, capability_key, enabled, updated_at) VALUES (?, 'attendance', 0, ?)",
            (setting_id, h._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()
    monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "1")
    checkout = client.post(
        "/api/v1/mobile/attendance/checkout",
        json={
            "client_event_id": str(uuid.uuid4()),
            "method": "gps",
            "lat": f["site_lat"],
            "lon": f["site_lng"],
        },
        headers=headers,
    )
    assert checkout.status_code == 200, checkout.get_json()
    assert checkout.get_json()["data"]["action"] == "checkout"


def test_employee_requests_receipts_and_private_feed(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])
    for endpoint in ("/leave/requests", "/regularizations", "/notifications", "/schedule", "/attendance/summary", "/attendance/daily"):
        assert client.get("/api/v1/mobile" + endpoint, headers=headers).status_code == 200
        assert client.get("/api/v1/mobile" + endpoint).status_code >= 400
    daily_res = client.get(f"/api/v1/mobile/attendance/daily?date={f['today']}", headers=headers)
    assert daily_res.status_code == 200
    daily_data = daily_res.get_json()["data"]
    assert daily_data["date"] == f["today"]
    assert "status" in daily_data
    leave = {"client_event_id": str(uuid.uuid4()), "permission_type": "izin", "date_from": f["today"], "date_to": f["today"], "reason": "Synthetic request"}
    response = client.post("/api/v1/mobile/leave/requests", json=leave, headers=headers)
    assert response.status_code == 201, response.get_json()
    replay = client.post("/api/v1/mobile/leave/requests", json=leave, headers=headers)
    assert replay.get_json()["data"]["id"] == response.get_json()["data"]["id"]
    conflict = client.post("/api/v1/mobile/leave/requests", json={**leave, "reason": "different"}, headers=headers)
    assert conflict.status_code == 409
    history = client.get("/api/v1/mobile/leave/requests", headers=headers).get_json()["data"]["items"]
    assert len(history) == 1 and history[0]["status"] == "pending"
    assert "employee_email" not in history[0] and "attachment_path" not in history[0]
    correction = {"client_event_id": str(uuid.uuid4()), "regularization_type": "missing_checkin", "date": f["today"], "time": "08:00", "reason": "Synthetic correction"}
    response = client.post("/api/v1/mobile/regularizations", json=correction, headers=headers)
    assert response.status_code == 201, response.get_json()
    assert client.post("/api/v1/mobile/regularizations", json=correction, headers=headers).get_json()["data"]["id"] == response.get_json()["data"]["id"]
    conn = h._db_connect()
    try:
        conn.execute("INSERT INTO notifications(user_id,title,message,created_at) VALUES (9801,'Private title','<script>private</script>','2026-09-15')")
        own = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.execute("INSERT INTO notifications(user_id,title,message,created_at) VALUES (999999,'Foreign','Foreign','2026-09-15')")
        foreign = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.commit()
    finally:
        conn.close()
    items = client.get("/api/v1/mobile/notifications", headers=headers).get_json()["data"]["items"]
    assert any(row["id"] == own for row in items)
    assert all(row["id"] != foreign for row in items)
    assert "<script>" not in json.dumps(items)
    own_item = next(row for row in items if row["id"] == own)
    assert own_item["title"] == "Private title"
    assert own_item["message"] == "private"
    for _ in range(2):
        assert client.post(f"/api/v1/mobile/notifications/{own}/ack", json={}, headers=headers).status_code == 200
    assert client.post(f"/api/v1/mobile/notifications/{foreign}/ack", json={}, headers=headers).status_code == 404
    assert client.post("/api/v1/mobile/notifications/ack-all", json={}, headers=headers).status_code == 200

    # Announcements check
    conn = h._db_connect()
    try:
        conn.execute("INSERT INTO announcements(title, message, target_type, target_id, created_by, created_at) "
                     "VALUES ('Pengumuman Penting', '<b>Jaga kebersihan</b>', 'global', '', 'admin@example.com', '2026-09-18')")
        ann_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]
        conn.commit()
    finally:
        conn.close()

    ann_res = client.get("/api/v1/mobile/announcements", headers=headers)
    assert ann_res.status_code == 200
    ann_items = ann_res.get_json()["data"]["items"]
    assert any(a["id"] == ann_id for a in ann_items)
    target_ann = next(a for a in ann_items if a["id"] == ann_id)
    assert target_ann["title"] == "Pengumuman Penting"
    assert target_ann["message"] == "Jaga kebersihan"
    assert not target_ann["is_read"]
    assert client.post(f"/api/v1/mobile/announcements/{ann_id}/ack", json={}, headers=headers).status_code == 200
    ann_res_after = client.get("/api/v1/mobile/announcements", headers=headers)
    target_ann_after = next(a for a in ann_res_after.get_json()["data"]["items"] if a["id"] == ann_id)
    assert target_ann_after["is_read"]


def test_mobile_employee_document_upload_and_replacement(mobile_attendance_fixture):
    import io
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])

    # 1. Upload initial KTP from mobile
    upload1 = client.post(
        "/api/v1/mobile/documents/upload",
        headers=headers,
        data={
            "document_type": "ktp",
            "document_name": "KTP Karyawan",
            "document_number": "3171012345678901",
            "notes": "Upload pertama via Android",
            "file": (io.BytesIO(b"%PDF-1.4 mobile-ktp-1"), "ktp_mobile_1.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert upload1.status_code == 201, upload1.get_data(as_text=True)
    doc1_data = upload1.get_json()["data"]
    assert doc1_data["document_type"] == "ktp"
    assert doc1_data["verification_status"] == "pending"

    # 2. Check mobile documents list
    docs_res = client.get("/api/v1/mobile/documents", headers=headers)
    assert docs_res.status_code == 200
    docs = docs_res.get_json()["data"]["items"]
    assert len(docs) == 1
    assert docs[0]["document_type"] == "ktp"
    assert docs[0]["is_from_mobile"] is True
    assert docs[0]["verification_status"] == "pending"

    # 3. Check personal archive summary
    archive_res = client.get("/api/v1/mobile/dashboard-v2/personal", headers=headers)
    assert archive_res.status_code == 200
    archive_data = archive_res.get_json()["data"]["archive"]
    assert archive_data["pending"] >= 1
    ktp_item = next((item for item in archive_data["items"] if "ktp" in item["key"]), None)
    assert ktp_item is not None
    assert ktp_item["status"] == "pending"

    # 4. Upload replacement KTP from mobile (should supersede the old one)
    upload2 = client.post(
        "/api/v1/mobile/documents/upload",
        headers=headers,
        data={
            "document_type": "ktp",
            "document_name": "KTP Karyawan Baru",
            "document_number": "3171012345678999",
            "notes": "Pembaruan KTP via Android",
            "file": (io.BytesIO(b"%PDF-1.4 mobile-ktp-2"), "ktp_mobile_2.pdf"),
        },
        content_type="multipart/form-data",
    )
    assert upload2.status_code == 201
    doc2_id = upload2.get_json()["data"]["id"]
    assert doc2_id != doc1_data["id"]

    # 5. Only the new document is active
    docs_after = client.get("/api/v1/mobile/documents", headers=headers).get_json()["data"]["items"]
    assert len(docs_after) == 1
    assert docs_after[0]["id"] == doc2_id
    assert docs_after[0]["document_number"] == "3171012345678999"


def test_bulk_regularization_capability_and_submission(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])

    # 1. Bootstrap: default disabled
    bootstrap = client.get("/api/v1/mobile/bootstrap", headers=headers).get_json()["data"]
    assert bootstrap["authorization"]["capabilities"]["bulk_regularization"]["enabled"] is False

    # 2. Submit while disabled -> 403 CAPABILITY_DISABLED
    bulk_payload = {
        "client_event_id": str(uuid.uuid4()),
        "date_from": f["today"],
        "date_to": f["today"],
        "reason": "Pengajuan bulk direksi",
        "rows": [
            {"date": f["today"], "checkin": "08:00", "checkout": "17:00"}
        ],
    }
    blocked = client.post("/api/v1/mobile/regularizations/bulk", json=bulk_payload, headers=headers)
    assert blocked.status_code == 403
    assert blocked.get_json()["code"] == "CAPABILITY_DISABLED"

    # 3. Enable capability via capability settings
    conn = h._db_connect()
    try:
        user_row = conn.execute("SELECT id, tenant_id FROM users WHERE email=?", (f["email"],)).fetchone()
        emp_row = conn.execute("SELECT id FROM employees WHERE email=?", (f["email"],)).fetchone()
        h._write_employee_capability_setting_with_conn(
            conn,
            tenant_id=user_row["tenant_id"],
            scope_type="EMPLOYEE",
            client_id=None,
            site_id=None,
            position_id=None,
            employee_id=emp_row["id"],
            effective_from=f["today"],
            effective_to=None,
            status="active",
            capabilities={"attendance.bulk_regularization": True},
            actor=h.User(user_row["id"], f["email"], "hr_superadmin", user_row["tenant_id"]),
        )
        conn.commit()
    finally:
        conn.close()

    # 4. Bootstrap: now enabled
    bootstrap2 = client.get("/api/v1/mobile/bootstrap", headers=headers).get_json()["data"]
    assert bootstrap2["authorization"]["capabilities"]["bulk_regularization"]["enabled"] is True

    # 5. Submit bulk regularization -> 201 Created
    response = client.post("/api/v1/mobile/regularizations/bulk", json=bulk_payload, headers=headers)
    assert response.status_code == 201, response.get_json()
    resp_data = response.get_json()["data"]
    assert resp_data["days_count"] == 1
    assert len(resp_data["request_ids"]) == 1

    # 6. Idempotent replay
    replay = client.post("/api/v1/mobile/regularizations/bulk", json=bulk_payload, headers=headers)
    assert replay.status_code == 201
    assert replay.get_json()["data"]["request_ids"] == resp_data["request_ids"]


def test_mobile_leave_capabilities_and_attendance_summary_days(mobile_attendance_fixture):
    f = mobile_attendance_fixture
    client = f["app"].test_client()
    headers = _login_mobile(client, f["email"], f["password"])

    # 1. Check bootstrap capabilities contains leave types
    bootstrap = client.get("/api/v1/mobile/bootstrap", headers=headers).get_json()["data"]
    caps = bootstrap["authorization"]["capabilities"]
    assert "leave.special" in caps
    assert "leave.annual" in caps
    assert "leave_special" in caps

    # 2. Check attendance summary returns days list
    summary_resp = client.get("/api/v1/mobile/attendance/summary", headers=headers)
    assert summary_resp.status_code == 200
    summary_data = summary_resp.get_json()["data"]
    assert "days" in summary_data
    assert isinstance(summary_data["days"], list)


