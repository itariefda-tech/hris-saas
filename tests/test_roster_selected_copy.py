import pytest
from werkzeug.datastructures import MultiDict
import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db, _actor, _payload
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.roster_browser_transport import buffer_roster_documents
from tests.test_outsource_enterprise_playwright_smoke import _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright


def _sources():
    return [presensi._upsert_employee_roster(_payload(date=date, site_id=91200, client_id=91100), _actor()) for date in ('2026-09-01','2026-09-02','2026-09-04')]


def _form(ids, **extra):
    form = MultiDict({'copy_mode':'selected','month':'2026-09','site_id':'91200','target_from':'2026-10-10',**extra})
    form.setlist('roster_ids',[str(value) for value in ids])
    return form


def test_copy_only_checked_rows_preserves_offsets_and_existing(r1b_db):
    ids = _sources()
    result=presensi._roster_copy_from_form(_form([ids[0],ids[2]]),_actor())
    assert result['processed']==2 and result['error_count']==0
    conn=presensi._db_connect()
    rows=conn.execute("SELECT roster_date,source,source_reference FROM employee_rosters WHERE roster_date LIKE '2026-10%' ORDER BY roster_date").fetchall()
    assert [tuple(row) for row in rows]==[('2026-10-10','copy',f'roster:{ids[0]}'),('2026-10-13','copy',f'roster:{ids[2]}')]
    before=[tuple(row) for row in conn.execute('SELECT * FROM employee_rosters ORDER BY id')];conn.close()
    with pytest.raises(ValueError, match='tanggal target.*kosong'):
        presensi._roster_copy_from_form(_form([ids[0],ids[2]]),_actor())
    conn=presensi._db_connect();assert [tuple(row) for row in conn.execute('SELECT * FROM employee_rosters ORDER BY id')]==before;conn.close()


@pytest.mark.parametrize('changes', [{'site_id':''},{'site_id':'92200'},{'month':'2026-08'},{'employee_user_id':'91401'},{'month':''}])
def test_selected_copy_rejects_missing_or_wrong_filter_before_writes(r1b_db, changes):
    ids=_sources()
    with pytest.raises(ValueError):presensi._roster_copy_from_form(_form(ids,**changes),_actor())
    conn=presensi._db_connect();assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0]==3;conn.close()


def test_selected_copy_foreign_ids_and_csrf(r1b_db):
    ids=_sources()
    foreign=presensi._upsert_employee_roster(_payload(employee_id=92300,tenant_id=92000,shift_id=92500,date='2026-09-01',site_id=92200,client_id=92100),None)
    with pytest.raises(ValueError,match='scope filter'):presensi._roster_copy_from_form(_form([ids[0],foreign]),_actor())
    _enable_http_actor()
    with _flask_app().test_client() as client:
        _login(client)
        assert client.post('/dashboard/admin/rosters/copy',data=_form(ids)).status_code==403
        response=client.post('/dashboard/admin/rosters/copy',data=_form([ids[0]],csrf_token='csrf-rcr3a'),headers={'X-Requested-With':'XMLHttpRequest'})
        assert response.status_code==200 and response.json['processed']==1


def test_selected_copy_requires_daily_source(r1b_db):
    ids = _sources()
    conn = presensi._db_connect()
    conn.execute("UPDATE employee_rosters SET source='rotation_template' WHERE id=?", (ids[0],))
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match='metode Harian'):
        presensi._roster_copy_from_form(_form([ids[0]]), _actor())
    conn = presensi._db_connect()
    assert conn.execute("SELECT COUNT(*) FROM employee_rosters WHERE roster_date LIKE '2026-10%'").fetchone()[0] == 0
    conn.close()


