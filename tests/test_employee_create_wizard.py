"""V2 adapter and real browser behavior, using disposable Employee fixtures only."""
import io
import re
import sqlite3
import threading
from html.parser import HTMLParser
from pathlib import Path

import pytest
from werkzeug.serving import make_server

import app as presensi
from test_employee_core7_phase13 import phase13_db, _login


def payload(**changes):
    data = dict(csrf_token="csrf-p13", employee_create_mode="v2", employee_number="WIZ-01",
                name="Wizard Test", email="wizard@test.local", phone="08129990111",
                gender="male", marital_status="single", address="Jl Fixture",
                assignment_site_id="91302", employment_status="active")
    data.update(changes)
    return data


def test_modes_share_controls_and_edit_is_unchanged(phase13_db):
    class FormParser(HTMLParser):
        def __init__(self, html):
            super().__init__()
            self.active = False
            self.attrs = {}
            self.names = []
            self.feed(html)

        def handle_starttag(self, tag, attrs):
            attrs = dict(attrs)
            if tag == 'form' and attrs.get('id') == 'employee-create-form':
                self.active = True
                self.attrs = attrs
            if self.active and 'name' in attrs:
                self.names.append(attrs['name'])

        def handle_endtag(self, tag):
            if tag == 'form': self.active = False
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        classic = client.get('/dashboard/admin/employees/create?mode=classic')
        wizard = client.get('/dashboard/admin/employees/create?mode=v2')
        default = client.get('/dashboard/admin/employees/create')
        detail = client.get('/dashboard/admin/employees/9131')
    assert classic.status_code == wizard.status_code == detail.status_code == 200
    forms = [FormParser(response.get_data(as_text=True)) for response in (classic, wizard)]
    assert forms[0].attrs['data-create-initial-mode'] == 'classic'
    assert forms[1].attrs['data-create-initial-mode'] == 'v2'
    assert forms[0].attrs['data-create-mode'] == 'classic'
    assert forms[1].attrs['data-create-mode'] == 'v2'
    assert FormParser(default.get_data(as_text=True)).attrs['data-create-initial-mode'] == 'v2'
    assert b'Metode pengisian' not in default.data
    assert forms[0].attrs['action'] == forms[1].attrs['action']
    assert forms[0].names == forms[1].names
    assert b'employee_create_wizard.js' not in detail.data
    assert b'data-create-initial-mode' not in detail.data


@pytest.mark.parametrize('failure', ['required', 'duplicate', 'document', 'scope', 'certificate'])
def test_v2_rejection_has_no_employee_write(phase13_db, failure):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    data = payload()
    if failure == 'required': data['name'] = ''
    if failure == 'duplicate': data['email'] = 'employee13@test.local'
    if failure == 'document':
        data.update(document_row_key='0', document_type_0='ktp',
                    document_file_0=(io.BytesIO(b'not PDF'), 'bad.pdf'))
    if failure == 'scope': data['assignment_site_id'] = '999999'
    if failure == 'certificate': data['certificate_type_id'] = '999999'
    with sqlite3.connect(phase13_db) as conn:
        before = conn.execute('SELECT COUNT(*) FROM employees').fetchone()[0]
    with app.test_client() as client:
        _login(client)
        response = client.post('/dashboard/admin/employees/create', data=data, headers={'Accept': 'application/json'})
    assert response.status_code == 422
    assert response.json['ok'] is False
    assert response.json['message']
    with sqlite3.connect(phase13_db) as conn:
        assert conn.execute('SELECT COUNT(*) FROM employees').fetchone()[0] == before


