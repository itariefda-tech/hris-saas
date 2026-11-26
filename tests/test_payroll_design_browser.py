"""Server configuration, retry and responsive UI against disposable PMR fixtures."""

import os

from pathlib import Path

import app as p

from tests.test_payroll_setup import payroll, pmr_setup  # noqa: F401

from tests.test_payroll_setup_configuration import configured_setup, rate_draft

from services.payroll_setup_configuration import SetupConfigurationService

from tests.test_payroll_workspace_browser import workspace_browser  # noqa: F401





def test_payroll_draft_source_labels_never_claim_approval():

    root = Path(p.__file__).resolve().parent

    for name in ('payroll_project_policy.js', 'payroll_setup_configuration.js'):

        source = (root / 'static/js' / name).read_text(encoding='utf-8')

        assert 'Sumber resmi / approved' not in source

        assert 'Sumber diusulkan / canonical' in source

    scope = (root / 'static/js/payroll_setup_scope.js').read_text(encoding='utf-8')

    assert "method: 'POST'" not in scope

    assert 'data-project-employees-endpoint' in (root / 'templates/dashboard/_payroll_design.html').read_text(encoding='utf-8')





def test_gmi_component_catalog_is_in_payroll_guide(configured_setup,workspace_browser):

    fixture,_,conn,_,_,_=configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.commit()

    page,_,_,_=workspace_browser

    page_errors=[]

    page.on('pageerror',lambda error: page_errors.append(str(error)))

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    assert page.locator('[data-pd-binder-tab]').count()==0

    assert page.locator('[data-pd-binder-tab="components"]').count()==0

    page.locator('#btnOpenPayrollGuide').click(force=True)

    guide=page.locator('#payrollWorkflowGuideModal')

    assert guide.get_attribute('aria-hidden')=='false',page_errors

    guide.wait_for(state='visible')

    assert guide.locator('#payrollGuideComponentGroup-earning').inner_text()=='Pendapatan (Earning)'

    assert guide.locator('#payrollGuideComponentGroup-benefit').inner_text()=='Benefit'

    assert guide.locator('#payrollGuideComponentGroup-deduction').inner_text()=='Potongan'

    assert guide.locator('.gmi-component-groups .gmi-component-item').count()==25

    assert '(2)' in guide.locator('.gmi-component-reference summary').inner_text()

    assert 'belum disahkan' in guide.locator('.payroll-guide-components').inner_text()
    assert guide.locator('.pd-policy-component-matrix').is_visible()
    assert guide.locator('.pd-policy-component-matrix thead th').all_inner_texts() == ['KOMPONEN', 'PENGGUNAAN']





def test_project_rate_read_model_is_site_scoped_and_feature_gated(configured_setup):

    fixture,source,conn,position_id,_,other_site=configured_setup

    application,actor,_,_=fixture

    rate_draft(fixture,source,conn,position_id,key='project-read-model-rate')

    def get(site_id):

        with application.test_request_context(f'/api/payroll/compensation/project-rates?site_id={site_id}&period=2026-07'):

            p.session['user']={'tenant_id':actor.tenant_id}

            return application.make_response(application.view_functions['payroll_compensation_project_rates']())

    project=get(50300)

    assert project.status_code==200

    assert project.headers['Cache-Control']=='no-store'

    assert project.get_json()['data']['rates'][0]['position_id']==position_id

    assert project.get_json()['data']['rates'][0]['lines'][0]['code']=='BASE'

    other=get(other_site)

    assert other.status_code==200 and other.get_json()['data']['rates']==[]

    application.config['PAYROLL_COMPENSATION_ENABLED']='0'

    disabled=get(50300)

    assert disabled.status_code==200

    assert disabled.get_json()['data']['available'] is False

    assert disabled.get_json()['data']['rates']==[]



def test_employee_rate_read_model_is_site_employee_and_period_scoped(configured_setup):

    fixture,source,conn,position_id,_,other_site=configured_setup

    application,actor,_,_=fixture

    created=rate_draft(fixture,source,conn,position_id,employee_id=50500,key='employee-read-model-rate')

    def get(site_id=50300,employee_id=50500,period='2026-07'):

        with application.test_request_context(f'/api/payroll/compensation/employee-rate?site_id={site_id}&employee_id={employee_id}&period={period}'):

            p.session['user']={'tenant_id':actor.tenant_id}

            return application.make_response(application.view_functions['payroll_compensation_employee_rate']())

    result=get()

    assert result.status_code==200,result.get_json()

    assert result.headers['Cache-Control']=='no-store'

    assert result.get_json()['data']['rate']['revision_id']==created['revision_id']

    assert result.get_json()['data']['rate']['status']=='DRAFT'

    assert {line['code'] for line in result.get_json()['data']['rate']['lines']}=={'BASE','FIX_OT'}

    assert get(employee_id=99999).status_code==404

    assert get(site_id=other_site).status_code==404



