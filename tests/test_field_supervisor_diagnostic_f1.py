from __future__ import annotations

import sqlite3

import app as presensi
import pytest
from werkzeug.security import generate_password_hash
from services.field_supervisor_diagnostic import FieldSupervisorDiagnostic
from tests.test_duty_coverage_layered_dc_l4 import _enable_admin_control_plane
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)


def _seed(db_path, context):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    presensi._create_shift_rotation_schema_with_conn(conn)
    tenant = context['tenant_id']
    site = context['site_id']
    client = context['client_id']
    positions = []
    for code, name, parent in [('DANRU', 'DANRU', None), ('STAFF', 'Staff', 0)]:
        parent_id = positions[parent] if parent is not None else None
        positions.append(conn.execute(
            "INSERT INTO positions(name, position_code, tenant_id, reports_to_position_id, created_at) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
            (name, f'F1-{tenant}-{code}', tenant, parent_id),
        ).lastrowid)
    actors = {'staff': (context['employee_id'], context['employee_user_id'])}
    for key in ('danru',):
        user = conn.execute(
            "INSERT INTO users(email, name, role, password_hash, is_active, tier, tenant_id, created_at) VALUES (?, ?, 'employee', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP)",
            (f'f1-{key}-{tenant}@test.local', key, tenant),
        )
        employee = conn.execute(
            "INSERT INTO employees(nik, name, email, no_hp, address, gender, status_nikah, is_active, tenant_id, client_id, site_id, created_at, updated_at) VALUES (?, ?, ?, ?, 'Test address', 'male', 'single', 1, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (f'F1-{key}-{tenant}', key, f'f1-{key}-{tenant}@test.local', f'0800{user.lastrowid:08d}', tenant, client, site),
        )
        actors[key] = (employee.lastrowid, user.lastrowid)
    assignments = {}
    for key, position_id in [('staff', positions[1]), ('danru', positions[0])]:
        employee_id, user_id = actors[key]
        conn.execute(
            "INSERT OR IGNORE INTO employee_employments(employee_id, tenant_id, employee_number, position_id, created_at) VALUES (?, ?, ?, ?, CURRENT_TIMESTAMP)",
            (employee_id, tenant, f'F1-{key}-{tenant}', position_id),
        )
        conn.execute(
            "UPDATE employee_employments SET tenant_id = ?, position_id = ? WHERE employee_id = ?",
            (tenant, position_id, employee_id),
        )
        assignments[key] = conn.execute(
            "INSERT INTO assignments(employee_user_id, employee_id, tenant_id, client_id, site_id, position_id, start_date, status, created_at) VALUES (?, ?, ?, ?, ?, ?, '2026-08-01', 'ACTIVE', CURRENT_TIMESTAMP)",
            (user_id, employee_id, tenant, client, site, position_id),
        ).lastrowid
    template = conn.execute(
        "INSERT INTO shift_rotation_templates(tenant_id, client_id, site_id, name, code, cycle_length_days, effective_from, created_at, updated_at) VALUES (?, ?, ?, 'F1', ?, 1, '2026-08-01', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
        (tenant, client, site, f'F1-{tenant}'),
    ).lastrowid
    crew = conn.execute(
        "INSERT INTO shift_crews(tenant_id, client_id, site_id, template_id, name, code, phase_offset_days, effective_from, created_at, updated_at) VALUES (?, ?, ?, ?, 'Regu A', ?, 0, '2026-08-01', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
        (tenant, client, site, template, f'F1-{tenant}'),
    ).lastrowid
    for key, role in [('staff', 'member'), ('danru', 'leader')]:
        conn.execute(
            "INSERT INTO shift_crew_memberships(tenant_id, crew_id, employee_id, assignment_id, role, effective_from, created_at, updated_at) VALUES (?, ?, ?, ?, ?, '2026-08-01', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (tenant, crew, actors[key][0], assignments[key], role),
        )
    conn.commit()
    conn.close()
    return {'actors': actors, 'assignments': assignments, 'crew': crew, 'positions': positions}


