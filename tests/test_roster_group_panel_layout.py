import pytest

from tests.test_roster_group_setup import (
    presensi, r1b_db, _apply_schema, _enable_http_actor, _app,
    _free_port, _ServerThread, sync_playwright, _launch_chromium,
    _login_browser_context,
)


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_group_panel_padding_actions_and_reload(r1b_db):
    _apply_schema()
    _enable_http_actor()
    presensi._create_user(name='Layout HR', email='layout@test.local', role='hr_superadmin',
                         password='secret123', tenant_id=91000, client_id=91100,
                         site_id=91200, tier='enterprise')
    server = _ServerThread(_app(), _free_port())
    server.start()
    base = f'http://127.0.0.1:{server.server.server_port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base)
            _login_browser_context(context, base, 'layout@test.local')
            from playwright.sync_api import expect
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for width in (1440, 390):
                page.set_viewport_size({'width': width, 'height': 900})
                page.goto(base + '/dashboard/admin/rosters/add?roster_tab=rotation', wait_until='networkidle')
                page.reload(wait_until='networkidle')
                panel = page.locator('[data-roster-ui]')
                method_panel = panel.locator('.roster-method-panel')
                setup = method_panel.locator('.rotation-setup')
                assert setup.is_visible()
                fields = setup.locator('fieldset')
                assert fields.count() == 1
                assert fields.locator('legend').count() == 0
                assert fields.evaluate("el => getComputedStyle(el).borderTopWidth") == '0px'
                grid = setup.locator('.rotation-setup-meta-grid')
                if width > 760:
                    columns = grid.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ')")
                    assert len(columns) == 3
                    assert columns[0] == '156px'
                filter_panel = panel.locator('.work-rules-project-filter-panel')
                project_box = filter_panel.locator('#roster-daily-project-filter').bounding_box()
                assert filter_panel.locator('select, input:not([type="hidden"])').count() == 1
                assert filter_panel.evaluate("el => getComputedStyle(el).paddingTop") == '0px'
                assert filter_panel.evaluate("el => getComputedStyle(el).paddingBottom") == '0px'
                period_panel = panel.locator('.roster-period-matrix-panel')
                assert period_panel.count() == 0
                # 'Tampilkan' button is omitted as date input auto-submits on change
                # expect(period_panel.get_by_role('button', name='Tampilkan', exact=True)).to_be_visible()
                assert method_panel.locator('[data-modal-open="rosterSignaturesModal"]').count() == 0
                assert project_box['width'] > 0
                assert setup.locator('.rotation-setup-fields').evaluate('(element) => element.disabled')
                assert setup.locator('#setup-start').is_disabled()
                filter_panel.locator('#roster-daily-project-filter').select_option('91200')
                page.wait_for_url('**site_id=91200*')
                page.wait_for_load_state('networkidle')
                setup = method_panel.locator('.rotation-setup')
                assert setup.locator('#setup-site').input_value() == '91200'
                create_shift = setup.get_by_role('button', name='Susun Pola Shift', exact=True)
                assert create_shift.get_attribute('aria-expanded') == 'true'
                setup.locator('[data-setup-shift-add]').click()
                assert not errors
                expect(setup.locator('.daily-shift-setup-row')).to_have_count(2)
                pb, sb = panel.bounding_box(), setup.bounding_box()
                assert sb['x'] >= pb['x'] + 10
                assert sb['x'] + sb['width'] <= pb['x'] + pb['width'] - 10
                assert page.get_by_text('Susun pola berulang, anggota regu efektif', exact=False).count() == 0
                assert page.get_by_text('Anggota mengikuti Assignment pada Site dan periode terpilih.', exact=False).count() == 0
                assert panel.locator('.roster-list-head').count() == 0
                page.get_by_role('link', name='Tabel Roster', exact=True).click()
                page.wait_for_load_state('networkidle')
                list_header = panel.locator('.roster-list-panel').last
                for label in ('Perubahan Terjadwal', 'Riwayat Pembuatan Roster'):
                    assert setup.get_by_role('button', name=label, exact=True).count() == 0
                    button = list_header.get_by_role('button', name=label, exact=True)
                    box = button.bounding_box()
                    header_box = list_header.bounding_box()
                    assert box['x'] >= header_box['x'] and box['x'] + box['width'] <= header_box['x'] + header_box['width']
                    button.click()
                    dialog = page.get_by_role('dialog', name=label, exact=True)
                    dialog.wait_for(state='visible')
                    assert dialog.is_visible()
                    dialog.get_by_role('button', name='Tutup ' + label, exact=True).click()
                    dialog.wait_for(state='hidden')
                    assert not dialog.is_visible()
                assert page.evaluate('document.body.scrollWidth <= document.documentElement.clientWidth + 2')
            browser.close()
    finally:
        server.stop()
