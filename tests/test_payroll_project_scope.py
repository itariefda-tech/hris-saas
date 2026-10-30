"""Global Payroll Project contracts against disposable canonical Payroll fixtures."""
from copy import deepcopy

import pytest
from werkzeug.exceptions import HTTPException

import app as p
_REAL_RESOLVE_PAY_CYCLE = p._resolve_pay_cycle
from services.payroll_design import design_contract
from tests.test_payroll_batch1_safety import payroll  # noqa: F401
from tests.test_payroll_workspace_browser import workspace_browser  # noqa: F401


@pytest.fixture
def projects(payroll):
    application, actor, pid, timesheet = payroll
    conn = p._db_connect()
    # create_app provisions another tenant's Head Office at 50301.
    conn.execute("""INSERT INTO sites (id, tenant_id, client_id, name, scope_type, is_internal)
                    VALUES (50311,50100,50200,'Synthetic HO','internal_ho',1)""")
    conn.execute("""INSERT INTO sites (id, tenant_id, client_id, name, scope_type, is_internal)
                    VALUES (50302,50100,50200,'Synthetic Customer B','customer',0)""")
    conn.commit(); conn.close()
    return application, actor, pid, timesheet


def request_scope(fixture, endpoint, path, *, method='GET', payload=None, **kwargs):
    application, actor, _, _ = fixture
    with application.test_request_context(path, method=method, json=payload):
        p.session['user'] = {'tenant_id': actor.tenant_id}
        try:
            response = application.view_functions[endpoint](**kwargs)
        except HTTPException as exc:
            response = exc
        return application.make_response(response)


def test_project_selects_preset_from_canonical_metadata_and_does_not_write(projects):
    conn = p._db_connect()
    before = {table: conn.execute(f'SELECT * FROM {table}').fetchall()
              for table in ('payroll', 'payroll_employee_profiles', 'assignments')}
    conn.execute("UPDATE sites SET name='Head Office Customer' WHERE id=50300")
    conn.commit()
    for site_id, preset in ((50300, 'OUTSOURCE'), (50311, 'HEAD_OFFICE')):
        path = f'/api/payroll/design-preview?site_id={site_id}'
        contract = request_scope(projects, 'payroll_design_preview', path)
        assert contract.status_code == 200
        data = contract.get_json()['data']
        assert data['project']['site_id'] == site_id and data['project']['preset'] == preset
        assert data['draft']['preset'] == preset
        preview = request_scope(projects, 'payroll_design_preview', path, method='POST', payload=data['draft'])
        assert preview.status_code == 200
        result = preview.get_json()['data']
        assert result['project'] == data['project']
        assert result['production_authorized'] is False
        assert all(row['final_net_pay'] is None for row in result['calendars'])
        mismatch = deepcopy(design_contract()['presets']['HEAD_OFFICE' if preset == 'OUTSOURCE' else 'OUTSOURCE'])
        assert request_scope(projects, 'payroll_design_preview', path, method='POST', payload=mismatch).status_code == 409
    for table, rows in before.items():
        assert conn.execute(f'SELECT * FROM {table}').fetchall() == rows
    conn.close()


@pytest.mark.parametrize('endpoint,path', [
    ('payroll_design_preview', '/api/payroll/design-preview'),
    ('payroll_project_employees', '/api/payroll/project-employees?period=2026-07'),
    ('payroll_list', '/api/payroll/list?period=2026-07'),
    ('payroll_readiness', '/api/payroll/readiness/matrix?period_start=2026-07-18&period_end=2026-07-18&run_type=REGULAR'),
    ('admin.payroll', '/dashboard/admin/payroll'),
])
@pytest.mark.parametrize('site_id,expected', [('bad',400), ('-1',400), ('99999999999999999999999',400), ('99999',403)])
def test_invalid_or_unknown_project_never_widens_scope(projects, endpoint, path, site_id, expected):
    separator = '&' if '?' in path else '?'
    response = request_scope(projects, endpoint, f'{path}{separator}site_id={site_id}')
    assert response.status_code == expected


