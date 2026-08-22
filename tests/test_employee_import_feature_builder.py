from __future__ import annotations

import json
from pathlib import Path
import shutil
import sqlite3
import socket
import threading

import pytest
from werkzeug.serving import make_server

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

import app as presensi


def _free_port():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return int(port)


class _ServerThread(threading.Thread):
    def __init__(self, application, port):
        super().__init__(daemon=True)
        self.server = make_server("127.0.0.1", port, application, threaded=True)

    def run(self):
        self.server.serve_forever()

    def stop(self):
        self.server.shutdown()


def _launch_chromium(playwright):
    candidates = [
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return playwright.chromium.launch(executable_path=str(candidate))
    try:
        return playwright.chromium.launch()
    except Exception as exc:
        pytest.skip(f"Chromium browser binary is not available: {exc}")


@pytest.fixture()
def feature_builder_app(tmp_path, monkeypatch):
    db_path = tmp_path / "employee-import-feature-builder.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "employee-import-feature-builder-secret")
    presensi._init_db()
    tenant_a = presensi._provision_tenant(
        "Feature Builder A", "company", slug="feature-builder-a"
    )
    tenant_b = presensi._provision_tenant(
        "Feature Builder B", "company", slug="feature-builder-b"
    )
    application = presensi.create_app()
    application.config.update(
        TESTING=True,
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
    )
    return application, db_path, tenant_a, tenant_b


def _owner_login(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 0,
            "email": "owner-feature-builder@test.local",
            "role": presensi.OWNER_ROLE_PLATFORM,
            "name": "Platform Owner",
            "tier": "enterprise",
        }
        session["csrf_token"] = "feature-builder-csrf"


def test_owner_can_enable_package_independent_employee_import_per_tenant(
    feature_builder_app,
):
    application, db_path, tenant_a, tenant_b = feature_builder_app
    with application.test_client() as client:
        _owner_login(client)
        initial_a = client.get(f"/api/owner/addons?tenant_id={tenant_a}")
        initial_b = client.get(f"/api/owner/addons?tenant_id={tenant_b}")
        update = client.post(
            "/api/owner/addons",
            json={
                "tenant_id": tenant_a,
                "independent_features": {
                    presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True,
                },
            },
            headers={"X-CSRF-Token": "feature-builder-csrf"},
        )
        after_a = client.get(f"/api/owner/addons?tenant_id={tenant_a}")
        after_b = client.get(f"/api/owner/addons?tenant_id={tenant_b}")

    assert initial_a.status_code == initial_b.status_code == update.status_code == 200
    assert initial_a.get_json()["data"]["independent_features"] == {
        presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: False,
        presensi.DUTY_COVERAGE_FEATURE_FLAG: False,
    }
    payload_a = after_a.get_json()["data"]
    payload_b = after_b.get_json()["data"]
    assert payload_a["independent_features"][presensi.EMPLOYEE_IMPORT_FEATURE_FLAG] is True
    assert payload_a["employee_import_feature_state"] == {
        "enabled": True,
        "feature_flag": presensi.EMPLOYEE_IMPORT_FEATURE_FLAG,
        "global_enabled": True,
        "package_independent": True,
        "source_of_truth": "tenant_app_setting",
        "tenant_enabled": True,
        "tenant_id": tenant_a,
    }
    assert payload_b["independent_features"][presensi.EMPLOYEE_IMPORT_FEATURE_FLAG] is False
    assert payload_b["employee_import_feature_state"]["enabled"] is False
    assert payload_a["addons"] == initial_a.get_json()["data"]["addons"]

    conn = sqlite3.connect(db_path)
    row = conn.execute(
        "SELECT action, before_json, after_json FROM audit_logs "
        "WHERE tenant_id=? AND entity_type='owner_independent_feature' "
        "ORDER BY id DESC LIMIT 1",
        (tenant_a,),
    ).fetchone()
    conn.close()
    assert row is not None
    assert row[0] == "OWNER_INDEPENDENT_FEATURE_UPDATE"
    assert json.loads(row[1])[presensi.EMPLOYEE_IMPORT_FEATURE_FLAG] is False
    assert json.loads(row[2])[presensi.EMPLOYEE_IMPORT_FEATURE_FLAG] is True


def test_global_kill_switch_overrides_but_does_not_erase_tenant_choice(
    feature_builder_app,
):
    application, _, tenant_a, _ = feature_builder_app
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, tenant_a
    )
    application.config["EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED"] = False

    with application.test_client() as client:
        _owner_login(client)
        payload = client.get(f"/api/owner/addons?tenant_id={tenant_a}").get_json()["data"]

    assert payload["independent_features"][presensi.EMPLOYEE_IMPORT_FEATURE_FLAG] is True
    assert payload["employee_import_feature_state"]["global_enabled"] is False
    assert payload["employee_import_feature_state"]["tenant_enabled"] is True
    assert payload["employee_import_feature_state"]["enabled"] is False


