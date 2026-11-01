import app as presensi
import pytest
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _setup_rotation, _actor_a, _actor_b
from tests.test_shift_rotation_routes_rcr3a import _app, _enable_http_actor, _login
from tests.test_outsource_enterprise_playwright_smoke import _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright


def test_add_member_automatically_generates_and_preserves_existing(r1b_db):
    setup = _setup_rotation()
    _enable_http_actor()
    initial = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    presensi._shift_rotation_apply_batch(initial['batch_key'], initial['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,end_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','2026-09-08','ACTIVE',CURRENT_TIMESTAMP)")
    before = [tuple(r) for r in conn.execute('SELECT id,roster_date,shift_id FROM employee_rosters WHERE employee_id=91300 ORDER BY roster_date')]
    conn.commit(); conn.close()
    with _app().test_client() as client:
        _login(client)
        page = client.get('/dashboard/admin/rosters/add?roster_tab=rotation&site_id=91200&month=2026-09')
        assert page.status_code == 200
        assert b'91601:91301' in page.data
        data = {'csrf_token': 'csrf-rcr3a', 'crew_id': setup['crew_id'], 'assignment_ref': '91601:91301',
                'site_id': '91200', 'month': '2026-09', 'effective_from': '2026-09-04', 'effective_to': '2026-09-08'}
        assert client.post('/dashboard/admin/rosters/rotations/memberships/create', data=data).status_code == 302
        assert client.post('/dashboard/admin/rosters/rotations/memberships/create', data=data).status_code == 302
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] == 1
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()[0] == 5
    assert [tuple(r) for r in conn.execute('SELECT id,roster_date,shift_id FROM employee_rosters WHERE employee_id=91300 ORDER BY roster_date')] == before
    added = conn.execute('SELECT roster_date,shift_id FROM employee_rosters WHERE employee_id=91301 ORDER BY roster_date').fetchall()
    assert len(added) == 5
    assert all(tuple(row) in [(date, shift) for _, date, shift in before] for row in added)
    conn.close()


def test_member_add_rejects_invalid_assignment_period_and_tenant(r1b_db):
    setup = _setup_rotation(); _enable_http_actor()
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,end_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','2026-09-08','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    with _app().test_client() as client:
        _login(client)
        data = {'csrf_token': 'csrf-rcr3a', 'crew_id': setup['crew_id'], 'assignment_ref': '91601:91301',
                'site_id': '91200', 'month': '2026-09', 'effective_from': '2026-09-03', 'effective_to': '2026-09-08'}
        response = client.post('/dashboard/admin/rosters/rotations/memberships/create', data=data, follow_redirects=True)
        assert 'Periode membership wajib berada dalam periode Assignment' in response.get_data(as_text=True)
        data.update(assignment_ref='91601:92300', effective_from='2026-09-04')
        client.post('/dashboard/admin/rosters/rotations/memberships/create', data=data)
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] == 0
    conn.close()


def test_member_creation_rolls_back_when_crew_has_no_roster_horizon(r1b_db):
    setup = _setup_rotation(); _enable_http_actor()
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    with _app().test_client() as client:
        _login(client)
        response = client.post('/dashboard/admin/rosters/rotations/memberships/create', data={
            'csrf_token': 'csrf-rcr3a', 'crew_id': setup['crew_id'], 'assignment_ref': '91601:91301',
            'site_id': '91200', 'month': '2026-09', 'effective_from': '2026-09-04'}, follow_redirects=True)
        assert 'belum memiliki roster acuan' in response.get_data(as_text=True)
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] == 0
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()[0] == 0
    conn.close()


