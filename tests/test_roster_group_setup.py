import copy
import json
import uuid

import pytest
import app as presensi
from services.roster_group_setup import execute
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _apply_schema, _actor_a
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login, _app
from tests.test_outsource_enterprise_playwright_smoke import _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright


def payload():
    return {"request_key": uuid.uuid4().hex, "site_id": 91200, "name": "Site setup",
            "effective_from": "2026-09-01", "effective_to": "2026-09-08", "work_mode_policy_id": 1,
            "pattern": [{"shift_id": 91500, "days": 2}, {"shift_id": 91501, "days": 2}],
            "crews": [{"name": "Regu A", "phase_offset_days": 0, "leader_employee_id": 91300,
                       "members": [{"employee_id": 91300, "assignment_id": 91600}]}]}


def counts():
    conn = presensi._db_connect()
    try:
        return {table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] for table in
                ("shift_rotation_templates", "shift_rotation_template_days", "shift_crews", "shift_crew_memberships", "employee_rosters", "audit_logs")}
    finally:
        conn.close()


def run(p, **kw):
    return execute(presensi, p, _actor_a(), secret="test-secret", **kw)


def test_setup_atomic_preview_save_replay_and_generator(r1b_db):
    _apply_schema()
    before = counts()
    p = payload()
    preview = run(p)
    assert preview["cycle_days"] == 4
    assert [row["shifts"] for row in preview["matrix"]] == [["R1B Day"], ["R1B Day"], ["R1B Alt"], ["R1B Alt"]]
    assert preview["roster_preview"]["summary"]["would_create"] == 8
    assert counts() == before
    result = run(p, save=True, token=preview["preview_token"])
    after = counts()
    assert after["shift_rotation_templates"] == before["shift_rotation_templates"] + 1
    assert after["shift_crews"] == before["shift_crews"] + 1
    assert after["shift_crew_memberships"] == before["shift_crew_memberships"] + 1
    assert result["roster_count"] == 8
    assert after["employee_rosters"] == before["employee_rosters"] + 8
    assert run(p, save=True, token=preview["preview_token"])["replayed"]
    assert counts() == after
    conn = presensi._db_connect()
    try:
        member = conn.execute("SELECT * FROM shift_crew_memberships").fetchone()
        assert member["role"] == "leader"
        crew_id = member["crew_id"]
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    finally:
        conn.close()
    batch = presensi._shift_rotation_create_dry_run({"template_id": result["template_id"], "crew_ids": [crew_id], "date_from": "2026-09-01", "date_to": "2026-09-04", "work_mode_policy_id": 1}, _actor_a())
    presensi._shift_rotation_apply_batch(batch["batch_key"], batch["source_checksum"], _actor_a())
    assert counts()["employee_rosters"] == before["employee_rosters"] + 8


def test_setup_allows_crew_without_leader(r1b_db):
    _apply_schema()
    p = payload()
    p["crews"][0].pop("leader_employee_id")
    preview = run(p)
    assert preview["crews"][0]["member_details"][0]["leader"] is False
    run(p, save=True, token=preview["preview_token"])
    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT role FROM shift_crew_memberships").fetchone()["role"] == "member"
    finally:
        conn.close()


def test_setup_generates_only_from_later_assignment_start(r1b_db):
    _apply_schema()
    conn = presensi._db_connect()
    conn.execute("UPDATE assignments SET start_date='2026-09-04' WHERE id=91600")
    conn.commit()
    conn.close()
    p = payload()
    p['crews'][0]['members'][0]['effective_from'] = '2026-09-04'
    preview = run(p)
    assert preview['roster_preview']['summary']['would_create'] == 5
    run(p, save=True, token=preview['preview_token'])
    conn = presensi._db_connect()
    assert conn.execute('SELECT MIN(roster_date), MAX(roster_date), COUNT(*) FROM employee_rosters').fetchone()[:] == ('2026-09-04', '2026-09-08', 5)
    conn.close()


