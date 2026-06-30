import sys
from pathlib import Path
import sqlite3

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


ADMIN_USER_ID = 100


@pytest.fixture()
def theme_db(tmp_path, monkeypatch):
    db_path = tmp_path / "theme.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("UPDATE company_profiles SET is_completed = 1, completed_at = COALESCE(completed_at, '2026-01-01 00:00:00')")
        conn.execute("UPDATE tenant_settings SET company_profile_completed = 1, company_profile_completed_at = COALESCE(company_profile_completed_at, '2026-01-01 00:00:00')")
        conn.commit()
    finally:
        conn.close()
    return db_path


def test_disabled_extra_theme_falls_back_to_dark(theme_db):
    presensi._set_extra_themes_enabled(False)

    assert presensi._enabled_theme_options() == ["dark", "light"]
    assert presensi._normalize_enabled_theme("silver_line") == "dark"
    assert presensi._normalize_enabled_theme("light") == "light"


def test_initial_tenant_admin_uses_light_theme_default(theme_db):
    tenant_id = presensi._provision_tenant(
        "Theme Default Tenant",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="theme-default-tenant",
    )

    admin = presensi._provision_initial_tenant_admin(
        tenant_id,
        presensi.TENANT_ORG_OUTSOURCING,
        "theme-admin@test.local",
        name="Theme Admin",
    )

    conn = sqlite3.connect(theme_db)
    try:
        theme = conn.execute(
            "SELECT theme_preference FROM users WHERE id = ?",
            (admin["id"],),
        ).fetchone()[0]
    finally:
        conn.close()

    assert theme == "light"