def test_employee_existing_earning_fields_save_compensation_draft(configured_setup,workspace_browser):

    fixture,_,conn,_,_,_=configured_setup

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    page.locator('[data-pd-setup-scope="bulk"]').check()

    with page.expect_response(lambda response:'/api/payroll/profile?' in response.url):
        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert page.locator('#pdEmployeeOvertimeDutyRow').is_visible()

    button=page.locator('#btnSaveEmployeeEarningDraft:enabled')

    button.wait_for()

    page.locator('#payrollFixOtEmployee').fill('500000')

    page.locator('#payrollThrEmployee').fill('250000')

    page.locator('#payrollOvertimeDutyRateEmployee').fill('75000')

    with page.expect_response(lambda response:'/api/payroll/compensation' in response.url and response.request.method=='POST') as saved:

        button.click()

    assert saved.value.status==200,saved.value.text()

    assert saved.value.json()['data']['status']=='DRAFT'

    row=conn.execute("SELECT r.record_type,r.site_id,r.employee_id,v.status FROM payroll_compensation_records r JOIN payroll_compensation_revisions v ON v.record_id=r.id WHERE r.tenant_id=50100 AND r.site_id=50300 AND r.employee_id=50500 AND r.record_type='EMPLOYEE_RATE'").fetchone()

    assert tuple(row)==('EMPLOYEE_RATE',50300,50500,'DRAFT')

    assert {r[0] for r in conn.execute('SELECT component_code FROM payroll_compensation_lines WHERE revision_id=?',(saved.value.json()['data']['revision_id'],))}=={'FIX_OT','THR','OVERTIME_DUTY_RATE'}
    assert conn.execute("SELECT unit FROM payroll_compensation_lines WHERE revision_id=? AND component_code='OVERTIME_DUTY_RATE'",(saved.value.json()['data']['revision_id'],)).fetchone()[0]=='DUTY'

    page.reload(wait_until='networkidle')

    page.locator('[data-pd-setup-scope="project"]').check()

    with page.expect_response(lambda response:'/api/payroll/project-employees?' in response.url):
        page.locator('[data-pd-setup-scope="bulk"]').check()

    with page.expect_response(lambda response:'/api/payroll/compensation/employee-rate?' in response.url):
        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert page.locator('#payrollFixOtEmployee').input_value()=='500000'

    assert page.locator('#payrollThrEmployee').input_value()=='250000'

    assert page.locator('#payrollOvertimeDutyRateEmployee').input_value()=='75000'


def test_v8_employee_base_is_manual_or_explicit_position_template(configured_setup, workspace_browser):
    fixture, source, conn, position_id, _, _ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.execute('UPDATE assignments SET position_id=? WHERE tenant_id=50100 AND employee_id=50501', (position_id,))
    conn.commit()
    baseline = rate_draft(fixture, source, conn, position_id, key='v8-position-baseline')
    page, _, _, _ = workspace_browser
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07', wait_until='networkidle')
    page.locator('[data-pd-setup-scope="bulk"]').check()
    page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()
    base = page.locator('#payrollBaseCompensationEmployee')
    base.wait_for(state='visible')
    assert base.input_value() == ''
    base.fill('4100000')
    page.locator('#payrollDailyAllowanceEmployee').fill('300000')
    with page.expect_response(lambda response: '/api/payroll/compensation' in response.url and response.request.method == 'POST') as first:
        page.locator('#btnSaveEmployeeEarningDraft').click()
    assert first.value.status == 200, first.value.text()
    first_id = first.value.json()['data']['revision_id']

    page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50501"]').click()
    second_base = page.locator('#payrollBaseCompensationEmployee')
    assert second_base.input_value() == ''
    with page.expect_response(lambda response: '/api/payroll/compensation/project-rates?' in response.url) as default_rate:
        page.locator('#btnUsePositionBaseTemplate').click()
    assert default_rate.value.status == 200, default_rate.value.text()
    page.wait_for_function("document.querySelector('#payrollBaseCompensationEmployee').value === '3500000'")
    assert second_base.input_value() == '3500000'
    with page.expect_response(lambda response: '/api/payroll/compensation' in response.url and response.request.method == 'POST') as second:
        page.locator('#btnSaveEmployeeEarningDraft').click()
    assert second.value.status == 200, second.value.text()
    second_id = second.value.json()['data']['revision_id']
    assert first_id != second_id
    assert conn.execute("SELECT value_decimal FROM payroll_compensation_lines WHERE revision_id=? AND component_code='BASE'", (first_id,)).fetchone()[0] == '4100000'
    assert conn.execute("SELECT value_decimal FROM payroll_compensation_lines WHERE revision_id=? AND component_code='BASE'", (second_id,)).fetchone()[0] == '3500000'
    manifest = conn.execute('SELECT source_manifest_json FROM payroll_compensation_revisions WHERE id=?', (second_id,)).fetchone()[0]
    assert str(baseline['revision_id']) in manifest and 'EXPLICIT_POSITION_BASE_TEMPLATE' in manifest
    page.reload(wait_until='networkidle')
    page.locator('[data-pd-setup-scope="bulk"]').check()
    with page.expect_response(lambda response: '/api/payroll/compensation/employee-rate?' in response.url and 'employee_id=50501' in response.url):
        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50501"]').click()
    page.wait_for_function("document.querySelector('#payrollBaseCompensationEmployee').value === '3500000'")
    assert page.locator('#payrollBaseCompensationEmployee').input_value() == '3500000'