@pytest.mark.skipif(sync_playwright is None, reason='Playwright unavailable')
def test_setup_browser_includes_employee_starting_during_period(r1b_db):
    _apply_schema(); _enable_http_actor()
    conn = presensi._db_connect()
    conn.execute("UPDATE assignments SET start_date='2026-09-04', end_date='2026-09-08' WHERE id=91600")
    conn.commit(); conn.close()
    presensi._create_user(name='Group HR', email='group.midperiod@test.local', role='hr_superadmin',
                          password='secret123', tenant_id=91000, tier='enterprise')
    port = _free_port(); server = _ServerThread(_app(), port); server.start()
    base = f'http://127.0.0.1:{port}'
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base)
            _login_browser_context(context, base, 'group.midperiod@test.local')
            page = context.new_page()
            page.goto('/dashboard/admin/rosters/add?roster_tab=rotation&site_id=91200', wait_until='networkidle')
            form = page.locator('[data-roster-group-setup]')
            form.locator('#setup-start').fill('2026-09-01')
            form.locator('[data-existing-shift]').first.select_option('91500')
            form.locator('[data-phase]').first.select_option('0')
            member = form.locator('[data-member][data-employee-id="91300"]')
            assert member.count() == 1
            assert '2026-09-04' in member.locator('..').inner_text()
            member.check()
            row = member.locator('xpath=ancestor::*[@data-member-row]')
            assert row.locator('[data-member-start]').input_value() == '2026-09-04'
            assert row.locator('[data-member-end]').input_value() == '2026-09-08'
            form.get_by_role('button', name='Preview', exact=True).click()
            form.locator('[data-setup-result]').wait_for(state='visible')
            form.get_by_role('button', name='Konfirmasi & Terapkan Roster').click()
            page.wait_for_url('**/rosters?**', wait_until='networkidle')
            conn = presensi._db_connect()
            assert tuple(conn.execute('SELECT MIN(roster_date), MAX(roster_date), COUNT(*) FROM employee_rosters').fetchone()) == ('2026-09-04', '2026-09-08', 5)
            conn.close()
            browser.close()
    finally:
        server.stop()


def test_setup_creates_site_shifts_from_compact_entries(r1b_db):
    _apply_schema()
    p = payload()
    p["setup_shifts"] = [
        {"key": "setup-0", "name": "Setup Pagi", "start_time": "07:00", "end_time": "15:00", "grace_minutes": 10, "minimum_work_minutes": 420, "is_off_day": False, "duration_days": 1},
        {"key": "setup-1", "name": "Setup Off", "start_time": "", "end_time": "", "grace_minutes": 20, "minimum_work_minutes": 480, "is_off_day": True, "duration_days": 1},
    ]
    p["pattern"] = [{"shift_id": "setup-0", "days": 1}, {"shift_id": "setup-1", "days": 1}]
    before = counts()
    preview = run(p)
    assert [row["shifts"] for row in preview["matrix"]] == [["Setup Pagi"], ["Setup Off"]]
    assert counts() == before
    run(p, save=True, token=preview["preview_token"])
    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            "SELECT name, start_time, end_time, grace_minutes, minimum_work_minutes, is_off_day, scope_type, site_id FROM shifts WHERE name LIKE 'Setup %' ORDER BY name"
        ).fetchall()
        assert [tuple(row) for row in rows] == [
            ("Setup Off", "00:00", "00:00", 0, 0, 1, "SITE", 91200),
            ("Setup Pagi", "07:00", "15:00", 10, 420, 0, "SITE", 91200),
        ]
    finally:
        conn.close()


