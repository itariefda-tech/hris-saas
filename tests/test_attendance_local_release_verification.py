from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_attendance_payroll_playwright_e2e import _seed_canonical_browser_flow
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def _start_server(port: int, *, ssl_context=None):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    server = _ServerThread(flask_app, port, ssl_context=ssl_context)
    server.start()
    return server


def _record_browser_failures(page, base_url: str, failures: list[str]) -> None:
    def record_console_error(message) -> None:
        text = message.text
        expected_resource_noise = (
            "Failed to load resource" in text
            or "ERR_CONNECTION" in text
        )
        if message.type == "error" and not expected_resource_noise:
            failures.append(f"console {page.url}: {text}")

    def record_request_failure(request) -> None:
        detail = str(request.failure or "")
        expected_restart_poll = (
            request.url.endswith("/api/app/settings-revision")
            and ("ERR_SOCKET_NOT_CONNECTED" in detail or "ERR_CONNECTION_REFUSED" in detail)
        )
        if request.url.startswith(base_url) and not expected_restart_poll:
            failures.append(f"requestfailed {request.url}: {detail}")

    page.on("pageerror", lambda error: failures.append(f"pageerror {page.url}: {error}"))
    page.on("console", record_console_error)
    page.on(
        "response",
        lambda response: failures.append(f"http {response.status}: {response.url}")
        if (
            (response.url.startswith(base_url) and response.status >= 500)
            or (base_url.startswith("https://") and response.url.startswith("http://"))
        )
        else None,
    )
    page.on("requestfailed", record_request_failure)


