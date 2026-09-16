"""Registered-account recovery uses disposable data and the existing Auth gate."""
import pytest
from werkzeug.security import check_password_hash

import app as presensi
from services.account_provisioning import AccountProvisioningService
from services.employee.errors import EmployeeServiceError
from tests.test_employee_account_phase_k import (
    employee_account_phase_k_db, employee_bulk_phase_h_db, _actor, _connect,
    employee_account_phase_k_browser, sync_playwright, _launch_chromium, browser_login,
)
from tests.test_employee_bulk_phase_h import _login
from tests.test_employee_account_phase_l import _csrf_and_session_id


def _registered(data, legacy=False):
    conn = _connect(data)
    created = AccountProvisioningService(conn, password_hasher=presensi._generate_password_hash).create(
        _actor(data), tenant_id=data['tenant_a'], employee_id=81005,
    )
    conn.execute("UPDATE users SET must_change_password=0,selfie_path='synthetic-existing.png' WHERE id=?", (created['user_id'],))
    conn.execute("UPDATE employee_account_provisionings SET status='READY' WHERE employee_id=81005")
    conn.execute("UPDATE employee_account_credential_issues SET status='CONSUMED' WHERE employee_id=81005")
    if legacy:
        conn.execute('DELETE FROM employee_account_credential_issues WHERE employee_id=81005')
        conn.execute('DELETE FROM employee_account_provisionings WHERE employee_id=81005')
    conn.commit()
    conn.close()
    return created


@pytest.mark.parametrize('legacy', [False, True])
def test_registered_reset_api_login_completion_and_one_time_replay(employee_account_phase_k_db, legacy):
    data = employee_account_phase_k_db
    created = _registered(data, legacy)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    employee = application.test_client()
    credentials = {'email': created['work_email'], 'password': created['temporary_password']}
    assert employee.post('/api/auth/login', json=credentials).status_code == 200
    with employee.session_transaction() as session:
        old_session = int(session['session_record_id'])
    admin = application.test_client()
    _login(admin, 'bulk-h-admin@test.local', 'hr_superadmin', data['tenant_a'])
    endpoint = '/dashboard/admin/employees/81005/account/reissue'
    headers = {'X-CSRF-Token': 'csrf-bulk-phase-h', 'Idempotency-Key': 'registered-reset-001'}
    assert admin.post(endpoint).status_code == 403
    _login(admin, 'bulk-h-admin@test.local', 'hr_superadmin', data['tenant_a'])
    reset = admin.post(endpoint, json={}, headers=headers)
    assert reset.status_code == 201, reset.get_json()
    assert 'no-store' in reset.headers['Cache-Control']
    result = reset.get_json()['data']
    password = result['temporary_password']
    assert len(password) == 8 and password != created['temporary_password']
    assert password.startswith('GMI-')
    assert password[4:].isalnum()
    assert any(char.isalpha() for char in password[4:])
    assert any(char.isdigit() for char in password[4:])
    replay = admin.post(endpoint, json={}, headers=headers)
    assert replay.status_code == 200
    assert replay.get_json()['data']['temporary_password'] is None
    conn = _connect(data)
    assert conn.execute('SELECT status FROM user_sessions WHERE id=?', (old_session,)).fetchone()[0] == 'revoked'
    assert conn.execute('SELECT status FROM employee_account_provisionings WHERE employee_id=81005').fetchone()[0] == 'SETUP_PENDING'
    assert conn.execute('SELECT selfie_path FROM users WHERE id=?', (created['user_id'],)).fetchone()[0] == 'synthetic-existing.png'
    conn.close()
    assert employee.get('/api/attendance/proof?action=checkin&method=gps').status_code == 401
    employee = application.test_client()
    assert employee.post('/api/auth/login', json=credentials).status_code == 400
    login = employee.post('/api/auth/login', json={**credentials, 'password': password})
    assert login.status_code == 200
    assert login.get_json()['next_url'].endswith('/account/setup')
    assert employee.get('/api/attendance/proof?action=checkin&method=gps').status_code == 423
    assert employee.get('/account/setup').status_code == 200
    csrf, _ = _csrf_and_session_id(employee)
    final_password = 'SyntheticResetFinal987!'
    completed = employee.post('/account/setup/password', json={
        'current_password': password, 'new_password': final_password, 'new_password2': final_password,
    }, headers={'X-CSRF-Token': csrf})
    assert completed.status_code == 200, completed.get_json()
    conn = _connect(data)
    assert conn.execute('SELECT status FROM employee_account_provisionings WHERE employee_id=81005').fetchone()[0] == 'READY'
    assert check_password_hash(conn.execute('SELECT password_hash FROM users WHERE id=?', (created['user_id'],)).fetchone()[0], final_password)
    dump = '\n'.join(conn.iterdump())
    assert password not in dump and final_password not in dump
    assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
    conn.close()