def test_setup_combines_saved_site_shifts_and_new_shift_without_recreating_saved(r1b_db):
    _apply_schema()
    p = payload()
    p["effective_from"] = "2026-10-16"
    p["effective_to"] = "2026-10-22"
    p["setup_shifts"] = [
        {"key": "setup-0", "name": "New Off", "start_time": "", "end_time": "",
         "grace_minutes": 0, "minimum_work_minutes": 0, "is_off_day": True, "duration_days": 2},
    ]
    p["pattern"] = [
        {"shift_id": 91500, "days": 2},
        {"shift_id": 91501, "days": 2},
        {"shift_id": "setup-0", "days": 2},
    ]
    before = counts()
    preview = run(p)
    assert preview["cycle_days"] == 6
    assert [row["shifts"][0] for row in preview["matrix"]] == [
        "R1B Day", "R1B Day", "R1B Alt", "R1B Alt", "New Off", "New Off",
    ]
    assert counts() == before
    run(p, save=True, token=preview["preview_token"])
    conn = presensi._db_connect()
    try:
        created = conn.execute("SELECT code, site_id FROM shifts WHERE name='New Off'").fetchone()
        assert created["site_id"] == 91200
        assert len(created["code"]) == 2
        assert conn.execute("SELECT COUNT(*) FROM shifts WHERE id IN (91500,91501)").fetchone()[0] == 2
    finally:
        conn.close()


def test_setup_non_first_day_generates_through_day_before_same_date_next_month(r1b_db):
    _apply_schema()
    p = payload()
    p["effective_from"] = "2026-10-16"
    p.pop("effective_to")

    preview = run(p)

    assert preview["roster_preview"]["date_from"] == "2026-10-16"
    assert preview["roster_preview"]["date_to"] == "2026-11-15"
    assert preview["roster_preview"]["summary"]["would_create"] == 31
    assert preview["roster_preview"]["rows"][0]["roster_date"] == "2026-10-16"
    assert preview["roster_preview"]["rows"][-1]["roster_date"] == "2026-11-15"

    result = run(p, save=True, token=preview["preview_token"])
    assert result["roster_count"] == 31
    conn = presensi._db_connect()
    try:
        generated = conn.execute(
            "SELECT MIN(roster_date), MAX(roster_date), COUNT(*) "
            "FROM employee_rosters WHERE source_reference = ?",
            (f"group-setup:{p['request_key']}",),
        ).fetchone()
        assert tuple(generated) == ("2026-10-16", "2026-11-15", 31)
    finally:
        conn.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_setup_browser_selects_saved_site_shifts_for_pattern(r1b_db):
    _apply_schema()
    _enable_http_actor()
    presensi._create_user(name="Saved Shift HR", email="saved.shift@test.local",
                          role="hr_superadmin", password="secret123", tenant_id=91000,
                          client_id=91100, site_id=91200, tier="enterprise")
    app = _app(); port = _free_port(); server = _ServerThread(app, port); server.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base)
            _login_browser_context(context, base, "saved.shift@test.local")
            page = context.new_page()
            page.goto(base + "/dashboard/admin/rosters/add?roster_tab=rotation&site_id=91200&period_start=2026-10-01",
                      wait_until="networkidle")
            form = page.locator('[data-roster-group-setup]')
            assert page.get_by_role('button', name='Susun Pola Shift', exact=True).get_attribute('aria-expanded') == 'true'
            form.locator('#setup-start').fill('2026-10-16')
            form.locator('#setup-mode').select_option('1')
            form.locator('[data-existing-shift]').select_option('91500')
            form.locator('[data-setup-shift-duration]').fill('2')
            form.locator('[data-setup-shift-add]').click()
            form.locator('[data-existing-shift]').nth(1).select_option('91501')
            form.locator('[data-setup-shift-duration]').nth(1).fill('2')
            assert form.locator('[data-setup-cycle]').inner_text() == 'Total siklus: 4 hari'
            form.locator('[data-phase]').select_option('0')
            form.locator('[data-member][data-employee-id="91300"]').check()
            form.get_by_role('button', name='Preview', exact=True).click()
            form.locator('[data-setup-result]').wait_for(state='visible', timeout=15000)
            assert 'R1B Day' in form.locator('[data-setup-result]').inner_text()
            assert 'R1B Alt' in form.locator('[data-setup-result]').inner_text()
            assert form.locator('[data-setup-save]').is_enabled()
            browser.close()
    finally:
        server.stop()