def historical_placement():
    conn = p._db_connect()
    conn.execute("UPDATE employees SET site_id=50311,is_active=0 WHERE id=50500")
    conn.execute("UPDATE users SET site_id=50311,branch_id=50311 WHERE id=50400")
    conn.execute("UPDATE assignments SET status='ENDED',end_date='2026-07-31' WHERE id=50700")
    conn.execute("""INSERT INTO assignments
        (id,tenant_id,employee_user_id,employee_id,client_id,site_id,start_date,status,created_at)
        VALUES (50701,50100,50400,50500,50200,50311,'2026-08-01','ACTIVE',?)""", (p._now_ts(),))
    conn.commit(); conn.close()


def test_employee_selector_and_profile_follow_dated_assignment_not_current_placement(projects):
    historical_placement()
    for period, site_id, expected in [('2026-07',50300,[50500]), ('2026-07',50311,[]),
                                       ('2026-08',50300,[]), ('2026-08',50311,[50500])]:
        response = request_scope(projects, 'payroll_project_employees',
            f'/api/payroll/project-employees?site_id={site_id}&period={period}')
        assert response.status_code == 200
        assert [row['id'] for row in response.get_json()['data']] == expected
    profile = '/api/payroll/profile?employee_email=stage5@test.local&period=2026-07'
    assert request_scope(projects, 'payroll_profile', profile+'&site_id=50300').status_code == 200
    assert request_scope(projects, 'payroll_profile', profile+'&site_id=50311').status_code == 403


def test_project_employee_period_uses_selected_site_cutoff(projects, monkeypatch):
    conn = p._db_connect()
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300")
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MONTH_END' WHERE id=50311")
    conn.commit(); conn.close()
    # Tenant default intentionally disagrees with the first selected Site.
    monkeypatch.setattr(p, '_payroll_cycle_cutoff_config',
                        lambda tenant_id: {'payroll_schedule':'MONTH_END'})

    mid_month = request_scope(projects, 'payroll_project_employees',
        '/api/payroll/project-employees?site_id=50300&period=2026-07').get_json()['meta']
    month_end = request_scope(projects, 'payroll_project_employees',
        '/api/payroll/project-employees?site_id=50311&period=2026-07').get_json()['meta']
    assert (mid_month['period_start'], mid_month['period_end'], mid_month['payroll_schedule']) == (
        '2026-06-16', '2026-07-15', 'MID_MONTH')
    assert (month_end['period_start'], month_end['period_end'], month_end['payroll_schedule']) == (
        '2026-07-01', '2026-07-31', 'MONTH_END')


def test_scoped_generate_keeps_official_authority_and_historical_site(projects):
    historical_placement()
    payload = {'employee_email':'stage5@test.local', 'period':'2026-07', 'salary_base':6000000}
    denied = request_scope(projects, 'payroll_generate', '/api/payroll/generate?site_id=50311', method='POST', payload=payload)
    assert denied.status_code == 403
    response = request_scope(projects, 'payroll_generate', '/api/payroll/generate?site_id=50300', method='POST', payload=payload)
    assert response.status_code == 200, response.get_data(as_text=True)
    record = response.get_json()['data']
    assert record['site_id'] == 50300
    assert record['official_calculation_source'] == 'approved_timesheet_and_overtime'
    assert record['breakdown']['overtime']['amount'] == pytest.approx(225000)


def test_generate_keeps_draft_success_when_secondary_profile_sync_fails(projects, monkeypatch, caplog):
    payload = {'employee_email':'stage5@test.local', 'period':'2026-07', 'salary_base':6000000}
    def fail_profile_sync(*_args, **_kwargs):
        raise RuntimeError('synthetic profile storage failure')
    monkeypatch.setattr(p, '_upsert_payroll_profile_for_employee', fail_profile_sync)

    first = request_scope(projects, 'payroll_generate', '/api/payroll/generate?site_id=50300',
        method='POST', payload=payload)
    assert first.status_code == 200, first.get_data(as_text=True)
    first_record = first.get_json()['data']
    assert first_record['status'] == 'draft'
    assert f"payroll_id={first_record['id']}" in caplog.text
    assert 'stage5@test.local' not in caplog.text

    # Retrying Generate upserts the same employee/period draft instead of duplicating it.
    second = request_scope(projects, 'payroll_generate', '/api/payroll/generate?site_id=50300',
        method='POST', payload=payload)
    assert second.status_code == 200, second.get_data(as_text=True)
    assert second.get_json()['data']['id'] == first_record['id']
    conn = p._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM payroll WHERE employee_email=? AND period=?",
            ('stage5@test.local', '2026-07')).fetchone()[0] == 1
    finally:
        conn.close()