def test_open_ended_member_follows_crew_continuation(r1b_db):
    setup = _setup_rotation(); _enable_http_actor()
    initial = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    presensi._shift_rotation_apply_batch(initial['batch_key'], initial['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    with _app().test_client() as client:
        _login(client)
        client.post('/dashboard/admin/rosters/rotations/memberships/create', data={
            'csrf_token': 'csrf-rcr3a', 'crew_id': setup['crew_id'], 'assignment_ref': '91601:91301',
            'site_id': '91200', 'month': '2026-09', 'effective_from': '2026-09-04'})
    conn = presensi._db_connect()
    assert conn.execute('SELECT effective_to FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] is None
    conn.close()
    request = {**setup['request'], 'date_from': '2026-09-09', 'date_to': '2026-09-12'}
    preview = presensi._shift_rotation_create_dry_run(request, _actor_a())
    assert preview['summary']['would_create'] == 4
    presensi._shift_rotation_apply_batch(preview['batch_key'], preview['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    assert tuple(conn.execute('SELECT MIN(roster_date), MAX(roster_date), COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()) == ('2026-09-04', '2026-09-12', 9)
    conn.close()


def test_member_and_rosters_roll_back_if_insert_fails(r1b_db, monkeypatch):
    setup = _setup_rotation()
    initial = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    presensi._shift_rotation_apply_batch(initial['batch_key'], initial['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    original = presensi._insert_shift_rotation_roster_with_conn
    calls = []
    def fail_second(conn, payload, actor):
        calls.append(1)
        if len(calls) == 2:
            raise ValueError('simulated insert failure')
        return original(conn, payload, actor)
    monkeypatch.setattr(presensi, '_insert_shift_rotation_roster_with_conn', fail_second)
    with pytest.raises(ValueError, match='simulated insert failure'):
        presensi._shift_rotation_add_member_with_roster({'crew_id': setup['crew_id'], 'assignment_ref': '91601:91301', 'effective_from': '2026-09-04'}, _actor_a())
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] == 0
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()[0] == 0
    conn.close()


def test_existing_member_repair_is_scoped_and_idempotent(r1b_db):
    setup = _setup_rotation()
    initial = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    presensi._shift_rotation_apply_batch(initial['batch_key'], initial['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    member_id = presensi._add_shift_crew_membership(crew_id=setup['crew_id'], employee_id=91301,
        assignment_id=91601, role='member', effective_from='2026-09-04', actor=_actor_a())
    with pytest.raises(ValueError):
        presensi._shift_rotation_add_member_with_roster({'repair_membership_id': member_id}, _actor_b())
    first = presensi._shift_rotation_add_member_with_roster({'repair_membership_id': member_id}, _actor_a())
    second = presensi._shift_rotation_add_member_with_roster({'repair_membership_id': member_id}, _actor_a())
    assert first['created'] == 5
    assert second['created'] == 0 and second['preserved'] == 5
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] == 1
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()[0] == 5
    conn.close()


def test_auto_member_keeps_existing_personnel_roster(r1b_db):
    setup = _setup_rotation()
    initial = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    presensi._shift_rotation_apply_batch(initial['batch_key'], initial['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','ACTIVE',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employee_rosters (tenant_id,employee_id,employee_user_id,assignment_id,client_id,site_id,shift_id,roster_date,status,source,created_at) VALUES (91000,91301,91401,91601,91100,91200,91501,'2026-09-06','scheduled','manual',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    result = presensi._shift_rotation_add_member_with_roster({'crew_id': setup['crew_id'], 'assignment_ref': '91601:91301', 'effective_from': '2026-09-04'}, _actor_a())
    assert result['created'] == 4 and result['preserved'] == 1
    conn = presensi._db_connect()
    assert tuple(conn.execute("SELECT shift_id, source FROM employee_rosters WHERE employee_id=91301 AND roster_date='2026-09-06'").fetchone()) == (91501, 'manual')
    conn.close()


def test_published_period_blocks_atomic_member_creation(r1b_db):
    setup = _setup_rotation()
    initial = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    presensi._shift_rotation_apply_batch(initial['batch_key'], initial['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','ACTIVE',CURRENT_TIMESTAMP)")
    presensi._ensure_shift_workmode_payroll_schema(conn)
    conn.execute("INSERT INTO roster_publications (publication_key,tenant_id,site_id,date_from,date_to,status,source_checksum,summary_json,published_at,created_at) VALUES ('test-publication',91000,91200,'2026-09-01','2026-09-08','PUBLISHED','test','{}',CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    with pytest.raises(ValueError, match='sudah dipublikasikan'):
        presensi._shift_rotation_add_member_with_roster({'crew_id': setup['crew_id'], 'assignment_ref': '91601:91301', 'effective_from': '2026-09-04'}, _actor_a())
    conn = presensi._db_connect()
    assert conn.execute('SELECT COUNT(*) FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] == 0
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()[0] == 0
    conn.close()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_edit_crew_browser_add_member(r1b_db):
    setup = _setup_rotation(); _enable_http_actor()
    initial = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    presensi._shift_rotation_apply_batch(initial['batch_key'], initial['source_checksum'], _actor_a())
    conn = presensi._db_connect()
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,end_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-09-04','2026-09-08','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    presensi._create_user(name='Crew HR', email='crew.add@test.local', role='hr_superadmin', password='secret123', tenant_id=91000, tier='enterprise')
    port = _free_port(); server = _ServerThread(_app(), port); server.start(); base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base, viewport={'width': 390, 'height': 844})
            _login_browser_context(context, base, 'crew.add@test.local')
            page = context.new_page()
            page.goto('/dashboard/admin/rosters/add?roster_tab=rotation&site_id=91200&month=2026-09', wait_until='networkidle')
            page.locator('[data-rotation-crew-row]').first.locator('summary').click()
            page.locator(f'[data-modal-open="rotation-crew-edit-{setup["crew_id"]}"]').click()
            modal = page.locator(f'#rotation-crew-edit-{setup["crew_id"]}')
            assert modal.locator('[data-crew-member-assignment] option[value="91600:91300"]').count() == 0
            assert modal.locator('[data-crew-member-assignment] option[value="91601:91301"]').count() == 1
            assert page.locator('.rotation-crew-table td').first.evaluate("e => getComputedStyle(e).whiteSpace") == 'nowrap'
            modal.locator('[data-crew-member-assignment]').select_option('91601:91301')
            assert modal.locator('[data-crew-member-start]').input_value() == '2026-09-04'
            assert modal.locator('[data-crew-member-end]').input_value() == '2026-09-08'
            modal.get_by_role('button', name='Tambah Personil', exact=True).click()
            page.wait_for_load_state('networkidle')
            assert 'site_id=91200' in page.url
            assert page.get_by_text('Personil berhasil ditambahkan ke regu', exact=False).count() > 0
            page.reload(wait_until='networkidle')
            conn = presensi._db_connect()
            assert conn.execute('SELECT COUNT(*) FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0] == 1
            assert conn.execute('SELECT COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()[0] == 5
            member_id = conn.execute('SELECT id FROM shift_crew_memberships WHERE employee_id=91301').fetchone()[0]
            conn.close()
            page.locator(f'[data-modal-open="rotation-membership-edit-{member_id}"]').click()
            page.locator(f'#rotation-membership-edit-{member_id}').get_by_role('button', name='Lengkapi Roster Personil').click()
            page.wait_for_load_state('networkidle')
            assert page.get_by_text('0 roster dibuat', exact=False).count() > 0
            page.goto('/dashboard/admin/rosters?site_id=91200&month=2026-09', wait_until='networkidle')
            assert page.locator('[data-matrix-cell-edit][data-roster-assignment-id="91601"][data-roster-date="2026-09-04"]').count() == 1
            browser.close()
    finally:
        server.stop()
