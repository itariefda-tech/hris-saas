"""Site editing entry points and modal behavior, on a disposable tenant database."""
import sqlite3
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright, expect

import app as presensi
from tests.test_project_workspace import project_workspace_db, _login
from tests.test_outsource_enterprise_playwright_smoke import _ServerThread, _free_port, _launch_chromium


def _activate_test_tenant():
    # Complete the synthetic company profile before subscription provisioning;
    # onboarding otherwise creates a Head Office in this deliberately small fixture.
    conn = presensi._db_connect()
    try:
        conn.execute("""INSERT OR REPLACE INTO company_profiles
            (tenant_id, company_name, legal_name, country, timezone,
             default_currency, is_completed, created_at, updated_at)
            VALUES (901, 'Project Tenant', 'Project Tenant', 'Indonesia',
                    'Asia/Jakarta', 'IDR', 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""")
        conn.commit()
    finally:
        conn.close()
    presensi._activate_tenant_subscription(901, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE)


@pytest.mark.parametrize("values", [
    ("nan", "106", "100"), ("inf", "106", "100"),
    ("91", "106", "100"), ("-6", "181", "100"),
    ("-6", "nan", "100"), ("-6", "106", "0"),
    ("-6", "106", "1.5"), ("", "106", "100"),
])
def test_site_geofence_rejects_invalid_values(values):
    with pytest.raises(ValueError):
        presensi._parse_site_geofence(*values)


def test_site_geofence_entrypoints_persist_only_the_requested_fields(project_workspace_db):
    _activate_test_tenant()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute("UPDATE sites SET notes='Keep notes', payroll_cutoff_scheme='MID_MONTH' WHERE id=901")
    with application.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session['csrf_token'] = 'site-form-test'
        form = dict(csrf_token='site-form-test', update_scope='geofence', latitude='0', longitude='0', radius_meters='125', name='Tampered', client_id='902', notes='Tampered', payroll_cutoff_scheme='MONTH_END')
        response = client.post('/admin/organization/locations/901/update?project_site_id=901', data=form, follow_redirects=True)
        assert response.status_code == 200
        assert response.request.path == '/dashboard/admin/projects/901/setup'
        assert 'Titik koordinat dan radius Project berhasil diperbarui.' in response.text
        assert 'id="project-geofence-lat"' in response.text
        assert 'name="latitude" value="0.0"' in response.text
        with sqlite3.connect(project_workspace_db) as conn:
            row = conn.execute('SELECT latitude,longitude,radius_meters,name,client_id,notes,payroll_cutoff_scheme,timezone FROM sites WHERE id=901').fetchone()
        assert row == (0, 0, 125, 'Project Alpha', 901, 'Keep notes', 'MID_MONTH', 'Asia/Jakarta')
        assert 'name="latitude" value="0.0"' in client.get('/admin/organization/locations').text
        for invalid in [('nan','106','100'), ('-6','181','100'), ('-6','106','0')]:
            response = client.post('/admin/organization/locations/901/update?project_site_id=901', data={**form, **dict(zip(('latitude','longitude','radius_meters'),invalid))}, follow_redirects=True)
            assert response.status_code == 200
            assert 'data-notification-tone="error"' in response.text
        full = dict(csrf_token='site-form-test', client_id='901', name='Project Renamed', timezone='Asia/Jakarta', latitude='-6.25', longitude='106.85', radius_meters='200', notes='Updated notes', payroll_cutoff_scheme='MID_MONTH')
        response = client.post('/admin/organization/locations/901/update', data=full, follow_redirects=True)
        assert response.status_code == 200
        setup = client.get('/dashboard/admin/projects/901/setup').text
        assert 'name="latitude" value="-6.25"' in setup
        assert 'name="longitude" value="106.85"' in setup
        assert 'name="radius_meters" value="200"' in setup
        for endpoint in ['/admin/organization/locations/902/update', '/dashboard/admin/settings/sites/902/update']:
            assert client.post(endpoint, data=form).status_code == 403
        assert client.post('/admin/organization/locations/901/update?project_site_id=902', data=form).status_code == 404
        with client.session_transaction() as session:
            session['user'] = {**session['user'], 'id':903, 'role':'employee', 'email':'project.employee@example.test'}
        denied = client.post('/admin/organization/locations/901/update', data=form)
        assert denied.status_code == 302
        assert denied.location == '/dashboard/pegawai'
    with sqlite3.connect(project_workspace_db) as conn:
        assert conn.execute('SELECT latitude,longitude,radius_meters FROM sites WHERE id=901').fetchone() == (-6.25,106.85,200)
        assert conn.execute('SELECT name FROM sites WHERE id=902').fetchone()[0] == 'Opaque Project'


