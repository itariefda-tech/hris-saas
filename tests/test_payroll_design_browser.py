"""Setup Payroll browser verification against disposable PMR source fixtures."""
import os
from pathlib import Path
import pytest
import app as p
from tests.test_payroll_setup import payroll, pmr_setup  # noqa: F401
from tests.test_payroll_workspace_browser import workspace_browser  # noqa: F401


def test_pmr_setup_source_rates_validation_save_reload_alert_retry_and_mobile(pmr_setup, workspace_browser):
    page, _, _, _ = workspace_browser
    _, _, _, other_site_id = pmr_setup
    page.goto('/dashboard/admin/payroll?payroll_tab=gmiDesign&site_id=50300', wait_until='networkidle')
    assert page.locator('#gmiTabDesign').inner_text() == 'Setup Payroll'
    assert page.locator('#pdForm').is_visible()
    assert not page.locator('#payrollSetupScopeAlert').count()
    assert page.locator('#pdSetupPeriod').input_value() == ''
    assert page.locator('#pdPosition').is_disabled()
    assert page.locator('#pdCalculate').is_disabled()
    assert page.locator('#pdTabs').get_attribute('hidden') is None
    for field in page.locator('#pdConfig label').all():
        assert field.evaluate('el => getComputedStyle(el).textAlign') == 'left'
    page.locator('#pdSetupPeriod').fill('2026-07')
    page.locator('#pdPosition').select_option('07:SO')
    assert page.locator('#pdScheduledDays').inner_text() == '20'
    page.locator('#pdTabComponents').click()
    assert page.locator('#pdEarningRows tr').count() == 7
    assert page.locator('#pdEarningRows tr[data-code=BASE] input').input_value() == '3500000'
    assert page.locator('#pdEarningRows tr[data-code=OTHER] input').input_value() == ''
    assert 'Belum diisi pada Excel' in page.locator('#pdEarningRows tr[data-code=OTHER]').inner_text()
    page.locator('#pdEarningRows tr[data-code=OTHER] input').fill('0')
    page.locator('#pdEarningRows tr[data-code=BASE] input').fill('3600000')
    page.locator('#pdSave').click()
    assert 'tersimpan di browser' in page.locator('#pdMessage').inner_text()
    with page.expect_response(lambda r: '/api/payroll/setup?' in r.url and r.request.method == 'POST') as result:
        page.locator('#pdCalculate').click()
    assert result.value.status == 200
    assert result.value.json()['data']['final_net_pay'] is None
    assert 'Konfigurasi setup lengkap' in page.locator('#pdResults').inner_text()
    assert '2026-06-16' in page.locator('#pdResults').inner_text()
    page.locator('#pdTabComponents').click()
    page.locator('#pdEarningRows tr[data-code=BASE] input').fill('3700000')
    assert 'Konfigurasi setup lengkap' not in page.locator('#pdResults').inner_text()
    page.reload(wait_until='networkidle')
    page.locator('#pdTabComponents').click()
    assert page.locator('#pdEarningRows tr[data-code=BASE] input').input_value() == '3600000'
    page.locator('#pdTabConfig').click()
    page.locator('#pdPosition').select_option('07:DANRU')
    page.locator('#pdTabComponents').click()
    page.locator('#pdEarningRows tr[data-code=BASE] input').fill('4100000')
    page.locator('#pdEarningRows tr[data-code=OTHER] input').fill('0')
    page.locator('#pdSave').click()
    page.locator('#pdTabConfig').click()
    page.locator('#pdPosition').select_option('07:SO')
    page.locator('#pdTabComponents').click()
    assert page.locator('#pdEarningRows tr[data-code=BASE] input').input_value() == '3600000'
    page.locator('#pdSave').click()
    page.route('**/api/payroll/setup?*', lambda route: route.fulfill(status=503, json={'ok': False}))
    page.locator('#pdCalculate').click()
    page.wait_for_function("document.querySelector('#pdMessage').textContent.includes('coba lagi')")
    assert page.locator('#pdResults').inner_text() == ''
    page.unroute('**/api/payroll/setup?*')
    page.locator('#pdCalculate').click()
    page.wait_for_function("document.querySelector('#pdResults').textContent.includes('Konfigurasi setup lengkap')")
    page.locator('#pdTabConfig').click()
    page.locator('#pdSetupPeriod').fill('2026-08')
    assert page.locator('#pdPosition').input_value() == ''
    assert page.locator('#pdCalculate').is_disabled()
    page.locator('#pdPosition').select_option('08:DANRU')
    page.locator('#pdTabComponents').click()
    assert page.locator('#pdEarningRows tr[data-code=BASE] input').input_value() == '4000000'
    page.locator('#pdReset').click()
    for theme in ('dark', 'light'):
        page.evaluate('theme => document.documentElement.dataset.theme=theme', theme)
        for width in (1440, 390):
            page.set_viewport_size({'width': width, 'height': 1000})
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            assert all(label.evaluate('el => getComputedStyle(el).textAlign') == 'left' for label in page.locator('#pdConfig label').all())
            screenshot_dir = os.environ.get('PAYROLL_DESIGN_SCREENSHOT_DIR')
            if screenshot_dir:
                page.screenshot(path=str(Path(screenshot_dir) / f'payroll-setup-{theme}-{width}.png'), full_page=True)
    assert 'simulasi' not in page.locator('#gmiDesign').inner_text().lower()
    assert 'contoh' not in page.locator('#gmiDesign').inner_text().lower()
    with page.expect_navigation(wait_until='networkidle'):
        page.locator('#payrollProjectSelect').select_option(str(other_site_id))
    assert page.locator('#pdForm').is_hidden()
    assert page.locator('#payrollSetupScopeAlert').is_visible()
    assert 'belum siap disetup' in page.locator('#pdMessage').inner_text()
    page.locator('#gmiTabStart').click()
    assert page.locator('#payrollSetupScopeAlert').is_visible()
    with page.expect_navigation(wait_until='networkidle'):
        page.locator('#payrollProjectSelect').select_option('50300')
    page.locator('#gmiTabDesign').click()
    assert page.locator('#pdSetupPeriod').input_value() == '2026-07'
    page.locator('#pdTabComponents').click()
    assert page.locator('#pdEarningRows tr[data-code=BASE] input').input_value() == '3600000'
