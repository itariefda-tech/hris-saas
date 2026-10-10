import pytest
import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_import_modal_upload_template_keyboard_mobile_and_legacy_link(r1b_db):
    _enable_http_actor()
    presensi._create_user(name='Import Admin', email='import.modal@test.local', role='hr_superadmin',
                          password='secret123', tenant_id=91000, tier='enterprise')
    port = _free_port(); server = _ServerThread(_flask_app(), port); server.start()
    base_url = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={'width':1360,'height':960})
            _login_browser_context(context, base_url, 'import.modal@test.local')
            page = context.new_page(); errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto('/dashboard/admin/rosters/table?month=2026-09', wait_until='networkidle')
            trigger = page.locator('[data-modal-open="rosterImportModal"]')
            info = page.locator('[data-modal-open="rosterPublicationInfoModal"]')
            assert page.locator('.roster-daily-binder-tabs a').filter(has_text='Import').count() == 0
            for width in [1360,390]:
                page.set_viewport_size({'width':width,'height':960})
                a,b=trigger.bounding_box(),info.bounding_box()
                assert a['x']+a['width']<=b['x']
                assert abs(a['y']+a['height']/2-b['y']-b['height']/2)<2
            trigger.click()
            modal = page.locator('#rosterImportModal')
            modal.wait_for(state="visible")
            page.keyboard.press('Escape')
            modal.wait_for(state="hidden")
            assert trigger.evaluate('(el) => el === document.activeElement')
            trigger.click()
            with page.expect_download() as download:
                modal.get_by_text('Download Template CSV', exact=True).click()
            assert download.value.suggested_filename == 'template_import_roster.csv'
            page.locator('#roster-csv').set_input_files({'name':'roster.csv','mimeType':'text/csv','buffer':b'employee_id,roster_date,shift_id,work_mode_policy_id,status,notes\n91300,2026-09-10,91500,1,scheduled,Modal test\n'})
            modal.locator('button[type=submit]').click()
            page.wait_for_url('**/rosters/table?roster_tab=daily&month=2026-09')
            page.reload()
            assert page.locator('.roster-list-table tbody tr').count() == 1
            conn=presensi._db_connect()
            assert tuple(conn.execute('SELECT employee_id,roster_date,source FROM employee_rosters').fetchone()) == (91300,'2026-09-10','import')
            conn.close()
            page.goto('/dashboard/admin/rosters?roster_tab=import&month=2026-09')
            modal.wait_for(state="visible")
            page.locator('#roster-csv').set_input_files({'name':'invalid.csv','mimeType':'text/csv','buffer':b'invalid\n'})
            modal.locator('button[type=submit]').click()
            page.wait_for_url('**daily_view=import*')
            page.locator('.floating-notification__message').wait_for(state='visible')
            assert page.locator('.floating-notification__message').inner_text().strip()
            modal.wait_for(state="visible")
            assert not errors
            browser.close()
    finally:
        server.stop()
