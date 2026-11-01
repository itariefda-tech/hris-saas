import app as presensi
import pytest
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _setup_rotation, _actor_a
from tests.test_shift_rotation_routes_rcr3a import _app, _enable_http_actor, _login
from tests.test_outsource_enterprise_playwright_smoke import _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright


def test_add_member_to_used_crew_then_generate_preserves_existing(r1b_db):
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
    assert conn.execute('SELECT COUNT(*) FROM employee_rosters WHERE employee_id=91301').fetchone()[0] == 0
    conn.close()
    preview = presensi._shift_rotation_create_dry_run(setup['request'], _actor_a())
    assert preview['summary']['would_create'] == 5
    presensi._shift_rotation_apply_batch(preview['batch_key'], preview['source_checksum'], _actor_a())
    conn = presensi._db_connect()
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


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_edit_crew_browser_add_member(r1b_db):
    setup = _setup_rotation(); _enable_http_actor()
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
            conn.close()
            browser.close()
    finally:
        server.stop()
