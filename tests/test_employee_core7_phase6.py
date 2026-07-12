import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def employee_core7_phase6_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase6.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase6")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Phase 6 Tenant', 'phase-6-tenant', 'outsourcing_workforce', 'active', '2026-07-10 08:00:00')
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
                1, 'Phase 6 Tenant', 'Phase 6 Tenant Legal', 'Jl Tenant', 'Tower 6',
                'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria', '12140',
                'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 6',
                'pic.phase6@test.local', 'PIC Phase 6', 'HR Manager', 1,
                '2026-07-10 08:00:00', '2026-07-10 08:00:00', '2026-07-10 08:00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (860, 'phase6.admin@test.local', 'Phase 6 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-07-10 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, is_active,
                created_at, tenant_id, employee_number, status_nikah
            ) VALUES (
                8601, 'EMP-P6', 'Phase Six', 'phase6@test.local',
                '0812666666', 'Jl Phase 6', 'Laki-laki', 1,
                '2026-07-10 08:00:00', 1, 'EMP-P6', 'Belum Menikah'
            )
            """
        )
        presensi._ensure_employee_core7_phase6_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_admin(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 860,
            "email": "phase6.admin@test.local",
            "role": "hr_superadmin",
            "name": "Phase 6 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase6"


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_employee_phase6_schema_and_admin_page_expose_education_tab(employee_core7_phase6_db):
    conn = sqlite3.connect(employee_core7_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        assert {"institution_name", "document_id", "sort_order", "deleted_at"} <= _columns(conn, "employee_educations")
        assert {"company_name", "is_current", "document_id", "sort_order"} <= _columns(conn, "employee_work_experiences")
        assert {"certification_name", "expiry_date", "document_id", "sort_order"} <= _columns(conn, "employee_certifications")
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/8601?tab=education-experience")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-tab="education-experience"' in html
    assert 'data-action-education="/dashboard/admin/employees/8601/education-experience/education"' in html
    assert 'data-action-certification="/dashboard/admin/employees/8601/education-experience/certification"' in html


def test_employee_phase6_create_update_archive_repeatable_records(employee_core7_phase6_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase6"}

    with flask_app.test_client() as client:
        _session_admin(client)
        education = client.post(
            "/dashboard/admin/employees/8601/education-experience/education",
            json={
                "education_level": "S1",
                "institution_name": "Universitas Phase 6",
                "major": "Information Systems",
                "start_year": 2014,
                "graduation_year": 2018,
                "document_id": 10,
                "sort_order": 1,
            },
            headers=headers,
        )
        education_id = education.get_json()["data"]["id"]
        update = client.post(
            f"/dashboard/admin/employees/8601/education-experience/education/{education_id}",
            json={
                "education_level": "S1",
                "institution_name": "Universitas Phase 6 Updated",
                "major": "Information Systems",
                "start_year": 2014,
                "graduation_year": 2018,
                "document_id": 11,
                "sort_order": 0,
            },
            headers=headers,
        )
        experience = client.post(
            "/dashboard/admin/employees/8601/education-experience/experience",
            json={
                "company_name": "Phase 6 Company",
                "position_name": "HR Analyst",
                "start_date": "2020-01-01",
                "end_date": "2022-01-01",
                "sort_order": 0,
            },
            headers=headers,
        )
        certification = client.post(
            "/dashboard/admin/employees/8601/education-experience/certification",
            json={
                "certification_name": "Phase 6 Certification",
                "issuing_organization": "Phase Org",
                "issue_date": "2024-01-01",
                "expiry_date": "2027-01-01",
                "document_id": 12,
            },
            headers=headers,
        )
        archive = client.post(
            f"/dashboard/admin/employees/8601/education-experience/education/{education_id}/archive",
            json={"reason": "test archive"},
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8601/education-experience").get_json()

    assert education.status_code == 201
    assert update.status_code == 200
    assert experience.status_code == 201
    assert certification.status_code == 201
    assert archive.status_code == 200
    assert detail["data"]["educations"] == []
    assert detail["data"]["experiences"][0]["company_name"] == "Phase 6 Company"
    assert detail["data"]["certifications"][0]["expiry_date"] == "2027-01-01"


def test_employee_phase6_validation_rejects_invalid_ranges(employee_core7_phase6_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase6"}

    with flask_app.test_client() as client:
        _session_admin(client)
        education = client.post(
            "/dashboard/admin/employees/8601/education-experience/education",
            json={"institution_name": "Bad Years", "start_year": 2025, "graduation_year": 2020},
            headers=headers,
        )
        experience = client.post(
            "/dashboard/admin/employees/8601/education-experience/experience",
            json={"company_name": "Bad Dates", "start_date": "2024-01-02", "end_date": "2024-01-01"},
            headers=headers,
        )
        certification = client.post(
            "/dashboard/admin/employees/8601/education-experience/certification",
            json={"certification_name": "Bad Expiry", "issue_date": "2025-01-01", "expiry_date": "2024-01-01"},
            headers=headers,
        )

    assert education.status_code == 422
    assert experience.status_code == 422
    assert certification.status_code == 422
