from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    sync_playwright,
)
from tests.test_supervisor_workspace_phase6 import (
    _enable_supervisor_workspace,
    _supervisor_email,
    _task,
)


@pytest.fixture()
def supervisor_browser(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _enable_supervisor_workspace(application, tenant_a)
    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (presensi._generate_password_hash("secret123"), context["supervisor_id"]),
    )
    conn.commit()
    conn.close()
    task = _task(application, db_path, context)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield db_path, context, task, f"http://127.0.0.1:{port}"
    server.stop()


def _login(context, base_url, email):
    response = context.request.post(
        f"{base_url}/api/auth/login",
        data={"identifier": email, "password": "secret123", "login_type": "email"},
    )
    assert response.status == 200, response.text()
    assert response.json()["next_url"] == "/dashboard/supervisor"


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase6_supervisor_browser_desktop_mobile_decision_reload(supervisor_browser):
    db_path, context, task, base_url = supervisor_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        desktop = browser.new_context(viewport={"width": 1440, "height": 960})
        _login(desktop, base_url, _supervisor_email(db_path, context))
        page = desktop.new_page()
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/supervisor", wait_until="networkidle")
        page.get_by_role("button", name="Penggantian").click()
        page.get_by_role("button", name="Setujui").click()
        dialog = page.locator("[data-supervisor-dialog]")
        assert dialog.evaluate("node => node.open")
        dialog.get_by_role("button", name="Konfirmasi").click()
        page.get_by_text("Keputusan berhasil dicatat.").wait_for()
        page.reload(wait_until="networkidle")
        assert page.get_by_text("Belum ada tugas").count() == 1
        assert not errors
        mobile = browser.new_context(viewport={"width": 390, "height": 844})
        _login(mobile, base_url, _supervisor_email(db_path, context))
        mobile_page = mobile.new_page()
        mobile_page.goto(f"{base_url}/dashboard/supervisor", wait_until="networkidle")
        assert mobile_page.locator(".supervisor-workspace").evaluate(
            "node => node.scrollWidth <= window.innerWidth"
        )
        mobile.close()
        desktop.close()
        browser.close()
