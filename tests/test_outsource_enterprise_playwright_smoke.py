import socket
import sys
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


def _free_port() -> int:
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]
    sock.close()
    return int(port)


class _ServerThread(threading.Thread):
    def __init__(self, flask_app, port: int):
        super().__init__(daemon=True)
        self.server = make_server("127.0.0.1", port, flask_app)
        self.ctx = flask_app.app_context()

    def run(self):
        self.ctx.push()
        self.server.serve_forever()

    def stop(self):
        self.server.shutdown()
        self.ctx.pop()


def _seed_outsource_employee():
    result = presensi._provision_tenant_foundation(
        tenant_name="Playwright Outsource Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )
    tenant_id = result["tenant_id"]
    presensi._set_owner_console_addons(
        [
            presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
            presensi.ADDON_PATROL_OPS,
            presensi.ADDON_PATROL,
        ],
        tenant_id,
    )
    site = presensi._list_sites_for_tenant(tenant_id)[0]
    client_id = int(site["client_id"])
    presensi._create_employee(
        nik="PW-OUT-001",
        name="Playwright Employee",
        email="playwright.employee@test.local",
        no_hp="0812999001",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        site_id=int(site["id"]),
        client_id=client_id,
        tenant_id=tenant_id,
    )
    user_id = presensi._create_user(
        name="Playwright Employee",
        email="playwright.employee@test.local",
        role="employee",
        password="secret123",
        tenant_id=tenant_id,
        client_id=client_id,
        site_id=int(site["id"]),
        tier="enterprise",
    )
    presensi._create_assignment(
        user_id,
        int(site["id"]),
        None,
        "Security Guard",
        "2026-06-01",
        None,
        "ACTIVE",
    )
    return tenant_id


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_outsource_employee_v2_group_shell_back_forward_smoke(tmp_path, monkeypatch):
    db_path = tmp_path / "playwright_outsource.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-playwright-smoke")
    presensi._init_db()
    _seed_outsource_employee()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch()
            context = browser.new_context(base_url=base_url)
            login = context.request.post(
                f"{base_url}/api/auth/login",
                data={
                    "identifier": "playwright.employee@test.local",
                    "password": "secret123",
                    "login_type": "email",
                },
            )
            assert login.status == 200

            page = context.new_page()
            page.goto(f"{base_url}/dashboard/pegawai-enterprise/attendance", wait_until="networkidle")
            assert page.locator("[data-v2-group-root]").get_attribute("data-v2-group") == "attendance"
            page.locator('[data-v2-panel-link][data-v2-panel-key="attendance_permission"]').click()
            page.wait_for_url("**/dashboard/pegawai-enterprise/attendance/permission")
            assert page.locator("[data-v2-group-root]").get_attribute("data-v2-active-panel") == "attendance_permission"
            page.go_back(wait_until="networkidle")
            assert page.locator("[data-v2-group-root]").get_attribute("data-v2-active-panel") == "attendance_check"
            page.go_forward(wait_until="networkidle")
            assert page.locator("[data-v2-group-root]").get_attribute("data-v2-active-panel") == "attendance_permission"
            browser.close()
    finally:
        server.stop()