def test_v2_preserves_csrf_and_role_guards(phase13_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        invalid_csrf = client.post('/dashboard/admin/employees/create', data=payload(csrf_token='wrong'), headers={'Accept': 'application/json'})
        assert invalid_csrf.status_code == 403
        # Runtime refreshes authority from users; a forged session role alone is ignored.
        with sqlite3.connect(phase13_db) as conn:
            conn.execute("UPDATE users SET role='employee' WHERE id=913")
        with client.session_transaction() as session:
            session['user'] = {**session['user'], 'role': 'employee'}
        denied_get = client.get('/dashboard/admin/employees/create?mode=v2')
        denied_post = client.post('/dashboard/admin/employees/create', data=payload(), headers={'Accept': 'application/json'})
        assert denied_get.status_code in (302, 403)
        assert denied_post.status_code in (302, 403)
    with sqlite3.connect(phase13_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM employees WHERE email='wizard@test.local'").fetchone()[0] == 0


@pytest.fixture()
def wizard_browser(phase13_db):
    playwright = pytest.importorskip('playwright.sync_api')
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        _login(client)
        cookie = client.get_cookie(application.config['SESSION_COOKIE_NAME'])
    server = make_server('127.0.0.1', 0, application, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{server.server_port}'
    try:
        with playwright.sync_playwright() as pw:
            chrome = Path(r'C:\Program Files\Google\Chrome\Application\chrome.exe')
            browser = pw.chromium.launch(executable_path=str(chrome)) if chrome.exists() else pw.chromium.launch()
            context = browser.new_context(viewport={'width': 1440, 'height': 1000})
            context.add_cookies([{'name': cookie.key, 'value': cookie.value, 'url': url}])
            page = context.new_page()
            yield page, context, url
            context.close()
            browser.close()
    finally:
        server.shutdown()
        thread.join(timeout=5)


@pytest.mark.parametrize('mode', ['v2', 'classic'])
def test_browser_initial_mode_before_wizard_script(wizard_browser, mode):
    page, context, url = wizard_browser
    # Hold back the deferred adapter to inspect the initial server-rendered UI.
    page.route('**/js/employee_create_wizard.js*', lambda route: route.abort())
    page.goto(url + '/dashboard/admin/employees/create?mode=' + mode)
    assert page.locator('#employee-create-form').get_attribute('data-create-mode') == mode
    tabs = page.locator('.employee-create-parent-tabs')
    child_tabs = page.locator('.employee-create-child-tabs[data-employee-create-child-group="personal"]')
    assert tabs.is_visible() == (mode == 'classic')
    assert child_tabs.is_visible() == (mode == 'classic')


def fill_required(page, email='wizard.browser@test.local'):
    for name, value in {'employee_number': 'WIZ-BROWSER', 'name': 'Wizard Browser', 'email': email,
                        'phone': '08129990333', 'address': 'Jl Browser'}.items():
        page.locator(f'#employee-create-form [name="{name}"]').fill(value)
    page.locator('[name="gender"]').select_option('male')
    page.locator('[name="marital_status"]').select_option('single')


def test_browser_navigation_modes_review_and_responsive(wizard_browser, tmp_path, monkeypatch):
    monkeypatch.setattr(presensi, '_employee_import_feature_enabled', lambda tenant_id: True)
    from playwright.sync_api import expect
    page, context, url = wizard_browser
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.goto(url + '/dashboard/admin/employees/create')
    page.locator('[data-wizard-step="0"][aria-current="step"]').wait_for()
    assert page.locator('[data-employee-create-mode]').count() == 1
    assert page.get_by_role('button', name='Mode Tab', exact=True).is_visible()
    assert page.locator('.employee-create-parent-tabs').is_hidden()
    assert page.locator('.employee-create-binder-toolbar').is_hidden()
    assert page.locator('.employee-wizard-heading, .employee-wizard-progress').count() == 0
    writes = []
    page.on('request', lambda req: writes.append(req.url) if req.method == 'POST' and req.url.endswith('/employees/create') else None)
    page.locator('.employee-wizard-next').click()
    assert page.locator('[data-wizard-step="1"]').get_attribute('aria-current') == 'step'
    assert page.get_by_role('button', name='Mode Tab', exact=True).is_hidden()
    page.locator('[data-wizard-step="3"]').click()
    assert page.locator('[data-wizard-review]').is_visible()
    assert page.get_by_role('button', name='Mode Tab', exact=True).is_hidden()
    assert page.locator('.employee-wizard-step.is-complete').count() == 0
    page.get_by_role('button', name='Simpan Employee', exact=True).click()
    assert page.locator('#employee-nip').evaluate('(el) => el === document.activeElement')
    assert page.locator('[data-wizard-step="0"]').get_attribute('aria-current') == 'step'
    assert writes == []
    fill_required(page)
    page.locator('[data-wizard-step="1"]').click()
    page.locator('[name="project_or_division_name"]').fill('Divisi Fixture')
    page.locator('[name="hire_date"]').fill('2026-01-02')
    page.locator('.employee-wizard-next').click()
    page.locator('[name="notes"]').fill('<img src=x onerror=alert(1)>')
    page.locator('[data-employee-document-add]').click()
    page.locator('[name="document_type_1"]').select_option('certificate')
    page.locator('.employee-wizard-next').click()
    assert page.locator('[data-wizard-step="3"]').get_attribute('aria-current') == 'step'
    page.get_by_role('button', name='Simpan Employee', exact=True).click()
    assert page.locator('[data-wizard-step="2"]').get_attribute('aria-current') == 'step'
    assert page.locator('[name="document_file_1"]').evaluate('(el) => el === document.activeElement')
    assert writes == []
    page.locator('[name="document_file_1"]').set_input_files({'name': 'fixture.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4\nfixture'})
    assert page.get_by_role('button', name='Mode Tab', exact=True).is_hidden()
    page.locator('[data-wizard-step="0"]').click()
    assert page.get_by_role('button', name='Mode Tab', exact=True).is_visible()
    page.locator('[data-employee-create-mode="classic"]').click()
    assert 'mode=classic' in page.url
    assert page.get_by_role('button', name='Mode Wizard', exact=True).is_visible()
    assert page.locator('.employee-create-binder-actions [data-employee-create-mode="v2"]').count() == 1
    assert page.locator('[data-employee-import-open]').inner_text() == ''
    assert page.locator('[data-employee-create-mode]').inner_text() == ''
    assert page.locator('[data-mode-icon="v2"]').is_visible()
    assert page.locator('[data-mode-icon="classic"]').is_hidden()
    import_box = page.locator('[data-employee-import-open]').bounding_box()
    wizard_box = page.locator('[data-employee-create-mode="v2"]').bounding_box()
    assert wizard_box['x'] - (import_box['x'] + import_box['width']) >= 9
    assert page.locator('.employee-create-binder-toolbar').is_visible()
    page.locator('[data-employee-create-parent-tab="additional-information"]').click()
    page.locator('[data-employee-create-child-tab="documents"]').click()
    assert page.locator('[name="document_file_1"]').evaluate('(el) => el.files[0].name') == 'fixture.pdf'
    page.locator('[data-employee-create-mode="v2"]').click()
    assert page.locator('[data-mode-icon="classic"]').is_visible()
    assert page.locator('[data-mode-icon="v2"]').is_hidden()
    assert page.get_by_role('button', name='Mode Tab', exact=True).is_visible()
    page.locator('[data-wizard-step="2"]').click()
    assert page.locator('[name="notes"]').input_value() == '<img src=x onerror=alert(1)>'
    page.locator('.employee-wizard-next').click()
    assert page.locator('[data-wizard-review]').is_visible()
    assert 'fixture.pdf' in page.locator('[data-wizard-review]').inner_text()
    assert '<img src=x onerror=alert(1)>' in page.locator('[data-wizard-review]').inner_text()
    assert page.locator('[data-wizard-review] img').count() == 0
    assert 'NIPwajib' not in page.locator('[data-wizard-review]').inner_text()
    for theme in ('light', 'dark'):
        page.evaluate('(theme) => document.documentElement.dataset.theme = theme', theme)
        inactive = page.locator('.employee-wizard-step:not([aria-current="step"]) .employee-wizard-number').first
        assert inactive.evaluate('(el) => getComputedStyle(el).backgroundColor') == page.locator('.sidebar').evaluate('(el) => getComputedStyle(el).backgroundColor')
        for width in (1440, 390):
            page.set_viewport_size({'width': width, 'height': 1000})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert page.locator('[data-wizard-review]').is_visible()
            page.wait_for_function('''() => {
                const active = document.querySelector('[aria-current="step"]').getBoundingClientRect();
                const nav = document.querySelector('.employee-wizard-nav').getBoundingClientRect();
                return active.left >= nav.left - 1 && active.right <= nav.right + 1;
            }''')
            page.screenshot(path=str(tmp_path / f'wizard-review-{theme}-{width}.png'), full_page=True)
    page.set_viewport_size({'width': 1440, 'height': 1000})
    page.get_by_role('button', name='Ubah Identitas & Kontak', exact=True).click()
    assert page.locator('[name="name"]').input_value() == 'Wizard Browser'
    assert page.locator('[name="email"]').input_value() == 'wizard.browser@test.local'
    for width, columns in ((1440, 4), (1360, 3), (1081, 3), (1080, 2), (601, 2), (600, 1), (390, 1)):
        page.set_viewport_size({'width': width, 'height': 1000})
        grid = page.locator('.employee-create-grid:visible').first
        for label in page.locator('#employee-create-form .form-row .label:visible').all():
            assert label.evaluate('(el) => getComputedStyle(el).textAlign') == 'left'
        assert grid.evaluate('(el) => getComputedStyle(el).gridTemplateColumns.split(" ").length') == columns
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
        for single in page.locator('.employee-create-grid .single:visible').all():
            assert single.evaluate('(el) => getComputedStyle(el).gridColumn') == '1 / -1'
    page.set_viewport_size({'width': 1440, 'height': 1000})
    page.screenshot(path=str(tmp_path / 'wizard-step-01.png'), full_page=True)
    # A clean reload retains the selected method, not sensitive draft data in storage.
    page.on('dialog', lambda dialog: dialog.accept())
    page.reload()
    assert page.locator('[data-wizard-step="0"]').get_attribute('aria-current') == 'step'
    assert page.locator('[name="name"]').input_value() == ''
    # Shared NIP generator still opens and writes the same form fields in V2.
    assert page.locator('[data-employee-nip-open]').get_attribute('aria-label') == 'Generate NIP'
    assert page.locator('.employee-nip-generate-label').is_hidden()
    assert page.locator('.employee-nip-generate-icon').is_visible()
    page.locator('[data-employee-nip-open]').click()
    page.locator('[data-employee-nip-first-join-date]').fill('2026-01-02')
    page.locator('[data-employee-nip-group]').select_option(index=1)
    with page.expect_response(lambda r: r.url.endswith('/api/employees/nip/generate')) as generated:
        page.locator('[data-employee-nip-generate]').click()
    assert generated.value.status == 200
    expect(page.locator('[name="employee_number"]')).to_have_value(generated.value.json()['data']['nip'])
    assert page.locator('[name="hire_date"]').input_value() == '2026-01-02'
    assert errors == []


def test_browser_server_retry_and_real_save(wizard_browser, phase13_db):
    from playwright.sync_api import expect
    page, context, url = wizard_browser
    page.goto(url + '/dashboard/admin/employees/create?mode=v2')
    page.locator('[data-wizard-step="0"][aria-current="step"]').wait_for()
    fill_required(page, email='employee13@test.local')
    page.locator('.employee-wizard-next').click()
    page.locator('[name="assignment_site_id"]').select_option('91302')
    page.locator('[name="employment_status"]').select_option('active')
    page.locator('[name="hire_date"]').fill('2026-01-02')
    page.locator('.employee-wizard-next').click()
    page.locator('[data-employee-document-file]').set_input_files({'name': 'fixture.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4\nfixture'})
    page.locator('[name="document_type_0"]').select_option('ktp')
    page.locator('.employee-wizard-next').click()
    # An interrupted request must retain the form and never claim success.
    page.route('**/employees/create', lambda route: route.abort())
    page.get_by_role('button', name='Simpan Employee', exact=True).click()
    expect(page.locator('[data-employee-submit-alert]')).to_contain_text('belum dapat dipastikan')
    assert page.locator('[name="document_file_0"]').evaluate('(el) => el.files.length') == 1
    page.unroute('**/employees/create')
    with page.expect_response(lambda r: r.request.method == 'POST' and r.url.endswith('/employees/create')) as result:
        page.get_by_role('button', name='Simpan Employee', exact=True).click()
    assert result.value.status == 422
    expect(page.locator('.floating-notification[data-notification-tone="error"]')).to_be_visible()
    expect(page.locator('[data-employee-submit-alert]')).to_be_hidden()
    assert page.locator('[name="document_file_0"]').evaluate('(el) => el.files.length') == 1
    page.get_by_role('button', name='Ubah Identitas & Kontak', exact=True).click()
    assert page.locator('[name="name"]').input_value() == 'Wizard Browser'
    page.locator('[name="email"]').fill('wizard.saved@test.local')
    page.locator('[data-wizard-step="3"]').click()
    writes = []
    page.on('request', lambda req: writes.append(req.url) if req.method == 'POST' and req.url.endswith('/employees/create') else None)
    with page.expect_response(lambda r: r.request.method == 'POST' and r.url.endswith('/employees/create')) as result:
        page.locator('#employee-create-form').evaluate('(form) => { form.requestSubmit(); form.requestSubmit(); }')
    assert result.value.status == 200
    page.wait_for_url(re.compile(re.escape(url) + r'/dashboard/admin/employees/\d+$'))
    page.reload()
    assert len(writes) == 1
    with sqlite3.connect(phase13_db) as conn:
        rows = conn.execute("SELECT id, employee_number FROM employees WHERE email='wizard.saved@test.local'").fetchall()
        assert len(rows) == 1
        assert rows[0][1] == 'WIZ-BROWSER'
        assert page.url == url + f'/dashboard/admin/employees/{rows[0][0]}'
        assert conn.execute('SELECT COUNT(*) FROM employee_documents WHERE employee_id=?', (rows[0][0],)).fetchone()[0] == 1
        assert conn.execute('SELECT COUNT(*) FROM assignments WHERE employee_id=? AND site_id=91302', (rows[0][0],)).fetchone()[0] == 1
    assert 'Wizard Browser' in page.locator('body').inner_text()


def test_detail_saves_without_documents_and_keeps_replace_validation(wizard_browser, phase13_db):
    page, context, url = wizard_browser
    page.goto(url + '/dashboard/admin/employees/9131?mode=classic')
    form = page.locator('#employee-create-form')
    replacement = page.locator('[data-doc-replace-form]')
    assert replacement.count() == 1
    assert replacement.evaluate('(el) => !el.closest("#employee-create-form")')
    assert page.locator('[data-doc-replace-input-file]').evaluate('(el) => el.required && el.form.matches("[data-doc-replace-form]")')
    assert form.locator('.employee-create-actions button[type="submit"]').evaluate('(el) => el.form.id') == 'employee-create-form'
    form.locator('[name="name"]').fill('Updated Without Documents')
    # The replacement file remains required only for the independent replacement action.
    assert replacement.evaluate('(el) => el.checkValidity()') is False
    assert form.evaluate('(el) => el.checkValidity()') is True
    with page.expect_response(lambda response: '/employees/9131/update' in response.url) as saved:
        form.locator('.employee-create-actions button[type="submit"]').click()
    assert saved.value.status == 302
    page.wait_for_load_state('networkidle')
    page.goto(url + '/dashboard/admin/employees/9131?mode=classic')
    assert page.locator('#employee-create-form [name="name"]').input_value() == 'Updated Without Documents', page.locator('.alert').all_text_contents()
    page.reload()
    assert page.locator('#employee-create-form [name="name"]').input_value() == 'Updated Without Documents'
    with sqlite3.connect(phase13_db) as conn:
        assert conn.execute('SELECT name, full_name FROM employees WHERE id=9131').fetchone() == ('Updated Without Documents', 'Updated Without Documents')
        assert conn.execute('SELECT COUNT(*) FROM employee_documents WHERE employee_id=9131').fetchone()[0] == 0


def test_detail_document_replacement_still_works(wizard_browser, phase13_db):
    page, context, url = wizard_browser
    page.goto(url + '/dashboard/admin/employees/9131?mode=classic&tab=additional-information&section=documents')
    page.locator('#employee-doc-type-select').select_option('ktp')
    page.locator('#employee-doc-file-input').set_input_files(
        {'name': 'original.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4\noriginal'}
    )
    with page.expect_response(lambda response: response.url.endswith('/documents/upload')) as uploaded:
        page.locator('[data-doc-upload-now-btn]').click()
    assert uploaded.value.status == 201
    page.locator('.doc-btn-replace').first.click()
    modal = page.locator('[data-doc-replace-modal]')
    assert modal.is_visible()
    modal.locator('[data-doc-replace-submit-btn]').click()
    assert modal.locator('[data-doc-replace-input-file]').evaluate('(el) => el.validity.valueMissing')
    modal.locator('[data-doc-replace-input-file]').set_input_files(
        {'name': 'replacement.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF-1.4\nreplacement'}
    )
    with page.expect_response(lambda response: response.url.endswith('/documents/upload')) as replaced:
        modal.locator('[data-doc-replace-submit-btn]').click()
    assert replaced.value.status == 201
    page.wait_for_load_state('networkidle')
    with sqlite3.connect(phase13_db) as conn:
        rows = conn.execute('SELECT original_filename, deleted_at FROM employee_documents WHERE employee_id=9131 ORDER BY id').fetchall()
        assert len(rows) == 2
        assert rows[0][0] == 'original.pdf' and rows[0][1] is not None
        assert rows[1] == ('replacement.pdf', None)
