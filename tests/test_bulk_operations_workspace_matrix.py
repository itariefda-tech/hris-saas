"""Disposable API and real-browser regressions for the shared bulk matrix."""
from contextlib import contextmanager
import sqlite3

import pytest

import app as presensi
from tests.test_bulk_operations_workspace_batch1 import (
    batch1_app, _ServerThread, _free_port, _launch_chromium, _login,
    _profile, sync_playwright,
)
from tests.test_assignment_ui_phase_d import assignment_phase_d_db, _login as assignment_login


@contextmanager
def browser_workspace(application):
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    client = application.test_client()
    _login(client)
    cookie = client.get_cookie("session")
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            context.add_cookies([{"name": "session", "value": cookie.value, "url": base_url}])
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            yield page, errors
            context.close()
            browser.close()
    finally:
        server.stop()


def wait_rows(page):
    page.wait_for_function("document.querySelector('[data-matrix-scroll]').getAttribute('aria-busy') === 'false'")


def assert_bulk_navigation(page):
    nav = page.locator('#dashboardNavigation')
    link = nav.locator('#featuresSubmenu a[href="/dashboard/admin/bulk-operations"]')
    assert link.count() == 1
    assert link.get_attribute('aria-current') == 'page'
    assert link.evaluate('node => node.parentElement.id') == 'featuresSubmenu'
    assert nav.locator('a.active').count() == 2
    assert nav.locator('.features-disclosure.active').count() == 1
    assert page.locator('.bulk-header__actions').get_by_role('link', name='Buka List Employee', exact=True).is_visible()


def paste(page, selector, value):
    page.locator(selector).evaluate("""(element, value) => {
        const clipboardData = new DataTransfer();
        clipboardData.setData('text/plain', value);
        element.dispatchEvent(new ClipboardEvent('paste', {clipboardData, bubbles: true, cancelable: true}));
    }""", value)


def test_matrix_api_projects_canonical_context_and_site_filter(assignment_phase_d_db):
    conn = presensi._db_connect()
    conn.execute("UPDATE employee_employments SET department_name='Operations',position_name='Operator' WHERE employee_id=81101")
    # A legacy Employee Site must not masquerade as canonical dated placement.
    conn.execute("UPDATE employees SET site_id=811 WHERE id=81101")
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        assignment_login(client)
        result = client.get('/dashboard/admin/bulk-operations/employee/rows?q=PHD-NO-ACCOUNT').get_json()['data']
        assert result['pagination']['total'] == 1
        row = result['items'][0]
        assert row['department_name'] == 'Operations'
        assert row['position_name'] == 'Operator'
        assert row['assignment_label'] == '-'
        assert set(row) == {'employee_id', 'employee_number', 'full_name', 'employment_status', 'department_name', 'position_name', 'assignment_label', 'uniform', 'row_version'}
        assert client.get('/dashboard/admin/bulk-operations/employee/rows?site_id=811').get_json()['data']['items'] == []
        selection = client.post('/dashboard/admin/bulk-operations/employee/selection', json={
            'mode': 'all_filtered', 'filters': {'site_id': 811},
        }, headers={'X-CSRF-Token': 'csrf-phase-d'})
        assert selection.status_code == 422
        conn = presensi._db_connect()
        conn.execute("""INSERT INTO assignments(employee_id,tenant_id,client_id,site_id,start_date,status,created_at)
                        VALUES(81101,1,811,811,'2020-01-01','ACTIVE',CURRENT_TIMESTAMP)""")
        conn.commit()
        conn.close()
        scoped = client.get('/dashboard/admin/bulk-operations/employee/rows?site_id=811').get_json()['data']
        assert [row['employee_id'] for row in scoped['items']] == [81101]
        assert scoped['items'][0]['assignment_label'] == 'Phase D Site'
        last_page = client.get('/dashboard/admin/bulk-operations/employee/rows?site_id=811&page=999&per_page=25').get_json()['data']
        assert last_page['pagination'] == {'page': 1, 'per_page': 25, 'pages': 1, 'total': 1}
        assert last_page['items'] == scoped['items']


