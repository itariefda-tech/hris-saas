from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_employee_duty_coverage_phase6_integration import _enable_employee_coordinator
from tests.test_employee_import_phase10_playwright_e2e import _ServerThread, _free_port, _launch_chromium, sync_playwright
from tests.test_approval_routing_phase3_absence_coverage import _requester, _service, _setup
from tests.test_duty_coverage_phase3_planned import _enable_phase3


@pytest.fixture()
def coordinator_browser(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_employee_coordinator(application, tenant_a)
    _enable_phase3(application, tenant_a)
    conn, coordinator, _, leave_id, _ = _setup(db_path, context)
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (presensi._generate_password_hash("secret123"), coordinator["user_id"]),
    )
    started = _service(conn, context).start(
        leave_id, request_key="phase6-browser-coordinator-start", actor=_requester(context)
    )
    conn.commit()
    conn.close()
    port = _free_port(); server = _ServerThread(application, port); server.start()
    yield coordinator, started, f"http://127.0.0.1:{port}"
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase6_coordinator_browser_escalate_and_mobile(coordinator_browser):
    coordinator, _, base_url = coordinator_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        desktop = browser.new_context(viewport={"width": 1366, "height": 900})
        login = desktop.request.post(f"{base_url}/api/auth/login", data={"identifier": coordinator["email"], "password":"secret123", "login_type":"email"})
        assert login.status == 200
        page = desktop.new_page(); errors=[]; page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/employee/duty-coverage/approvals", wait_until="networkidle")
        page.get_by_role("button", name="Penggantian").click()
        page.locator('[name="action"]').select_option("ESCALATE_WITHOUT_REPLACEMENT")
        page.locator('[name="reason_code"]').fill("NO_REPLACEMENT_AVAILABLE")
        page.locator('[name="reason_note"]').fill("Tidak ada kandidat yang dapat menggantikan duty.")
        page.get_by_role("button", name="Simpan keputusan").click()
        page.get_by_text("Keputusan Kepala Regu berhasil dicatat.").wait_for()
        assert not errors
        mobile = browser.new_context(viewport={"width":390,"height":844})
        mobile_login = mobile.request.post(f"{base_url}/api/auth/login", data={"identifier": coordinator["email"], "password":"secret123", "login_type":"email"})
        assert mobile_login.status == 200
        mobile_page = mobile.new_page(); mobile_page.goto(f"{base_url}/dashboard/employee/duty-coverage/approvals", wait_until="networkidle")
        assert mobile_page.locator(".supervisor-workspace").evaluate("node => node.scrollWidth <= window.innerWidth")
        mobile.close(); desktop.close(); browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase6_coordinator_browser_reject_with_keyboard(coordinator_browser):
    coordinator, _, base_url = coordinator_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        login = context.request.post(
            f"{base_url}/api/auth/login",
            data={"identifier": coordinator["email"], "password": "secret123", "login_type": "email"},
        )
        assert login.status == 200
        page = context.new_page()
        page.goto(f"{base_url}/dashboard/employee/duty-coverage/approvals", wait_until="networkidle")
        page.get_by_role("button", name="Penggantian").focus()
        page.keyboard.press("Enter")
        page.locator('[name="action"]').select_option("REJECT")
        page.locator('[name="reason_code"]').fill("OPERATIONAL_REJECT")
        page.locator('[name="reason_note"]').fill("Kebutuhan operasional tidak dapat dipenuhi.")
        page.get_by_role("button", name="Simpan keputusan").focus()
        page.keyboard.press("Enter")
        page.get_by_text("Keputusan Kepala Regu berhasil dicatat.").wait_for()
        page.locator("[data-coordinator-list]").get_by_text("Belum ada tugas").wait_for()
        context.close(); browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase6_coordinator_browser_stale_retry_with_keyboard(coordinator_browser):
    coordinator, _, base_url = coordinator_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        login = context.request.post(
            f"{base_url}/api/auth/login",
            data={"identifier": coordinator["email"], "password": "secret123", "login_type": "email"},
        )
        assert login.status == 200
        page = context.new_page()
        page.goto(f"{base_url}/dashboard/employee/duty-coverage/approvals", wait_until="networkidle")
        page.get_by_role("button", name="Penggantian").click()
        page.locator('[name="action"]').select_option("ESCALATE_WITHOUT_REPLACEMENT")
        page.locator('[name="reason_code"]').fill("NO_REPLACEMENT_AVAILABLE")
        page.locator('[name="reason_note"]').fill("Kandidat belum tersedia.")
        decision_pattern = "**/api/employee/duty-coverage/approvals/*/decision"
        intercepted = {"value": False}

        def stale_once(route):
            if not intercepted["value"]:
                intercepted["value"] = True
                route.fulfill(
                    status=409,
                    content_type="application/json",
                    body='{"ok":false,"code":"approval_stale_revision","message":"Linked approval telah berubah."}',
                )
                return
            route.continue_()

        page.route(decision_pattern, stale_once)
        page.get_by_role("button", name="Simpan keputusan").click()
        page.get_by_role("button", name="Muat ulang task").focus()
        page.keyboard.press("Enter")
        page.locator('[name="action"]').select_option("ESCALATE_WITHOUT_REPLACEMENT")
        page.locator('[name="reason_code"]').fill("NO_REPLACEMENT_AVAILABLE")
        page.locator('[name="reason_note"]').fill("Kandidat belum tersedia.")
        page.get_by_role("button", name="Simpan keputusan").click()
        page.get_by_text("Keputusan Kepala Regu berhasil dicatat.").wait_for()
        assert intercepted["value"]
        context.close(); browser.close()
