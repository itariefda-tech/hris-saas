"""Server configuration, retry and responsive UI against disposable PMR fixtures."""
import os
from pathlib import Path
import app as p
from tests.test_payroll_setup import payroll, pmr_setup  # noqa: F401
from tests.test_payroll_setup_configuration import configured_setup
from services.payroll_setup_configuration import SetupConfigurationService
from tests.test_payroll_workspace_browser import workspace_browser  # noqa: F401


def test_payroll_draft_source_labels_never_claim_approval():
    root = Path(p.__file__).resolve().parent
    for name in ('payroll_project_policy.js', 'payroll_setup_configuration.js'):
        source = (root / 'static/js' / name).read_text(encoding='utf-8')
        assert 'Sumber resmi / approved' not in source
        assert 'Sumber diusulkan / canonical' in source


def test_server_setup_save_reload_role_mapping_partial_retry_and_mobile(configured_setup,workspace_browser):
    fixture,source,conn,pid,pid2,other=configured_setup
    page,_,_,_=workspace_browser
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300',wait_until='networkidle')
    assert page.locator('#pdSetupPeriod').input_value()=='2026-07'
    assert page.locator('#pdContextPeriod').input_value()=='2026-07'
    assert page.locator('#pdKpis').count()==0
    assert 'Periode efektif 2026-06-16 — 2026-07-15' in page.locator('#pdContextRange').inner_text()
    assert page.locator('#pdStatusLabel').inner_text()=='Belum disetup'
    assert 'Belum ada konfigurasi tersimpan' in page.locator('#pdMessage').inner_text()
    assert page.locator('#pdStatus').get_attribute('data-state')=='info'
    assert page.locator('#pdRetry').is_hidden()
    assert page.locator('[data-pd-binder-tab="policy"]').get_attribute('aria-selected')=='true'
    page.locator('[data-pd-binder-tab="review"]').click()
    assert page.locator('#pdPolicyReview').is_visible()
    page.locator('[data-pd-binder-tab="employee"]').click()
    assert page.locator('#pdRounding').input_value()=='HALF_UP_IDR'
    page.locator('#pdTabSources').click()
    assert page.locator('#pdTaxMethod').input_value()=='GROSS'
    page.locator('#pdTabConfig').click()
    assert 'Gross follows' in page.locator('#pdRecommendation').inner_text()
    assert 'Setup Payroll' in page.locator('#gmiTabDesign').inner_text()
    page.locator('#pdEmployee').select_option('50500');page.locator('#pdPosition').select_option('07:SO');page.locator('#pdTabComponents').click()
    assert page.locator('[data-component="BASE"]').input_value()==''
    page.locator('#pdUseReference').click()
    assert page.locator('[data-component="BASE"]').input_value()=='3500000'
    assert page.locator('[data-component-mode="OTHER"]').input_value()=='INACTIVE'
    assert page.locator('[data-component="OTHER"]').is_disabled()
    assert source['rates'][0]['components'][-1]['value'] is None
    assert page.locator('#pdCanonicalPosition').input_value()==str(pid)
    page.locator('[data-component="BASE"]').fill('3600000')
    page.locator('#pdTabResult').click()
    page.locator('#pdReason').fill('Review employee compensation in disposable fixture.')
    posted=[]
    page.on('request',lambda request:posted.append(request.url) if request.method=='POST' and '/api/payroll/' in request.url else None)
    with page.expect_response(lambda r:'/api/payroll/setup/configuration?' in r.url and r.request.method=='POST') as saved:
        page.locator('#pdSave').click()
    assert saved.value.status==200,saved.value.text()
    assert saved.value.json()['data']['production_authorized'] is False
    assert saved.value.json()['data']['saved']['state']=='DRAFT'
    assert '/api/payroll/compensation' in posted[0] and '/api/payroll/setup/configuration?' in posted[1]
    assert 'versi 1' in page.locator('#pdResults').inner_text().lower()
    page.reload(wait_until='networkidle')
    assert 'Konfigurasi Setup versi 1 berhasil dimuat' in page.locator('#pdMessage').inner_text()
    assert page.locator('#pdStatus').get_attribute('data-state')=='success' and page.locator('#pdRetry').is_hidden()
    page.locator('[data-pd-binder-tab="employee"]').click();page.locator('#pdEmployee').select_option('50500');page.locator('#pdTabComponents').click()
    assert page.locator('[data-component="BASE"]').input_value()=='3600000'
    assert page.locator('#pdCanonicalPosition').input_value()==str(pid)
    assert 'DRAFT' in page.locator('#pdCompensationStatus').inner_text()
    assert '50500' in page.locator('#pdCohort').inner_text()
    page.locator('#pdTabConfig').click();page.locator('#pdEmployee').select_option('50501');page.locator('#pdPosition').select_option('07:DANRU');page.locator('#pdTabComponents').click();page.locator('#pdUseReference').click()
    assert page.locator('#pdCanonicalPosition').input_value()==str(pid2)
    page.locator('[data-component="BASE"]').fill('4100000')
    page.locator('#pdTabResult').click();page.locator('#pdReason').fill('Review second employee compensation in disposable fixture.')
    with page.expect_response(lambda r:'/api/payroll/setup/configuration?' in r.url and r.request.method=='POST') as second:
        page.locator('#pdSave').click()
    assert second.value.status==200 and second.value.json()['data']['saved']['version_no']==2
    page.locator('#pdTabConfig').click();page.locator('#pdEmployee').select_option('50500');page.locator('#pdTabComponents').click()
    assert page.locator('[data-component="BASE"]').input_value()=='3600000'
    page.locator('[data-component="BASE"]').fill('3700000')
    page.locator('#pdTabResult').click()
    page.locator('#pdReason').fill('Retry employee compensation version in disposable fixture.')
    def reject_configuration(route):
        if route.request.method=='POST':route.fulfill(status=503,json={'ok':False,'reason':'temporary configuration failure'})
        else:route.continue_()
    page.route('**/api/payroll/setup/configuration?*',reject_configuration)
    page.locator('#pdSave').click()
    page.wait_for_function("document.querySelector('#pdMessage').textContent.includes('konfigurasi belum tersimpan')")
    drafts=conn.execute('SELECT COUNT(*) FROM payroll_compensation_revisions').fetchone()[0]
    assert conn.execute('SELECT COUNT(*) FROM payroll_setup_configuration_revisions').fetchone()[0]==2
    page.unroute('**/api/payroll/setup/configuration?*',reject_configuration)
    with page.expect_response(lambda r:'/api/payroll/setup/configuration?' in r.url and r.request.method=='POST') as retried:
        page.locator('#pdSave').click()
    assert retried.value.status==200,retried.value.text()
    assert conn.execute('SELECT COUNT(*) FROM payroll_compensation_revisions').fetchone()[0]==drafts
    page.reload(wait_until='networkidle');page.locator('[data-pd-binder-tab="employee"]').click();page.locator('#pdEmployee').select_option('50500');page.locator('#pdTabComponents').click()
    assert page.locator('[data-component="BASE"]').input_value()=='3700000'
    page.locator('#pdTabResult').click();page.locator('#pdReason').fill('Check employee setup in disposable fixture.')
    with page.expect_response(lambda r:'/api/payroll/setup?' in r.url and r.request.method=='POST') as checked:
        page.locator('#pdCalculate').click()
    assert checked.value.status==200 and checked.value.json()['data']['final_net_pay'] is None
    assert '2026-06-16' in page.locator('#pdResults').inner_text()
    page.locator('#pdTabSources').click()
    assert page.locator('#pdSourceRows tr').count()==20
    assert page.locator('[data-source-mode="ACTUAL_OT"]').is_disabled()
    assert page.locator('[data-source-mode="PPH21"] option[value="INACTIVE"]').count()==0
    screenshots=os.environ.get('PAYROLL_DESIGN_SCREENSHOT_DIR')
    for theme in ('dark','light'):
        page.evaluate('theme=>document.documentElement.dataset.theme=theme',theme)
        for width in (1440,390):
            page.set_viewport_size({'width':width,'height':1000})
            assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
            for panel in ('pdConfig','pdComponents','pdSources'):
                page.locator('[data-pd-tab="'+panel+'"]').click()
                assert all(label.evaluate('el=>getComputedStyle(el).textAlign')=='left' for label in page.locator('#'+panel+' label').all())
                if screenshots:page.screenshot(path=str(Path(screenshots)/f'configuration-{panel}-{theme}-{width}.png'),full_page=True)
    assert 'simulasi' not in page.locator('#gmiDesign').inner_text().lower()
    assert 'contoh' not in page.locator('#gmiDesign').inner_text().lower()
    page.once('dialog',lambda dialog:dialog.accept())
    with page.expect_navigation(wait_until='networkidle'):page.locator('#payrollProjectSelect').select_option(str(other))
    assert page.locator('#pdForm').is_hidden() and page.locator('#payrollSetupScopeAlert').is_visible()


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
    page.locator('[data-pd-binder-tab="review"]').click()
    with page.expect_response(lambda r:'/api/payroll/setup/review-drafts?' in r.url) as response:
        page.locator('#pdReviewReload').click()
    assert response.value.status==200,response.value.text()
    page.wait_for_function("document.querySelector('#pdReviewStatus').textContent.includes('1 draft policy ditemukan')")
    assert '2026-04-16 — 2026-05-15' in page.locator('#pdReviewDraftRows').inner_text()
    assert '17 komponen belum ditetapkan' in page.locator('#pdReviewDraftRows').inner_text()
    assert '0 rate setup · 0 employee link' in page.locator('#pdReviewDraftRows').inner_text()
    assert 'Other Project' not in page.locator('#pdReviewDraftRows').inner_text()
    page.locator('#pdReviewDraftRows summary').click()
    assert 'BPJS JKK: parameter masih terbuka' in page.locator('#pdReviewDraftRows').inner_text()
    assert 'tidak digunakan untuk menghitung Payroll' in page.locator('#pdPolicyReview').inner_text()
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
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&review_period=2026-07',wait_until='networkidle')
    page.locator('[data-pd-binder-tab="employee"]').click()
    page.locator('#pdEmployee').select_option('50500');page.locator('#pdPosition').select_option('07:SO');page.locator('#pdTabComponents').click();page.locator('#pdUseReference').click()
    page.locator('[data-component="BASE"]').fill('3210000')
    page.locator('[data-pd-binder-tab="policy"]').click()
    page.locator('#pdProjectPolicyForm').wait_for(state='visible')
    assert page.locator('#pdProjectPolicyForm .pd-form-grid').evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 5
    assert page.locator('#pdProjectPolicyForm').get_by_text('Project', exact=True).count() == 0
    assert page.locator('#pdProjectPolicyForm').get_by_text('Tanggal efektif', exact=True).count() == 0
    assert page.locator('#pdPolicyModeBadge').inner_text() == 'PROD'
    assert page.locator('#gmiDesign').get_attribute('data-policy-mode') == 'production-preview'
    assert page.locator('#pdPolicyScheduleStatus').is_hidden()
    assert page.locator('#pdPolicySource').is_hidden()
    assert page.locator('#pdPolicyReason').is_hidden()
    assert page.locator('#pdPolicySchedule').get_attribute('placeholder')=='21'
    page.locator('#pdPolicySchedule').fill('21')
    page.locator('#pdPolicyModeToggle').click()
    assert page.locator('#pdPolicyModeBadge').inner_text() == 'UAT'
    assert page.locator('#pdPolicyScheduleStatus').is_visible()
    page.locator('#pdPolicyScheduleStatus').select_option('OBSERVED_PATTERN')
    page.locator('[data-policy-custom-toggle="corp"]').click()
    assert page.locator('[data-policy-note-status="corp"] p').is_hidden()
    assert page.locator('[data-policy-custom-editor="corp"] input[type="text"]').input_value() == 'Belum ditetapkan'
    page.locator('[data-policy-custom-toggle="corp"]').click()
    assert page.locator('[data-policy-note-status="corp"] p').is_visible()
    assert page.locator('#pdPolicyCorp').input_value() == 'BASE_PLUS_FIX_OT_OVER_PROJECT_SCHEDULE'
    with page.expect_response(lambda response:'/api/payroll/setup/policy?' in response.url and response.request.method=='POST') as saved:
        page.locator('#pdPolicySave').click()
    assert saved.value.status==200,saved.value.text()
    assert 'v1 · DRAFT' in page.locator('#pdPolicyVersion').inner_text()
    page.locator('[data-pd-binder-tab="employee"]').click();page.locator('#pdTabComponents').click()
    assert page.locator('[data-component="BASE"]').input_value()=='3210000'
    page.locator('[data-pd-binder-tab="policy"]').click()
    page.wait_for_function("document.querySelector('#pdReviewStatus').textContent.includes('1 draft policy ditemukan')")
    page.reload(wait_until='networkidle')
    page.locator('#pdProjectPolicyForm').wait_for(state='visible')
    assert page.locator('#pdPolicySchedule').input_value()=='21'
    assert page.locator('#pdPolicyCorpStatus').input_value()=='UNRESOLVED'
    assert page.locator('#pdPolicyModeBadge').inner_text() == 'PROD'
    assert page.locator('#pdPolicyScheduleStatus').is_hidden()
    assert 'v1 · DRAFT' in page.locator('#pdPolicyVersion').inner_text()


