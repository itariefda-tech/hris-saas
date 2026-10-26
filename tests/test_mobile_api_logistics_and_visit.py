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
from services import logistics_onboarding


@pytest.fixture()
def mobile_logistics_fixture(tmp_path, monkeypatch):
    db_path = tmp_path / "mobile-logistics.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "mobile-logistics-test-secret")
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
    email = "wiwit@test.local"
    password = "Mobile-Logistics-123!"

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
        conn.execute(
            """
            INSERT INTO sites (
                id,client_id,name,address,timezone,latitude,longitude,radius_meters,is_active,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,'Monas Jakarta','Asia/Jakarta',-6.175392,106.827153,500,1,?,?,?)
            """,
            (site_id, client_id, "PMR Bitung", tenant_id, now, now),
        )
        conn.execute(
            """
            INSERT INTO users (
                id,email,name,role,password_hash,is_active,created_at,updated_at,
                must_change_password,tier,theme_preference,tenant_id
            ) VALUES (?,?,?,'employee',?,1,?,?,0,'pro','light',?)
            """,
            (user_id, email, "Wiwit", presensi._generate_password_hash(password), now, now, tenant_id),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
                is_active,tenant_id,created_at,updated_at
            ) VALUES (?,?,?,?,?,?,?,'Jakarta','male','single',1,?,?,?)
            """,
            (employee_id, "FO-001", "FO-001", "Wiwit", "Wiwit", email, "081299990001", tenant_id, now, now),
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
        shift_id = 9881
        conn.execute(
            """
            INSERT INTO shifts (id,tenant_id,scope_type,site_id,name,start_time,end_time,is_active,created_at,updated_at)
            VALUES (?,?,'SITE',?,?,'08:00','17:00',1,?,?)
            """,
            (shift_id, tenant_id, site_id, "Shift Pagi", now, now),
        )

        ensure_mobile_api_schema(conn)
        logistics_onboarding.ensure_schema(conn)

        checklist_data = {
            "tenant_id": tenant_id,
            "employee_id": employee_id,
            "site_id": site_id,
            "form_date": "2026-10-10",
            "candidate_name": "Wiwit",
            "project_name": "PMR Bitung",
            "position_name": "Security",
            "operational_induction_passed": True,
            "induction_date": "2026-10-10",
            "completeness_status": "KURANG",
            "shortage_items": ["Kaos kaki"],
            "registration_fee": {
                "total_fee": 1500000.0,
                "down_payment": 250000.0,
                "tenor_months": 3,
                "deduction_start_period": "2026-12",
                "payment_date": "2026-10-10",
                "duty_start_date": "2026-10-20",
                "cashier_name": "Kasir A",
                "receiver_name": "Penerima B",
                "hrd_officer_name": "HRD C",
            },
            "logistics_items": [
                {
                    "category": "UNIFORM_SHOES",
                    "code": "seragam_pdh",
                    "name": "Seragam PDH",
                    "size": "L",
                    "quantity": 1,
                    "received_status": "RECEIVED",
                },
                {
                    "category": "ACCESSORIES",
                    "code": "kaos_kaki",
                    "name": "Kaos Kaki",
                    "size": "-",
                    "quantity": 1,
                    "received_status": "SHORTAGE",
                    "notes": "Kekurangan item",
                },
            ],
            "admin_docs": [
                {"code": "spt", "name": "Surat Tugas (SPT)", "is_checked": 1},
                {"code": "rekening", "name": "Form Rekening Bank", "is_checked": 1},
            ],
        }
        logistics_onboarding.create_checklist(conn, checklist_data, user_id=user_id)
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

    return flask_app.test_client()


def test_mobile_me_logistics_and_visit_fields(mobile_logistics_fixture):
    client = mobile_logistics_fixture

    headers = {
        "X-Mobile-API-Version": "1",
        "X-Mobile-App-Version": "1.2.0",
        "X-Mobile-Build": "12",
        "X-Mobile-Platform": "android",
    }
    resp = client.post(
        "/api/v1/mobile/auth/login",
        json={
            "email": "wiwit@test.local",
            "password": "Mobile-Logistics-123!",
            "login_attempt_id": str(uuid.uuid4()),
            "device": {"installation_id": "inst-test-" + uuid.uuid4().hex[:16], "label": "Pixel 8", "os_version": "14"},
        },
        headers=headers,
    )
    assert resp.status_code == 201
    body = resp.get_json()["data"]
    auth_headers = {
        **headers,
        "Authorization": f"Bearer {body['access_token']}",
        "X-Mobile-Device-Session-ID": body["device_session_id"],
    }

    # 1. Fetch Logistics Report
    logistics_resp = client.get("/api/v1/mobile/me/logistics", headers=auth_headers)
    assert logistics_resp.status_code == 200
    res = logistics_resp.get_json()["data"]
    assert res["found"] is True
    checklist = res["checklist"]
    assert checklist["candidate_name"] == "Wiwit"
    assert checklist["completeness_status"] == "KURANG"
    assert checklist["registration_fee"]["total_fee"] == 1500000.0
    assert checklist["registration_fee"]["remaining_balance"] == 1250000.0
    assert round(checklist["registration_fee"]["monthly_installment"], 2) == 416666.67
    assert len(checklist["logistics_items"]) == 2

    # 2. Check today attendance returns work_mode and requires_site_geofence
    today_resp = client.get("/api/v1/mobile/attendance/today", headers=auth_headers)
    assert today_resp.status_code == 200
    today_data = today_resp.get_json()["data"]
    assert "work_mode" in today_data
    assert "requires_site_geofence" in today_data

    # 3. Check-in with visit context
    event_id = str(uuid.uuid4())
    in_resp = client.post(
        "/api/v1/mobile/attendance/checkin",
        headers=auth_headers,
        json={
            "client_event_id": event_id,
            "method": "gps",
            "lat": -6.175392,
            "lon": 106.827153,
            "accuracy": 5.0,
            "client_visit_context": "Kunjungan PMR Bitung - Koordinasi Regu",
        },
    )
    assert in_resp.status_code == 201
    in_data = in_resp.get_json()["data"]
    assert in_data["status"] == "accepted"
