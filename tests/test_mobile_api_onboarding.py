from __future__ import annotations

import io
import sqlite3
import sys
from pathlib import Path

import pytest
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.account_provisioning import AccountProvisioningService, ensure_employee_account_phase_k_schema
from services.account_onboarding import ensure_employee_account_phase_l_schema


def _synthetic_jpeg() -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (320, 240), color=(100, 150, 200)).save(buf, format="JPEG")
    return buf.getvalue()


@pytest.fixture()
def mobile_onboarding_db(tmp_path, monkeypatch):
    db_path = tmp_path / "mobile-onboard.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "mobile-onboard-test-secret")
    monkeypatch.setenv("DISABLE_PLATFORM_OWNER_SEED", "1")
    monkeypatch.setenv("ENABLE_SEED_DATA", "0")
    monkeypatch.setenv("DEMO_TENANT_ENABLED", "0")
    monkeypatch.setenv("MOBILE_API_ENABLED", "1")
    monkeypatch.setenv("MOBILE_MIN_SUPPORTED_VERSION", "1.0.0")
    monkeypatch.setenv("MOBILE_RECOMMENDED_VERSION", "1.2.0")

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    now = "2026-09-21T00:00:00Z"

    # Setup tenant, client, site
    conn.execute(
        """
        INSERT INTO tenants (id,name,legal_name,slug,company_code,status,created_at,updated_at)
        VALUES (9101, 'Mobile Corp', 'Mobile Corp PT', 'mobile-corp', 'GMI', 'active', ?, ?)
        """,
        (now, now),
    )
    conn.execute(
        """
        INSERT INTO clients (id,name,legal_name,status,address,office_email,office_phone,pic_name,pic_title,pic_phone,tenant_id,created_at,updated_at)
        VALUES (9201, 'Client GMI', 'Client GMI', 'ACTIVE', 'Jakarta', 'client@test.local', '08123', 'PIC', 'Manager', '08123', 9101, ?, ?)
        """,
        (now, now),
    )
    conn.execute(
        """
        INSERT INTO sites (id,client_id,name,address,timezone,is_active,tenant_id,created_at,updated_at)
        VALUES (9301, 9201, 'Site Jakarta', 'Jakarta', 'Asia/Jakarta', 1, 9101, ?, ?)
        """,
        (now, now),
    )

    # Master Employee
    conn.execute(
        """
        INSERT INTO employees (id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,is_active,tenant_id,created_at,updated_at)
        VALUES (9401, 'EMP001', 'EMP001', 'Budi Santoso', 'Budi Santoso', 'budi@test.local', '08123456789', 'Jakarta', 'male', 'single', 1, 9101, ?, ?)
        """,
        (now, now),
    )
    conn.execute(
        """
        INSERT INTO employee_employments (employee_id,employee_number,employment_status,tenant_id,created_at,updated_at)
        VALUES (9401, 'EMP001', 'permanent', 9101, ?, ?)
        """,
        (now, now),
    )

    ensure_employee_account_phase_k_schema(conn)
    ensure_employee_account_phase_l_schema(conn)
    conn.commit()

    # Admin Actor to provision account
    actor = presensi.User(
        id=9001,
        email="admin@test.local",
        name="Admin",
        role="owner",
        client_id=None,
        site_id=None,
        tenant_id=9101,
        theme="light",
    )
    provisioning = AccountProvisioningService(conn, password_hasher=presensi._generate_password_hash).create(
        actor, tenant_id=9101, employee_id=9401
    )
    conn.commit()
    conn.close()

    return {
        "app": flask_app,
        "provisioning": provisioning,
        "email": provisioning["work_email"],
        "temp_password": provisioning["temporary_password"],
    }


def test_mobile_login_returns_onboarding_required_extra(mobile_onboarding_db):
    app = mobile_onboarding_db["app"]
    client = app.test_client()

    headers = {
        "X-Mobile-Platform": "android",
        "X-Mobile-App-Version": "1.0.0",
        "X-Mobile-Build": "100",
        "X-Mobile-API-Version": "1",
    }
    payload = {
        "email": mobile_onboarding_db["email"],
        "password": mobile_onboarding_db["temp_password"],
        "login_attempt_id": "c0000000-0000-4000-8000-000000000001",
        "device": {"installation_id": "inst-1234567890123456", "label": "Pixel 8", "os_version": "14"},
    }

    resp = client.post("/api/v1/mobile/auth/login", json=payload, headers=headers)
    assert resp.status_code == 403
    body = resp.get_json()
    assert body["code"] == "ONBOARDING_REQUIRED"
    assert "onboarding" in body
    onboarding = body["onboarding"]
    assert onboarding["email"] == mobile_onboarding_db["email"]
    assert onboarding["photo_complete"] is False
    assert onboarding["password_complete"] is False