@pytest.mark.skipif(sync_playwright is None, reason='Playwright is not installed')
def test_matrix_browser_compact_frozen_shared_domains_and_filter_reload(batch1_app):
    application, path = batch1_app
    long_name = 'Alpha Employee With A Long Operational Name Without Truncation'
    with sqlite3.connect(path) as conn:
        conn.execute('UPDATE employees SET full_name=? WHERE id=9101', (long_name,))
    with browser_workspace(application) as (page, errors):
        page.goto('/dashboard/admin/bulk-operations?domain=assignment&join_from=2020-01-01', wait_until='networkidle')
        assert_bulk_navigation(page)
        wait_rows(page)
        assert page.locator('[data-employee-matrix]').is_visible()
        assert page.locator('[data-domain-panel="assignment"]').is_visible()
        for domain in ('position', 'employment', 'roster'):
            assert page.locator(f'[data-domain-panel="{domain}"]').is_hidden()
        assert page.locator('[data-uniform-controls]').first.is_hidden()
        page.locator('[data-bulk-domain="employee"]').click()
        row = page.locator('tr[data-employee-id="9101"]')
        assert page.locator('[data-bulk-state]').is_hidden()
        assert page.get_by_text('Scope: seluruh Employee dalam tenant yang dapat Anda akses.', exact=True).count() == 0
        assert page.get_by_text('Geser horizontal untuk melihat seluruh kolom.', exact=False).count() == 0
        selection = page.locator('[data-selection-label]')
        field = page.locator('[data-fill-field]')
        value = page.locator('[data-fill-value]')
        apply = page.locator('[data-fill-apply]')
        field_label = field.locator('xpath=..').locator('span')
        value_label = value.locator('xpath=..').locator('span')
        assert field.locator('xpath=..').evaluate("node => getComputedStyle(node).flexDirection") == 'row'
        assert field.locator('xpath=..').evaluate("node => getComputedStyle(node).gap") == '5px'
        assert abs(field.bounding_box()['x'] - field_label.bounding_box()['x'] - field_label.bounding_box()['width'] - 5) < 1
        assert abs(value.bounding_box()['x'] - value_label.bounding_box()['x'] - value_label.bounding_box()['width'] - 5) < 1
        assert abs(selection.bounding_box()['y'] - field.bounding_box()['y']) < 2
        assert abs(field.bounding_box()['y'] - value.bounding_box()['y']) < 2
        assert abs((apply.bounding_box()['y'] + apply.bounding_box()['height']) - (field.bounding_box()['y'] + field.bounding_box()['height'])) < 2
        assert value.bounding_box()['width'] < selection.bounding_box()['width']
        assert row.locator('.bulk-identity').inner_text() == long_name
        assert page.locator('.bulk-matrix thead th').evaluate_all("headers => headers.slice(1, 3).map(header => header.textContent.trim())") == ['Employee', 'NIP']
        assert not row.locator('.bulk-employee-number').evaluate("node => node.classList.contains('bulk-freeze')")
        for theme in ('dark', 'light'):
            page.evaluate('(theme) => document.documentElement.dataset.theme = theme', theme)
            assert row.bounding_box()['height'] <= 40
            assert row.locator('td').evaluate_all("cells => cells.every(cell => getComputedStyle(cell).whiteSpace === 'nowrap')")
            assert page.locator('.bulk-identity').first.evaluate('node => node.scrollWidth <= node.clientWidth')
            assert page.locator('[data-bulk-filter] button[type="submit"]').evaluate('node => getComputedStyle(node).backgroundImage').startswith('linear-gradient(135deg, rgb(37, 99, 235)')
            page.screenshot(path=str(path.parent / f'bulk-matrix-{theme}-desktop.png'), full_page=True)
        scroller = page.locator('[data-matrix-scroll]')
        frozen = row.locator('.bulk-freeze-name')
        nip = row.locator('.bulk-employee-number')
        before = frozen.bounding_box()['x']
        nip_before = nip.bounding_box()['x']
        scroller.evaluate('node => { node.scrollLeft = 500; }')
        page.wait_for_function("document.querySelector('[data-matrix-scroll]').scrollLeft > 0")
        assert abs(frozen.bounding_box()['x'] - before) < 1
        assert nip.bounding_box()['x'] < nip_before - 100
        assert frozen.evaluate('node => getComputedStyle(node).backgroundColor') != 'rgba(0, 0, 0, 0)'
        scroller.evaluate('node => { node.scrollLeft = 0; }')
        row.locator('input[type="checkbox"]').check()
        for domain in ('assignment', 'position', 'employment', 'roster'):
            page.locator(f'[data-bulk-domain="{domain}"]').click()
            assert row.is_visible()
            assert row.locator('input[type="checkbox"]').is_checked()
            assert page.locator(f'[data-domain-panel="{domain}"]').is_visible()
        page.set_viewport_size({'width': 390, 'height': 844})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        frozen_before = frozen.bounding_box()['x']
        before = nip.bounding_box()['x']
        scroller.evaluate('node => { node.scrollLeft = 400; }')
        assert nip.bounding_box()['x'] < before - 100
        assert abs(frozen.bounding_box()['x'] - frozen_before) < 1
        assert row.locator('.bulk-freeze-name').evaluate('node => getComputedStyle(node).position') == 'sticky'
        page.screenshot(path=str(path.parent / 'bulk-matrix-light-mobile.png'), full_page=True)
        page.set_viewport_size({'width': 1440, 'height': 1000})
        page.get_by_role('button', name='Hapus filter Bergabung sejak').click()
        wait_rows(page)
        assert 'join_from' not in page.url
        page.locator('[data-bulk-search] [name="q"]').fill('Beta')
        page.locator('[data-bulk-search]').get_by_role('button', name='Cari Employee', exact=True).click()
        wait_rows(page)
        assert page.locator('[data-kpi-total]').inner_text() == '1'
        page.reload(wait_until='networkidle')
        assert_bulk_navigation(page)
        wait_rows(page)
        assert page.locator('[data-bulk-search] [name="q"]').input_value() == 'Beta'
        assert page.locator('[data-bulk-rows] tr[data-employee-id]').count() == 1
        page.locator('[data-bulk-search] [name="q"]').fill('')
        page.locator('[data-bulk-search] [name="q"]').press('Enter')
        wait_rows(page)
        assert page.locator('[data-kpi-total]').inner_text() == '2'
        assert errors == []


