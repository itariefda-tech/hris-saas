from __future__ import annotations

from io import BytesIO
import shutil
import socket
import sqlite3
import threading
from pathlib import Path

from openpyxl import load_workbook
import pytest
from werkzeug.serving import make_server

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None

import app as presensi


def _free_port():
    sock = socket.socket(); sock.bind(("127.0.0.1", 0))
    port = sock.getsockname()[1]; sock.close(); return int(port)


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
        shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("msedge"),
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


def _login(context, base_url, email):
    response = context.request.post(
        f"{base_url}/api/auth/login",
        data={"identifier": email, "password": "secret123", "login_type": "email"},
    )
    assert response.status == 200, response.text()


def _append(worksheet, **values):
    headers = [cell.value for cell in worksheet[1]]
    worksheet.append([values.get(header) for header in headers])


def _fill_template(source: Path, target: Path, *, number: str, valid: bool = True):
    workbook = load_workbook(source)
    phone_suffix = sum((index + 1) * ord(char) for index, char in enumerate(number)) % 100_000_000
    _append(
        workbook["Employees"], employee_number=number,
        full_name=f"Playwright {number}" if valid else None,
        email=f"{number.lower()}@example.test", phone=f"0812{phone_suffix:08d}",
        gender="male", marital_status="single", nationality="Indonesia",
        employment_type="permanent", example_only=False,
    )
    _append(
        workbook["Addresses"], employee_number=number, address_type="registered",
        address_line="Jl Playwright Phase 10", province="DKI", city="Jakarta",
        postal_code="10110", is_primary=True, is_same_as_registered=False,
        example_only=False,
    )
    workbook.save(target); workbook.close()


@pytest.fixture()
def phase10_browser(tmp_path, monkeypatch):
    db_path = tmp_path / "phase10-browser.db"
    storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "phase10-playwright-secret")
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    presensi._init_db()
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Phase 10 Browser A",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Phase 10 Browser B",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    presensi._create_user(
        "Phase 10 Admin A", "phase10-a@test.local", "hr_superadmin", "secret123",
        tenant_id=tenant_a, tier="enterprise",
    )
    presensi._create_user(
        "Phase 10 Admin B", "phase10-b@test.local", "hr_superadmin", "secret123",
        tenant_id=tenant_b, tier="enterprise",
    )
    application = presensi.create_app()
    application.config.update(
        TESTING=True,
        EMPLOYEE_IMPORT_STORAGE_ROOT=str(storage),
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
        EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, tenant_a
    )
    port = _free_port(); server = _ServerThread(application, port); server.start()
    yield application, db_path, f"http://127.0.0.1:{port}", tmp_path
    server.stop()


