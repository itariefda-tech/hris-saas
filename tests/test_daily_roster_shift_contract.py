from pathlib import Path

import pytest
from werkzeug.datastructures import MultiDict

import app as presensi
from services.daily_roster_shift_setup import execute as execute_daily_shift_setup
from tests.test_shift_employee_canonical_r1b import r1b_db, _actor
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)


def _shift(scope, owner, code):
    conn = presensi._db_connect()
    field = {'EMPLOYEE': 'employee_id', 'SITE': 'site_id', 'CLIENT': 'client_id'}[scope]
    shift_id = conn.execute(
        f"INSERT INTO shifts(tenant_id,name,code,start_time,end_time,is_active,scope_type,{field},created_at) VALUES(91000,?,?,'08:00','17:00',1,?,?,CURRENT_TIMESTAMP)",
        (code, code, scope, owner),
    ).lastrowid
    conn.commit(); conn.close()
    return shift_id


def _form(shift_id, **extra):
    return MultiDict({'assignment_id': '91600', 'roster_date': '2026-09-10',
                      'month': '2026-09', 'shift_id': str(shift_id),
                      'work_mode_policy_id': '1', **extra})


def _daily_shift_setup_payload():
    return {
        'request_key': '123e4567-e89b-12d3-a456-426614174000', 'site_id': 91200, 'month': '2026-09',
        'setup_shifts': [
            {'key': 'setup-0', 'name': 'Daily Setup Pagi', 'start_time': '07:00', 'end_time': '15:00', 'grace_minutes': 10, 'minimum_work_minutes': 420, 'is_off_day': False},
            {'key': 'setup-1', 'name': 'Daily Setup Libur', 'start_time': '', 'end_time': '', 'grace_minutes': 10, 'minimum_work_minutes': 420, 'is_off_day': True},
        ],
    }


def test_daily_shift_setup_preview_save_creates_site_scoped_masters(r1b_db):
    payload = _daily_shift_setup_payload()
    conn = presensi._db_connect()
    before = conn.execute("SELECT COUNT(*) FROM shifts WHERE name LIKE 'Daily Setup %'").fetchone()[0]
    conn.close()
    preview = execute_daily_shift_setup(presensi, payload, _actor(), secret='daily-setup-secret')
    assert preview['shift_count'] == 2
    assert 'preview_token' in preview
    conn = presensi._db_connect()
    assert conn.execute("SELECT COUNT(*) FROM shifts WHERE name LIKE 'Daily Setup %'").fetchone()[0] == before
    conn.close()
    saved = execute_daily_shift_setup(presensi, payload, _actor(), secret='daily-setup-secret', save=True, token=preview['preview_token'])
    assert saved['shift_count'] == 2
    conn = presensi._db_connect()
    rows = conn.execute("SELECT name, start_time, end_time, grace_minutes, minimum_work_minutes, is_off_day, scope_type, site_id FROM shifts WHERE name LIKE 'Daily Setup %' ORDER BY name").fetchall()
    conn.close()
    assert [tuple(row) for row in rows] == [
        ('Daily Setup Libur', '00:00', '00:00', 0, 0, 1, 'SITE', 91200),
        ('Daily Setup Pagi', '07:00', '15:00', 10, 420, 0, 'SITE', 91200),
    ]


