from __future__ import annotations

import base64
import io
import sqlite3
import uuid
from datetime import datetime, timedelta

from PIL import Image

import app as presensi
from tests.test_mobile_api_attendance import _login_mobile, mobile_attendance_fixture  # noqa: F401


def _sample_selfie_base64() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color=(30, 90, 200)).save(buf, format="JPEG")
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def _set_guard_tour_cap(enabled: bool):
    presensi._write_employee_capability_setting(
        tenant_id=9501,
        scope_type="TENANT",
        client_id=None,
        site_id=None,
        position_id=None,
        employee_id=None,
        effective_from="2025-01-01",
        effective_to=None,
        status="ACTIVE",
        capabilities={"patrol.guard_tour": enabled},
        actor=presensi.User(id=1, email="admin@test.local", role="hr_superadmin", tenant_id=9501),
    )


def _seed_guard_tour_world(
    mobile_attendance_fixture,
    monkeypatch,
    *,
    scan_mode: str = "nfc",
    require_gps: int = 1,
    min_interval: int = 45,
    guard_tour_enabled: bool = True,
    checkin_date: str | None = None,
    overnight: bool = False,
):
    monkeypatch.setattr(presensi, "_employee_vertical_addon_enabled", lambda *_a, **_k: True)
    monkeypatch.setattr(
        presensi,
        "_tenant_product_access_context",
        lambda *_a, **_k: {"effective_addons": [presensi.ADDON_PATROL, presensi.ADDON_PATROL_OPS]},
    )

    _set_guard_tour_cap(guard_tour_enabled)

    target_date = checkin_date or mobile_attendance_fixture["today"]
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        cur = conn.execute(
            """
            INSERT INTO patrol_routes (
                client_id, site_id, name, description, scan_mode, strict_mode,
                require_selfie, require_gps, min_scan_interval_seconds, is_active, created_at
            ) VALUES (9601, ?, 'Rute P1 Mobile', 'Rute test Android Kotlin', ?, 1, 1, ?, ?, 1, '2026-01-01 00:00:00')
            """,
            (mobile_attendance_fixture["site_id"], scan_mode, require_gps, min_interval),
        )
        route_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO patrol_checkpoints (
                route_id, site_id, sequence_no, name, qr_code, nfc_tag,
                latitude, longitude, radius_meters, is_active, created_at
            ) VALUES
                (?, ?, 1, 'Pos Lobby', 'QR-P1-01', 'NFC-P1-01', -6.175392, 106.827153, 80, 1, '2026-01-01 00:00:00'),
                (?, ?, 2, 'Pos Parkir', 'QR-P1-02', 'NFC-P1-02', -6.175410, 106.827180, 80, 1, '2026-01-01 00:00:00')
            """,
            (route_id, mobile_attendance_fixture["site_id"], route_id, mobile_attendance_fixture["site_id"]),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, employee_name, employee_email,
                date, time, action, method, source, assignment_id,
                scheduled_shift_id, scheduled_shift_name, scheduled_start, scheduled_end,
                scheduled_is_overnight, created_at
            ) VALUES (
                9901, 9601, 'Field Officer', ?,
                ?, ?, 'checkin', 'gps', 'mobile_app', 99991,
                9881, ?, ?, ?, ?, ?
            )
            """,
            (
                mobile_attendance_fixture["email"],
                target_date,
                f"{target_date} 22:00:00" if overnight else f"{target_date} 08:00:00",
                "Night Shift" if overnight else "Day Shift",
                "22:00" if overnight else "08:00",
                "06:00" if overnight else "17:00",
                1 if overnight else 0,
                f"{target_date} 22:00:00" if overnight else f"{target_date} 08:00:00",
            ),
        )
        conn.commit()
        return route_id
    finally:
        conn.close()