def test_mobile_onboarding_photo_and_password_completion(mobile_onboarding_db):
    app = mobile_onboarding_db["app"]
    client = app.test_client()
    headers = {
        "X-Mobile-Platform": "android",
        "X-Mobile-App-Version": "1.0.0",
        "X-Mobile-Build": "100",
        "X-Mobile-API-Version": "1",
    }
    email = mobile_onboarding_db["email"]
    temp_pass = mobile_onboarding_db["temp_password"]

    # 1. Upload photo
    jpeg = _synthetic_jpeg()
    photo_resp = client.post(
        "/api/v1/mobile/auth/onboarding/photo",
        data={
            "email": email,
            "password": temp_pass,
            "capture_source": "camera",
            "photo": (io.BytesIO(jpeg), "selfie.jpg", "image/jpeg"),
        },
        content_type="multipart/form-data",
        headers=headers,
    )
    assert photo_resp.status_code == 200, photo_resp.get_json()
    assert photo_resp.get_json()["data"]["photo_complete"] is True

    # 2. Change password to permanent
    new_pass = "PermanentPass123!"
    pass_resp = client.post(
        "/api/v1/mobile/auth/onboarding/password",
        json={
            "email": email,
            "current_password": temp_pass,
            "new_password": new_pass,
            "new_password2": new_pass,
            "login_attempt_id": "c0000000-0000-4000-8000-000000000002",
            "device": {"installation_id": "inst-1234567890123456", "label": "Pixel 8", "os_version": "14"},
        },
        headers=headers,
    )
    assert pass_resp.status_code == 201, pass_resp.get_json()
    data = pass_resp.get_json()["data"]
    access_token = data["access_token"]
    assert access_token.startswith("ma_")

    # 3. Call /me with access token -> should succeed
    me_resp = client.get(
        "/api/v1/mobile/me",
        headers={
            **headers,
            "Authorization": f"Bearer {access_token}",
            "X-Mobile-Device-Session-ID": data["device_session_id"],
        },
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["data"]["email"] == email


def test_mobile_signup_with_master_employee(mobile_onboarding_db):
    app = mobile_onboarding_db["app"]
    client = app.test_client()
    headers = {
        "X-Mobile-Platform": "android",
        "X-Mobile-App-Version": "1.0.0",
        "X-Mobile-Build": "100",
        "X-Mobile-API-Version": "1",
    }
    # Add a master employee eligible for signup
    import sqlite3
    conn = sqlite3.connect(presensi.DB_PATH)
    now = "2026-09-21T00:00:00Z"
    conn.execute(
        """
        INSERT INTO employees (id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,is_active,tenant_id,created_at,updated_at)
        VALUES (9402, 'EMP002', 'EMP002', 'Siti Rahma', 'Siti Rahma', 'siti@test.local', '08987654321', 'Jakarta', 'female', 'single', 1, 9101, ?, ?)
        """,
        (now, now),
    )
    conn.commit()
    conn.close()

    jpeg = _synthetic_jpeg()
    import json
    resp = client.post(
        "/api/v1/mobile/auth/signup",
        data={
            "company_code": "GMI",
            "invite_code": "SUDAHBYADMIN",
            "login_type": "email",
            "identifier": "siti@test.local",
            "password": "SitiPassword123!",
            "password2": "SitiPassword123!",
            "device": json.dumps({"installation_id": "inst-1234567890123456", "label": "Pixel 8", "os_version": "14"}),
            "photo": (io.BytesIO(jpeg), "selfie.jpg", "image/jpeg"),
        },
        content_type="multipart/form-data",
        headers=headers,
    )
    assert resp.status_code == 201, resp.get_json()
    data = resp.get_json()["data"]
    assert data["access_token"].startswith("ma_")
    assert data["identity"]["display_name"] == "Siti Rahma"


def test_mobile_forgot_password_delivery(mobile_onboarding_db, monkeypatch):
    app = mobile_onboarding_db["app"]
    client = app.test_client()
    headers = {
        "X-Mobile-Platform": "android",
        "X-Mobile-App-Version": "1.0.0",
        "X-Mobile-Build": "100",
        "X-Mobile-API-Version": "1",
    }
    email = mobile_onboarding_db["email"]

    # Mock delivery availability
    monkeypatch.setattr(presensi, "_password_reset_delivery_available", lambda method: True)
    monkeypatch.setattr(presensi, "_send_password_reset_delivery", lambda **kwargs: (True, None))

    # Forgot password
    forgot_resp = client.post(
        "/api/v1/mobile/auth/forgot",
        json={"identifier": email, "login_type": "email", "method": "email_link"},
        headers=headers,
    )
    assert forgot_resp.status_code == 200, forgot_resp.get_json()


def test_mobile_onboarding_password_reset_by_admin_succeeds_when_provisioning_was_ready(mobile_onboarding_db):
    app = mobile_onboarding_db["app"]
    client = app.test_client()
    headers = {
        "X-Mobile-Platform": "android",
        "X-Mobile-App-Version": "1.0.0",
        "X-Mobile-Build": "100",
        "X-Mobile-API-Version": "1",
    }
    email = mobile_onboarding_db["email"]
    temp_pass = mobile_onboarding_db["temp_password"]

    # 1. Complete onboarding first time
    jpeg = _synthetic_jpeg()
    photo_resp = client.post(
        "/api/v1/mobile/auth/onboarding/photo",
        data={
            "email": email,
            "password": temp_pass,
            "capture_source": "camera",
            "photo": (io.BytesIO(jpeg), "selfie.jpg", "image/jpeg"),
        },
        content_type="multipart/form-data",
        headers=headers,
    )
    assert photo_resp.status_code == 200

    new_pass1 = "PermanentPass123!"
    pass_resp = client.post(
        "/api/v1/mobile/auth/onboarding/password",
        json={
            "email": email,
            "new_password": new_pass1,
            "new_password2": new_pass1,
            "login_attempt_id": "c0000000-0000-4000-8000-000000000010",
            "device": {"installation_id": "inst-1234567890123456", "label": "Pixel 8", "os_version": "14"},
        },
        headers=headers,
    )
    assert pass_resp.status_code == 201

    # Verify database state is READY
    conn = sqlite3.connect(presensi.DB_PATH)
    conn.row_factory = sqlite3.Row
    p_row = conn.execute("SELECT * FROM employee_account_provisionings WHERE user_id=?", (mobile_onboarding_db["provisioning"]["user_id"],)).fetchone()
    assert p_row["status"] == "READY"

    # 2. Admin resets password to a temporary password via _update_user_password (e.g. from admin settings)
    admin_temp_pass = "AdminTempPass999!"
    presensi._update_user_password(mobile_onboarding_db["provisioning"]["user_id"], admin_temp_pass, 1)
    conn.close()

    # 3. Employee attempts mobile login with admin temporary password
    login_resp = client.post(
        "/api/v1/mobile/auth/login",
        json={
            "email": email,
            "password": admin_temp_pass,
            "login_attempt_id": "c0000000-0000-4000-8000-000000000011",
            "device": {"installation_id": "inst-1234567890123456", "label": "Pixel 8", "os_version": "14"},
        },
        headers=headers,
    )
    assert login_resp.status_code == 403
    body = login_resp.get_json()
    assert body["code"] == "ONBOARDING_REQUIRED"
    assert "onboarding" in body
    onboarding = body["onboarding"]
    assert onboarding["photo_complete"] is True
    assert onboarding["password_complete"] is False

    # 4. Employee sets a new permanent password on onboarding gate
    new_permanent_pass = "BrandNewPermanentPass888!"
    pass_resp2 = client.post(
        "/api/v1/mobile/auth/onboarding/password",
        json={
            "email": email,
            "new_password": new_permanent_pass,
            "new_password2": new_permanent_pass,
            "login_attempt_id": "c0000000-0000-4000-8000-000000000012",
            "device": {"installation_id": "inst-1234567890123456", "label": "Pixel 8", "os_version": "14"},
        },
        headers=headers,
    )
    assert pass_resp2.status_code == 201, pass_resp2.get_json()
    data2 = pass_resp2.get_json()["data"]
    access_token2 = data2["access_token"]
    assert access_token2.startswith("ma_")

    # 5. Access /me succeeds
    me_resp = client.get(
        "/api/v1/mobile/me",
        headers={
            **headers,
            "Authorization": f"Bearer {access_token2}",
            "X-Mobile-Device-Session-ID": data2["device_session_id"],
        },
    )
    assert me_resp.status_code == 200
    assert me_resp.get_json()["data"]["email"] == email