def test_storage_unavailable_disables_server_save_and_load_failure_clears_state(pmr_setup,workspace_browser):
    page,_,_,_=workspace_browser
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07',wait_until='networkidle')
    page.locator('[data-pd-binder-tab="employee"]').click()
    page.locator('#pdPosition').select_option('07:SO')
    assert page.locator('#pdSave').is_disabled()
    assert 'Migrasi' in page.locator('#pdStorageNote').inner_text()
    page.route('**/api/payroll/setup/configuration?*',lambda route:route.fulfill(status=503,json={'ok':False,'reason':'configuration unavailable'}))
    page.once('dialog', lambda dialog: dialog.accept())
    with page.expect_event('dialog') as period_dialog:
        page.locator('#pdContextPeriod').fill('2026-08')
    assert 'belum disimpan' in period_dialog.value.message
    page.wait_for_function("document.querySelector('#pdMessage').textContent.includes('belum berhasil dimuat')")
    assert page.locator('#pdStatus').get_attribute('data-state')=='error'
    assert page.locator('#pdRetry').is_visible()
    assert page.locator('#pdSave').is_disabled()
    assert page.locator('#pdPosition').input_value()=='07:SO'
    assert page.locator('#pdContextPeriod').input_value()=='2026-07'
    page.unroute('**/api/payroll/setup/configuration?*')
    page.locator('#pdRetry').click();page.locator('#pdForm').wait_for()
    assert page.locator('#pdContextPeriod').input_value()=='2026-07'


