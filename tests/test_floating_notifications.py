"""Floating feedback: real shell/assets, synthetic browser data, disposable roster DB."""
from pathlib import Path
from types import SimpleNamespace

import pytest
from jinja2 import Environment, FileSystemLoader

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app

ROOT = Path(__file__).resolve().parents[1]
MESSAGE = "Roster harian berhasil disimpan."
ENV = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=True)
BODY = """
{% extends 'dashboard/base.html' %}
{% block body %}
<section class="card" id="firstPanel"><button id="action" type="button">Simpan</button></section>
<div id="feedback" class="alert" data-floating-feedback style="display:none"></div>
<div id="modalFeedback" class="alert" data-floating-feedback hidden></div>
<div id="toastFeedback" class="presence-toast" data-floating-feedback="show"></div>
<section class="card" id="secondPanel"><div class="alert info" id="contextNotice">Status publikasi tetap di panel.</div></section>
{% endblock %}
"""


def render_shell(messages=()):
    return ENV.from_string(BODY).render(
        user=SimpleNamespace(role="hr_superadmin", email="notification@example.test"),
        permissions={}, request=SimpleNamespace(endpoint="admin.rosters"),
        active="rosters", theme="light", csrf_token="synthetic",
        url_for=lambda endpoint, **kw: "/static/" + kw["filename"] if endpoint == "static" else "/" + endpoint,
        get_flashed_messages=lambda **kwargs: messages,
    )


@pytest.fixture()
def browser():
    playwright = pytest.importorskip("playwright.sync_api")
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        yield browser
        browser.close()


def open_page(browser, *, javascript=True, messages=(), width=1440):
    context = browser.new_context(java_script_enabled=javascript, viewport={"width": width, "height": 900})
    def serve(route):
        path = route.request.url.split("notifications.test", 1)[-1].split("?", 1)[0]
        if path in ("/static/css/dashboard.css", "/static/css/floating_notifications.css", "/static/js/floating_notifications.js"):
            route.fulfill(path=str(ROOT / path.lstrip("/")))
        elif path == "/":
            route.fulfill(body=render_shell(messages), content_type="text/html")
        else:
            route.fulfill(body="", content_type="application/javascript")
    context.route("**/*", serve)
    page = context.new_page()
    if javascript:
        page.clock.install()
    page.goto("http://notifications.test/")
    return context, page


def panel_geometry(page):
    return page.locator('#firstPanel, #secondPanel').evaluate_all('(nodes) => nodes.map(n => [n.offsetTop, n.offsetHeight])')


def feedback(page, text, tone="success"):
    page.evaluate("""({text, tone}) => {
      const source = document.querySelector('#feedback');
      source.textContent = text; source.className = 'alert ' + tone;
      source.style.display = 'block';
    }""", {"text": text, "tone": tone})


def test_roster_post_redirect_renders_once_and_refresh_consumes_flash(r1b_db):
    _enable_http_actor()
    application = _flask_app()
    with application.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session['csrf_token'] = 'notification-csrf'
        response = client.post('/dashboard/admin/rosters/save', data={
            'assignment_id': '91600', 'roster_date': '2026-09-10', 'month': '2026-09',
            'shift_id': '91500', 'work_mode_policy_id': '1', 'csrf_token': 'notification-csrf',
        })
        assert response.status_code == 302
        html = client.get(response.location).get_data(as_text=True)
        assert html.count(MESSAGE) == 1
        assert html.count('data-floating-notifications ') == 1
        assert MESSAGE not in client.get(response.location).get_data(as_text=True)
        conn = presensi._db_connect()
        try:
            assert conn.execute('SELECT COUNT(*) FROM employee_rosters').fetchone()[0] == 1
        finally:
            conn.close()


def test_roster_import_error_and_settings_share_one_flash_renderer(r1b_db):
    _enable_http_actor()
    application = _flask_app()
    with application.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session['csrf_token'] = 'notification-csrf'
        imported = client.post('/dashboard/admin/rosters/import', data={
            'csrf_token': 'notification-csrf', 'month': '2026-09',
        })
        assert imported.status_code == 302
        with client.session_transaction() as session:
            import_error = session['_flashes'][-1][1]
        final = client.get(imported.location, follow_redirects=True)
        assert final.status_code == 200
        html = final.get_data(as_text=True)
        assert import_error and html.count(import_error) == 1
        for url in ('/dashboard/admin/rosters/add', '/dashboard/admin/settings', '/dashboard/admin/attendance'):
            with client.session_transaction() as session:
                session['_flashes'] = [('error', 'Synthetic action error'), ('error', 'Synthetic action error')]
            response = client.get(url)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert html.count('Synthetic action error') == 1
            assert 'data-notification-tone="error" role="alert"' in html


@pytest.mark.parametrize('width,theme,javascript', [(1440, 'light', True), (390, 'dark', True), (390, 'dark', False)])
def test_ssr_dedup_floating_without_layout_shift_and_without_js(browser, width, theme, javascript):
    context, page = open_page(browser, javascript=javascript, width=width,
                              messages=[('message', MESSAGE), ('message', MESSAGE), ('warning', 'Review diperlukan')])
    try:
        if javascript:
            page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
        assert page.locator('.floating-notification').count() == 2
        assert page.locator('.floating-notification').first.is_visible()
        assert page.locator('[data-floating-notifications]').evaluate("el => getComputedStyle(el).position") == 'fixed'
        rect = page.locator('[data-floating-notifications]').bounding_box()
        assert rect['x'] >= 0 and rect['x'] + rect['width'] <= width
        before = panel_geometry(page)
        page.locator('[data-floating-notifications]').evaluate('el => el.remove()')
        assert panel_geometry(page) == before
        assert page.locator('#contextNotice').is_visible()
    finally:
        context.close()


