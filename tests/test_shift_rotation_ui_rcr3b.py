from pathlib import Path

import pytest

import app as presensi
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_preview_rcr2 import _apply_schema, _setup_rotation
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login


def _flask_app():
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    return flask_app


def test_roster_group_missing_schema_recovers_after_explicit_migrations(r1b_db):
    _enable_http_actor()
    flask_app = _flask_app()
    url = "/dashboard/admin/rosters?roster_tab=rotation&rotation_view=templates"
    with flask_app.test_client() as client:
        _login(client)
        response = client.get(url)
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert '<span class="hr-binder-tab__label">Roster Group</span>' in html
        assert "Schema Rotation &amp; Crew belum siap" in html
        assert 'data-rotation-template-create' not in html
        assert 'id="rotationTemplateModal"' not in html
        conn = presensi._db_connect()
        try:
            assert all(not presensi._table_exists(conn, name)
                       for name in presensi.SHIFT_ROTATION_DOMAIN_TABLES)
        finally:
            conn.close()

        _apply_schema()
        conn = presensi._db_connect()
        try:
            preflight = presensi._shift_scheduled_change_migration_preflight_with_conn(conn)
            result = presensi._shift_scheduled_change_apply_migration_with_conn(
                conn, apply_changes=True,
                expected_source_checksum=preflight["source_checksum"],
            )
            assert result["applied"] is True
            assert not conn.execute("PRAGMA foreign_key_check").fetchall()
        finally:
            conn.close()

        for view in ("templates", "crews", "generate", "scheduled_changes", "history"):
            response = client.get(url.replace("rotation_view=templates", f"rotation_view={view}"))
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert "Schema Rotation &amp; Crew belum siap" not in html
            assert "Schema Perubahan Terjadwal belum siap" not in html
        response = client.get(url)
        assert 'data-rotation-template-create' in response.get_data(as_text=True)
        assert 'data-open-on-load="true"' in response.get_data(as_text=True)


def test_rcr3b_read_model_and_page_are_tenant_scoped_and_server_rendered(r1b_db):
    setup = _setup_rotation(date_to="2026-09-02")
    _enable_http_actor()
    flask_app = _flask_app()

    with flask_app.test_client() as client:
        _login(client)
        response = client.get(
            "/dashboard/admin/rosters?roster_tab=rotation&rotation_view=templates"
        )
        crews_response = client.get(
            "/dashboard/admin/rosters?roster_tab=rotation&rotation_view=crews"
        )

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert 'data-rotation-ui' in html
    assert 'aria-label="Roster Group Child Tabs"' not in html
    assert 'aria-current="page"' in html
    assert setup["template_id"]
    assert "RCR2 3 Shift 4 Regu" in html
    assert "R1B Tenant B" not in html
    assert "roster_rotation.js" in html
    assert "Susun pola berulang, anggota regu efektif" not in html
    assert "Maks. 31 hari per batch" in html
    crews_html = crews_response.get_data(as_text=True)
    assert 'id="setup-start"' in crews_html
    assert 'data-setup-crews' in crews_html
    assert "Phase Offset" not in crews_html
    assert 'data-roster-group-setup' in crews_html
    assert "Mulai R1B Day · urutan 1" in crews_html
    assert "Susun pola berulang, anggota regu efektif" not in crews_html
    assert "Maks. 31 hari per batch" in crews_html
    assert 'data-modal-open="rotationTemplateModal"' in crews_html

    partial = Path("templates/dashboard/_roster_rotation.html").read_text(encoding="utf-8")
    assert 'style="' not in partial
    assert "admin.roster_rotation_template_create" in partial
    assert "admin.roster_rotation_preview" in partial
    assert "admin.roster_rotation_apply" in partial
    assert 'class="rotation-layout rotation-crews-layout"' in partial
    assert 'class="rotation-layout rotation-template-layout"' in partial
    assert 'class="rotation-form-grid rotation-template-form-grid"' in partial
    assert 'aria-label="Daftar crew rotasi"' in partial
    assert 'aria-label="Daftar membership crew"' in partial
    assert 'class="rotation-form-grid rotation-generate-form-grid"' in partial
    assert 'class="rotation-intro"' not in partial
    assert partial.index('_roster_group_setup.html') < partial.index('id="rotationGenerate"')
    assert 'class="form-row rotation-form-span-2"' not in partial
    setup_partial = Path("templates/dashboard/_roster_group_setup.html").read_text(encoding="utf-8")
    assert 'data-roster-group-setup' in setup_partial
    assert 'data-setup-crews' in setup_partial

    script = Path("static/js/roster_rotation.js").read_text(encoding="utf-8")
    assert 'option.value = String(index)' in script
    assert '" · urutan "' in script

    styles = Path("static/css/dashboard.css").read_text(encoding="utf-8")
    assert ".rotation-template-layout,\n.rotation-crews-layout {\n  grid-template-columns: 1fr;\n}" in styles
    assert ".rotation-crews-layout > .rotation-stack {\n  display: contents;\n}" in styles
    assert ".rotation-crew-list-card { order: 2; }" in styles
    assert ".rotation-membership-form-card { order: 3; }" in styles
    assert ".rotation-crew-form-grid {\n  grid-template-columns: repeat(4, minmax(0, 1fr));\n}" in styles
    assert ".rotation-membership-form-grid {\n  grid-template-columns: repeat(3, minmax(0, 1fr));\n}" in styles
    assert ".rotation-generate-form-grid {\n  grid-template-columns: repeat(4, minmax(0, 1fr));\n}" in styles
    assert ".rotation-template-form-grid {\n  grid-template-columns: repeat(4, minmax(0, 1fr));\n}" in styles
    assert ".rotation-form-grid > .form-row {\n  grid-template-columns: 1fr;\n  gap: 6px;" in styles
    assert 'class="tabs hr-management-child-tabs rotation-child-tabs"' not in partial
    assert 'id="rotationTemplateModal"' in partial
    assert 'data-open-on-load' in partial
    assert ".tab-btn.hr-management-child-tab.active" in styles
    assert "html[data-theme=\"light\"] .hr-settings-shell .tab-btn.hr-management-child-tab.active" in styles
    assert "rgba(14,165,233,.16), rgba(34,197,94,.1) 52%, rgba(250,204,21,.12)" in styles
    assert "rgba(246, 211, 139, .72)" not in styles
    assert "rgba(222, 169, 82, .56)" not in styles