def test_official_bpjs_project_employee_save_reload_and_mobile(configured_setup, workspace_browser):
    from tests.test_payroll_bpjs import seed_finance
    _, _, conn, _, _, _ = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.commit()
    seed_finance(conn)
    page, _, _, _ = workspace_browser
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07', wait_until='networkidle')
    page.locator('#pdProjectPolicyForm').wait_for(state='visible')
    assert page.locator('#pdPolicyEvidenceCard, #pdPolicyBpjsPrograms').count() == 0
    page.locator('#pdBpjsRegion').fill('Wilayah fixture')
    page.locator('#pdBpjsMinimum').fill('5000000')
    page.locator('#pdBpjsMinimumRef').fill('Keputusan fixture 2026')
    page.locator('#pdBpjsNpp').fill('NPP-FIXTURE')
    page.locator('#pdBpjsRisk').select_option('LOW')
    with page.expect_response(lambda response: '/api/payroll/setup/policy?' in response.url and response.request.method == 'POST') as saved:
        page.locator('#pdPolicySave').click()
    assert saved.value.status == 200, saved.value.text()
    assert saved.value.json()['data']['state'] == 'DRAFT'
    assert saved.value.json()['data']['can_calculate_payroll'] is False
    assert saved.value.json()['data']['bpjs']['ready'] is True
    page.wait_for_function("document.querySelector('#pdBpjsState').textContent === 'Default Project tersimpan'")
    page.locator('[data-pd-setup-scope="bulk"]').check()
    with page.expect_response(lambda response: '/api/payroll/setup/policy?' in response.url and 'employee_id=50500' in response.url):
        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()
    page.locator('#pdBpjsHealthWage').wait_for(state='visible')
    assert page.locator('#pdBpjsHealthWage').input_value() == ''
    assert page.locator('#pdBpjsRisk').input_value() == 'LOW'
    assert '••••9999' in page.locator('#pdBpjsMembership').inner_text()
    assert page.locator('#pdBpjsFinanceLink').get_attribute('href').endswith('/employees/50500/payroll-finance')
    page.locator('#pdBpjsHealthWage').fill('15000000')
    page.locator('#pdBpjsTkWage').fill('15000000')
    for select in page.locator('[data-bpjs-participation]').all():
        select.select_option('ACTIVE')
    with page.expect_response(lambda response: '/api/payroll/setup/policy?' in response.url and response.request.method == 'POST') as employee_saved:
        page.locator('#pdPolicySave').click()
    assert employee_saved.value.status == 200, employee_saved.value.text()
    assert employee_saved.value.json()['data']['bpjs']['calculation']['employee_total'] == 530863
    page.wait_for_function("document.querySelector('#pdBpjsState').textContent === 'Siap dihitung'")
    assert '530.863' in page.locator('#pdBpjsResult').inner_text()
    page.reload(wait_until='networkidle')
    page.locator('[data-pd-setup-scope="bulk"]').check()
    with page.expect_response(lambda response: '/api/payroll/setup/policy?' in response.url and 'employee_id=50500' in response.url):
        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()
    page.wait_for_function("document.querySelector('#pdBpjsTkWage').value === '15000000'")
    assert '530.863' in page.locator('#pdBpjsResult').inner_text()
    artifacts=Path(p.__file__).parent / '.tmp-tests'
    artifacts.mkdir(exist_ok=True)
    page.wait_for_load_state('networkidle')
    for close in page.locator('[data-notification-close]').all():
        if close.is_visible(): close.click()
    notifications=page.locator('[data-floating-notifications] .floating-notification')
    if notifications.count(): notifications.last.wait_for(state='hidden')
    page.locator('#pdBpjsSetup').screenshot(path=str(artifacts/'payroll-bpjs-2026-desktop.png'))
    page.set_viewport_size({'width':390,'height':844})
    page.evaluate("document.documentElement.setAttribute('data-theme','dark')")
    page.locator('#pdBpjsSetup').screenshot(path=str(artifacts/'payroll-bpjs-2026-mobile.png'))
    geometry=page.locator('#pdBpjsSetup').evaluate('''el => { const rows=[]; for(let p=el;p;p=p.parentElement) {const s=getComputedStyle(p);rows.push([p.id,p.className,p.getBoundingClientRect().width,s.display,s.gridTemplateColumns,s.minWidth]);} return rows; }''')
    assert geometry[0][2] <= 390, geometry
    assert page.locator('.bpjs-setup__table').first.evaluate('(el) => el.scrollWidth > el.clientWidth')
    page.locator('#pdBpjsSetup').screenshot(path=str(artifacts/'payroll-bpjs-2026-mobile.png'))
    with page.expect_response(lambda response: '/api/payroll/setup/policy?' in response.url and 'employee_id=50501' in response.url):
        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50501"]').click()
    page.wait_for_function("document.querySelector('#pdBpjsTkWage').value === ''")
    assert '530.863' not in page.locator('#pdBpjsResult').inner_text()





def test_project_position_salary_draft_add_save_reload_and_scope(configured_setup,workspace_browser):

    fixture,_,conn,position_id,second_position_id,_=configured_setup

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    card=page.locator('#pdProjectRatesCard')

    card.wait_for(state='visible')

    assert page.locator('#payrollSetupCard [title="Komponen belum disahkan / orphan"]').count()==0

    assert page.locator('#pdProjectOvertimeHourlyCard, #pdProjectOvertimeDutyCard').count()==2

    assert page.locator('#pdProjectLessSalaryCard').count()==0

    assert page.locator('#pdProjectRatesStatusRow').is_visible()

    assert page.locator('#pdProjectRatesStatusRow').evaluate("el => Boolean(el.compareDocumentPosition(document.querySelector('#pdProjectThrCard')) & Node.DOCUMENT_POSITION_PRECEDING)")

    page.locator('#pdProjectRateAdd:enabled').wait_for()

    assert page.locator('#pdProjectLateDeductionRows [data-project-rate-value]').first.input_value()==''

    assert page.locator('#pdProjectAbsentDeductionRows [data-project-rate-value]').first.input_value()==''

    assert page.locator('#pdProjectRatesPeriod').inner_text()=='Berlaku 2026-07-01 — 2026-07-31'

    page.locator('#pdProjectRateAdd').click()

    row=page.locator('#pdProjectRateRows [data-project-rate-row]').last

    row.locator('[data-project-rate-position]').select_option(str(position_id))

    row.locator('[data-project-rate-base]').fill('3500000')

    hourly=page.locator('#pdProjectOvertimeHourlyRows [data-project-rate-row]').first
    hourly.locator('[data-project-rate-position]').select_option(str(position_id))
    hourly.locator('[data-project-rate-value]').fill('50000')
    duty=page.locator('#pdProjectOvertimeDutyRows [data-project-rate-row]').first
    duty.locator('[data-project-rate-position]').select_option(str(position_id))
    duty.locator('[data-project-rate-value]').fill('75000')

    with page.expect_response(lambda response:'/api/payroll/compensation' in response.url and response.request.method=='POST') as saved:

        page.locator('#btnSavePayrollProfile').click()

    assert saved.value.status==200,saved.value.text()

    assert saved.value.json()['data']['status']=='DRAFT'

    assert {item[0] for item in conn.execute("SELECT component_code FROM payroll_compensation_lines WHERE revision_id=?",(saved.value.json()['data']['revision_id'],))}=={'BASE','OVERTIME_HOURLY_RATE','OVERTIME_DUTY_RATE'}
    units={row[0]:row[1] for row in conn.execute("SELECT component_code,unit FROM payroll_compensation_lines WHERE revision_id=?",(saved.value.json()['data']['revision_id'],))}
    assert units['OVERTIME_HOURLY_RATE']=='HOUR' and units['OVERTIME_DUTY_RATE']=='DUTY'

    assert conn.execute("SELECT COUNT(*) FROM payroll_compensation_records WHERE tenant_id=50100 AND site_id=50300 AND position_id=? AND record_type='SITE_POSITION_RATE'",(position_id,)).fetchone()[0]==1

    page.reload(wait_until='networkidle')

    saved_row=page.locator('#pdProjectRateRows [data-project-rate-row]').first

    saved_row.wait_for(state='visible')

    assert saved_row.locator('[data-project-rate-position]').input_value()==str(position_id)

    assert saved_row.locator('[data-project-rate-base]').input_value()=='3500000'

    saved_row.locator('[data-project-rate-base]').fill('3600000')

    with page.expect_response(lambda response:'/api/payroll/compensation/' in response.url and '/revise' in response.url and response.request.method=='POST') as revised:

        page.locator('#btnSavePayrollProfile').click()

    assert revised.value.status==200,revised.value.text()

    assert revised.value.json()['data']['version_no']==2

    page.locator('#pdProjectRateAdd').click()

    second=page.locator('#pdProjectRateRows [data-project-rate-row]').last

    second.locator('[data-project-rate-position]').select_option(str(second_position_id))

    second.locator('[data-project-rate-base]').fill('4000000')

    with page.expect_response(lambda response:'/api/payroll/compensation' in response.url and response.request.method=='POST') as added:

        page.locator('#btnSavePayrollProfile').click()

    assert added.value.status==200,added.value.text()

    assert conn.execute("SELECT COUNT(*) FROM payroll_compensation_records WHERE tenant_id=50100 AND site_id=50300 AND record_type='SITE_POSITION_RATE'").fetchone()[0]==2

    page.reload(wait_until='networkidle')

    assert page.locator('#pdProjectRateRows [data-project-rate-row]').count()==2

    page.set_viewport_size({'width':390,'height':844})

    assert card.evaluate('el=>el.scrollWidth<=el.clientWidth+2')

    page.locator('[data-project-rate-add]').first.click()

    page.once('dialog',lambda dialog:dialog.dismiss())

    page.locator('[data-pd-setup-scope="bulk"]').click()

    assert page.locator('[data-pd-setup-scope="project"]').is_checked()

    page.locator('#pdProjectRateRows [data-project-rate-row]').last.locator('[data-project-rate-remove]').click()

    with page.expect_response(lambda response:'/api/payroll/project-employees?' in response.url):

        page.locator('[data-pd-setup-scope="bulk"]').check()

    assert card.is_hidden()