@pytest.fixture()
def phase10_review_buffer_browser(tmp_path, monkeypatch):
    db_path = tmp_path / "review-buffer-browser.db"
    storage = tmp_path / "private"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "review-buffer-playwright-secret")
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    presensi._init_db()
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Review Buffer Browser",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    presensi._create_user(
        "Review Buffer Admin", "review-buffer@test.local", "hr_superadmin", "secret123",
        tenant_id=tenant_id, tier="enterprise",
    )
    application = presensi.create_app()
    application.config.update(
        TESTING=True,
        EMPLOYEE_IMPORT_STORAGE_ROOT=str(storage),
        EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=True,
        EMPLOYEE_IMPORT_REVIEW_BUFFER_ENABLED=True,
    )
    presensi._set_owner_console_independent_features(
        {presensi.EMPLOYEE_IMPORT_FEATURE_FLAG: True}, tenant_id,
    )
    port = _free_port(); server = _ServerThread(application, port); server.start()
    yield application, db_path, f"http://127.0.0.1:{port}", tmp_path
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_review_buffer_browser_upload_select_approve_reload_and_persistence(phase10_review_buffer_browser):
    _, db_path, base_url, tmp_path = phase10_review_buffer_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
        _login(context, base_url, "review-buffer@test.local")
        page = context.new_page(); page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/admin/employees/import", wait_until="networkidle")
        assert "/dashboard/admin/employees/create" in page.url
        assert page.locator("[data-employee-import-modal]").evaluate("dialog => dialog.open")
        assert page.locator('[data-import-view-tab="upload"]').is_visible()
        assert page.locator('[data-import-view-tab="buffer"]').is_visible()

        template_path = tmp_path / "review-buffer-template.xlsx"
        template_response = context.request.get(
            f"{base_url}/dashboard/admin/employees/import/template.xlsx"
        )
        assert template_response.status == 200
        template_path.write_bytes(template_response.body())
        upload_path = tmp_path / "review-buffer-filled.xlsx"
        _fill_template(template_path, upload_path, number="BUFFER-PW-001")

        page.locator("[data-import-file]").set_input_files(upload_path)
        page.locator("[data-import-upload-button]").click()
        page.locator("[data-import-status]").filter(has_text="Kandidat masuk review buffer").wait_for(timeout=30000)
        batch_id = page.evaluate("new URL(location.href).searchParams.get('batch_id')")
        assert batch_id
        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE employee_number='BUFFER-PW-001'").fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_import_candidates WHERE batch_id=? AND status='NEEDS_REVIEW'",
            (batch_id,),
        ).fetchone()[0] == 1
        conn.close()

        page.locator('[data-import-view-tab="buffer"]').click()
        page.locator("[data-buffer-body]").get_by_text("BUFFER-PW-001", exact=True).wait_for()
        assert page.locator("[data-buffer-pagination-actions]").is_hidden()
        page.locator("[data-buffer-select]").check()
        assert page.locator("[data-buffer-selected-count]").inner_text() == "1"
        page.locator("[data-buffer-approve]").click()
        page.locator("[data-buffer-approve-confirm]").check()
        page.locator("[data-buffer-approve-submit]").click()
        page.locator("[data-buffer-operation-result]").filter(has_text="1 kandidat menjadi Employee Draft").wait_for(timeout=30000)
        page.locator("[data-buffer-body]").get_by_text("Sudah Masuk", exact=True).wait_for()

        page.reload(wait_until="networkidle")
        page.locator("[data-buffer-body]").get_by_text("BUFFER-PW-001", exact=True).wait_for()
        assert page.locator("[data-buffer-body]").get_by_text("Sudah Masuk", exact=True).is_visible()
        assert page.locator("[data-buffer-discard]").is_disabled()
        assert "1 kandidat sudah menjadi Employee Draft" in page.locator(
            "[data-buffer-discard-guidance]"
        ).inner_text()
        conn = sqlite3.connect(db_path)
        assert conn.execute(
            "SELECT COUNT(*) FROM employees WHERE employee_number='BUFFER-PW-001' AND is_active=0"
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_import_candidates WHERE batch_id=? AND status='IMPORTED'",
            (batch_id,),
        ).fetchone()[0] == 1
        conn.close()
        assert page_errors == []
        browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_review_buffer_browser_discard_batch_cleans_staging_and_survives_reload(
    phase10_review_buffer_browser,
):
    _, db_path, base_url, tmp_path = phase10_review_buffer_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
        _login(context, base_url, "review-buffer@test.local")
        page = context.new_page(); page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/admin/employees/import", wait_until="networkidle")

        template_path = tmp_path / "review-buffer-discard-template.xlsx"
        template_response = context.request.get(
            f"{base_url}/dashboard/admin/employees/import/template.xlsx"
        )
        assert template_response.status == 200
        template_path.write_bytes(template_response.body())
        upload_path = tmp_path / "review-buffer-discard-filled.xlsx"
        _fill_template(template_path, upload_path, number="BUFFER-PW-DISCARD")

        page.locator("[data-import-file]").set_input_files(upload_path)
        page.locator("[data-import-upload-button]").click()
        page.locator("[data-import-status]").filter(has_text="Kandidat masuk review buffer").wait_for(timeout=30000)
        batch_id = page.evaluate("new URL(location.href).searchParams.get('batch_id')")
        assert batch_id
        # Reopen the workspace without batch_id, matching an operator who returns
        # directly to the Review Buffer tab after the upload page was closed.
        page.goto(f"{base_url}/dashboard/admin/employees/import?view=buffer", wait_until="networkidle")
        page.locator("[data-buffer-body]").get_by_text("BUFFER-PW-DISCARD", exact=True).wait_for()
        discard_button = page.locator("[data-buffer-discard]")
        assert discard_button.is_enabled()
        confirmation_messages = []
        page.once(
            "dialog",
            lambda dialog: (confirmation_messages.append(dialog.message), dialog.dismiss()),
        )
        discard_button.click()
        assert confirmation_messages
        assert "Yakin ingin menghapus Review Buffer batch ini?" in confirmation_messages[0]
        conn = sqlite3.connect(db_path)
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_import_candidates WHERE batch_id=?", (batch_id,)
        ).fetchone()[0] == 1
        conn.close()

        page.once("dialog", lambda dialog: dialog.accept())
        with page.expect_response(lambda response: response.url.endswith("/buffer/discard")) as discard_response:
            discard_button.click()
        assert discard_response.value.status == 200, discard_response.value.text()
        page.locator("[data-buffer-operation-result]").filter(
            has_text="1 kandidat dan hasil validasi batch telah dihapus"
        ).wait_for(timeout=30000)
        assert "Review buffer telah dihapus" in page.locator("[data-import-status]").inner_text()
        assert page.locator("[data-buffer-empty]").is_visible()
        assert discard_button.is_disabled()

        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        batch = conn.execute(
            "SELECT review_status,storage_key,file_cleaned_at FROM employee_import_batches WHERE batch_id=?",
            (batch_id,),
        ).fetchone()
        assert batch["review_status"] == "DISCARDED" and batch["file_cleaned_at"]
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_import_candidates WHERE batch_id=?", (batch_id,)
        ).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_import_issues WHERE batch_id=?", (batch_id,)
        ).fetchone()[0] == 0
        assert conn.execute(
            """SELECT COUNT(*) FROM employee_import_batch_events
                 WHERE batch_id=? AND action='REVIEW_BUFFER_DISCARDED'""",
            (batch_id,),
        ).fetchone()[0] == 1
        assert conn.execute(
            "SELECT COUNT(*) FROM employees WHERE employee_number='BUFFER-PW-DISCARD'"
        ).fetchone()[0] == 0
        assert not (tmp_path / "private" / batch["storage_key"]).exists()
        conn.close()

        page.reload(wait_until="networkidle")
        page.locator("[data-buffer-empty]").wait_for()
        assert "Review buffer telah dihapus" in page.locator("[data-import-status]").inner_text()
        assert page.locator("[data-buffer-empty]").is_visible()
        assert page.locator("[data-buffer-discard]").is_disabled()
        assert page_errors == []
        browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase10_browser_download_blocker_retry_review_reload_mobile_and_cross_tenant(phase10_browser):
    _, db_path, base_url, tmp_path = phase10_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
        _login(context, base_url, "phase10-a@test.local")
        page = context.new_page(); page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(f"{base_url}/dashboard/admin/employees/import", wait_until="networkidle")
        assert page.locator("[data-employee-import-root]").count() == 1
        assert page.locator("[data-import-upload-form]").get_by_text(
            "Pilih atau jatuhkan template XLSX", exact=True
        ).is_visible()
        page.locator("[data-import-upload-button]").click()
        page.locator("[data-import-error-title]").filter(has_text="File wajib dipilih").wait_for()
        assert page.locator("[data-import-file]").evaluate("el => document.activeElement === el")

        with page.expect_download() as download_info:
            page.locator("[data-import-download]").click()
        template_path = tmp_path / "template-v3.xlsx"
        download_info.value.save_as(template_path)
        valid_path = tmp_path / "valid.xlsx"; invalid_path = tmp_path / "invalid.xlsx"
        _fill_template(template_path, valid_path, number="PW-P10-001", valid=True)
        _fill_template(template_path, invalid_path, number="PW-P10-BLOCK", valid=False)

        page.locator("[data-import-file]").set_input_files(invalid_path)
        page.locator("[data-import-upload-button]").click()
        page.locator("[data-import-status]").filter(has_text="Workbook belum dapat distaging").wait_for()
        assert page.locator("[data-import-issues-panel]").is_visible()
        assert "DOMAIN_VALIDATION_FAILED" in page.locator("[data-import-issues-body]").inner_text()

        page.locator("[data-import-reset]").click()
        page.locator("[data-import-file]").set_input_files(valid_path)
        upload_pattern = "**/dashboard/admin/employees/import/batches"
        page.route(upload_pattern, lambda route: route.abort())
        page.locator("[data-import-upload-button]").click()
        page.locator("[data-import-error-title]").filter(has_text="Upload ditolak").wait_for()
        assert page.locator("[data-import-retry-upload]").is_visible()
        page.unroute(upload_pattern)
        page.locator("[data-import-retry-upload]").click()
        page.locator("[data-import-status]").filter(has_text="Kandidat masuk review buffer").wait_for()
        batch_url = page.url
        assert "batch_id=" in batch_url
        assert page.locator("[data-import-preview-body]").get_by_text("PW-P10-001", exact=True).is_visible()

        page.go_back(wait_until="networkidle")
        page.locator("[data-import-status]").filter(has_text="Belum ada batch").wait_for()
        page.go_forward(wait_until="networkidle")
        page.locator("[data-import-status]").filter(has_text="Kandidat masuk review buffer").wait_for()

        page.locator('[data-import-view-tab="buffer"]').click()
        page.locator("[data-buffer-body]").get_by_text("PW-P10-001", exact=True).wait_for()
        page.locator("[data-buffer-select]").check()
        page.locator("[data-buffer-approve]").click()
        assert page.locator("[data-buffer-approve-confirm]").evaluate(
            "el => document.activeElement === el"
        )
        page.keyboard.press("Escape")
        assert not page.locator("[data-buffer-approve-dialog]").evaluate("el => el.open")
        page.locator("[data-buffer-approve]").click()
        page.locator("[data-buffer-approve-confirm]").check()
        page.locator("[data-buffer-approve-submit]").evaluate("el => { el.click(); el.click(); }")
        page.locator("[data-buffer-operation-result]").filter(has_text="1 kandidat menjadi Employee Draft").wait_for(timeout=30000)
        page.locator("[data-buffer-body]").get_by_text("Sudah Masuk", exact=True).wait_for()
        page.evaluate("localStorage.setItem('theme', 'dark')")
        page.reload(wait_until="networkidle")
        page.locator("[data-buffer-body]").get_by_text("Sudah Masuk", exact=True).wait_for()
        assert page.locator("html").get_attribute("data-theme") == "dark"
        page.screenshot(path=tmp_path / "phase10-success-dark.png", full_page=True)

        page.reload(wait_until="networkidle")
        page.locator("[data-buffer-body]").get_by_text("PW-P10-001", exact=True).wait_for()
        page.goto(f"{base_url}/dashboard/admin/employees", wait_until="networkidle")
        assert "PW-P10-001" in page.locator("body").inner_text()

        page.goto(batch_url, wait_until="networkidle")
        page.locator("[data-employee-import-close]").click()
        assert not page.locator("[data-employee-import-modal]").evaluate("el => el.open")
        with page.expect_response("**/api/user/theme") as theme_response:
            page.locator("[data-theme-toggle]").click()
        assert theme_response.value.status == 200
        assert page.locator("html").get_attribute("data-theme") == "light"
        page.goto(batch_url, wait_until="networkidle")
        page.set_viewport_size({"width": 390, "height": 844})
        page.reload(wait_until="networkidle")
        assert page.locator("html").get_attribute("data-theme") == "light"
        page.locator('[data-import-view-tab="buffer"]').click()
        page.locator('[data-import-view-panel="buffer"]').wait_for()
        no_body_overflow = page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        assert no_body_overflow
        assert page.locator('[data-import-view-panel="buffer"] .employee-import-table-wrap').is_visible()
        page.screenshot(path=tmp_path / "phase10-success-mobile-light.png", full_page=True)
        page.set_viewport_size({"width": 768, "height": 1024})
        page.reload(wait_until="networkidle")
        assert page.evaluate(
            "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
        )
        assert page.locator('[data-import-view-panel="buffer"]').is_visible()

        other = browser.new_context(base_url=base_url, viewport={"width": 900, "height": 800})
        _login(other, base_url, "phase10-b@test.local")
        denied_page = other.new_page()
        denied_page.goto(batch_url, wait_until="networkidle")
        denied_page.locator("[data-import-error-title]").filter(has_text="Akses batch ditolak").wait_for()
        assert "PW-P10-001" not in denied_page.locator("body").inner_text()
        other.close()

        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE employee_number='PW-P10-001'").fetchone()[0] == 1
        conn.close()
        assert (tmp_path / "phase10-success-dark.png").stat().st_size > 0
        assert (tmp_path / "phase10-success-mobile-light.png").stat().st_size > 0
        assert page_errors == []
        context.close(); browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase10_browser_warning_two_tab_stale_state_and_file_expiry_buffer_survival(phase10_browser):
    _, db_path, base_url, tmp_path = phase10_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(base_url=base_url)
        _login(context, base_url, "phase10-a@test.local")
        page_one = context.new_page()
        page_one.goto(f"{base_url}/dashboard/admin/employees/import", wait_until="networkidle")
        with page_one.expect_download() as download_info:
            page_one.locator("[data-import-download]").click()
        template_path = tmp_path / "template-second.xlsx"; download_info.value.save_as(template_path)
        warning_file = tmp_path / "warning.xlsx"
        _fill_template(template_path, warning_file, number="PW-P10-WARN", valid=True)
        page_one.locator("[data-import-file]").set_input_files(warning_file)
        page_one.locator("[data-import-upload-button]").click()
        page_one.locator("[data-import-status]").filter(has_text="Kandidat masuk review buffer").wait_for()
        batch_url = page_one.url
        batch_id = batch_url.split("batch_id=", 1)[1]

        conn = sqlite3.connect(db_path)
        conn.execute(
            """INSERT INTO employee_import_issues
               (tenant_id,batch_id,severity,code,sheet_name,row_number,column_name,safe_message,created_at)
               SELECT tenant_id,batch_id,'warning','REVIEW_REQUIRED','Employees',3,'employee_number',
                      'Review warning sebelum commit.',CURRENT_TIMESTAMP
               FROM employee_import_batches WHERE batch_id=?""", (batch_id,),
        )
        conn.execute(
            "UPDATE employee_import_batches SET issue_count=1,warning_count=1 WHERE batch_id=?",
            (batch_id,),
        )
        conn.execute(
            "UPDATE employee_import_candidates SET warning_count=1 WHERE batch_id=?",
            (batch_id,),
        )
        conn.commit(); conn.close()
        page_one.reload(wait_until="networkidle")
        acknowledgement = page_one.locator("[data-import-warning-ack-input]")
        assert acknowledgement.is_visible() and not acknowledgement.is_checked()
        with page_one.expect_response("**/warnings/acknowledgement") as acknowledgement_response:
            acknowledgement.check()
        assert acknowledgement_response.value.status == 200
        page_one.reload(wait_until="networkidle")
        assert page_one.locator("[data-import-warning-ack-input]").is_checked()
        assert page_one.locator("[data-import-warning-ack-input]").is_disabled()
        phase16_screenshot = tmp_path / "phase16-warning-acknowledged.png"
        page_one.screenshot(path=phase16_screenshot, full_page=True)
        assert phase16_screenshot.stat().st_size > 0
        page_one.locator('[data-import-view-tab="buffer"]').click()
        warning_row = page_one.locator("[data-buffer-body]").filter(has_text="PW-P10-WARN")
        assert "1 warning" in warning_row.inner_text()
        warning_row.locator("[data-buffer-select]").check()
        assert "selected=" in page_one.url
        page_one.reload(wait_until="networkidle")
        page_one.locator('[data-import-view-tab="buffer"]').click()
        warning_row = page_one.locator("[data-buffer-body]").filter(has_text="PW-P10-WARN")
        assert warning_row.locator("[data-buffer-select]").is_checked()
        page_two = context.new_page(); page_two.goto(batch_url, wait_until="networkidle")
        page_two.locator('[data-import-view-tab="buffer"]').click()
        page_two.locator("[data-buffer-body]").filter(has_text="PW-P10-WARN").locator("[data-buffer-select]").check()
        page_one.locator("[data-buffer-approve]").click()
        page_one.locator("[data-buffer-approve-confirm]").check()
        page_one.locator("[data-buffer-approve-submit]").click()
        page_one.locator("[data-buffer-operation-result]").filter(has_text="1 kandidat menjadi Employee Draft").wait_for(timeout=30000)
        page_two.reload(wait_until="networkidle")
        page_two.locator("[data-buffer-body]").get_by_text("Sudah Masuk", exact=True).wait_for()
        assert page_two.locator("[data-buffer-body]").filter(has_text="PW-P10-WARN").locator("[data-buffer-select]").is_disabled()

        expired_file = tmp_path / "expired.xlsx"
        _fill_template(template_path, expired_file, number="PW-P10-EXPIRED", valid=True)
        page_one.locator('[data-import-view-tab="upload"]').click()
        page_one.locator("[data-import-reset]").click()
        page_one.locator("[data-import-file]").set_input_files(expired_file)
        page_one.locator("[data-import-upload-button]").click()
        page_one.locator("[data-import-status]").filter(has_text="Kandidat masuk review buffer").wait_for()
        expired_id = page_one.url.split("batch_id=", 1)[1]
        conn = sqlite3.connect(db_path)
        conn.execute(
            "UPDATE employee_import_batches SET status='EXPIRED',file_cleaned_at=CURRENT_TIMESTAMP WHERE batch_id=?",
            (expired_id,),
        )
        conn.commit(); conn.close()
        page_one.reload(wait_until="networkidle")
        page_one.locator("[data-import-status]").filter(has_text="Kandidat masuk review buffer").wait_for()
        page_one.locator('[data-import-view-tab="buffer"]').click()
        expired_row = page_one.locator("[data-buffer-body]").filter(has_text="PW-P10-EXPIRED")
        expired_row.locator("[data-buffer-select]").check()
        page_one.locator("[data-buffer-approve]").click()
        page_one.locator("[data-buffer-approve-confirm]").check()
        page_one.locator("[data-buffer-approve-submit]").click()
        page_one.locator("[data-buffer-operation-result]").filter(has_text="1 kandidat menjadi Employee Draft").wait_for(timeout=30000)

        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE employee_number='PW-P10-WARN'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE employee_number='PW-P10-EXPIRED'").fetchone()[0] == 1
        conn.close()
        context.close(); browser.close()
