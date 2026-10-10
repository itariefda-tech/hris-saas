"""Daily/global table parity and real actions on disposable SQLite."""
import json

import pytest
from werkzeug.datastructures import MultiDict

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_roster_selected_copy import _sources
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.roster_browser_transport import buffer_roster_documents
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)


def test_roster_workspace_employee_filter_and_legacy_list_url(r1b_db):
    from tests.test_shift_employee_canonical_r1b import _actor, _payload
    from tests.test_shift_rotation_routes_rcr3a import _login

    ids = _sources()
    bob = presensi._upsert_employee_roster(
        _payload(employee_id=91301, date='2026-09-05', site_id=91200, client_id=91100), _actor(),
    )
    _enable_http_actor()
    url = '/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200&employee_user_id=91400'
    with _flask_app().test_client() as client:
        _login(client)
        html = client.get(url).get_data(as_text=True)
        assert f'data-roster-select-row value="{bob}"' not in html
        for roster_id in ids:
            assert f'data-roster-select-row value="{roster_id}"' in html
        global_html = client.get(url.replace('roster_tab=daily', 'roster_tab=list')).get_data(as_text=True)
        assert f'data-roster-select-row value="{bob}"' not in global_html

        assert 'data-roster-method-switch="daily"' not in global_html
        assert '>Add Roster</a>' in global_html
        assert 'aria-label="Navigasi Roster"' in global_html
        assert 'data-roster-matrix-reorderable' not in global_html
        matrix_html = client.get(url.replace('/rosters/table', '/rosters').replace('&employee_user_id=91400', '')).get_data(as_text=True)
        assert 'data-roster-matrix-reorderable' in matrix_html
        assert 'class="roster-list-table"' not in matrix_html
        reloaded = client.get(
            '/dashboard/admin/rosters/table?roster_tab=daily&period_start=2026-09-01&site_id=91200'
        ).get_data(as_text=True)
        assert f'data-roster-select-row value="{bob}"' in reloaded


def test_roster_list_date_filter_stays_in_month_and_leaves_matrix_scope(r1b_db):
    from tests.test_shift_rotation_routes_rcr3a import _login

    ids = _sources()
    _enable_http_actor()
    base = '/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200'
    with _flask_app().test_client() as client:
        _login(client)
        filtered = client.get(base + '&list_date=2026-09-02').get_data(as_text=True)
        assert f'data-roster-select-row value="{ids[1]}"' in filtered
        assert f'data-roster-select-row value="{ids[0]}"' not in filtered
        assert f'data-roster-select-row value="{ids[2]}"' not in filtered
        assert 'id="roster-list-date-filter" type="date" name="list_date" value="2026-09-02"' in filtered
        assert 'id="roster-list-date-to-filter" type="date" name="list_date_to" value=""' in filtered
        assert 'class="btn secondary roster-filter-reset"' in filtered
        assert '1 roster</span>' in filtered
        assert 'data-roster-matrix-reorderable' not in filtered
        matrix = client.get('/dashboard/admin/rosters?roster_tab=daily&month=2026-09&site_id=91200&list_date=2026-09-02').get_data(as_text=True)
        assert 'data-roster-matrix-reorderable' in matrix
        assert f'data-roster-id="{ids[0]}"' in matrix  # Matrix remains independent of Table filters.

        ranged = client.get(base + '&list_date=2026-09-01&list_date_to=2026-09-02').get_data(as_text=True)
        assert f'data-roster-select-row value="{ids[0]}"' in ranged
        assert f'data-roster-select-row value="{ids[1]}"' in ranged
        assert f'data-roster-select-row value="{ids[2]}"' not in ranged
        assert 'name="list_date_to" value="2026-09-02"' in ranged

        combined = client.get(base + '&employee_user_id=91400&list_date=2026-09-04').get_data(as_text=True)
        assert f'data-roster-select-row value="{ids[2]}"' in combined
        assert f'data-roster-select-row value="{ids[0]}"' not in combined

        other_month = client.get(base + '&list_date=2026-10-01').get_data(as_text=True)
        assert 'name="list_date" value=""' in other_month
        for roster_id in ids:
            assert f'data-roster-select-row value="{roster_id}"' in other_month


