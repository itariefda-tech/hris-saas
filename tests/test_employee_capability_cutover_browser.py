"""Browser parity for migrated facilities on disposable employee data."""
import pytest
import threading
import sqlite3
from contextlib import closing
from werkzeug.serving import make_server
import app as presensi
from services import employee_capability_storage as storage

from tests.test_employee_v2_policy_freeze_audit import migrated_employee
from tests.test_employee_import_phase10_playwright_e2e import (
    _free_port, _launch_chromium, sync_playwright,
)


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_migrated_employee_full_pages_and_reload(migrated_employee, tmp_path):
    client, _employee = migrated_employee
    # Rehearse the physical upgrade and deletion on this disposable fixture,
    # including an already-active tenant facility cutover.
    backup = tmp_path / "before-physical-upgrade.db"
    with closing(sqlite3.connect(presensi.DB_PATH)) as conn:
        for old, new in storage.TABLES.items():
            conn.execute(f"ALTER TABLE {new} RENAME TO {old}")
        conn.commit()
        with closing(sqlite3.connect(backup)) as target:
            conn.backup(target)
    preflight = storage.preflight(presensi.DB_PATH)
    storage.apply(presensi.DB_PATH, backup_path=backup, expected_checksum=preflight["source_checksum"])
    deletion = storage.prepare_drop(presensi.DB_PATH, backup_path=backup)
    with closing(sqlite3.connect(presensi.DB_PATH)) as conn:
        conn.executescript(deletion["sql"])
    presensi._init_db()
    # Serve real concurrent prefetch/readiness requests, and drain them before
    # monkeypatch restores DB_PATH for the next fixture.
    active = 0
    drained = threading.Condition()

    def tracked_application(environ, start_response):
        nonlocal active
        with drained:
            active += 1
        response = None
        try:
            response = client.application(environ, start_response)
            yield from response
        finally:
            if response is not None and hasattr(response, "close"):
                response.close()
            with drained:
                active -= 1
                drained.notify_all()

    server = make_server("127.0.0.1", _free_port(), tracked_application, threaded=True)
    server.daemon_threads = False
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            cookie = client.get_cookie("session")
            context.add_cookies([{"name": "session", "value": cookie.value, "url": base}])
            page = context.new_page()
            page.set_default_navigation_timeout(60000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for width, height in ((1440, 1000), (390, 844)):
                page.set_viewport_size({"width": width, "height": height})
                # V2 prefetches other panels and polls settings continuously;
                # readiness completion is the meaningful boundary, not network idle.
                with page.expect_response(lambda response: "/api/attendance/readiness?" in response.url and "action=checkin" in response.url, timeout=60000):
                    response = page.goto(base + "/dashboard/pegawai-enterprise/attendance/check", wait_until="domcontentloaded")
                assert response.status == 200
                assert page.locator("[data-v2-att-method]").input_value() == "gps"
                assert page.locator("[data-v2-qr-panel]").is_hidden()
                with page.expect_response(lambda response: "/api/attendance/readiness?" in response.url and "action=checkin" in response.url, timeout=60000):
                    page.reload(wait_until="domcontentloaded")
                assert page.locator("[data-v2-att-method]").input_value() == "gps"
                page.screenshot(path=str(tmp_path / f"capability-attendance-{width}.png"), full_page=True)
                response = page.goto(base + "/dashboard/pegawai-enterprise/attendance/permission", wait_until="domcontentloaded")
                assert response.status == 200
                annual = page.locator('input[name="permission_type"][value="annual"]')
                assert annual.count() == 1
                annual.check()
                assert annual.is_checked()
                if width == 1440:
                    form = page.locator("[data-v2-leave-form]")
                    form.locator('[name="date_from"]').fill(presensi._today_key())
                    form.locator('[name="date_to"]').fill(presensi._today_key())
                    form.locator('[name="reason"]').fill("Disposable browser capability migration")
                    with page.expect_response(lambda response: response.url.endswith("/api/leave/request")) as submitted:
                        form.locator("[data-v2-leave-save-draft]").click()
                    assert submitted.value.status == 200
                    page.reload(wait_until="domcontentloaded")
                    assert page.get_by_text("Disposable browser capability migration", exact=False).count() > 0
                page.screenshot(path=str(tmp_path / f"capability-leave-{width}.png"), full_page=True)
                response = page.goto(base + "/dashboard/pegawai-enterprise/guardtur", wait_until="domcontentloaded")
                assert response.status == 200
                assert page.locator('[data-v2-page="guardtur"]').count() > 0
            assert errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        thread.join(timeout=30)
        server.server_close()
        assert not thread.is_alive()
        with drained:
            assert drained.wait_for(lambda: active == 0, timeout=60)