def test_setup_rejects_invalid_scope_members_pattern_tamper_and_stale_data(r1b_db):
    _apply_schema()
    before = counts()
    cases = []
    wrong_client = presensi.User(id=91400, email="client@test.local", name="Scoped client", role="client_admin", tenant_id=91000, client_id=91101, tier="enterprise")
    with pytest.raises(ValueError, match="Client scope"):
        execute(presensi, payload(), wrong_client, secret="test-secret")
    assert counts() == before
    for field, value in (("site_id", 92200), ("work_mode_policy_id", 999999)):
        p = payload(); p[field] = value; cases.append(p)
    for shift in (92500, 90500, 91502):
        p = payload(); p["pattern"][0]["shift_id"] = shift; cases.append(p)
    p = payload(); p["pattern"][0]["days"] = 367; cases.append(p)
    p = payload(); p["crews"][0]["phase_offset_days"] = 4; cases.append(p)
    p = payload(); p["crews"][0]["leader_employee_id"] = 91301; cases.append(p)
    p = payload(); p["crews"][0]["members"][0]["effective_from"] = "2026-08-01"; cases.append(p)
    p = payload(); p["crews"].append(copy.deepcopy(p["crews"][0])); p["crews"][1]["name"] = "Regu B"; cases.append(p)
    for p in cases:
        with pytest.raises(ValueError): run(p)
        assert counts() == before
    p = payload(); preview = run(p)
    altered = copy.deepcopy(p); altered["name"] = "Changed"
    with pytest.raises(ValueError): run(altered, save=True, token=preview["preview_token"])
    with pytest.raises(ValueError): run(p, save=True, token="invalid")
    conn=presensi._db_connect()
    try:
        conn.execute("UPDATE assignments SET end_date='2026-09-02' WHERE id=91600"); conn.commit()
    finally: conn.close()
    with pytest.raises(ValueError, match="Assignment"): run(p, save=True, token=preview["preview_token"])
    assert counts() == before