@pytest.mark.skipif(sync_playwright is None,reason='Playwright unavailable')
def test_selected_copy_browser_scope_actions_modal_and_reload(r1b_db):
    ids=_sources();_enable_http_actor()
    presensi._create_user(name='Copy Admin',email='copy.selection@test.local',role='hr_superadmin',password='secret123',tenant_id=91000,tier='enterprise')
    port=_free_port();server=_ServerThread(_flask_app(),port);server.start();base=f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as pw:
            browser=_launch_chromium(pw);context=browser.new_context(base_url=base,viewport={'width':1360,'height':960})
            buffer_roster_documents(context)
            _login_browser_context(context,base,'copy.selection@test.local');page=context.new_page();errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto('/dashboard/admin/rosters?month=2026-09')
            toggle=page.locator('[data-roster-select-toggle]');assert toggle.is_disabled()
            assert page.locator('[data-roster-selection-menu-toggle]').is_hidden()
            assert page.locator('[data-roster-action-heading]').is_visible()
            assert page.locator('[data-roster-select-all-label]').is_hidden()
            page.locator('#roster-daily-project-filter').select_option('91200')
            page.wait_for_url('**site_id=91200*', wait_until='networkidle');assert toggle.is_enabled();toggle.click()
            assert page.locator('[data-roster-normal-actions]').first.is_hidden()
            assert page.locator('[data-roster-selection-menu-toggle]').is_visible()
            assert page.locator('[data-roster-action-heading]').is_hidden()
            all_box = page.locator('[data-roster-select-all]')
            all_box.check()
            assert page.locator('[data-roster-select-row]:checked').count() == 3
            page.locator(f'[data-roster-select-row][value="{ids[1]}"]').uncheck()
            assert all_box.evaluate('(el) => el.indeterminate')
            all_box.check()
            all_box.uncheck()
            assert page.locator('[data-roster-select-row]:checked').count() == 0
            for rid in [ids[0],ids[2]]:page.locator(f'[data-roster-select-row][value="{rid}"]').check()
            page.locator('[data-roster-selection-menu-toggle]').click();page.locator('[data-roster-copy-selected]').click()
            modal=page.locator('#rosterCopyTargetModal');modal.wait_for(state='visible')
            assert modal.evaluate("""(dialog) => {
              const panel = document.querySelector('.roster-period-matrix-panel');
              panel.scrollIntoView({block: 'center'});
              const rect = panel.getBoundingClientRect();
              const topElement = document.elementFromPoint(rect.left + 30, rect.top + 30);
              return topElement === dialog || dialog.contains(topElement);
            }""")
            page.locator('#copy-target-from').fill('2026-10-10');modal.locator('button[type=submit]').click()
            progress = page.locator('#rosterCopyProgressModal')
            progress.locator('[data-roster-copy-progress-actions]').wait_for(state='visible', timeout=60000)
            assert progress.is_visible()
            assert 'berhasil' in progress.locator('[data-roster-copy-progress-status]').inner_text()
            assert 'month=2026-09' in page.url
            assert page.locator('#roster-period-month').input_value() == '2026-09'
            progress.locator('[data-roster-copy-progress-close]').click()
            modal.wait_for(state='visible')
            assert modal.is_visible()
            assert modal.locator('[data-copy-selected-inputs] input[name="roster_ids"]').count() == 2
            with page.expect_navigation():
                modal.locator('[data-modal-close]').first.click()
            assert toggle.is_enabled()
            page.goto('/dashboard/admin/rosters?month=2026-09&site_id=91200')
            page.set_viewport_size({'width':390,'height':844});toggle.click()
            page.locator('[data-roster-select-row]').first.check();page.locator('[data-roster-selection-menu-toggle]').click()
            assert page.locator('#rosterSelectionMenu').is_visible()
            page.keyboard.press('Escape');assert page.locator('#rosterSelectionMenu').is_hidden()
            page.locator('#roster-period-month').evaluate("el => { el.value = '2026-08'; el.dispatchEvent(new Event('input', {bubbles:true})); }")
            assert toggle.is_disabled()
            assert page.locator('[data-roster-selection-menu-toggle]').is_hidden()
            assert page.locator('[data-roster-action-heading]').is_visible()
            assert page.locator('[data-roster-select-all-label]').is_hidden()
            assert page.locator('[data-roster-select-row]:checked').count()==0
            assert page.locator('[data-roster-normal-actions]').first.is_visible()
            page.locator('#roster-period-month').dispatch_event('change')
            page.wait_for_url('**month=2026-08*')
            assert page.locator('[data-roster-select-row]:checked').count() == 0
            assert not errors;browser.close()
    finally:server.stop()
