"""Legacy links exercise real server policy and guarded v2 destinations on disposable DBs."""
import re
import sqlite3
import threading
from datetime import datetime
import pytest
from werkzeug.serving import make_server

import app as presensi
from tests.test_employee_dashboard_v2 import (
    employee_v2_db,
    _seed_employee_v2_data,
    _seed_employee_v2_roster,
    _attach_seed_employee_to_tenant,
    _login_employee,
    _enable_employee_dashboard_v2_for_client,
    _enable_employee_dashboard_v2_security_addons,
)
from tests.test_outsource_enterprise_playwright_smoke import (
    _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)


def _menu(response):
    assert response.status_code == 200
    return response.get_data(as_text=True).split('id="legacyServices"', 1)[1].split('</details>', 1)[0]


def _policy(db, enabled, *, employee=False):
    with sqlite3.connect(db) as conn:
        conn.execute(
            """INSERT INTO attendance_policies (
                scope_type, site_id, employee_id, effective_from,
                guard_tour_enabled, patrol_ops_enabled, created_at, updated_at
            ) VALUES (?, ?, ?, '2026-01-01', ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
            ('EMPLOYEE' if employee else 'SITE', None if employee else 1,
             10 if employee else None, int(enabled), int(enabled)),
        )


def _business_snapshot(db):
    # Compare actual rows, not only counts, to detect updates as well as inserts.
    tables = ('employees', 'assignments', 'employee_rosters', 'attendance',
              'attendance_events', 'leave_requests', 'chat_rooms', 'messages',
              'patrol_tours', 'patrol_scans', 'patrol_operational_events', 'payroll')
    with sqlite3.connect(db) as conn:
        return {table: conn.execute(f'SELECT * FROM "{table}" ORDER BY rowid').fetchall() for table in tables}


@pytest.mark.parametrize('enterprise', [False, True])
def test_legacy_menu_is_additive_and_does_not_assemble_v2_payload(employee_v2_db, monkeypatch, enterprise):
    _seed_employee_v2_data(employee_v2_db)
    if enterprise:
        _enable_employee_dashboard_v2_for_client()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        before = _business_snapshot(employee_v2_db)
        def unexpected_payload(*args, **kwargs):
            pytest.fail('Legacy navigation must not load the full v2 aggregate')
        monkeypatch.setattr(presensi, '_employee_dashboard_v2_payload', unexpected_payload)
        response = client.get('/dashboard/pegawai')
        menu = _menu(response)
        assert 'id="btnCheckin"' in response.get_data(as_text=True)
        assert 'id="btnLeave"' in response.get_data(as_text=True)
        assert ('href="/dashboard/pegawai-enterprise/attendance"' in menu) is enterprise
        assert '/dashboard/pegawai-v2' not in menu and '?v=2' not in menu
        if not enterprise:
            assert 'belum tersedia untuk akun Anda' in menu
            assert 'href=' not in menu
        assert _business_snapshot(employee_v2_db) == before


@pytest.mark.parametrize('addon,site_policy,employee_policy,expected', [
    (False, None, None, False),
    (True, None, None, True),
    (False, True, None, True),
    (True, False, None, False),
    (True, True, False, False),
])
def test_legacy_vertical_links_match_v2_effective_policy(employee_v2_db, addon, site_policy, employee_policy, expected):
    _seed_employee_v2_data(employee_v2_db)
    (_enable_employee_dashboard_v2_security_addons if addon else _enable_employee_dashboard_v2_for_client)()
    if site_policy is not None:
        _policy(employee_v2_db, site_policy)
    if employee_policy is not None:
        _policy(employee_v2_db, employee_policy, employee=True)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        legacy_response = client.get('/dashboard/pegawai')
        legacy_html = legacy_response.get_data(as_text=True)
        menu = _menu(legacy_response)
        capabilities = client.get('/api/employee/dashboard-v2').get_json()['data']['capabilities']
        assert capabilities['guard_tour'] is expected
        assert capabilities['patrol_ops'] is expected
        for suffix in ('guardtur', 'patrol', 'patrol/incident', 'emergency'):
            assert (f'href="/dashboard/pegawai-enterprise/{suffix}"' in menu) is expected
        if not expected:
            assert 'aria-disabled="true"' in menu
            assert client.get('/api/employee/dashboard-v2/partial/guardtur').status_code == 404
            assert 'data-pane="2" aria-label="Patrol / Guard Tour" hidden' in legacy_html
            assert 'data-pane="3" aria-label="Patroli Notes dan Report" hidden' in legacy_html
        else:
            assert 'data-pane="2" aria-label="Patrol / Guard Tour" hidden' not in legacy_html
            assert 'data-pane="3" aria-label="Patroli Notes dan Report" hidden' not in legacy_html
        # Named route links must be registered, render their destination, and never
        # send users back to legacy via an entitlement redirect.
        for url in re.findall(r'href="([^"]+)"', menu):
            destination = client.get(url)
            assert destination.status_code == 200, url


def test_legacy_links_refresh_after_entitlement_revocation(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        assert 'href=' in _menu(client.get('/dashboard/pegawai'))
        presensi._set_global_addons([])
        assert 'href=' not in _menu(client.get('/dashboard/pegawai'))
        assert client.get('/dashboard/pegawai-enterprise').status_code == 302
        with client.session_transaction() as session:
            session.clear()
        assert 'id="legacyServices"' not in client.get('/dashboard/pegawai').get_data(as_text=True)


def test_legacy_menu_does_not_inherit_another_tenants_entitlement(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    own_tenant = _attach_seed_employee_to_tenant(
        employee_v2_db, organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        tenant_name='Own Legacy Tenant',
    )
    foreign_tenant = presensi._provision_tenant_foundation(
        tenant_name='Foreign Enterprise Tenant',
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )['tenant_id']
    presensi._set_owner_console_addons([], own_tenant)
    presensi._set_owner_console_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE], foreign_tenant)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        response = client.get('/dashboard/pegawai')
        assert 'href=' not in _menu(response)
        assert 'Foreign Enterprise Tenant' not in response.get_data(as_text=True)
        assert client.get('/dashboard/pegawai-enterprise').status_code == 302
        presensi._set_owner_console_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE], own_tenant)
        menu = _menu(client.get('/dashboard/pegawai'))
        capabilities = client.get('/api/employee/dashboard-v2').get_json()['data']['capabilities']
        assert 'href="/dashboard/pegawai-enterprise/attendance"' in menu
        assert ('href="/dashboard/pegawai-enterprise/personal/payroll"' in menu) == capabilities['payroll']


def test_legacy_state_adapter_reuses_server_readiness_without_v2_aggregate(employee_v2_db, monkeypatch):
    _seed_employee_v2_data(employee_v2_db)
    tenant_id = _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name='Legacy State Adapter Tenant',
    )
    _seed_employee_v2_roster(employee_v2_db)
    presensi._set_owner_console_addons([presensi.ADDON_PATROL], tenant_id)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        before = _business_snapshot(employee_v2_db)

        def unexpected_payload(*args, **kwargs):
            pytest.fail('Legacy state must not load the full v2 aggregate')

        monkeypatch.setattr(presensi, '_employee_dashboard_v2_payload', unexpected_payload)
        response = client.get('/api/employee/legacy-state?method=gps')
        assert response.status_code == 200
        payload = response.get_json()['data']
        assert payload['selected_method'] == 'gps'
        assert payload['active_action'] == 'checkin'
        assert payload['date'] == payload['live_date']
        assert payload['records'] == []
        assert payload['readiness']['checkin']['date'] == payload['live_date']
        assert payload['readiness']['checkout']['date'] == payload['date']
        assert payload['capabilities']['guard_tour'] is True
        assert _business_snapshot(employee_v2_db) == before


def test_legacy_state_rejects_unknown_attendance_method(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        response = client.get('/api/employee/legacy-state?method=unknown')
        assert response.status_code == 400
        assert response.get_json()['ok'] is False


def test_legacy_state_reconciles_checkin_through_shared_attendance_writer(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name='Legacy Attendance Reconciliation Tenant',
    )
    _seed_employee_v2_roster(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        initial = client.get('/api/employee/legacy-state?method=gps').get_json()['data']
        assert initial['active_action'] == 'checkin'
        assert initial['readiness']['checkin']['ready'] is True
        proof_response = client.get(
            f"/api/attendance/proof?action=checkin&method=gps&date={initial['date']}"
        )
        assert proof_response.status_code == 200
        proof = proof_response.get_json()['data']['attendance_proof']
        with client.session_transaction() as session:
            csrf_token = 'legacy-state-csrf-token'
            session['csrf_token'] = csrf_token
        form_data = {
            'method': 'gps',
            'lat': '-6.200000',
            'lng': '106.816666',
            'accuracy': '12',
            'device_time': '2026-09-14T09:01:00+07:00',
            'attendance_proof': proof,
            'csrf_token': csrf_token,
        }
        headers = {
            'Idempotency-Key': 'legacy-state-reconciliation-checkin',
            'X-CSRF-Token': csrf_token,
        }
        result = client.post('/api/attendance/checkin', data=form_data, headers=headers)
        assert result.status_code == 200, result.get_json()
        replay = client.post('/api/attendance/checkin', data=form_data, headers=headers)
        assert replay.status_code == 200, replay.get_json()
        reconciled = client.get('/api/employee/legacy-state?method=gps').get_json()['data']
        assert reconciled['active_action'] == 'checkout'
        assert reconciled['attendance_state'] == {'checked_in': True, 'checked_out': False}
        assert [row['action'] for row in reconciled['records']] == ['checkin']
    with sqlite3.connect(employee_v2_db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM attendance').fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM attendance_events').fetchone()[0] == 1


def test_legacy_and_v2_attendance_read_models_agree_after_shared_checkin(employee_v2_db):
    """The two dashboards may read differently, but must expose one writer result."""
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name='Legacy V2 Attendance Parity Tenant',
    )
    _seed_employee_v2_roster(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        legacy_before = client.get('/api/employee/legacy-state?method=gps').get_json()['data']
        v2_before = client.get('/api/employee/dashboard-v2').get_json()['data']['attendance']
        assert legacy_before['active_action'] == 'checkin'
        assert v2_before['checkin_exists'] is False

        proof_response = client.get(
            f"/api/attendance/proof?action=checkin&method=gps&date={legacy_before['date']}"
        )
        assert proof_response.status_code == 200
        proof = proof_response.get_json()['data']['attendance_proof']
        with client.session_transaction() as session:
            csrf_token = 'legacy-v2-parity-csrf-token'
            session['csrf_token'] = csrf_token
        response = client.post(
            '/api/attendance/checkin',
            data={
                'method': 'gps',
                'lat': '-6.200000',
                'lng': '106.816666',
                'accuracy': '12',
                'device_time': '2026-09-14T09:01:00+07:00',
                'attendance_proof': proof,
                'csrf_token': csrf_token,
            },
            headers={'Idempotency-Key': 'legacy-v2-parity-checkin', 'X-CSRF-Token': csrf_token},
        )
        assert response.status_code == 200, response.get_json()

        legacy_after = client.get('/api/employee/legacy-state?method=gps').get_json()['data']
        v2_after = client.get('/api/employee/dashboard-v2').get_json()['data']['attendance']
        assert legacy_after['active_action'] == 'checkout'
        assert legacy_after['attendance_state'] == {'checked_in': True, 'checked_out': False}
        assert [row['action'] for row in legacy_after['records']] == ['checkin']
        assert v2_after['date'] == legacy_after['live_date']
        assert v2_after['checkin_exists'] is True
        assert v2_after['checkout_exists'] is False
        assert [row['action'] for row in v2_after['records']] == ['checkin']

    with sqlite3.connect(employee_v2_db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM attendance').fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM attendance_events').fetchone()[0] == 1


def test_legacy_state_returns_to_live_date_after_an_overnight_checkout(employee_v2_db, monkeypatch):
    _seed_employee_v2_data(employee_v2_db)
    with sqlite3.connect(employee_v2_db) as conn:
        conn.executemany(
            """INSERT INTO attendance (employee_email, date, time, action, method, created_at)
               VALUES ('guard@acme.test', '2026-09-13', ?, ?, 'gps', ?)""",
            [
                ('22:00', 'checkin', '2026-09-13 22:00:00'),
                ('06:00', 'checkout', '2026-09-14 06:00:00'),
            ],
        )
    monkeypatch.setattr(presensi, '_attendance_business_date_for_user', lambda *_args, **_kwargs: '2026-09-14')
    monkeypatch.setattr(presensi, '_attendance_local_now', lambda *_args, **_kwargs: datetime(2026, 9, 14, 7, 0, 0))
    monkeypatch.setattr(
        presensi,
        '_attendance_open_business_date',
        lambda *_args, **_kwargs: ('2026-09-13', {'is_overnight': True}),
    )
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        state = client.get('/api/employee/legacy-state?method=gps').get_json()['data']
    assert state['active_action'] == 'checkin'
    assert state['live_date'] == '2026-09-14'
    assert state['checkout_date'] == '2026-09-13'
    assert state['date'] == '2026-09-14'
    assert state['records'] == []


def test_legacy_browser_waits_for_server_state_and_skips_denied_verticals(employee_v2_db):
    assert sync_playwright is not None, 'Browser verification requires Playwright'
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name='Legacy Browser Server State Tenant',
    )
    _seed_employee_v2_roster(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server('127.0.0.1', port, app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(
                base_url=base,
                viewport={'width': 390, 'height': 844},
                geolocation={'latitude': -6.2, 'longitude': 106.816666},
                permissions=['geolocation'],
            )
            context.set_default_timeout(30000)
            _login_browser_context(context, base, 'guard@acme.test')
            page = context.new_page()
            requested_paths = []
            page_errors = []
            page.on('request', lambda request: requested_paths.append(request.url))
            page.on('pageerror', lambda error: page_errors.append(str(error)))
            page.goto(base + '/dashboard/pegawai', wait_until='domcontentloaded')
            page.wait_for_function("""
                () => document.getElementById('presenceStatusTitle')?.textContent
                  !== 'Memeriksa kesiapan presensi...'
            """)
            assert page.locator('[data-pane="2"]').is_hidden()
            assert page.locator('[data-pane="3"]').is_hidden()
            assert page.locator('[data-pane="4"]').is_hidden()
            assert not any('/api/patrol/' in url or '/api/chat/' in url for url in requested_paths)
            page.wait_for_function("() => !document.getElementById('btnCheckin').disabled")
            assert page.locator('#presenceStatusTitle').inner_text().upper() == 'SIAP MASUK'
            page.locator('#btnCheckin').click()
            page.wait_for_function("""
                () => document.getElementById('presenceStatusTitle')?.textContent?.toUpperCase() === 'SIAP PULANG'
            """)
            # The rendered success state is only an intermediate convenience. A
            # reload must rehydrate the next action from the server-owned state.
            page.reload(wait_until='domcontentloaded')
            page.wait_for_function("""
                () => document.getElementById('presenceStatusTitle')?.textContent?.toUpperCase() === 'SIAP PULANG'
            """)
            assert page.locator('#btnCheckin').is_disabled()
            assert not page.locator('#btnCheckout').is_disabled()
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
    with sqlite3.connect(employee_v2_db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM attendance').fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM attendance_events').fetchone()[0] == 1


def test_legacy_browser_recovers_from_initial_state_error_after_reload(employee_v2_db):
    assert sync_playwright is not None, 'Browser verification requires Playwright'
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name='Legacy Browser Retry Tenant',
    )
    _seed_employee_v2_roster(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server('127.0.0.1', port, app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base = f'http://127.0.0.1:{port}'
    state_route = '**/api/employee/legacy-state*'

    def abort_legacy_state(route):
        route.abort()

    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(
                base_url=base,
                viewport={'width': 390, 'height': 844},
                geolocation={'latitude': -6.2, 'longitude': 106.816666},
                permissions=['geolocation'],
            )
            context.set_default_timeout(30000)
            _login_browser_context(context, base, 'guard@acme.test')
            page = context.new_page()
            page_errors = []
            page.on('pageerror', lambda error: page_errors.append(str(error)))
            page.route(state_route, abort_legacy_state)
            page.goto(base + '/dashboard/pegawai', wait_until='domcontentloaded')
            page.locator('#attToast.show').wait_for()
            assert page.locator('#btnCheckin').is_disabled()
            assert page.locator('#btnCheckout').is_disabled()
            assert 'Koneksi bermasalah' in page.locator('#attToast').inner_text()

            page.unroute(state_route, abort_legacy_state)
            page.reload(wait_until='domcontentloaded')
            page.wait_for_function("""
                () => document.getElementById('presenceStatusTitle')?.textContent?.toUpperCase() === 'SIAP MASUK'
            """)
            assert not page.locator('#btnCheckin').is_disabled()
            assert page.locator('#btnCheckout').is_disabled()
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)


def test_legacy_browser_hides_revoked_verticals_in_the_active_session(employee_v2_db):
    assert sync_playwright is not None, 'Browser verification requires Playwright'
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name='Legacy Browser Revocation Tenant',
    )
    _seed_employee_v2_roster(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server('127.0.0.1', port, app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(base_url=base, viewport={'width': 1366, 'height': 900})
            context.set_default_timeout(30000)
            _login_browser_context(context, base, 'guard@acme.test')
            page = context.new_page()
            page_errors = []
            page.on('pageerror', lambda error: page_errors.append(str(error)))
            page.goto(base + '/dashboard/pegawai', wait_until='domcontentloaded')
            page.wait_for_function("""
                () => window.__employeeLegacyCapabilities?.guard_tour === true
                  && window.__employeeLegacyCapabilities?.patrol_ops === true
            """)
            assert not page.locator('[data-pane="2"]').is_hidden()
            assert not page.locator('[data-pane="3"]').is_hidden()

            presensi._set_global_addons([])
            page.evaluate('window.dispatchEvent(new Event("online"))')
            page.wait_for_function("""
                () => window.__employeeLegacyCapabilities?.guard_tour === false
                  && window.__employeeLegacyCapabilities?.patrol_ops === false
            """)
            assert page.locator('[data-pane="2"]').is_hidden()
            assert page.locator('[data-pane="3"]').is_hidden()
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)


@pytest.mark.parametrize('width,height', [(390, 844), (1366, 900)])
def test_legacy_service_navigation_browser(employee_v2_db, tmp_path, width, height):
    assert sync_playwright is not None, 'Browser verification requires Playwright'
    _seed_employee_v2_data(employee_v2_db)
    tenant_id = _attach_seed_employee_to_tenant(
        employee_v2_db, organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name='Legacy Navigation Browser Tenant',
    )
    _seed_employee_v2_roster(employee_v2_db)
    presensi._set_owner_console_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE], tenant_id)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    # A browser can issue background v2 prefetches concurrently with Back.
    # Serve them concurrently so the fixture does not serialize navigation
    # behind unrelated reads (the production server is not changed).
    server = make_server('127.0.0.1', port, app, threaded=True)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(base_url=base, viewport={'width': width, 'height': height})
            # Full v2 group rendering on disposable SQLite may exceed 30s on
            # Windows while regression runs. Keep content assertions unchanged.
            context.set_default_navigation_timeout(120000)
            _login_browser_context(context, base, 'guard@acme.test')
            page = context.new_page()
            page_errors = []
            page.on('pageerror', lambda error: page_errors.append(str(error)))
            page.goto(base + '/dashboard/pegawai', wait_until='domcontentloaded')
            summary = page.locator('#legacyServices summary')
            summary.focus()
            page.keyboard.press('Enter')
            assert page.locator('#legacyServices').get_attribute('open') is not None
            menu = page.locator('#legacyServices nav')
            assert menu.get_by_role('link', name='Guard Tour').count() == 0
            assert page.locator('#legacyServices [aria-disabled="true"]').count() >= 4
            assert page.evaluate('document.documentElement.scrollWidth <= document.documentElement.clientWidth')
            for link in menu.get_by_role('link').all():
                box = link.bounding_box()
                assert box and box['height'] >= 44 and box['x'] >= 0 and box['x'] + box['width'] <= width
            page.screenshot(path=str(tmp_path / f'legacy-services-{width}.png'), full_page=True)
            menu.get_by_role('link', name='Masuk / Pulang', exact=True).click()
            page.wait_for_url('**/dashboard/pegawai-enterprise/attendance')
            # V2 prefetch and settings polling can outlive navigation; wait for
            # the destination DOM, not a quiet network, to verify browser Back.
            page.go_back(wait_until='domcontentloaded')
            assert page.url.endswith('/dashboard/pegawai')
            page.reload(wait_until='domcontentloaded')
            assert page.locator('#legacyServices').count() == 1
            # Browser back/reload is the supported return path; v2 Home is frozen.
            page.goto(base + '/dashboard/pegawai-enterprise', wait_until='domcontentloaded')
            assert page.locator('a.app-title').get_attribute('href') == '/dashboard/pegawai-enterprise'
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