def test_daily_shift_setup_http_and_daily_form_contract(r1b_db):
    _enable_http_actor()
    app = _flask_app()
    assert presensi._permission_for_admin_endpoint('admin.daily_roster_shift_setup_preview') == 'manage_schedule'
    assert presensi._admin_endpoint_menu_key('admin.daily_roster_shift_setup_save') == 'rosters'
    assert presensi._permission_for_admin_endpoint('admin.daily_roster_preview') == 'manage_project'
    assert presensi._admin_endpoint_menu_key('admin.daily_roster_apply') == 'rosters'
    with app.test_client() as client:
        _login(client)
        headers = {'X-CSRF-Token': 'csrf-rcr3a'}
        assert client.post('/dashboard/admin/rosters/daily/shift-setup/preview', json={'setup': _daily_shift_setup_payload()}).status_code == 403
        preview = client.post('/dashboard/admin/rosters/daily/shift-setup/preview', json={'setup': _daily_shift_setup_payload()}, headers=headers)
        assert preview.status_code == 200, preview.get_data(as_text=True)
        saved = client.post('/dashboard/admin/rosters/daily/shift-setup/save', json={'setup': _daily_shift_setup_payload(), 'preview_token': preview.json['preview_token'], 'roster_page': 'add'}, headers=headers)
        assert saved.status_code == 200, saved.get_data(as_text=True)
        assert '/rosters/add?' in saved.json['redirect_url']
        page = client.get(saved.json['redirect_url'])
        matrix_html = client.get('/dashboard/admin/rosters?site_id=91200&month=2026-09').get_data(as_text=True)
    html = page.get_data(as_text=True)
    assert 'data-daily-roster-shift-setup' in html
    assert 'data-tooltip="Create Shift"' in html
    assert 'aria-label="Create Shift"' in html
    assert 'aria-controls="dailyShiftSetupContent"' in html
    assert '<span>Setup Shift</span>' not in html
    assert 'Setup tidak membuat durasi maupun pola roster.' not in html
    assert 'daily_roster_shift_setup.js' in html
    assert 'data-daily-shift-setup-toggle' in html
    assert 'data-daily-shift-setup-content' in html
    assert 'Pilih Employee untuk melihat Shift yang tersedia.' not in html
    assert 'id="roster-notes"' not in html
    assert 'id="daily-setup-shift-count"' not in html
    assert 'data-daily-shift-add' in html
    assert '>+</button>' in html
    assert 'grid-template-columns:108px 195px 104px 104px 82px 135px auto' in html
    shift_setup_script = (Path(presensi.__file__).resolve().parent / "static/js/daily_roster_shift_setup.js").read_text(encoding="utf-8")
    assert "save.disabled = !form.checkValidity()" in shift_setup_script
    assert "save.disabled = !form.reportValidity()" not in shift_setup_script
    assert "daily-shift-setup-remove" in shift_setup_script
    assert "index === total - 1" in shift_setup_script
    assert "data-daily-shift-setup-toggle" in shift_setup_script
    assert 'data-daily-roster-authoring' in html
    assert 'data-daily-roster-preview-modal' in html
    assert '>Preview</button>' in html
    assert 'data-daily-preview-apply disabled>Apply</button>' in html
    assert 'data-daily-roster-selection' in matrix_html
    assert 'Aksi roster terpilih' in matrix_html
    assert 'data-roster-copy-selected' in matrix_html
    assert 'data-roster-lock-selected' in matrix_html


def test_daily_precedence_and_empty_scope_block_atomic_write(r1b_db):
    client_shift = _shift('CLIENT', 91100, 'CLIENT-DAY')
    employee_shift = _shift('EMPLOYEE', 91300, 'EMP-DAY')
    for allowed, denied in [(employee_shift, 91500), (91500, client_shift), (client_shift, 90500)]:
        payload, error = presensi._roster_payload_from_form(_form(denied), _actor())
        assert error is None
        with pytest.raises(ValueError, match='prioritas'):
            presensi._upsert_employee_roster(payload, _actor())
        payload, error = presensi._roster_payload_from_form(_form(allowed), _actor())
        assert error is None
        presensi._upsert_employee_roster(payload, _actor())
        conn = presensi._db_connect()
        row = conn.execute('SELECT shift_id,status FROM employee_rosters WHERE employee_id=91300').fetchone()
        assert tuple(row) == (allowed, 'scheduled')
        scope = 'EMPLOYEE' if allowed == employee_shift else 'SITE' if allowed == 91500 else 'CLIENT'
        conn.execute('UPDATE shifts SET is_active=0 WHERE tenant_id=91000 AND scope_type=?', (scope,))
        conn.commit(); conn.close()
    payload, _ = presensi._roster_payload_from_form(_form(90500), _actor())
    with pytest.raises(ValueError, match='belum memiliki setup Shift'):
        presensi._upsert_employee_roster(payload, _actor())
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 1
    assert conn.execute('SELECT shift_id FROM employee_rosters').fetchone()[0] == client_shift
    conn.close()


