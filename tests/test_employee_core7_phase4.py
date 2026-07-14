import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def employee_core7_phase4_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase4.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase4")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Phase 4 Tenant', 'phase-4-tenant', 'outsourcing_workforce', 'active', '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, '2026-07-10 08:00:00', '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0,
                company_profile_completed = 1,
                company_profile_completed_at = '2026-07-10 08:00:00'
            WHERE tenant_id = 1
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO company_profiles (
                tenant_id, company_name, legal_name, address_line_1, address_line_2,
                province, city, district, village, postal_code, country, timezone,
                default_currency, primary_contact_name, primary_contact_email,
                payroll_signer_name, payroll_signer_title, is_completed, completed_at,
                created_at, updated_at
            ) VALUES (
                1, 'Phase 4 Tenant', 'Phase 4 Tenant Legal', 'Jl Tenant', 'Tower 4',
                'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria', '12140',
                'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 4',
                'pic.phase4@test.local', 'PIC Phase 4', 'HR Manager', 1,
                '2026-07-10 08:00:00', '2026-07-10 08:00:00', '2026-07-10 08:00:00'
            )
            """
        )
        conn.execute(
            """
            UPDATE company_profiles
            SET company_name = 'Phase 4 Tenant',
                legal_name = 'Phase 4 Tenant Legal',
                address_line_1 = 'Jl Tenant',
                address_line_2 = 'Tower 4',
                province = 'DKI Jakarta',
                city = 'Jakarta',
                district = 'Kebayoran',
                village = 'Gandaria',
                postal_code = '12140',
                country = 'Indonesia',
                timezone = 'Asia/Jakarta',
                default_currency = 'IDR',
                primary_contact_name = 'PIC Phase 4',
                primary_contact_email = 'pic.phase4@test.local',
                payroll_signer_name = 'PIC Phase 4',
                payroll_signer_title = 'HR Manager',
                is_completed = 1,
                completed_at = '2026-07-10 08:00:00'
            WHERE tenant_id = 1
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (810, 'phase4.admin@test.local', 'Phase 4 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, ktp_number, npwp_number
            ) VALUES (
                8101, 'EMP-P4', 'Phase Four', 'phase4@test.local',
                '0812444444', 'Jl Phase 4', 'Perempuan', 'Menikah',
                1, '2026-07-10 08:00:00', 1, '3174000000000004', '099999999999994'
            )
            """
        )
        presensi._ensure_employee_core7_phase2_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_admin(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 810,
            "email": "phase4.admin@test.local",
            "role": "hr_superadmin",
            "name": "Phase 4 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase4"


def test_employee_phase4_admin_page_exposes_personal_shell(employee_core7_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/8101?tab=personal")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-panel="personal"' in html
    assert html.count('data-personal-section-tab="') == 4
    assert html.count('data-personal-section-panel="') == 4
    assert 'data-active-section="basic"' in html
    assert "Basic Information" in html
    assert "Identity &amp; Address" in html
    assert "Family Information" in html
    assert "Emergency Contact" in html
    assert 'data-personal-section-content="basic"' in html
    assert 'data-personal-section-content="identity-address"' in html
    assert 'data-personal-section-content="family"' in html
    assert 'data-personal-section-content="emergency"' in html
    assert 'data-action-basic="/dashboard/admin/employees/8101/personal/basic"' in html
    assert 'data-action-emergency="/dashboard/admin/employees/8101/personal/emergency"' in html

    with flask_app.test_client() as client:
        _session_admin(client)
        identity = client.get("/dashboard/admin/employees/8101?tab=personal&section=identity-address")
        invalid = client.get("/dashboard/admin/employees/8101?tab=personal&section=unknown")
    identity_html = identity.get_data(as_text=True)
    invalid_html = invalid.get_data(as_text=True)
    assert 'data-active-section="identity-address"' in identity_html
    assert 'data-personal-section-panel="identity-address"' in identity_html
    assert 'data-active-section="basic"' in invalid_html


def test_employee_phase4_personal_detail_api_masks_identity(employee_core7_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/8101/personal")
        payload = response.get_json()

    assert response.status_code == 200
    assert payload["ok"] is True
    assert payload["data"]["summary"]["employee_number"] == "EMP-P4"
    assert payload["data"]["identity"]["national_id_number"].endswith("0004")
    assert payload["data"]["identity"]["national_id_number"] != "3174000000000004"
    assert payload["data"]["sensitive_masked"] is True


def test_employee_phase4_personal_update_apis_use_service_layer(employee_core7_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase4"}

    with flask_app.test_client() as client:
        _session_admin(client)
        basic = client.post(
            "/dashboard/admin/employees/8101/personal/basic",
            json={
                "gender": "female",
                "marital_status": "married",
                "birth_place": "Bandung",
                "birth_date": "1992-02-03",
                "primary_phone": "0812555555",
                "personal_email": "Personal.Phase4@Test.Local",
            },
            headers=headers,
        )
        identity = client.post(
            "/dashboard/admin/employees/8101/personal/identity",
            json={"national_id_number": "3174000000000099", "tax_number": "088888888888888"},
            headers=headers,
        )
        address = client.post(
            "/dashboard/admin/employees/8101/personal/address",
            json={
                "address_type": "domicile",
                "address_line": "Jl API Phase 4",
                "city": "Jakarta",
                "postal_code": "12345",
            },
            headers=headers,
        )
        emergency = client.post(
            "/dashboard/admin/employees/8101/personal/emergency",
            json={
                "full_name": "Emergency Phase 4",
                "relationship": "spouse",
                "phone_number": "0800000044",
            },
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8101/personal").get_json()

    assert basic.status_code == 200
    assert identity.status_code == 200
    assert address.status_code == 200
    assert emergency.status_code == 200
    assert detail["data"]["personal"]["birth_place"] == "Bandung"
    assert detail["data"]["personal"]["personal_email"] == "personal.phase4@test.local"
    assert detail["data"]["addresses"][0]["address_line"] == "Jl API Phase 4"
    assert detail["data"]["emergency_contacts"][0]["full_name"] == "Emergency Phase 4"
    assert detail["data"]["identity"]["national_id_number"].endswith("0099")


def test_employee_phase4_personal_update_rejects_invalid_payload(employee_core7_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.post(
            "/dashboard/admin/employees/8101/personal/basic",
            json={"gender": "unknown"},
            headers={"X-CSRF-Token": "csrf-phase4"},
        )
        payload = response.get_json()

    assert response.status_code == 422
    assert payload["code"] == "employee_validation_error"
