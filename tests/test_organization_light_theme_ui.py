from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


def _login_org_admin(client, tenant_id: int = 1):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 1,
            "email": "hr.admin@test.local",
            "name": "HR Superadmin",
            "role": "hr_superadmin",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        session["csrf_token"] = "csrf-org-test-token"


@pytest.fixture()
def org_ui_db(tmp_path, monkeypatch):
    db_path = tmp_path / "organization_ui.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setenv("FLASK_SECRET", "test-secret-org-ui")
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'PT Antigravity Nusantara', 'antigravity-nusantara', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (1, 'hr.admin@test.local', 'HR Superadmin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT INTO clients (id, name, legal_name, address, office_email, office_phone, pic_name, pic_title, pic_phone, tenant_id, is_active, scope_type, is_internal, created_at)
            VALUES (10, 'Client Alpha', 'PT Alpha Jaya', 'Jakarta', 'office@alpha.test', '021-12345', 'Budi', 'Manager', '08123', 1, 1, 'customer', 0, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, client_name, name, timezone, latitude, longitude, radius_meters, is_active, tenant_id, scope_type, is_internal, created_at)
            VALUES (101, 10, 'Client Alpha', 'Site Alpha One', 'Asia/Jakarta', -6.200000, 106.816666, 100, 1, 1, 'operational', 0, CURRENT_TIMESTAMP)
            """
        )
        presensi._ensure_organization_structure_schema(conn)
        conn.commit()
    finally:
        conn.close()

    return db_path


def test_organization_clients_page_combined_and_filtered(org_ui_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_org_admin(client)
        res = client.get("/admin/organization/clients")
        assert res.status_code == 200
        html = res.get_data(as_text=True)

        # 1. Stylesheet
        assert "css/organization_workspace.css" in html

        # 2. Standalone Top Bar Nav
        assert "org-top-nav" in html
        assert "org-nav-btn--clients" in html
        assert "org-nav-btn--locations" in html
        assert "org-nav-btn--structure" in html
        assert "org-nav-btn--company" in html

        # 3. 4-Column KPI Cards
        assert "org-kpi--blue" in html
        assert "org-kpi--green" in html
        assert "org-kpi--amber" in html
        assert "org-kpi--purple" in html

        # 4. Form Tambah Client & Daftar Client digabung pada satu halaman
        assert "panel-add-client" in html
        assert 'id="add-client"' in html
        assert 'org-form-grid--4col' in html
        assert 'id="toggleAddClientBtn"' in html
        assert 'Buka Form' in html
        assert 'name="client_name" placeholder="Contoh: PT Sinar Berkah" required' in html
        assert "panel-client-list" in html
        assert 'id="clientTableBody"' in html

        # 5. Field search & filter pada tabel client
        assert 'id="clientSearchInput"' in html
        assert 'id="clientStatusFilter"' in html
        assert 'id="clientMatchCount"' in html


def test_organization_locations_page_combined_and_filtered(org_ui_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_org_admin(client)
        res = client.get("/admin/organization/locations")
        assert res.status_code == 200
        html = res.get_data(as_text=True)

        # 1. Stylesheet & Top Bar Nav
        assert "css/organization_workspace.css" in html
        assert "org-top-nav" in html

        # 2. 4-Column KPI Cards
        assert "org-kpis" in html
        assert "org-kpi--blue" in html
        assert "org-kpi--green" in html

        # 3. Form Tambah Site & Daftar Site digabung pada satu halaman
        assert "panel-add-site" in html
        assert 'id="add-site"' in html
        assert 'id="toggleAddSiteBtn"' in html
        assert 'Buka Form' in html
        assert 'name="name" placeholder="Nama site" required' in html
        assert "Akses PIC Dashboard Client dikelola dari profil Client" in html
        assert "panel-site-list" in html
        assert 'id="siteTableBody"' in html

        # 4. Filter & Field Search pada tabel project / site
        assert 'id="siteSearchInput"' in html
        assert 'id="siteClientFilter"' in html
        assert 'id="siteStatusFilter"' in html
        assert 'id="siteComplianceFilter"' in html
        assert 'id="siteMatchCount"' in html


def test_client_profile_top_nav_buttons(org_ui_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_org_admin(client)
        res = client.get("/admin/organization/clients/10")
        assert res.status_code == 200
        html = res.get_data(as_text=True)

        # 1. Stylesheet
        assert "css/organization_workspace.css" in html

        # 2. Executive button top bar nav on client profile
        assert "client-profile-tabs" in html
        assert "client-profile-tab-btn" in html
        assert 'data-tab="overview"' in html
        assert 'data-tab="sites"' in html
        assert 'data-tab="assignments"' in html
        assert 'data-tab="contract"' in html
        assert 'data-tab="contacts"' in html


def test_organization_structure_subnav_buttons(org_ui_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_org_admin(client)
        res = client.get("/admin/organization/structure")
        assert res.status_code == 200
        html = res.get_data(as_text=True)

        assert "css/organization_workspace.css" in html
        assert "org-top-nav" in html
        assert "organization-structure-tabs" in html
        assert 'data-org-tab-target="org-units"' in html
        assert 'data-org-tab-target="org-positions"' in html
        assert 'data-org-tab-target="org-levels"' in html
        assert 'data-org-tab-target="org-grades"' in html
        assert 'data-org-tab-target="org-chart"' in html
        assert 'data-org-tab-target="org-certificates"' in html


def test_organization_browser_visual_capture(org_ui_db, tmp_path):
    """Browser verification: Capture visual screenshots in Light Mode."""
    from threading import Thread
    from werkzeug.serving import make_server

    edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if not edge.exists():
        pytest.skip("Edge is unavailable")

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright is unavailable")

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as test_client:
        _login_org_admin(test_client)
        session_cookie = test_client.get_cookie("session")

    server = make_server("127.0.0.1", 0, flask_app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=str(edge), headless=True)
            try:
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                context.add_cookies([{"name": "session", "value": session_cookie.value, "url": f"http://127.0.0.1:{server.server_port}"}])
                page = context.new_page()

                # 1. Clients Page Light Mode
                page.goto(f"http://127.0.0.1:{server.server_port}/admin/organization/clients")
                page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
                assert page.locator(".org-top-nav").is_visible()
                assert page.locator("#panel-add-client").is_visible()
                assert page.locator("#panel-client-list").is_visible()

                # Verify default collapsed state
                assert not page.locator("#client-name").is_visible()
                assert "Buka Form" in page.locator("#toggleAddClientBtn").inner_text()

                # Click to expand
                page.locator("#toggleAddClientBtn").click()
                assert page.locator("#client-name").is_visible()
                assert "Ciutkan Form" in page.locator("#toggleAddClientBtn").inner_text()

                # Verify 4 columns computed on form
                col_count = page.evaluate("() => window.getComputedStyle(document.querySelector('#add-client form')).gridTemplateColumns.split(' ').length")
                assert col_count == 4

                # Click to collapse again
                page.locator("#toggleAddClientBtn").click()
                assert not page.locator("#client-name").is_visible()
                assert "Buka Form" in page.locator("#toggleAddClientBtn").inner_text()

                screenshot_clients = tmp_path / "organization-light-clients.png"
                page.screenshot(path=str(screenshot_clients), full_page=True)
                assert screenshot_clients.exists()

                # 2. Locations / Projects Page Light Mode
                page.goto(f"http://127.0.0.1:{server.server_port}/admin/organization/locations")
                page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
                assert page.locator(".org-top-nav").is_visible()
                assert page.locator("#panel-add-site").is_visible()
                assert page.locator("#panel-site-list").is_visible()

                # Verify default collapsed state
                assert not page.locator("#site-name").is_visible()
                assert "Buka Form" in page.locator("#toggleAddSiteBtn").inner_text()

                # Click to expand
                page.locator("#toggleAddSiteBtn").click()
                assert page.locator("#site-name").is_visible()
                assert "Ciutkan Form" in page.locator("#toggleAddSiteBtn").inner_text()

                # Click to collapse again
                page.locator("#toggleAddSiteBtn").click()
                assert not page.locator("#site-name").is_visible()
                assert "Buka Form" in page.locator("#toggleAddSiteBtn").inner_text()

                screenshot_locations = tmp_path / "organization-light-locations.png"
                page.screenshot(path=str(screenshot_locations), full_page=True)
                assert screenshot_locations.exists()

                # 3. Client Profile Page Light Mode
                page.goto(f"http://127.0.0.1:{server.server_port}/admin/organization/clients/10")
                page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")
                assert page.locator(".client-profile-tabs").is_visible()
                assert page.locator("#tab-overview").is_visible()
                screenshot_profile = tmp_path / "organization-light-profile.png"
                page.screenshot(path=str(screenshot_profile), full_page=True)
                assert screenshot_profile.exists()
            finally:
                browser.close()
    finally:
        server.shutdown()
        thread.join(timeout=5)

