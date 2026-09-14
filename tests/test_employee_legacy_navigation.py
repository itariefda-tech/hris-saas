"""Legacy links exercise real server policy and guarded v2 destinations on disposable DBs."""
import re
import sqlite3
import threading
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
        menu = _menu(client.get('/dashboard/pegawai'))
        capabilities = client.get('/api/employee/dashboard-v2').get_json()['data']['capabilities']
        assert capabilities['guard_tour'] is expected
        assert capabilities['patrol_ops'] is expected
        for suffix in ('guardtur', 'patrol', 'patrol/incident', 'emergency'):
            assert (f'href="/dashboard/pegawai-enterprise/{suffix}"' in menu) is expected
        if not expected:
            assert 'aria-disabled="true"' in menu
            assert client.get('/api/employee/dashboard-v2/partial/guardtur').status_code == 404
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
