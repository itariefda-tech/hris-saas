from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_operational_communication import _seed_communication_data, _enable_communication_stack, _admin_session


def test_communication_light_theme_and_hierarchy_structure(tmp_path, monkeypatch):
    """Verify that Communication workspace complies with AGENTS.md light mode standard and panel hierarchy."""
    db_path = tmp_path / "communication_ui.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-communication-ui")
    presensi._init_db()
    _seed_communication_data(db_path)
    _enable_communication_stack()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _admin_session(client)
        res = client.get("/dashboard/admin/communication?communication_site_id=1")
        assert res.status_code == 200
        html = res.get_data(as_text=True)

        # 1. CSS Stylesheet inclusion
        assert "css/communication_workspace.css" in html
        assert "css/work_rules_workspace.css" in html

        # 2. Shared Project Filter (matches Attendance Live Report)
        assert "project-scope-card" in html
        assert "comm-project-filter-panel" in html
        assert "attendance-scope-card" in html
        assert "Lokasi Operasional / Project Scope" in html
        assert 'id="communication-project-filter"' in html
        assert 'name="site_id"' in html
        assert "data-communication-project-filter" in html
        # Matches Attendance Live Report: no visible "Project" label before dropdown
        assert '<label class="label" for="communication-project-filter">Project</label>' not in html
        assert '<label class="sr-only" for="communication-project-filter">Project</label>' in html

        # 3. Hierarchy Check: Top Filter -> Standalone Tabs -> Content Panels
        idx_filter = html.index("comm-project-filter-panel")
        idx_tabs = html.index('aria-label="Communication Sections"')
        idx_kpis = html.index("comm-kpis")
        idx_panels = html.index("comm-main")
        assert idx_filter < idx_tabs < idx_kpis < idx_panels

        # 4. 4-Column Executive KPI Cards with Colored Accent Strips
        assert "comm-kpi--blue" in html
        assert "comm-kpi--amber" in html
        assert "comm-kpi--green" in html
        assert "comm-kpi--purple" in html
        assert "Announcement Aktif" in html
        assert "Incident Terbaru" in html
        assert "Aktivitas Chat" in html
        assert "Audit Trail" in html

        # 5. Executive Panel Cards with Colored Headers
        assert "exec-card__header--blue" in html
        assert "exec-card__header--green" in html
        assert "exec-card__header--purple" in html
        assert "exec-card__header--amber" in html


def test_communication_light_theme_browser_visual_capture(tmp_path, monkeypatch):
    """Browser verification: Capture visual screenshot of the modernized light mode communication page."""
    from threading import Thread
    from werkzeug.serving import make_server

    db_path = tmp_path / "comm_browser.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-comm-browser")
    presensi._init_db()
    _seed_communication_data(db_path)
    _enable_communication_stack()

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
        _admin_session(test_client)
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

                # Step 1: Open Communication page in Light Mode
                page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/admin/communication")
                page.evaluate("document.documentElement.setAttribute('data-theme', 'light')")

                # Verify KPI metrics exist and are visible
                assert page.locator(".comm-kpis").is_visible()
                assert page.locator(".comm-project-filter-panel").is_visible()
                assert page.locator(".comm-tabs-header").is_visible()

                # Step 2: Capture Tab 1 (Announcement) in Light Mode
                screenshot_path = tmp_path / "communication-light-theme-announcement.png"
                page.screenshot(path=str(screenshot_path), full_page=True)
                assert screenshot_path.exists()

                # Step 3: Switch to Live Chat tab
                page.locator("[data-communication-tab='chat']").click()
                page.wait_for_timeout(300)
                screenshot_chat = tmp_path / "communication-light-theme-chat.png"
                page.screenshot(path=str(screenshot_chat), full_page=True)
                assert screenshot_chat.exists()

                # Step 4: Switch to Monitor tab
                page.locator("[data-communication-tab='monitor']").click()
                page.wait_for_timeout(300)
                screenshot_mon = tmp_path / "communication-light-theme-monitor.png"
                page.screenshot(path=str(screenshot_mon), full_page=True)
                assert screenshot_mon.exists()

                # Step 5: Switch to Control tab
                page.locator("[data-communication-tab='control']").click()
                page.wait_for_timeout(300)
                screenshot_ctrl = tmp_path / "communication-light-theme-control.png"
                page.screenshot(path=str(screenshot_ctrl), full_page=True)
                assert screenshot_ctrl.exists()
            finally:
                browser.close()
    finally:
        server.shutdown()
        thread.join(timeout=5)