def test_daily_project_selector_is_limited_to_authenticated_tenant(r1b_db):
    from tests.test_shift_rotation_routes_rcr3a import _login

    _enable_http_actor()
    with _flask_app().test_client() as client:
        _login(client, user_id=91400, tenant_id=91000)
        html = client.get('/dashboard/admin/rosters?roster_tab=daily&month=2026-09').get_data(as_text=True)

    assert '<option value="91200"' in html
    assert 'R1B Site A' in html
    assert '<option value="92200"' not in html
    assert 'R1B Site B' not in html


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_daily_global_table_parity_and_bulk_actions(r1b_db):
    ids = _sources()
    _enable_http_actor()
    presensi._create_user(name='Parity Admin', email='roster.parity@test.local',
                          role='hr_superadmin', password='secret123', tenant_id=91000, tier='enterprise')
    server = _ServerThread(_flask_app(), _free_port())
    server.start()
    base = f'http://127.0.0.1:{server.server.server_port}'
    daily = '/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200'
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={'width': 1360, 'height': 960})
            buffer_roster_documents(context)
            _login_browser_context(context, base, 'roster.parity@test.local')
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            page.goto(daily.replace('roster_tab=daily', 'roster_tab=list'))
            global_rows = page.locator('.roster-list-table tbody').text_content()
            page.goto(daily)
            assert page.locator('.roster-list-table tbody').text_content() == global_rows
            assert page.locator('[data-roster-edit]').count() == 3
            page.get_by_role('button', name='Import', exact=True).click()
            page.locator('#rosterImportModal').wait_for(state='visible')
            assert page.locator('#rosterImportModal').is_visible()
            page.keyboard.press('Escape')
            page.set_viewport_size({'width': 390, 'height': 844})
            layout = page.evaluate("""() => {
              const shell = document.querySelector('.shell');
              const roster = document.querySelector('.roster-shell');
              const table = document.querySelector('.roster-list-table');
              window.scrollTo(1000, 0);
              const viewportScrollX = window.scrollX;
              window.scrollTo(0, 0);
              return {
                viewportWidth: window.innerWidth,
                shellWidth: shell.getBoundingClientRect().width,
                rosterClientWidth: roster.clientWidth,
                rosterScrollWidth: roster.scrollWidth,
                tableClientWidth: table.clientWidth,
                tableScrollWidth: table.scrollWidth,
                viewportScrollX,
              };
            }""")
            assert layout['shellWidth'] <= layout['viewportWidth'], layout
            assert layout['rosterScrollWidth'] <= layout['rosterClientWidth'], layout
            assert layout['viewportScrollX'] == 0, layout
            assert layout['tableScrollWidth'] >= layout['tableClientWidth'], layout

            def select(rid):
                page.locator('[data-roster-select-toggle]').click()
                page.locator(f'[data-roster-select-row][value="{rid}"]').check()
                page.locator('[data-roster-selection-menu-toggle]').click()
                assert page.locator('#rosterSelectionMenu').is_visible()

            select(ids[0])
            page.locator('[data-roster-edit-work-mode-selected]').click()
            work_mode_modal = page.locator('#rosterBulkWorkModeModal')
            work_mode_modal.wait_for(state='visible')
            assert '1 roster dipilih' in work_mode_modal.inner_text()
            page.locator('#roster-bulk-work-mode').select_option(label='Remote')
            with page.expect_navigation():
                page.locator('[data-roster-bulk-work-mode-submit]').click()
            page.reload()
            conn = presensi._db_connect()
            assert conn.execute('SELECT work_mode FROM employee_rosters WHERE id=?', (ids[0],)).fetchone()[0] == 'REMOTE'
            conn.close()
            select(ids[0])
            page.locator('[data-roster-copy-selected]').click()
            page.locator('#copy-target-from').fill('2026-10-10')
            page.locator('#rosterCopyTargetModal button[type=submit]').click()
            progress = page.locator('#rosterCopyProgressModal')
            progress.locator('[data-roster-copy-progress-actions]').wait_for(state='visible')
            from playwright.sync_api import expect
            expect(progress.locator('[data-roster-copy-progress-status]')).to_contain_text('berhasil', timeout=60000)
            with page.expect_navigation():
                progress.locator('[data-roster-copy-progress-dismiss]').click()
            conn = presensi._db_connect()
            assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE roster_date='2026-10-10' AND source='copy'").fetchone()[0] == 1
            conn.close()
            page.goto(daily.replace('/rosters/table', '/rosters'))
            assert page.locator('.roster-matrix-table').count() == 1
            assert page.locator('.roster-list-table').count() == 0
            page.goto(daily)
            select(ids[0])
            page.once('dialog', lambda dialog: dialog.accept())
            with page.expect_navigation():
                page.locator('[data-roster-delete-selected]').click()
            page.goto(daily)
            page.reload()
            assert page.locator(f'[data-roster-select-row][value="{ids[0]}"]').count() == 0
            assert page.locator('.roster-list-table tbody tr').count() == 2
            select(ids[1])
            page.once('dialog', lambda dialog: dialog.accept())
            with page.expect_navigation():
                page.locator('[data-roster-lock-selected]').click()
            page.goto(daily)
            page.reload()
            conn = presensi._db_connect()
            assert conn.execute('SELECT locked_at FROM employee_rosters WHERE id=?', (ids[1],)).fetchone()[0]
            assert not conn.execute('SELECT locked_at FROM employee_rosters WHERE id=?', (ids[2],)).fetchone()[0]
            conn.close()
            assert page.locator('.roster-lock-action.is-published').count() == 1
            assert not errors
            browser.close()
    finally:
        server.stop()