@pytest.mark.skipif(sync_playwright is None, reason='Playwright is not installed')
def test_matrix_side_filter_stages_reset_apply_and_independent_search(batch1_app):
    application, path = batch1_app
    with sqlite3.connect(path) as conn:
        conn.execute("UPDATE employees SET is_active=0 WHERE id=9102")
        conn.execute("UPDATE employee_employments SET employment_status='inactive' WHERE employee_id=9102")
    with browser_workspace(application) as (page, errors):
        page.goto('/dashboard/admin/bulk-operations?status=active&join_from=2020-01-01', wait_until='networkidle')
        wait_rows(page)
        panel = page.locator('[data-bulk-filter]')
        toggle = page.locator('[data-bulk-filter-toggle]')
        search = page.locator('[data-bulk-search] [name="q"]')
        assert panel.get_attribute('data-ui-route') == 'ui.side-filter-panel.v1.bulk-operations'
        assert panel.is_hidden() and search.is_visible()
        assert toggle.locator('svg').count() == 1
        assert 'Filter' not in toggle.inner_text()
        assert abs(search.bounding_box()['y'] - toggle.bounding_box()['y']) < 2
        assert page.locator('[data-bulk-rows] tr[data-employee-id]').count() == 1
        requests = []
        page.on('request', lambda request: requests.append(request.url) if '/employee/rows?' in request.url else None)
        toggle.click()
        assert panel.is_visible()
        trigger_box, panel_box = toggle.bounding_box(), panel.bounding_box()
        assert panel_box['x'] + panel_box['width'] <= trigger_box['x']
        assert abs(panel_box['y'] - trigger_box['y']) < 2
        for theme in ('dark', 'light'):
            page.evaluate('(theme) => document.documentElement.dataset.theme = theme', theme)
            assert panel.evaluate('node => node.scrollWidth <= node.clientWidth')
            assert panel.locator('.employee-filter-panel-header').evaluate('node => node.scrollWidth <= node.clientWidth')
            page.screenshot(path=str(path.parent / f'bulk-side-filter-{theme}.png'), full_page=True)
        url_before = page.url
        panel.get_by_role('button', name='Reset filter', exact=True).click()
        assert panel.is_visible() and page.url == url_before and requests == []
        assert panel.locator('[name="status"]').input_value() == ''
        assert panel.locator('[name="sort"]').input_value() == 'name'
        assert panel.locator('[data-efp-badge]').is_hidden()
        assert page.locator('tr[data-employee-id="9101"]').is_visible()
        panel.locator('[name="status"]').select_option('inactive')
        assert requests == []
        panel.get_by_role('button', name='Apply', exact=True).click()
        wait_rows(page)
        assert panel.is_hidden()
        assert 'status=inactive' in page.url and 'join_from' not in page.url
        assert page.locator('tr[data-employee-id="9102"]').is_visible()
        search.fill('Beta')
        search.press('Enter')
        wait_rows(page)
        page.reload(wait_until='networkidle')
        wait_rows(page)
        assert search.input_value() == 'Beta'
        assert panel.locator('[name="status"]').input_value() == 'inactive'
        toggle.click()
        panel.locator('[name="status"]').select_option('active')
        page.keyboard.press('Escape')
        assert panel.is_hidden() and toggle.evaluate('node => node === document.activeElement')
        search.fill('Alpha')
        search.press('Enter')
        wait_rows(page)
        assert page.locator('[data-kpi-total]').inner_text() == '0'
        assert 'status=inactive' in page.url
        assert 'Inactive' in page.get_by_role('button', name='Hapus filter Status', exact=True).inner_text()
        toggle.click()
        assert panel.locator('[name="status"]').input_value() == 'active'
        panel.get_by_role('button', name='Apply', exact=True).click()
        wait_rows(page)
        page.locator('[data-employee-id="9101"][data-field="shirt_size"]').fill('XL')
        toggle.click()
        panel.get_by_role('button', name='Reset filter', exact=True).click()
        assert page.locator('[data-kpi-dirty]').inner_text() == '1'
        page.once('dialog', lambda dialog: dialog.dismiss())
        panel.get_by_role('button', name='Apply', exact=True).click()
        assert panel.is_visible() and 'status=active' in page.url
        assert page.locator('[data-kpi-dirty]').inner_text() == '1'
        page.once('dialog', lambda dialog: dialog.accept())
        panel.get_by_role('button', name='Apply', exact=True).click()
        wait_rows(page)
        assert panel.is_hidden() and page.locator('[data-kpi-dirty]').inner_text() == '0'
        page.set_viewport_size({'width': 390, 'height': 844})
        toggle.click()
        trigger_box, panel_box = toggle.bounding_box(), panel.bounding_box()
        assert panel_box['y'] >= trigger_box['y'] + trigger_box['height']
        assert panel_box['x'] >= 0 and panel_box['x'] + panel_box['width'] <= 390
        assert panel_box['y'] + panel_box['height'] <= 844
        assert panel.locator('.employee-filter-panel-body').evaluate('node => getComputedStyle(node).overflowY') == 'auto'
        page.screenshot(path=str(path.parent / 'bulk-side-filter-mobile.png'), full_page=True)
        panel.get_by_role('button', name='Tutup filter panel').click()
        assert panel.is_hidden() and errors == []


