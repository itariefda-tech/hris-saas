import socket
import os
import shutil
import sys
import threading
from datetime import date, timedelta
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
    while True:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = int(sock.getsockname()[1])
        sock.close()
        if port >= 10000 and port not in {6665, 6666, 6667, 6668, 6669}:
            return port


class _ServerThread(threading.Thread):
    def __init__(self, flask_app, port: int, *, ssl_context=None):
        super().__init__(daemon=True)
        self.server = make_server("127.0.0.1", port, flask_app, ssl_context=ssl_context, threaded=True)

    def run(self):
        self.server.serve_forever()

    def stop(self):
        self.server.shutdown()


def _launch_chromium(playwright, *, args=None):
    cli_args = list(args or [])
    if not any(arg.startswith("--explicitly-allowed-ports") for arg in cli_args):
        cli_args.append("--explicitly-allowed-ports=1-65535")
    configured_path = os.getenv("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH")
    candidates = [
        configured_path,
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("msedge"),
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return playwright.chromium.launch(executable_path=str(candidate), args=cli_args)
    try:
        return playwright.chromium.launch(args=cli_args)
    except Exception as exc:
        pytest.skip(f"Chromium browser binary is not available: {exc}")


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


def _seed_attendance_core_users():
    tenant_id = _seed_outsource_employee()
    site = presensi._list_sites_for_tenant(tenant_id)[0]
    admin_email = "playwright.attendance.admin@test.local"
    presensi._create_user(
        name="Playwright Attendance Admin",
        email=admin_email,
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        client_id=int(site["client_id"]),
        site_id=int(site["id"]),
        tier="enterprise",
    )
    return {
        "tenant_id": tenant_id,
        "client_id": int(site["client_id"]),
        "site_id": int(site["id"]),
        "admin_email": admin_email,
        "employee_email": "playwright.employee@test.local",
    }


def _login_browser_context(context, base_url: str, identifier: str):
    response = context.request.post(
        f"{base_url}/api/auth/login",
        data={
            "identifier": identifier,
            "password": "secret123",
            "login_type": "email",
        },
    )
    assert response.status == 200, response.text()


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
            browser = _launch_chromium(p)
            context = browser.new_context(base_url=base_url)
            _login_browser_context(context, base_url, "playwright.employee@test.local")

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


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_attendance_core_admin_holiday_and_break_crud_persist_after_reload(tmp_path, monkeypatch):
    db_path = tmp_path / "playwright_attendance_core_admin.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-playwright-attendance-core")
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    presensi._init_db()
    seeded = _seed_attendance_core_users()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            _login_browser_context(context, base_url, seeded["admin_email"])
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))

            page.goto(
                f"{base_url}/dashboard/admin/policies?tab=policies&policy_child_tab=list",
                wait_until="networkidle",
            )
            assert page.locator('nav[aria-label="Work Rules Workspace Tabs"] a').count() == 4
            assert page.locator("#leave-policy-create").is_visible()
            assert page.locator("#policy-effective-preview").is_visible()
            page.locator("#work-rules-project-filter").select_option(str(seeded["site_id"]))
            page.wait_for_load_state("networkidle")
            assert page.locator(".policy-preview-group").count() == 2
            policy_form = page.locator("[data-policy-form]")
            info_button = policy_form.locator('[data-modal-open="policyInfoModal"]')
            assert info_button.is_visible()
            assert policy_form.get_by_role("button", name="Simpan").is_visible()
            assert info_button.bounding_box()["x"] < policy_form.get_by_role("button", name="Simpan").bounding_box()["x"]
            info_button.click()
            info_modal = page.locator("#policyInfoModal")
            assert info_modal.get_attribute("aria-hidden") == "false"
            assert info_modal.get_by_text("Policies mengontrol fitur dan akses pada Employee Dashboard").is_visible()
            info_modal.get_by_role("button", name="Tutup").click()
            assert info_modal.get_attribute("aria-hidden") == "true"

            page.goto(
                f"{base_url}/dashboard/admin/policies?tab=shift&shift_tab=holiday-calendar",
                wait_until="networkidle",
            )
            holiday_form = page.locator("[data-holiday-form]")
            save_box = holiday_form.locator("[data-holiday-submit]").bounding_box()
            reset_box = holiday_form.locator("[data-holiday-reset]").bounding_box()
            status_box = holiday_form.locator("[data-holiday-status]").bounding_box()
            assert abs(
                (status_box["y"] + status_box["height"] / 2)
                - (save_box["y"] + save_box["height"] / 2)
            ) <= 4
            assert status_box["x"] > reset_box["x"]
            holiday_workspace = page.locator("[data-holiday-root]")
            holiday_cards = holiday_workspace.locator(":scope > section.card")
            first_card_box = holiday_cards.nth(0).bounding_box()
            second_card_box = holiday_cards.nth(1).bounding_box()
            assert second_card_box["y"] - (first_card_box["y"] + first_card_box["height"]) >= 15
            list_header = page.locator(".holiday-list-header")
            filter_box = page.locator("[data-holiday-status-filter]").bounding_box()
            header_box = list_header.bounding_box()
            assert filter_box["x"] + filter_box["width"] >= header_box["x"] + header_box["width"] - 2
            holiday_form.locator('[name="name"]').fill("Playwright Holiday")
            holiday_form.locator('[name="holiday_date"]').fill("2026-12-25")
            holiday_form.locator('[name="effective_from"]').fill("2026-12-25")
            holiday_form.locator('[name="recurrence_type"]').select_option("yearly")
            holiday_form.locator("[data-holiday-submit]").click()
            page.locator("[data-holiday-status]").filter(has_text="Holiday berhasil dibuat.").wait_for()
            assert "Playwright Holiday" in page.locator("[data-holiday-body]").inner_text()

            page.reload(wait_until="networkidle")
            assert "Playwright Holiday" in page.locator("[data-holiday-body]").inner_text()
            page.locator('[data-holiday-edit]').click()
            holiday_form = page.locator("[data-holiday-form]")
            holiday_form.locator('[name="name"]').fill("Playwright Holiday Updated")
            holiday_form.locator("[data-holiday-submit]").click()
            page.locator("[data-holiday-status]").filter(has_text="Holiday berhasil diperbarui.").wait_for()
            page.locator('[data-holiday-archive]').click()
            page.locator("[data-holiday-status]").filter(has_text="Holiday berhasil di-archive.").wait_for()
            page.locator("[data-holiday-status-filter]").select_option("archived")
            page.locator("[data-holiday-status]").filter(has_text="1 holiday dimuat.").wait_for()
            holiday_rows = page.locator("[data-holiday-body]").inner_text()
            assert "Playwright Holiday Updated" in holiday_rows
            assert "archived" in holiday_rows

            page.goto(
                f"{base_url}/dashboard/admin/policies?tab=policies&policy_child_tab=break-management",
                wait_until="networkidle",
            )
            break_form = page.locator("[data-break-form]")
            break_workspace = page.locator("[data-break-root]")
            break_cards = break_workspace.locator(":scope > section.card")
            break_first_box = break_cards.nth(0).bounding_box()
            break_second_box = break_cards.nth(1).bounding_box()
            assert break_second_box["y"] - (break_first_box["y"] + break_first_box["height"]) >= 15
            break_header = page.locator(".break-list-header")
            break_filter_box = page.locator("[data-break-status-filter]").bounding_box()
            break_header_box = break_header.bounding_box()
            assert break_filter_box["x"] + break_filter_box["width"] >= break_header_box["x"] + break_header_box["width"] - 2
            break_form.locator("[data-break-status]").filter(has_text="0 break schedule dimuat.").wait_for()
            break_save_box = break_form.locator("[data-break-submit]").bounding_box()
            break_reset_box = break_form.locator("[data-break-reset]").bounding_box()
            break_status_box = break_form.locator("[data-break-status]").bounding_box()
            assert abs(
                (break_status_box["y"] + break_status_box["height"] / 2)
                - (break_save_box["y"] + break_save_box["height"] / 2)
            ) <= 4
            assert break_status_box["x"] > break_reset_box["x"]
            break_form.locator('[name="name"]').fill("Playwright Site Break")
            break_form.locator('[name="scope_type"]').select_option("SITE")
            break_form.locator('[name="site_id"]').select_option(str(seeded["site_id"]))
            break_form.locator('[name="break_minutes"]').fill("45")
            break_form.locator('[name="break_start"]').fill("12:00")
            break_form.locator('[name="break_end"]').fill("12:45")
            break_form.locator('[name="effective_from"]').fill("2026-08-01")
            break_form.locator("[data-break-submit]").click()
            page.locator("[data-break-status]").filter(has_text="Break schedule berhasil dibuat.").wait_for()
            assert "Playwright Site Break" in page.locator("[data-break-body]").inner_text()

            page.reload(wait_until="networkidle")
            assert "Playwright Site Break" in page.locator("[data-break-body]").inner_text()
            page.locator('[data-break-edit]').click()
            break_form = page.locator("[data-break-form]")
            break_form.locator('[name="name"]').fill("Playwright Site Break Updated")
            break_form.locator('[name="break_minutes"]').fill("30")
            break_form.locator("[data-break-submit]").click()
            page.locator("[data-break-status]").filter(has_text="Break schedule berhasil diperbarui.").wait_for()
            page.locator('[data-break-archive]').click()
            page.locator("[data-break-status]").filter(has_text="Break schedule berhasil di-archive.").wait_for()
            page.locator("[data-break-status-filter]").select_option("archived")
            page.locator("[data-break-status]").filter(has_text="1 break schedule dimuat.").wait_for()
            break_rows = page.locator("[data-break-body]").inner_text()
            assert "Playwright Site Break Updated" in break_rows
            assert "archived" in break_rows

            page.set_viewport_size({"width": 390, "height": 844})
            page.reload(wait_until="networkidle")
            assert page.locator("[data-break-form]").is_visible()
            assert page.locator("[data-break-body]").is_visible()
            assert page_errors == []
            browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_attendance_core_employee_leave_and_regularization_lifecycle_persists(tmp_path, monkeypatch):
    db_path = tmp_path / "playwright_attendance_core_employee.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-playwright-attendance-employee")
    presensi._init_db()
    seeded = _seed_attendance_core_users()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    leave_date = (date.today() + timedelta(days=1)).isoformat()
    regularization_date = (date.today() + timedelta(days=2)).isoformat()

    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(base_url=base_url, viewport={"width": 1280, "height": 900})
            _login_browser_context(context, base_url, seeded["employee_email"])
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda error: page_errors.append(str(error)))
            page.goto(f"{base_url}/dashboard/pegawai-enterprise/attendance/permission", wait_until="networkidle")

            leave_form = page.locator("[data-v2-leave-form]")
            leave_form.locator('[name="date_from"]').fill(leave_date)
            leave_form.locator('[name="date_to"]').fill(leave_date)
            leave_form.locator('[name="reason"]').fill("Playwright leave lifecycle")
            leave_form.locator("[data-v2-leave-save-draft]").click()
            leave_draft = page.locator("[data-v2-leave-list] .permission-history-item").filter(
                has_text="Playwright leave lifecycle"
            )
            leave_draft.locator("[data-v2-leave-submit]").wait_for()
            assert "Draft" in leave_draft.inner_text()
            leave_draft.locator("[data-v2-leave-submit]").click()
            leave_submitted = page.locator("[data-v2-leave-list] .permission-history-item").filter(
                has_text="Playwright leave lifecycle"
            )
            leave_submitted.filter(has_text="Submitted").wait_for()
            leave_submitted.locator("[data-v2-leave-cancel]").click()
            page.locator("[data-v2-leave-list] .permission-history-item").filter(
                has_text="Playwright leave lifecycle"
            ).filter(has_text="Cancelled").wait_for()

            regularization_form = page.locator("[data-v2-regularization-form]")
            regularization_form.locator('[name="work_date"]').fill(regularization_date)
            regularization_form.locator('[name="time"]').fill("08:00")
            regularization_form.locator('[name="reason"]').fill("Playwright regularization lifecycle")
            regularization_form.locator('button[value="draft"]').click()
            regularization_draft = page.locator(
                "[data-v2-regularization-list] .permission-history-item"
            ).filter(has_text="Playwright regularization lifecycle")
            regularization_draft.locator("[data-v2-regularization-submit]").wait_for()
            assert "Draft" in regularization_draft.inner_text()
            regularization_draft.locator("[data-v2-regularization-submit]").click()
            regularization_submitted = page.locator(
                "[data-v2-regularization-list] .permission-history-item"
            ).filter(has_text="Playwright regularization lifecycle")
            regularization_submitted.filter(has_text="Submitted").wait_for()
            regularization_submitted.locator("[data-v2-regularization-cancel]").click()
            page.locator("[data-v2-regularization-list] .permission-history-item").filter(
                has_text="Playwright regularization lifecycle"
            ).filter(has_text="Cancelled").wait_for()

            page.reload(wait_until="networkidle")
            assert "Cancelled" in page.locator("[data-v2-leave-list]").inner_text()
            assert "Cancelled" in page.locator("[data-v2-regularization-list]").inner_text()
            assert page_errors == []
            browser.close()
    finally:
        server.stop()

    conn = presensi._db_connect()
    try:
        leave_statuses = [row["status"] for row in conn.execute("SELECT status FROM leave_requests").fetchall()]
        regularization_statuses = [
            row["status"] for row in conn.execute("SELECT status FROM attendance_correction_requests").fetchall()
        ]
    finally:
        conn.close()
    assert leave_statuses == ["cancelled"]
    assert regularization_statuses == ["CANCELLED"]