def test_employee_attendance_api_counts_reload_failure_retry_and_no_excel_fallback(configured_setup,workspace_browser):
    _,source,c,_,_,_=configured_setup
    event=dict(c.execute('SELECT * FROM attendance_events WHERE employee_id=50500 LIMIT 1').fetchone())
    event.pop('id');event.update(idempotency_key='payroll-attendance-browser-checkin',work_date='2026-07-10',
        event_type='checkin',event_status='raw',event_time='2026-07-10T07:00:00+07:00')
    c.execute('INSERT INTO attendance_events ('+','.join(event)+') VALUES ('+','.join('?' for _ in event)+')',list(event.values()))
    roster=dict(c.execute('SELECT * FROM employee_rosters WHERE employee_id=50500 LIMIT 1').fetchone())
    roster.pop('id');roster['roster_date']='2026-07-10'
    c.execute('INSERT INTO employee_rosters ('+','.join(roster)+') VALUES ('+','.join('?' for _ in roster)+')',list(roster.values()));c.commit()
    page,_,_,_=workspace_browser
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300',wait_until='networkidle')
    page.locator('[data-pd-binder-tab="employee"]').click()
    with page.expect_response(lambda r:'/api/attendance/employee-summary?' in r.url) as read:
        page.locator('#pdEmployee').select_option('50500')
    assert read.value.status==200 and read.value.json()['data']['employee_id']==50500
    page.wait_for_function("document.querySelector('#pdPresentDays').textContent==='1'")
    assert page.locator('#pdScheduledDays').inner_text()=='1'
    assert page.locator('#pdFinalPresentDays').inner_text()=='—'
    page.locator('#pdPosition').select_option('07:SO')
    assert page.locator('#pdFormulaDivisor').inner_text()=='—'
    assert page.locator('#pdPresentDays').inner_text()=='1'  # Lookup 20 is a different field.
    page.reload(wait_until='networkidle');page.locator('[data-pd-binder-tab="employee"]').click();page.locator('#pdEmployee').select_option('50500')
    page.wait_for_function("document.querySelector('#pdPresentDays').textContent==='1'")
    page.locator('#pdEmployee').select_option('50501')
    page.wait_for_function("document.querySelector('#pdPresentDays').textContent==='0'")
    page.route('**/api/attendance/employee-summary?*',lambda route:route.fulfill(status=503,json={'ok':False,'reason':'Attendance unavailable'}))
    page.locator('#pdAttendanceRetry').click()
    page.wait_for_function("document.querySelector('#pdAttendanceStatus').getAttribute('role')==='alert'")
    assert page.locator('#pdPresentDays').inner_text()=='—'
    assert 'Excel' in page.locator('#pdAttendanceStatus').inner_text()
    page.unroute('**/api/attendance/employee-summary?*')
    page.locator('#pdAttendanceRetry').click()
    page.wait_for_function("document.querySelector('#pdPresentDays').textContent==='0'")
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
    page.locator('#pdEmployee').select_option('50500')
    page.wait_for_function('typeof window.releaseOldAttendance === "function"')
    page.locator('#pdEmployee').select_option('50501')
    page.wait_for_function("document.querySelector('#pdPresentDays').textContent==='0'")
    page.evaluate('async () => {window.releaseOldAttendance();await new Promise(resolve=>setTimeout(resolve,50));window.restoreAttendanceFetch();}')
    assert page.locator('#pdPresentDays').inner_text()=='0'
    page.once('dialog', lambda dialog: dialog.accept())
    with page.expect_event('dialog') as period_dialog:
        page.locator('#pdContextPeriod').fill('2026-08')
    page.wait_for_function("document.querySelector('#pdEffectiveTo').value==='2026-08-15'")
    page.wait_for_function("document.querySelector('#pdPresentDays').textContent==='0'")
    for width in (1440,390):
        page.set_viewport_size({'width':width,'height':1000})
        assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth')
        screenshots=os.environ.get('PAYROLL_DESIGN_SCREENSHOT_DIR')
        if screenshots:
            page.screenshot(path=str(Path(screenshots)/f'attendance-source-{width}.png'),full_page=True)
