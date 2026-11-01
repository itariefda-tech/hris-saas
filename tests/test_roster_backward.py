"""Backward UAT generation uses disposable data and dated canonical Assignment."""
import json
from datetime import date

import pytest
import app as presensi
from tests.test_roster_continuation import _setup, _bulk_payload, _rows
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _actor_a
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.test_outsource_enterprise_playwright_smoke import (
    sync_playwright, _ServerThread, _free_port, _launch_chromium, _login_browser_context,
)


def _reference(payload):
    for cycle in payload:
        request = dict(template_id=cycle['template_id'], crew_ids=cycle['crew_ids'],
                       date_from='2026-10-01', date_to='2026-10-15', work_mode_policy_id=1)
        preview = presensi._shift_rotation_create_dry_run(request, _actor_a())
        assert preview['status'] == 'dry_run_completed'
        presensi._shift_rotation_apply_batch(preview['batch_key'], preview['source_checksum'], _actor_a())


def _submit(client, cycles):
    return client.post('/dashboard/admin/rosters/rotations/backward/generate', data={
        'csrf_token': 'csrf-rcr3a', 'site_id': '91200', 'month': '2026-10',
        'expected_from': '2026-08-16', 'expected_to': '2026-09-15',
        'cycles_json': json.dumps(cycles), 'date_from': '2020-01-01', 'date_to': '2020-01-01'})


def test_backward_projects_cycle_and_skips_unassigned_dates_and_employees(r1b_db):
    payload = _bulk_payload(); _enable_http_actor()
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-09-01' WHERE id=91600")
        conn.execute("UPDATE assignments SET start_date='2026-10-01' WHERE id=91601")
    _reference(payload['cycles'])
    before = _rows()
    with _flask_app().test_client() as client:
        _login(client)
        assert client.post('/dashboard/admin/rosters/rotations/backward/generate', data={
            'site_id': '91200', 'month': '2026-10', 'cycles_json': json.dumps(payload['cycles'])}).status_code == 403
        response = _submit(client, payload['cycles'])
        assert response.status_code == 302 and 'month=2026-09' in response.location
        _submit(client, payload['cycles'])
    with presensi._db_connect() as conn:
        rows = [dict(r) for r in conn.execute("SELECT employee_id,roster_date,shift_id,assignment_id FROM employee_rosters WHERE roster_date<'2026-09-16' ORDER BY roster_date")]
        assert len(rows) == 15
        assert all(r['employee_id'] == 91300 and r['assignment_id'] == 91600 for r in rows)
        pattern = [91500,91500,91501,91501,90500,90500]
        for r in rows:
            index = ((date.fromisoformat(r['roster_date']) - date(2026,9,16)).days + 1) % len(pattern)
            assert r['shift_id'] == pattern[index]
        assert conn.execute('SELECT effective_from FROM shift_crew_memberships WHERE employee_id=91300').fetchone()[0] == '2026-09-16'
    assert [r for r in _rows() if r['roster_date'] >= '2026-09-16'] == before


def test_backward_requires_reference_and_preserves_existing(r1b_db):
    payload = _setup(); _enable_http_actor()
    cycle = [{'template_id': payload['template_id'], 'crew_ids': payload['crew_ids']}]
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-08-01' WHERE id=91600")
    with _flask_app().test_client() as client:
        _login(client)
        response = _submit(client, cycle)
        assert 'rotation_view=backward' in response.location and _rows() == []
        _reference(cycle)
        with presensi._db_connect() as conn:
            conn.execute("INSERT INTO employee_rosters (tenant_id,employee_id,employee_user_id,assignment_id,client_id,site_id,shift_id,roster_date,status,source,created_at) VALUES (91000,91300,91400,91600,91100,91200,91501,'2026-09-01','scheduled','manual',CURRENT_TIMESTAMP)")
        _submit(client, cycle)
        with presensi._db_connect() as conn:
            row = conn.execute("SELECT source,shift_id FROM employee_rosters WHERE employee_id=91300 AND roster_date='2026-09-01'").fetchone()
            assert tuple(row) == ('manual',91501)
            assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE roster_date BETWEEN '2026-08-16' AND '2026-09-15'").fetchone()[0] == 31


