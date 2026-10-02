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
            review.goto(base + "/dashboard/approvals/attendance-bulk")
            expect(review.locator('.hr-binder-tabs').get_by_role('link', name='Approval Bulk')).to_be_visible()
            expect(review.get_by_role('button', name='Refresh daftar approval')).to_be_visible()
            review.get_by_role('button', name='Refresh daftar approval').click()
            expect(review.locator('[data-recent-approvals]')).to_contain_text('Regular approval from Project')
            manual_row = review.locator('[data-recent-approvals] tr').filter(has_text='Regular approval from Project')
            review.once('dialog', lambda dialog: dialog.accept('Bukti tidak sesuai.'))
            manual_row.get_by_role('button', name='Tolak').click()
            expect(review.locator('[data-recent-approvals]')).not_to_contain_text('Regular approval from Project')
            batch_row = review.locator('[data-recent-approvals] tr').filter(has_text='Presensi susulan · 5 hari menunggu')
            batch_row.get_by_text('Rincian 5 hari').click()
            review.screenshot(path=str(env["tmp"] / "bulk-review.png"), full_page=True)
            with review.expect_popup() as popup:
                batch_row.get_by_role("link", name="Lihat bukti").click()
            popup.value.wait_for_load_state()
            assert popup.value.url.startswith(base + "/api/attendance/bulk/")
            review.once('dialog', lambda dialog: dialog.accept('Bukti dan roster diverifikasi.'))
            batch_row.get_by_role("button", name="Setujui").click()
            expect(review.locator('[data-recent-approvals]')).to_contain_text('Tidak ada approval Attendance', timeout=20000)
            review.reload()
            expect(review.locator('[data-recent-approvals]')).to_contain_text('Tidak ada approval Attendance')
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
            page.goto(base + "/dashboard/approvals/attendance-bulk")
            assert page.locator('[data-bulk-root]').evaluate("root => { const panel = root.closest('.hr-binder-panel'); const a = root.getBoundingClientRect(); const b = panel.getBoundingClientRect(); const css = getComputedStyle(panel); return Math.abs(a.left - b.left - parseFloat(css.paddingLeft)) <= 1 && Math.abs(a.width - b.width + parseFloat(css.paddingLeft) + parseFloat(css.paddingRight)) <= 1; }")
            rows = page.locator('[data-recent-approvals] tr')
            expect(rows).to_have_count(3)
            expect(page.locator('[data-recent-approvals]')).to_contain_text("Approval 2026-07-25")
            expect(page.locator('[data-recent-approvals]')).to_contain_text("Approval 2026-07-26")
            expect(page.locator('[data-recent-approvals]')).to_contain_text("Presensi susulan · 5 hari menunggu")
            assert page.locator('[data-bulk-history]').count() == 0
            page.locator('[data-recent-bulk-toggle]').click()
            expect(page.locator('[data-recent-select-row]')).to_have_count(3)
            page.locator('[data-recent-select-row]').first.check()
            assert page.locator('[data-recent-select-all]').evaluate("box => box.indeterminate")
            page.locator('[data-recent-select-all]').check()
            expect(page.locator('[data-recent-selection-count]')).to_have_text("3 pengajuan dipilih")
            page.screenshot(path=str(env["tmp"] / "recent-approval-table-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
            assert page.locator('[data-recent-approvals]').evaluate("body => body.closest('.bulk-review-table-wrap').scrollWidth > body.closest('.bulk-review-table-wrap').clientWidth")
            assert page.locator('[data-recent-select-all]').evaluate("box => { const wrap = box.closest('.bulk-review-table-wrap').getBoundingClientRect(); const rect = box.getBoundingClientRect(); return rect.left >= wrap.left && rect.right <= wrap.right; }")
            assert page.locator('[data-recent-project-cell]').first.evaluate("cell => cell.getBoundingClientRect().left >= cell.closest('.bulk-review-table-wrap').getBoundingClientRect().left")
            page.screenshot(path=str(env["tmp"] / "recent-approval-table-mobile.png"), full_page=True)
            page.on("dialog", lambda dialog: dialog.accept("Roster dan bukti sudah diperiksa."))
            fail_once = {"pending": True}
            def fail_first_decision(route):
                if fail_once["pending"]:
                    fail_once["pending"] = False
                    route.fulfill(status=409, content_type="application/json", body='{"ok":false,"message":"Data berubah."}')
                else:
                    route.continue_()
            page.route("**/api/attendance/approve", fail_first_decision)
            page.get_by_role("button", name="Setujui terpilih").click()
            expect(page.locator('[data-bulk-status]')).to_contain_text("2 berhasil, 1 gagal", timeout=20000)
            expect(page.locator('[data-recent-selection-count]')).to_have_text("1 pengajuan dipilih")
            assert page.locator('[data-recent-select-row]').is_checked()
            page.unroute("**/api/attendance/approve", fail_first_decision)
            page.get_by_role("button", name="Setujui terpilih").click()
            expect(page.locator('[data-bulk-status]')).to_contain_text("1 berhasil, 0 gagal", timeout=20000)
            expect(page.locator('[data-recent-approvals]')).to_contain_text("Tidak ada approval Attendance")
            page.reload()
            expect(page.locator('[data-recent-approvals]')).to_contain_text("Tidak ada approval Attendance")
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
