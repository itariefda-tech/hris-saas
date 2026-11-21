import pytest
import app as p
from tests.test_payroll_batch1_safety import payroll
from tests.test_outsource_enterprise_playwright_smoke import _ServerThread, _free_port, _launch_chromium, _login_browser_context, sync_playwright
_authenticated_current_user = p._current_user

@pytest.mark.skipif(sync_playwright is None, reason='Playwright missing')
def test_matrix_browser_desktop_mobile_retry_reload(payroll, monkeypatch):
    application, actor, _, _ = payroll
    monkeypatch.setattr(p, '_current_user', _authenticated_current_user)
    monkeypatch.setattr(p, '_company_profile_onboarding_gate_denial', lambda *a, **k: None)
    conn=p._db_connect()
    conn.execute('UPDATE users SET password_hash=? WHERE id=?', (p._generate_password_hash('secret123'),actor.id))
    conn.commit();conn.close()
    server=_ServerThread(application,_free_port());base=f'http://127.0.0.1:{server.server.server_port}';server.start()
    try:
        with sync_playwright() as pw:
            browser=_launch_chromium(pw)
            context=browser.new_context(base_url=base,viewport={'width':1440,'height':1000})
            _login_browser_context(context,base,actor.email)
            page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto('/dashboard/admin/payroll',wait_until='networkidle')
            page.locator('#gmiTabReadiness').click()
            def query():
                page.locator('#gmiFilter [name=period_start]').fill('2026-07-18')
                page.locator('#gmiFilter [name=period_end]').fill('2026-07-18')
                page.locator('#gmiFilter [type=submit]').click()
                page.locator('#gmiRows button').first.wait_for()
            query()
            page.locator('#gmiView').select_option('detailed')
            page.locator('#gmiRows button').first.click()
            page.locator('#gmiDetails summary').filter(has_text='Technical trace').first.click()
            assert 'source revision:' in page.locator('#gmiDetails').inner_text()
            assert 'BLOCKED' in page.locator('#gmiRows').inner_text()
            assert page.locator('#gmiDetails a[href*=payroll-finance]').count() > 0
            assert 'period_start=2026-07-18' in page.locator('#gmiDetails a[href*=timesheets]').first.get_attribute('href')
            old_trace=page.locator('#gmiDetails').inner_text()
            conn=p._db_connect()
            conn.execute('UPDATE payroll_employee_profiles SET salary_base=0 WHERE employee_id=50500')
            conn.commit();conn.close()
            page.locator('#gmiRetry').click();page.locator('#gmiRows button').first.wait_for()
            page.locator('#gmiRows button').first.click()
            assert page.locator('#gmiDetails').inner_text()!=old_trace
            assert 'Gaji belum tersedia' in page.locator('#gmiDetails').inner_text()
            assert page.locator('#gmiDetails').get_by_text('Snapshot Payroll tersimpan',exact=True).is_visible()
            page.locator('#gmiDetails summary').filter(has_text='Payroll #').first.click()
            assert 'Net tersimpan:' in page.locator('#gmiDetails').inner_text()
            source=context.new_page()
            work_url=page.locator('#gmiDetails a[href*=timesheets]').first.get_attribute('href')
            with source.expect_response(lambda r: '/api/timesheets?' in r.url and 'employee_id=50500' in r.url) as listing:
                source.goto(work_url,wait_until='networkidle')
            assert listing.value.status==200
            assert all(row['employee_id']==50500 for row in listing.value.json()['data'])
            with source.expect_response(lambda r: '/api/timesheets?' in r.url and 'employee_id=50500' in r.url) as ot_listing:
                source.locator('a.hr-binder-tab[href*=overtime]').click()
            assert ot_listing.value.status==200
            assert all(row['employee_id']==50500 for row in ot_listing.value.json()['data'])
            assignment_url=page.locator('#gmiDetails a[href*=assignments]').first.get_attribute('href')
            assert source.goto(assignment_url,wait_until='networkidle').status==200
            assert source.locator('[name=employee_id][type=hidden]').first.input_value()=='50500'
            assert source.locator('[name=period_start]').first.input_value()=='2026-07-18'
            source.reload(wait_until='networkidle')
            assert source.locator('[name=employee_id][type=hidden]').first.input_value()=='50500'
            source.close()
            page.locator('#gmiTabRecords').click()
            assert page.locator('#gmiRecords').is_visible() and not page.locator('#gmiReadiness').is_visible()
            page.locator('#gmiTabRecords').press('ArrowRight')
            assert page.locator('#gmiSetup').is_visible()
            page.locator('#gmiTabReadiness').click()

            page.locator('#gmiStatus').select_option('READY')
            assert 'Tidak ada hasil' in page.locator('#gmiRows').inner_text()
            page.locator('#gmiStatus').select_option('')
            page.route('**/api/payroll/readiness/matrix?*',lambda route:route.fulfill(status=503,json={'ok':False}))
            page.locator('#gmiRetry').click()
            page.wait_for_function("document.querySelector('#gmiMessage').textContent.includes('coba lagi')")
            assert page.locator('#gmiRows button').count()==0
            page.unroute('**/api/payroll/readiness/matrix?*')
            page.locator('#gmiRetry').click();page.locator('#gmiRows button').first.wait_for()
            page.evaluate("document.documentElement.dataset.theme='light'")
            assert page.locator('#gmiReadiness').is_visible()
            page.set_viewport_size({'width':390,'height':844})
            assert page.locator('#gmiReadiness').evaluate('(el)=>el.getBoundingClientRect().width') <= 390
            page.reload(wait_until='networkidle')
            page.locator('#gmiRows button').first.wait_for()
            assert page.locator('#gmiFilter [name=period_start]').input_value()=='2026-07-18'
            assert errors==[]
            browser.close()
    finally:
        server.stop()