def test_backward_blocks_overlap_and_rejects_cross_tenant(r1b_db):
    payload = _setup(); _enable_http_actor()
    cycle = [{'template_id': payload['template_id'], 'crew_ids': payload['crew_ids']}]
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-08-01' WHERE id=91600")
    _reference(cycle)
    before = _rows()
    with presensi._db_connect() as conn:
        conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,end_date,status,created_at) VALUES (91602,91000,91300,91400,91100,91200,'2026-09-01','2026-09-10','ACTIVE',CURRENT_TIMESTAMP)")
    with _flask_app().test_client() as client:
        _login(client)
        response = _submit(client, cycle)
        assert 'rotation_view=backward' in response.location
        assert 'tumpang tindih' in client.get(response.location).get_data(as_text=True)
        response = client.post('/dashboard/admin/rosters/rotations/backward/generate', data={
            'csrf_token':'csrf-rcr3a', 'site_id':'92200', 'month':'2026-10', 'cycles_json':json.dumps(cycle)})
        assert response.status_code == 302
    assert _rows() == before


def test_backward_bulk_blocks_duplicate_personnel_atomically(r1b_db):
    payload = _bulk_payload(shared_employee=True); _enable_http_actor()
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-08-01' WHERE id=91600")
    _reference(payload['cycles']); before = _rows()
    with _flask_app().test_client() as client:
        _login(client)
        response = _submit(client, payload['cycles'])
        assert 'rotation_view=backward' in response.location
        assert 'lebih dari satu regu' in client.get(response.location).get_data(as_text=True)
    assert _rows() == before


def test_backward_uses_historical_ended_assignment_without_modifying_it(r1b_db):
    payload = _setup(); _enable_http_actor()
    cycle = [{'template_id': payload['template_id'], 'crew_ids': payload['crew_ids']}]
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-09-16' WHERE id=91600")
        conn.execute("INSERT INTO assignments(id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,end_date,status,created_at) VALUES(91602,91000,91300,91400,91100,91200,'2026-08-16','2026-09-15','ENDED',CURRENT_TIMESTAMP)")
    _reference(cycle)
    with _flask_app().test_client() as client:
        _login(client)
        assert 'month=2026-09' in _submit(client, cycle).location
    with presensi._db_connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE assignment_id=91602 AND roster_date BETWEEN '2026-08-16' AND '2026-09-15'").fetchone()[0] == 31
        assert tuple(conn.execute('SELECT status,start_date,end_date FROM assignments WHERE id=91602').fetchone()) == ('ENDED','2026-08-16','2026-09-15')


def test_backward_rejects_stale_project_payroll_period(r1b_db):
    payload = _setup(); _enable_http_actor()
    cycle = [{'template_id': payload['template_id'], 'crew_ids': payload['crew_ids']}]
    _reference(cycle); before = _rows()
    with presensi._db_connect() as conn:
        conn.execute("UPDATE sites SET payroll_cutoff_scheme='MONTH_END' WHERE id=91200")
    with _flask_app().test_client() as client:
        _login(client)
        result = _submit(client, cycle)
        assert 'rotation_view=backward' in result.location
        assert 'Periode Project berubah' in client.get(result.location).get_data(as_text=True)
    assert _rows() == before


