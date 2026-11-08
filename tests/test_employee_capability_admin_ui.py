from pathlib import Path

import pytest

import app as presensi
from tests.test_employee_capability_phase3 import _authenticated_client
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    sync_playwright,
)


def test_employee_capability_admin_page_renders_builder_without_legacy_cutover(tmp_path, monkeypatch):
    _actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)

    response = client.get("/dashboard/admin/employee-capabilities")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Employee Capability" in html
    assert "employee-capability-hero" not in html
    assert "employee-capability-notice" not in html
    assert 'data-effective-url="/api/admin/employee-capabilities/effective"' in html
    assert 'data-history-url="/api/admin/employee-capabilities/history"' in html
    assert 'data-save-url="/api/admin/employee-capabilities/settings"' in html
    assert 'data-capability-key="attendance.break_time"' in html
    assert 'data-capability-key="leave.request"' in html
    assert 'data-capability-key="patrol.ops"' in html
    assert 'data-capability-project-panel' in html
    assert 'data-project-site-id=""' in html
    assert 'id="capability-site-id"' in html
    assert '<option value="">Pilih Project (Semua)</option>' in html
    assert 'data-capability-toolbar' in html
    assert 'data-capability-target-radio' in html
    assert '<span>Semua Employee</span>' in html
    assert '<span>Jabatan</span>' in html
    assert '<span>Employee</span>' in html
    assert 'data-capability-position-row' in html
    assert 'id="capability-target-type"' in html
    assert 'id="capability-effective-from"' in html
    assert 'id="capability-effective-to"' not in html
    assert 'data-capability-load' not in html
    assert 'capability-scope-alert' in html
    assert 'capability-filter-toolbar__meta' not in html
    assert 'aria-label="Work Rules Workspace Tabs"' in html
    assert 'data-capability-history' in html
    assert html.index('data-capability-save') < html.index('data-capability-history>')
    assert '<span class="hr-binder-tab__label">Employee Capability</span>' in html


def test_employee_capability_project_filter_persists_and_scopes_options(tmp_path, monkeypatch):
    _actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        site_row = conn.execute("SELECT id FROM sites LIMIT 1").fetchone()
        site_id = site_row["id"] if site_row else 1
    finally:
        conn.close()

    response = client.get(f"/dashboard/admin/employee-capabilities?site_id={site_id}")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert f'data-project-site-id="{site_id}"' in html
    assert f'value="{site_id}" selected' in html
    assert 'action="/dashboard/admin/employee-capabilities"' in html


def test_global_work_rules_opens_shift_by_default(tmp_path, monkeypatch):
    _actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    response = client.get("/dashboard/admin/policies")
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'work_rules_active_tab = ' not in html
    assert 'aria-label="Work Rules Workspace Tabs"' in html
    assert 'class="tab-btn hr-binder-tab active"' in html
    assert 'aria-current="page"' in html


def test_employee_capability_ui_uses_vertical_fields_and_canonical_api_only():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/admin_employee_capabilities.html").read_text(encoding="utf-8")
    styles = (root / "static/css/employee_capabilities.css").read_text(encoding="utf-8")
    script = (root / "static/js/employee_capabilities.js").read_text(encoding="utf-8")

    assert ".employee-capability-shell .form-row" in styles
    assert "flex-direction: column" in styles
    assert ".employee-capability-project-panel" in styles
    assert ".employee-capability-project-filter" in styles
    assert "grid-template-columns: repeat(3, minmax(0, 1fr))" in styles
    assert ".capability-card.is-disabled" in styles
    assert ".capability-scope-alert" in styles
    assert "max-width: 210px" in styles
    assert 'id="capability-position-id"' in template
    assert 'data-capability-client' not in template
    assert 'target === "POSITION"' in script
    assert 'positionRow.hidden = target !== "POSITION"' in script
    assert 'employeeRow.hidden = target !== "EMPLOYEE"' in script
    assert "root.dataset.projectSiteId" in script
    assert "if (siteInput) siteInput.addEventListener" in script
    assert "root.dataset.effectiveUrl" in script
    assert "root.dataset.saveUrl" in script
    assert "root.dataset.historyUrl" in script
    assert "syncLeaveRequestDependents" in script
    assert "Nonaktif oleh Leave Request" in script
    assert "/dashboard/admin/policies/create" not in script
    assert "/dashboard/admin/policies/leave-policy/save" not in script
    assert "EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED" not in script