def test_scoped_generate_rejects_mixed_site_source_period_without_rewriting_snapshot(projects):
    conn = p._db_connect()
    conn.execute("""INSERT INTO assignments
        (id,tenant_id,employee_user_id,employee_id,client_id,site_id,start_date,status,created_at)
        VALUES (50701,50100,50400,50500,50200,50311,'2026-07-18','ACTIVE',?)""", (p._now_ts(),))
    conn.commit(); conn.close()
    before = p._get_payroll_by_id(projects[2])
    response = request_scope(projects, 'payroll_generate', '/api/payroll/generate?site_id=50300',
        method='POST', payload={'employee_email':'stage5@test.local', 'period':'2026-07', 'salary_base':6000000})
    assert response.status_code == 403
    assert p._get_payroll_by_id(projects[2]) == before


def test_scoped_profile_cannot_write_another_project_or_conflicting_context(projects):
    before = p._get_payroll_profile_for_employee('stage5@test.local')
    payload = {'employee_email':'stage5@test.local', 'salary_base':1, 'period':'2026-07', 'site_id':50311}
    assert request_scope(projects, 'payroll_profile', '/api/payroll/profile', method='POST', payload=payload).status_code == 403
    assert request_scope(projects, 'payroll_profile', '/api/payroll/profile?site_id=50300', method='POST', payload=payload).status_code == 400
    assert p._get_payroll_profile_for_employee('stage5@test.local') == before


@pytest.mark.parametrize('changes', [
    {'salary_base': 0},
    {'salary_base': 'inf'},
    {'allowances': {'tetap': -1}},
    {'deductions': {'loan': 'invalid'}},
    {'tax_status': 'unsupported'},
])
def test_profile_save_rejects_values_generate_cannot_use(projects, changes):
    before = p._get_payroll_profile_for_employee('stage5@test.local')
    payload = {'employee_email': 'stage5@test.local', 'site_id': 50300,
               'period': '2026-07', 'salary_base': 6000000, **changes}
    response = request_scope(projects, 'payroll_profile', '/api/payroll/profile?site_id=50300',
                             method='POST', payload=payload)
    assert response.status_code == 400
    assert p._get_payroll_profile_for_employee('stage5@test.local') == before


@pytest.mark.parametrize('endpoint,method', [('payroll_detail','GET'), ('payroll_update','POST'), ('payroll_approve','POST')])
def test_record_actions_obey_selected_snapshot_project(projects, endpoint, method):
    pid = projects[2]
    before = p._get_payroll_by_id(pid)
    response = request_scope(projects, endpoint, f'/api/payroll/{pid}?site_id=50311', method=method, payroll_id=pid)
    assert response.status_code == 403
    assert p._get_payroll_by_id(pid) == before


def test_records_do_not_treat_legacy_branch_number_as_site_identity(projects):
    conn = p._db_connect()
    conn.execute('UPDATE payroll SET site_id=NULL,branch_id=50300 WHERE id=?', (projects[2],))
    conn.commit(); conn.close()
    response = request_scope(projects, 'payroll_list', '/api/payroll/list?site_id=50300&period=2026-07')
    assert response.status_code == 200
    assert response.get_json()['data'] == []


def test_missing_profile_does_not_load_last_input_from_another_project(projects):
    conn = p._db_connect()
    conn.execute("DELETE FROM payroll_employee_profiles WHERE employee_id=50500")
    conn.execute("UPDATE payroll SET site_id=50311,branch_id=50300 WHERE id=?", (projects[2],))
    conn.commit(); conn.close()
    response = request_scope(projects, 'payroll_profile',
        '/api/payroll/profile?site_id=50300&period=2026-07&employee_email=stage5@test.local')
    assert response.status_code == 200
    assert response.get_json()['data'] == {}


