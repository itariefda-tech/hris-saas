import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def employee_core7_phase5_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase5.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase5")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Phase 5 Tenant', 'phase-5-tenant', 'outsourcing_workforce', 'active', '2026-07-10 08:00:00')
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
                payroll_signer_name, payroll_signer_title,
                is_completed, completed_at, created_at, updated_at
            ) VALUES (
                1, 'Phase 5 Tenant', 'Phase 5 Tenant Legal', 'Jl Tenant', 'Tower 5',
                'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria', '12140',
                'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 5',
                'pic.phase5@test.local', 'PIC Phase 5', 'HR Manager',
                1, '2026-07-10 08:00:00',
                '2026-07-10 08:00:00', '2026-07-10 08:00:00'
            )
            """
        )
        conn.execute(
            """
            UPDATE company_profiles
            SET company_name = 'Phase 5 Tenant',
                legal_name = 'Phase 5 Tenant Legal',
                address_line_1 = 'Jl Tenant',
                address_line_2 = 'Tower 5',
                province = 'DKI Jakarta',
                city = 'Jakarta',
                district = 'Kebayoran',
                village = 'Gandaria',
                postal_code = '12140',
                country = 'Indonesia',
                timezone = 'Asia/Jakarta',
                default_currency = 'IDR',
                primary_contact_name = 'PIC Phase 5',
                primary_contact_email = 'pic.phase5@test.local',
                payroll_signer_name = 'PIC Phase 5',
                payroll_signer_title = 'HR Manager',
                is_completed = 1,
                completed_at = '2026-07-10 08:00:00'
            WHERE tenant_id = 1
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (850, 'phase5.admin@test.local', 'Phase 5 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, is_active,
                created_at, tenant_id, employee_number, status_nikah
            ) VALUES (
                8501, 'EMP-P5', 'Phase Five', 'phase5@test.local',
                '0812555555', 'Jl Phase 5', 'Laki-laki', 1,
                '2026-07-10 08:00:00', 1, 'EMP-P5', 'Belum Menikah'
            )
            """
        )
        presensi._ensure_employee_core7_phase5_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_admin(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 850,
            "email": "phase5.admin@test.local",
            "role": "hr_superadmin",
            "name": "Phase 5 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase5"


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_employee_phase5_admin_page_exposes_employment_tab(employee_core7_phase5_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/8501?tab=employment")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-tab="employment"' in html
    assert 'data-action-employment="/dashboard/admin/employees/8501/employment"' in html
    assert 'data-action-contract="/dashboard/admin/employees/8501/employment/contracts"' in html


def test_employee_phase5_schema_has_employment_fallback_display_columns(employee_core7_phase5_db):
    conn = sqlite3.connect(employee_core7_phase5_db)
    conn.row_factory = sqlite3.Row
    try:
        assert {
            "department_name",
            "position_name",
            "job_level_name",
            "project_or_division_name",
            "exit_reason",
        } <= _columns(conn, "employee_employments")
    finally:
        conn.close()


def test_employee_phase5_employment_api_updates_core_fields(employee_core7_phase5_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase5"}

    with flask_app.test_client() as client:
        _session_admin(client)
        update = client.post(
            "/dashboard/admin/employees/8501/employment",
            json={
                "employment_status": "probation",
                "employment_type": "contract",
                "join_date": "2026-01-01",
                "probation_start_date": "2026-01-01",
                "probation_end_date": "2026-03-31",
                "permanent_date": "2026-04-01",
                "last_working_date": "2026-12-31",
                "exit_reason": "Kontrak selesai",
                "department_name": "Operations",
                "position_name": "Security Guard",
                "job_level_name": "Staff",
                "project_or_division_name": "Project Alpha",
                "work_email": "Phase5.Work@Test.Local",
                "work_phone": "0215555",
            },
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8501/employment").get_json()

    assert update.status_code == 200
    employment = detail["data"]["employment"]
    assert employment["employment_status"] == "probation"
    assert employment["employment_type"] == "contract"
    assert employment["work_email"] == "phase5.work@test.local"
    assert employment["exit_reason"] == "Kontrak selesai"
    assert employment["department_name"] == "Operations"
    assert employment["position_name"] == "Security Guard"
    assert employment["job_level_name"] == "Staff"
    assert employment["project_or_division_name"] == "Project Alpha"
    assert detail["data"]["histories"][0]["change_type"] == "employment_update"


def test_employee_phase5_employment_rejects_invalid_date_order(employee_core7_phase5_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.post(
            "/dashboard/admin/employees/8501/employment",
            json={
                "employment_status": "probation",
                "probation_start_date": "2026-04-01",
                "probation_end_date": "2026-03-31",
            },
            headers={"X-CSRF-Token": "csrf-phase5"},
        )
        payload = response.get_json()

    assert response.status_code == 422
    assert payload["code"] == "employee_validation_error"
    assert payload["details"]["field"] == "probation_end_date"


def test_employee_phase5_contracts_are_repeatable_with_single_active(employee_core7_phase5_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase5"}

    with flask_app.test_client() as client:
        _session_admin(client)
        first = client.post(
            "/dashboard/admin/employees/8501/employment/contracts",
            json={
                "contract_number": "PKWT-001",
                "contract_type": "contract",
                "contract_status": "active",
                "start_date": "2026-01-01",
                "end_date": "2026-06-30",
                "is_active": True,
            },
            headers=headers,
        )
        second = client.post(
            "/dashboard/admin/employees/8501/employment/contracts",
            json={
                "contract_number": "PKWT-002",
                "contract_type": "contract",
                "contract_status": "active",
                "start_date": "2026-07-01",
                "end_date": "2026-12-31",
                "is_active": True,
            },
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8501/employment").get_json()

    assert first.status_code == 201
    assert second.status_code == 201
    contracts = detail["data"]["contracts"]
    assert [item["contract_number"] for item in contracts] == ["PKWT-002", "PKWT-001"]
    assert sum(1 for item in contracts if item["is_active"]) == 1
    assert contracts[0]["is_active"] == 1


def test_employee_phase5_generic_contract_rejects_pkwt_authority(
    employee_core7_phase5_db,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.post(
            "/dashboard/admin/employees/8501/employment/contracts",
            json={
                "contract_number": "PKWT-BYPASS-001",
                "contract_type": " PKWT ",
                "contract_status": "draft",
                "start_date": "2026-01-01",
                "end_date": "2026-12-31",
            },
            headers={"X-CSRF-Token": "csrf-phase5"},
        )

    assert response.status_code == 422
    payload = response.get_json()
    assert payload["code"] == "employee_validation_error"
    assert payload["details"] == {
        "field": "contract_type",
        "code": "PKWT_CANONICAL_SERVICE_REQUIRED",
    }

    conn = sqlite3.connect(employee_core7_phase5_db)
    try:
        count = conn.execute(
            "SELECT COUNT(*) FROM employee_contracts WHERE upper(contract_type) = 'PKWT'"
        ).fetchone()[0]
    finally:
        conn.close()
    assert count == 0
