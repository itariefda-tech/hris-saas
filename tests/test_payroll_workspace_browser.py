"""Payroll workspace flows against a disposable DB and a local authenticated server."""
import csv
from io import StringIO
from urllib.parse import parse_qs, urlsplit

import pytest

import app as p
from tests.test_payroll_batch1_safety import payroll  # noqa: F401
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright,
)

_authenticated_current_user = p._current_user


@pytest.fixture
def workspace_browser(payroll, monkeypatch):
    if sync_playwright is None:
        pytest.skip("Playwright missing")
    application, actor, pid, _ = payroll
    monkeypatch.setattr(p, "_current_user", _authenticated_current_user)
    monkeypatch.setattr(p, "_company_profile_onboarding_gate_denial", lambda *a, **k: None)
    conn = p._db_connect()
    conn.execute("UPDATE users SET password_hash=? WHERE id=?", (p._generate_password_hash("secret123"), actor.id))
    conn.commit(); conn.close()
    server = _ServerThread(application, _free_port())
    base = f"http://127.0.0.1:{server.server.server_port}"
    server.start()
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={"width": 1440, "height": 1000})
            _login_browser_context(context, base, actor.email)
            page = context.new_page(); errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            yield page, context, pid, actor
            assert errors == []
            browser.close()
    finally:
        server.stop()


def select_profile(page, email="stage5@test.local", expected_status=200):
    page.locator('#gmiTabDesign').click()
    if page.locator('#pdContextPeriod').input_value() != '2026-07':
        page.locator('#pdContextPeriod').fill('2026-07')
    if not page.locator('[data-pd-setup-scope="bulk"]').is_checked():
        page.locator('[data-pd-setup-scope="bulk"]').check()
    page.wait_for_function('(email) => [...document.querySelectorAll(".pd-employee-bulk-personal-btn")].some(btn => btn.dataset.employeeEmail === email)', arg=email)
    with page.expect_response(lambda response: "/api/payroll/profile?" in response.url) as loaded, \
         page.expect_response(lambda response: "/api/payroll/employee-earning-sources?" in response.url) as sources:
        page.locator(f'.pd-employee-bulk-personal-btn[data-employee-email="{email}"]').click()
    assert loaded.value.status == expected_status
    assert sources.value.status == 200
    assert page.locator('#payrollSetupCard').is_visible()
    if expected_status == 200:
        page.locator("#salaryBase:enabled").wait_for()
        assert page.locator('#pdEmployeeApprovedOvertimeRow').is_visible()
        assert page.locator('#pdEmployeeLogisticsRegistrationRow').is_visible()


