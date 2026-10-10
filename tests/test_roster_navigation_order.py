"""Global roster navigation and durable display ordering on disposable SQLite."""
import pytest

from tests.test_roster_group_setup import (
    presensi, r1b_db, _apply_schema, _enable_http_actor, _app,
    _free_port, _ServerThread, sync_playwright, _launch_chromium,
    _login_browser_context,
)
from tests.test_shift_rotation_routes_rcr3a import _login
from tests.roster_browser_transport import buffer_roster_documents


def test_global_pages_render_separate_responsibilities_and_scope(r1b_db):
    _apply_schema()
    _enable_http_actor()
    app = _app()
    assert presensi._permission_for_admin_endpoint('admin.rosters_add') == 'manage_schedule'
    assert presensi._admin_endpoint_menu_key('admin.rosters_add') == 'rosters'
    assert presensi._permission_for_admin_endpoint('admin.rosters_table') == 'manage_schedule'
    assert presensi._admin_endpoint_menu_key('admin.rosters_table') == 'rosters'
    with app.test_client() as client:
        assert client.get('/dashboard/admin/rosters/add').status_code == 302
        _login(client)
        invalid_create = client.post('/dashboard/admin/rosters/save', data={
            'csrf_token': 'csrf-rcr3a', 'month': '2026-09', 'site_filter_id': '91200',
        })
        assert invalid_create.status_code == 302
        assert '/rosters/add?' in invalid_create.location
        for method in ('daily', 'rotation'):
            matrix = client.get(f'/dashboard/admin/rosters?site_id=91200&roster_tab={method}&period_start=2026-09-16')
            assert matrix.status_code == 200
            html = matrix.get_data(as_text=True)
            assert 'class="roster-matrix-table"' in html
            assert 'class="card roster-list-panel"' not in html
            assert 'data-roster-method-switch="daily"' not in html
            assert 'data-roster-group-setup' not in html
            assert html.index('aria-label="Filter Project Roster"') < html.index('aria-label="Navigasi Roster"')
            assert html.index('>Matriks Roster</a>') < html.index('>Tabel Roster</a>') < html.index('>Add Roster</a>')
            assert 'aria-current="page"' in html
            table = client.get(f'/dashboard/admin/rosters/table?site_id=91200&roster_tab={method}&month=2026-09')
            assert table.status_code == 200
            table_html = table.get_data(as_text=True)
            assert 'class="roster-matrix-table"' not in table_html
            assert html.count('>Tabel Roster</a>') == 1
            assert table_html.index('aria-label="Filter Project Roster"') < table_html.index('aria-label="Navigasi Roster"')
            assert 'aria-current="page"' in table_html
            add = client.get(f'/dashboard/admin/rosters/add?site_id=91200&roster_tab={method}&period_start=2026-12-01')
            assert add.status_code == 200
            html = add.get_data(as_text=True)
            assert 'class="roster-matrix-table"' not in html
            assert 'class="card roster-list-panel"' not in html
            assert 'id="roster-period-month"' not in html
            assert 'name="period_start"' not in html
            assert 'data-roster-method-switch="daily"' in html
            assert 'data-roster-method-switch="rotation"' in html
            assert html.index('aria-label="Filter Project Roster"') < html.index('aria-label="Navigasi Roster"')
            assert '<option value="92200"' not in html
            if method == 'daily':
                assert 'id="roster-date" type="date" name="roster_date" required' in html
            else:
                assert 'id="setup-start" required' in html
        legacy = client.get('/dashboard/admin/rosters?roster_tab=rotation&rotation_view=crews&site_id=91200')
        assert legacy.status_code == 302 and '/rosters/add?' in legacy.location
        conn = presensi._db_connect()
        conn.execute("UPDATE users SET role='client_admin', tier='enterprise' WHERE id=91401")
        conn.commit(); conn.close()
        _login(client, user_id=91401, role='client_admin')
        client_matrix = client.get('/dashboard/admin/rosters?roster_tab=rotation&site_id=91200')
        assert client_matrix.status_code == 200
        assert 'Daftar Roster Group' not in client_matrix.get_data(as_text=True)
        client_table = client.get('/dashboard/admin/rosters/table?roster_tab=rotation&site_id=91200')
        assert client_table.status_code == 200
        assert 'Daftar Roster Group' in client_table.get_data(as_text=True)
        assert 'class="card roster-list-panel"' not in client_table.get_data(as_text=True)
        client_add = client.get('/dashboard/admin/rosters/add?roster_tab=rotation&site_id=91200')
        assert client_add.status_code == 200
        assert 'id="groupRosterListTitle"' not in client_add.get_data(as_text=True)
        assert 'data-roster-group-setup' in client_add.get_data(as_text=True)
        _enable_http_actor(user_id=92400, tenant_id=92000)
        _login(client, user_id=92400, tenant_id=92000)
        html = client.get('/dashboard/admin/rosters/add?site_id=91200').get_data(as_text=True)
        assert '<option value="91200"' not in html
        assert 'class="roster-daily-form-fieldset" disabled' in html
        _login(client, user_id=91401, role='employee')
        assert client.get('/dashboard/admin/rosters/add').status_code == 302


