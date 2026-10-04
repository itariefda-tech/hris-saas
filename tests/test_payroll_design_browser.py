"""Browser checks for adjustable design previews using disposable Payroll fixture."""
import pytest
import os
from pathlib import Path

import app as p
from tests.test_payroll_batch1_safety import payroll
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)

_authenticated_current_user = p._current_user


@pytest.mark.skipif(sync_playwright is None, reason="Playwright missing")
def test_design_preview_two_schemes_adjust_save_reload_retry_and_mobile(payroll, monkeypatch):
    application, actor, _, _ = payroll
    monkeypatch.setattr(p, "_current_user", _authenticated_current_user)
    monkeypatch.setattr(p, "_company_profile_onboarding_gate_denial", lambda *a, **k: None)
    conn = p._db_connect()
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (p._generate_password_hash("secret123"), actor.id))
    conn.commit()
    before = conn.execute("SELECT COUNT(*) FROM payroll").fetchone()[0]
    conn.close()
    server = _ServerThread(application, _free_port())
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
            page.goto("/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300", wait_until="networkidle")
            assert page.locator("#gmiDesign").is_visible()
            page.locator("#pdForm").wait_for(state="visible")
            assert page.locator("#pdForm").is_visible()
            assert page.locator("#pdComponentCount").inner_text() == "27"
            assert "37, 99, 235" in page.locator("#pdCalculate").evaluate("element => getComputedStyle(element).backgroundImage")
            assert page.locator("#pdTabConfig").get_attribute("aria-selected") == "true"
            assert page.locator('#pdForm [name="preset"]').count() == 0
            assert 'Outsourcing' in page.locator('#pdProjectContext').inner_text()
            page.locator('#pdForm [name="scheduled_days"]').fill("20")
            page.locator('#pdForm [name="unpaid_days"]').fill("1")
            page.locator('#pdForm [name="loan"]').fill("250000")
            page.locator('#pdForm [name="ewa_allocation"]').fill("500000")
            page.locator("#pdTabComponents").click()
            assert page.locator("#pdEarningRows tr").count() == 11
            assert page.locator('#pdEarningRows tr[data-code="FIX_OT"] [data-value]').input_value() == "500000"
            page.locator("#pdSave").click()
            assert "tersimpan di browser" in page.locator("#pdMessage").inner_text()
            with page.expect_response(lambda response: "/api/payroll/design-preview?site_id=50300" in response.url and response.request.method == "POST") as preview:
                page.locator("#pdCalculate").click()
            assert preview.value.status == 200
            assert all(row["final_net_pay"] is None for row in preview.value.json()["data"]["calendars"])
            page.locator("#pdResults article").first.wait_for()
            assert page.locator("#pdResults article").count() == 2
            for panel in page.locator("#pdResults article").all():
                assert "Rp3.050.000" in panel.inner_text()
                assert "net final: belum dikonfigurasi" in panel.inner_text()
                assert "Rp3.500.000 ×" in panel.locator('tr[data-code="BASE"]').inner_text()
            page.locator("#pdTabConfig").click()
            page.locator('#pdForm [name="loan"]').fill("100000")
            assert page.locator("#pdResults article").count() == 0
            page.locator("#pdSave").click()
            page.reload(wait_until="networkidle")
            assert page.locator("#gmiDesign").is_visible()
            page.locator("#pdForm").wait_for(state="visible")
            assert page.locator('#pdForm [name="loan"]').input_value() == "100000"
            assert 'Outsourcing' in page.locator('#pdProjectContext').inner_text()
            page.route("**/api/payroll/design-preview?*", lambda route: route.fulfill(status=503, json={"ok": False}))
            page.locator("#pdCalculate").click()
            page.wait_for_function("document.querySelector('#pdMessage').textContent.includes('coba lagi')")
            assert page.locator("#pdResults article").count() == 0
            page.unroute("**/api/payroll/design-preview?*")
            page.locator("#pdCalculate").click()
            page.locator("#pdResults article").first.wait_for()
            page.locator("#pdTabConfig").click()
            page.locator('#pdForm [name="wage_basis"]').select_option("DAILY")
            page.locator("#pdTabComponents").click()
            assert page.locator('#pdEarningRows tr[data-code="BASE"] [data-method]').input_value() == "PAYABLE_DAY"
            page.locator('#pdEarningRows tr[data-code="BASE"] [data-value]').fill("100000")
            page.locator("#pdCalculate").click()
            page.locator("#pdResults article").first.wait_for()
            assert "Rp0" in page.locator("#pdResults article").first.inner_text()
            page.evaluate("document.documentElement.dataset.theme='light'")
            assert page.locator("#gmiDesign").is_visible()
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.locator("#gmiDesign").evaluate("element => element.getBoundingClientRect().width") <= 390
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            screenshot_dir = os.environ.get("PAYROLL_DESIGN_SCREENSHOT_DIR")
            if screenshot_dir:
                page.screenshot(path=str(Path(screenshot_dir) / "payroll-design-mobile.png"), full_page=True)
            page.set_viewport_size({"width": 1440, "height": 1000})
            if screenshot_dir:
                page.screenshot(path=str(Path(screenshot_dir) / "payroll-design-desktop.png"), full_page=True)
            page.locator("#pdTabResult").press("Home")
            assert page.locator("#pdConfig").is_visible()
            assert errors == []
            browser.close()
        conn = p._db_connect()
        assert conn.execute("SELECT COUNT(*) FROM payroll").fetchone()[0] == before
        conn.close()
    finally:
        server.stop()