def test_cutoff_preserves_project_context_and_explicit_tenant_ownership(projects):
    application, actor, _, _ = projects
    with application.test_request_context('/dashboard/admin/payroll/settings/pay-cycle-cutoff', method='POST', data={
        'site_id':50300, 'payroll_schedule':'MID_MONTH', 'cutoff_day':15, 'cutoff_time':'23:59',
        'review_days':2, 'effective_from':'2026-01-01',
    }):
        p.session['user'] = {'tenant_id':actor.tenant_id}
        response = application.make_response(application.view_functions['admin.payroll_pay_cycle_cutoff_save']())
    assert response.status_code == 302
    assert 'site_id=50300' in response.location and 'payroll_tab=gmiSetup' in response.location
    assert p._payroll_cycle_cutoff_config(actor.tenant_id)['payroll_schedule'] == 'MID_MONTH'


def test_foreign_tenant_project_and_missing_permission_are_denied(projects, monkeypatch):
    conn = p._db_connect()
    conn.execute("INSERT INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (50999,'Foreign','foreign-project','outsourcing_workforce','active',?)", (p._now_ts(),))
    conn.execute("INSERT INTO sites (id,tenant_id,client_id,name) VALUES (50999,50999,50200,'Foreign')")
    conn.commit(); conn.close()
    for endpoint,path in [('payroll_design_preview','/api/payroll/design-preview'),
                          ('payroll_project_employees','/api/payroll/project-employees'),
                          ('payroll_list','/api/payroll/list')]:
        assert request_scope(projects, endpoint, path+'?site_id=50999').status_code == 403
    monkeypatch.setattr(p, '_tenant_user_has_permission', lambda *a: False)
    assert request_scope(projects, 'payroll_project_employees', '/api/payroll/project-employees?site_id=50300').status_code == 403


@pytest.fixture
def project_browser(projects, workspace_browser):
    return workspace_browser


