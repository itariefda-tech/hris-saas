import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def employee_core7_phase8_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase8.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase8")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Phase 8 Tenant', 'phase-8-tenant', 'outsourcing_workforce', 'active', '2026-07-11 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, '2026-07-11 08:00:00', '2026-07-11 08:00:00')
            """
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0,
                company_profile_completed = 1,
                company_profile_completed_at = '2026-07-11 08:00:00'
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
                1, 'Phase 8 Tenant', 'Phase 8 Tenant Legal', 'Jl Tenant', 'Tower 8',
                'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria', '12140',
                'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 8',
                'pic.phase8@test.local', 'PIC Phase 8', 'HR Manager', 1,
                '2026-07-11 08:00:00', '2026-07-11 08:00:00', '2026-07-11 08:00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (880, 'phase8.admin@test.local', 'Phase 8 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-07-11 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, is_active,
                created_at, tenant_id, employee_number, status_nikah
            ) VALUES (
                8801, 'EMP-P8', 'Phase Eight', 'phase8@test.local',
                '0812888888', 'Jl Phase 8', 'Laki-laki', 1,
                '2026-07-11 08:00:00', 1, 'EMP-P8', 'Belum Menikah'
            )
            """
        )
        presensi._ensure_employee_core7_phase8_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_admin(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 880,
            "email": "phase8.admin@test.local",
            "role": "hr_superadmin",
            "name": "Phase 8 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase8"


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_employee_phase8_schema_and_admin_page_expose_legal_tab(employee_core7_phase8_db):
    conn = sqlite3.connect(employee_core7_phase8_db)
    conn.row_factory = sqlite3.Row
    try:
        assert {"code", "label", "is_active"} <= _columns(conn, "employee_compliance_types")
        assert {"compliance_type", "document_number", "expiry_date", "notification_hook_key"} <= _columns(conn, "employee_compliance_records")
        type_codes = {row["code"] for row in conn.execute("SELECT code FROM employee_compliance_types").fetchall()}
        assert {"kta", "skck", "sim_a", "passport", "work_permit", "other"} <= type_codes
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/8801?tab=legal-compliance")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-tab="legal-compliance"' in html
    assert 'data-action-record="/dashboard/admin/employees/8801/legal-compliance/records"' in html


def test_employee_phase8_compliance_crud_archive_and_expiry_filter(employee_core7_phase8_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase8"}
    soon = (date.today() + timedelta(days=10)).isoformat()
    later = (date.today() + timedelta(days=90)).isoformat()

    with flask_app.test_client() as client:
        _session_admin(client)
        expiring = client.post(
            "/dashboard/admin/employees/8801/legal-compliance/records",
            json={
                "compliance_type": "skck",
                "document_number": "SKCK-001",
                "issued_date": date.today().isoformat(),
                "expiry_date": soon,
                "issuing_authority": "Polri",
                "status": "valid",
                "document_id": 20,
            },
            headers=headers,
        )
        valid = client.post(
            "/dashboard/admin/employees/8801/legal-compliance/records",
            json={
                "compliance_type": "sim_a",
                "document_number": "SIM-001",
                "issued_date": date.today().isoformat(),
                "expiry_date": later,
                "issuing_authority": "Polri",
                "status": "valid",
            },
            headers=headers,
        )
        expiring_detail = client.get(
            "/dashboard/admin/employees/8801/legal-compliance?expiry_filter=expiring_soon&expiring_days=30"
        ).get_json()
        archive = client.post(
            f"/dashboard/admin/employees/8801/legal-compliance/records/{valid.get_json()['data']['id']}/archive",
            json={"reason": "test archive"},
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8801/legal-compliance").get_json()

    assert expiring.status_code == 201
    assert valid.status_code == 201
    assert expiring.get_json()["data"]["expiry_status"] == "expiring_soon"
    assert expiring_detail["data"]["compliance_records"][0]["document_number"] == "SKCK-001"
    assert archive.status_code == 200
    assert [row["document_number"] for row in detail["data"]["compliance_records"]] == ["SKCK-001"]


def test_employee_phase8_validation_rejects_invalid_type_and_date_order(employee_core7_phase8_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase8"}

    with flask_app.test_client() as client:
        _session_admin(client)
        invalid_type = client.post(
            "/dashboard/admin/employees/8801/legal-compliance/records",
            json={"compliance_type": "magic_card"},
            headers=headers,
        )
        invalid_date = client.post(
            "/dashboard/admin/employees/8801/legal-compliance/records",
            json={
                "compliance_type": "kta",
                "issued_date": "2026-02-01",
                "expiry_date": "2026-01-01",
            },
            headers=headers,
        )

    assert invalid_type.status_code == 422
    assert invalid_date.status_code == 422