def _preview(db_path, context, day='2026-08-20'):
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        # The diagnostic must never read roster signatories, even if configured.
        conn.set_authorizer(lambda action, table, *_: sqlite3.SQLITE_DENY
                            if action == sqlite3.SQLITE_READ and table == 'roster_operational_signatures'
                            else sqlite3.SQLITE_OK)
        return FieldSupervisorDiagnostic(conn, context['tenant_id']).preview(context['site_id'], context['employee_id'], day)
    finally:
        conn.close()


def test_f1_resolver_ready_and_read_only_admin_preview(duty_coverage_app):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    _seed(db_path, context)
    assert _preview(db_path, context)['status'] == 'READY'
    _enable_admin_control_plane(application, tenant_a)
    conn = sqlite3.connect(db_path)
    before = {table: conn.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for table in ('approval_instances', 'approval_routing_policies', 'duty_coverage_coordinator_assignments')}
    conn.close()
    with application.test_client() as client:
        _login(client, context)
        page = client.get('/dashboard/admin/approval-routing')
        assert page.status_code == 200
        assert b'Diagnostik hubungan supervisor lapangan' in page.data
        endpoint = '/dashboard/admin/approval-routing/api/field-supervisor'
        options = client.get(f'{endpoint}/options?site_id={context["site_id"]}&date=2026-08-20')
        assert options.status_code == 200
        assert any(row['id'] == context['employee_id'] for row in options.json['data']['employees'])
        params = f'site_id={context["site_id"]}&employee_id={context["employee_id"]}&date=2026-08-20'
        preview = client.get(f'{endpoint}/preview?{params}')
        assert preview.status_code == 200
        assert preview.json['data']['status'] == 'READY'
        assert preview.json['data']['read_only'] is True
        assert preview.json['data']['candidate_route'] == 'DANRU'
        assert preview.json['data']['authorization_verified'] is False
        assert 'chief' not in preview.json['data']
        assert client.get(f'{endpoint}/preview?site_id={contexts[tenant_b]["site_id"]}&employee_id={context["employee_id"]}&date=2026-08-20').json['data']['status'] == 'OUT_OF_SCOPE'
        assert client.get(f'{endpoint}/preview?site_id=bad&employee_id=1').status_code == 422
        _login(client, context, role='employee', user_id=context['employee_user_id'], email=f'duty-absent-a@test.local')
        assert client.get(f'{endpoint}/preview?{params}').status_code == 403
    conn = sqlite3.connect(db_path)
    after = {table: conn.execute(f'SELECT count(*) FROM {table}').fetchone()[0] for table in before}
    conn.close()
    assert before == after


def test_batch1_ready_evidence_creates_site_danru_mandate(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    seed = _seed(db_path, context)
    _enable_admin_control_plane(application, tenant_a)
    application.config['DUTY_COVERAGE_ENABLED'] = True
    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_a
    )
    with application.test_client() as client:
        _login(client, context)
        response = client.post(
            '/dashboard/admin/approval-routing/api/field-supervisor/mandates',
            json={
                'site_id': context['site_id'],
                'employee_id': context['employee_id'],
                'effective_from': '2026-08-20',
            },
            headers={'X-CSRF-Token': 'duty-coverage-csrf'},
        )
    assert response.status_code == 201
    data = response.get_json()['data']
    assert data['responsibility']['scope_type'] == 'SITE'
    assert data['responsibility']['scope_id'] == context['site_id']
    assert data['responsibility']['employee_id'] == seed['actors']['danru'][0]
    assert data['responsibility']['user_id'] == seed['actors']['danru'][1]
    assert data['evidence']['requester_employee_id'] == context['employee_id']
    assert data['evidence']['crew_id'] == seed['crew']
    assert data['evidence']['reports_to_position_ids'] == [
        seed['positions'][1], seed['positions'][0],
    ]


def test_batch1_mandate_rejects_broken_reports_to_evidence(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    seed = _seed(db_path, context)
    _enable_admin_control_plane(application, tenant_a)
    application.config['DUTY_COVERAGE_ENABLED'] = True
    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_a
    )
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            'UPDATE positions SET reports_to_position_id = NULL WHERE id = ?',
            (seed['positions'][1],),
        )
    with application.test_client() as client:
        _login(client, context)
        response = client.post(
            '/dashboard/admin/approval-routing/api/field-supervisor/mandates',
            json={
                'site_id': context['site_id'],
                'employee_id': context['employee_id'],
                'effective_from': '2026-08-20',
            },
            headers={'X-CSRF-Token': 'duty-coverage-csrf'},
        )
    assert response.status_code == 409
    assert response.get_json()['code'] == 'approval_assignment_required'
    with sqlite3.connect(db_path) as conn:
        assert conn.execute(
            'SELECT COUNT(*) FROM duty_coverage_coordinator_assignments'
        ).fetchone()[0] == 0