def test_setup_http_permission_csrf_and_reload(r1b_db):
    _apply_schema(); _enable_http_actor(); app=_app()
    for endpoint in ("admin.roster_group_setup_preview", "admin.roster_group_setup_save"):
        assert presensi._permission_for_admin_endpoint(endpoint) == "manage_schedule"
        assert presensi._admin_endpoint_menu_key(endpoint) == "rosters"
    with app.test_client() as client:
        _login(client)
        base="/dashboard/admin/rosters/rotations/setup/"
        assert client.post(base+"preview", json={"setup":payload()}).status_code == 403
        assert client.get(base+"save").status_code == 405
        headers={"X-CSRF-Token":"csrf-rcr3a"}; p=payload()
        preview=client.post(base+"preview", json={"setup":p}, headers=headers)
        assert preview.status_code == 200, preview.get_data(as_text=True)
        saved=client.post(base+"save", json={"setup":p,"preview_token":preview.json["preview_token"]},headers=headers)
        assert saved.status_code == 200, saved.get_data(as_text=True)
        assert "month=2026-09" in saved.json["redirect_url"]
        assert "period_start" not in saved.json["redirect_url"]
        page=client.get(saved.json["redirect_url"])
        assert page.status_code == 200
        matrix_html = page.get_data(as_text=True)
        assert 'class="roster-matrix-table"' in matrix_html
        assert 'data-roster-group-setup' not in matrix_html
        html = client.get('/dashboard/admin/rosters/add?roster_tab=rotation&site_id=91200').get_data(as_text=True)
        assert 'data-roster-group-setup' in html
        assert 'data-group-shift-setup-toggle' in html
        assert 'data-tooltip="Susun Pola Shift"' in html
        assert 'aria-controls="groupShiftSetupContent" aria-expanded="true"' in html
        assert 'id="groupShiftSetupContent" data-group-shift-setup-content>' in html
        assert html.index('data-group-shift-setup-content') < html.index('id="setup-start"')
        assert 'class="rotation-setup-meta-grid"' in html
        assert 'class="roster-form-grid roster-daily-form-grid rotation-setup-meta-grid"' not in html
        assert 'class="form-row roster-create-date-row"><label class="label" for="setup-start">Tanggal Mulai</label>' in html
        assert 'Tanggal mulai berlaku' not in html
        assert 'Anggota mengikuti Assignment pada Site dan periode terpilih.' not in html
        setup_header = html.split('id="rotationSetupTitle"', 1)[1].split("</div>", 2)[0]
        assert 'data-modal-open="scheduledChangeModal"' not in setup_header
        table_page = client.get('/dashboard/admin/rosters/table?roster_tab=rotation&site_id=91200')
        assert table_page.status_code == 200
        list_header = table_page.get_data(as_text=True).split('class="roster-list-head"', 1)[1].split("</header>", 1)[0]
        assert 'data-modal-open="scheduledChangeModal"' in list_header
        assert 'data-modal-open="rotationHistoryModal"' in list_header
        assert 'data-setup-preview-modal' in html
        assert 'class="btn-row full rotation-setup-actions"' in html
        assert 'data-setup-preview>Preview</button>' in html
        assert 'Konfirmasi &amp; Terapkan Roster' in html
        assert '>Simpan Setup</button>' not in html
        _login(client, user_id=91401, role="employee")
        denied=client.post(base+"preview",json={"setup":payload()},headers=headers)
        assert denied.status_code == 302
        assert "/dashboard/pegawai" in denied.headers["Location"]
        _enable_http_actor(user_id=92400, tenant_id=92000)
        _login(client, user_id=92400, tenant_id=92000)
        denied=client.post(base+"preview",json={"setup":payload()},headers=headers)
        assert denied.status_code == 422
        assert 'tenant' in denied.json['message']