def _assert_modal_bounds(page, selector):
    expect(page.locator(selector).locator('..')).to_have_css('opacity','1')
    assert page.locator(selector).evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    rect = page.locator(selector).bounding_box()
    viewport = page.viewport_size
    assert rect['x'] >= 0 and rect['x'] + rect['width'] <= viewport['width'] + 1
    assert rect['y'] >= 0 and rect['y'] + rect['height'] <= viewport['height'] + 1


def test_project_geofence_requires_existing_site_edit_permission(project_workspace_db, monkeypatch):
    _activate_test_tenant()
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute("UPDATE users SET role='manager_operational' WHERE id=901")
        before = conn.execute('SELECT latitude,longitude,radius_meters FROM sites WHERE id=901').fetchone()
    original = presensi._effective_permissions_for
    monkeypatch.setattr(presensi, '_effective_permissions_for', lambda user: {**original(user), 'manage_site':False})
    role_permission = presensi._has_role_permission
    monkeypatch.setattr(presensi, '_has_role_permission', lambda role, key: False if key == 'manage_site' else role_permission(role,key))
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session['user'] = {**session['user'], 'role':'manager_operational'}
        page = client.get('/dashboard/admin/projects/901/setup')
        assert page.status_code == 200
        assert 'class="project-geofence-form"' not in page.text
        with client.session_transaction() as session:
            csrf = session['csrf_token']
        response = client.post('/admin/organization/locations/901/update?project_site_id=901', data={
            'csrf_token':csrf, 'update_scope':'geofence', 'latitude':'0', 'longitude':'0', 'radius_meters':'100',
        })
        assert response.status_code == 403
    with sqlite3.connect(project_workspace_db) as conn:
        assert conn.execute('SELECT latitude,longitude,radius_meters FROM sites WHERE id=901').fetchone() == before


