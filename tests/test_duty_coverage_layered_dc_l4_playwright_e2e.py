from __future__ import annotations

import pytest

import app as presensi
from tests.test_duty_coverage_layered_dc_l4 import _enable_admin_control_plane, _manager_email
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_duty_coverage_phase3_planned import _enable_phase3
from tests.test_employee_import_phase10_playwright_e2e import _ServerThread, _free_port, _launch_chromium, sync_playwright


@pytest.fixture()
def admin_control_plane_browser(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_admin_control_plane(application, tenant_a)
    _enable_phase3(application, tenant_a)
    conn = presensi.sqlite3.connect(db_path)
    conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (presensi._generate_password_hash("secret123"), context["manager_id"]))
    conn.commit(); conn.close()
    port = _free_port(); server = _ServerThread(application, port); server.start()
    yield db_path, context, f"http://127.0.0.1:{port}"
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_dc_l4_admin_browser_policy_draft_and_responsive(admin_control_plane_browser):
    db_path, context, base_url = admin_control_plane_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        desktop = browser.new_context(viewport={"width": 1366, "height": 900})
        login = desktop.request.post(f"{base_url}/api/auth/login", data={"identifier": _manager_email(db_path, context), "password": "secret123", "login_type": "email"})
        assert login.status == 200
        page = desktop.new_page(); errors = []; page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/admin/approval-routing", wait_until="networkidle")
        form = page.locator("[data-routing-policy-form]")
        form.locator('[name="scope_id"]').fill(str(context["client_id"]))
        form.locator('[name="route_key"]').select_option("admin_direct")
        form.locator('[name="effective_from"]').fill("2026-08-01")
        form.get_by_role("button", name="Buat draft policy").click()
        page.get_by_text("Data routing disimpan sebagai perubahan teraudit.").wait_for()
        page.get_by_role("button", name="Aktifkan draft").click()
        page.locator("[data-routing-toast].is-error").wait_for()
        assert not errors
        mobile = browser.new_context(viewport={"width": 390, "height": 844})
        mobile_login = mobile.request.post(f"{base_url}/api/auth/login", data={"identifier": _manager_email(db_path, context), "password": "secret123", "login_type": "email"})
        assert mobile_login.status == 200
        mobile_page = mobile.new_page(); mobile_page.goto(f"{base_url}/dashboard/admin/approval-routing", wait_until="networkidle")
        assert mobile_page.locator(".supervisor-workspace").evaluate("node => node.scrollWidth <= window.innerWidth")
        mobile.close(); desktop.close(); browser.close()