def test_global_project_browser_unprepared_setup_sources_records_and_reload(project_browser, tmp_path):
    page, context, _, _ = project_browser
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&period=2026-07', wait_until='networkidle')
    assert page.locator('#pdForm').count() == 0
    assert page.locator('#pdProjectPolicyForm').is_hidden()
    assert 'Pilih satu Project' in page.locator('#pdPolicyMessage').inner_text()

    def select_project(site_id):
        with page.expect_navigation(wait_until='networkidle'):
            page.locator('#payrollProjectSelect').select_option(str(site_id))
        assert page.locator('#payrollProjectSelect').input_value() == str(site_id)
        assert page.locator('.payroll-scope-card').bounding_box()['y'] < page.locator('#gmiTabs').bounding_box()['y']

    select_project(50300)
    assert page.locator('#gmiDesign').is_visible()
    assert page.locator('#pdPreset, #siteSelect, #gmiSiteId').count() == 0
    # The legacy Employee earnings editor and workbook warning are absent; the
    # shared Project scope remains the only source of policy context.
    assert page.locator('#pdForm').count() == 0
    assert page.locator('#pdSetupScope').is_visible()
    assert page.locator('[data-pd-setup-scope="project"]').is_checked()
    assert page.locator('#payrollSetupScopeAlert').count() == 0
    select_project(50311)
    assert page.locator('#pdForm').count() == 0
    assert page.locator('#payrollSetupScopeAlert').count() == 0
    select_project(50300)
    assert page.locator('#pdForm').count() == 0

    for tab in ('gmiDesign', 'gmiReadiness', 'gmiRecords', 'gmiSetup'):
        page.locator(f'[data-gmi-tab={tab}]').click()
        assert page.locator('#'+tab).is_visible()
        assert page.locator('#payrollProjectSelect').input_value() == '50300'
        assert page.locator('.payroll-scope-card').is_visible()
        notice = page.locator('#payrollSetupScopeAlert')
        assert notice.count() == 0
        assert page.locator('.payroll-scope-card #payrollSetupScopeAlert, .payroll-scope-card .alert').count() == 0
    page.locator('#gmiTabDesign').click()
    assert page.locator('#payrollSetupCard').is_visible()
    page.locator('#pdContextPeriod').fill('2026-07')
    page.locator('[data-pd-setup-scope="employee"]').check()
    assert page.locator('#payrollSetupCard').is_hidden()
    page.locator('#pdScopeEmployeeSelect option[value="50500"]').wait_for(state='attached')
    assert page.locator('#employeeEmail').count() == 0
    with page.expect_response(lambda r: '/api/payroll/profile?' in r.url) as profile:
        page.locator('#pdScopeEmployeeSelect').select_option('50500')
    assert profile.value.status == 200 and 'site_id=50300' in profile.value.url
    assert page.locator('#payrollSetupCard').is_visible()
    page.locator('#salaryBase:enabled').wait_for()
    page.locator('#salaryBase').fill('6000000')
    with page.expect_response(lambda r: '/api/payroll/profile?site_id=50300' in r.url and r.request.method == 'POST') as saved:
        page.locator('#btnSavePayrollProfile').click()
    assert saved.value.status == 200, saved.value.text()
    with page.expect_response(lambda r: '/api/payroll/generate?site_id=50300' in r.url) as generated:
        page.locator('#btnGeneratePayroll').click()
    assert generated.value.status == 200, generated.value.text()
    assert generated.value.json()['data']['site_id'] == 50300
    assert generated.value.json()['data']['official_calculation_source'] == 'approved_timesheet_and_overtime'
    page.locator('#payrollDetailModal.show').wait_for()
    page.locator('#btnCloseDetail').click()

    page.locator('#gmiTabReadiness').click()
    page.locator('#gmiPeriodStart').fill('2026-07-18'); page.locator('#gmiPeriodEnd').fill('2026-07-18')
    with page.expect_response(lambda r: '/api/payroll/readiness/matrix?' in r.url) as matrix:
        page.locator('#gmiFilter [type=submit]').click()
    assert matrix.value.status == 200 and 'site_id=50300' in matrix.value.url
    page.locator('#gmiRows button').first.wait_for()
    select_project(50311)
    assert page.locator('#gmiReadiness').is_visible()
    assert page.locator('#gmiRows button').count() == 0
    assert page.locator('#gmiFilter [name=site_id]').input_value() == '50311'
    page.reload(wait_until='networkidle')
    assert page.locator('#gmiReadiness').is_visible() and page.locator('#payrollProjectSelect').input_value() == '50311'
    page.locator('#gmiTabRecords').click()
    page.wait_for_function("document.querySelector('#payrollRows').textContent.includes('No payroll records')")
    select_project(50300)
    page.locator('#payrollRows button').first.wait_for()
    assert 'Stage5 Worker' in page.locator('#payrollRows').inner_text()
    for theme in ('light', 'dark'):
        page.evaluate('theme => document.documentElement.dataset.theme=theme', theme)
        page.screenshot(path=str(tmp_path / f'payroll-project-{theme}.png'), full_page=True)
        page.set_viewport_size({'width':390, 'height':844})
        overflow = page.evaluate("""() => ({width:document.documentElement.scrollWidth,
            nodes:[...document.querySelectorAll('body *')].filter(el=>{
              const rect=el.getBoundingClientRect();
              return rect.width>0 && rect.right>window.innerWidth+1 && getComputedStyle(el).visibility!=='hidden';
            }).slice(0,8).map(el=>({tag:el.tagName,id:el.id,className:String(el.className).slice(0,100),right:Math.round(el.getBoundingClientRect().right)}))})""")
        assert overflow['width'] <= page.evaluate('window.innerWidth'), overflow
        assert page.locator('#payrollProjectSelect').is_visible()
        for selector in ('#workforceScopeSelect', '#statusSelect', '#payrollKpis'):
            assert page.locator(selector).evaluate('(el) => el.getBoundingClientRect().right <= window.innerWidth')
        assert page.locator('.payroll-output-card .table-wrap').evaluate('(el) => el.scrollWidth > el.clientWidth')
        page.screenshot(path=str(tmp_path / f'payroll-project-{theme}-mobile.png'), full_page=True)
        page.set_viewport_size({'width':1440, 'height':1000})

    # Scope and active panel must be correct before deferred JS executes.
    no_js = context.browser.new_context(base_url=context.pages[0].url.split('/dashboard')[0], java_script_enabled=False)
    no_js.add_cookies(context.cookies())
    static_page = no_js.new_page()
    static_page.goto('/dashboard/admin/payroll?payroll_tab=gmiSetup&site_id=50311')
    assert static_page.locator('#payrollProjectSelect').input_value() == '50311'
    assert static_page.locator('#gmiSetup').is_visible() and static_page.locator('#gmiStart').is_hidden()
    assert static_page.locator('#gmiTabSetup').get_attribute('aria-selected') == 'true'
    no_js.close()