def test_daily_bulk_delete_keeps_final_and_rejects_foreign_scope(r1b_db):
    from werkzeug.datastructures import MultiDict
    from tests.test_shift_employee_canonical_r1b import _actor
    from tests.test_shift_rotation_routes_rcr3a import _login

    ids = _sources()
    actor = _actor()
    actor.id = 91400
    presensi._publish_employee_rosters(
        tenant_id=91000, site_id=91200, employee_user_id=91400,
        date_from='2026-09-01', date_to='2026-09-01', actor=actor,
    )
    form = MultiDict({'month': '2026-09', 'site_id': '91200', 'return_roster_tab': 'daily', 'bulk_action': 'delete'})
    form.setlist('roster_ids', [str(ids[0]), str(ids[1])])
    _enable_http_actor()
    with _flask_app().test_client() as client:
        _login(client)
        assert client.post('/dashboard/admin/rosters/selected-action', data=form).status_code == 403
        form['csrf_token'] = 'csrf-rcr3a'
        form['site_id'] = '92200'
        response = client.post('/dashboard/admin/rosters/selected-action', data=form)
        assert response.status_code == 302
        conn = presensi._db_connect()
        assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 3
        conn.close()
        form['site_id'] = '91200'
        response = client.post('/dashboard/admin/rosters/selected-action', data=form)
        assert 'roster_tab=daily' in response.location and 'site_id=91200' in response.location
    conn = presensi._db_connect()
    assert [row[0] for row in conn.execute('SELECT id FROM employee_rosters ORDER BY id')] == [ids[0], ids[2]]
    assert conn.execute('SELECT locked_at FROM employee_rosters WHERE id=?', (ids[0],)).fetchone()[0]
    conn.execute("UPDATE employee_rosters SET source='rotation_template' WHERE id=?", (ids[2],))
    conn.commit()
    conn.close()
    with _flask_app().test_client() as client:
        _login(client)
        daily = client.get('/dashboard/admin/rosters/table?roster_tab=daily&month=2026-09&site_id=91200').get_data(as_text=True)
        global_list = client.get('/dashboard/admin/rosters?roster_tab=list&month=2026-09&site_id=91200').get_data(as_text=True)
    selection = f'data-roster-select-row value="{ids[2]}"'
    assert selection in daily
    assert selection in global_list