def test_bulk_reset_route_is_atomic_tenant_scoped_and_one_time(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    conn = _connect(data)
    try:
        service = AccountProvisioningService(conn, password_hasher=presensi._generate_password_hash)
        first = service.create(_actor(data), tenant_id=data['tenant_a'], employee_id=81005)
        second = service.create(_actor(data), tenant_id=data['tenant_a'], employee_id=81006)
        for created in (first, second):
            conn.execute(
                """
                INSERT INTO user_sessions (user_id,tenant_id,session_fingerprint,status,created_at,last_seen_at)
                VALUES (?,?,?,'active',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
                """,
                (created['user_id'], data['tenant_a'], f"bulk-reset-{created['user_id']}"),
            )
        conn.commit()
    finally:
        conn.close()

    application = presensi.create_app()
    application.config.update(TESTING=True)
    admin = application.test_client()
    _login(admin, 'bulk-h-admin@test.local', 'hr_superadmin', data['tenant_a'])
    endpoint = '/dashboard/admin/employees/bulk/account/reissue'
    headers = {'X-CSRF-Token': 'csrf-bulk-phase-h', 'Idempotency-Key': 'bulk-reset-route-001'}
    denied = admin.post(endpoint, json={'employee_ids': [81005, 82001], 'private_delivery_acknowledged': True}, headers=headers)
    assert denied.status_code == 404
    conn = _connect(data)
    try:
        original_hash = conn.execute('SELECT password_hash FROM users WHERE id=?', (first['user_id'],)).fetchone()[0]
    finally:
        conn.close()
    blocked = admin.post(endpoint, json={'employee_ids': [81005, 81003], 'private_delivery_acknowledged': True}, headers=headers)
    assert blocked.status_code == 422
    conn = _connect(data)
    try:
        assert conn.execute('SELECT password_hash FROM users WHERE id=?', (first['user_id'],)).fetchone()[0] == original_hash
        assert conn.execute('SELECT status FROM user_sessions WHERE user_id=?', (first['user_id'],)).fetchone()[0] == 'active'
    finally:
        conn.close()

    reset = admin.post(endpoint, json={'employee_ids': [81005, 81006], 'private_delivery_acknowledged': True}, headers=headers)
    assert reset.status_code == 201, reset.get_json()
    result = reset.get_json()['data']
    assert result['selected_count'] == 2
    assert result['reset_count'] == 2
    assert result['atomic'] is True
    passwords = {item['employee_id']: item['temporary_password'] for item in result['credentials']}
    assert set(passwords) == {81005, 81006}
    assert all(password.startswith('GMI-') and len(password) == 8 for password in passwords.values())

    conn = _connect(data)
    try:
        for created, employee_id in ((first, 81005), (second, 81006)):
            password_hash = conn.execute('SELECT password_hash FROM users WHERE id=?', (created['user_id'],)).fetchone()[0]
            assert check_password_hash(password_hash, passwords[employee_id])
            assert not check_password_hash(password_hash, created['temporary_password'])
            assert conn.execute('SELECT status FROM user_sessions WHERE user_id=?', (created['user_id'],)).fetchone()[0] == 'revoked'
        dump = '\n'.join(conn.iterdump())
        assert not any(password in dump for password in passwords.values())
    finally:
        conn.close()

    replay = admin.post(endpoint, json={'employee_ids': [81005, 81006], 'private_delivery_acknowledged': True}, headers=headers)
    assert replay.status_code == 200
    assert replay.get_json()['data']['idempotent_replay'] is True
    assert replay.get_json()['data']['credentials'] == []


def test_bulk_reset_option_is_rendered_for_authorized_employee_admin(employee_account_phase_k_db):
    data = employee_account_phase_k_db
    application = presensi.create_app()
    application.config.update(TESTING=True)
    admin = application.test_client()
    _login(admin, 'bulk-h-admin@test.local', 'hr_superadmin', data['tenant_a'])

    response = admin.get('/dashboard/admin/employees')
    html = response.get_data(as_text=True)

    assert response.status_code == 200
    assert 'data-employee-bulk-action="account_reissue"' in html
    assert 'data-account-bulk-reissue-url="/dashboard/admin/employees/bulk/account/reissue"' in html
    assert 'data-employee-account-bulk-reissue-modal' in html


@pytest.mark.parametrize('defect', ['permission', 'role', 'tenant', 'disabled', 'inactive', 'foreign_user', 'ambiguous'])
def test_registered_reset_rejects_invalid_target_without_mutation(employee_account_phase_k_db, defect):
    data = employee_account_phase_k_db
    created = _registered(data, legacy=True)
    conn = _connect(data)
    actor = _actor(data)
    if defect == 'permission':
        actor = _actor(data, permissions={})
    elif defect == 'role':
        actor = _actor(data, role='hr_admin')
    elif defect == 'tenant':
        actor = _actor(data, tenant_id=data['tenant_b'])
    elif defect == 'disabled':
        conn.execute('UPDATE users SET is_active=0 WHERE id=?', (created['user_id'],))
    elif defect == 'inactive':
        conn.execute("UPDATE employee_employments SET employment_status='resigned' WHERE employee_id=81005")
    elif defect == 'foreign_user':
        conn.execute('UPDATE users SET tenant_id=? WHERE id=?', (data['tenant_b'], created['user_id']))
    else:
        conn.execute('UPDATE employee_employments SET work_email=? WHERE employee_id=81006', (created['work_email'],))
    conn.commit()
    before = '\n'.join(conn.iterdump())
    with pytest.raises(EmployeeServiceError):
        AccountProvisioningService(conn, password_hasher=presensi._generate_password_hash).reissue(
            actor, tenant_id=data['tenant_a'], employee_id=81005, idempotency_key='denied-reset-001',
        )
    assert '\n'.join(conn.iterdump()) == before
    conn.close()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_registered_three_dot_reset_browser(employee_account_phase_k_browser):
    data = employee_account_phase_k_browser['db']
    _registered(data, legacy=True)
    base = employee_account_phase_k_browser['base_url']
    with sync_playwright() as pw:
        browser = _launch_chromium(pw)
        context = browser.new_context(viewport={'width': 390, 'height': 844})
        browser_login(context, base, 'bulk-h-admin@test.local')
        page = context.new_page()
        page.on('dialog', lambda dialog: dialog.accept())
        page.goto(base + '/dashboard/admin/employees', wait_until='networkidle')
        row = page.locator('[data-employee-bulk-row]').filter(has_text='Bulk PROVISION-A')
        assert row.get_by_text('Registered - Ready', exact=True).is_visible()
        row.locator('[data-employee-action-toggle]').click()
        row.get_by_role('menuitem', name='Reset password', exact=True).click()
        page.get_by_role('heading', name='Password sementara berhasil dibuat ulang').wait_for()
        card = page.locator('.employee-account-credential')
        assert card.locator('code').is_hidden()
        card.get_by_role('button', name='Tampilkan & salin').click()
        assert len(card.locator('code').inner_text()) == 8
        page.get_by_role('button', name='Muat ulang daftar Employee').click()
        page.wait_for_load_state('networkidle')
        assert row.get_by_text('Registered - Setup pending', exact=True).is_visible()
        browser.close()
