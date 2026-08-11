import io
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def api_access_db(tmp_path, monkeypatch):
    db_path = tmp_path / "api_access.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-api-access")
    monkeypatch.setattr(presensi, "OWNER_ADDON_PASSWORD", "owner-pass")
    presensi._init_db()
    return db_path


def _seed_api_access_data(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, created_at, client_id, site_id
            ) VALUES (70001, 'admin@test.local', 'Admin', 'hr_superadmin',
                'hash', 1, 'enterprise', '2026-01-01 00:00:00', NULL, NULL)
            """
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, created_at, client_id, site_id
            ) VALUES
                (100, 'emp1@acme.test', 'Employee A', 'employee', 'hash', 1, 'basic', '2026-01-01 00:00:00', 1, 1),
                (200, 'emp2@bravo.test', 'Employee B', 'employee', 'hash', 1, 'basic', '2026-01-01 00:00:00', 2, 2)
            """
        )
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES
                (1, 'Acme', 'Jakarta', 'finance@acme.test', '021', 'PIC', 'Finance', '0812', '2026-01-01 00:00:00'),
                (2, 'Bravo', 'Bandung', 'finance@bravo.test', '022', 'PIC', 'Finance', '0813', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, is_active, created_at)
            VALUES
                (1, 1, 'Site A', 1, '2026-01-01 00:00:00'),
                (2, 2, 'Site B', 1, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                employee_user_id, client_id, site_id, start_date, status, created_at
            ) VALUES
                (100, 1, 1, '2026-04-01', 'ACTIVE', '2026-04-01 00:00:00'),
                (200, 2, 2, '2026-04-01', 'ACTIVE', '2026-04-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, created_at
            ) VALUES
                (100, 1, 1, 'Employee A', 'emp1@acme.test', '2026-04-10', '08:00', 'checkin', 'qr', '2026-04-10 08:00:00'),
                (200, 2, 2, 'Employee B', 'emp2@bravo.test', '2026-04-10', '08:00', 'checkin', 'qr', '2026-04-10 08:00:00')
            """
        )
        conn.execute(
            """
            UPDATE company_profiles
            SET is_completed = 1,
                completed_at = COALESCE(completed_at, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0,
                company_profile_completed = 1,
                company_profile_completed_at = COALESCE(
                    company_profile_completed_at,
                    '2026-01-01 00:00:00'
                )
            """
        )
        conn.commit()
    finally:
        conn.close()


def _admin_session(client) -> None:
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 70001,
            "email": "admin@test.local",
            "role": "hr_superadmin",
            "name": "Admin",
            "tier": "enterprise",
        }
        sess["csrf_token"] = "csrf-test-token"


def _owner_session(client) -> None:
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 0,
            "email": "owner@test.local",
            "role": "platform_owner",
            "name": "Owner",
            "tier": "enterprise",
        }
        sess["csrf_token"] = "csrf-test-token"


def test_owner_api_access_toggle_requires_platform_owner_role(api_access_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"

        locked = client.get("/api/owner/addons")
        assert locked.status_code == 403

        verified = client.post(
            "/api/owner/addons/verify",
            json={"password": "owner-pass"},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert verified.status_code == 404

        blocked = client.post(
            "/api/owner/addons",
            json={"addons": [presensi.ADDON_API_ACCESS]},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert blocked.status_code == 403

        _owner_session(client)

        enabled = client.post(
            "/api/owner/addons",
            json={"addons": [presensi.ADDON_API_ACCESS]},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert enabled.status_code == 200
        assert presensi.ADDON_API_ACCESS in enabled.get_json()["data"]["addons"]

        disabled = client.post(
            "/api/owner/addons",
            json={"addons": []},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert disabled.status_code == 200
        assert presensi.ADDON_API_ACCESS not in disabled.get_json()["data"]["addons"]


def test_platform_owner_login_opens_owner_console(api_access_db):
    presensi._create_user(
        name="Owner",
        email="owner@test.local",
        role=presensi.OWNER_ROLE_PLATFORM,
        password="owner-pass-123",
        tier="enterprise",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        login = client.post(
            "/api/auth/login",
            json={
                "login_type": "email",
                "identifier": "owner@test.local",
                "password": "owner-pass-123",
            },
        )
        assert login.status_code == 200
        assert login.get_json()["next_url"] == "/dashboard/owner"

        page = client.get("/dashboard/owner")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "Owner Console" in html
        assert "Tool Builder" in html
        assert 'data-owner-save-addons' in html
        assert 'data-owner-suite-label' in html
        assert 'data-owner-tool-count' in html


def test_owner_tool_builder_shows_package_bundle_addon_taxonomy(api_access_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)
        page = client.get("/dashboard/owner")

    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Package baseline" in html
    assert "Pro Plus Bundle" in html
    assert "Enabled by bundle" in html
    assert "Optional add-on" in html
    assert "Enterprise only" in html
    assert "Policy-gated" in html
    assert 'data-owner-tool-status' in html
    assert 'data-owner-tool-type="bundle"' in html
    assert 'data-owner-tool-type="enterprise_addon"' in html


def test_owner_tool_builder_blocks_enterprise_addon_for_non_eligible_tenant(api_access_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Tool Builder Single",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)
        context_response = client.get(f"/api/owner/addons?tenant_id={tenant_id}")
        response = client.post(
            "/api/owner/addons",
            json={
                "tenant_id": tenant_id,
                "addons": [presensi.ADDON_HRIS_PRO, presensi.ADDON_PATROL],
            },
            headers={"X-CSRF-Token": "csrf-test-token"},
        )

    assert context_response.status_code == 200
    tool_context = context_response.get_json()["data"]["tool_builder_context"]
    assert tool_context["tools"][presensi.ADDON_PATROL]["disabled"] is True
    assert tool_context["tools"][presensi.ADDON_PATROL]["reason"] == "not_eligible_for_organization_type"
    assert response.status_code == 422
    assert response.get_json()["reason"] == "not_eligible_for_organization_type"


def test_owner_tool_builder_blocks_changes_when_subscription_disabled(api_access_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Tool Builder Suspended",
        organization_type=presensi.TENANT_ORG_MULTI_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
    )["tenant_id"]
    subscription = presensi._get_current_tenant_subscription(tenant_id)
    assert subscription is not None
    presensi._set_tenant_subscription_status(int(subscription["id"]), presensi.SUBSCRIPTION_STATUS_SUSPENDED)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)
        context_response = client.get(f"/api/owner/addons?tenant_id={tenant_id}")
        response = client.post(
            "/api/owner/addons",
            json={
                "tenant_id": tenant_id,
                "addons": [presensi.ADDON_HRIS_PRO_PLUS, presensi.ADDON_REPORTING_ADVANCED],
            },
            headers={"X-CSRF-Token": "csrf-test-token"},
        )

    assert context_response.status_code == 200
    tool_context = context_response.get_json()["data"]["tool_builder_context"]
    assert tool_context["tools"][presensi.ADDON_REPORTING_ADVANCED]["disabled"] is True
    assert tool_context["tools"][presensi.ADDON_REPORTING_ADVANCED]["reason"] == "disabled_by_subscription_status"
    assert response.status_code == 422
    assert response.get_json()["reason"] == "disabled_by_subscription_status"


def test_owner_credential_modal_is_removed_from_landing(api_access_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        page = client.get("/")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "ownerAddonOpen" not in html
        assert "ownerAddonModal" not in html
        assert "data-owner-addon" not in html


def test_platform_owner_can_update_owner_settings_without_modal_unlock(api_access_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)

        locked_style_response = client.get("/api/owner/addons")
        assert locked_style_response.status_code == 200
        assert locked_style_response.get_json()["data"]["unlocked"] is True

        response = client.post(
            "/api/owner/addons",
            json={
                "addons": [presensi.ADDON_HRIS_PRO_PLUS, presensi.ADDON_PATROL],
                "display_settings": {
                    "logo": True,
                    "label": True,
                    "clock": True,
                    "notice": False,
                    "invite": True,
                    "heroCircles": True,
                    "formCircles": False,
                    "lockCircles": False,
                    "companyLabel": "Owner Console Brand",
                    "primaryKey": "email",
                    "attendanceModes": {
                        "gps_selfie": False,
                        "gps": True,
                        "qr": False,
                    },
                },
            },
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert response.status_code == 200
        data = response.get_json()["data"]
        assert presensi.ADDON_PATROL in data["addons"]
        assert data["display_settings"]["companyLabel"] == "Owner Console Brand"
        assert data["display_settings"]["logoUrl"] == "/static/img/gmi_logo.gif"
        assert data["display_settings"]["primaryKey"] == "email"
        assert presensi._attendance_owner_method_override() == "gps"


def test_platform_owner_can_upload_login_logo(api_access_db, monkeypatch):
    monkeypatch.setattr(
        presensi,
        "_save_upload",
        lambda file_obj, subdir, max_size: "uploads/branding/login-logo.png",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)

        response = client.post(
            "/api/owner/login-logo",
            data={
                "csrf_token": "csrf-test-token",
                "logo": (io.BytesIO(b"fake-image"), "login-logo.png"),
            },
            content_type="multipart/form-data",
            headers={"X-CSRF-Token": "csrf-test-token"},
        )

    assert response.status_code == 200
    data = response.get_json()["data"]
    assert data["logo_url"].startswith("/uploads/branding/login-logo.png?v=")
    assert data["display_settings"]["logo"] is True
    assert data["display_settings"]["logoUrl"].startswith("/uploads/branding/login-logo.png?v=")


def test_owner_toggle_keeps_other_global_addons_when_api_access_changes(api_access_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)

        client.post(
            "/api/owner/addons",
            json={"addons": [presensi.ADDON_PATROL, presensi.ADDON_API_ACCESS]},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        response = client.post(
            "/api/owner/addons",
            json={"addons": [presensi.ADDON_PATROL]},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert response.status_code == 200
        saved = set(response.get_json()["data"]["addons"])
        assert presensi.ADDON_PATROL in saved
        assert presensi.ADDON_API_ACCESS not in saved


def test_owner_employee_v2_premium_fab_toggle_persists(api_access_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)

        current = client.get("/api/owner/addons")
        assert current.status_code == 200
        current_data = current.get_json()["data"]
        tenant_id = current_data["tenant_id"]
        assert current_data["employee_v2_premium_fab_enabled"] is True

        disabled = client.post(
            "/api/owner/addons",
            json={"employee_v2_premium_fab_enabled": False},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert disabled.status_code == 200
        assert disabled.get_json()["data"]["employee_v2_premium_fab_enabled"] is False
        assert presensi._owner_console_premium_fab_enabled(tenant_id) is False

        enabled = client.post(
            "/api/owner/addons",
            json={"employee_v2_premium_fab_enabled": True},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert enabled.status_code == 200
        assert enabled.get_json()["data"]["employee_v2_premium_fab_enabled"] is True
        assert presensi._owner_console_premium_fab_enabled(tenant_id) is True


def test_owner_display_settings_persist_for_target_tenant_and_bump_revision(api_access_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_session(client)

        initial = client.get("/api/owner/display-settings")
        assert initial.status_code == 200
        initial_data = initial.get_json()["data"]
        assert initial_data["display_settings"]["logo"] is True
        revision_before = initial_data["settings_revision"]

        response = client.post(
            "/api/owner/addons",
            json={
                "display_settings": {
                    "logo": False,
                    "label": True,
                    "clock": False,
                    "notice": True,
                    "invite": True,
                    "heroCircles": False,
                    "formCircles": True,
                    "lockCircles": True,
                    "companyLabel": "ACME Security",
                    "primaryKey": "phone",
                    "attendanceModes": {
                        "gps_selfie": False,
                        "gps": False,
                        "qr": True,
                    },
                }
            },
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert response.status_code == 200
        data = response.get_json()["data"]
        saved = data["display_settings"]
        assert saved["logo"] is False
        assert saved["clock"] is False
        assert saved["notice"] is True
        assert saved["companyLabel"] == "ACME Security"
        assert saved["primaryKey"] == "phone"
        assert saved["attendanceModes"] == {
            "gps_selfie": False,
            "gps": False,
            "qr": True,
        }
        assert data["settings_revision"] != revision_before
        tenant_settings = presensi._owner_console_display_settings(data["tenant_id"])
        assert tenant_settings["companyLabel"] == "ACME Security"
        assert presensi._owner_display_effective_attendance_method(tenant_settings) == "qr"

        state = client.get("/api/app/settings-revision")
        assert state.status_code == 200
        assert state.get_json()["data"]["revision"] == data["settings_revision"]


def test_enterprise_bundle_auto_enables_all_owner_addons(api_access_db):
    presensi._set_global_addons([presensi.ADDON_ENTERPRISE_TIER])

    saved = set(presensi._global_addons())
    assert presensi.ADDON_ENTERPRISE_TIER in saved
    assert presensi.ADDON_API_ACCESS in saved
    assert presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE in saved
    assert presensi.ADDON_REPORTING_ADVANCED in saved
    assert presensi.ADDON_BILLING_ENGINE in saved
    assert presensi.ADDON_CONTRACT_MANAGEMENT in saved


def test_client_subscription_update_no_longer_persists_client_addons(api_access_db):
    _seed_api_access_data(api_access_db)
    presensi._set_global_addons([presensi.ADDON_API_ACCESS])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _admin_session(client)
        response = client.post(
            "/dashboard/admin/settings/subscription/update",
            data={
                "csrf_token": "csrf-test-token",
                "client_id": "1",
                "package_type": "ENTERPRISE",
                "addons": [presensi.ADDON_API_ACCESS, presensi.ADDON_BILLING_ENGINE],
            },
        )
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/dashboard/admin/settings?tab=addons")
        assert presensi._list_client_addons(1) == []
        assert presensi._get_client_package(1) == presensi.CLIENT_PACKAGE_PRO


def test_api_key_auth_is_disabled_but_session_api_can_use_owner_addon(api_access_db):
    _seed_api_access_data(api_access_db)
    presensi._set_global_addons([presensi.ADDON_API_ACCESS])
    _, plain_token = presensi._generate_client_api_token(1, "Legacy Integration")

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        token_response = client.get(
            "/api/v1/attendance?client_id=1&from=2026-04-10&to=2026-04-10",
            headers={"X-API-Key": plain_token},
        )
        assert token_response.status_code == 401

        _admin_session(client)
        session_response = client.get(
            "/api/v1/attendance?client_id=1&site_id=1&employee_email=emp1@acme.test&from=2026-04-10&to=2026-04-10",
        )
        assert session_response.status_code == 200
        payload = session_response.get_json()["data"]
        assert payload["client_id"] == 1
        assert payload["site_id"] == 1
        assert len(payload["records"]) == 1


def test_api_access_site_scope_does_not_leak_other_client_site(api_access_db):
    _seed_api_access_data(api_access_db)
    presensi._set_global_addons([presensi.ADDON_API_ACCESS])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _admin_session(client)
        blocked = client.get(
            "/api/v1/attendance?client_id=1&site_id=2&from=2026-04-10&to=2026-04-10",
        )
        assert blocked.status_code == 400


def test_api_access_token_management_routes_are_disabled(api_access_db):
    _seed_api_access_data(api_access_db)
    presensi._set_global_addons([presensi.ADDON_API_ACCESS])
    token_row, _ = presensi._generate_client_api_token(1, "Legacy Integration")

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _admin_session(client)
        create = client.post(
            "/dashboard/admin/settings/subscription/1/api-access/token",
            data={"csrf_token": "csrf-test-token"},
        )
        revoke = client.post(
            f"/dashboard/admin/settings/subscription/1/api-access/token/{token_row['id']}/revoke",
            data={"csrf_token": "csrf-test-token"},
        )
        assert create.status_code == 302
        assert revoke.status_code == 302
        assert create.headers["Location"].endswith("/dashboard/admin/settings?tab=addons")
        assert revoke.headers["Location"].endswith("/dashboard/admin/settings?tab=addons")

    assert presensi._list_api_client_tokens(1)


def test_retired_subscription_tab_falls_back_to_users(api_access_db):
    _seed_api_access_data(api_access_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _admin_session(client)
        response = client.get("/dashboard/admin/settings?tab=subscription")
        assert response.status_code == 200
        html = response.get_data(as_text=True)

    assert "Add User" in html
    assert "subscription-shell" not in html


def test_api_access_migration_is_safe_to_rerun(api_access_db):
    _seed_api_access_data(api_access_db)
    presensi._set_global_addons([presensi.ADDON_API_ACCESS])
    token_row, plain_token = presensi._generate_client_api_token(1, "ERP Integration")

    presensi._init_db()
    presensi._init_db()

    assert presensi._list_client_addons(1) == []
    tokens = presensi._list_api_client_tokens(1, include_revoked=True)
    assert len(tokens) == 1
    assert tokens[0]["id"] == token_row["id"]
    assert presensi._api_access_token_lookup(plain_token)["id"] == token_row["id"]