def test_bulk_edit_work_mode_updates_only_mutable_selected_rosters(r1b_db):
    from tests.test_shift_employee_canonical_r1b import _actor
    from tests.test_shift_rotation_routes_rcr3a import _login

    ids = _sources()
    actor = _actor()
    actor.id = 91400
    presensi._publish_employee_rosters(
        tenant_id=91000, site_id=91200, employee_user_id=91400,
        date_from='2026-09-02', date_to='2026-09-02', actor=actor,
    )
    conn = presensi._db_connect()
    remote_id = conn.execute(
        "SELECT id FROM work_mode_policies WHERE tenant_id IS NULL AND key='REMOTE'"
    ).fetchone()[0]
    conn.execute("UPDATE employee_rosters SET source='rotation_template', notes='Keep source' WHERE id=?", (ids[0],))
    conn.commit()
    before = dict(conn.execute('SELECT * FROM employee_rosters WHERE id=?', (ids[0],)).fetchone())
    conn.close()

    form = MultiDict({
        'csrf_token': 'csrf-rcr3a', 'month': '2026-09', 'site_id': '91200',
        'return_roster_tab': 'daily', 'bulk_action': 'edit_work_mode',
        'work_mode_policy_id': str(remote_id),
    })
    form.setlist('roster_ids', [str(value) for value in ids])
    _enable_http_actor()
    with _flask_app().test_client() as client:
        _login(client)
        response = client.post('/dashboard/admin/rosters/selected-action', data=form, follow_redirects=True)
        html = response.get_data(as_text=True)
        assert response.status_code == 200
        assert 'Bulk Edit Work Mode: 2 dari 3 roster berhasil diproses.' in html
        assert '1 dilewati' in html
        assert 'Edit Work Mode' in html

    conn = presensi._db_connect()
    edited = dict(conn.execute('SELECT * FROM employee_rosters WHERE id=?', (ids[0],)).fetchone())
    assert edited['work_mode_policy_id'] == remote_id
    assert edited['work_mode'] == 'REMOTE'
    assert json.loads(edited['work_mode_policy_snapshot'])['requires_site_geofence'] == 0
    assert edited['source'] == before['source']
    assert edited['shift_id'] == before['shift_id']
    assert edited['notes'] == before['notes']
    assert conn.execute('SELECT work_mode FROM employee_rosters WHERE id=?', (ids[1],)).fetchone()[0] == 'ONSITE'
    assert conn.execute('SELECT work_mode FROM employee_rosters WHERE id=?', (ids[2],)).fetchone()[0] == 'REMOTE'
    conn.close()


def test_bulk_edit_work_mode_rejects_wrong_scope_and_policy_before_writes(r1b_db):
    from tests.test_shift_employee_canonical_r1b import _actor, _payload

    ids = _sources()
    foreign_id = presensi._upsert_employee_roster(
        _payload(employee_id=92300, tenant_id=92000, shift_id=92500,
                 date='2026-09-01', site_id=92200, client_id=92100), None,
    )
    conn = presensi._db_connect()
    remote_id = conn.execute(
        "SELECT id FROM work_mode_policies WHERE tenant_id IS NULL AND key='REMOTE'"
    ).fetchone()[0]
    conn.close()
    form = MultiDict({
        'month': '2026-09', 'site_id': '91200', 'bulk_action': 'edit_work_mode',
        'work_mode_policy_id': str(remote_id),
    })
    form.setlist('roster_ids', [str(ids[0]), str(foreign_id)])
    with pytest.raises(ValueError, match='scope filter'):
        presensi._roster_selected_action_from_form(form, _actor())
    form.setlist('roster_ids', [str(ids[0])])
    form['work_mode_policy_id'] = '999999'
    with pytest.raises(ValueError, match='tidak tersedia'):
        presensi._roster_selected_action_from_form(form, _actor())
    form['work_mode_policy_id'] = str(remote_id)
    form['list_date'] = '2026-09-02'
    with pytest.raises(ValueError, match='scope filter'):
        presensi._roster_selected_action_from_form(form, _actor())
    conn = presensi._db_connect()
    assert conn.execute('SELECT work_mode FROM employee_rosters WHERE id=?', (ids[0],)).fetchone()[0] == 'ONSITE'
    conn.close()