def test_payroll_generate_uses_selected_site_cutoff_end_to_end(projects, monkeypatch):
    """PAY-01 regression: Tenant default MONTH_END + selected Site MID_MONTH.
    Validates that scoped resolver, authority, and generate use Site MID_MONTH
    boundaries while unscoped resolution retains tenant MONTH_END.
    """
    application, actor, _, _ = projects
    # Exercise the real resolver, independent of other test monkeypatches.
    monkeypatch.setattr(p, "_resolve_pay_cycle", _REAL_RESOLVE_PAY_CYCLE)

    conn = p._db_connect()
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300")
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MONTH_END' WHERE id=50311")
    # Ensure employee 50500 has assignment on site 50300 spanning April-May 2026
    conn.execute("""UPDATE assignments
                    SET start_date='2026-01-01', end_date=NULL, status='ACTIVE', site_id=50300
                    WHERE employee_id=50500""")
    conn.commit()
    conn.close()

    # Tenant default is MONTH_END
    monkeypatch.setattr(
        p,
        "_payroll_cycle_cutoff_config",
        lambda tenant_id: {
            "payroll_schedule": "MONTH_END",
            "cutoff_day": 0,
            "cutoff_time": "23:59",
            "review_days": 0,
        },
    )

    # 1. Unscoped resolver must use tenant default (MONTH_END: 2026-05-01 to 2026-05-31)
    unscoped_cycle = p._resolve_pay_cycle("stage5@test.local", "2026-05")
    assert unscoped_cycle["payroll_schedule"] == "MONTH_END"
    assert unscoped_cycle["period_start"] == "2026-05-01"
    assert unscoped_cycle["period_end"] == "2026-05-31"

    # 2. Scoped resolver with site 50300 must use site MID_MONTH (2026-04-16 to 2026-05-15)
    scoped_cycle = p._resolve_pay_cycle("stage5@test.local", "2026-05", site_id=50300)
    assert scoped_cycle["payroll_schedule"] == "MID_MONTH"
    assert scoped_cycle["period_start"] == "2026-04-16"
    assert scoped_cycle["period_end"] == "2026-05-15"
    assert scoped_cycle["site_id"] == 50300

    # 3. Scoped resolver with site 50311 must use site MONTH_END (2026-05-01 to 2026-05-31)
    month_cycle = p._resolve_pay_cycle("stage5@test.local", "2026-05", site_id=50311)
    assert month_cycle["payroll_schedule"] == "MONTH_END"
    assert month_cycle["period_start"] == "2026-05-01"
    assert month_cycle["period_end"] == "2026-05-31"

    # 4. Fixture canonical approved & locked Timesheet plus Overtime lock for 16-15.
    import json
    now = p._now_ts()
    conn = p._db_connect()
    p._ensure_timesheet_schema(conn)
    p._ensure_overtime_schema(conn)
    timesheet_key = "canonical-test:50500:2026-04-16:2026-05-15"
    conn.execute(
        """
        INSERT INTO timesheets (
            timesheet_key, timesheet_version, contract_version, tenant_id,
            employee_id, employee_user_id, employee_email, client_id, site_id,
            period_start, period_end, status, attendance_calculation_version,
            summary_json, source_calculation_ids_json, is_active,
            submitted_at, approved_at, locked_at, created_at, updated_at
        ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?, ?, '[]', 1,
                  ?, ?, ?, ?, ?)
        """,
        (
            timesheet_key,
            p.TIMESHEET_VERSION,
            50100,
            50500,
            50400,
            "stage5@test.local",
            50200,
            50300,
            "2026-04-16",
            "2026-05-15",
            p.ATTENDANCE_CALCULATION_VERSION,
            json.dumps({
                "attendance_days": 21,
                "present_days": 21,
                "scheduled_work_days": 21,
                "absent_days": 0,
                "late_days": 0,
                "under_minimum_work_days": 0,
                "off_days": 4,
                "net_work_minutes": 10080,
            }),
            now,
            now,
            now,
            now,
            now,
        ),
    )
    timesheet_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
    conn.execute(
        """
        INSERT INTO overtime_period_locks (
            timesheet_id, tenant_id, employee_id, period_start, period_end,
            lock_version, status, is_active, reason, locked_at, created_at
        ) VALUES (?, ?, ?, ?, ?, 1, 'locked', 1, 'Payroll cut-off.', ?, ?)
        """,
        (timesheet_id, 50100, 50500, "2026-04-16", "2026-05-15", now, now),
    )
    conn.commit()
    conn.close()

    # 5. _canonical_payroll_authority with site_id=50300 must find the MID_MONTH timesheet
    authority = p._canonical_payroll_authority(
        50500, "stage5@test.local", "2026-05", actor=actor, site_id=50300
    )
    assert authority["timesheet_id"] == timesheet_id
    assert authority["period_start"] == "2026-04-16"
    assert authority["period_end"] == "2026-05-15"

    # The same date window on a different Site must not authorize this Project run.
    conn = p._db_connect()
    conn.execute("UPDATE timesheets SET site_id=50311 WHERE id=?", (timesheet_id,))
    conn.commit()
    conn.close()
    with pytest.raises(ValueError, match="approved_timesheet_required_for_payroll"):
        p._canonical_payroll_authority(
            50500, "stage5@test.local", "2026-05", actor=actor, site_id=50300
        )
    conn = p._db_connect()
    conn.execute("UPDATE timesheets SET site_id=50300 WHERE id=?", (timesheet_id,))
    conn.commit()
    conn.close()

    # Without site_id, _canonical_payroll_authority looks for MONTH_END (May 1-31) and fails
    with pytest.raises(ValueError, match="approved_timesheet_required_for_payroll"):
        p._canonical_payroll_authority(
            50500, "stage5@test.local", "2026-05", actor=actor
        )

    # 6. Generate with site_id=50300 creates MID_MONTH payroll record
    payload = {
        "employee_email": "stage5@test.local",
        "period": "2026-05",
        "salary_base": 5500000,
    }
    response = request_scope(
        projects,
        "payroll_generate",
        "/api/payroll/generate?site_id=50300",
        method="POST",
        payload=payload,
    )
    assert response.status_code == 200, response.get_data(as_text=True)
    record = response.get_json()["data"]
    assert record["site_id"] == 50300
    assert record["payroll_schedule"] == "MID_MONTH"
    assert record["period_start"] == "2026-04-16"
    assert record["period_end"] == "2026-05-15"