def test_setup_policy_and_employee_attendance_scope_switches(configured_setup,workspace_browser):

    fixture,source,conn,pid,pid2,other=configured_setup

    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")

    conn.commit()

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    assert page.locator('#pdSetupScope').count()==1

    assert page.locator('#pdSetupScope').evaluate("el=>!el.closest('#pdProjectPolicyCard header') && el.compareDocumentPosition(document.querySelector('#pdProjectPolicyCard')) & Node.DOCUMENT_POSITION_FOLLOWING")

    assert page.locator('[data-pd-setup-scope="project"]').evaluate('el=>getComputedStyle(el).height')=='13px'

    assert page.locator('[data-pd-binder-tab]').count()==0

    assert page.locator('[data-pd-binder-tab="employee"]').count()==0

    assert page.locator('#pdForm').count()==0

    assert page.locator('#pdProjectPolicyForm').is_visible()

    assert page.locator('[data-pd-setup-scope="project"]').is_checked()

    assert page.locator('#pdEmployeeScopePanel').is_hidden()

    assert page.locator('#pdBulkEmployeeScopeCard').is_hidden()



    with page.expect_response(lambda r:'/api/payroll/project-employees?' in r.url) as cohort:

        page.locator('[data-pd-setup-scope="bulk"]').check()

    assert cohort.value.status==200,cohort.value.text()

    assert cohort.value.url.find('site_id=50300')>=0

    data=cohort.value.json()['data']

    assert data and all(item['id'] in {50500,50501} for item in data)

    assert page.locator('#pdProjectPolicyForm').is_hidden()

    assert page.locator('#pdEmployeeScopePanel').is_visible()

    page.locator('.pd-employee-bulk-checkbox').first.wait_for(state='attached')

    assert page.locator('.pd-employee-bulk-checkbox').count()==len(data)

    assert page.locator('#pdScopeAttendancePanel').is_hidden()

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=employee' in r.url and 'employee_id=50500' in r.url) as employee_policy:

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert employee_policy.value.status==200,employee_policy.value.text()

    page.locator('#pdProjectPolicyForm').wait_for(state='visible')

    assert page.locator('#payrollSetupCard').is_visible()

    assert page.locator('#period').input_value() == page.locator('#pdContextPeriod').input_value()

    assert page.locator('#period').get_attribute('readonly') is not None

    assert page.locator('#employeeEmail').count() == 0

    assert page.locator('#pdScopeAttendancePanel').is_visible()

    assert page.locator('#pdProjectPolicyCard').is_visible()

    assert page.locator('#pdPolicyReview').is_visible()

    assert page.locator('#payrollSetupCard').is_visible()

    assert page.locator('[data-pd-setup-scope="bulk"]').is_checked()

    assert page.locator('#pdEmployeeScopePanel').is_visible()

    page.locator('#pdProjectPolicyForm').wait_for(state='visible')

    assert page.locator('#payrollSetupCard').is_visible()

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=project' in r.url) as project_policy:

        page.locator('[data-pd-setup-scope="project"]').check()

    assert project_policy.value.status==200,project_policy.value.text()

    assert page.locator('#payrollSetupCard').is_visible()

    assert page.locator('#pdEmployeeSalaryBaseRow').is_hidden()

    assert page.locator('#pdProjectRatesCard').is_visible()

    assert page.locator('#pdProjectPolicyForm').is_visible()

    assert page.locator('#pdEmployeeScopePanel').is_hidden()

    assert page.locator('#pdBulkEmployeeScopeCard').is_hidden()



    for width in (1440,390):

        page.set_viewport_size({'width':width,'height':1000})

        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')

        if os.environ.get('PAYROLL_DESIGN_SCREENSHOT_DIR'):

            page.screenshot(path=str(Path(os.environ['PAYROLL_DESIGN_SCREENSHOT_DIR'])/f'scope-policy-{width}.png'),full_page=True)