@pytest.mark.parametrize('month,reference_date,expected_start,expected_end,count', [
    ('2027-01', '2027-01-31', '2026-12-01', '2026-12-31', 31),
    ('2028-03', '2028-03-31', '2028-02-01', '2028-02-29', 29),
])
def test_backward_period_boundaries(r1b_db, month, reference_date, expected_start, expected_end, count):
    from services.roster_backward import generate
    payload = _setup()
    with presensi._db_connect() as conn:
        conn.execute("UPDATE sites SET payroll_cutoff_scheme='MONTH_END' WHERE id=91200")
    preview = presensi._shift_rotation_create_dry_run({
        'template_id': payload['template_id'], 'crew_ids': payload['crew_ids'],
        'date_from': reference_date, 'date_to': reference_date, 'work_mode_policy_id': 1}, _actor_a())
    presensi._shift_rotation_apply_batch(preview['batch_key'], preview['source_checksum'], _actor_a())
    result = generate(presensi, _actor_a(), dict(presensi._get_site_by_id(91200)), month,
                      [{'template_id': payload['template_id'], 'crew_ids': payload['crew_ids']}],
                      expected_from=expected_start, expected_to=expected_end)
    assert result['created'] == count
    with presensi._db_connect() as conn:
        assert tuple(conn.execute('SELECT MIN(roster_date),MAX(roster_date),COUNT(*) FROM employee_rosters WHERE roster_date BETWEEN ? AND ?',
                                  (expected_start, expected_end)).fetchone()) == (expected_start, expected_end, count)


