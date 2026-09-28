import shutil

import pytest

import app as presensi
from tests.test_employee_capability_phase3 import _authenticated_client
from tests.test_employee_capability_full_migration import _seed_legacy_values_and_attendance
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread, _free_port, _launch_chromium, sync_playwright,
)


def _policy_snapshot():
    conn = presensi._db_connect()
    try:
        return {
            table: [tuple(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY id")]
            for table in ("employee_capability_attendance_rules", "employee_capability_leave_rules", "attendance")
        }
    finally:
        conn.close()


def test_uat_freeze_blocks_admin_and_client_writers_without_changing_data(tmp_path, monkeypatch):
    actor, employee, current_user, client = _authenticated_client(tmp_path, monkeypatch)
    policy_id, leave_id = _seed_legacy_values_and_attendance(actor)
    monkeypatch.setenv("LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED", "0")
    before = _policy_snapshot()
    headers = {"X-CSRF-Token": "csrf-test"}
    admin_urls = [
        "/dashboard/admin/policies/create",
        f"/dashboard/admin/policies/{policy_id}/update",
        f"/dashboard/admin/policies/{policy_id}/end",
        f"/dashboard/admin/policies/{policy_id}/delete",
        "/dashboard/admin/policies/leave-policy/save",
    ]
    for url in admin_urls:
        response = client.post(url, data={"policy_id": leave_id, "csrf_token": "csrf-test"}, headers=headers)
        assert response.status_code == 409, (url, response.status_code)
        assert response.get_json()["code"] == "LEGACY_EMPLOYEE_POLICY_WRITES_DISABLED"

    current_user["user"] = presensi.User(
        id=actor.id, email=actor.email, name=actor.name, role="client_admin",
        tenant_id=actor.tenant_id, tier="enterprise", client_id=50200, site_id=50300,
    )
    for url in [
        "/client/policies/create",
        f"/client/policies/{policy_id}/update",
        f"/client/policies/{policy_id}/end",
    ]:
        response = client.post(url, data={"csrf_token": "csrf-test"}, headers=headers)
        assert response.status_code == 409, (url, response.status_code)
        assert response.get_json()["code"] == "LEGACY_EMPLOYEE_POLICY_WRITES_DISABLED"
    assert _policy_snapshot() == before

    current_user["user"] = employee
    denied = client.post(admin_urls[0], data={"csrf_token": "csrf-test"}, headers=headers)
    assert denied.status_code == 302
    with client.application.test_request_context():
        assert denied.headers["Location"] == presensi.url_for("dashboard_employee")
    assert client.post("/client/policies/create", data={"csrf_token": "csrf-test"}, headers=headers).status_code == 403

    # Restoring the switch reopens the existing writer without restoring a database.
    current_user["user"] = actor
    monkeypatch.setenv("LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED", "1")
    response = client.post(f"/dashboard/admin/policies/{policy_id}/end", data={"csrf_token": "csrf-test"}, headers=headers)
    assert response.status_code == 302
    assert presensi._get_policy_by_id(policy_id)["effective_to"] == presensi._today_key()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_uat_freeze_browser_without_banner_and_stale_form_rejection(tmp_path, monkeypatch):
    _actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    monkeypatch.setenv("LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED", "0")
    server = _ServerThread(client.application, _free_port())
    port = server.server.server_port
    server.start()
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            page = browser.new_page(viewport={"width": 1440, "height": 1000})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}/dashboard/admin/employee-capabilities", wait_until="networkidle")
            assert page.locator(".employee-capability-hero, .employee-capability-notice").count() == 0
            assert page.locator(".work-rules-parent-tabs").get_by_text("Policies", exact=True).count() == 0
            csrf = page.locator("[data-employee-capability-page]").get_attribute("data-csrf-token")
            response = page.request.post(
                f"http://127.0.0.1:{port}/dashboard/admin/policies/create",
                form={"csrf_token": csrf, "effective_from": "2026-01-01"},
            )
            assert response.status == 409
            assert response.json()["code"] == "LEGACY_EMPLOYEE_POLICY_WRITES_DISABLED"
            page.screenshot(path=str(tmp_path / "uat-freeze-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.locator(".employee-capability-hero, .employee-capability-notice").count() == 0
            page.screenshot(path=str(tmp_path / "uat-freeze-mobile.png"), full_page=True)
            assert errors == []
            browser.close()
    finally:
        server.stop()


def test_uat_freeze_keeps_capability_authority_and_work_rules_available(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    _seed_legacy_values_and_attendance(actor)
    backup = tmp_path / "before-cutover.db"
    shutil.copy2(presensi.DB_PATH, backup)
    preflight = presensi._employee_capability_migration_preflight(tenant_id=actor.tenant_id)
    presensi._employee_capability_migration_apply(
        tenant_id=actor.tenant_id,
        expected_checksum=preflight["source_checksum"], backup_path=str(backup),
    )
    monkeypatch.setenv("LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED", "0")
    before = _policy_snapshot()
    for query in ("tab=policies", "tab=policies&policy_child_tab=leave-policy"):
        response = client.get("/dashboard/admin/policies?" + query)
        assert response.status_code == 302
    for query in (
        "tab=shift", "tab=shift&shift_tab=holiday-calendar",
        "tab=policies&policy_child_tab=break-management",
    ):
        response = client.get("/dashboard/admin/policies?" + query)
        assert response.status_code == 200
        assert b'hr-binder-tab__label">Policies</span>' not in response.data
    page = client.get("/dashboard/admin/employee-capabilities")
    assert page.status_code == 200
    assert b"employee-capability-hero" not in page.data
    assert b"employee-capability-notice" not in page.data
    response = client.post(
        "/api/admin/employee-capabilities/settings",
        json={"scope_type": "SITE", "site_id": 50300,
              "effective_from": "2026-01-01",
              "capabilities": {"attendance.gps": True, "leave.annual": True}},
        headers={"X-CSRF-Token": "csrf-test"},
    )
    assert response.status_code == 200
    # Fresh HTTP read proves the canonical setting persisted despite opposing old flags.
    effective = client.get(
        "/api/admin/employee-capabilities/effective?scope_type=SITE&site_id=50300&date=2026-09-28"
    ).get_json()["data"]
    assert effective["cutover_active"] is True
    assert effective["capabilities"]["attendance.gps"]["enabled"] is True
    assert effective["capabilities"]["leave.annual"]["enabled"] is True
    assert _policy_snapshot() == before