def test_site_period_policy_review_drafts_render_in_setup_payroll(configured_setup,workspace_browser):

    fixture,source,conn,_,_,other_site=configured_setup

    SetupConfigurationService(conn,fixture[1].tenant_id,50300,source).create_unresolved_review_draft(

        fixture[1].id,'2026-05','review-ui-browser-001','Policy values await owner verification.')

    other_source={**source,'site_id':other_site,'fingerprint':'other-site-source-v1'}

    SetupConfigurationService(conn,fixture[1].tenant_id,other_site,other_source).create_unresolved_review_draft(

        fixture[1].id,'2026-05','review-ui-browser-002','Other Site awaits owner verification.')

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-05',wait_until='networkidle')

    assert page.locator('#pdContextPeriod').input_value()=='2026-05'

    
    with page.expect_response(lambda r:'/api/payroll/setup/review-drafts?' in r.url) as response:

        page.locator('#pdReviewReload').click()

    assert response.value.status==200,response.value.text()

    page.wait_for_function("document.querySelector('#pdReviewStatus').textContent.includes('1 draft policy ditemukan')")

    assert '2026-04-16 — 2026-05-15' in page.locator('#pdReviewDraftRows').inner_text()

    assert '17 komponen belum ditetapkan' in page.locator('#pdReviewDraftRows').inner_text()

    assert '0 rate setup · 0 employee link' in page.locator('#pdReviewDraftRows').inner_text()

    assert 'Other Project' not in page.locator('#pdReviewDraftRows').inner_text()

    page.locator('#pdReviewDraftRows summary').click()

    assert 'BPJS resmi 2026 belum disimpan' in page.locator('#pdReviewDraftRows').inner_text()

    assert 'Konfigurasi terverifikasi langsung digunakan mesin Generate Payroll' in page.locator('#pdPolicyReview').inner_text() or 'tidak digunakan untuk menghitung Payroll' in page.locator('#pdPolicyReview').inner_text()

    with page.expect_navigation(wait_until='networkidle'):

        page.locator('#payrollProjectSelect').select_option(str(other_site))

    
    page.wait_for_function("document.querySelector('#pdReviewStatus').textContent.includes('1 draft policy ditemukan')")

    assert 'Other Project' in page.locator('#pdReviewDraftRows').inner_text()

    assert 'PT. PRIMA MAKMUR BITUNG' not in page.locator('#pdReviewDraftRows').inner_text()





def test_project_period_policy_form_saves_draft_and_reload(configured_setup,workspace_browser):

    fixture,_,conn,_,_,_=configured_setup

    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")

    conn.commit()

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    page.locator('#pdProjectPolicyForm').wait_for(state='visible')

    assert page.locator('#gmiDesign .pd-policy-fields-shelf').evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") in (3, 4)

    assert page.locator('#pdProjectPolicyForm').get_by_text('Project', exact=True).count() == 0

    assert page.locator('#pdSetupScope').evaluate("el=>!el.closest('#pdProjectPolicyCard header')")

    assert page.locator('#pdPolicyModeToggle, [data-policy-uat-only]').count() == 0

    assert page.locator('#gmiDesign').get_attribute('data-policy-mode') is None

    assert 'UAT' not in page.locator('#gmiDesign').inner_text()

    assert 'Excel' not in page.locator('#gmiDesign').inner_text()

    assert page.locator('#pdPolicyScheduleStatus').is_hidden()

    assert page.locator('#pdPolicySource').is_hidden()

    assert page.locator('#pdPolicyReason').is_hidden()

    assert page.locator('#pdPolicySchedule').get_attribute('placeholder')=='21'

    with page.expect_response(lambda response:'/api/payroll/project-employees?' in response.url and 'period=2026-07' in response.url) as cohort:

        page.locator('[data-pd-setup-scope="bulk"]').check()

    assert cohort.value.status==200,cohort.value.text()

    assert cohort.value.json()['data'],cohort.value.json()

    page.wait_for_function("document.querySelectorAll('.pd-employee-bulk-checkbox').length > 0", timeout=5000)

    assert page.locator('#pdProjectPolicyForm').is_hidden()

    assert page.locator('#pdScopeAttendancePanel').is_hidden()

    with page.expect_response(lambda response:'/api/payroll/setup/policy?' in response.url and 'scope=employee' in response.url and 'employee_id=50500' in response.url) as employee_policy:

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert employee_policy.value.status==200,employee_policy.value.text()

    page.locator('#pdProjectPolicyForm').wait_for(state='visible')

    assert page.locator('#payrollSetupCard').is_visible()

    assert page.locator('#employeeEmail').count()==0

    with page.expect_response(lambda response:'/api/payroll/setup/policy?' in response.url and 'scope=project' in response.url) as project_policy:

        page.locator('[data-pd-setup-scope="project"]').check()

    assert project_policy.value.status==200,project_policy.value.text()

    assert page.locator('#payrollSetupCard').is_visible()

    assert page.locator('#pdEmployeeSalaryBaseRow').is_hidden()

    assert page.locator('#pdProjectRatesCard').is_visible()

    assert page.locator('#pdPolicySchedule').input_value()==''

    page.locator('#pdPolicySchedule').fill('21')

    assert page.locator('#pdPolicyScheduleStatus').input_value() == 'UNRESOLVED'

    assert page.locator('#pdPolicyComponents tr').first.locator('td').count() == 2

    assert page.locator('#pdPolicyCorp').input_value() == 'BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE'
    assert page.locator('#pdPolicyCorp option').count() == 1
    page.locator('#pdPolicyDaily').select_option('FIXED_FULL')
    assert page.locator('#pdPolicyDaily').input_value() == 'FIXED_FULL'
    page.locator('#pdPolicyDaily').select_option('ATTENDANCE_DUTY_BASED')
    assert page.locator('#pdPolicyDaily').input_value() == 'ATTENDANCE_DUTY_BASED'

    page.locator('#pdPolicyReason').evaluate("(el) => el.value = 'Penyesuaian jadwal Project pada draft Juli'")

    with page.expect_response(lambda response:'/api/payroll/setup/policy?' in response.url and response.request.method=='POST') as saved:

        page.locator('#pdPolicySave').click()

    assert saved.value.status==200,saved.value.text()

    assert saved.value.json()['data']['project_policy']['project_schedule_status'] == 'UNRESOLVED'

    assert saved.value.json()['data']['saved']['reason'] == 'Penyesuaian jadwal Project pada draft Juli'

    assert page.locator('#pdPolicyReason').input_value() in ('', 'Pembaruan policy payroll', 'Penyesuaian jadwal Project pada draft Juli')

    assert 'v1 · Log Saved' in page.locator('#pdPolicyVersion').inner_text()

    
    page.wait_for_function("document.querySelector('#pdReviewStatus').textContent.includes('1 draft policy ditemukan')")

    page.reload(wait_until='networkidle')

    page.locator('#pdProjectPolicyForm').wait_for(state='visible')

    assert page.locator('[data-pd-setup-scope="project"]').is_checked()

    assert page.locator('#pdPolicySchedule').input_value()=='21'

    assert page.locator('#pdPolicyCorpStatus').input_value()=='UNRESOLVED'

    assert page.locator('#pdPolicyModeToggle').count() == 0

    assert page.locator('#pdPolicyScheduleStatus').is_hidden()

    assert 'v1 · Log Saved' in page.locator('#pdPolicyVersion').inner_text()

    with page.expect_response(lambda r:'/api/payroll/project-employees?' in r.url):

        page.locator('[data-pd-setup-scope="bulk"]').check()

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=employee' in r.url and 'employee_id=50500' in r.url) as inherited:

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert inherited.value.status==200

    assert inherited.value.json()['data']['saved'] is None

    assert page.locator('#pdPolicySchedule').input_value()=='21'

    assert page.locator('#pdPolicyVersion').inner_text() in ('Belum ada draft Employee', 'Belum ada data tersimpan')