def test_pay_cycle_rejects_missing_or_foreign_project_instead_of_tenant_fallback(projects, monkeypatch):
    monkeypatch.setattr(p, "_resolve_pay_cycle", _REAL_RESOLVE_PAY_CYCLE)
    conn = p._db_connect()
    conn.execute("INSERT INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (50999,'Foreign','foreign-cutoff','outsourcing_workforce','active',?)", (p._now_ts(),))
    conn.execute("INSERT INTO sites (id,tenant_id,client_id,name,payroll_cutoff_scheme) VALUES (50999,50999,50200,'Foreign','MONTH_END')")
    conn.commit()
    conn.close()

    with pytest.raises(ValueError, match="payroll_site_not_found"):
        p._resolve_pay_cycle("stage5@test.local", "2026-05", site_id=987654321)
    with pytest.raises(ValueError, match="payroll_site_tenant_mismatch"):
        p._resolve_pay_cycle("stage5@test.local", "2026-05", site_id=50999)


def test_exclusive_project_generate_rejects_overlapping_cross_site_assignment(projects, monkeypatch):
    application, actor, _, _ = projects
    conn = p._db_connect()
    conn.execute("UPDATE assignments SET site_id=50300, start_date='2026-01-01', end_date=NULL, status='ACTIVE' WHERE id=50700")
    conn.execute("""INSERT INTO assignments
        (id,tenant_id,employee_user_id,employee_id,client_id,site_id,start_date,end_date,status,created_at)
        VALUES (50702,50100,50400,50500,50200,50311,'2026-04-16','2026-05-15','ACTIVE',?)""",
        (p._now_ts(),))
    conn.commit()
    conn.close()
    selected_site = p._payroll_selected_project(actor, 50300)
    monkeypatch.setattr(p, '_resolve_pay_cycle', lambda *args, **kwargs: {
        'period_start':'2026-04-16', 'period_end':'2026-05-15'
    })
    with pytest.raises(HTTPException) as error:
        p._payroll_require_project_employee(
            actor, selected_site, "stage5@test.local", "2026-05", exclusive=True
        )
    assert error.value.code == 403