def test_admin_dashboard_bootstrap_normalizes_disabled_extra_theme(theme_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-theme-bootstrap")
    presensi._set_extra_themes_enabled(False)
    conn = sqlite3.connect(theme_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, theme_preference, created_at
            ) VALUES (?, 'admin@test.local', 'Admin', 'hr_superadmin',
                'hash', 1, 'pro', 'silver_line', '2026-01-01 00:00:00')
            """,
            (ADMIN_USER_ID,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": ADMIN_USER_ID,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
                "theme": "silver_line",
            }

        response = client.get("/dashboard/admin/")
        html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'var initial = "dark";' in html
    assert 'var enabled = ["dark", "light"];' in html


def test_extra_theme_toggle_enables_all_or_none(theme_db):
    presensi._set_extra_themes_enabled(True)
    assert presensi._enabled_extra_themes() == []

    presensi._set_extra_themes_enabled(False)
    assert presensi._enabled_extra_themes() == []


def test_disabling_extra_themes_clears_saved_extra_preferences(theme_db):
    conn = sqlite3.connect(theme_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, theme_preference, created_at
            ) VALUES (?, 'admin@test.local', 'Admin', 'hr_superadmin',
                'hash', 1, 'pro', 'silver_line', '2026-01-01 00:00:00')
            """,
            (ADMIN_USER_ID,),
        )
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, client_theme, created_at
            ) VALUES (1, 'Client', 'Jakarta', 'hr@client.test', '021',
                'PIC', 'HR', '0812', 'noir_warm', '2026-01-01 00:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    presensi._set_extra_themes_enabled(False)

    conn = sqlite3.connect(theme_db)
    try:
        user_theme = conn.execute("SELECT theme_preference FROM users WHERE id = ?", (ADMIN_USER_ID,)).fetchone()[0]
        client_theme = conn.execute("SELECT client_theme FROM clients WHERE id = 1").fetchone()[0]
    finally:
        conn.close()

    assert user_theme == "dark"
    assert client_theme == "dark"


def test_admin_theme_tab_hidden_when_extra_themes_disabled(theme_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-theme-tab")
    presensi._set_extra_themes_enabled(False)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
            }

        response = client.get("/dashboard/admin/settings?tab=theme")
        assert response.status_code == 200
        html = response.get_data(as_text=True)

    assert "tab=theme" not in html
    assert "name=\"theme_preference\"" not in html


def test_owner_suite_modes_control_global_addons_and_brand(theme_db):
    presensi._set_global_addons([presensi.ADDON_HRIS_PRO])
    assert presensi._owner_suite_mode() == presensi.OWNER_SUITE_PRO
    assert presensi._hris_brand_title() == "HRIS PRO"
    assert presensi._global_addons() == [presensi.ADDON_HRIS_PRO]

    presensi._set_global_addons([presensi.ADDON_HRIS_PRO_PLUS, presensi.ADDON_PATROL, presensi.ADDON_BILLING_ENGINE])
    pro_plus_addons = set(presensi._global_addons())
    assert presensi._owner_suite_mode() == presensi.OWNER_SUITE_PRO_PLUS
    assert presensi._hris_brand_title() == "HRIS PRO + PRO PLUS BUNDLE"
    assert presensi.ADDON_PATROL in pro_plus_addons
    assert presensi.ADDON_BILLING_ENGINE in pro_plus_addons
    assert presensi.ADDON_CONTRACT_MANAGEMENT in pro_plus_addons

    presensi._set_global_addons([presensi.ADDON_ENTERPRISE_TIER])
    enterprise_addons = set(presensi._global_addons())
    assert presensi._owner_suite_mode() == presensi.OWNER_SUITE_ENTERPRISE
    assert presensi._hris_brand_title() == "HRIS ENTERPRISE"
    assert presensi.ADDON_API_ACCESS in enterprise_addons
    assert presensi.ADDON_REPORTING_ADVANCED in enterprise_addons


def test_owner_console_tenant_filter_isolates_runtime_settings(theme_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-owner-tenant-filter")
    tenant_a = presensi._provision_tenant("Tenant Filter A", "outsourcing", slug="tenant-filter-a")
    tenant_b = presensi._provision_tenant("Tenant Filter B", "outsourcing", slug="tenant-filter-b")
    presensi._set_global_addons([presensi.ADDON_HRIS_PRO])
    presensi._set_owner_console_display_settings({"companyLabel": "Global Brand"}, None)
    presensi._set_owner_console_extra_themes_enabled(True, None)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "owner@test.local",
                "role": presensi.OWNER_ROLE_PLATFORM,
                "name": "Owner",
                "tier": "enterprise",
            }
            sess["csrf_token"] = "csrf-owner-tenant-filter"

        update = client.post(
            "/api/owner/addons",
            json={
                "csrf_token": "csrf-owner-tenant-filter",
                "tenant_id": tenant_a,
                "addons": [presensi.ADDON_HRIS_PRO_PLUS, presensi.ADDON_AI],
                "display_settings": {
                    "companyLabel": "Tenant A Brand",
                    "attendanceModes": {"gps_selfie": True, "gps": False, "qr": True},
                },
                "extra_themes_enabled": False,
                "employee_v2_premium_fab_enabled": False,
            },
        )
        tenant_a_payload = client.get(f"/api/owner/addons?tenant_id={tenant_a}").get_json()["data"]
        tenant_b_payload = client.get(f"/api/owner/addons?tenant_id={tenant_b}").get_json()["data"]

    assert update.status_code == 200
    assert tenant_a_payload["tenant_id"] == tenant_a
    assert presensi.ADDON_AI in tenant_a_payload["addons"]
    assert tenant_a_payload["display_settings"]["companyLabel"] == "Tenant A Brand"
    assert tenant_a_payload["extra_themes_enabled"] is False
    assert tenant_a_payload["enabled_extra_themes"] == []
    assert presensi.ADDON_AI not in tenant_b_payload["addons"]
    assert tenant_b_payload["display_settings"]["companyLabel"] == "Global Brand"
    assert tenant_b_payload["enabled_extra_themes"] == presensi.THEME_SETTING_OPTIONS

    with flask_app.test_request_context("/dashboard/admin"):
        presensi.session["user"] = {
            "id": 501,
            "email": "tenant-a@test.local",
            "role": "hr_superadmin",
            "name": "Tenant A",
            "tier": "enterprise",
            "tenant_id": tenant_a,
        }
        assert presensi.ADDON_AI in presensi._global_addons()
        assert presensi._owner_display_settings()["companyLabel"] == "Tenant A Brand"
        assert presensi._enabled_extra_themes() == []

    with flask_app.test_request_context("/dashboard/admin"):
        presensi.session["user"] = {
            "id": 502,
            "email": "tenant-b@test.local",
            "role": "hr_superadmin",
            "name": "Tenant B",
            "tier": "enterprise",
            "tenant_id": tenant_b,
        }
        assert presensi.ADDON_AI not in presensi._global_addons()
        assert presensi._owner_display_settings()["companyLabel"] == "Global Brand"
        assert presensi._enabled_extra_themes() == presensi.THEME_SETTING_OPTIONS


def test_admin_employee_page_hides_addon_nav_when_owner_mode_is_hris_pro(theme_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-employee-nav")
    presensi._set_global_addons([presensi.ADDON_HRIS_PRO])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
            }

        response = client.get("/dashboard/admin/employees")
        assert response.status_code == 200
        html = response.get_data(as_text=True)

    assert 'href="/dashboard/admin/calendar"' not in html
    assert 'href="/dashboard/admin/ai-analysis"' not in html
    assert 'href="/dashboard/admin/billing"' not in html
    assert 'href="/dashboard/admin/contract"' not in html
    assert 'href="/dashboard/admin/payroll"' not in html


def test_hris_pro_without_payroll_addon_blocks_payroll_page(theme_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-hris-pro-no-payroll")
    presensi._set_global_addons([presensi.ADDON_HRIS_PRO])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
            }

        response = client.get("/dashboard/admin/payroll")
        assert response.status_code == 200
        html = response.get_data(as_text=True)

    assert "Aktifkan add-on Payroll" in html


def test_legacy_basic_package_normalizes_to_pro_and_pro_plus_supports_addons(theme_db):
    assert presensi._normalize_client_package("BASIC") == presensi.CLIENT_PACKAGE_PRO
    assert presensi._normalize_client_package(None) == presensi.CLIENT_PACKAGE_PRO
    assert presensi._client_package_supports_custom_addons(presensi.CLIENT_PACKAGE_PRO) is False
    assert presensi._client_package_supports_custom_addons(presensi.CLIENT_PACKAGE_PRO_PLUS) is False
    assert presensi._normalize_communication_tier("basic") == "pro"


def test_hr_settings_users_tab_hides_tier_controls(theme_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-hr-settings-users-no-tier")
    conn = sqlite3.connect(theme_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, created_at
            ) VALUES (?, 'admin@test.local', 'Admin', 'hr_superadmin',
                'hash', 1, 'basic', '2026-01-01 00:00:00')
            """,
            (ADMIN_USER_ID,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": ADMIN_USER_ID,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
            }

        response = client.get("/dashboard/admin/settings?tab=users")
        assert response.status_code == 200
        html = response.get_data(as_text=True)

    assert "<th>Tier</th>" not in html
    assert 'name="tier"' not in html
    assert "user-tier-" not in html
    assert ">Basic<" not in html
    assert ">Pro Plus<" not in html
