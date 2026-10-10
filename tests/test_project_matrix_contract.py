"""Roster/Attendance linkage with disposable SQLite and real browser handlers."""
from datetime import datetime
from pathlib import Path

import pytest
from flask import template_rendered

import app as presensi
from services.roster_matrix_service import build_roster_matrix
from services.assignment_identity_migration import AssignmentIdentityMigration
from tests.test_shift_employee_canonical_r1b import r1b_db, _actor, _payload
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login, _app
from tests.test_roster_navigation_order import _seed_matrix_people
from tests.roster_browser_transport import buffer_roster_documents
from tests.test_outsource_enterprise_playwright_smoke import (
    sync_playwright, _ServerThread, _free_port, _launch_chromium, _login_browser_context,
)


def _snapshot():
    conn = presensi._db_connect()
    try:
        return {table: [tuple(row) for row in conn.execute(f'SELECT * FROM {table} ORDER BY id')]
                for table in ('assignments', 'employee_rosters', 'attendance', 'attendance_events',
                              'attendance_calculations', 'timesheets', 'timesheet_entries', 'payroll')}
    finally:
        conn.close()


@pytest.mark.parametrize('scheme,month', [
    ('MONTH_END', '2026-10'), ('MID_MONTH', '2026-10'), ('MID_MONTH', '2026-01'),
    ('MONTH_END', '2028-02'), ('MID_MONTH', '2028-03'),
])
def test_period_cohort_identity_and_read_only_parity(r1b_db, scheme, month):
    _enable_http_actor()
    _seed_matrix_people()
    conn = presensi._db_connect()
    AssignmentIdentityMigration(conn).apply()
    conn.execute('UPDATE sites SET payroll_cutoff_scheme=? WHERE id=91200', (scheme,))
    conn.execute("UPDATE assignments SET end_date='2026-09-30' WHERE employee_id=93000")
    # Canonical no-account Employee is included; current legacy Site is not authority.
    conn.execute("INSERT INTO assignments(id,tenant_id,employee_id,client_id,site_id,start_date,end_date,status,job_title,created_at) VALUES(91601,91000,91301,91100,91200,'2025-01-01','2028-12-31','ACTIVE','Chief',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO assignments(id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES(91602,91000,91302,91402,91100,91201,'2025-01-01','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    application = _app()
    before = _snapshot()
    contexts = []
    def capture(sender, template, context, **kwargs):
        contexts.append(context)
    template_rendered.connect(capture, application)
    try:
        with application.test_client() as client:
            _login(client)
            assert client.get(f'/dashboard/admin/rosters?site_id=91200&month={month}').status_code == 200
            roster = contexts[-1]['all_roster_matrix']
            response = client.get(f'/dashboard/admin/attendance?site_id=91200&view=matrix&month={month}')
            assert response.status_code == 200
            attendance = contexts[-1]['matrix_data']
            assert [d['date'] for d in roster['days']] == [d['date'] for d in attendance['days']]
            assert [r['key'] for r in roster['rows']] == [r['key'] for r in attendance['rows'] if r['cohort_source'] == 'assignment_roster']
            assert 'emp_91301' in [r['key'] for r in attendance['rows']]
            assert 'emp_91302' not in [r['key'] for r in attendance['rows']]
            html = response.get_data(as_text=True)
            assert f'site_id=91200&amp;month={month}' in html
            assert 'roster-matrix-order:v1:91000:91400:91200' in html
            assert attendance['fact_source'] == 'attendance_compatibility_projection'
            assert attendance['scheme_label'] == contexts[-2]['matrix_scheme_label']
            assert client.get('/dashboard/admin/attendance?site_id=91200&view=matrix&month=2026-13').status_code == 400
            assert client.get('/dashboard/admin/attendance?site_id=92200&view=matrix&month=2026-10').status_code == 200
            assert contexts[-1]['matrix_data'] is None
    finally:
        template_rendered.disconnect(capture, application)
    assert _snapshot() == before


def test_plan_off_cancelled_fact_leave_priority_and_tenant_isolation(r1b_db, monkeypatch):
    monkeypatch.setattr(presensi, '_attendance_local_now', lambda tz: datetime(2026, 10, 31, 12))
    ids = [presensi._upsert_employee_roster(_payload(date=f'2026-10-{day:02d}', site_id=91200, client_id=91100), _actor()) for day in (1, 2, 3, 4)]
    conn = presensi._db_connect()
    conn.execute("UPDATE employee_rosters SET status='off' WHERE id IN (?,?)", (ids[0], ids[3]))
    conn.execute("UPDATE employee_rosters SET status='cancelled' WHERE id=?", (ids[1],))
    conn.execute("UPDATE employee_rosters SET locked_at='2026-10-01 00:00:00' WHERE id=?", (ids[2],))
    conn.execute("INSERT INTO attendance(tenant_id,site_id,employee_email,date,time,action,late_flag,method,created_at) VALUES(91000,91200,'r1b.alice@test.local','2026-10-01','08:00','in',0,'gps',CURRENT_TIMESTAMP)")
    # Same email/Site id on a malformed foreign-tenant record must not affect results.
    conn.execute("INSERT INTO attendance(tenant_id,site_id,employee_email,date,time,action,late_flag,method,created_at) VALUES(92000,91200,'r1b.alice@test.local','2026-10-03','08:00','in',0,'gps',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO assignments(id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES(92601,92000,92300,92400,92100,91200,'2026-01-01','ACTIVE',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO leave_requests(employee_id,employee_email,leave_type,date_from,date_to,status,reason,created_at) VALUES(92300,'r1b.alice@test.local','sick','2026-10-03','2026-10-03','approved','Foreign tenant',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO leave_requests(employee_id,employee_email,leave_type,date_from,date_to,status,reason,created_at) VALUES(91300,'old-email@test.local','sick','2026-10-04','2026-10-04','approved','Sakit',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    before = _snapshot()
    result = presensi._build_attendance_matrix(91200, '2026-10')
    assert not any(r['employee_id'] == 92300 for r in result['rows'])
    row = next(r for r in result['rows'] if r['employee_id'] == 91300)
    cells = {c['date']: c for c in row['cells']}
    assert cells['2026-10-01']['code'] == 'H' and cells['2026-10-01']['planned_code'] == 'OFF'
    assert cells['2026-10-02']['title'] == 'Belum ada roster'
    assert cells['2026-10-02']['roster_id'] is None
    assert cells['2026-10-03']['code'] == 'A' and 'Final' in cells['2026-10-03']['title']
    assert cells['2026-10-04']['code'] == 'S' and cells['2026-10-04']['planned_code'] == 'OFF'
    assert cells['2026-10-05']['title'] == 'Belum ada roster'
    site = dict(presensi._get_site_by_id(91200))
    assignments, rosters = presensi._project_matrix_inputs(site, '2026-10-01', '2026-10-31')
    plan = build_roster_matrix(rosters, assignments, month_key='2026-10')
    assert result['planned_off'] == plan['grand_total_off'] == 2
    assert result['planned_hk'] == plan['grand_total_hk'] == 1
    assert cells['2026-10-03']['planned_code'] == plan['rows'][0]['cells']['2026-10-03']['shift_code']
    assert row['count_h'] == 1 and row['count_a'] == 1 and row['count_leave'] == 1
    assert _snapshot() == before


def test_site_timezone_is_used_for_default_month_today_and_future(r1b_db, monkeypatch):
    seen = []
    def local_now(tz):
        seen.append(tz)
        return datetime(2026, 10, 1, 0, 10)
    monkeypatch.setattr(presensi, '_attendance_local_now', local_now)
    monkeypatch.setattr(presensi, '_today_key', lambda: '2026-09-30')
    conn = presensi._db_connect()
    conn.execute("UPDATE sites SET timezone='Asia/Jayapura' WHERE id=91200")
    conn.commit(); conn.close()
    presensi._upsert_employee_roster(_payload(date='2026-10-02', site_id=91200, client_id=91100), _actor())
    result = presensi._build_attendance_matrix(91200)
    assert result['period_key'] == '2026-10'
    assert result['days'][0]['is_today']
    cell = next(c for c in result['rows'][0]['cells'] if c['date'] == '2026-10-02')
    assert cell['code'] == '·' and cell['title'].startswith('Belum Berjalan')
    assert seen and set(seen) == {'Asia/Jayapura'}


def test_employee_row_identity_survives_account_linking():
    assignments = [{'employee_id': 10, 'employee_name': 'Alice'}]
    before = build_roster_matrix([], assignments, month_key='2026-10')['rows'][0]['key']
    assignments[0]['employee_user_id'] = 20
    after = build_roster_matrix([], assignments, month_key='2026-10')['rows'][0]['key']
    assert before == after == 'emp_10'
    legacy_roster = [{'employee_user_id': 20, 'roster_date': '2026-10-01', 'shift_code': 'P'}]
    merged = build_roster_matrix(legacy_roster, assignments, month_key='2026-10')['rows']
    assert len(merged) == 1 and merged[0]['key'] == 'emp_10'
    assert merged[0]['total_hk'] == 1


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_ambiguous_legacy_account_order_does_not_choose_an_employee():
    # A historical account shared by two Employee IDs cannot migrate by guessing.
    rows = ''.join(f'''<tr data-matrix-row data-employee-key="emp_{employee}"
        data-order-legacy-key="user_{account}"><td data-matrix-row-number>{employee}</td>
        <td class="matrix-emp-name">Employee {employee}</td><td>
        <button data-matrix-row-move="up">Up</button>
        <button data-matrix-row-move="down">Down</button></td></tr>'''
        for employee, account in ((1, 50), (2, 50), (3, 60)))
    html = f'<div data-matrix-reorderable data-order-storage-key="roster-matrix-order:v1:test"><table><tbody>{rows}</tbody></table></div>'
    with sync_playwright() as pw:
        browser = _launch_chromium(pw)
        page = browser.new_page()
        page.route('http://matrix.test/', lambda route: route.fulfill(body=html, content_type='text/html'))
        page.goto('http://matrix.test/')
        page.evaluate('localStorage.setItem("roster-matrix-order:v1:test", JSON.stringify(["user_50", "user_60"]))')
        page.add_script_tag(content=(Path(__file__).resolve().parents[1] / 'static/js/roster_matrix_order.js').read_text(encoding='utf-8'))
        assert page.locator('[data-matrix-row]').evaluate_all('rows => rows.map(row => row.dataset.employeeKey)') == ['emp_3', 'emp_1', 'emp_2']
        page.locator('[data-matrix-row-move="down"]').first.click()
        assert page.evaluate('JSON.parse(localStorage.getItem("roster-matrix-order:v1:test"))') == ['user_50', 'emp_1', 'emp_3', 'emp_2']
        browser.close()


def test_legacy_roster_reuses_proven_assignment_identity_after_login_email_change(r1b_db):
    roster_id = presensi._upsert_employee_roster(
        _payload(date='2026-10-01', site_id=91200, client_id=91100), _actor())
    conn = presensi._db_connect()
    conn.execute("UPDATE employee_rosters SET employee_id=NULL,status='off' WHERE id=?", (roster_id,))
    conn.execute("UPDATE users SET email='new-login@test.local' WHERE id=91400")
    conn.commit(); conn.close()
    result = presensi._build_attendance_matrix(91200, '2026-10')
    row = next(r for r in result['rows'] if r['employee_id'] == 91300)
    cell = next(c for c in row['cells'] if c['date'] == '2026-10-01')
    assert row['key'] == 'emp_91300' and cell['code'] == 'OFF'
    assert cell['roster_id'] == roster_id


def test_historical_attendance_survives_transfer_and_assignment_end(r1b_db):
    _seed_matrix_people()
    conn = presensi._db_connect()
    conn.execute("UPDATE assignments SET end_date='2026-09-30' WHERE employee_id=91300")
    conn.execute('UPDATE employees SET site_id=91201 WHERE id=91300')
    conn.execute("INSERT INTO attendance(tenant_id,site_id,employee_email,date,time,action,late_flag,method,created_at) VALUES(91000,91200,'r1b.alice@test.local','2026-10-01','08:00','in',0,'gps',CURRENT_TIMESTAMP)")
    # A legacy row can derive tenant from its explicit canonical Site.
    conn.execute("INSERT INTO attendance(site_id,employee_email,date,time,action,late_flag,method,created_at) VALUES(91200,'r1b.alice@test.local','2026-10-02','08:00','in',1,'gps',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    _app()
    before = _snapshot()
    result = presensi._build_attendance_matrix(91200, '2026-10')
    row = next(r for r in result['rows'] if r['employee_id'] == 91300)
    assert row['cohort_source'] == 'attendance_evidence'
    cells = {c['date']: c for c in row['cells']}
    assert cells['2026-10-01']['code'] == 'H' and cells['2026-10-01']['roster_id'] is None
    assert cells['2026-10-02']['code'] == 'T'
    assert result['evidence_employee_count'] == 1
    assert _snapshot() == before


def test_peer_link_obeys_existing_permission_and_menu_guards(monkeypatch):
    user = _actor()
    user.role = 'manager_operational'
    monkeypatch.setattr(presensi, '_has_role_permission', lambda role, key: False)
    assert not presensi._matrix_peer_available(user, 'admin.rosters')
    monkeypatch.setattr(presensi, '_has_role_permission', lambda role, key: True)
    menu = presensi._admin_endpoint_menu_key('admin.rosters')
    monkeypatch.setattr(presensi, '_dashboard_menu_visibility_for_user', lambda user: {menu: False})
    assert not presensi._matrix_peer_available(user, 'admin.rosters')
    monkeypatch.setattr(presensi, '_dashboard_menu_visibility_for_user', lambda user: {menu: True})
    assert presensi._matrix_peer_available(user, 'admin.rosters')


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_browser_shared_order_pan_navigation_storage_and_mobile(r1b_db):
    from playwright.sync_api import expect
    _enable_http_actor()
    _seed_matrix_people()
    presensi._upsert_employee_roster(_payload(date='2026-10-01', site_id=91200, client_id=91100), _actor())
    presensi._create_user(name='Matrix HR', email='matrix.hr@test.local', role='hr_superadmin',
                         password='secret123', tenant_id=91000, tier='enterprise')
    application = _app()
    before = _snapshot()
    server = _ServerThread(application, _free_port())
    server.start()
    base = f'http://127.0.0.1:{server.server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={'width': 1440, 'height': 1000})
            buffer_roster_documents(context)
            context.route('**/dashboard/admin/attendance**', lambda route: route.fulfill(response=route.fetch(max_redirects=0)) if route.request.resource_type == 'document' else route.continue_())
            _login_browser_context(context, base, 'matrix.hr@test.local')
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto('/dashboard/admin/rosters?site_id=91200&month=2026-10', wait_until='networkidle')
            keys = lambda p: p.locator('[data-matrix-row]').evaluate_all('rows => rows.filter(r => !r.dataset.cohortSource || r.dataset.cohortSource === "assignment_roster").map(r => r.dataset.employeeKey)')
            initial = keys(page)
            roster_container = page.locator('[data-matrix-pan]')
            roster_container.scroll_into_view_if_needed()
            roster_container.evaluate('el => el.scrollLeft = 0')
            roster_box = roster_container.bounding_box()
            rx, ry = roster_box['x'] + min(roster_box['width'] - 30, 450), roster_box['y'] + 15
            page.mouse.move(rx, ry); page.mouse.down(); page.mouse.move(rx - 140, ry, steps=10); page.mouse.up()
            assert roster_container.evaluate('el => el.scrollLeft') > 100
            assert not page.locator('body').evaluate('el => el.classList.contains("is-table-dragging")')
            roster_container.evaluate('el => el.scrollLeft = 0')
            # Upgrade existing v1 account-based preferences without losing operator order.
            legacy = page.locator('[data-matrix-row]').evaluate_all('rows => rows.map(r => r.dataset.orderLegacyKey).reverse()')
            page.locator('[data-matrix-reorderable]').evaluate('(el, keys) => localStorage.setItem(el.dataset.orderStorageKey, JSON.stringify(keys))', legacy)
            page.reload(wait_until='networkidle')
            assert keys(page) == list(reversed(initial))
            assert 'Ctrl + klik: turun 5 baris' in page.locator('[data-matrix-row-move="down"]').first.get_attribute('title')
            page.locator('[data-matrix-row-move="down"]').first.click(modifiers=['Control'])
            ordered = keys(page)
            reversed_initial = list(reversed(initial))
            assert ordered == reversed_initial[1:6] + [reversed_initial[0]] + reversed_initial[6:]
            assert page.evaluate('window.getSelection().toString()') == ''
            peer = page.locator('[data-matrix-peer]')
            peer.click(); page.wait_for_load_state('networkidle')
            assert 'view=matrix' in page.url and 'month=2026-10' in page.url
            assert keys(page) == ordered
            assert page.locator('[data-roster-id]').count() == 1
            page.reload(wait_until='networkidle')
            assert keys(page) == ordered
            # Cross-tab updates use the same preference and retain absent/legacy employees.
            roster_page = context.new_page()
            roster_page.goto('/dashboard/admin/rosters?site_id=91200&month=2026-10', wait_until='networkidle')
            roster_page.locator('[data-matrix-sort-name]').click()
            alphabetical = keys(roster_page)
            page.bring_to_front()
            try:
                page.wait_for_function('(keys) => JSON.stringify([...document.querySelectorAll("[data-cohort-source=assignment_roster]")].map(r => r.dataset.employeeKey)) === JSON.stringify(keys)', arg=alphabetical, timeout=10000)
            except Exception:
                print('MATRIX ORDER DIAGNOSTIC', alphabetical, keys(page), errors,
                      page.locator('[data-matrix-reorderable]').evaluate('el => [el.dataset.orderStorageKey, localStorage.getItem(el.dataset.orderStorageKey)]'),
                      roster_page.locator('[data-matrix-reorderable]').evaluate('el => [el.dataset.orderStorageKey, localStorage.getItem(el.dataset.orderStorageKey)]'))
                raise
            assert keys(page) == alphabetical
            # Duplicate initialization must not move a row twice.
            page.add_script_tag(url=base + '/static/js/roster_matrix_order.js')
            first = page.locator('[data-matrix-row]').first.get_attribute('data-employee-key')
            page.locator('[data-matrix-row-move="down"]').first.click()
            assert page.locator('[data-matrix-row]').nth(1).get_attribute('data-employee-key') == first
            container = page.locator('[data-matrix-pan]')
            container.scroll_into_view_if_needed()
            container.evaluate('el => el.scrollLeft = 0')
            box = container.bounding_box()
            x, y = box['x'] + min(box['width'] - 30, 450), box['y'] + 15
            page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x - 140, y, steps=10); page.mouse.up()
            assert container.evaluate('el => el.scrollLeft') > 100
            assert not page.locator('body').evaluate('el => el.classList.contains("is-table-dragging")')
            pan_position = container.evaluate('el => el.scrollLeft')
            page.keyboard.down('Shift')
            page.mouse.move(x, y); page.mouse.down(); page.mouse.move(x - 100, y, steps=5); page.mouse.up()
            page.keyboard.up('Shift')
            assert container.evaluate('el => el.scrollLeft') == pan_position
            for width in (1440, 390):
                page.set_viewport_size({'width': width, 'height': 1000})
                for theme in ('dark', 'light'):
                    page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
                    assert page.evaluate('document.body.scrollWidth <= document.documentElement.clientWidth + 2')
                    assert page.locator('.attendance-matrix-toolbar__right .btn').evaluate_all('buttons => buttons.every(button => { const box = button.getBoundingClientRect(); const parent = button.closest(".attendance-matrix-toolbar").getBoundingClientRect(); return box.left >= parent.left && box.right <= parent.right && box.right <= innerWidth; })')
                    container.evaluate('el => el.scrollLeft = 0')
                    page.locator('[data-matrix-sort-name]').click()
                    expect(page.locator('[data-matrix-row-move="down"]').first).to_be_visible()
                    container.scroll_into_view_if_needed()
                    page.screenshot(path=str(r1b_db.parent / f'attendance-matrix-{width}-{theme}.png'))
            # Storage denied reports a useful state while the matrix stays usable.
            page.evaluate('''() => {
                const original = Storage.prototype.setItem;
                Storage.prototype.setItem = function(key, value) {
                    if (key.startsWith('roster-matrix-order:')) {
                        throw new DOMException('blocked', 'QuotaExceededError');
                    }
                    return original.call(this, key, value);
                };
            }''')
            page.locator('[data-matrix-sort-name]').click()
            expect(page.locator('[data-matrix-order-status]')).to_contain_text('browser tidak dapat menyimpannya')
            assert not errors
            browser.close()
    finally:
        server.stop()
    assert _snapshot() == before