def test_mobile_guard_tour_status_start_scan_nfc_gps_selfie_and_idempotency(
    mobile_attendance_fixture, monkeypatch
):
    client = mobile_attendance_fixture["app"].test_client()
    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    route_id = _seed_guard_tour_world(mobile_attendance_fixture, monkeypatch, guard_tour_enabled=False)

    # Disabled capability fails closed on mobile endpoint
    denied = client.get("/api/v1/mobile/patrol/status", headers=headers)
    assert denied.status_code == 409
    assert denied.get_json()["code"] == "CAPABILITY_DISABLED"

    # Turn ON capability -> status returns manifest + coordinates + business_date
    _set_guard_tour_cap(True)

    status_resp = client.get(f"/api/v1/mobile/patrol/status?route_id={route_id}", headers=headers)
    assert status_resp.status_code == 200
    status_data = status_resp.get_json()["data"]
    assert status_data["allowed"]["can_start"] is True
    assert status_data["routes"][0]["checkpoints"][0]["nfc_tag"] == "NFC-P1-01"
    assert status_data["routes"][0]["checkpoints"][0]["latitude"] == -6.175392

    start_event_id = str(uuid.uuid4())
    start_first = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": start_event_id, "route_id": route_id},
        headers=headers,
    )
    assert start_first.status_code == 200
    tour_id = start_first.get_json()["data"]["tour"]["id"]

    # Replay start with same client_event_id returns exact cached receipt
    start_replay = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": start_event_id, "route_id": route_id},
        headers=headers,
    )
    assert start_replay.status_code == 200
    assert start_replay.get_json()["data"]["tour"]["id"] == tour_id

    scan_event_id = str(uuid.uuid4())
    scan_payload = {
        "client_event_id": scan_event_id,
        "tour_id": tour_id,
        "method": "nfc",
        "tag_uid": "NFC-P1-01",
        "lat": -6.175392,
        "lon": 106.827153,
        "accuracy": 8.5,
        "note": "Pos lobby aman via Android",
        "area_checks": ["Aman: Check", "Lampu: On"],
        "selfie_base64": _sample_selfie_base64(),
    }
    scan_first = client.post("/api/v1/mobile/patrol/scan", json=scan_payload, headers=headers)
    assert scan_first.status_code == 200
    scan_data = scan_first.get_json()["data"]
    assert scan_data["progress"]["completed"] == 1
    assert scan_data["checkpoints"][0]["note"] == "Pos lobby aman via Android"
    assert scan_data["checkpoints"][0]["checklist"] == ["Aman: Check", "Lampu: On"]

    # Replay returns accepted cached receipt; conflict with different payload returns 409
    scan_replay = client.post("/api/v1/mobile/patrol/scan", json=scan_payload, headers=headers)
    assert scan_replay.status_code == 200
    conflict = client.post(
        "/api/v1/mobile/patrol/scan",
        json={**scan_payload, "tag_uid": "NFC-P1-02"},
        headers=headers,
    )
    assert conflict.status_code == 409
    assert conflict.get_json()["code"] == "IDEMPOTENCY_CONFLICT"


def test_mobile_guard_tour_offline_batch_sync_uses_device_timestamp(
    mobile_attendance_fixture, monkeypatch
):
    client = mobile_attendance_fixture["app"].test_client()
    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])
    route_id = _seed_guard_tour_world(mobile_attendance_fixture, monkeypatch, min_interval=45)

    local_now = presensi._attendance_local_now("Asia/Jakarta").replace(tzinfo=None)
    t_start = (local_now - timedelta(minutes=12)).strftime("%Y-%m-%d %H:%M:%S")
    t_cp1 = (local_now - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
    t_cp2 = (local_now - timedelta(minutes=8)).strftime("%Y-%m-%d %H:%M:%S")

    # Tampered future timestamp (> +5m skew) rejected with 422
    future_ts = (local_now + timedelta(minutes=25)).strftime("%Y-%m-%d %H:%M:%S")
    bad_start = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id, "started_at": future_ts},
        headers=headers,
    )
    assert bad_start.status_code == 422
    assert bad_start.get_json()["code"] == "INVALID_DEVICE_TIME"

    # Offline batch: start + CP2 sent before CP1 in payload (server sorts chronologically by device_timestamp!)
    # Both arrive at server <1s apart, yet interval_seconds is 120s (>= 45s) -> completes cleanly!
    sync_resp = client.post(
        "/api/v1/mobile/patrol/sync",
        json={
            "client_event_id": str(uuid.uuid4()),
            "start": {
                "client_event_id": str(uuid.uuid4()),
                "route_id": route_id,
                "started_at": t_start,
            },
            "scans": [
                {
                    "client_event_id": str(uuid.uuid4()),
                    "method": "nfc",
                    "scan_data": "NFC-P1-02",
                    "lat": -6.175410,
                    "lon": 106.827180,
                    "device_timestamp": t_cp2,
                    "selfie_base64": _sample_selfie_base64(),
                    "note": "Offline scan #2",
                },
                {
                    "client_event_id": str(uuid.uuid4()),
                    "method": "nfc",
                    "scan_data": "NFC-P1-01",
                    "lat": -6.175392,
                    "lon": 106.827153,
                    "device_timestamp": t_cp1,
                    "selfie_base64": _sample_selfie_base64(),
                    "note": "Offline scan #1",
                },
            ],
        },
        headers=headers,
    )
    assert sync_resp.status_code == 200
    sync_data = sync_resp.get_json()["data"]
    assert sync_data["synced_count"] == 2
    assert sync_data["failed_count"] == 0
    assert sync_data["patrol"]["tour"]["status"] == presensi.PATROL_STATUS_COMPLETED
    assert sync_data["patrol"]["progress"]["completed"] == 2


