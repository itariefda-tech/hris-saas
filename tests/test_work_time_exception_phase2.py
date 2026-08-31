from __future__ import annotations

from pathlib import Path
import sqlite3

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)
from tests.test_work_time_exception_phase1 import _seed_timesheet_exception


def test_phase2_route_and_static_contract_are_read_only(duty_coverage_app, monkeypatch):
    application, _db_path, contexts, tenant_id, _tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_a, **_k: None)
    monkeypatch.setattr(
        presensi,
        "_current_user",
        lambda: presensi.User(
            id=context["manager_id"], email=context["manager_email"],
            role="manager_operational", name="Manager", tier="enterprise",
            tenant_id=tenant_id,
        ),
    )
    with application.test_client() as client:
        response = client.get("/dashboard/admin/work-time-review")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'data-workspace-mode="exceptions"' in html
    assert "Work Time Exception Inbox" in html
    assert "data-wtex-filter-form" in html
    assert "data-wtex-list" in html
    assert "data-wtex-detail" in html
    assert "work_time_exception_phase2.js" in html
    assert 'aria-current="page"' in html
    assert "Buka ${escapeHtml" not in html

    script = Path("static/js/work_time_exception_phase2.js").read_text(encoding="utf-8")
    assert "/api/work-time/exceptions" in script
    assert "method:" not in script
    assert "Resolution contract" in script
    assert "Escalation owner" in script
    assert "notification_delivery_state" in script
    assert "history.replaceState" in script
    assert 'event.key !== "Escape"' in script


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase2_browser_inbox_detail_reload_mobile_and_retry(duty_coverage_app, monkeypatch):
    application, db_path, contexts, tenant_id, _tenant_b = duty_coverage_app
    context = contexts[tenant_id]
    conn = sqlite3.connect(db_path)
    timesheet_id = _seed_timesheet_exception(conn, context, suffix="phase2-browser")
    conn.execute(
        "UPDATE users SET password_hash = ?, role = 'hr_superadmin' WHERE id = ?",
        (presensi._generate_password_hash("secret123"), context["manager_id"]),
    )
    conn.commit()
    conn.close()
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_a, **_k: None)

    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    page_errors = []
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context_browser = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            _login_browser_context(context_browser, base_url, context["manager_email"])
            page = context_browser.new_page()
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(f"{base_url}/dashboard/admin/work-time-review", wait_until="networkidle")
            page.locator("#wtexStart").fill("2026-08-01")
            page.locator("#wtexEnd").fill("2026-08-31")
            page.get_by_role("button", name="Terapkan filter").click()

            item = page.locator(f'[data-wtex-key]').filter(has_text="Timesheet membutuhkan tindak lanjut")
            item.wait_for()
            assert item.count() == 1
            item.click()
            detail = page.locator("[data-wtex-detail]")
            detail.get_by_text(f"timesheet #{timesheet_id}", exact=False).wait_for()
            detail.get_by_text("Escalation owner", exact=True).wait_for()
            assert detail.get_by_text("NOT_APPLICABLE", exact=True).count() == 2
            selected_key = item.get_attribute("data-wtex-key")
            assert "exception_key=" in page.url
            assert detail.get_by_role("link", name="Buka Timesheet").get_attribute("href").startswith("/dashboard/admin/timesheets")

            page.reload(wait_until="networkidle")
            assert "period_start=2026-08-01" in page.url
            assert "period_end=2026-08-31" in page.url
            page.locator(f'[data-wtex-key="{selected_key}"]').wait_for()
            assert page.locator(f'[data-wtex-key="{selected_key}"]').get_attribute("aria-pressed") == "true"
            page.locator("[data-wtex-detail]").press("Escape")
            assert page.evaluate("document.activeElement?.dataset?.wtexKey") == selected_key

            page.set_viewport_size({"width": 390, "height": 844})
            overflow = page.locator("[data-wtex-root]").evaluate(
                "node => ({scrollWidth: node.scrollWidth, clientWidth: node.clientWidth})"
            )
            assert overflow["scrollWidth"] <= overflow["clientWidth"] + 1, overflow

            failed_once = {"value": False}
            def fail_first(route):
                if not failed_once["value"]:
                    failed_once["value"] = True
                    route.fulfill(status=503, content_type="application/json", body='{"ok":false,"message":"synthetic retry"}')
                else:
                    route.continue_()
            page.route("**/api/work-time/exceptions?*", fail_first)
            page.locator("[data-wtex-refresh]").click()
            page.get_by_role("button", name="Coba lagi").wait_for()
            page.get_by_role("button", name="Coba lagi").click()
            page.locator("[data-wtex-key]").wait_for()

            assert page_errors == []
            context_browser.close()
            browser.close()
    finally:
        server.stop()