def test_owner_console_renders_independent_feature_separately_from_package_cards(
    feature_builder_app,
):
    application, _, _, _ = feature_builder_app
    with application.test_client() as client:
        _owner_login(client)
        page = client.get("/dashboard/owner")

    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "Fitur Independen" in html
    assert "Bulk Import Employee (XLSX)" in html
    assert 'data-owner-independent-feature' in html
    assert 'data-owner-addon value="employee_import_xlsx_create_only"' not in html


def test_owner_rejects_unknown_independent_feature(feature_builder_app):
    application, _, tenant_a, _ = feature_builder_app
    with application.test_client() as client:
        _owner_login(client)
        response = client.post(
            "/api/owner/addons",
            json={
                "tenant_id": tenant_a,
                "independent_features": {"unknown_feature": True},
            },
            headers={"X-CSRF-Token": "feature-builder-csrf"},
        )

    assert response.status_code == 422
    assert "tidak dikenal" in response.get_json()["message"]


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_owner_browser_toggle_persists_after_reload_without_package_save(
    feature_builder_app,
):
    application, _, tenant_a, _ = feature_builder_app
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    serializer = application.session_interface.get_signing_serializer(application)
    assert serializer is not None
    cookie_value = serializer.dumps(
        {
            "user": {
                "id": 0,
                "email": "owner-feature-builder@test.local",
                "role": presensi.OWNER_ROLE_PLATFORM,
                "name": "Platform Owner",
                "tier": "enterprise",
            },
            "csrf_token": "feature-builder-browser-csrf",
        }
    )
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context()
            context.add_cookies(
                [
                    {
                        "name": application.config.get("SESSION_COOKIE_NAME", "session"),
                        "value": cookie_value,
                        "url": base_url,
                    }
                ]
            )
            page = context.new_page()
            page.goto(f"{base_url}/dashboard/owner")
            with page.expect_response(
                lambda response: "/api/owner/addons" in response.url
                and f"tenant_id={tenant_a}" in response.url
            ):
                page.select_option("[data-owner-tenant-select]", str(tenant_a))
            toggle = page.locator(
                f'[data-owner-independent-feature][value="{presensi.EMPLOYEE_IMPORT_FEATURE_FLAG}"]'
            )
            toggle.check()
            page.locator("[data-owner-save-independent-features]").click()
            page.locator("[data-owner-console-status]").filter(
                has_text="Fitur independen tenant tersimpan."
            ).wait_for()
            page.reload()
            with page.expect_response(
                lambda response: "/api/owner/addons" in response.url
                and f"tenant_id={tenant_a}" in response.url
            ):
                page.select_option("[data-owner-tenant-select]", str(tenant_a))
            page.wait_for_function(
                "document.querySelector('[data-owner-independent-feature][value=\"employee_import_xlsx_create_only\"]')?.checked === true"
            )
            assert toggle.is_checked()
            context.close()
            browser.close()
    finally:
        server.stop()
