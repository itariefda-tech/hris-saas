from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from test_employee_movement_status_rehire_phase4 import _session_user, movement_phase4_db

ROOT = Path(__file__).resolve().parents[1]


def test_employee_movement_css_conforms_to_modern_light_theme():
    css_content = (ROOT / "static" / "css" / "employee_movement_status.css").read_text(encoding="utf-8")

    # Tokens & Light Mode Variables
    assert "--mov-primary: #2563eb;" in css_content
    assert "--mov-primary-gradient: linear-gradient(135deg, #2563eb, #1d4ed8);" in css_content
    assert "--mov-bg-surface: linear-gradient(145deg, #ffffff 0%, #f8fafc 100%);" in css_content
    assert "--mov-kpi-1: linear-gradient(90deg, #3b82f6, #60a5fa);" in css_content
    assert "--mov-kpi-green: linear-gradient(90deg, #10b981, #34d399);" in css_content

    # KPI 4-Column Grid
    assert ".movement-kpis" in css_content
    assert "grid-template-columns: repeat(4, minmax(0, 1fr));" in css_content
    assert ".movement-kpi" in css_content
    assert "border-radius: 16px;" in css_content
    assert ".movement-kpi--blue::before" in css_content
    assert ".movement-kpi--indigo::before" in css_content
    assert ".movement-kpi--amber::before" in css_content
    assert ".movement-kpi--purple::before" in css_content

    # Top Bar Nav Buttons
    assert ".movement-top-nav" in css_content
    assert ".movement-nav-btn" in css_content
    assert ".movement-nav-btn--create" in css_content
    assert ".movement-nav-btn--list" in css_content
    assert ".movement-nav-btn--reprimand" in css_content
    assert ".movement-nav-btn--resign" in css_content
    assert ".movement-nav-btn--rehire" in css_content

    # Thematic Decorative Panel Headers
    assert ".movement-panel-head" in css_content
    assert ".movement-panel-head--blue" in css_content
    assert ".movement-panel-head--indigo" in css_content
    assert ".movement-panel-head--amber" in css_content
    assert ".movement-panel-head--rose" in css_content
    assert ".movement-panel-head--emerald" in css_content

    # Form Controls & Table Wraps
    assert "height: 40px;" in css_content
    assert "border-radius: 10px;" in css_content
    assert ".movement-table-wrap" in css_content
    assert "border-radius: 14px;" in css_content


def test_movement_template_has_kpis_top_nav_and_thematic_headers():
    template = (ROOT / "templates" / "dashboard" / "employees" / "movement_status.html").read_text(encoding="utf-8")
    reprimand_template = (ROOT / "templates" / "dashboard" / "employees" / "_reprimand_panel.html").read_text(encoding="utf-8")

    # KPI Summary Cards
    assert 'class="movement-kpis"' in template
    assert 'class="movement-kpi movement-kpi--blue"' in template
    assert 'class="movement-kpi movement-kpi--indigo"' in template
    assert 'class="movement-kpi movement-kpi--amber"' in template
    assert 'class="movement-kpi movement-kpi--purple"' in template

    # Menu Button Top Bar Nav
    assert 'class="tabs hr-binder-tabs movement-top-nav"' in template
    assert 'class="tab-btn hr-binder-tab movement-nav-btn movement-nav-btn--create' in template
    assert 'class="tab-btn hr-binder-tab movement-nav-btn movement-nav-btn--list' in template
    assert 'class="tab-btn hr-binder-tab movement-nav-btn movement-nav-btn--reprimand' in template
    assert 'class="tab-btn hr-binder-tab movement-nav-btn movement-nav-btn--resign' in template
    assert 'class="tab-btn hr-binder-tab movement-nav-btn movement-nav-btn--rehire' in template

    # Decorative Thematic Headers
    assert 'movement-panel-head movement-panel-head--blue' in template
    assert 'movement-panel-head movement-panel-head--indigo' in template
    assert 'movement-panel-head movement-panel-head--rose' in template
    assert 'movement-panel-head movement-panel-head--emerald' in template
    assert 'movement-panel-head movement-panel-head--amber' in reprimand_template

    # Top Shared Project Scope Filter
    assert 'project_scope_filter' in template
    assert 'id="movementProjectScopeFilterForm"' in template
    assert 'select_id="movement-project-scope-filter"' in template

    # Redundant Site Filter dropdown removed from list movement filter form
    list_filter_form = template.split("data-movement-filter-form", 1)[1].split("</form>", 1)[0]
    assert '<select class="input" name="site_id">' not in list_filter_form


