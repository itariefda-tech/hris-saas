import json
import sqlite3
import sys
import uuid
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.mobile_api import ensure_mobile_api_schema
from services import logistics_onboarding


@pytest.fixture()
def app_client(tmp_path, monkeypatch):
    db_path = tmp_path / "test-logistics-csrf.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-logistics-csrf-secret")
    monkeypatch.setenv("DISABLE_PLATFORM_OWNER_SEED", "1")
    monkeypatch.setenv("MOBILE_API_ENABLED", "1")

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    tenant_id = 8101
    client_id = 8201
    site_id = 8301
    admin_user_id = 8401
    emp_user_id = 8402
    employee_id = 8501
    now = "2026-10-27T00:00:00Z"
    admin_email = "admin@example.com"
    admin_password = "AdminPassword-123!"
    emp_email = "evi@test.local"
    emp_password = "MobileEvi-123!"

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO tenants (id,name,legal_name,slug,company_code,status,created_at,updated_at)
            VALUES (?,?,?,?,?,'active',?,?)
            """,
            (tenant_id, "Test Tenant", "Test Tenant", "testslug", "GRO02AL26", now, now),
        )
        conn.execute(
            """
            INSERT OR REPLACE INTO company_profiles (tenant_id, company_name, legal_name, is_completed, completed_at, created_at, updated_at)
            VALUES (?, 'Test Company', 'PT Test Company', 1, ?, ?, ?)
            """,
            (tenant_id, now, now, now),
        )
        conn.execute(
            """
            INSERT INTO clients (
                id,name,legal_name,status,address,office_email,office_phone,
                pic_name,pic_title,pic_phone,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,'ACTIVE','Jakarta','pic@client.local','0800000000','PIC','Field','0800000000',?,?,?)
            """,
            (client_id, "Client Head Office", "Client Head Office", tenant_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO sites (
                id,client_id,name,address,timezone,latitude,longitude,radius_meters,is_active,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,'Head Office','Asia/Jakarta',-6.175392,106.827153,500,1,?,?,?)
            """,
            (site_id, client_id, "Head Office", tenant_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO users (
                id,email,name,role,password_hash,is_active,created_at,updated_at,
                must_change_password,tier,theme_preference,tenant_id
            ) VALUES (?,?,?,'hr_superadmin',?,1,?,?,0,'pro','light',?)
            """,
            (admin_user_id, admin_email, "Admin", presensi._generate_password_hash(admin_password), now, now, tenant_id),
        )
        conn.execute(
            """
            INSERT INTO users (
                id,email,name,role,password_hash,is_active,created_at,updated_at,
                must_change_password,tier,theme_preference,tenant_id
            ) VALUES (?,?,?,'employee',?,1,?,?,0,'pro','light',?)
            """,
            (emp_user_id, emp_email, "Evi Nursetiowaty", presensi._generate_password_hash(emp_password), now, now, tenant_id),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
                is_active,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,?,?,?,?,'Jakarta','female','single',1,?,?,?)
            """,
            (employee_id, "2604080301286", "2604080301286", "Evi Nursetiowaty", "Evi Nursetiowaty", emp_email, "081299990002", tenant_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id,employee_user_id,employee_id,tenant_id,client_id,site_id,
                job_title,start_date,status,created_at,updated_at
            ) VALUES (?,?,?,?,?,?,?,'2026-10-01','ACTIVE',?,?)
            """,
            (8901, emp_user_id, employee_id, tenant_id, client_id, site_id, "Asisten Teknisi", now, now),
        )
        ensure_mobile_api_schema(conn)
        logistics_onboarding.ensure_schema(conn)
        conn.commit()
    finally:
        conn.close()

    return flask_app, tenant_id, site_id, employee_id, admin_email, admin_password, emp_email, emp_password


def _web_login(client, email, password):
    login_resp = client.post(
        "/api/auth/login",
        json={"identifier": email, "password": password, "login_type": "email"},
    )
    assert login_resp.status_code == 200, f"Login failed: {login_resp.get_data(as_text=True)}"
    page_resp = client.get("/dashboard/admin/assignments?tab=logistics")
    assert page_resp.status_code == 200
    return login_resp


def test_csrf_guard_returns_json_on_api_route(app_client):
    flask_app, tenant_id, site_id, employee_id, admin_email, admin_password, _, _ = app_client
    client = flask_app.test_client()

    # 1. Login to establish session
    _web_login(client, admin_email, admin_password)

    # 2. Make POST to /api/onboarding-logistics WITHOUT any CSRF token
    resp = client.post(
        "/api/onboarding-logistics",
        json={
            "employee_id": employee_id,
            "site_id": site_id,
            "position_name": "Asisten Teknisi",
        },
    )

    # Must return JSON 403, NOT HTML <!doctype ...>!
    assert resp.status_code == 403
    assert resp.is_json
    data = resp.get_json()
    assert data["ok"] is False
    assert data["code"] == "csrf_invalid"
    assert "CSRF" in data["message"]
    # Check that it never returned HTML
    assert not resp.data.strip().startswith(b"<!doctype")


def test_csrf_guard_allows_valid_header_and_saves_logistics(app_client):
    flask_app, tenant_id, site_id, employee_id, admin_email, admin_password, _, _ = app_client
    client = flask_app.test_client()

    # 1. Login
    _web_login(client, admin_email, admin_password)

    # Retrieve csrf_token from session
    with client.session_transaction() as sess:
        csrf_token = sess.get("csrf_token")
    assert csrf_token is not None

    # 2. POST with X-CSRF-Token header
    payload = {
        "employee_id": employee_id,
        "site_id": site_id,
        "position_name": "Asisten Teknisi",
        "form_date": "2026-10-27",
        "completeness_status": "LENGKAP",
        "registration_fee": {
            "total_fee": 2500000,
            "down_payment": 250000,
            "tenor_months": 3,
        },
    }
    resp = client.post(
        "/api/onboarding-logistics",
        json=payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert resp.status_code == 201
    res_data = resp.get_json()
    assert res_data["ok"] is True
    checklist = res_data["data"]
    assert checklist["employee_id"] == employee_id
    assert checklist["candidate_name"] == "Evi Nursetiowaty"
    assert checklist["project_name"] == "Head Office"
    assert checklist["position_name"] == "Asisten Teknisi"
    assert checklist["registration_fee"]["total_fee"] == 2500000
    assert checklist["registration_fee"]["remaining_balance"] == 2250000
    assert checklist["registration_fee"]["monthly_installment"] == 750000


def test_csrf_guard_allows_body_csrf_token(app_client):
    flask_app, tenant_id, site_id, employee_id, admin_email, admin_password, _, _ = app_client
    client = flask_app.test_client()

    _web_login(client, admin_email, admin_password)

    with client.session_transaction() as sess:
        csrf_token = sess.get("csrf_token")

    # POST with csrf_token inside JSON payload
    payload = {
        "csrf_token": csrf_token,
        "employee_id": employee_id,
        "site_id": site_id,
        "position_name": "Asisten Teknisi",
        "form_date": "2026-10-27",
    }
    resp = client.post("/api/onboarding-logistics", json=payload)
    assert resp.status_code == 201
    assert resp.get_json()["ok"] is True


def test_mobile_logistics_api_endpoints(app_client):
    flask_app, tenant_id, site_id, employee_id, admin_email, admin_password, emp_email, emp_password = app_client
    admin_client = flask_app.test_client()

    # First create a checklist record using admin
    _web_login(admin_client, admin_email, admin_password)
    with admin_client.session_transaction() as sess:
        csrf_token = sess.get("csrf_token")
    create_resp = admin_client.post(
        "/api/onboarding-logistics",
        json={
            "csrf_token": csrf_token,
            "employee_id": employee_id,
            "site_id": site_id,
            "position_name": "Asisten Teknisi",
            "form_date": "2026-10-27",
            "completeness_status": "KURANG",
            "registration_fee": {
                "total_fee": 2500000,
                "down_payment": 250000,
                "tenor_months": 3,
            },
        },
    )
    assert create_resp.status_code == 201
    created_id = create_resp.get_json()["data"]["id"]

    # Fresh client without cookies for mobile client
    mobile_client = flask_app.test_client()

    headers = {
        "X-Mobile-API-Version": "1",
        "X-Mobile-App-Version": "1.2.0",
        "X-Mobile-Build": "12",
        "X-Mobile-Platform": "android",
    }
    login_resp = mobile_client.post(
        "/api/v1/mobile/auth/login",
        json={
            "email": emp_email,
            "password": emp_password,
            "login_attempt_id": str(uuid.uuid4()),
            "device": {"installation_id": "inst-test-" + uuid.uuid4().hex[:16], "label": "Pixel 8", "os_version": "14"},
        },
        headers=headers,
    )
    assert login_resp.status_code == 201
    body = login_resp.get_json()["data"]
    auth_headers = {
        **headers,
        "Authorization": f"Bearer {body['access_token']}",
        "X-Mobile-Device-Session-ID": body["device_session_id"],
    }

    # 1. GET /api/v1/mobile/me/logistics
    resp = mobile_client.get("/api/v1/mobile/me/logistics", headers=auth_headers)
    assert resp.status_code == 200
    res = resp.get_json()["data"]
    assert res["found"] is True
    checklist = res["checklist"]
    assert checklist["employee_name"] == "Evi Nursetiowaty"
    assert checklist["id"] == created_id

    # 2. GET /api/v1/mobile/logistics/me
    resp_alias = mobile_client.get("/api/v1/mobile/logistics/me", headers=auth_headers)
    assert resp_alias.status_code == 200
    assert resp_alias.get_json()["data"]["found"] is True

    # 3. GET /api/v1/mobile/logistics/<id>
    resp_detail = mobile_client.get(f"/api/v1/mobile/logistics/{created_id}", headers=auth_headers)
    assert resp_detail.status_code == 200
    assert resp_detail.get_json()["data"]["checklist"]["id"] == created_id

    # 4. POST /api/v1/mobile/me/logistics/confirm
    resp_confirm = mobile_client.post(
        "/api/v1/mobile/me/logistics/confirm",
        headers=auth_headers,
        json={"notes": "Barang seragam diterima dengan baik"},
    )
    assert resp_confirm.status_code == 200
    confirm_data = resp_confirm.get_json()["data"]
    assert confirm_data["confirmed"] is True
    assert confirm_data["checklist"]["status"] == "CONFIRMED"

    # 5. Calling /api/onboarding-logistics/me with Bearer token
    resp_bearer_me = mobile_client.get("/api/onboarding-logistics/me", headers=auth_headers)
    assert resp_bearer_me.status_code == 200
    assert resp_bearer_me.get_json()["data"]["found"] is True