def test_mobile_guard_tour_rejects_mock_location_on_gps_route(
    mobile_attendance_fixture, monkeypatch
):
    client = mobile_attendance_fixture["app"].test_client()
    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])
    route_id = _seed_guard_tour_world(mobile_attendance_fixture, monkeypatch, require_gps=1, min_interval=0)

    start_resp = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert start_resp.status_code == 200
    tour_id = start_resp.get_json()["data"]["tour"]["id"]

    mock_scan_id = str(uuid.uuid4())
    rejected = client.post(
        "/api/v1/mobile/patrol/scan",
        json={
            "client_event_id": mock_scan_id,
            "tour_id": tour_id,
            "method": "nfc",
            "scan_data": "NFC-P1-01",
            "lat": -6.175392,
            "lon": 106.827153,
            "selfie_base64": _sample_selfie_base64(),
            "mock_location": True,
        },
        headers=headers,
    )
    assert rejected.status_code == 400
    assert rejected.get_json()["code"] == "GPS_MOCK_DETECTED"

    conn = sqlite3.connect(presensi.DB_PATH)
    try:
        row = conn.execute(
            "SELECT validation_status, is_mock_location FROM patrol_scans WHERE tour_id = ? AND client_request_id = ?",
            (tour_id, mock_scan_id),
        ).fetchone()
        assert row == ("gps_mock_detected", 1)
    finally:
        conn.close()


def test_guard_tour_overnight_shift_cross_midnight_continuity(
    mobile_attendance_fixture, monkeypatch
):
    today_dt = datetime.strptime(mobile_attendance_fixture["today"], "%Y-%m-%d").date()
    yesterday = (today_dt - timedelta(days=1)).isoformat()

    # Guard checked in yesterday 22:00 on an overnight shift (22:00 -> 06:00)
    monkeypatch.setattr(presensi, "_attendance_open_business_date", lambda *_a, **_k: (yesterday, {"is_overnight": True, "shift_id": 9881, "scheduled_start": "22:00", "scheduled_end": "06:00"}))
    route_id = _seed_guard_tour_world(
        mobile_attendance_fixture,
        monkeypatch,
        min_interval=0,
        checkin_date=yesterday,
        overnight=True,
    )

    client = mobile_attendance_fixture["app"].test_client()
    headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    status = client.get("/api/v1/mobile/patrol/status", headers=headers).get_json()["data"]
    assert status["business_date"] == yesterday
    assert status["checkin_exists"] is True
    assert status["allowed"]["can_start"] is True

    started = client.post(
        "/api/v1/mobile/patrol/start",
        json={"client_event_id": str(uuid.uuid4()), "route_id": route_id},
        headers=headers,
    )
    assert started.status_code == 200
    tour_id = started.get_json()["data"]["tour"]["id"]

    # Web endpoint also preserves overnight continuity seamlessly
    with client.session_transaction() as sess:
        sess["csrf_token"] = "csrf-night-test"
        sess["user"] = {
            "id": 9801,
            "email": mobile_attendance_fixture["email"],
            "role": "employee",
            "name": "Field Officer",
            "tier": "pro",
            "tenant_id": 9501,
        }
    web_status = client.get("/api/patrol/status").get_json()["data"]
    assert web_status["business_date"] == yesterday
    assert web_status["tour"]["id"] == tour_id