@pytest.mark.skipif(sync_playwright is None, reason='Playwright is not installed')
@pytest.mark.parametrize('viewport', [{'width': 1440, 'height': 700}, {'width': 390, 'height': 844}])
def test_matrix_side_filter_spacing_stays_fixed_during_page_scroll(batch1_app, viewport):
    application, path = batch1_app
    with browser_workspace(application) as (page, errors):
        page.set_viewport_size(viewport)
        page.goto('/dashboard/admin/bulk-operations', wait_until='networkidle')
        wait_rows(page)
        panel = page.locator('[data-bulk-filter]')
        page.locator('[data-bulk-filter-toggle]').click()
        body = panel.locator('.employee-filter-panel-body')

        def field_geometry():
            return body.evaluate('''node => [...node.querySelectorAll('.employee-filter-field')].map(field => {
                const label = field.querySelector('span').getBoundingClientRect();
                const input = field.querySelector('.input').getBoundingClientRect();
                const box = field.getBoundingClientRect();
                return [box.height, label.top - box.top, input.top - label.bottom, box.bottom - input.bottom];
            }).flat()''')

        before = field_geometry()
        panel_height = panel.bounding_box()['height']
        page_scroll = page.evaluate('window.scrollY')
        panel_top = panel.bounding_box()['y']
        page.mouse.move(viewport['width'] - 2, viewport['height'] - 10)
        page.mouse.wheel(0, 260)
        page.wait_for_function('(previous) => window.scrollY > previous', arg=page_scroll)
        page.wait_for_function('(previous) => document.querySelector("[data-bulk-filter]").getBoundingClientRect().top < previous', arg=panel_top)
        assert panel.bounding_box()['height'] == pytest.approx(panel_height, abs=1)
        assert field_geometry() == pytest.approx(before, abs=1)

        # Scroll the panel itself without moving the page or resizing its contents.
        page_scroll_after = page.evaluate('window.scrollY')
        body.hover()
        page.mouse.wheel(0, 180)
        page.wait_for_function('document.querySelector(".bulk-side-filter .employee-filter-panel-body").scrollTop > 0')
        assert page.evaluate('window.scrollY') == page_scroll_after
        assert panel.bounding_box()['height'] == pytest.approx(panel_height, abs=1)
        assert field_geometry() == pytest.approx(before, abs=1)

        # Returning upward preserves the opening height and keeps the panel in view.
        page.evaluate('(top) => window.scrollTo({top, behavior: "instant"})', page_scroll)
        page.wait_for_function('(top) => window.scrollY === top', arg=page_scroll)
        page.wait_for_function('''() => {
            const box = document.querySelector('[data-bulk-filter]').getBoundingClientRect();
            return box.top >= 12 && box.bottom <= innerHeight - 11;
        }''')
        assert panel.bounding_box()['height'] == pytest.approx(panel_height, abs=1)
        assert field_geometry() == pytest.approx(before, abs=1)
        page.set_viewport_size({**viewport, 'height': 560})
        page.wait_for_function('document.querySelector("[data-bulk-filter]").getBoundingClientRect().bottom <= 549')
        assert field_geometry() == pytest.approx(before, abs=1)
        page.screenshot(path=str(path.parent / 'bulk-filter-scroll-stable.png'), full_page=True)
        assert panel.is_visible()
        assert errors == []


