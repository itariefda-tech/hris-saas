import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def employee_core7_phase9_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_core7_phase9.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-core7-phase9")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Phase 9 Tenant', 'phase-9-tenant', 'outsourcing_workforce', 'active', '2026-07-11 08:00:00')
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
                1, 'Phase 9 Tenant', 'Phase 9 Tenant Legal', 'Jl Tenant', 'Tower 9',
                'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria', '12140',
                'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Phase 9',
                'pic.phase9@test.local', 'PIC Phase 9', 'HR Manager', 1,
                '2026-07-11 08:00:00', '2026-07-11 08:00:00', '2026-07-11 08:00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (890, 'phase9.admin@test.local', 'Phase 9 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, '2026-07-11 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, is_active,
                created_at, tenant_id, employee_number, status_nikah
            ) VALUES (
                8901, 'EMP-P9', 'Phase Nine', 'phase9@test.local',
                '0812999999', 'Jl Phase 9', 'Laki-laki', 1,
                '2026-07-11 08:00:00', 1, 'EMP-P9', 'Belum Menikah'
            )
            """
        )
        presensi._ensure_employee_core7_phase9_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _session_admin(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 890,
            "email": "phase9.admin@test.local",
            "role": "hr_superadmin",
            "name": "Phase 9 Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        sess["csrf_token"] = "csrf-phase9"


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_employee_phase9_schema_and_admin_page_expose_additional_tab(employee_core7_phase9_db):
    conn = sqlite3.connect(employee_core7_phase9_db)
    conn.row_factory = sqlite3.Row
    try:
        assert {"shirt_size", "height_cm", "internal_hr_notes"} <= _columns(conn, "employee_additional_profiles")
        assert {"allergy_notes", "medical_clearance_status"} <= _columns(conn, "employee_medical_notes")
        assert {"skill_name", "skill_level", "sort_order"} <= _columns(conn, "employee_skills")
        assert {"language_name", "language_level", "sort_order"} <= _columns(conn, "employee_languages")
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_admin(client)
        response = client.get("/dashboard/admin/employees/8901?tab=additional-information")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-tab="additional-information"' in html
    assert 'data-action-profile="/dashboard/admin/employees/8901/additional-info/profile"' in html
    assert 'data-action-skill="/dashboard/admin/employees/8901/additional-info/skill"' in html


def test_employee_phase9_additional_profile_medical_and_restricted_masking(employee_core7_phase9_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase9"}

    with flask_app.test_client() as client:
        _session_admin(client)
        profile = client.post(
            "/dashboard/admin/employees/8901/additional-info/profile",
            json={
                "shirt_size": "L",
                "pants_size": "32",
                "height_cm": 175.5,
                "weight_kg": 70.2,
                "general_notes": "General note",
                "internal_hr_notes": "Sensitive HR note",
            },
            headers=headers,
        )
        medical = client.post(
            "/dashboard/admin/employees/8901/additional-info/medical",
            json={
                "allergy_notes": "Peanut",
                "medical_condition_notes": "Restricted condition",
                "last_medical_check_date": "2026-01-01",
                "medical_clearance_status": "fit_with_restriction",
            },
            headers=headers,
        )
        masked = client.get("/dashboard/admin/employees/8901/additional-info").get_json()
        revealed = client.get("/dashboard/admin/employees/8901/additional-info?reveal_sensitive=1").get_json()

    assert profile.status_code == 200
    assert medical.status_code == 200
    assert masked["data"]["profile"]["internal_hr_notes"] == "[restricted]"
    assert "allergy_notes" not in masked["data"]["medical"]
    assert masked["data"]["medical"]["restricted"] is True
    assert revealed["data"]["profile"]["internal_hr_notes"] == "Sensitive HR note"
    assert revealed["data"]["medical"]["allergy_notes"] == "Peanut"


def test_employee_phase9_skills_languages_archive_and_validation(employee_core7_phase9_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase9"}

    with flask_app.test_client() as client:
        _session_admin(client)
        invalid_physical = client.post(
            "/dashboard/admin/employees/8901/additional-info/profile",
            json={"height_cm": -1},
            headers=headers,
        )
        skill = client.post(
            "/dashboard/admin/employees/8901/additional-info/skill",
            json={"skill_name": "Patrol", "skill_level": "advanced"},
            headers=headers,
        )
        language = client.post(
            "/dashboard/admin/employees/8901/additional-info/language",
            json={"language_name": "English", "language_level": "intermediate"},
            headers=headers,
        )
        skill_id = skill.get_json()["data"]["id"]
        archive = client.post(
            f"/dashboard/admin/employees/8901/additional-info/skill/{skill_id}/archive",
            json={"reason": "test archive"},
            headers=headers,
        )
        detail = client.get("/dashboard/admin/employees/8901/additional-info").get_json()

    assert invalid_physical.status_code == 422
    assert skill.status_code == 201
    assert language.status_code == 201
    assert archive.status_code == 200
    assert detail["data"]["skills"] == []
    assert detail["data"]["languages"][0]["language_name"] == "English"