def test_selected_month_owns_daily_create_and_edit_cancel_http(r1b_db):
    _enable_http_actor()
    app = _flask_app()
    with app.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session['csrf_token'] = 'daily-csrf'
        data = dict(_form(91500, csrf_token='daily-csrf', status='cancelled'))
        mismatched = client.post('/dashboard/admin/rosters/save', data={**data, 'month': '2026-08'})
        assert mismatched.status_code == 302
        conn = presensi._db_connect()
        assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 0
        conn.close()
        created = client.post('/dashboard/admin/rosters/save', data=data)
        assert created.status_code == 302
        assert 'month=2026-09' in created.location
        conn = presensi._db_connect()
        row = dict(conn.execute('SELECT * FROM employee_rosters').fetchone()); conn.close()
        assert row['status'] == 'scheduled'
        assert client.post('/dashboard/admin/rosters/save', data={**data, 'notes': 'attempted replacement'}).status_code == 302
        conn = presensi._db_connect()
        unchanged = dict(conn.execute('SELECT * FROM employee_rosters').fetchone()); conn.close()
        assert unchanged['id'] == row['id'] and unchanged['notes'] == row['notes']
        assert client.post(f"/dashboard/admin/rosters/{row['id']}/edit", data={**data, 'expected_updated_at': row['updated_at']}).status_code == 302
        conn = presensi._db_connect()
        assert conn.execute('SELECT status FROM employee_rosters').fetchone()[0] == 'cancelled'
        conn.close()