def _seed_matrix_people():
    conn = presensi._db_connect()
    try:
        for index, name in enumerate(('Zaki', 'Yusuf', 'Wati', 'Tono', 'Sari', 'Rudi', 'Bima')):
            emp, user, assignment = 93000 + index, 94000 + index, 95000 + index
            email = f'order-{index}@test.local'
            conn.execute("""INSERT INTO employees
                (id,tenant_id,client_id,site_id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at)
                VALUES (?,91000,91100,91200,?,?,?,?,'-','L','single',1,CURRENT_TIMESTAMP)""",
                (emp, f'ORDER-{index}', name, email, f'089900{index}'))
            conn.execute("""INSERT INTO users
                (id,email,name,role,password_hash,is_active,tenant_id,client_id,site_id,created_at)
                VALUES (?,?,?,'employee','hash',1,91000,91100,91200,CURRENT_TIMESTAMP)""", (user, email, name))
            conn.execute("""INSERT INTO assignments
                (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at)
                VALUES (?,91000,?,?,91100,91200,'2026-07-01','ACTIVE',CURRENT_TIMESTAMP)""", (assignment, emp, user))
        conn.execute("""INSERT INTO sites(id,tenant_id,client_id,name,timezone,is_active,created_at)
            VALUES(91201,91000,91100,'Second Project','Asia/Jakarta',1,CURRENT_TIMESTAMP)""")
        conn.commit()
    finally:
        conn.close()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_browser_navigation_dates_order_reload_scope_and_five_steps(r1b_db):
    from playwright.sync_api import expect
    _apply_schema()
    _enable_http_actor()
    _seed_matrix_people()
    presensi._create_user(name='Order HR', email='order.hr@test.local', role='hr_superadmin',
                         password='secret123', tenant_id=91000, tier='enterprise')
    server = _ServerThread(_app(), _free_port())
    server.start()
    base = f'http://127.0.0.1:{server.server.server_port}'
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={'width': 1440, 'height': 1000})
            buffer_roster_documents(context)
            _login_browser_context(context, base, 'order.hr@test.local')
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            failed_requests = []
            page.on('requestfailed', lambda request: failed_requests.append((request.url, request.failure)))
            page.goto('/dashboard/admin/rosters?site_id=91200&period_start=2026-09-16', wait_until='networkidle')
            keys = lambda: page.locator('[data-matrix-row]').evaluate_all('(rows) => rows.map(row => row.dataset.employeeKey)')
            def assert_order(expected):
                try:
                    expect(page.locator('[data-matrix-row]')).to_have_count(len(expected))
                except AssertionError:
                    (r1b_db.parent / 'order-failure.html').write_text(page.content(), encoding='utf-8')
                    page.screenshot(path=str(r1b_db.parent / 'order-failure.png'), full_page=True)
                    response = context.request.get(page.url)
                    (r1b_db.parent / 'order-failure-response.html').write_text(response.text(), encoding='utf-8')
                    print('ORDER FAILURE', page.url, errors, failed_requests, response.status, response.text().count('class="matrix-row"'))
                    raise
                assert keys() == expected
            initial = keys()
            assert len(initial) == 8
            assert 'Ctrl + klik: turun 5 baris' in page.locator('[data-matrix-row-move="down"]').first.get_attribute('title')
            page.locator('[data-matrix-row-move="down"]').first.click(modifiers=['Control'])
            expected = initial[1:6] + [initial[0]] + initial[6:]
            assert_order(expected)
            assert page.evaluate('window.getSelection().toString()') == ''
            page.reload(wait_until='networkidle')
            assert_order(expected)
            page.locator('[data-matrix-row-move="up"]').nth(5).click(modifiers=['Control'])
            assert_order(initial)
            page.locator('[data-matrix-row-move="up"]').nth(1).click(modifiers=['Shift'])
            expected = [initial[1], initial[0]] + initial[2:]
            assert_order(expected)
            page.locator('[data-matrix-row-move="down"]').nth(6).click(modifiers=['Control'])
            assert keys() == expected[:6] + [expected[7], expected[6]]
            page.locator('[data-matrix-row-move="up"]').last.click()
            assert_order(expected)
            page.locator('#roster-period-month').fill('2026-10')
            page.locator('#roster-period-month').press('Tab')
            page.wait_for_url('**month=2026-10*', wait_until='networkidle')
            assert_order(expected)
            page.get_by_role('link', name='Add Roster', exact=True).click()
            page.wait_for_load_state('networkidle')
            assert 'period_start' not in page.url
            assert page.locator('.roster-period-matrix-panel, .roster-list-panel').count() == 0
            page.locator('#roster-date').fill('2026-08-05')
            page.locator('#roster-date').press('Tab')
            expect(page.locator('#roster-assignment')).to_be_enabled()
            assert page.locator('[data-daily-roster-authoring] [name="month"]').input_value() == '2026-08'
            assert page.locator('#roster-date').evaluate('el => el.checkValidity()')
            page.locator('[data-roster-method-switch="rotation"]').click()
            page.wait_for_load_state('networkidle')
            page.locator('#setup-start').fill('2026-08-05')
            assert page.locator('#setup-start').evaluate('el => el.checkValidity()')
            assert page.locator('[data-member][data-employee-id="91300"]').count() == 1
            for width in (1440, 390):
                page.set_viewport_size({'width': width, 'height': 950})
                for theme in ('dark', 'light'):
                    page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
                    scope = page.locator('[aria-label="Filter Project Roster"]').bounding_box()
                    nav = page.locator('[aria-label="Navigasi Roster"]').bounding_box()
                    assert scope['y'] + scope['height'] <= nav['y']
                    assert page.evaluate('document.body.scrollWidth <= document.documentElement.clientWidth + 2')
                    page.screenshot(path=str(r1b_db.parent / f'add-roster-{width}-{theme}.png'), full_page=True)
            page.get_by_role('link', name='Matriks Roster', exact=True).click()
            page.wait_for_load_state('networkidle')
            assert_order(expected)
            page.locator('#roster-daily-project-filter').select_option('91201')
            page.wait_for_url('**site_id=91201*', wait_until='networkidle')
            expect(page.locator('[data-matrix-row]')).to_have_count(0)
            assert not keys()
            page.locator('#roster-daily-project-filter').select_option('91200')
            page.wait_for_url('**site_id=91200*', wait_until='networkidle')
            expect(page.locator('[data-matrix-row]')).to_have_count(8)
            assert_order(expected)
            page.screenshot(path=str(r1b_db.parent / 'matrix-mobile-before-sort.png'), full_page=True)
            page.get_by_role('button', name='Urutkan employee sesuai abjad A–Z', exact=True).click()
            names = page.locator('[data-matrix-row] .matrix-emp-name').all_text_contents()
            assert names == sorted(names)
            ordered = keys()
            page.reload(wait_until='networkidle')
            assert_order(ordered)
            page.locator('[data-matrix-row-move="down"]').first.click()
            manual = [ordered[1], ordered[0]] + ordered[2:]
            assert_order(manual)
            page.reload(wait_until='networkidle')
            assert_order(manual)
            # Temporarily absent employees keep their saved slot across periods.
            conn = presensi._db_connect()
            conn.execute("UPDATE assignments SET end_date='2026-09-30' WHERE employee_user_id=94000")
            conn.commit(); conn.close()
            page.reload(wait_until='networkidle')
            assert 'emp_93000' not in keys()
            page.locator('[data-matrix-row-move="down"]').first.click()
            saved = page.locator('[data-roster-matrix-reorderable]').evaluate("el => JSON.parse(localStorage.getItem(el.dataset.orderStorageKey))")
            assert 'emp_93000' in saved
            page.goto('/dashboard/admin/rosters?site_id=91200&period_start=2026-09-01', wait_until='networkidle')
            assert_order(saved)
            assert page.locator('[data-matrix-row-number]').all_text_contents() == list(map(str, range(1, 9)))
            for width in (1440, 390):
                page.set_viewport_size({'width': width, 'height': 950})
                for theme in ('dark', 'light'):
                    page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
                    scope = page.locator('[aria-label="Filter Project Roster"]').bounding_box()
                    nav = page.locator('[aria-label="Navigasi Roster"]').bounding_box()
                    assert scope['y'] + scope['height'] <= nav['y']
                    assert page.evaluate('document.body.scrollWidth <= document.documentElement.clientWidth + 2')
                    page.screenshot(path=str(r1b_db.parent / f'matrix-roster-{width}-{theme}.png'), full_page=True)
            # Corrupt browser preference falls back safely without script errors.
            page.locator('[data-roster-matrix-reorderable]').evaluate("el => localStorage.setItem(el.dataset.orderStorageKey, '{broken')")
            page.reload(wait_until='networkidle')
            page.wait_for_selector('.roster-period-matrix-panel', state='visible')
            assert_order(initial)
            assert not errors
            conn = presensi._db_connect()
            assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 0
            conn.close()
            browser.close()
    finally:
        server.stop()