@pytest.mark.parametrize('blocker', ['attendance', 'timesheet', 'publication', 'payroll'])
def test_backward_blocks_consumed_or_published_dates_without_partial_write(r1b_db, blocker):
    payload = _setup(); _enable_http_actor()
    cycle = [{'template_id': payload['template_id'], 'crew_ids': payload['crew_ids']}]
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-08-01' WHERE id=91600")
    _reference(cycle)
    before = _rows()
    with presensi._db_connect() as conn:
        if blocker == 'attendance':
            presensi._ensure_attendance_event_contract_schema(conn)
            conn.execute("INSERT INTO attendance_events(idempotency_key,tenant_id,employee_id,employee_user_id,event_type,event_source,work_date,raw_payload_json,created_at) VALUES ('back-test',91000,91300,91400,'CHECK_IN','test','2026-09-10','{}',CURRENT_TIMESTAMP)")
        elif blocker == 'timesheet':
            presensi._ensure_timesheet_schema(conn)
            conn.execute("INSERT INTO timesheets(timesheet_key,timesheet_version,contract_version,tenant_id,employee_id,employee_user_id,site_id,period_start,period_end,attendance_calculation_version,summary_json,source_calculation_ids_json,created_at) VALUES ('back-test',1,'v1',91000,91300,91400,91200,'2026-09-01','2026-09-15','v1','{}','[]',CURRENT_TIMESTAMP)")
        elif blocker == 'publication':
            presensi._ensure_shift_workmode_payroll_schema(conn)
            conn.execute("INSERT INTO roster_publications(publication_key,tenant_id,site_id,date_from,date_to,status,source_checksum,summary_json,published_at,created_at) VALUES ('back-test',91000,91200,'2026-09-01','2026-09-15','PUBLISHED','x','{}',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
        else:
            conn.execute('CREATE TABLE IF NOT EXISTS payroll (id INTEGER PRIMARY KEY, employee_id INTEGER, employee_email TEXT, period TEXT, period_start TEXT, period_end TEXT, created_at TEXT)')
            conn.execute("INSERT INTO payroll(employee_id,employee_email,period,period_start,period_end,created_at) VALUES (91300,'test@example.invalid','2026-09','2026-08-16','2026-09-15',CURRENT_TIMESTAMP)")
    with _flask_app().test_client() as client:
        _login(client)
        result = _submit(client, cycle)
        assert 'rotation_view=backward' in result.location
        assert any(word in client.get(result.location).get_data(as_text=True) for word in ('Attendance','Timesheet','Payroll','dipublikasikan'))
    assert _rows() == before


def test_backward_rolls_back_rosters_and_audit_on_write_failure(r1b_db, monkeypatch):
    from services.roster_backward import generate
    payload = _setup()
    cycle = [{'template_id': payload['template_id'], 'crew_ids': payload['crew_ids']}]
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-08-01' WHERE id=91600")
    _reference(cycle); before = _rows()
    original = presensi._insert_shift_rotation_roster_with_conn
    calls = []
    def fail_second(conn, row, actor):
        calls.append(1)
        if len(calls) == 2:
            raise ValueError('injected failure')
        return original(conn, row, actor)
    monkeypatch.setattr(presensi, '_insert_shift_rotation_roster_with_conn', fail_second)
    with pytest.raises(ValueError, match='injected failure'):
        generate(presensi, _actor_a(), dict(presensi._get_site_by_id(91200)), '2026-10', cycle)
    assert _rows() == before
    with presensi._db_connect() as conn:
        assert conn.execute("SELECT COUNT(*) FROM audit_logs WHERE entity_type='roster_backward'").fetchone()[0] == 0


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_backward_bulk_cancel_keeps_generate_button_usable(r1b_db):
    payload = _bulk_payload(); _enable_http_actor()
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-08-01' WHERE id IN (91600,91601)")
    _reference(payload['cycles'])
    presensi._create_user(name='Backward Bulk HR', email='backward.bulk@test.local', role='hr_superadmin',
                          password='secret123', tenant_id=91000, tier='enterprise')
    server = _ServerThread(_flask_app(), _free_port()); server.start()
    base = f'http://127.0.0.1:{server.server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={'width':1440, 'height':950})
            _login_browser_context(context, base, 'backward.bulk@test.local')
            page = context.new_page()
            page.goto('/dashboard/admin/rosters/add?roster_tab=rotation&rotation_view=backward&site_id=91200&month=2026-10', wait_until='networkidle')
            button = page.get_by_role('button', name='Generate Semua Siklus')
            page.once('dialog', lambda dialog: dialog.dismiss())
            button.click()
            assert button.is_enabled()
            page.once('dialog', lambda dialog: dialog.accept())
            button.click()
            page.wait_for_url('**month=2026-09*', wait_until='networkidle')
            with presensi._db_connect() as conn:
                assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE roster_date BETWEEN '2026-08-16' AND '2026-09-15'").fetchone()[0] == 62
            browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_backward_browser_navigation_and_generate(r1b_db):
    payload = _setup(); _enable_http_actor()
    with presensi._db_connect() as conn:
        conn.execute("UPDATE assignments SET start_date='2026-08-01' WHERE id=91600")
    _reference([payload])
    presensi._create_user(name='Backward HR', email='backward@test.local', role='hr_superadmin',
                          password='secret123', tenant_id=91000, tier='enterprise')
    server = _ServerThread(_flask_app(), _free_port()); server.start()
    base = f'http://127.0.0.1:{server.server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={'width':390, 'height':844})
            _login_browser_context(context, base, 'backward@test.local')
            page = context.new_page(); page.on('dialog', lambda dialog: dialog.accept())
            page.goto('/dashboard/admin/rosters?site_id=91200&month=2026-10', wait_until='networkidle')
            assert page.locator('[data-roster-backward-link]').is_visible()
            assert page.locator('[data-roster-continue-link]').is_visible()
            page.locator('[data-roster-backward-link]').click()
            page.wait_for_url('**rotation_view=backward*', wait_until='networkidle')
            assert page.get_by_role('heading', name='Roster Mundur').is_visible()
            assert '16-08-2026' in page.locator('.roster-continuation-period').inner_text()
            page.get_by_role('button', name='Generate Roster', exact=True).click()
            page.wait_for_url('**month=2026-09*', wait_until='networkidle')
            page.reload(wait_until='networkidle')
            with presensi._db_connect() as conn:
                assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE roster_date BETWEEN '2026-08-16' AND '2026-09-15'").fetchone()[0] == 31
            browser.close()
    finally:
        server.stop()