@pytest.mark.skipif(sync_playwright is None, reason='Playwright is not installed')
def test_matrix_browser_paste_selection_scope_atomic_apply_retry_and_reload(batch1_app):
    application, path = batch1_app
    with browser_workspace(application) as (page, errors):
        page.goto('/dashboard/admin/bulk-operations', wait_until='networkidle')
        wait_rows(page)
        shirt = '[data-employee-id="9101"][data-field="shirt_size"]'
        paste(page, shirt, 'XL\t34\nL\t32')
        assert page.locator(shirt).input_value() == 'XL'
        assert page.locator('[data-employee-id="9102"][data-field="pants_size"]').input_value() == '32'
        assert page.locator('[data-kpi-cells]').inner_text() == '4'
        assert _profile(path, 9101)['shirt_size'] == 'M'
        page.once('dialog', lambda dialog: dialog.accept())
        page.locator('tr[data-employee-id="9101"] input[type="checkbox"]').uncheck()
        assert page.locator(shirt).input_value() == 'M'
        assert page.locator('[data-kpi-cells]').inner_text() == '2'
        page.once('dialog', lambda dialog: dialog.accept())
        page.locator('[data-bulk-discard]').click()
        paste(page, '[data-employee-id="9102"][data-field="helmet_size"]', 'A\tB')
        assert page.locator('[data-kpi-cells]').inner_text() == '0'
        assert 'Paste dibatalkan' in page.locator('[data-bulk-state]').inner_text()
        page.locator('[data-select-filtered]').check()
        assert page.locator('[data-select-filtered]').is_checked()
        assert page.locator('[data-select-page]').is_checked()
        assert page.locator('[data-kpi-selected]').inner_text() == '2'
        page.locator('[data-fill-value]').fill('XXL')
        page.locator('[data-fill-apply]').click()
        assert page.locator(shirt).input_value() == 'XXL'
        assert page.locator(shirt).get_attribute('readonly') is not None
        assert page.locator('[data-kpi-cells]').inner_text() == '2'
        page.locator('[data-bulk-domain="assignment"]').click()
        # Unsaved Employee changes cannot be silently discarded by a domain command.
        error = page.evaluate("async () => { try { await BulkOperationsWorkspace.freezeCommandSelection(); } catch(e) { return e.message; } }")
        assert 'buang perubahan ukuran' in error
        page.locator('[data-bulk-domain="employee"]').click()
        page.locator('[data-bulk-review]').click()
        page.locator('[data-review-modal]').wait_for(state='visible')
        assert page.locator('[data-review-rows]').get_by_text('VALID', exact=True).count() == 2
        assert _profile(path, 9101)['shirt_size'] == 'M'
        # Simulate a lost response after the server has committed. Retry must reuse its key.
        keys = []
        def lose_first_response(route):
            keys.append(route.request.headers['idempotency-key'])
            response = route.fetch()
            assert response.ok
            if len(keys) == 1:
                route.abort('failed')
            else:
                route.fulfill(response=response)
        page.route('**/bulk-operations/employee/apply', lose_first_response)
        page.once('dialog', lambda dialog: dialog.accept())
        page.locator('[data-bulk-apply]').click()
        page.wait_for_function("!document.querySelector('[data-bulk-apply]').disabled")
        assert _profile(path, 9101)['shirt_size'] == 'XXL'
        page.once('dialog', lambda dialog: dialog.accept())
        page.locator('[data-bulk-apply]').click()
        page.locator('[data-review-message]').filter(has_text='berhasil diperbarui').wait_for()
        assert len(keys) == 2 and keys[0] == keys[1]
        assert _profile(path, 9102)['shirt_size'] == 'XXL'
        page.locator('[data-review-close]').click()
        page.reload(wait_until='networkidle')
        wait_rows(page)
        assert page.locator(shirt).input_value() == 'XXL'
        assert page.locator('[data-kpi-cells]').inner_text() == '0'
        assert errors == []
    with sqlite3.connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM bulk_operation_batches WHERE status='COMPLETED'").fetchone()[0] == 1