def test_rcr3b_persisted_preview_is_required_before_apply_control_is_rendered(r1b_db):
    setup = _setup_rotation(date_to="2026-09-02")
    _enable_http_actor()
    actor = presensi.User(
        id=91400,
        email="r1b.alice@test.local",
        role="hr_superadmin",
        name="RCR3B HR",
        tenant_id=91000,
        tier="enterprise",
    )
    preview = presensi._shift_rotation_create_dry_run(setup["request"], actor)
    flask_app = _flask_app()

    with flask_app.test_client() as client:
        _login(client)
        empty_page = client.get(
            "/dashboard/admin/rosters?roster_tab=rotation&rotation_view=generate"
        ).get_data(as_text=True)
        preview_page = client.get(
            "/dashboard/admin/rosters?roster_tab=rotation&rotation_view=generate"
            f"&batch_key={preview['batch_key']}"
        ).get_data(as_text=True)

    assert "data-rotation-apply" not in empty_page
    assert "data-rotation-preview" in preview_page
    assert "data-rotation-apply" in preview_page
    assert preview["source_checksum"] in preview_page


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_rcr3b_browser_wizard_previews_applies_reloads_and_stays_responsive(r1b_db):
    _apply_schema()
    _enable_http_actor()
    presensi._create_user(
        name="RCR3B Browser HR",
        email="rcr3b.browser@test.local",
        role="hr_superadmin",
        password="secret123",
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        tier="enterprise",
    )

    flask_app = _flask_app()
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    failures = []

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            _login_browser_context(context, base_url, "rcr3b.browser@test.local")
            page = context.new_page()
            page.on("pageerror", lambda error: failures.append(f"pageerror: {error}"))
            page.on(
                "console",
                lambda message: failures.append(f"console: {message.text}")
                if message.type == "error" and "Failed to load resource" not in message.text
                else None,
            )
            page.on(
                "response",
                lambda response: failures.append(f"http {response.status}: {response.url}")
                if response.url.startswith(base_url) and response.status >= 500
                else None,
            )

            page.goto(
                f"{base_url}/dashboard/admin/rosters?roster_tab=rotation&rotation_view=templates",
                wait_until="networkidle",
            )
            assert page.locator("[data-rotation-ui]").is_visible()
            create = page.locator("[data-rotation-template-create]")
            create.locator('[name="name"]').fill("Browser 2/2 Rotation")
            create.locator('[name="code"]').fill("BROWSER22")
            create.locator('[name="cycle_length_days"]').fill("4")
            create.locator('[name="effective_from"]').fill("2026-09-01")
            create.locator('[name="client_id"]').select_option("91100")
            create.locator('[name="site_id"]').select_option("91200")
            create.locator('[name="default_work_mode_policy_id"]').select_option("1")
            create.locator('button[type="submit"]').click()
            page.wait_for_load_state("networkidle")

            template_card = page.locator("[data-rotation-template]").filter(has_text="Browser 2/2 Rotation")
            assert template_card.is_visible()
            day_selects = template_card.locator('[data-rotation-day-form] select[name="shift_ids"]')
            assert day_selects.count() == 4
            day_selects.nth(0).select_option("91500")
            day_selects.nth(1).select_option("91500")
            day_selects.nth(2).select_option("91501")
            day_selects.nth(3).select_option("91501")
            template_card.locator('[data-rotation-day-form] button[type="submit"]').click()
            page.wait_for_load_state("networkidle")

            template_card = page.locator("[data-rotation-template]").filter(has_text="Browser 2/2 Rotation")
            page.once("dialog", lambda dialog: dialog.accept())
            template_card.locator('form[action$="/activate"] button').click()
            page.wait_for_load_state("networkidle")
            assert template_card.locator(".badge.success").get_by_text("ACTIVE").is_visible()

            page.get_by_role("button", name="Tutup Template Rotasi").click()
            assert page.locator("#rotationTemplateModal").get_attribute("aria-hidden") == "true"
            setup_form = page.locator('[data-roster-group-setup]')
            setup_form.locator('#setup-client').select_option('91100')
            setup_form.locator('#setup-site').select_option('91200')
            setup_form.locator('#setup-name').fill('Browser Group Setup')
            setup_form.locator('#setup-start').fill('2026-09-01')
            setup_form.locator('#setup-end').fill('2026-09-02')
            setup_form.locator('#setup-mode').select_option('1')
            setup_form.locator('[data-setup-pattern] select').select_option('91500')
            setup_form.locator('[data-setup-pattern] input').fill('2')
            setup_form.get_by_role('button', name='Tambah bagian pola').click()
            setup_form.locator('[data-setup-pattern] select').nth(1).select_option('91501')
            setup_form.locator('[data-setup-pattern] input').nth(1).fill('2')
            card = setup_form.locator('.rotation-setup-crew')
            card.locator('[data-crew-name]').fill('Regu Browser')
            card.locator('[data-phase]').select_option('0')
            card.locator('[data-member][data-employee-id="91300"]').check()
            card.locator('[data-leader]').select_option('91300')
            setup_form.get_by_role('button', name='Preview Susunan', exact=True).click()
            setup_form.locator('[data-setup-result]').wait_for(state='visible')
            setup_form.get_by_role('button', name='Simpan Setup', exact=True).click()
            page.wait_for_url('**/rosters?**template_id=*', wait_until='networkidle')
            page.reload(wait_until='networkidle')
            preview_form = page.locator("[data-rotation-preview-form]")
            assert preview_form.locator('[data-rotation-generate-crew] option:checked').text_content().startswith('Regu Browser')
            assert preview_form.locator('[name="crew_ids"]:checked').count() == 1
            preview_form.locator('[name="date_from"]').fill("2026-09-01")
            preview_form.locator('[name="date_to"]').fill("2026-09-02")
            preview_form.locator('[name="work_mode_policy_id"]').select_option("1")
            assert preview_form.locator('[name="crew_ids"]:checked').count() == 1
            preview_form.locator('button[type="submit"]').click()
            page.wait_for_load_state("networkidle")

            preview_panel = page.locator("[data-rotation-preview]")
            assert preview_panel.is_visible()
            assert preview_panel.get_by_text("2", exact=True).first.is_visible()
            conn = presensi._db_connect()
            try:
                assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == 0
            finally:
                conn.close()

            page.once("dialog", lambda dialog: dialog.accept())
            preview_panel.locator("[data-rotation-apply] button").click()
            page.wait_for_load_state("networkidle")
            assert page.get_by_text("Batch sudah diterapkan").is_visible()

            conn = presensi._db_connect()
            try:
                assert conn.execute(
                    "SELECT COUNT(*) FROM employee_rosters WHERE source = 'rotation_template'"
                ).fetchone()[0] == 2
            finally:
                conn.close()

            page.reload(wait_until="networkidle")
            assert page.get_by_text("Batch sudah diterapkan").is_visible()
            assert page.locator("[data-rotation-apply]").count() == 0
            page.set_viewport_size({"width": 390, "height": 844})
            assert not page.get_by_role("heading", name="Batch History").is_visible()
            page.get_by_role("button", name="Batch History", exact=True).click()
            history_dialog = page.get_by_role("dialog", name="Batch History", exact=True)
            history_dialog.wait_for(state="visible")
            assert history_dialog.is_visible()
            assert history_dialog.get_by_role("link", name="Buka Preview").first.is_visible()
            history_dialog.get_by_role("button", name="Tutup Batch History").click()
            history_dialog.wait_for(state="hidden")
            assert not history_dialog.is_visible()
            page.goto(base_url + "/dashboard/admin/rosters?roster_tab=rotation&rotation_view=history", wait_until="networkidle")
            assert page.get_by_role("dialog", name="Batch History", exact=True).is_visible()
            body_widths = page.evaluate(
                "() => ({ scroll: document.body.scrollWidth, client: document.documentElement.clientWidth })"
            )
            assert body_widths["scroll"] <= body_widths["client"] + 2
            context.close()
            browser.close()
    finally:
        server.stop()

    assert failures == []