def test_employee_policy_save_is_employee_scoped_and_reviewable(configured_setup,workspace_browser):

    fixture,_,conn,_,_,_=configured_setup

    employee_name=conn.execute('SELECT name FROM employees WHERE id=50500').fetchone()[0]

    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")

    conn.commit()

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    with page.expect_response(lambda r:'/api/payroll/project-employees?' in r.url) as cohort:

        page.locator('[data-pd-setup-scope="bulk"]').check()

    assert cohort.value.status==200

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=employee' in r.url and 'employee_id=50500' in r.url) as loaded:

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert loaded.value.status==200,loaded.value.text()

    page.locator('#pdPolicyPayDate').fill('2026-07-28')

    page.locator('#pdPolicyReason').evaluate("(el) => el.value = 'Tanggal bayar draft Employee Juli'")

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and r.request.method=='POST' and 'scope=employee' in r.url and 'employee_id=50500' in r.url) as saved:

        page.locator('#pdPolicySave').click()

    assert saved.value.status==200,saved.value.text()

    result=saved.value.json()['data']

    assert result['scope']=='employee' and result['employee']['id']==50500

    assert result['saved']['version_no']==1

    assert result['saved']['settings']['pay_date']=='2026-07-28'

    assert result['saved']['reason']=='Tanggal bayar draft Employee Juli'

    assert 'Versi Employee v1 · Log Saved · terakhir disimpan' in page.locator('#pdPolicyVersion').inner_text()

    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_employee_policy_revisions WHERE employee_id=50500').fetchone()[0]==1

    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions WHERE site_id=50300 AND period=\'2026-07\'').fetchone()[0]==0



    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=project' in r.url) as project:

        page.locator('[data-pd-setup-scope="project"]').check()

    assert project.value.status==200,project.value.text()

    assert page.locator('#pdPolicyPayDate').input_value()==''

    with page.expect_response(lambda r:'/api/payroll/project-employees?' in r.url):

        page.locator('[data-pd-setup-scope="bulk"]').check()

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=employee' in r.url and 'employee_id=50500' in r.url) as reloaded:

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert reloaded.value.status==200

    assert page.locator('#pdPolicyPayDate').input_value()=='2026-07-28'

    
    page.wait_for_function("document.querySelector('#pdReviewStatus').textContent.includes('1 draft policy ditemukan')")

    assert f'Employee · {employee_name}' in page.locator('#pdReviewDraftRows').inner_text()



def test_employee_scope_load_failure_can_retry(configured_setup,workspace_browser):

    _,_,conn,_,_,_=configured_setup

    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")

    conn.commit()

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    page.route('**/api/payroll/project-employees?*',lambda route:route.fulfill(status=503,json={'ok':False,'reason':'temporary cohort failure'}))

    page.locator('[data-pd-setup-scope="bulk"]').check()

    page.wait_for_function("document.querySelector('#pdScopeEmployeeStatus').getAttribute('role')==='alert'")

    assert page.locator('#pdScopeEmployeeRetry').is_visible()

    assert page.locator('#pdEmployeeBulkChecklist .pd-employee-bulk-checkbox').count()==0

    page.unroute('**/api/payroll/project-employees?*')

    with page.expect_response(lambda r:'/api/payroll/project-employees?' in r.url) as retried:

        page.locator('#pdScopeEmployeeRetry').click()

    assert retried.value.status==200,retried.value.text()

    assert page.locator('.pd-employee-bulk-checkbox').first.is_enabled()

    assert page.locator('#pdScopeEmployeeRetry').is_hidden()

    page.route('**/api/payroll/setup/policy?*',lambda route:route.fulfill(status=503,json={'ok':False,'reason':'SETUP_EMPLOYEE_POLICY_MIGRATION_REQUIRED'}) if 'scope=employee' in route.request.url else route.continue_())

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=employee' in r.url) as failed:

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert failed.value.status==503

    page.locator('#pdProjectPolicyForm').wait_for(state='visible')

    assert page.locator('#pdPolicySave').is_disabled()

    assert page.locator('#pdScopeAttendancePanel').is_visible()

    assert 'Save nonaktif' in page.locator('#pdPolicyVersion').inner_text()

    page.unroute('**/api/payroll/setup/policy?*')

    with page.expect_response(lambda r:'/api/payroll/setup/policy?' in r.url and 'scope=employee' in r.url) as policy_retried:

        page.locator('#pdPolicyLoadLatest').click()

    assert policy_retried.value.status==200

    assert page.locator('#pdProjectPolicyForm').is_visible()

    assert 'Save nonaktif' not in page.locator('#pdPolicyVersion').inner_text()



