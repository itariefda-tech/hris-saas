import pytest

from tests.test_roster_group_setup import (
    presensi, r1b_db, _apply_schema, _enable_http_actor, _app,
    _free_port, _ServerThread, sync_playwright, _launch_chromium,
    _login_browser_context,
)


@pytest.mark.skipif(sync_playwright is None, reason="Playwright unavailable")
def test_header_modals_first_entry_reload_and_methods(r1b_db):
    from tests.test_shift_scheduled_change_v1 import _apply_schemas
    from playwright.sync_api import expect
    _apply_schemas()
    _enable_http_actor()
    presensi._create_user(name="Header HR", email="header@test.local", role="hr_superadmin",
                          password="secret123", tenant_id=91000, client_id=91100,
                          site_id=91200, tier="enterprise")
    server = _ServerThread(_app(), _free_port())
    server.start()
    base = f"http://127.0.0.1:{server.server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base)
            _login_browser_context(context, base, "header@test.local")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for width in (1440, 390):
                page.set_viewport_size({"width": width, "height": 900})
                for query in ("", "?roster_tab=daily&site_id=91200", "?roster_tab=rotation&site_id=91200"):
                    page.goto(base + "/dashboard/admin/rosters/table" + query, wait_until="networkidle")
                    for reload_page in (False, True):
                        if reload_page:
                            page.reload(wait_until="networkidle")
                        if "rotation" not in query:
                            assert page.locator("[data-roster-group-setup]").count() == 0
                        for label in ("Perubahan Terjadwal", "Log History"):
                            button = page.locator(".roster-list-panel .roster-list-head").get_by_role("button", name=label, exact=True)
                            expect(button).to_be_visible()
                            button.click()
                            dialog = page.get_by_role("dialog", name=label, exact=True)
                            expect(dialog).to_be_visible()
                            if label == "Perubahan Terjadwal":
                                expect(dialog.locator("[data-scheduled-change-preview]")).to_be_visible()
                                if "site_id" in query:
                                    assert dialog.locator('input[name="site_id"]').input_value() == "91200"
                            dialog.get_by_role("button", name="Tutup " + label, exact=True).click()
                            expect(dialog).to_be_hidden()
                        assert not errors
            browser.close()
    finally:
        server.stop()


@pytest.mark.parametrize("schema_ready", [False, True])
@pytest.mark.parametrize("query", ["", "?roster_tab=daily&site_id=91200", "?roster_tab=rotation&site_id=91200"])
def test_roster_header_actions_on_direct_entry(r1b_db, schema_ready, query):
    from tests.test_shift_rotation_routes_rcr3a import _login
    if schema_ready:
        _apply_schema()
    _enable_http_actor()
    with _app().test_client() as client:
        _login(client)
        response = client.get('/dashboard/admin/rosters/table' + query)
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        header = html.split('class="card roster-list-panel"', 1)[1].split('</header>', 1)[0]
        for modal in ('scheduledChangeModal', 'rotationHistoryModal'):
            assert f'data-modal-open="{modal}"' in header
            assert html.count(f'id="{modal}"') == 1
        if 'rotation' not in query:
            assert 'data-roster-group-setup' not in html
        if not schema_ready and 'rotation' in query:
            add_html = client.get('/dashboard/admin/rosters/add' + query).get_data(as_text=True)
            assert 'Schema Rotation &amp; Crew belum siap' in add_html


@pytest.mark.skipif(sync_playwright is None, reason="Playwright unavailable")
def test_import_and_publication_modals_cover_daily_panel(r1b_db):
    from playwright.sync_api import expect
    _enable_http_actor()
    presensi._create_user(name="Modal HR", email="modal@test.local", role="hr_superadmin",
                          password="secret123", tenant_id=91000, client_id=91100,
                          site_id=91200, tier="enterprise")
    server = _ServerThread(_app(), _free_port())
    server.start()
    base = f"http://127.0.0.1:{server.server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base)
            _login_browser_context(context, base, "modal@test.local")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            for width in (1440, 390):
                page.set_viewport_size({"width": width, "height": 900})
                page.goto(base + "/dashboard/admin/rosters/table?site_id=91200", wait_until="networkidle")
                page.reload(wait_until="networkidle")
                for theme in ("light", "dark"):
                    page.evaluate("theme => document.documentElement.dataset.theme = theme", theme)
                    for modal_id in ("rosterImportModal", "rosterPublicationInfoModal"):
                        page.locator(f'[data-modal-open="{modal_id}"]').click()
                        modal = page.locator("#" + modal_id)
                        expect(modal.get_by_role("dialog")).to_be_visible()
                        # Keep the result panel underneath the overlay to expose stacking leaks.
                        page.locator(".roster-list-panel").evaluate("el => el.scrollIntoView({block: 'center'})")
                        leaks = modal.evaluate("""modal => {
                            const panel = document.querySelector('.roster-list-panel').getBoundingClientRect();
                            const left = Math.max(0, panel.left), right = Math.min(innerWidth, panel.right);
                            const top = Math.max(0, panel.top), bottom = Math.min(innerHeight, panel.bottom);
                            const leaks = [];
                            for (let x = left + 8; x < right - 8; x += Math.max(20, (right-left)/8)) {
                                for (let y = top + 8; y < bottom - 8; y += 40) {
                                    const hit = document.elementFromPoint(x, y);
                                    if (!modal.contains(hit)) leaks.push(hit?.className || hit?.tagName);
                                }
                            }
                            return leaks;
                        }""")
                        assert not leaks, f"{modal_id} / {width} / {theme}: {leaks}"
                        modal.locator("[data-modal-close]").click()
                        expect(modal.get_by_role("dialog")).to_be_hidden()
                        assert not errors
            browser.close()
    finally:
        server.stop()