def test_f1_ambiguity_and_dates(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    seed = _seed(db_path, context)
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO shift_crew_memberships(tenant_id, crew_id, employee_id, assignment_id, role, effective_from, effective_to, created_at, updated_at) VALUES (?, ?, ?, ?, 'member', '2026-08-15', '2026-08-21', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (tenant_a, seed['crew'], context['employee_id'], seed['assignments']['staff']),
        )
        conn.commit()
        assert _preview(db_path, context)['status'] == 'AMBIGUOUS'
        assert _preview(db_path, context, '2026-08-22')['status'] == 'READY'
        conn.execute("DELETE FROM shift_crew_memberships WHERE tenant_id = ? AND effective_from = '2026-08-15'", (tenant_a,))
        conn.execute("UPDATE assignments SET end_date = '2026-08-19' WHERE id = ?", (seed['assignments']['staff'],))
        conn.commit()
        assert _preview(db_path, context)['status'] == 'MISSING'
        conn.execute("UPDATE assignments SET end_date = NULL, status = 'ENDED' WHERE id = ?", (seed['assignments']['staff'],))
        conn.commit()
        assert _preview(db_path, context)['status'] == 'MISSING'
        conn.execute("UPDATE assignments SET status = 'ACTIVE' WHERE id = ?", (seed['assignments']['staff'],))
        conn.execute("UPDATE positions SET reports_to_position_id = NULL WHERE id = ?", (seed['positions'][1],))
        conn.commit()
        assert _preview(db_path, context)['status'] == 'CONFLICT'
    finally:
        conn.close()


def test_f1_multiple_position_holders_need_explicit_crew_source(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    seed = _seed(db_path, context)
    conn = sqlite3.connect(db_path)
    try:
        extra = conn.execute(
            "INSERT INTO employees(nik, name, email, no_hp, address, gender, status_nikah, is_active, tenant_id, client_id, site_id, created_at, updated_at) VALUES ('F1-extra', 'Extra', 'f1-extra@test.local', '080099999999', 'Test address', 'male', 'single', 1, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)",
            (tenant_a, context['client_id'], context['site_id']),
        ).lastrowid
        conn.execute(
            "INSERT INTO employee_employments(employee_id, tenant_id, employee_number, position_id, created_at) VALUES (?, ?, 'F1-extra', ?, CURRENT_TIMESTAMP)",
            (extra, tenant_a, seed['positions'][0]),
        )
        conn.commit()
        assert _preview(db_path, context)['status'] == 'READY'
    finally:
        conn.close()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright is not installed')
def test_f1_admin_browser_preview_is_read_only(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _seed(db_path, context)
    _enable_admin_control_plane(application, tenant_a)
    application.config['DUTY_COVERAGE_ENABLED'] = True
    presensi._set_owner_console_independent_features(
        {presensi.DUTY_COVERAGE_FEATURE_FLAG: True}, tenant_a
    )
    conn = sqlite3.connect(db_path)
    conn.execute('UPDATE users SET password_hash = ? WHERE id = ?',
                 (generate_password_hash('secret123'), context['manager_id']))
    conn.commit()
    conn.close()
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            browser_context = browser.new_context(base_url=base)
            _login_browser_context(browser_context, base, context['manager_email'])
            page = browser_context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(base + '/dashboard/admin/approval-routing', wait_until='networkidle')
            panel = page.locator('[data-field-supervisor-diagnostic]')
            panel.locator('[name="site_id"]').select_option(str(context['site_id']))
            panel.locator('[name="date"]').fill('2026-08-20')
            panel.locator('[name="employee_id"]').select_option(str(context['employee_id']))
            panel.get_by_role('button', name='Tinjau hubungan').click()
            ready = panel.locator('[data-field-supervisor-result]').get_by_text('READY · 2026-08-20')
            ready.wait_for(state='visible')
            assert panel.get_by_text('Membership #', exact=False).count() >= 1
            assert panel.get_by_text('DANRU regu', exact=True).is_visible()
            assert 'Chief' not in panel.inner_text()
            mandate = panel.get_by_role('button', name='Tetapkan mandat DANRU')
            assert mandate.is_visible()
            mandate.click()
            panel.get_by_role('button', name='Mandat DANRU aktif').wait_for(state='visible')
            conn = sqlite3.connect(db_path)
            assert conn.execute(
                'SELECT COUNT(*) FROM duty_coverage_coordinator_assignments'
            ).fetchone()[0] == 1
            conn.execute("UPDATE shift_crew_memberships SET status = 'ended' WHERE tenant_id = ? AND role = 'leader'", (tenant_a,))
            conn.commit()
            conn.close()
            panel.get_by_role('button', name='Tinjau hubungan').click()
            panel.get_by_text('Fallback ke Superadmin / Manager Ops Area yang ditugaskan', exact=True).wait_for(state='visible')
            assert errors == []
            browser.close()
    finally:
        server.stop()


@pytest.mark.parametrize(('change', 'reason'), [
    ('no_crew', 'NO_EFFECTIVE_CREW'),
    ('no_danru', 'NO_EFFECTIVE_DANRU'),
    ('expired_assignment', 'DANRU_UNAVAILABLE'),
    ('inactive_user', 'DANRU_UNAVAILABLE'),
    ('self_request', 'SELF_REQUEST'),
])
def test_f1_admin_fallback_is_a_read_only_recommendation(duty_coverage_app, change, reason):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = dict(contexts[tenant_a])
    seed = _seed(db_path, context)
    with sqlite3.connect(db_path) as conn:
        if change == 'no_crew':
            conn.execute("UPDATE shift_crew_memberships SET status = 'ended' WHERE tenant_id = ?", (tenant_a,))
            conn.execute('UPDATE employee_employments SET position_id = NULL WHERE employee_id = ?', (context['employee_id'],))
        elif change == 'no_danru':
            conn.execute("UPDATE shift_crew_memberships SET status = 'ended' WHERE tenant_id = ? AND role = 'leader'", (tenant_a,))
        elif change == 'expired_assignment':
            conn.execute("UPDATE assignments SET end_date = '2026-08-19' WHERE id = ?", (seed['assignments']['danru'],))
        elif change == 'inactive_user':
            conn.execute('UPDATE users SET is_active = 0 WHERE id = ?', (seed['actors']['danru'][1],))
        else:
            context['employee_id'] = seed['actors']['danru'][0]
    result = _preview(db_path, context)
    assert result['status'] == 'READY'
    assert result['candidate_route'] == 'ADMIN_FALLBACK'
    assert result['fallback_reason'] == reason
    assert result['authorization_verified'] is False


def test_f1_reports_to_stops_at_danru_without_requiring_higher_positions(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    seed = _seed(db_path, context)
    with sqlite3.connect(db_path) as conn:
        # Broken metadata above the delegated DANRU is outside this concern.
        conn.execute('UPDATE positions SET reports_to_position_id = 999999 WHERE id = ?', (seed['positions'][0],))
    result = _preview(db_path, context)
    assert result['status'] == 'READY'
    assert [p['position_id'] for p in result['reports_to_chain']] == list(reversed(seed['positions']))


def test_f1_conflicting_sources_do_not_silently_choose_a_fallback(duty_coverage_app):
    _, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context = contexts[tenant_a]
    seed = _seed(db_path, context)
    with sqlite3.connect(db_path) as conn:
        conn.execute('UPDATE shift_crew_memberships SET assignment_id = ? WHERE employee_id = ?',
                     (seed['assignments']['danru'], context['employee_id']))
    result = _preview(db_path, context)
    assert result['status'] == 'CONFLICT'
    assert result['candidate_route'] == 'ADMIN_REVIEW'
    foreign_context = {**context, 'site_id': contexts[tenant_b]['site_id']}
    result = _preview(db_path, foreign_context)
    assert result['status'] == 'OUT_OF_SCOPE'
    assert result['candidate_route'] == 'ADMIN_REVIEW'
    assert result['site'] is None and result['employee'] is None
