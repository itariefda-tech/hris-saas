import pytest

import app as p
from tests.test_payroll_batch1_safety import payroll  # noqa: F401
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)

_authenticated_current_user = p._current_user


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_payroll_permissions_adjustment_and_reload_in_browser(payroll, monkeypatch):
    application, actor, pid, _ = payroll
    monkeypatch.setattr(p, "_current_user", _authenticated_current_user)
    monkeypatch.setattr(p, "_company_profile_onboarding_gate_denial", lambda *a, **k: None)
    permissions = {"view_payroll"}
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda u, key: key in permissions or key not in {"manage_payroll", "approve_requests", "view_payroll"})
    conn = p._db_connect()
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (p._generate_password_hash("secret123"), actor.id))
    conn.commit(); conn.close()
    server = _ServerThread(application, _free_port())
    # Werkzeug server exposes its bound port, avoiding an extra port reservation.
    base = f"http://127.0.0.1:{server.server.server_port}"
    server.start()
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={"width": 1440, "height": 1000})
            _login_browser_context(context, base, actor.email)
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto("/dashboard/admin/payroll", wait_until="networkidle")
            page.evaluate("id => window.showPayrollDetail(id)", pid)
            page.locator("#payrollDetailModal.show").wait_for()
            assert page.locator("#btnSavePayroll").is_disabled()
            assert page.locator("#btnApprovePayroll").is_disabled()
            permissions.add("manage_payroll")
            page.reload(wait_until="networkidle")
            page.evaluate("id => window.showPayrollDetail(id)", pid)
            page.locator("#payrollDetailModal.show").wait_for()
            assert page.locator("#btnSavePayroll").is_enabled()
            assert page.locator("#btnApprovePayroll").is_disabled()
            page.locator("#editAllowances").fill("5000000")
            with page.expect_response(lambda r: r.url.endswith(f"/api/payroll/{pid}/update")) as saved:
                page.locator("#btnSavePayroll").click()
            assert saved.value.status == 200, saved.value.text()
            result = saved.value.json()["data"]
            page.locator(".floating-notification").filter(has_text=saved.value.json()["message"]).wait_for()
            assert result["total_gaji"] == result["breakdown"]["net"]
            page.reload(wait_until="networkidle")
            page.evaluate("id => window.showPayrollDetail(id)", pid)
            page.locator("#payrollDetailModal.show").wait_for()
            assert page.locator("#editAllowances").input_value() == "5000000"
            permissions.add("approve_requests")
            page.reload(wait_until="networkidle")
            page.evaluate("id => window.showPayrollDetail(id)", pid)
            page.locator("#payrollDetailModal.show").wait_for()
            with page.expect_response(lambda r: r.url.endswith(f"/api/payroll/{pid}/approve")) as approved:
                page.locator("#btnApprovePayroll").click()
            assert approved.value.status == 200, approved.value.text()
            page.reload(wait_until="networkidle")
            page.evaluate("id => window.showPayrollDetail(id)", pid)
            page.locator("#payrollDetailModal.show").wait_for()
            assert page.locator("#btnSavePayroll").is_disabled()
            assert page.locator("#btnApprovePayroll").is_disabled()
            assert errors == []
            browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_payroll_detail_modal_dimensions_close_x_and_scroll(payroll, monkeypatch):
    application, actor, pid, _ = payroll
    monkeypatch.setattr(p, "_current_user", _authenticated_current_user)
    monkeypatch.setattr(p, "_company_profile_onboarding_gate_denial", lambda *a, **k: None)
    monkeypatch.setattr(p, "_tenant_user_has_permission", lambda u, key: True)
    conn = p._db_connect()
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (p._generate_password_hash("secret123"), actor.id))
    conn.commit(); conn.close()
    server = _ServerThread(application, _free_port())
    base = f"http://127.0.0.1:{server.server.server_port}"
    server.start()
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={"width": 1440, "height": 900})
            _login_browser_context(context, base, actor.email)
            page = context.new_page()
            page.goto("/dashboard/admin/payroll", wait_until="networkidle")
            page.evaluate("id => window.showPayrollDetail(id)", pid)
            page.locator("#payrollDetailModal.show").wait_for()

            modal_card = page.locator("#payrollDetailModal .modal-card")
            modal_body = page.locator("#payrollDetailModal .modal-body")
            box = modal_card.bounding_box()
            assert box["width"] >= 950  # Lebar diperluas +25% (~1000px)

            # Verifikasi scrollability pada modal-body
            overflow_y = modal_body.evaluate("el => window.getComputedStyle(el).overflowY")
            assert overflow_y == "auto"

            # Verifikasi close button 'X' di header kanan atas menutup modal
            close_x = page.locator("#btnCloseDetailX")
            assert close_x.is_visible()
            close_x.click()
            page.locator("#payrollDetailModal.show").wait_for(state="detached")
            browser.close()
    finally:
        server.stop()