@pytest.mark.skipif(sync_playwright is None, reason='Playwright is not installed')
def test_matrix_browser_pagination_preserves_stale_version_and_recovers_load_failure(batch1_app):
    application, path = batch1_app
    with sqlite3.connect(path) as conn:
        conn.executemany("""INSERT INTO employees(id,nik,employee_number,name,full_name,email,
                            no_hp,address,gender,status_nikah,is_active,tenant_id,created_at)
                            VALUES(?,?,?,?,?,?,?,'Synthetic address','male','single',1,1,CURRENT_TIMESTAMP)""",
                         [(9300+i, f'MATRIX-{i:03}', f'MATRIX-{i:03}', f'Extra {i:03}', f'Extra {i:03}', f'matrix-{i}@example.test', f'0819{i:06}') for i in range(30)])
    with browser_workspace(application) as (page, errors):
        page.goto('/dashboard/admin/bulk-operations', wait_until='networkidle')
        wait_rows(page)
        page.locator('[data-page-size]').select_option('25')
        wait_rows(page)
        shirt = page.locator('[data-employee-id="9101"][data-field="shirt_size"]')
        shirt.fill('L')
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE employee_additional_profiles SET shirt_size='S' WHERE employee_id=9101")
        page.locator('[data-page-next]').click()
        wait_rows(page)
        assert page.locator('[data-bulk-rows] tr[data-employee-id]').count() == 7
        assert page.locator('[data-kpi-selected]').inner_text() == '1'
        page.locator('[data-page-prev]').click()
        wait_rows(page)
        assert shirt.input_value() == 'L'
        page.locator('[data-bulk-review]').click()
        page.locator('[data-review-modal]').wait_for(state='visible')
        assert page.locator('[data-review-rows]').get_by_text('CONFLICT', exact=True).is_visible()
        assert page.locator('[data-bulk-apply]').is_disabled()
        page.locator('[data-review-close]').click()
        page.once('dialog', lambda dialog: dialog.accept())
        page.locator('[data-bulk-discard]').click()
        page.route('**/bulk-operations/employee/rows?*', lambda route: route.abort('failed'))
        page.locator('[data-bulk-refresh]').click()
        wait_rows(page)
        assert page.locator('[data-select-filtered]').is_disabled()
        assert 'Gunakan Refresh' in page.locator('[data-bulk-rows]').inner_text()
        page.unroute('**/bulk-operations/employee/rows?*')
        page.locator('[data-bulk-refresh]').click()
        wait_rows(page)
        assert shirt.input_value() == 'S'
        assert page.locator('[data-select-filtered]').is_enabled()
        assert errors == []