def test_employee_attendance_api_counts_reload_failure_retry_and_no_excel_fallback(configured_setup,workspace_browser):

    _,source,c,_,_,_=configured_setup

    c.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")

    event=dict(c.execute('SELECT * FROM attendance_events WHERE employee_id=50500 LIMIT 1').fetchone())

    event.pop('id');event.update(idempotency_key='payroll-attendance-browser-checkin',work_date='2026-07-10',

        event_type='checkin',event_status='raw',event_time='2026-07-10T07:00:00+07:00')

    c.execute('INSERT INTO attendance_events ('+','.join(event)+') VALUES ('+','.join('?' for _ in event)+')',list(event.values()))

    roster=dict(c.execute('SELECT * FROM employee_rosters WHERE employee_id=50500 LIMIT 1').fetchone())

    roster.pop('id');roster['roster_date']='2026-07-10'

    c.execute('INSERT INTO employee_rosters ('+','.join(roster)+') VALUES ('+','.join('?' for _ in roster)+')',list(roster.values()));c.commit()

    page,_,_,_=workspace_browser

    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')

    with page.expect_response(lambda r:'/api/payroll/project-employees?' in r.url) as cohort:

        page.locator('[data-pd-setup-scope="bulk"]').check()

    assert cohort.value.status==200

    with page.expect_response(lambda r:'/api/attendance/employee-summary?' in r.url) as read:

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    assert read.value.status==200 and read.value.json()['data']['employee_id']==50500

    attendance_request=read.value.url

    assert 'site_id=50300' in attendance_request and 'start_date=2026-06-16' in attendance_request and 'end_date=2026-07-15' in attendance_request

    page.wait_for_function("document.querySelector('#pdScopeObservedDays').textContent==='1'")

    assert page.locator('#pdScopeScheduledDays').inner_text()=='1'

    assert page.locator('#pdScopeFinalDays').inner_text()=='—'

    page.reload(wait_until='networkidle')

    with page.expect_response(lambda r:'/api/payroll/project-employees?' in r.url):

        page.locator('[data-pd-setup-scope="bulk"]').check()

    with page.expect_response(lambda r:'/api/attendance/employee-summary?' in r.url):

        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    page.wait_for_function("document.querySelector('#pdScopeObservedDays').textContent==='1'")

    page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50501"]').click()

    page.wait_for_function("document.querySelector('#pdScopeObservedDays').textContent==='0'")

    page.route('**/api/attendance/employee-summary?*',lambda route:route.fulfill(status=503,json={'ok':False,'reason':'Attendance unavailable'}))

    page.locator('#pdScopeAttendanceRetry').click()

    page.wait_for_function("document.querySelector('#pdScopeAttendanceStatus').getAttribute('role')==='alert'")

    assert page.locator('#pdScopeObservedDays').inner_text()=='—'

    assert 'Jumlah hadir belum tersedia' in page.locator('#pdScopeAttendanceStatus').inner_text()

    page.unroute('**/api/attendance/employee-summary?*')

    page.locator('#pdScopeAttendanceRetry').click()

    page.wait_for_function("document.querySelector('#pdScopeObservedDays').textContent==='0'")

    page.evaluate("""() => {

      const original=window.fetch;

      window.fetch=(url,options)=>{

        const response=original(url,options);

        if(String(url).includes('/api/attendance/employee-summary') && new URL(url).searchParams.get('employee_id')==='50500')

          return response.then(value=>new Promise(resolve=>{window.releaseOldAttendance=()=>resolve(value);}));

        return response;

      };

      window.restoreAttendanceFetch=()=>{window.fetch=original;};

    }""")

    page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()

    page.wait_for_function('typeof window.releaseOldAttendance === "function"')

    page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50501"]').click()

    page.wait_for_function("document.querySelector('#pdScopeObservedDays').textContent==='0'")

    page.evaluate('async () => {window.releaseOldAttendance();await new Promise(resolve=>setTimeout(resolve,50));window.restoreAttendanceFetch();}')

    assert page.locator('#pdScopeObservedDays').inner_text()=='0'

    page.locator('#pdContextPeriod').fill('2026-08')

    page.wait_for_function("document.querySelector('#pdContextRange').textContent.includes('2026-07-16')")

    page.wait_for_function("document.querySelector('#pdScopeObservedDays').textContent==='0'")

    for width in (1440,390):

        page.set_viewport_size({'width':width,'height':1000})

        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')

        screenshots=os.environ.get('PAYROLL_DESIGN_SCREENSHOT_DIR')

        if screenshots:page.screenshot(path=str(Path(screenshots)/f'attendance-source-{width}.png'),full_page=True)