def test_ajax_source_updates_dedup_hiding_and_modal_layer(browser):
    from playwright.sync_api import expect
    context, page = open_page(browser)
    try:
        before = panel_geometry(page)
        feedback(page, MESSAGE)
        card = page.locator('.floating-notification')
        expect(card).to_have_count(1)
        assert panel_geometry(page) == before
        page.locator('#action').click()
        page.evaluate("""() => {
          const source = document.querySelector('#modalFeedback');
          source.className = 'alert success'; source.textContent = 'Roster harian berhasil disimpan.'; source.hidden = false;
          document.querySelector('#changePasswordModal').classList.add('show');
        }""")
        expect(card).to_have_count(1)
        assert card.evaluate("el => { const r = el.getBoundingClientRect(); return el.contains(document.elementFromPoint(r.x + 20, r.y + 20)); }")
        feedback(page, 'Periksa tanggal roster.', 'error')
        expect(card).to_have_count(2)
        page.evaluate("document.querySelector('#modalFeedback').hidden = true")
        expect(card).to_have_count(1)
        expect(card).to_contain_text('Periksa tanggal roster.')
        page.clock.run_for(12000)
        expect(card).to_have_count(1)
        card.locator('[data-notification-close]').click()
        expect(card).to_have_count(0)
        feedback(page, 'Periksa tanggal roster.', 'error')
        expect(card).to_have_count(1)
        assert panel_geometry(page) == before
        page.evaluate("document.querySelector('#feedback').style.display = 'none'")
        expect(card).to_have_count(0)
    finally:
        context.close()


def test_timeout_pause_focus_dismiss_retry_and_safe_text(browser):
    from playwright.sync_api import expect
    context, page = open_page(browser)
    try:
        page.locator('#action').focus()
        feedback(page, '<img src=x onerror=alert(1)>')
        card = page.locator('.floating-notification')
        expect(card).to_have_count(1)
        assert card.locator('img').count() == 0
        card.hover()
        page.clock.run_for(10000)
        expect(card).to_have_count(1)
        card.locator('button').focus()
        page.mouse.move(0, 0)
        page.clock.run_for(10000)
        expect(card).to_have_count(1)
        page.keyboard.press('Enter')
        expect(card).to_have_count(0)
        assert page.locator('#action').evaluate('el => el === document.activeElement')
        feedback(page, 'Tersimpan.')
        expect(card).to_have_count(1)
        page.clock.run_for(8100)
        expect(card).to_have_count(0)
    finally:
        context.close()


def test_show_class_lifecycle_dynamic_sources_and_duplicate_initialization(browser):
    from playwright.sync_api import expect
    context, page = open_page(browser)
    try:
        before = panel_geometry(page)
        page.evaluate("document.querySelector('#toastFeedback').textContent = 'Menunggu konfirmasi'")
        card = page.locator('.floating-notification')
        expect(card).to_have_count(0)
        page.evaluate("document.querySelector('#toastFeedback').className = 'presence-toast show error'")
        expect(card).to_have_count(1)
        page.evaluate("document.querySelector('#toastFeedback').classList.remove('show')")
        expect(card).to_have_count(0)
        page.evaluate("""() => {
          const el = document.createElement('div'); el.dataset.floatingFeedback = '';
          el.id = 'addedFeedback'; el.className = 'alert success'; el.textContent = 'Dinamis tersimpan.';
          document.querySelector('#firstPanel').after(el);
        }""")
        expect(card).to_have_count(1)
        assert panel_geometry(page) == before
        page.add_script_tag(path=str(ROOT / 'static/js/floating_notifications.js'))
        page.evaluate("document.querySelector('#addedFeedback').textContent = 'Hasil terbaru.'")
        expect(card).to_have_count(1)
        expect(card).to_contain_text('Hasil terbaru.')
        page.evaluate("document.querySelector('#addedFeedback').remove()")
        expect(card).to_have_count(0)
    finally:
        context.close()


def test_native_dialog_top_layer_feedback_is_visible_and_interactive(browser):
    from playwright.sync_api import expect
    context, page = open_page(browser)
    try:
        feedback(page, 'Hasil sebelum modal.')
        card = page.locator('.floating-notification')
        expect(card).to_have_count(1)
        page.evaluate("""() => {
          const dialog = document.createElement('dialog'); dialog.id = 'nativeDialog';
          dialog.innerHTML = '<button id="nativeAction">Simpan</button>';
          document.body.append(dialog); dialog.showModal();
        }""")
        page.wait_for_function("document.querySelector('[data-floating-notifications]').parentElement.id === 'nativeDialog'")
        assert card.evaluate("el => { const r=el.getBoundingClientRect(); return el.contains(document.elementFromPoint(r.x+20,r.y+20)); }")
        card.locator('button').click()
        expect(card).to_have_count(0)
        feedback(page, 'Validasi modal.', 'error')
        expect(card).to_have_count(1)
        card.locator('button').click()
        expect(card).to_have_count(0)
        page.evaluate("document.querySelector('#nativeDialog').close()")
        page.wait_for_function("document.querySelector('[data-floating-notifications]').parentElement === document.body")
        feedback(page, 'Kembali ke halaman.')
        expect(card).to_have_count(1)
        page.locator('#action').click()
        page.evaluate("document.querySelector('#nativeDialog').showModal()")
        page.wait_for_function("document.querySelector('[data-floating-notifications]').parentElement.id === 'nativeDialog'")
        page.evaluate("document.querySelector('#nativeDialog').remove()")
        page.wait_for_function("document.querySelector('[data-floating-notifications]').parentElement === document.body")
        expect(card).to_have_count(1)
    finally:
        context.close()
