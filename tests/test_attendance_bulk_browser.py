from datetime import date

from flask import session
import pytest

import app as r
from tests.test_attendance_bulk import bulk_env, photo_bytes, counts, submit
from tests.test_attendance_correction_stage6 import _stage6_actor, _stage6_employee
from tests.test_outsource_enterprise_playwright_smoke import _ServerThread, _free_port, _launch_chromium

try:
    from playwright.sync_api import sync_playwright, expect
except ImportError:
    sync_playwright = None
    expect = None


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_bulk_employee_to_approver_browser_and_hard_refresh(bulk_env, monkeypatch):
    env = bulk_env
    actors = {50400: _stage6_employee(), 59000: _stage6_actor()}
    monkeypatch.setattr(r, "_current_user", lambda: actors.get((session.get("user") or {}).get("id")))
    port = _free_port()
    server = _ServerThread(env["app"], port)
    server.start()
    base = f"http://127.0.0.1:{port}"
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            def context_for(user_id):
                context = browser.new_context(viewport={"width": 1280, "height": 900})
                user = actors[user_id]
                cookie = env["app"].session_interface.get_signing_serializer(env["app"]).dumps({
                    "user": {"id": user.id, "email": user.email, "role": user.role}, "csrf_token": "bulk-browser-csrf"})
                context.add_cookies([{"name": env["app"].config["SESSION_COOKIE_NAME"], "value": cookie, "url": base}])
                return context
            employee = context_for(50400)
            page = employee.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/dashboard/employee/attendance-bulk")
            form = page.locator('[data-bulk-form]')
            form.locator('[name=date_from]').fill("2026-07-18")
            form.locator('[name=date_to]').fill("2026-07-22")
            form.get_by_role("button", name="Tampilkan rincian tanggal").click()
            expect(page.locator('[data-bulk-days] [data-date]')).to_have_count(5)
            form.locator('[name=reason]').fill("Ponsel rusak lima hari, tetap bekerja sesuai jadwal.")
            form.locator('[name=attachment]').set_input_files({"name": "bukti.png", "mimeType": "image/png", "buffer": photo_bytes()})
            page.screenshot(path=str(env["tmp"] / "bulk-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            page.screenshot(path=str(env["tmp"] / "bulk-mobile.png"), full_page=True)
            overflow = page.locator('[data-bulk-root]').evaluate("root => [...root.querySelectorAll('input,select,textarea,button')].filter(el => el.getClientRects().length && el.getBoundingClientRect().right > window.innerWidth).map(el => ({tag:el.tagName,name:el.name,right:el.getBoundingClientRect().right}))")
            assert not overflow, overflow
            form.get_by_role("button", name="Kirim untuk approval").click()
            expect(page.locator('[data-bulk-history]')).to_contain_text("Menunggu approval", timeout=20000)
            page.reload()
            page.get_by_role("button", name="Riwayat", exact=True).click()
            expect(page.locator('[data-bulk-history]')).to_contain_text("5 hari")
            assert counts()["attendance_correction_requests"] == 5
            assert counts()["attendance_events"] == 0

            conn = r._db_connect()
            try:
                conn.execute(
                    "INSERT INTO manual_attendance_requests "
                    "(employee_id, employee_email, employee_name, date, time, action, reason, "
                    "status, created_by_user_id, created_by_email, created_by_role, created_at) "
                    "VALUES (50500, 'stage5@test.local', 'Stage5 Worker', '2026-07-18', '08:00', "
                    "'checkin', 'Regular approval from Project', 'PENDING', 50400, "
                    "'stage5@test.local', 'employee', ?)",
                    (date.today().isoformat() + ' 10:00:00',),
                )
                conn.commit()
            finally:
                conn.close()

            admin = context_for(59000)
            review = admin.new_page()
            review.on("pageerror", lambda error: errors.append(str(error)))
            review.goto(base + "/dashboard/admin/approvals?site_id=50300")
            expect(review.locator('#attendanceTabs').get_by_role('link', name='Manual Approval')).to_be_visible()
            expect(review.locator('[data-bulk-toggle="attendance"]')).to_be_visible()
            expect(review.locator('#attendanceRows')).to_contain_text('Regular approval from Project', timeout=15000)
            manual_row = review.locator('#attendanceRows tr').filter(has_text='Regular approval from Project')
            manual_row.get_by_role('button', name='Review').click()
            expect(review.locator('#approvalModal')).to_be_visible()
            review.locator('#approvalNote').fill('Bukti tidak sesuai.')
            review.locator('#btnApprovalReject').click()
            expect(review.locator('#attendanceRows')).not_to_contain_text('Regular approval from Project')
            batch_row = review.locator('#attendanceRows tr').first
            batch_row.get_by_role('button', name='Review').click()
            expect(review.locator('#approvalModal')).to_be_visible()
            review.locator('#btnApprovalApprove').click()
            review.reload()
            page.reload()
            page.get_by_role("button", name="Riwayat", exact=True).click()
            expect(page.locator('[data-bulk-history]')).to_contain_text("Disetujui")
            assert counts()["attendance_events"] == 10
            assert counts()["attendance_calculations"] == 5
            page.get_by_role("button", name="Izin sakit", exact=True).click()
            sick = page.locator('[data-bulk-sick]')
            sick.locator('[name=date_from]').fill("2026-07-01")
            sick.locator('[name=date_to]').fill("2026-07-10")
            sick.locator('[name=reason]').fill("Rawat inap sepuluh hari; mengajukan setelah pulang.")
            sick.locator('[name=attachment]').set_input_files({"name": "dokter.png", "mimeType": "image/png", "buffer": photo_bytes()})
            sick.get_by_role("button", name="Kirim izin sakit").click()
            expect(page.locator('[data-bulk-leaves]')).to_contain_text("2026-07-01 – 2026-07-10")
            page.reload()
            page.get_by_role("button", name="Riwayat", exact=True).click()
            expect(page.locator('[data-bulk-leaves]')).to_contain_text("Menunggu approval")
            assert counts()["attendance_events"] == 10
            assert errors == []
            browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_recent_approvals_table_select_all_approves_selected_requests(bulk_env, monkeypatch):
    env = bulk_env
    batch_response = submit(env)
    assert batch_response.status_code == 201, batch_response.get_json()
    approver = _stage6_actor()
    monkeypatch.setattr(r, "_current_user", lambda: approver)
    conn = r._db_connect()
    try:
        for day in ("2026-07-25", "2026-07-26"):
            conn.execute(
                "INSERT INTO manual_attendance_requests "
                "(employee_id, employee_email, employee_name, date, time, action, reason, status, "
                "created_by_user_id, created_by_email, created_by_role, created_at) "
                "VALUES (50500, 'stage5@test.local', 'Stage5 Worker', ?, '08:00', 'checkin', ?, "
                "'PENDING', 50400, 'stage5@test.local', 'employee', ?)",
                (day, f"Approval {day}", date.today().isoformat() + " 10:00:00"),
            )
        conn.commit()
    finally:
        conn.close()

    port = _free_port()
    server = _ServerThread(env["app"], port)
    server.start()
    base = f"http://127.0.0.1:{port}"
    errors = []
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(viewport={"width": 1600, "height": 900})
            cookie = env["app"].session_interface.get_signing_serializer(env["app"]).dumps({
                "user": {"id": approver.id, "email": approver.email, "role": approver.role},
                "csrf_token": "bulk-browser-csrf",
            })
            context.add_cookies([{"name": env["app"].config["SESSION_COOKIE_NAME"], "value": cookie, "url": base}])
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base + "/dashboard/admin/approvals?site_id=50300")
            expect(page.locator('#attendanceRows tr')).to_have_count(7, timeout=15000)
            page.locator('[data-bulk-toggle="attendance"]').click()
            expect(page.locator('[data-attendance-row-check]')).to_have_count(7)
            page.locator('[data-attendance-row-check]').first.check()
            assert page.locator('[data-attendance-select-all]').evaluate("box => box.indeterminate")
            page.locator('[data-attendance-select-all]').check()
            expect(page.locator('[data-bulk-count="attendance"]')).to_have_text("7 dipilih")
            page.on("dialog", lambda dialog: dialog.accept("Roster dan bukti sudah diperiksa."))
            page.get_by_role("button", name="Setujui terpilih").click()
            expect(page.locator('#attendanceAlert')).to_contain_text("7 berhasil, 0 gagal", timeout=25000)
            expect(page.locator('#attendanceRows')).to_contain_text("Tidak ada pengajuan attendance")
            page.reload()
            expect(page.locator('#attendanceRows')).to_contain_text("Tidak ada pengajuan attendance")
            assert errors == []
            browser.close()
    finally:
        server.stop()

    conn = r._db_connect()
    try:
        statuses = [row[0] for row in conn.execute("SELECT status FROM manual_attendance_requests ORDER BY id")]
        assert statuses == ["APPROVED", "APPROVED"]
        assert conn.execute("SELECT COUNT(*) FROM attendance WHERE source='manual_request'").fetchone()[0] == 2
        assert conn.execute("SELECT COUNT(*) FROM attendance_correction_requests WHERE status='APPROVED' AND correction_key LIKE 'bulk:%'").fetchone()[0] == 5
    finally:
        conn.close()
