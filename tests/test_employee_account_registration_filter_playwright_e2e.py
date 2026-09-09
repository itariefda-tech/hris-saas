from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login,
    sync_playwright,
)


@pytest.fixture()
def employee_account_filter_browser(tmp_path, monkeypatch):
    db_path = tmp_path / "employee-account-filter-browser.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "employee-account-filter-browser-secret")
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    presensi._init_db()
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Employee Account Filter Browser",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    presensi._create_user(
        "Account Filter Admin",
        "account-filter-admin@test.local",
        "hr_superadmin",
        "secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    presensi._create_user(
        "Registered Browser Employee",
        "registered-browser-employee@test.local",
        "employee",
        "secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    conn = sqlite3.connect(db_path)
    conn.execute(
        """INSERT INTO employees
           (nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
            is_active,tenant_id,created_at)
           VALUES ('BROWSER-REGISTERED','BROWSER-REGISTERED','Registered Browser Employee',
                   'Registered Browser Employee','registered-browser-employee@test.local',
                   '081200000001','Jl Browser','male','single',1,?,CURRENT_TIMESTAMP)""",
        (tenant_id,),
    )
    conn.execute(
        """INSERT INTO employees
           (nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,
            is_active,tenant_id,created_at)
           VALUES ('BROWSER-UNREGISTERED','BROWSER-UNREGISTERED','Unregistered Browser Employee',
                   'Unregistered Browser Employee','unregistered-browser-employee@test.local',
                   '081200000002','Jl Browser','male','single',1,?,CURRENT_TIMESTAMP)""",
        (tenant_id,),
    )
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield f"http://127.0.0.1:{port}"
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_employee_account_registration_filter_browser_apply_and_reload(
    employee_account_filter_browser,
):
    base_url = employee_account_filter_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(viewport={"width": 1366, "height": 900})
        _login(context, base_url, "account-filter-admin@test.local")
        page = context.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")

        page.locator("[data-employee-filter-toggle]").click()
        page.get_by_role("tab", name="Status Akun").click()
        page.locator('select[name="account_registration"]').select_option("unregistered")
        page.locator("[data-employee-filter-panel]").get_by_role(
            "button", name="Apply"
        ).click()

        page.wait_for_url("**/dashboard/admin/employees?*account_registration=unregistered*")
        page.get_by_text("Unregistered Browser Employee", exact=True).wait_for()
        assert page.get_by_text("Registered Browser Employee", exact=True).count() == 0
        assert page.locator("[data-employee-filter-count]").inner_text() == "1"
        assert (
            page.locator("[data-employee-filter-toggle]").get_attribute(
                "data-applied-filter-count"
            )
            == "1"
        )
        assert page.get_by_role(
            "link", name="Hapus filter Status Akun: Unregistered"
        ).is_visible()

        page.reload(wait_until="networkidle")
        page.locator("[data-employee-filter-toggle]").click()
        page.get_by_role("tab", name="Status Akun").click()
        assert (
            page.locator('select[name="account_registration"]').input_value()
            == "unregistered"
        )
        page.get_by_role("tab", name="Status", exact=True).click()
        page.locator('select[name="status"]').select_option("active")
        assert page.locator("[data-employee-filter-count]").inner_text() == "2"
        assert page.locator('[data-employee-filter-category="status"]').locator(
            "[data-employee-filter-category-mark]"
        ).is_visible()
        assert page.locator(
            '[data-employee-filter-category="account-registration"]'
        ).locator(
            "[data-employee-filter-category-mark]"
        ).is_visible()
        page.locator("[data-employee-filter-panel]").get_by_role(
            "button", name="Apply"
        ).click()
        page.wait_for_url("**?*status=active*account_registration=unregistered*")
        assert page.locator("[data-employee-filter-count]").inner_text() == "2"
        assert (
            page.locator("[data-employee-filter-toggle]").get_attribute(
                "data-applied-filter-count"
            )
            == "2"
        )
        assert page.get_by_role(
            "link", name="Hapus filter Status: Active"
        ).is_visible()
        assert page.get_by_role(
            "link", name="Hapus filter Status Akun: Unregistered"
        ).is_visible()
        page.get_by_role("link", name="Hapus filter Status: Active").click()
        page.wait_for_url("**?*account_registration=unregistered*")
        assert "status=active" not in page.url
        assert page.locator("[data-employee-filter-count]").inner_text() == "1"
        employee_row = page.locator("tbody tr").filter(
            has_text="Unregistered Browser Employee"
        )
        action_toggle = employee_row.locator("[data-employee-action-toggle]")
        assert action_toggle.inner_text().strip() == "⋮"
        assert (
            action_toggle.get_attribute("aria-label")
            == "Buka opsi untuk Unregistered Browser Employee"
        )
        assert action_toggle.get_attribute("aria-haspopup") == "menu"
        action_toggle.click()
        assert action_toggle.get_attribute("aria-expanded") == "true"
        assert employee_row.locator("[data-employee-action-menu]").is_visible()
        assert not page_errors
        context.close()
        browser.close()