def test_roster_methods_share_one_result_list(r1b_db):
    _apply_schema()
    _enable_http_actor()
    common = {
        "tenant_id": 91000, "employee_id": 91300, "employee_user_id": 91400,
        "assignment_id": 91600, "client_id": 91100, "site_id": 91200,
        "shift_id": 91500, "work_mode_policy_id": 1, "work_mode": "ONSITE",
        "status": "scheduled", "created_by_user_id": 91400, "updated_by_user_id": 91400,
    }
    presensi._upsert_employee_roster({**common, "roster_date": "2026-09-05", "source": "manual"}, _actor_a())
    presensi._upsert_employee_roster({**common, "roster_date": "2026-09-06", "source": "rotation_template"}, _actor_a())
    app = _app()
    with app.test_client() as client:
        _login(client)
        unfiltered = client.get("/dashboard/admin/rosters")
        matrix = client.get("/dashboard/admin/rosters?roster_tab=daily&site_id=91200&month=2026-09").get_data(as_text=True)
        daily = client.get("/dashboard/admin/rosters/table?roster_tab=daily&site_id=91200&month=2026-09").get_data(as_text=True)
        group = client.get("/dashboard/admin/rosters/table?roster_tab=rotation&site_id=91200&month=2026-09").get_data(as_text=True)
    assert unfiltered.status_code == 200
    assert 'action="/dashboard/admin/rosters"' in unfiltered.get_data(as_text=True)
    assert 'Daftar Hasil Roster' not in matrix
    assert 'class="roster-matrix-table"' in matrix
    assert 'class="table-wrap roster-list-table"' not in matrix
    for html in (daily, group):
        assert "Daftar Hasil Roster" in html
        assert "05-09-2026" in html and "06-09-2026" in html
        assert html.count('class="roster-matrix-table"') == 0
        assert html.count('class="table-wrap roster-list-table"') == 1
        assert html.count('data-roster-workspace-filter>') == 1
        assert '>Add Roster</a>' in html
        assert '>Matriks Roster</a>' in html
        assert 'data-roster-method-switch="rotation"' not in html
    assert 'data-roster-method-switch="daily"' not in daily
    assert 'data-roster-method-switch="rotation"' not in group


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_setup_browser_site_preview_save_mobile_and_reload(r1b_db):
    _apply_schema(); _enable_http_actor()
    conn=presensi._db_connect()
    try:
        conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-07-01','ACTIVE',CURRENT_TIMESTAMP)")
        conn.commit()
    finally: conn.close()
    presensi._create_user(name="Setup HR", email="setup.browser@test.local", role="hr_superadmin", password="secret123", tenant_id=91000, client_id=91100, site_id=91200, tier="enterprise")
    app=_app(); port=_free_port(); server=_ServerThread(app,port); server.start(); base=f"http://127.0.0.1:{port}"
    errors=[]
    try:
        with sync_playwright() as playwright:
            browser=_launch_chromium(playwright)
            context=browser.new_context(base_url=base,viewport={"width":1440,"height":1000})
            _login_browser_context(context,base,"setup.browser@test.local")
            page=context.new_page(); page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base+"/dashboard/admin/rosters/add?roster_tab=rotation",wait_until="networkidle")
            form=page.locator('[data-roster-group-setup]')
            assert form.locator('.rotation-setup-fields').get_attribute('disabled') is not None
            page.locator('#roster-daily-project-filter').select_option('91200')
            page.wait_for_url('**site_id=91200*')
            page.wait_for_load_state('networkidle')
            form=page.locator('[data-roster-group-setup]')
            assert form.locator('#setup-site').input_value() == '91200'
            create_shift=page.get_by_role('button',name='Susun Pola Shift',exact=True)
            assert create_shift.get_attribute('aria-expanded') == 'true'
            form.locator('#setup-start').fill('2026-10-16')
            assert form.locator('#setup-name, #setup-end').count() == 0
            form.locator('#setup-mode').select_option('1')
            form.locator('[data-setup-shift-add]').click()
            form.locator('[data-setup-shift-name]').nth(0).fill('Browser Day')
            form.locator('[data-setup-shift-start]').nth(0).fill('07:00')
            form.locator('[data-setup-shift-end]').nth(0).fill('15:00')
            form.locator('[data-setup-shift-duration]').nth(0).fill('2')
            form.locator('[data-setup-shift-name]').nth(1).fill('Browser Night')
            form.locator('[data-setup-shift-start]').nth(1).fill('15:00')
            form.locator('[data-setup-shift-end]').nth(1).fill('23:00')
            form.locator('[data-setup-shift-duration]').nth(1).fill('2')
            form.locator('#setup-count').fill('2')
            form.locator('#setup-count').press('Tab')
            form.locator('[data-phase]').nth(0).select_option('0')
            form.locator('[data-phase]').nth(1).select_option('2')
            cards=form.locator('.rotation-setup-crew')
            cards.nth(0).locator('[data-member][data-employee-id="91300"]').check()
            cards.nth(0).locator('[data-leader]').select_option('91300')
            cards.nth(1).locator('[data-member][data-employee-id="91301"]').check()
            cards.nth(1).locator('[data-leader]').select_option('91301')
            before=counts()
            form.get_by_role('button',name='Preview',exact=True).click()
            form.locator('[data-setup-result]').wait_for(state='visible')
            assert counts() == before
            assert form.get_by_role('table',name='Preview tanggal dan regu').is_visible()
            page.screenshot(path=str(r1b_db.parent / 'roster-group-setup-desktop.png'), full_page=True)
            cards.nth(0).locator('[data-crew-name]').fill('Browser Regu A')
            assert form.get_by_role('button',name='Konfirmasi & Terapkan Roster',include_hidden=True).is_disabled()
            page.set_viewport_size({"width":390,"height":844})
            form.get_by_role('button',name='Preview',exact=True).click()
            form.locator('[data-setup-result]').wait_for(state='visible')
            assert page.evaluate('document.body.scrollWidth <= document.documentElement.clientWidth + 2')
            for control in form.locator('input:visible, select:visible, button:visible').all():
                box=control.bounding_box()
                assert box['x'] >= 0 and box['x']+box['width'] <= 392, control.evaluate('(el) => {const rows=[]; for(let p=el;p;p=p.parentElement) rows.push([p.className,p.getBoundingClientRect().width,getComputedStyle(p).minWidth]); return rows;}')
            page.screenshot(path=str(r1b_db.parent / 'roster-group-setup-mobile.png'), full_page=True)
            form.get_by_role('button',name='Konfirmasi & Terapkan Roster').click()
            page.wait_for_url('**list_month=2026-10**',wait_until='networkidle')
            assert 'month=2026-10' in page.url
            assert page.locator('.roster-matrix-table').is_visible()
            page.reload(wait_until='networkidle')
            page.get_by_role('link', name='Tabel Roster', exact=True).click()
            page.wait_for_load_state('networkidle')
            assert page.locator('.roster-list-panel').is_visible()
            page.get_by_role('link', name='Add Roster', exact=True).click()
            page.locator('[data-roster-method-switch="rotation"]').click()
            page.wait_for_load_state('networkidle')
            generated = page.locator('[data-rotation-preview-form]').first
            selected_template = generated.locator('[name="template_id"]').input_value()
            assert selected_template
            assert generated.locator('[name="crew_ids"]').input_value()
            conn = presensi._db_connect()
            try:
                saved = conn.execute('SELECT name, effective_to FROM shift_rotation_templates WHERE id=?', (selected_template,)).fetchone()
                assert tuple(saved) == ('R1B Site A — Rotasi', None)
            finally:
                conn.close()
            assert counts()['shift_rotation_templates'] == before['shift_rotation_templates']+1
            assert counts()['employee_rosters'] == before['employee_rosters']+62
            context.close(); browser.close()
    finally: server.stop()
    assert not errors


