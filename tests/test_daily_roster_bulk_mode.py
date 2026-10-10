import pytest
from werkzeug.datastructures import MultiDict

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db, _actor
from tests.test_daily_roster_shift_contract import _shift
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.roster_browser_transport import buffer_roster_documents
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)


def _setup():
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments(id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES(91601,91000,91301,91401,91100,91200,'2026-07-01','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()


def _form(**extra):
    data = MultiDict({
        'roster_mode': 'bulk', 'month': '2026-09', 'roster_date': '2026-09-10',
        'client_id': '91100', 'site_filter_id': '91200', 'shift_id': '91500',
        'work_mode_policy_id': '1', 'notes': 'Daily bulk', 'status': 'cancelled',
        **extra,
    })
    data.setlist('employee_ids', ['91300', '91301'])
    return data


def test_daily_bulk_preview_apply_and_replay_use_dated_assignment(r1b_db):
    _setup()
    preview = presensi._roster_bulk_generate_from_form(_form(), _actor())
    assert preview['status'] == 'dry_run_completed'
    assert preview['summary']['would_create'] == 2
    assert preview['request']['status'] == 'scheduled'
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 0
    conn.close()
    result = presensi._shift_r1g_apply_batch(preview['batch_key'], preview['source_checksum'], _actor())
    assert result['processed'] == 2 and result['error_count'] == 0
    assert presensi._shift_r1g_apply_batch(preview['batch_key'], preview['source_checksum'], _actor())['idempotent_replay']
    conn = presensi._db_connect()
    rows = conn.execute('SELECT employee_id,assignment_id,site_id,client_id,status,roster_date,source FROM employee_rosters ORDER BY employee_id').fetchall()
    assert [tuple(row) for row in rows] == [
        (91300, 91600, 91200, 91100, 'scheduled', '2026-09-10', 'bulk_employee_shift'),
        (91301, 91601, 91200, 91100, 'scheduled', '2026-09-10', 'bulk_employee_shift'),
    ]
    conn.close()
    preserved = presensi._roster_bulk_generate_from_form(_form(shift_id='91501'), _actor())
    assert preserved['summary']['existing_preserved'] == 2
    assert preserved['summary']['would_create'] == 0


def test_daily_bulk_rejects_scope_date_and_shift_mismatches(r1b_db):
    _setup()
    for override in ({'client_id': '92100'}, {'site_filter_id': '92200'}, {'roster_date': '2026-06-10', 'month': '2026-06'}):
        preview = presensi._roster_bulk_generate_from_form(_form(**override), _actor())
        assert preview['status'] == 'blocked'
        with pytest.raises(ValueError, match='belum siap'):
            presensi._shift_r1g_apply_batch(preview['batch_key'], preview['source_checksum'], _actor())
    foreign = _form()
    foreign.setlist('employee_ids', ['91300', '92300'])
    assert presensi._roster_bulk_generate_from_form(foreign, _actor())['status'] == 'blocked'
    for invalid_scope in ({'client_id': '0'}, {'site_filter_id': '0'}):
        with pytest.raises(ValueError, match='Client dan Site wajib'):
            presensi._roster_bulk_generate_from_form(_form(**invalid_scope), _actor())
    with pytest.raises(ValueError, match='sesuai bulan'):
        presensi._roster_bulk_generate_from_form(_form(month='2026-08'), _actor())
    _shift('EMPLOYEE', 91300, 'SPECIAL-BULK')
    preview = presensi._roster_bulk_generate_from_form(_form(), _actor())
    assert preview['status'] == 'blocked'
    assert preview['summary']['error'] == 1
    assert 'prioritas' in preview['rows'][0]['message']
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 0
    conn.close()


def test_daily_bulk_rechecks_setup_at_apply(r1b_db):
    _setup()
    preview = presensi._roster_bulk_generate_from_form(_form(), _actor())
    _shift('EMPLOYEE', 91301, 'SPECIAL-AFTER-PREVIEW')
    with pytest.raises(ValueError, match='berubah setelah preview'):
        presensi._shift_r1g_apply_batch(preview['batch_key'], preview['source_checksum'], _actor())
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 0
    conn.close()


def test_daily_bulk_http_csrf_and_legacy_tab_handoff(r1b_db):
    _setup(); _enable_http_actor()
    with _flask_app().test_client() as client:
        _login(client)
        assert client.post('/dashboard/admin/rosters/save', data=_form()).status_code == 403
        response = client.post('/dashboard/admin/rosters/save', data=_form(csrf_token='csrf-rcr3a'))
        assert response.status_code == 302
        assert 'roster_tab=daily' in response.location and 'batch_key=' in response.location
        html = client.get(response.location).get_data(as_text=True)
        assert 'data-r1g-bulk-preview' in html and 'Konfirmasi &amp; Simpan Roster' in html
        legacy = client.get('/dashboard/admin/rosters?roster_tab=bulk')
        assert legacy.status_code == 302
        assert 'roster_tab=daily' in legacy.location and 'roster_mode=bulk' in legacy.location
        legacy_html = client.get(legacy.location).get_data(as_text=True)
        assert 'class="roster-daily-form-fieldset" disabled' in legacy_html
        assert 'id="roster-mode"' in legacy_html
        assert 'name="roster_mode" value="bulk"' in legacy_html
        scoped_html = client.get(f'{legacy.location}&site_id=91200').get_data(as_text=True)
        assert 'id="roster-mode" type="hidden" name="roster_mode" value="bulk"' in scoped_html
        assert 'data-roster-mode-toggle aria-checked="true"' in scoped_html
        assert 'Bulk Shift</span></a>' not in html


def test_daily_modal_preview_apply_contract_for_single_and_bulk(r1b_db):
    _setup(); _enable_http_actor()
    with _flask_app().test_client() as client:
        _login(client)
        single = {
            'csrf_token': 'csrf-rcr3a', 'roster_mode': 'per_employee',
            'month': '2026-09', 'roster_date': '2026-09-03',
            'assignment_id': '91600', 'client_id': '91100', 'site_id': '91200',
            'site_filter_id': '91200', 'shift_id': '91500',
            'work_mode_policy_id': '1', 'notes': 'Single preview',
        }
        mismatch = client.post(
            '/dashboard/admin/rosters/daily/preview',
            data={**single, 'roster_date': '2026-10-03'},
        )
        assert mismatch.status_code == 422
        assert 'sesuai bulan' in mismatch.json['message']
        preview = client.post('/dashboard/admin/rosters/daily/preview', data=single)
        assert preview.status_code == 200, preview.get_data(as_text=True)
        assert preview.json['preview_kind'] == 'single'
        assert preview.json['preview']['summary']['would_create'] == 1
        applied = client.post('/dashboard/admin/rosters/daily/apply', data={
            'csrf_token': 'csrf-rcr3a', 'preview_kind': 'single',
            'preview_token': preview.json['preview_token'],
        })
        assert applied.status_code == 200, applied.get_data(as_text=True)
        assert 'month=2026-09' in applied.json['redirect_url']

        bulk_form = _form(csrf_token='csrf-rcr3a', roster_date='2026-09-04')
        bulk_preview = client.post('/dashboard/admin/rosters/daily/preview', data=bulk_form)
        assert bulk_preview.status_code == 200, bulk_preview.get_data(as_text=True)
        assert bulk_preview.json['preview_kind'] == 'bulk'
        assert bulk_preview.json['preview']['summary']['would_create'] == 2
        bulk_applied = client.post('/dashboard/admin/rosters/daily/apply', data={
            'csrf_token': 'csrf-rcr3a', 'preview_kind': 'bulk',
            'batch_key': bulk_preview.json['batch_key'],
            'source_checksum': bulk_preview.json['source_checksum'],
        })
        assert bulk_applied.status_code == 200, bulk_applied.get_data(as_text=True)
        assert 'month=2026-09' in bulk_applied.json['redirect_url']
    conn = presensi._db_connect()
    try:
        rows = conn.execute('SELECT roster_date FROM employee_rosters ORDER BY roster_date, employee_id').fetchall()
        assert [row['roster_date'] for row in rows] == ['2026-09-03', '2026-09-04', '2026-09-04']
    finally:
        conn.close()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_daily_bulk_browser_toggle_scope_preview_apply_reload(r1b_db):
    _setup(); _enable_http_actor()
    presensi._create_user(name='Daily Bulk Admin', email='daily.bulk@test.local', role='hr_superadmin',
                          password='secret123', tenant_id=91000, tier='enterprise')
    port = _free_port(); server = _ServerThread(_flask_app(), port); server.start()
    base_url = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={'width': 1360, 'height': 960})
            buffer_roster_documents(context)
            _login_browser_context(context, base_url, 'daily.bulk@test.local')
            page = context.new_page(); errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto('/dashboard/admin/rosters/add?month=2026-09&site_id=91200')
            assert page.locator('#roster-mode').input_value() == 'per_employee'
            assert page.locator('#roster-bulk-field').is_hidden()
            assert page.locator('.hr-binder-tab').filter(has_text='Bulk Shift').count() == 0
            page.locator('[data-roster-mode-toggle]').click()
            setup = page.locator('[data-daily-roster-shift-setup]')
            create_shift = setup.get_by_role('button', name='Create Shift', exact=True)
            assert create_shift.get_attribute('aria-expanded') == 'false'
            create_shift.click()
            setup.locator('[data-setup-shift-name]').fill('New Shared Bulk Shift')
            setup.locator('[data-setup-shift-start]').fill('08:00')
            setup.locator('[data-setup-shift-end]').fill('17:00')
            setup.locator('[data-daily-shift-setup-save]').click()
            page.wait_for_url('**roster_mode=bulk')
            page.reload()
            assert page.locator('#roster-mode').input_value() == 'bulk'
            conn = presensi._db_connect()
            new_shift = dict(conn.execute("SELECT id,scope_type,employee_id FROM shifts WHERE name='New Shared Bulk Shift'").fetchone())
            conn.close()
            assert new_shift['scope_type'] == 'SITE' and new_shift['employee_id'] is None
            assert not page.locator('#roster-bulk-field [name=employee_ids]:checked').count()
            assert page.locator(f'#roster-shift option[value="{new_shift["id"]}"]').is_enabled()
            assert page.locator('[data-roster-form] form.roster-form-grid button[type=submit]').is_disabled()
            page.locator('[data-roster-mode-toggle]').click()
            page.locator('#roster-date').fill('2026-09-10')
            page.locator('#roster-assignment').select_option('91600')
            page.locator('[data-roster-mode-toggle]').click()
            assert page.locator('#roster-assignment').is_disabled()
            assert page.locator('#roster-bulk-field').is_visible()
            boxes = page.locator('#roster-bulk-field [name=employee_ids]:not([disabled])')
            assert boxes.evaluate_all('(boxes) => boxes.map(b => b.value)') == ['91300', '91301']
            assert page.locator('#roster-bulk-field .roster-bulk-selection').inner_text().splitlines() == ['Alice', 'Bob']
            page.locator('#roster-bulk-all').check()
            assert boxes.evaluate_all('(boxes) => boxes.every(b => b.checked)')
            assert page.locator(f'#roster-shift option[value="{new_shift["id"]}"]').is_enabled()
            page.locator('#roster-shift').select_option('91500')
            page.locator('#roster-work-mode').select_option('1')
            page.locator('[data-roster-mode-toggle]').click()
            assert page.locator('#roster-bulk-field').is_hidden()
            assert page.locator('#roster-assignment').is_enabled()
            page.locator('[data-roster-mode-toggle]').click()
            page.locator('#roster-bulk-all').check()
            page.locator('#roster-shift').select_option('91500')
            page.locator('[data-roster-form] form.roster-form-grid button[type=submit]').click()
            preview_modal = page.get_by_role('dialog', name='Previes roster harian')
            preview_modal.wait_for(state='visible')
            assert preview_modal.get_by_role('table', name='Preview Roster Harian').locator('tbody tr').count() == 2
            preview_modal.get_by_role('button', name='Apply').click()
            page.wait_for_url('**/rosters?**month=2026-09*')
            page.reload()
            assert page.locator('.roster-matrix-table').count() == 1
            page.goto('/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200')
            assert page.locator('.roster-list-table tbody tr').count() == 2
            page.set_viewport_size({'width': 390, 'height': 844})
            page.goto('/dashboard/admin/rosters/add?site_id=91200&roster_mode=bulk')
            assert page.locator('#roster-bulk-field').is_visible()
            _shift('EMPLOYEE', 91301, 'BULK-BROWSER-SPECIAL')
            page.reload()
            page.locator('#roster-date').fill('2026-09-10')
            page.locator('#roster-bulk-all').check()
            assert page.locator('[data-roster-form] form.roster-form-grid button[type=submit]').is_disabled()
            assert 'Tidak ada Shift yang berlaku' in page.locator('#roster-shift-help').inner_text()
            page.locator('#roster-bulk-field [name=employee_ids][value="91301"]').uncheck()
            assert page.locator('[data-roster-form] form.roster-form-grid button[type=submit]').is_enabled()
            assert not errors
            browser.close()
    finally:
        server.stop()