def _assert_mobile_control_reachable(page, selector: str) -> None:
    locator = page.locator(selector)
    locator.wait_for(state="visible")
    box = locator.bounding_box()
    assert box is not None
    assert box["x"] < page.viewport_size["width"]
    assert box["x"] + box["width"] > 0


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_local_release_browser_matrix_survives_restart_and_preserves_session(tmp_path, monkeypatch):
    pytest.importorskip("cryptography", reason="Local HTTPS rehearsal needs optional cryptography tooling")
    seeded = _seed_canonical_browser_flow(tmp_path, monkeypatch)
    port = _free_port()
    base_url = f"https://127.0.0.1:{port}"
    server = _start_server(port, ssl_context="adhoc")
    failures: list[str] = []

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)

            admin_context = browser.new_context(
                base_url=base_url,
                viewport={"width": 1440, "height": 1000},
                ignore_https_errors=True,
            )
            _login_browser_context(admin_context, base_url, seeded["admin_email"])
            admin_page = admin_context.new_page()
            _record_browser_failures(admin_page, base_url, failures)
            admin_pages = (
                ("/dashboard/admin/policies?tab=shift&shift_tab=holiday-calendar", "[data-holiday-form]"),
                ("/dashboard/admin/policies?tab=policies&policy_child_tab=break-management", "[data-break-form]"),
                ("/dashboard/admin/timesheets", "[data-tso-generate-form]"),
                ("/dashboard/admin/overtime", "[data-tso-timesheet-body]"),
                ("/dashboard/admin/payroll", "#periodSelect"),
            )
            for route, selector in admin_pages:
                response = admin_page.goto(f"{base_url}{route}", wait_until="networkidle")
                assert response is not None and response.status == 200
                assert admin_page.locator(selector).is_visible()

            mobile_context = browser.new_context(
                base_url=base_url,
                viewport={"width": 390, "height": 844},
                is_mobile=True,
                has_touch=True,
                ignore_https_errors=True,
            )
            _login_browser_context(mobile_context, base_url, seeded["employee_email"])
            mobile_page = mobile_context.new_page()
            _record_browser_failures(mobile_page, base_url, failures)
            response = mobile_page.goto(
                f"{base_url}/dashboard/pegawai-enterprise/attendance",
                wait_until="networkidle",
            )
            assert response is not None and response.status == 200
            _assert_mobile_control_reachable(mobile_page, "[data-v2-capture-gps]")
            _assert_mobile_control_reachable(mobile_page, '[data-v2-attendance-action="checkin"]')
            assert mobile_page.locator("[data-v2-attendance-list]").is_visible()

            response = mobile_page.goto(
                f"{base_url}/dashboard/pegawai-enterprise/attendance/permission",
                wait_until="networkidle",
            )
            assert response is not None and response.status == 200
            _assert_mobile_control_reachable(mobile_page, "[data-v2-leave-save-draft]")
            _assert_mobile_control_reachable(mobile_page, '[data-v2-regularization-form] button[value="draft"]')

            regularization_form = mobile_page.locator("[data-v2-regularization-form]")
            regularization_form.locator('[name="work_date"]').fill(seeded["work_date"])
            regularization_form.locator('[name="time"]').fill("08:00")
            regularization_form.locator('[name="reason"]').fill("Local restart persistence gate")
            regularization_form.locator('button[value="draft"]').click()
            mobile_page.locator("[data-v2-regularization-list]").filter(
                has_text="Local restart persistence gate"
            ).wait_for()

            server.stop()
            server.join(timeout=5)
            server = _start_server(port, ssl_context="adhoc")
            mobile_page.reload(wait_until="networkidle")
            assert "/dashboard/pegawai-enterprise/attendance/permission" in mobile_page.url
            assert "Local restart persistence gate" in mobile_page.locator(
                "[data-v2-regularization-list]"
            ).inner_text()
            assert failures == []

            mobile_context.close()
            admin_context.close()
            browser.close()
    finally:
        server.stop()
        server.join(timeout=5)

    conn = presensi._db_connect()
    try:
        row = conn.execute(
            "SELECT status FROM attendance_correction_requests WHERE reason = ?",
            ("Local restart persistence gate",),
        ).fetchone()
    finally:
        conn.close()
    assert row is not None and row["status"] == "DRAFT"


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_local_device_emulation_rejects_denied_gps_camera_and_outside_geofence(tmp_path, monkeypatch):
    seeded = _seed_canonical_browser_flow(tmp_path, monkeypatch)
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = _start_server(port)

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)

            denied_context = browser.new_context(
                base_url=base_url,
                viewport={"width": 390, "height": 844},
                is_mobile=True,
                has_touch=True,
            )
            _login_browser_context(denied_context, base_url, seeded["employee_email"])
            denied_page = denied_context.new_page()
            denied_page.goto(f"{base_url}/dashboard/pegawai-enterprise/attendance", wait_until="networkidle")
            denied_page.locator("[data-v2-capture-gps]").click()
            denied_page.locator("[data-v2-coordinate-line]").filter(has_text="GPS unavailable").wait_for()
            denied_page.locator('[data-v2-attendance-action="checkin"]').click()
            denied_page.locator("[data-v2-attendance-status-line]").filter(
                has_text="GPS wajib aktif"
            ).wait_for()

            denied_page.evaluate(
                "sessionStorage.setItem('employee_v2_attendance_pending_action', 'checkin')"
            )
            denied_page.goto(
                f"{base_url}/dashboard/pegawai-enterprise/attendance/selfie",
                wait_until="networkidle",
            )
            denied_page.locator("[data-v2-camera-start]").click()
            denied_page.locator("[data-v2-camera-message]").filter(
                has_text="Izin kamera ditolak"
            ).wait_for()
            denied_context.close()

            outside_context = browser.new_context(
                base_url=base_url,
                viewport={"width": 390, "height": 844},
                geolocation={"latitude": -7.2, "longitude": 107.816666},
                permissions=["geolocation"],
                is_mobile=True,
                has_touch=True,
            )
            _login_browser_context(outside_context, base_url, seeded["employee_email"])
            outside_page = outside_context.new_page()
            outside_page.goto(f"{base_url}/dashboard/pegawai-enterprise/attendance", wait_until="networkidle")
            outside_page.locator("[data-v2-capture-gps]").click()
            outside_page.locator("[data-v2-coordinate-line]").filter(has_text="/").wait_for()
            with outside_page.expect_response(
                lambda response: response.url.endswith("/api/attendance/checkin")
                and response.request.method == "POST"
            ) as response_info:
                outside_page.locator('[data-v2-attendance-action="checkin"]').click()
            assert response_info.value.status == 400
            outside_page.locator("[data-v2-attendance-status-line]").filter(
                has_text="Lokasi di luar radius Site"
            ).wait_for()
            outside_context.close()
            browser.close()
    finally:
        server.stop()
        server.join(timeout=5)

    conn = presensi._db_connect()
    try:
        count = conn.execute(
            "SELECT COUNT(*) AS total FROM attendance_events WHERE employee_id = ?",
            (seeded["employee_id"],),
        ).fetchone()["total"]
    finally:
        conn.close()
    assert count == 0


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_local_fake_camera_capture_and_valid_qr_ui_flow(tmp_path, monkeypatch):
    seeded = _seed_canonical_browser_flow(tmp_path, monkeypatch)
    monkeypatch.setenv("QR_SECRET", "local-free-release-qr-secret")
    resolve_work_plan = presensi._resolve_employee_work_plan

    def resolve_qr_work_plan(*args, **kwargs):
        work_plan = resolve_work_plan(*args, **kwargs)
        if work_plan.get("ready"):
            policy = dict(work_plan.get("attendance_policy") or {})
            policy.update(
                {
                    "allow_gps": 0,
                    "allow_qr": 1,
                    "require_selfie": 0,
                    "owner_method": "qr",
                    "policy_method_before_owner": "gps",
                }
            )
            work_plan["attendance_policy"] = policy
        return work_plan

    monkeypatch.setattr(presensi, "_resolve_employee_work_plan", resolve_qr_work_plan)
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"
    server = _start_server(port)

    try:
        with sync_playwright() as playwright:
            camera_browser = _launch_chromium(
                playwright,
                args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
            )
            camera_context = camera_browser.new_context(
                base_url=base_url,
                viewport={"width": 390, "height": 844},
                permissions=["camera"],
                is_mobile=True,
                has_touch=True,
            )
            _login_browser_context(camera_context, base_url, seeded["employee_email"])
            camera_page = camera_context.new_page()
            camera_page.goto(f"{base_url}/dashboard/pegawai-enterprise/attendance", wait_until="networkidle")
            camera_page.evaluate(
                "sessionStorage.setItem('employee_v2_attendance_pending_action', 'checkin')"
            )
            camera_page.goto(
                f"{base_url}/dashboard/pegawai-enterprise/attendance/selfie",
                wait_until="networkidle",
            )
            camera_page.locator("[data-v2-camera-start]").click()
            camera_page.locator("[data-v2-camera-message]").filter(has_text="Kamera aktif").wait_for()
            camera_page.locator("[data-v2-camera-capture]").click()
            camera_page.locator("[data-v2-camera-message]").filter(
                has_text="Selfie siap dan tersimpan"
            ).wait_for()
            assert camera_page.evaluate(
                "Boolean(JSON.parse(sessionStorage.getItem('employee_v2_attendance_live_selfie')).dataUrl)"
            )
            camera_context.close()
            camera_browser.close()

            qr_payload = presensi._build_qr_payload(50200, "IN", 50300)
            qr_browser = _launch_chromium(playwright)
            qr_context = qr_browser.new_context(base_url=base_url, viewport={"width": 390, "height": 844})
            _login_browser_context(qr_context, base_url, seeded["employee_email"])
            qr_page = qr_context.new_page()
            qr_page.goto(f"{base_url}/dashboard/pegawai-enterprise/attendance", wait_until="networkidle")
            assert qr_page.locator("[data-v2-att-method]").get_attribute("value") == "qr"
            qr_page.locator("[data-v2-qr-data]").evaluate(
                "(node, value) => { node.value = value; node.dispatchEvent(new Event('input', { bubbles: true })); }",
                qr_payload,
            )
            with qr_page.expect_response(
                lambda response: response.url.endswith("/api/attendance/checkin")
                and response.request.method == "POST"
            ) as response_info:
                qr_page.locator('[data-v2-attendance-action="checkin"]').click()
            assert response_info.value.status == 200
            qr_page.locator("[data-v2-attendance-status-line]").filter(
                has_text="Presensi tercatat"
            ).wait_for()
            qr_page.reload(wait_until="networkidle")
            assert "qr" in qr_page.locator("[data-v2-attendance-list]").inner_text().lower()
            qr_context.close()
            qr_browser.close()
    finally:
        server.stop()
        server.join(timeout=5)

    conn = presensi._db_connect()
    try:
        event = conn.execute(
            "SELECT event_type, event_source FROM attendance_events WHERE employee_id = ?",
            (seeded["employee_id"],),
        ).fetchone()
    finally:
        conn.close()
    assert event is not None
    assert event["event_type"] == "checkin"