def test_matrix_create_accepts_cross_month_date_and_keeps_matrix_on_error(r1b_db):
    _enable_http_actor()
    conn = presensi._db_connect()
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=91200")
    conn.commit()
    conn.close()
    app = _flask_app()
    with app.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session['csrf_token'] = 'daily-csrf'
        data = dict(_form(91500, csrf_token='daily-csrf', month='2026-10', roster_date='2026-09-20',
                          matrix_month='2026-10', matrix_create='1', site_id='91200'))
        response = client.post('/dashboard/admin/rosters/save', data=data)
        assert response.status_code == 302
        conn = presensi._db_connect()
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE roster_date='2026-09-20'").fetchone()[0] == 1
        conn.close()
        duplicate = client.post('/dashboard/admin/rosters/save', data=data)
        assert duplicate.status_code == 302
        assert '/rosters/add' not in duplicate.location
        assert 'month=2026-10' in duplicate.location
        outside = client.post('/dashboard/admin/rosters/save', data={**data, 'roster_date': '2026-09-10'})
        assert outside.status_code == 302
        conn = presensi._db_connect()
        assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 1
        conn.close()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_matrix_browser_create_cross_month_and_reload(r1b_db):
    _enable_http_actor()
    conn = presensi._db_connect()
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=91200")
    conn.commit(); conn.close()
    presensi._create_user(name='Matrix HR', email='matrix.midperiod@test.local', role='hr_superadmin',
                          password='secret123', tenant_id=91000, tier='enterprise')
    port = _free_port(); server = _ServerThread(_flask_app(), port); server.start()
    base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base, viewport={'width': 1360, 'height': 960})
            _login_browser_context(context, base, 'matrix.midperiod@test.local')
            page = context.new_page()
            page.goto('/dashboard/admin/rosters?site_id=91200&month=2026-10', wait_until='networkidle')
            page.locator('[data-matrix-cell-create][data-roster-assignment-id="91600"][data-roster-date="2026-09-20"]').click()
            page.locator('#roster-edit-shift').select_option('91500')
            page.locator('#rosterEditForm button[type=submit]').click()
            page.wait_for_load_state('networkidle')
            assert 'month=2026-10' in page.url
            page.reload(wait_until='networkidle')
            assert page.locator('[data-matrix-cell-edit][data-roster-date="2026-09-20"]').count() == 1
            browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_daily_browser_month_shift_save_reload_edit(r1b_db):
    _enable_http_actor()
    employee_shift = _shift('EMPLOYEE', 91300, 'EMP-ONLY')
    client_shift = _shift('CLIENT', 91100, 'CLIENT-ONLY')
    presensi._create_user(name='Daily Admin', email='daily.browser@test.local', role='hr_superadmin',
                          password='secret123', tenant_id=91000, tier='enterprise')
    port = _free_port()
    server = _ServerThread(_flask_app(), port)
    server.start()
    base_url = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={'width': 1360, 'height': 960})
            _login_browser_context(context, base_url, 'daily.browser@test.local')
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto('/dashboard/admin/rosters/add?month=2026-09&site_id=91200')
            assert page.locator('#roster-daily-project-filter').input_value() == '91200'
            assert page.locator('#roster-period-start').count() == 0
            page.locator('#roster-date').fill('2026-09-10')
            page.locator('#roster-assignment').select_option('91600')
            assert page.locator('#roster-shift option:not([disabled])').evaluate_all('(options) => options.map(o => o.value)') == ['', str(employee_shift)]
            assert page.locator('#roster-status').count() == 0
            page.locator('#roster-date').fill('2026-09-10')
            page.locator('#roster-shift').select_option(str(employee_shift))
            page.locator('[data-roster-form] form.roster-form-grid button[type=submit]').click()
            preview_modal = page.locator('[data-daily-roster-preview-modal]')
            preview_modal.wait_for(state='visible')
            preview_modal.locator('[data-daily-preview-apply]').click()
            page.wait_for_url('**/rosters?**month=2026-09*', wait_until='networkidle')
            page.reload()
            assert 'employee_user_id=91400' not in page.url
            if page.locator('a.hr-binder-tab').filter(has_text='Daftar Roster').count() > 0:
                page.locator('a.hr-binder-tab').filter(has_text='Daftar Roster').click()
            if page.locator('a.hr-binder-tab').filter(has_text='Roster Harian').count() > 0:
                page.locator('a.hr-binder-tab').filter(has_text='Roster Harian').click()
                page.reload()
            assert page.locator('#roster-daily-project-filter').input_value() == '91200'
            assert page.locator('[data-roster-edit]').count() == 1
            page.locator('[data-roster-edit]').first.click()
            assert page.locator('#roster-edit-shift').input_value() == str(employee_shift)
            page.locator('#roster-edit-status').select_option('cancelled')
            page.locator('#rosterEditForm button[type=submit]').click()
            page.reload()
            assert page.locator('.roster-list-date.is-cancelled').count() == 1
            page.set_viewport_size({'width': 390, 'height': 844})
            assert page.locator('#roster-period-month').is_visible()
            assert page.locator('#roster-period-month').input_value() == '2026-09'
            for scope, expected in [('EMPLOYEE', ['91500', '91501']), ('SITE', [str(client_shift)]), ('CLIENT', [])]:
                conn = presensi._db_connect()
                conn.execute('UPDATE shifts SET is_active=0 WHERE tenant_id=91000 AND scope_type=?', (scope,))
                conn.commit(); conn.close()
                page.goto('/dashboard/admin/rosters/add?site_id=91200')
                page.locator('#roster-date').fill('2026-09-10')
                page.locator('#roster-assignment').select_option('91600')
                actual = page.locator('#roster-shift option:not([disabled])').evaluate_all('(options) => options.map(o => o.value).filter(Boolean)')
                assert sorted(actual) == sorted(expected)
                assert page.locator('[data-roster-form] form.roster-form-grid button[type=submit]').is_disabled() == (not expected)
            assert 'belum memiliki setup Shift' in page.locator('#roster-shift-help').inner_text()
            assert not errors
            browser.close()
    finally:
        server.stop()


def test_shift_choices_do_not_mix_other_employee_site_client_or_inactive():
    rows = [
        {"id": 1, "scope_type": "EMPLOYEE", "employee_id": 99, "is_active": 1},
        {"id": 2, "scope_type": "SITE", "site_id": 88, "is_active": 1},
        {"id": 3, "scope_type": "CLIENT", "client_id": 77, "is_active": 1},
        {"id": 4, "scope_type": "EMPLOYEE", "employee_id": 1, "is_active": 0},
        {"id": 5, "scope_type": "CLIENT", "client_id": 3, "is_active": 1},
    ]
    assert [row["id"] for row in presensi._daily_roster_shift_choices(
        rows, employee_id=1, site_id=2, client_id=3,
    )] == [5]
