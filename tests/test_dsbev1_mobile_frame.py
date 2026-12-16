import sqlite3
import threading
import pytest
from werkzeug.serving import make_server

import app as presensi
from tests.test_employee_dashboard_v2 import (
    employee_v2_db,
    _seed_employee_v2_data,
    _seed_employee_v2_roster,
    _attach_seed_employee_to_tenant,
    _login_employee,
    _enable_employee_dashboard_v2_for_client,
    _enable_employee_dashboard_v2_security_addons,
)
from tests.test_outsource_enterprise_playwright_smoke import (
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def test_dsbev1_renders_mobile_hris_frame_isolated_from_admin_and_v2(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200

        v1_resp = client.get("/dashboard/pegawai")
        assert v1_resp.status_code == 200
        v1_html = v1_resp.get_data(as_text=True)

        assert "css/dsbev1_theme.css" in v1_html
        assert "css/dsbev1_mobile.css" in v1_html
        assert "js/dsbev1_app.js" in v1_html
        assert "js/dsbev1_comm.js" in v1_html
        assert "js/dsbev1_ess.js" in v1_html

        assert "css/dashboard.css" not in v1_html
        assert "css/employee_mobile.css" not in v1_html
        assert "js/dashboard_employee_mobile.js" not in v1_html
        assert "css/employee_v2" not in v1_html
        assert "js/employee_v2" not in v1_html
        assert 'class="dsb-sidebar"' not in v1_html

        assert 'class="app-shell"' in v1_html
        assert 'data-dsbev1-contract="v1"' in v1_html
        assert 'data-dsbev1-shell="employee-v1"' in v1_html
        assert 'data-dsbev1-region="header"' in v1_html
        assert 'data-dsbev1-region="tabbar"' in v1_html
        assert 'data-dsbev1-pane="home"' in v1_html
        assert 'data-dsbev1-pane="requests"' in v1_html
        assert 'class="app-header"' in v1_html
        assert 'class="app-tabbar"' in v1_html
        assert 'class="hris-hero"' in v1_html
        assert 'class="hris-stat-grid"' in v1_html
        assert 'class="hris-quick-grid"' in v1_html
        assert 'data-tab="5"' in v1_html
        assert 'data-pane="5"' in v1_html

        v2_resp = client.get("/dashboard/pegawai-enterprise")
        assert v2_resp.status_code == 200
        v2_html = v2_resp.get_data(as_text=True)
        assert "css/employee_v2.css" in v2_html
        assert "js/employee_v2.js" in v2_html
        assert "dsbev1_" not in v2_html


def test_dsbev1_mobile_skipped_field_ops_placeholders(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        html = client.get("/dashboard/pegawai").get_data(as_text=True)
        assert "Desain halaman Guard Tour sengaja dikesampingkan pada rangka mobile Dashboard Employee V1 (DSBEV1)" in html
        assert "Desain halaman Patrol Ops sengaja dikesampingkan pada rangka mobile Dashboard Employee V1 (DSBEV1)" in html


@pytest.mark.parametrize("width,height", [(360, 780), (390, 844), (1366, 900)])
def test_dsbev1_mobile_hris_shell_browser_layout_and_flows(employee_v2_db, width, height):
    assert sync_playwright is not None, "Browser verification requires Playwright"
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="DSBEV1 Mobile HRIS Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(
                base_url=base,
                viewport={"width": width, "height": height},
                geolocation={"latitude": -6.2, "longitude": 106.816666},
                permissions=["geolocation"],
            )
            context.set_default_timeout(30000)
            _login_browser_context(context, base, "guard@acme.test")
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(base + "/dashboard/pegawai", wait_until="domcontentloaded")
            page.wait_for_function(
                "() => document.getElementById('presenceStatusTitle')?.textContent !== 'Memeriksa kesiapan presensi...'"
            )
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            # Mobile app frame constraints: compact single-row header, docked bottom tabbar, 480px shell cap
            shell_box = page.locator(".app-shell").bounding_box()
            header_box = page.locator(".app-header").bounding_box()
            tabbar_box = page.locator("#floatingNav").bounding_box()
            assert shell_box and shell_box["width"] <= 480.5
            assert header_box and header_box["height"] <= 80
            assert tabbar_box and tabbar_box["y"] >= height - 85 and tabbar_box["width"] <= 480.5

            # Theme toggle works cleanly
            initial_theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
            page.locator("[data-theme-toggle]").click()
            next_theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
            assert next_theme in {"dark", "light"} and next_theme != initial_theme

            # Switch to Requests/Izin tab (pane 1) and submit regularization
            page.locator('#floatingNav [data-tab="1"]').click()
            page.locator("#dsbRegularizationCard").wait_for(state="visible")
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            page.locator("#dsbRegType").select_option("missing_checkout")
            page.locator("#dsbRegDate").fill("2026-09-14")
            page.locator("#dsbRegTime").fill("17:30")
            page.locator("#dsbRegReason").fill("Lupa check-out mobile UAT")
            page.locator("#btnRegSubmit").click()
            page.locator("#dsbRegList").get_by_text("Lupa check-out mobile UAT").wait_for()

            # Switch to Profile tab (pane 5)
            page.locator('#floatingNav [data-tab="5"]').click()
            page.locator("#dsbShiftSwapList").wait_for(state="visible")
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    with sqlite3.connect(employee_v2_db) as conn:
        row = conn.execute(
            "SELECT work_date, reason, status FROM attendance_correction_requests ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert row is not None
        assert row[0] == "2026-09-14"
        assert row[1] == "Lupa check-out mobile UAT"
        assert row[2] == "PENDING"