@pytest.mark.skipif(sync_playwright is None, reason='Playwright is not installed')
def test_matrix_shift_drag_pans_horizontally_and_vertically(batch1_app):
    application, path = batch1_app
    with sqlite3.connect(path) as conn:
        conn.executemany("""INSERT INTO employees(id,nik,employee_number,name,full_name,email,
                            no_hp,address,gender,status_nikah,is_active,tenant_id,created_at)
                            VALUES(?,?,?,?,?,?,?,'Synthetic address','male','single',1,1,CURRENT_TIMESTAMP)""",
                         [(9400+i, f'PAN-{i:03}', f'PAN-{i:03}', f'Pan {i:03}', f'Pan {i:03}', f'pan-{i}@example.test', f'0828{i:06}') for i in range(30)])
    with browser_workspace(application) as (page, errors):
        page.set_viewport_size({'width': 390, 'height': 844})
        page.goto('/dashboard/admin/bulk-operations', wait_until='networkidle')
        wait_rows(page)
        scroller = page.locator('[data-matrix-scroll]')
        scroller.scroll_into_view_if_needed()
        overflow = scroller.evaluate('node => ({ horizontal: node.scrollWidth - node.clientWidth, vertical: node.scrollHeight - node.clientHeight })')
        assert overflow['horizontal'] > 100 and overflow['vertical'] > 100
        assert scroller.evaluate('node => getComputedStyle(node).cursor') != 'grab'
        page.keyboard.down('Shift')
        scroller.hover()
        assert scroller.evaluate('node => !node.classList.contains("is-panning") && getComputedStyle(node).cursor') != 'grabbing'
        scroller.evaluate('node => { node.scrollLeft = 80; node.scrollTop = 80; }')
        before = scroller.evaluate('node => ({ left: node.scrollLeft, top: node.scrollTop })')
        box = scroller.bounding_box()
        start_x, start_y = box['x'] + box['width'] - 50, box['y'] + box['height'] - 50
        page.mouse.move(start_x, start_y)
        page.mouse.down()
        assert scroller.evaluate('node => node.classList.contains("is-panning") && getComputedStyle(node).cursor') == 'grabbing'
        page.mouse.move(start_x - 70, start_y - 70)
        page.wait_for_function('(before) => document.querySelector("[data-matrix-scroll]").scrollLeft > before.left', arg=before)
        assert scroller.evaluate('node => node.scrollTop') == before['top']
        page.mouse.up()
        assert scroller.evaluate('node => !node.classList.contains("is-panning") && getComputedStyle(node).cursor') != 'grabbing'
        page.keyboard.up('Shift')
        page.keyboard.down('Control')
        scroller.evaluate('node => { node.scrollLeft = 80; node.scrollTop = 80; }')
        before = scroller.evaluate('node => ({ left: node.scrollLeft, top: node.scrollTop })')
        page.mouse.move(start_x, start_y)
        page.mouse.down()
        page.mouse.move(start_x - 70, start_y - 70)
        page.wait_for_function('(before) => document.querySelector("[data-matrix-scroll]").scrollTop > before.top', arg=before)
        assert scroller.evaluate('node => node.scrollLeft') == before['left']
        page.mouse.up()
        page.keyboard.up('Control')
        assert errors == []
