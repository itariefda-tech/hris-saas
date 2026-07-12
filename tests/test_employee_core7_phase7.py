import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def employee_core7_phase7_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase7.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase7")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Phase 7 Tenant', 'phase-7-tenant', 'outsourcing_workforce', 'active', '2026-07-10 08:00:00')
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
                1, 'Phase 7 Tenant', 'Phase 7 Tenant Legal', 'Jl Tenant', 'Tower 7',
                'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria', '12140',
                'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 7',
                'pic.phase7@test.local', 'PIC Phase 7', 'HR Manager', 1,
                '2026-07-10 08:00:00', '2026-07-10 08:00:00', '2026-07-10 08:00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (870, 'phase7.admin@test.local', 'Phase 7 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, is_active,
                created_at, tenant_id, employee_number, status_nikah
            ) VALUES (
                8701, 'EMP-P7', 'Phase Seven', 'phase7@test.local',
                '0812777777', 'Jl Phase 7', 'Laki-laki', 1,
                '2026-07-10 08:00:00', 1, 'EMP-P7', 'Belum Menikah'
            )
            """
        )
        presensi._ensure_employee_core7_phase7_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_admin(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 870,
            "email": "phase7.admin@test.local",
            "role": "hr_superadmin",
            "name": "Phase 7 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase7"


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_employee_phase7_schema_and_admin_page_expose_finance_tab(employee_core7_phase7_db):
    conn = sqlite3.connect(employee_core7_phase7_db)
    conn.row_factory = sqlite3.Row
    try:
        assert {"account_number", "is_primary", "verification_status", "document_id"} <= _columns(conn, "employee_bank_accounts")
        assert {"tax_number", "ptkp_status", "bpjs_health_number", "payment_method", "currency"} <= _columns(conn, "employee_payroll_finance_profiles")
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/8701?tab=payroll-finance")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-tab="payroll-finance"' in html
    assert 'data-action-profile="/dashboard/admin/employees/8701/payroll-finance/profile"' in html
    assert 'data-action-bank="/dashboard/admin/employees/8701/payroll-finance/bank-accounts"' in html


def test_employee_phase7_profile_and_bank_accounts_are_masked_by_default(employee_core7_phase7_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase7"}

    with flask_app.test_client() as client:
        _session_admin(client)
        profile = client.post(
            "/dashboard/admin/employees/8701/payroll-finance/profile",
            json={
                "tax_number": "099999999999997",
                "ptkp_status": "K0",
                "bpjs_health_number": "0001234567890",
                "bpjs_employment_number": "0009876543210",
                "payment_method": "bank_transfer",
                "payroll_effective_date": "2026-01-01",
                "currency": "IDR",
                "verification_status": "pending",
            },
            headers=headers,
        )
        first = client.post(
            "/dashboard/admin/employees/8701/payroll-finance/bank-accounts",
            json={
                "bank_name": "BCA",
                "account_number": "1234567890",
                "account_holder_name": "Phase Seven",
                "is_primary": True,
                "verification_status": "verified",
            },
            headers=headers,
        )
        second = client.post(
            "/dashboard/admin/employees/8701/payroll-finance/bank-accounts",
            json={
                "bank_name": "Mandiri",
                "account_number": "555566667777",
                "account_holder_name": "Phase Seven",
                "is_primary": True,
                "verification_status": "pending",
            },
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8701/payroll-finance").get_json()

    assert profile.status_code == 200
    assert first.status_code == 201
    assert second.status_code == 201
    assert detail["data"]["sensitive_masked"] is True
    assert detail["data"]["profile"]["tax_number"].endswith("9997")
    assert detail["data"]["profile"]["tax_number"] != "099999999999997"
    accounts = detail["data"]["bank_accounts"]
    assert sum(1 for account in accounts if account["is_primary"]) == 1
    assert accounts[0]["bank_name"] == "Mandiri"
    assert accounts[0]["account_number"].endswith("7777")
    assert accounts[0]["account_number"] != "555566667777"


def test_employee_phase7_bank_archive_and_validation(employee_core7_phase7_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase7"}

    with flask_app.test_client() as client:
        _session_admin(client)
        invalid_profile = client.post(
            "/dashboard/admin/employees/8701/payroll-finance/profile",
            json={"payment_method": "crypto"},
            headers=headers,
        )
        invalid_bank = client.post(
            "/dashboard/admin/employees/8701/payroll-finance/bank-accounts",
            json={"bank_name": "BCA", "account_number": "12", "account_holder_name": "Phase Seven"},
            headers=headers,
        )
        bank = client.post(
            "/dashboard/admin/employees/8701/payroll-finance/bank-accounts",
            json={
                "bank_name": "BRI",
                "account_number": "123443211234",
                "account_holder_name": "Phase Seven",
                "is_primary": True,
            },
            headers=headers,
        )
        bank_id = bank.get_json()["data"]["id"]
        archive = client.post(
            f"/dashboard/admin/employees/8701/payroll-finance/bank-accounts/{bank_id}/archive",
            json={"reason": "test archive"},
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8701/payroll-finance").get_json()

    assert invalid_profile.status_code == 422
    assert invalid_bank.status_code == 422
    assert bank.status_code == 201
    assert archive.status_code == 200
    assert detail["data"]["bank_accounts"] == []
