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
    assert "Tidak ada migrasi pada slice ini" in html
    assert "Attendance hari ini tetap menggunakan flow legacy" in html
    assert 'data-effective-url="/api/admin/employee-capabilities/effective"' in html
    assert 'data-save-url="/api/admin/employee-capabilities/settings"' in html
    assert 'data-capability-key="attendance.break_time"' in html
    assert 'data-capability-key="leave.request"' in html
    assert 'data-capability-key="patrol.ops"' in html
    assert 'id="capability-scope-type"' in html
    assert 'id="capability-effective-from"' in html


def test_employee_capability_ui_uses_vertical_fields_and_canonical_api_only():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/admin_employee_capabilities.html").read_text(encoding="utf-8")
    styles = (root / "static/css/employee_capabilities.css").read_text(encoding="utf-8")
    script = (root / "static/js/employee_capabilities.js").read_text(encoding="utf-8")

    assert ".employee-capability-shell .form-row" in styles
    assert "flex-direction: column" in styles
    assert template.index('class="field-label" for="capability-client-id"') < template.index('id="capability-client-id"')
    assert "root.dataset.effectiveUrl" in script
    assert "root.dataset.saveUrl" in script
    assert "/dashboard/admin/policies/create" not in script
    assert "/dashboard/admin/policies/leave-policy/save" not in script
    assert "EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED" not in script


def test_employee_capability_sidebar_entry_is_hr_superadmin_only():
    root = Path(__file__).resolve().parents[1]
    sidebar = (root / "templates/dashboard/_hr_management_sidebar_children.html").read_text(encoding="utf-8")

    assert "user.role == 'hr_superadmin'" in sidebar
    assert "url_for('admin.employee_capabilities')" in sidebar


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

            assert page.get_by_role("heading", name="Employee Capability", exact=True).is_visible()
            assert page.get_by_text("Legacy tetap aktif", exact=True).is_visible()
            assert page.locator("[data-capability-card]").count() == len(presensi.EMPLOYEE_CAPABILITY_CATALOG)
            assert page.locator("[data-capability-key='attendance.break_time']").is_visible()
            field_direction = page.locator(".employee-capability-shell .form-row").first.evaluate(
                "element => getComputedStyle(element).flexDirection"
            )
            assert field_direction == "column"
            assert page_errors == []
            browser.close()
    finally:
        server.stop()