def test_bulk_scope_employee_checklist_and_kpi_toggle_visibility(configured_setup, workspace_browser):
    fixture, source, conn, pid, pid2, other = configured_setup
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=50300 AND tenant_id=50100")
    conn.commit()

    page, _, _, _ = workspace_browser
    page_errors = []
    page.on('pageerror', lambda error: page_errors.append(str(error)))

    # 1. Load Setup Payroll (gmiDesign)
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07', wait_until='networkidle')

    # KPI button must NOT be visible on Setup Payroll
    assert not page.locator('#payrollKpiToggleBtn').is_visible()

    # 2. Switch to Analisa Data tab (gmiReadiness)
    page.locator('#gmiTabReadiness').click()
    page.wait_for_selector('#payrollKpiToggleBtn', state='visible')
    assert page.locator('#payrollKpiToggleBtn').is_visible()

    # 3. Switch back to Setup Payroll (gmiDesign)
    page.locator('#gmiTabDesign').click()
    page.wait_for_selector('#payrollKpiToggleBtn', state='hidden')
    assert not page.locator('#payrollKpiToggleBtn').is_visible()

    # 4. Switch to Bulk Scope (only 2 scopes exist: project & bulk)
    assert page.locator('[data-pd-setup-scope]').count() == 2
    assert page.locator('[data-pd-setup-scope="employee"]').count() == 0
    assert page.locator('#pdScopeEmployeeSelect').count() == 0
    with page.expect_response(lambda r: '/api/payroll/project-employees?' in r.url):
        page.locator('[data-pd-setup-scope="bulk"]').check()

    page.locator('#pdBulkEmployeeScopeCard').wait_for(state='visible')
    assert page.locator('#pdBulkEmployeeScopeCard').is_visible()

    # Initially 0 employees selected: policy form and profile card must be hidden
    assert '0 dipilih' in page.locator('#pdEmployeeBulkCount').inner_text().lower()
    assert '0 dipilih' in page.locator('#pdPolicyScopeBadge').inner_text().lower()
    assert page.locator('#pdProjectPolicyForm').is_hidden()
    assert page.locator('#payrollSetupCard').is_hidden()

    # 5. Check first employee in bulk list -> N=1 activates Personal Mode automatically
    first_cb = page.locator('.pd-employee-bulk-checkbox').first
    with page.expect_response(lambda r: '/api/payroll/profile?' in r.url) as first_prof:
        first_cb.check()
    assert first_prof.value.status == 200

    # Ensure no JS runtime errors occurred (e.g. ReferenceError)
    assert not page_errors, f"Unexpected page errors: {page_errors}"

    # Verify badge and count updated to 1
    assert '1 dipilih' in page.locator('#pdEmployeeBulkCount').inner_text().lower()
    assert 'personal' in page.locator('#pdPolicyScopeBadge').inner_text().lower()

    # Verify policy form, attendance panel, and profile card become visible with personal fields enabled
    page.locator('#pdProjectPolicyForm').wait_for(state='visible')
    assert page.locator('#pdProjectPolicyForm').is_visible()
    assert page.locator('#payrollSetupCard').is_visible()
    assert page.locator('#pdScopeAttendancePanel').is_visible()
    assert 'override employee' in page.locator('#payrollSetupBadge').inner_text().lower()
    assert page.locator('#pdTaxPtkp').is_enabled()
    assert page.locator('[data-pph-field="ytd_gross"]').is_enabled()
    assert page.locator('#payrollLoanOfficeEmployee').is_enabled()
    assert page.locator('#payrollBaseCompensationEmployee').is_enabled()

    # 6. Uncheck employee: should hide policy and profile card again
    first_cb.uncheck()
    assert '0 dipilih' in page.locator('#pdEmployeeBulkCount').inner_text().lower()
    assert '0 dipilih' in page.locator('#pdPolicyScopeBadge').inner_text().lower()
    assert page.locator('#pdProjectPolicyForm').is_hidden()
    assert page.locator('#payrollSetupCard').is_hidden()

    # 7. Check Select All -> N=2 activates Bulk Mode: personal gap fields disabled & greyed out
    page.locator('#pdEmployeeBulkSelectAll').check()
    assert not page_errors, f"Unexpected page errors: {page_errors}"
    assert '2 dipilih' in page.locator('#pdEmployeeBulkCount').inner_text().lower()
    assert '2 dipilih' in page.locator('#pdPolicyScopeBadge').inner_text().lower()
    page.locator('#pdProjectPolicyForm').wait_for(state='visible')
    assert page.locator('#pdProjectPolicyForm').is_visible()
    assert page.locator('#payrollSetupCard').is_visible()
    assert page.locator('#pdScopeAttendancePanel').is_hidden()
    assert '2 dipilih' in page.locator('#payrollSetupBadge').inner_text().lower()

    # Personal-only gap fields must be disabled and greyed out in N>1 Bulk mode
    for sel in ('#pdTaxPtkp', '[data-pph-field="ytd_gross"]', '#payrollLoanOfficeEmployee', '#payrollLessSalaryEmployee', '#payrollBaseCompensationEmployee'):
        loc = page.locator(sel)
        assert loc.is_disabled(), f"{sel} should be disabled in Bulk mode"
        assert 'pd-input-personal-disabled' in (loc.get_attribute('class') or ''), f"{sel} should have grey-out class"

    # Shared fields remain enabled and bulk profile save hits /api/payroll/profile/bulk
    assert page.locator('#salaryBase').is_enabled()
    page.locator('#salaryBase').fill('5200000')
    with page.expect_response(lambda r: '/api/payroll/profile/bulk?' in r.url and r.request.method == 'POST') as bulk_profile_res:
        page.locator('#btnSavePayrollProfile').click()
    assert bulk_profile_res.value.status == 200, bulk_profile_res.value.text()
    assert bulk_profile_res.value.json()['data']['saved_count'] == 2

    # 8. Clicking "Pilih Personal" on 1 row switches back to 1 employee & re-enables personal fields
    with page.expect_response(lambda r: '/api/payroll/setup/policy?' in r.url and 'employee_id=50500' in r.url), \
         page.expect_response(lambda r: '/api/payroll/profile?' in r.url and 'site_id=50300' in r.url):
        page.locator('.pd-employee-bulk-personal-btn[data-employee-id="50500"]').click()
    assert '1 dipilih' in page.locator('#pdEmployeeBulkCount').inner_text().lower()
    page.locator('#pdTaxPtkp:enabled').wait_for()
    assert page.locator('#pdTaxPtkp').is_enabled()
    page.locator('#payrollLoanOfficeEmployee:enabled').wait_for()
    assert page.locator('#payrollLoanOfficeEmployee').is_enabled()
    assert 'pd-input-personal-disabled' not in (page.locator('#pdTaxPtkp').get_attribute('class') or '')



