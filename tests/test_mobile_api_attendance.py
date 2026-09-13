from __future__ import annotations

import json
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.mobile_api import ensure_mobile_api_schema


@pytest.fixture()
def mobile_attendance_fixture(tmp_path, monkeypatch):
    db_path = tmp_path / "mobile-attendance.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "mobile-attendance-test-secret")
    monkeypatch.setenv("DISABLE_PLATFORM_OWNER_SEED", "1")
    monkeypatch.setenv("MOBILE_API_ENABLED", "1")
    monkeypatch.setenv("MOBILE_MIN_SUPPORTED_VERSION", "1.0.0")
    monkeypatch.setenv("MOBILE_RECOMMENDED_VERSION", "1.2.0")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    today = presensi._attendance_local_now().strftime("%Y-%m-%d")
    now = "2026-08-31T00:00:00Z"
    tenant_id = 9501
    client_id = 9601
    site_id = 9701
    user_id = 9801
    employee_id = 9901
    email = "mobile-field@test.local"
    password = "Mobile-Attendance-123!"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO tenants (id,name,legal_name,slug,company_code,status,created_at,updated_at)
            VALUES (?,?,?,?,?,'active',?,?)
            """,
            (tenant_id, "Mobile Field Ops", "Mobile Field Ops", "mobfield", "MBF", now, now),
        )
        conn.execute(
            """
            INSERT INTO clients (
                id,name,legal_name,status,address,office_email,office_phone,
                pic_name,pic_title,pic_phone,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,'ACTIVE','Jakarta','pic@mobfield.local','0800000000','PIC','Field','0800000000',?,?,?)
            """,
            (client_id, "Client Field", "Client Field", tenant_id, now, now),
        )
        # Site with geofence at Jakarta Monas (-6.175392, 106.827153), radius 500m
        conn.execute(
            """
            INSERT INTO sites (
                id,client_id,name,address,timezone,latitude,longitude,radius_meters,is_active,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,'Monas Jakarta','Asia/Jakarta',-6.175392,106.827153,500,1,?,?,?)
            """,
            (site_id, client_id, "Site Monas", tenant_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO users (
                id,email,name,role,password_hash,is_active,created_at,updated_at,
                must_change_password,tier,theme_preference,tenant_id
            ) VALUES (?,?,?,'employee',?,1,?,?,0,'pro','light',?)
            """,
            (user_id, email, "Field Officer", presensi._generate_password_hash(password), now, now, tenant_id),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
                is_active,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,?,?,?,?,'Jakarta','male','single',1,?,?,?)
            """,
            (employee_id, "FO-001", "FO-001", "Field Officer", "Field Officer", email, "081299990001", tenant_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id,employee_user_id,employee_id,tenant_id,client_id,site_id,
                job_title,start_date,status,created_at,updated_at
            ) VALUES (?,?,?,?,?,?,?,'2025-01-01','ACTIVE',?,?)
            """,
            (99991, user_id, employee_id, tenant_id, client_id, site_id, "Security Guard", now, now),
        )
        # Create shift for today
        shift_id = 9881
        conn.execute(
            """
            INSERT INTO shifts (id,tenant_id,scope_type,site_id,name,start_time,end_time,is_active,created_at,updated_at)
            VALUES (?,?,'SITE',?,?,'08:00','17:00',1,?,?)
            """,
            (shift_id, tenant_id, site_id, "Shift Pagi", now, now),
        )
        conn.commit()
    finally:
        conn.close()

    # Create work mode policy & roster canonically
    work_mode_payload = {
        "tenant_id": tenant_id,
        "key": "ONSITE",
        "name": "Onsite Mobile Test",
        "description": "Test policy for Mobile attendance.",
        "requires_site_geofence": 1,
        "allows_mobile_gps": 1,
        "requires_selfie": 0,
        "requires_task_context": 0,
        "requires_client_context": 0,
        "requires_approval": 0,
        "is_active": 1,
    }
    work_mode_policy_id = presensi._create_work_mode_policy(work_mode_payload)
    conn = sqlite3.connect(db_path)
    try:
        work_mode_policy_version_id = conn.execute(
            "SELECT id FROM work_mode_policy_versions WHERE policy_id = ? ORDER BY version DESC LIMIT 1",
            (work_mode_policy_id,),
        ).fetchone()[0]
    finally:
        conn.close()

    payload, error = presensi._roster_payload_from_values(
        assignment_id=99991,
        tenant_id=tenant_id,
        roster_date=today,
        shift_id=shift_id,
        work_mode_policy_id=work_mode_policy_id,
        work_mode_policy_version_id=work_mode_policy_version_id,
        source="mobile_test_fixture",
    )
    assert error is None
    presensi._upsert_employee_roster(payload)

    return {
        "app": flask_app,
        "today": today,
        "site_id": site_id,
        "site_lat": -6.175392,
        "site_lng": 106.827153,
        "email": email,
        "password": password,
    }


