from tests.test_roster_group_setup import (
    presensi, r1b_db, _apply_schema, _enable_http_actor, _app,
    _free_port, _ServerThread, sync_playwright, _launch_chromium,
    _login_browser_context,
)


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
            page = context.new_page()
            for width in (1440, 390):
                page.set_viewport_size({'width': width, 'height': 900})
                page.goto(base + '/dashboard/admin/rosters?roster_tab=rotation', wait_until='networkidle')
                page.reload(wait_until='networkidle')
                panel = page.locator('.hr-binder-panel')
                setup = panel.locator('.rotation-setup')
                assert setup.is_visible()
                fields = setup.locator('fieldset')
                assert fields.count() == 1
                assert fields.locator('legend').count() == 0
                assert fields.evaluate("el => getComputedStyle(el).borderTopWidth") == '0px'
                grid = setup.locator('.roster-daily-form-grid')
                if width > 760:
                    assert grid.evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 5
                client_box = setup.locator('#setup-client').bounding_box()
                row_box = setup.locator('#setup-client').locator('..').bounding_box()
                assert abs(client_box['x'] - row_box['x']) < 2
                assert abs(client_box['width'] - row_box['width']) < 2
                site_box = setup.locator('#setup-site').bounding_box()
                if width > 760:
                    assert abs(client_box['y'] - site_box['y']) < 2
                    assert site_box['x'] > client_box['x'] + client_box['width']
                else:
                    assert site_box['y'] > client_box['y']
                    assert abs(client_box['x'] - site_box['x']) < 2
                setup.locator('#setup-client').select_option('91100')
                setup.locator('#setup-site').select_option('91200')
                setup.get_by_role('button', name='Tambah bagian pola').click()
                assert setup.locator('[data-setup-pattern] select').count() == 2
                pb, sb = panel.bounding_box(), setup.bounding_box()
                assert sb['x'] >= pb['x'] + 10
                assert sb['x'] + sb['width'] <= pb['x'] + pb['width'] - 10
                assert page.get_by_text('Susun pola berulang, anggota regu efektif', exact=False).count() == 0
                for label in ('Perubahan Terjadwal', 'Batch History'):
                    button = setup.get_by_role('button', name=label, exact=True)
                    box = button.bounding_box()
                    assert box['x'] >= sb['x'] and box['x'] + box['width'] <= sb['x'] + sb['width']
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