def test_employee_capability_is_reached_from_work_rules_not_a_duplicate_sidebar_entry():
    root = Path(__file__).resolve().parents[1]
    sidebar = (root / "templates/dashboard/_hr_management_sidebar_children.html").read_text(encoding="utf-8")

    assert '>Work Rules</span>' in sidebar
    assert "['admin.policies', 'admin.employee_capabilities']" in sidebar
    assert ">Employee Capability</span>" not in sidebar


def test_tier_gated_ui_contract_keeps_requested_state_separate_from_effective(tmp_path, monkeypatch):
    _actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_client_feature_enabled", lambda *_args, **_kwargs: False)

    created = client.post(
        "/api/admin/employee-capabilities/settings",
        json={
            "scope_type": "TENANT",
            "effective_from": "2026-01-01",
            "capabilities": {"patrol.ops": True},
        },
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert created.status_code == 200

    effective = client.get(
        "/api/admin/employee-capabilities/effective?scope_type=TENANT&date=2026-09-25"
    )
    assert effective.status_code == 200
    decision = effective.get_json()["data"]["capabilities"]["patrol.ops"]
    assert decision["requested_enabled"] is True
    assert decision["enabled"] is False
    assert decision["reason"] == "tier_not_entitled"


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_employee_capability_browser_layout_has_vertical_fields_and_responsive_cards(tmp_path, monkeypatch):
    _actor, _employee, _current_user, _client = _authenticated_client(tmp_path, monkeypatch)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            page_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(
                f"http://127.0.0.1:{port}/dashboard/admin/employee-capabilities",
                wait_until="networkidle",
            )

            assert page.locator(".employee-capability-hero, .employee-capability-notice").count() == 0
            assert page.locator("[data-capability-card]").count() == len(presensi.EMPLOYEE_CAPABILITY_CATALOG)
            assert page.locator("[data-capability-card][data-capability-key='attendance.break_time']").is_visible()
            assert page.locator("[data-capability-history]").is_visible()
            assert page.locator("[data-capability-project-panel]").is_visible()
            page.locator('[data-capability-target-radio][value="POSITION"]').check()
            assert page.locator("[data-capability-position-row]").is_visible()
            assert page.locator("[data-capability-employee-row]").is_hidden()
            page.locator('[data-capability-target-radio][value="EMPLOYEE"]').check()
            assert page.locator("[data-capability-employee-row]").is_visible()
            assert page.locator("[data-capability-position-row]").is_hidden()
            page.locator('[data-capability-target-radio][value="CONTEXT"]').check()
            assert page.locator("[data-capability-employee-row]").is_hidden()
            assert page.locator("[data-capability-position-row]").is_hidden()
            field_direction = page.locator(".employee-capability-shell .form-row").first.evaluate(
                "element => getComputedStyle(element).flexDirection"
            )
            assert field_direction == "column"
            assert page.locator(".employee-capability-shell .field-help").count() == 0
            assert page.locator("[data-capability-site]").bounding_box()["width"] > 0
            assert page.locator("[data-capability-save]").inner_text() == "Simpan"
            assert page.locator("[data-capability-save]").evaluate("el => getComputedStyle(el).color") == "rgb(255, 255, 255)"
            assert page.locator(".capability-grid").evaluate_all(
                "els => els.every(el => getComputedStyle(el).gridTemplateColumns.split(' ').length === 3)"
            )
            leave_parent = page.locator("[data-capability-toggle][data-capability-key='leave.request']")
            leave_parent.uncheck(force=True)
            annual_leave = page.locator("[data-capability-toggle][data-capability-key='leave.annual']")
            assert annual_leave.is_disabled()
            assert annual_leave.locator("xpath=ancestor-or-self::*[@data-capability-card][1]").get_attribute("aria-disabled") == "true"
            assert page.get_by_text("Toggle configurable mengatur availability.", exact=False).count() == 0
            for width in (1440, 390):
                page.set_viewport_size({"width": width, "height": 1000})
                toolbar = page.locator("[data-capability-toolbar]")
                assert toolbar.is_visible()
                page.locator('[data-capability-target-radio][value="POSITION"]').check()
                assert page.locator("[data-capability-position-row]").is_visible()
                page.locator('[data-capability-target-radio][value="EMPLOYEE"]').check()
                assert page.locator("[data-capability-employee-row]").is_visible()
                page.locator('[data-capability-target-radio][value="CONTEXT"]').check()
                assert page.locator("[data-capability-employee-row]").is_hidden()
                assert page.locator("[data-capability-position-row]").is_hidden()
                page.screenshot(path=str(tmp_path / f"capability-scope-{width}.png"), full_page=True)
            assert page_errors == []
            browser.close()
    finally:
        server.stop()