def test_project_site_forms_and_copy_modal_browser(project_workspace_db, tmp_path):
    _activate_test_tenant()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        _login(client)
        client.get('/dashboard/admin/projects/901/setup')
        cookie = client.get_cookie(application.config.get('SESSION_COOKIE_NAME','session'))
    conn = presensi._db_connect()
    try:
        source = dict(conn.execute('SELECT * FROM employee_rosters WHERE id=901').fetchone())
        source.update(work_mode_policy_id=1, work_mode='ONSITE', work_mode_policy_version_id=1)
        validated = presensi._validate_employee_roster_payload_with_conn(conn, source)
        fields = ('work_mode_policy_id','work_mode','work_mode_policy_version_id','work_mode_policy_snapshot','work_mode_resolution_provenance')
        conn.execute('UPDATE employee_rosters SET '+ ','.join(f'{field}=?' for field in fields)+' WHERE id=901',tuple(validated[field] for field in fields))
        conn.commit()
    finally:
        conn.close()
    server = _ServerThread(application, _free_port())
    server.start()
    base_url = f'http://127.0.0.1:{server.server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            for theme, viewport in [('light', dict(width=1440,height=1000)), ('dark', dict(width=390,height=844))]:
                context = browser.new_context(base_url=base_url, viewport=viewport)
                context.route('**/*', lambda route: route.continue_() if urlparse(route.request.url).hostname == '127.0.0.1' else route.abort())
                context.add_cookies([dict(name=cookie.key,value=cookie.value,domain='127.0.0.1',path='/')])
                page = context.new_page()
                for endpoint, token, body in [('clients','Client','addClientBody'),('locations','Site','addSiteBody')]:
                    page.goto(f'/admin/organization/{endpoint}')
                    page.evaluate('(theme) => document.documentElement.dataset.theme = theme',theme)
                    button = page.locator(f'#toggleAdd{token}Btn')
                    assert not button.inner_text().strip()
                    expect(button).to_have_attribute('aria-expanded','false')
                    expect(page.locator(f'#{body}')).to_be_hidden()
                    button.press('Enter')
                    expect(button).to_have_attribute('aria-expanded','true')
                    expect(page.locator(f'#{body}')).to_be_visible()
                    button.press('Enter')
                    expect(button).to_have_attribute('aria-expanded','false')
                    expect(page.locator(f'#{body}')).to_be_hidden()
                page.locator('.site-row').first.locator('summary').click()
                page.locator('[data-modal-open="site-edit-901"]').click()
                modal = page.locator('#site-edit-901')
                expect(modal).to_have_class('modal site-edit-modal show')
                assert page.locator('details.dropdown[open]').count() == 0
                _assert_modal_bounds(page,'#site-edit-901 .modal-card')
                assert '37, 99, 235' in modal.locator('button.primary').evaluate('e=>getComputedStyle(e).backgroundImage')
                assert page.locator('#site-edit-901').evaluate('el => Number(getComputedStyle(el).zIndex)') == 250
                modal.locator('[name="latitude"]').fill('0')
                modal.locator('[name="longitude"]').fill('0')
                modal.locator('[name="radius_meters"]').fill('150')
                page.screenshot(path=str(tmp_path / f'edit-project-{theme}.png'),full_page=False,animations='disabled')
                with page.expect_navigation(wait_until='domcontentloaded'):
                    modal.get_by_role('button',name='Simpan Project',exact=True).click()
                assert page.url.endswith('/admin/organization/locations')
                page.goto('/dashboard/admin/projects/901/setup')
                page.evaluate('(theme) => document.documentElement.dataset.theme = theme',theme)
                form = page.locator('.project-geofence-form')
                expect(form.locator('[name="latitude"]')).to_have_value('0.0')
                form.locator('[name="latitude"]').fill('-6.2')
                form.locator('[name="longitude"]').fill('106.8')
                form.locator('[name="radius_meters"]').fill('175')
                with page.expect_navigation(wait_until='domcontentloaded'):
                    form.get_by_role('button',name='Simpan Lokasi').click()
                expect(page.locator('.floating-notification').filter(has_text='Titik koordinat')).to_be_visible()
                page.reload()
                expect(page.locator('#project-geofence-radius')).to_have_value('175')
                page.goto('/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=901&list_date=2026-09-07')
                page.evaluate('(theme) => document.documentElement.dataset.theme = theme',theme)
                page.locator('[data-roster-select-toggle]').click()
                page.locator('[data-roster-select-row][value="901"]').check()
                page.locator('[data-roster-selection-menu-toggle]').click()
                page.locator('[data-roster-copy-selected]').click()
                expect(page.locator('#rosterCopyTargetModal')).to_have_class('modal show')
                _assert_modal_bounds(page,'#rosterCopyTargetModal .modal-card')
                assert '37, 99, 235' in page.locator('#rosterCopyTargetModal button.primary').evaluate('e=>getComputedStyle(e).backgroundImage')
                expect(page.locator('[data-copy-selection-summary]')).to_contain_text('1 roster')
                expect(page.locator('[data-copy-selected-inputs] input')).to_have_value('901')
                page.locator('#copy-target-from').fill('2026-09-14' if theme=='light' else '2026-09-21')
                page.screenshot(path=str(tmp_path / f'copy-roster-{theme}.png'),full_page=False,animations='disabled')
                with page.expect_response('**/rosters/copy') as copied:
                    page.locator('#rosterCopyTargetModal').get_by_role('button',name='Salin Roster',exact=True).click()
                assert copied.value.status == 200, copied.value.json()
                assert copied.value.json()['ok'] is True
                expect(page.locator('[data-roster-copy-progress-value]')).to_have_text('100%',timeout=20000)
                expect(page.locator('[data-roster-copy-progress-status]')).to_contain_text('berhasil')
                _assert_modal_bounds(page,'#rosterCopyProgressModal .modal-card')
                context.close()
            browser.close()
    finally:
        server.stop()
    with sqlite3.connect(project_workspace_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE site_id=901 AND roster_date IN ('2026-09-14','2026-09-21')").fetchone()[0] == 2