def _seed_project_position_options():
    conn = p._db_connect()
    try:
        active_position_id = conn.execute(
            """INSERT INTO positions
               (tenant_id, position_code, name, status, is_active, created_at)
               VALUES (50100, 'PAYROLL-SITE-SO', 'Security Officer Project', 'ACTIVE', 1, ?)""",
            (p._now_ts(),),
        ).lastrowid
        conn.execute(
            """INSERT INTO positions
               (tenant_id, position_code, name, status, is_active, created_at)
               VALUES (50100, 'PAYROLL-UNUSED-DANRU', 'DANRU Unused Other Project', 'ACTIVE', 1, ?)""",
            (p._now_ts(),),
        )
        assignment = conn.execute(
            "SELECT id FROM assignments WHERE tenant_id=50100 AND site_id=50300 AND employee_id=50500 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert assignment, "Payroll fixture should include an active Project Assignment"
        conn.execute(
            "UPDATE assignments SET position_id=?, start_date=?, end_date=NULL, status='ACTIVE' WHERE id=?",
            (active_position_id, p._today_key(), assignment["id"]),
        )
        conn.commit()
        return int(active_position_id)
    finally:
        conn.close()


def test_project_rate_dropdown_contains_only_positions_used_by_selected_project(workspace_browser):
    page, _, _, _ = workspace_browser
    active_position_id = _seed_project_position_options()
    with page.expect_response(lambda response: "/api/payroll/project-position-options?" in response.url) as options_loaded:
        page.goto("/dashboard/admin/payroll?site_id=50300&setup_period=2026-07&period=2026-07", wait_until="networkidle")
    assert options_loaded.value.status == 200
    body = options_loaded.value.json()
    assert [position["id"] for position in body["data"]["positions"]] == [active_position_id]
    assert page.locator("#payrollSetupPositionBadge").inner_text().lower() == "1 jabatan aktif"
    selects = page.locator('#pdProjectRatesCard select[data-project-rate-position]')
    assert selects.count() >= 1
    assert selects.first.locator('option').evaluate_all('(options) => options.map(option => option.value)') == ['', str(active_position_id)]


def test_guide_profile_generate_persists_fields_and_canonical_overtime(workspace_browser, monkeypatch):
    from tests.test_payroll_source_ds5 import _day_cycle
    monkeypatch.setattr(p, "_payroll_project_period", lambda *_a, **_kw: _day_cycle())
    page, _, pid, _ = workspace_browser
    # Allowances are no longer mutable Saved Profile fields in the current
    # Compensation form. Existing saved values must survive profile/generate.
    p._upsert_payroll_profile_for_employee('stage5@test.local',
        allowances={'tetap':700000},deductions={'loan':350000})
    page.goto("/dashboard/admin/payroll?site_id=50300&setup_period=2026-07&period=2026-07", wait_until="networkidle")
    # A cached template can lack the newly added optional feedback node. It must
    # not turn successful profile/Payroll persistence into a fake Generate failure.
    page.locator("#payrollDetailAlert").evaluate("el => el.remove()")
    page.locator("#btnOpenPayrollGuide").click()
    page.locator("#payrollWorkflowGuideModal").wait_for(state="visible")
    assert page.locator("#payrollWorkflowGuideModal").is_visible()
    assert page.locator("#payrollWorkPlanReview, #payrollDryRunSection, #btnApproveWorkPlanReview, #btnBulkApproveWorkPlanReview, #payrollOvertimeHours, #payrollOvertimeAmount, #payrollOvertimeMultiplier").count() == 0
    page.locator('[data-payroll-open-tab="gmiReadiness"]').click()
    assert page.locator("#gmiReadiness").is_visible()
    page.locator("#payrollWorkflowGuideModal").wait_for(state="hidden")
    page.locator("#gmiTabDesign").click()
    page.locator("#btnOpenPayrollGuide").click()
    page.locator("#payrollWorkflowGuideModal").wait_for(state="visible")
    page.locator('[data-payroll-open-tab="gmiDesign"]').last.click()
    page.locator("#payrollWorkflowGuideModal").wait_for(state="hidden")
    if not page.locator('[data-pd-setup-scope="project"]').is_checked():
        page.locator('[data-pd-setup-scope="project"]').check()
    assert page.locator('#payrollProjectCalculationScheme').count() == 1
    assert page.locator('#payrollProjectCalculationSchemeSave, #payrollProjectCalculationSchemeStatus').count() == 0
    assert page.locator('#pdPolicySave').count() == 1
    select_profile(page)
    assert page.locator('#payrollProjectCalculationSchemeRow').is_visible()
    page.wait_for_function("document.querySelector('#payrollApprovedOvertimeEmployee')?.value.includes('225')")
    assert page.locator('#payrollSetupCard [title="Komponen belum disahkan / orphan"]').count() == 0
    assert page.locator('#payrollOvertimeRate').is_visible()
    assert page.locator('#pdEmployeeSalaryBaseRow .field-hint').count() == 0
    assert 'kekurangan bayar gaji bulan lalu' in page.locator('#pdEmployeeLessSalaryRow .field-hint').inner_text()
    assert page.locator('#payrollOvertimeDutyRate').count() == 0
    assert page.locator('#pdProjectOvertimeHourlyCard, #pdProjectOvertimeDutyCard').count() == 2
    assert page.locator('#pdProjectOvertimeHourlyCard').is_hidden()
    assert page.locator('#pdProjectOvertimeDutyCard').is_hidden()
    page.wait_for_function("document.querySelector('#employeeEarningDraftStatus')?.textContent.includes('Compensation belum aktif')")
    assert page.locator('#btnSaveEmployeeEarningDraft').is_hidden()
    assert page.locator('#pdEmployeeFixOtRow').is_hidden()
    assert page.locator('#pdEmployeeThrRow').is_hidden()
    assert page.locator('#pdEmployeeLessSalaryRow').is_hidden()
    duty_row = page.locator('#pdEmployeeOvertimeDutyRow')
    assert duty_row.is_visible()
    assert page.locator('#payrollOvertimeDutyRateEmployee').is_disabled()
    hourly_box = page.locator('#pdEmployeeOvertimeHourlyRow').bounding_box()
    duty_box = duty_row.bounding_box()
    assert hourly_box and duty_box and abs(hourly_box['y'] - duty_box['y']) < 2
    assert page.locator('#btnTogglePayrollSetup, #btnCancelGenerate, #btnRetryPayrollProfile').count() == 0
    assert page.locator('#btnSavePayrollProfile').inner_text() in ('Saved Profile', 'Simpan Profil Employee')
    assert page.locator('#btnLoadSavedPayrollProfile').inner_text() == 'Load Saved'
    assert page.locator('#btnGeneratePayroll').is_hidden()
    assert page.locator('#payrollTaxStatus').count() == 0
    assert page.locator('#payrollIsThrPeriod').locator('xpath=ancestor::*[contains(@class,"payroll-generate-only-section")]').count() == 1
    assert 'Log Saved' in page.locator('#payrollProfileSaveStatus').inner_text()
    page.locator('#btnPayrollProfileInfo').click()
    page.locator('#payrollProfileInfoModal.show').wait_for(state='visible')
    assert 'Eksekusi Generate Payroll dipusatkan 1 pintu' in page.locator('#payrollProfileInfoText').inner_text()
    page.locator('#btnClosePayrollProfileInfo').click()
    page.locator('#payrollProfileInfoModal').wait_for(state='hidden')
    page.locator("#salaryBase").fill("6000000")
    page.locator("#potonganTelat").fill("0")
    page.locator("#potonganAbsen").fill("0")
    page.locator('[data-payroll-deduction="loan"]').fill("350000")
    page.locator("#payrollOvertimeRate").fill("90000")
    assert page.locator('#btnGeneratePayroll').is_hidden()
    assert 'belum disimpan' in page.locator('#payrollProfileSaveStatus').inner_text()
    posted = []
    page.on("request", lambda request: posted.append(request) if request.method == "POST" and "/api/payroll/" in request.url else None)
    with page.expect_response(lambda response: "/api/payroll/profile?" in response.url and response.request.method == 'POST') as saved:
        page.locator('#btnSavePayrollProfile').click()
    assert saved.value.status == 200, saved.value.text()
    assert 'Log Saved' in page.locator('#payrollProfileSaveStatus').inner_text()
    assert page.locator('#btnGeneratePayroll').is_hidden()
    page.locator('#salaryBase').fill('6100000')
    assert page.locator('#btnGeneratePayroll').is_hidden()
    with page.expect_response(lambda response: "/api/payroll/profile?" in response.url and response.request.method == 'GET') as reloaded:
        page.locator('#btnLoadSavedPayrollProfile').click()
    assert reloaded.value.status == 200
    assert page.locator('#salaryBase').input_value() == '6000000'
    assert page.locator('#btnGeneratePayroll').is_hidden()
    page.locator('#payrollIsThrPeriod').check()
    page.locator('#payrollTenureMonths').fill('6')
    page.locator('#payrollThrAmount').fill('1000')
    if page.locator('#payrollMonthlyTaxOverride').count() > 0:
        page.locator('#payrollMonthlyTaxOverride').fill('2000')
    page.locator('#gmiTabReadiness').click()
    page.locator('#btnExecuteBatchGenerate').wait_for(state='visible')
    page.on('dialog', lambda d: d.accept())
    with page.expect_response(lambda response: "/api/payroll/generate-batch" in response.url) as generated:
        page.locator('#btnExecuteBatchGenerate').click()
    assert generated.value.status == 200, generated.value.text()
    assert [urlsplit(request.url).path for request in posted if urlsplit(request.url).path == "/api/payroll/generate-batch"] == ["/api/payroll/generate-batch"]
    rec_resp = generated.value.json()
    assert rec_resp['ok'] is True
    record = rec_resp["records"][0] if rec_resp.get("records") else None
    assert record["id"] == pid
    assert record["official_calculation_source"] == "approved_timesheet_and_overtime"
    assert record["breakdown"]["overtime"]["amount"] == pytest.approx(225000)
    assert record["tunjangan"] == 700000
    assert record["potongan_lain"] == 350000
    try:
        page.locator("#gmiRecords").wait_for(state="visible")
        page.locator("#payrollRows button", has_text="Detail").first.click()
        page.locator("#payrollDetailModal.show").wait_for()
    except Exception as error:
        raise AssertionError(page.locator("#payrollAlert").inner_text()) from error
    assert page.locator("#gmiRecords").is_visible()
    page.locator("#btnCloseDetail").click()
    profile = p._get_payroll_profile_for_employee("stage5@test.local")
    assert profile["salary_base"] == 6000000
    assert profile["potongan_telat_rate"] == profile["potongan_absen_rate"] == 0
    assert profile["tax_status"] in ("TK0", "TK1")
    assert profile["bpjs_enabled"] in (True, False)
    page.reload(wait_until="networkidle")
    select_profile(page)
    assert 'Log Saved' in page.locator('#payrollProfileSaveStatus').inner_text()
    assert page.locator("#salaryBase").input_value() == "6000000"
    assert page.locator("#potonganAbsen").input_value() == "0"
    assert p._get_payroll_profile_for_employee('stage5@test.local')['allowances']['tetap'] == 700000


def test_profile_switch_reset_error_retry_and_failed_save_do_not_generate(workspace_browser):
    page, _, _, _ = workspace_browser
    conn = p._db_connect()
    conn.execute("""INSERT INTO employees (tenant_id,nik,name,email,no_hp,address,gender,status_nikah,is_active,client_id,site_id)
        VALUES (50100,'SYN-WORKSPACE-2','Synthetic No Profile','no-profile@test.local','','','M','single',1,50200,50300)""")
    new_employee_id=conn.execute('SELECT id FROM employees WHERE email=?',('no-profile@test.local',)).fetchone()[0]
    assignment=dict(conn.execute('SELECT * FROM assignments WHERE employee_id=50500 LIMIT 1').fetchone())
    account=dict(conn.execute('SELECT * FROM users WHERE id=?',(assignment['employee_user_id'],)).fetchone())
    account.update(id=conn.execute('SELECT COALESCE(MAX(id),0)+1 FROM users').fetchone()[0],
        email='no-profile@test.local',name='Synthetic No Profile')
    conn.execute('INSERT INTO users ('+','.join(account)+') VALUES ('+','.join('?' for _ in account)+')',list(account.values()))
    assignment.pop('id'); assignment['employee_id']=new_employee_id; assignment['employee_user_id']=account['id']
    conn.execute('INSERT INTO assignments ('+','.join(assignment)+') VALUES ('+','.join('?' for _ in assignment)+')',list(assignment.values()))
    conn.commit(); conn.close()
    p._upsert_payroll_profile_for_employee("stage5@test.local", potongan_telat_rate=0, potongan_absen_rate=0)
    page.goto("/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300&setup_period=2026-07", wait_until="networkidle")
    select_profile(page)
    assert page.locator("#potonganTelat").input_value() == "0"
    page.locator("#payrollThrAmount").fill("1000000")
    select_profile(page, "no-profile@test.local")
    assert page.locator('#payrollProfileSaveStatus').inner_text() == 'Belum tersimpan'
    assert page.locator("#salaryBase").input_value() == ""
    assert p._get_payroll_profile_for_employee('no-profile@test.local') is None
    assert page.locator('#payrollShiftAllowanceEmployee').input_value() == ''
    assert page.locator("#payrollThrAmount").input_value() == ""
    page.route("**/api/payroll/profile?*", lambda route: route.fulfill(status=403, json={"ok": False, "message": "Profil tidak dapat diakses."}))
    select_profile(page, "stage5@test.local", expected_status=403)
    page.wait_for_function("document.querySelector('#payrollAlert').textContent.includes('tidak dapat diakses')")
    assert page.locator("#salaryBase").input_value() == ""
    assert page.locator("#btnSavePayrollProfile").is_disabled()
    assert page.locator('#btnGeneratePayroll').is_disabled()
    page.unroute("**/api/payroll/profile?*")
    page.locator("#btnLoadSavedPayrollProfile").click(); page.locator("#salaryBase:enabled").wait_for()
    assert page.locator("#salaryBase").input_value() == "10000000"
    attempted = []
    page.on("request", lambda request: attempted.append(request.url) if request.method == "POST" else None)
    page.route("**/api/payroll/profile?*", lambda route: route.fulfill(status=503, json={"ok": False, "message": "Simpan gagal."}) if route.request.method == 'POST' else route.continue_())
    before = p._get_payroll_by_employee_period("stage5@test.local", "2026-07")
    page.locator('#salaryBase').fill('6000000')
    assert page.locator('#btnGeneratePayroll').is_disabled()
    page.locator('#btnSavePayrollProfile').click()
    page.wait_for_function("document.querySelector('#payrollAlert').textContent.includes('Simpan gagal')")
    assert not any("/api/payroll/generate" in url for url in attempted)
    assert page.locator('#btnGeneratePayroll').is_disabled()
    assert p._get_payroll_by_employee_period("stage5@test.local", "2026-07") == before
    assert page.locator('.floating-notification[data-notification-tone="error"]').filter(has_text="Simpan gagal").is_visible()
    assert page.locator("#payrollAlert").is_hidden()


def test_cutoff_form_persists_and_returns_to_settings_tab(workspace_browser):
    page, _, _, actor = workspace_browser
    page.goto("/dashboard/admin/payroll?payroll_tab=gmiSetup", wait_until="networkidle")
    assert page.locator("#payrollCycleSchemeBadge").is_visible()
    assert page.locator("#payrollCycleSchedule").input_value() in ("MONTH_END", "MID_MONTH")
    page.locator("#payrollCutoffDay").fill("15")
    page.locator("#payrollCutoffTime").fill("23:59")
    page.locator("#payrollReviewDays").fill("2")
    page.locator("#payrollCycleEffectiveFrom").fill("2026-01-01")
    with page.expect_response(lambda response: response.request.method == "POST" and "/payroll/settings/pay-cycle-cutoff" in response.url) as saved:
        page.locator('[data-payroll-cycle-cutoff-form] [type="submit"]').click()
    assert saved.value.status == 302, saved.value.text()
    page.wait_for_url("**/payroll?payroll_tab=gmiSetup")
    assert page.locator("#gmiSetup").is_visible()
    assert page.locator("#payrollCycleSchedule").input_value() in ("MONTH_END", "MID_MONTH")
    config = p._payroll_cycle_cutoff_config(actor.tenant_id)
    assert config["cutoff_day"] == 15 and config["review_days"] == 2
    page.reload(wait_until="networkidle")
    assert page.locator("#gmiSetup").is_visible()
    assert page.locator("#payrollCutoffTime").input_value() == "23:59"


def test_export_filter_history_readonly_escaped_text_and_mobile(workspace_browser, tmp_path):
    page, _, pid, _ = workspace_browser
    hostile_name = '=SUM(1,2) <img src=x onerror="window.payrollInjected=true">'
    conn = p._db_connect()
    conn.execute("UPDATE employees SET name=? WHERE id=50500", (hostile_name,))
    conn.execute("UPDATE payroll SET official_calculation_source='attendance_summary_by_cycle' WHERE id=?", (pid,))
    conn.commit(); conn.close()
    before = p._get_payroll_by_id(pid)
    page.goto("/dashboard/admin/payroll?payroll_tab=gmiRecords&period=2026-07&site_id=50300", wait_until="networkidle")
    assert page.locator("#payrollProjectSelect").input_value() == "50300"
    assert page.locator("#siteSelect, #clientSelect").count() == 0
    page.locator("#btnTogglePayrollFilter").click()
    page.locator("#workforceScopeSelect").select_option("customer")
    page.locator("#statusSelect").select_option("draft")
    page.locator("#btnClosePayrollFilter").click()
    with page.expect_response(lambda response: "/api/payroll/list?" in response.url) as listed:
        page.locator("#btnLoadPayroll").click()
    assert listed.value.status == 200
    page.locator("#payrollRows button").first.wait_for()
    assert hostile_name in page.locator("#payrollRows").inner_text()
    assert page.locator("#payrollRows img").count() == 0
    assert page.evaluate("window.payrollInjected === undefined")
    assert page.locator("#btnExportCsv").inner_text() == "Export CSV"
    with page.expect_response(lambda response: "/api/payroll/list?" in response.url) as exported, page.expect_download() as downloaded:
        page.locator("#btnExportCsv").click()
    assert parse_qs(urlsplit(listed.value.url).query) == parse_qs(urlsplit(exported.value.url).query)
    downloaded.value.save_as(tmp_path / "export.csv")
    csv_rows = list(csv.reader(StringIO((tmp_path / "export.csv").read_text())))
    assert len(csv_rows) == 2
    assert csv_rows[1][0] == "'" + hostile_name
    assert len(csv_rows[0]) == len(csv_rows[1]) == 69
    page.locator("#payrollRows button").first.click(); page.locator("#payrollDetailModal.show").wait_for()
    assert "Legacy" in page.locator("#detailOfficialSource").inner_text()
    assert page.locator("#btnSavePayroll").is_disabled()
    assert page.locator("#btnApprovePayroll").is_disabled()
    page.locator("#btnCloseDetail").click()
    page.locator("#periodSelect").select_option("")
    page.locator("#gmiTabSetup").click()
    assert page.locator("#payrollSetupCard").is_hidden()
    page.locator("#gmiTabDesign").click()
    page.locator("#btnOpenPayrollGuide").click()
    page.locator("#payrollWorkflowGuideModal").wait_for(state="visible")
    page.locator('[data-payroll-open-tab="gmiDesign"]').first.click()
    assert page.locator("#gmiDesign").is_visible()
    for theme in ("light", "dark"):
        page.evaluate("theme => document.documentElement.dataset.theme=theme", theme)
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.locator("#gmiTabRecords").click()
        assert page.locator("#payrollKpis").evaluate("el => getComputedStyle(el).gridTemplateColumns.split(' ').length") == 1
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.locator("#gmiTabDesign").click()
        page.locator("#gmiTabSetup").click()
        assert page.locator("#generateForm").is_hidden()
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.locator("#gmiTabDesign").click()
        page.locator("#btnOpenPayrollGuide").click()
        page.locator("#payrollWorkflowGuideModal").wait_for(state="visible")
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        page.locator("#btnClosePayrollGuide").click()
        page.locator("#payrollWorkflowGuideModal").wait_for(state="hidden")
    assert p._get_payroll_by_id(pid) == before