def _login_mobile(client, email, password):
    headers = {
        "X-Mobile-API-Version": "1",
        "X-Mobile-App-Version": "1.2.0",
        "X-Mobile-Build": "12",
        "X-Mobile-Platform": "android",
    }
    resp = client.post(
        "/api/v1/mobile/auth/login",
        json={
            "email": email,
            "password": password,
            "login_attempt_id": str(uuid.uuid4()),
            "device": {"installation_id": "inst-test-" + uuid.uuid4().hex[:16], "label": "Pixel 8", "os_version": "14"},
        },
        headers=headers,
    )
    assert resp.status_code == 201
    body = resp.get_json()["data"]
    return {
        **headers,
        "Authorization": f"Bearer {body['access_token']}",
        "X-Mobile-Device-Session-ID": body["device_session_id"],
    }


def test_mobile_attendance_today_context(mobile_attendance_fixture):
    client = mobile_attendance_fixture["app"].test_client()
    auth_headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    resp = client.get("/api/v1/mobile/attendance/today", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.get_json()["data"]

    assert data["date"] == mobile_attendance_fixture["today"]
    assert data["duty_status"] == "OFF_DUTY"
    assert data["checkin_time"] is None
    assert data["checkout_time"] is None
    assert data["site"]["name"] == "Site Monas"
    assert data["site"]["lat"] == mobile_attendance_fixture["site_lat"]
    assert data["shift"]["name"] == "Shift Pagi"
    assert data["readiness"]["ready"] is True


def test_mobile_attendance_checkin_and_idempotent_replay(mobile_attendance_fixture):
    client = mobile_attendance_fixture["app"].test_client()
    auth_headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    client_event_id = str(uuid.uuid4())
    payload = {
        "client_event_id": client_event_id,
        "method": "gps",
        "lat": mobile_attendance_fixture["site_lat"] + 0.0001,  # within 500m geofence
        "lon": mobile_attendance_fixture["site_lng"] + 0.0001,
        "accuracy": 12.5,
        "device_timestamp": "2026-08-31T08:05:00Z",
    }

    # 1. Successful checkin
    resp = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=auth_headers)
    assert resp.status_code == 201
    data = resp.get_json()["data"]
    assert data["status"] == "accepted"
    assert data["action"] == "checkin"
    assert data["client_event_id"] == client_event_id
    assert data["server_event_id"] is not None

    # 2. Check today status updated to ON_DUTY
    today_resp = client.get("/api/v1/mobile/attendance/today", headers=auth_headers)
    today_data = today_resp.get_json()["data"]
    assert today_data["duty_status"] == "ON_DUTY"
    assert today_data["checkin_time"] is not None

    # 3. Idempotent replay: send exact same request again with same client_event_id
    replay_resp = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=auth_headers)
    assert replay_resp.status_code == 201
    replay_data = replay_resp.get_json()["data"]
    assert replay_data["client_event_id"] == client_event_id
    assert replay_data["server_event_id"] == data["server_event_id"]


def test_mobile_attendance_geofence_rejection(mobile_attendance_fixture):
    client = mobile_attendance_fixture["app"].test_client()
    auth_headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    client_event_id = str(uuid.uuid4())
    payload = {
        "client_event_id": client_event_id,
        "method": "gps",
        "lat": -7.250445,  # Surabaya (far away from Monas Jakarta)
        "lon": 112.768845,
        "accuracy": 10.0,
    }

    resp = client.post("/api/v1/mobile/attendance/checkin", json=payload, headers=auth_headers)
    assert resp.status_code == 400
    err = resp.get_json()
    assert err["code"] == "OUTSIDE_GEOFENCE"


def test_mobile_attendance_checkout_full_cycle(mobile_attendance_fixture):
    client = mobile_attendance_fixture["app"].test_client()
    auth_headers = _login_mobile(client, mobile_attendance_fixture["email"], mobile_attendance_fixture["password"])

    # 1. Checkin
    checkin_event_id = str(uuid.uuid4())
    checkin_resp = client.post(
        "/api/v1/mobile/attendance/checkin",
        json={
            "client_event_id": checkin_event_id,
            "method": "gps",
            "lat": mobile_attendance_fixture["site_lat"],
            "lon": mobile_attendance_fixture["site_lng"],
        },
        headers=auth_headers,
    )
    assert checkin_resp.status_code == 201

    # 2. Checkout
    checkout_event_id = str(uuid.uuid4())
    checkout_resp = client.post(
        "/api/v1/mobile/attendance/checkout",
        json={
            "client_event_id": checkout_event_id,
            "method": "gps",
            "lat": mobile_attendance_fixture["site_lat"],
            "lon": mobile_attendance_fixture["site_lng"],
        },
        headers=auth_headers,
    )
    assert checkout_resp.status_code == 200
    checkout_data = checkout_resp.get_json()["data"]
    assert checkout_data["status"] == "accepted"
    assert checkout_data["action"] == "checkout"

    # 3. Check today status is now SHIFT_CLOSED
    today_resp = client.get("/api/v1/mobile/attendance/today", headers=auth_headers)
    today_data = today_resp.get_json()["data"]
    assert today_data["duty_status"] == "SHIFT_CLOSED"
    assert today_data["checkin_time"] is not None
    assert today_data["checkout_time"] is not None