def test_movement_page_renders_with_light_theme_elements(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client)
        resp = client.get("/dashboard/admin/employees/movement-status")
        assert resp.status_code == 200
        html = resp.get_data(as_text=True)

        assert "Total Movement" in html
        assert "Rehire Requests" in html
        assert "Surat Peringatan" in html
        assert "Eligible Employees" in html
        assert 'movement-top-nav' in html
        assert 'movement-nav-btn--create' in html
        assert 'movement-nav-btn--list' in html
        assert 'movement-panel-head--blue' in html
        assert 'movementProjectScopeFilterForm' in html
        assert 'movement-project-scope-filter' in html


def test_movement_browser_visual_interaction(movement_phase4_db, tmp_path):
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
        _session_user(test_client)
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

                # Open page in Light Mode
                page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/admin/employees/movement-status")
                page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")

                # Verify Top Project Scope Filter
                assert page.locator(".movement-project-filter-card").is_visible()
                assert page.locator("#movement-project-scope-filter").is_visible()

                # Verify KPI summary cards
                assert page.locator(".movement-kpis").is_visible()
                assert page.locator(".movement-kpi--blue").is_visible()
                assert page.locator(".movement-kpi--indigo").is_visible()
                assert page.locator(".movement-kpi--amber").is_visible()
                assert page.locator(".movement-kpi--purple").is_visible()

                # Verify top bar navigation
                assert page.locator(".movement-top-nav").is_visible()
                assert page.locator("[data-movement-parent-tab='create']").is_visible()
                assert page.locator("#movement-parent-panel-create").is_visible()

                # Capture create panel screenshot
                screenshot_create = tmp_path / "movement-light-create.png"
                page.screenshot(path=str(screenshot_create), full_page=True)
                assert screenshot_create.exists()

                # Click List tab (02)
                page.locator("[data-movement-parent-tab='list']").click()
                assert page.locator("#movement-parent-panel-list").is_visible()
                assert not page.locator("#movement-parent-panel-create").is_visible()
                assert page.locator(".movement-panel-head--indigo").is_visible()

                # Click Reprimand tab (03)
                page.locator("[data-movement-parent-tab='reprimand']").click()
                assert page.locator("#movement-parent-panel-reprimand").is_visible()
                assert not page.locator("#movement-parent-panel-list").is_visible()
                assert page.locator(".movement-panel-head--amber").is_visible()

                # Click Resign tab (04)
                page.locator("[data-movement-parent-tab='resign']").click()
                assert page.locator("#movement-parent-panel-resign").is_visible()
                assert not page.locator("#movement-parent-panel-reprimand").is_visible()
                assert page.locator(".movement-panel-head--rose").is_visible()

                # Click Rehire tab (05)
                page.locator("[data-movement-parent-tab='rehire']").click()
                assert page.locator("#movement-parent-panel-rehire").is_visible()
                assert not page.locator("#movement-parent-panel-resign").is_visible()
                assert page.locator(".movement-panel-head--emerald").is_visible()

                # Capture rehire screenshot
                screenshot_rehire = tmp_path / "movement-light-rehire.png"
                page.screenshot(path=str(screenshot_rehire), full_page=True)
                assert screenshot_rehire.exists()
            finally:
                browser.close()
    finally:
        server.shutdown()