def test_setup_multiple_crews_phase_member_period_and_transaction_failure(r1b_db, monkeypatch):
    _apply_schema()
    conn=presensi._db_connect()
    try:
        conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-07-01','ACTIVE',CURRENT_TIMESTAMP)")
        conn.commit()
    finally: conn.close()
    p=payload(); p['crews'].append({'name':'Regu B','phase_offset_days':2,'leader_employee_id':91301,'members':[{'employee_id':91301,'assignment_id':91601,'effective_from':'2026-09-02','effective_to':'2026-09-06'}]})
    initial=counts(); preview=run(p)
    assert preview['matrix'][0]['shifts'] == ['R1B Day','R1B Alt']
    assert counts() == initial
    real=presensi._add_shift_crew_membership
    def fail_second(**kwargs):
        if kwargs['employee_id']==91301: raise ValueError('Injected second-member failure')
        return real(**kwargs)
    monkeypatch.setattr(presensi,'_add_shift_crew_membership',fail_second)
    with pytest.raises(ValueError,match='second-member'): run(p,save=True,token=preview['preview_token'])
    assert counts() == initial
    monkeypatch.setattr(presensi,'_add_shift_crew_membership',real)
    run(p,save=True,token=preview['preview_token'])
    assert counts()['shift_crews'] == initial['shift_crews']+2
    conn=presensi._db_connect()
    try:
        rows=conn.execute('SELECT effective_from,effective_to FROM shift_crew_memberships WHERE employee_id=91301').fetchall()
        assert [tuple(row) for row in rows] == [('2026-09-02','2026-09-06')]
    finally: conn.close()
