import time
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
from tests.test_shift_rotation_preview_rcr2 import _setup_rotation
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor
from tests.test_shift_rotation_ui_rcr3b import _flask_app


def _create_browser_admin(email: str) -> None:
    presensi._create_user(
        name="RCR3C Browser HR",
        email=email,
        role="hr_superadmin",
        password="secret123",
        tenant_id=91000,
        client_id=None,
        site_id=None,
        tier="enterprise",
    )


def _record_browser_failures(page, base_url: str, failures: list[str]) -> None:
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


def _fill_preview_form(page, setup: dict, *, keyboard_submit: bool = False) -> None:
    form = page.locator("[data-rotation-preview-form]")
    form.locator('[name="template_id"]').select_option(str(setup["template_id"]))
    form.locator('[name="date_from"]').fill("2026-09-01")
    form.locator('[name="date_to"]').fill("2026-09-02")
    form.locator('[name="work_mode_policy_id"]').select_option("1")
    crew_checkbox = form.locator(f'input[name="crew_ids"][value="{setup["crew_id"]}"]')
    crew_checkbox.focus()
    page.keyboard.press("Space")
    submit = form.locator('button[type="submit"]')
    if keyboard_submit:
        submit.focus()
        submit.press("Enter")
    else:
        submit.click()


def test_rcr3c_state_accessibility_theme_and_submit_guard_contracts():
    partial = Path("templates/dashboard/_roster_rotation.html").read_text(encoding="utf-8")
    script = Path("static/js/roster_rotation.js").read_text(encoding="utf-8")
    stylesheet = Path("static/css/dashboard.css").read_text(encoding="utf-8")

    assert 'data-rotation-blocked' in partial
    assert 'data-rotation-retry' in partial
    assert 'role="alert"' in partial
    assert 'aria-live="polite"' in partial
    assert 'tabindex="-1"' in partial
    assert 'style="' not in partial
    assert "form.dataset.submitting" in script
    assert "pageshow" in script
    assert "resetRotationForm" in script
    assert ':focus-visible' in stylesheet
    assert 'html[data-theme="light"] .rotation-meta-grid' in stylesheet


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_rcr3c_browser_blocked_retry_keyboard_theme_hard_refresh_and_history(r1b_db):
    setup = _setup_rotation(date_to="2026-09-02")
    _enable_http_actor()
    _create_browser_admin("rcr3c.states@test.local")
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE assignments SET status = 'INACTIVE' WHERE id = 91600")
        conn.commit()
    finally:
        conn.close()

    flask_app = _flask_app()
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    failures: list[str] = []

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1360, "height": 960})
            _login_browser_context(context, base_url, "rcr3c.states@test.local")
            page = context.new_page()
            _record_browser_failures(page, base_url, failures)
            page.goto(
                f"{base_url}/dashboard/admin/rosters?roster_tab=rotation&rotation_view=templates",
                wait_until="networkidle",
            )

            generate_link = page.get_by_role("link", name="Generate Roster")
            generate_link.focus()
            page.keyboard.press("Enter")
            page.wait_for_url("**?roster_tab=rotation&rotation_view=generate")
            page.wait_for_load_state("networkidle")
            assert page.url.endswith("roster_tab=rotation&rotation_view=generate")

            _fill_preview_form(page, setup, keyboard_submit=True)
            page.wait_for_url("**rotation_view=generate&batch_key=*")
            page.wait_for_load_state("networkidle")
            blocked = page.locator("[data-rotation-blocked]")
            assert blocked.is_visible()
            assert blocked.locator('[role="alert"]').is_visible()
            assert page.locator("[data-rotation-apply]").count() == 0

            conn = presensi._db_connect()
            try:
                conn.execute("UPDATE assignments SET status = 'ACTIVE' WHERE id = 91600")
                conn.commit()
            finally:
                conn.close()

            retry = page.locator("[data-rotation-retry]")
            retry.focus()
            page.keyboard.press("Enter")
            page.wait_for_url("**?roster_tab=rotation&rotation_view=generate")
            page.wait_for_load_state("networkidle")
            assert page.locator("[data-rotation-preview]").count() == 0
            _fill_preview_form(page, setup, keyboard_submit=True)
            page.wait_for_url("**rotation_view=generate&batch_key=*")
            page.wait_for_load_state("networkidle")
            assert page.locator("[data-rotation-apply]").is_visible()

            theme_toggle = page.locator("[data-theme-toggle]")
            initial_theme = page.locator("html").get_attribute("data-theme")
            theme_toggle.focus()
            with page.expect_response(
                lambda response: response.url.endswith("/api/user/theme")
                and response.request.method == "POST"
            ) as theme_response:
                page.keyboard.press("Enter")
            assert theme_response.value.status == 200
            changed_theme = page.locator("html").get_attribute("data-theme")
            assert changed_theme in {"light", "dark"}
            assert changed_theme != initial_theme
            theme_tokens = page.locator("html").evaluate(
                "el => ({ panel: getComputedStyle(el).getPropertyValue('--panel').trim(), text: getComputedStyle(el).getPropertyValue('--text').trim() })"
            )
            assert theme_tokens["panel"]
            assert theme_tokens["text"]

            cdp = context.new_cdp_session(page)
            cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
            page.reload(wait_until="networkidle")
            assert page.locator("html").get_attribute("data-theme") == changed_theme
            assert page.locator("[data-rotation-ui]").get_attribute("data-rotation-bound") == "true"
            assert page.locator('script[src*="roster_rotation.js"]').count() == 1
            assert page.locator("[data-rotation-apply]").is_visible()

            history_link = page.get_by_role("link", name="Batch History")
            history_link.focus()
            page.keyboard.press("Enter")
            page.wait_for_url("**rotation_view=history")
            page.wait_for_load_state("networkidle")
            history = page.get_by_role("table", name="Riwayat batch Rotation dan Crew")
            assert history.is_visible()
            assert history.locator("tbody tr").count() == 2
            assert history.get_by_text("blocked", exact=True).is_visible()
            assert history.get_by_text("dry_run_completed", exact=True).is_visible()

            open_preview = history.get_by_role("link", name="Buka Preview").first
            open_preview.focus()
            page.keyboard.press("Enter")
            page.wait_for_url("**rotation_view=generate&batch_key=*")
            page.wait_for_load_state("networkidle")
            assert page.locator("[data-rotation-preview]").is_visible()
            assert page.locator("[data-rotation-apply]").is_visible()
            context.close()
            browser.close()
    finally:
        server.stop()

    assert failures == []


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_rcr3c_slow_preview_double_submit_creates_one_batch(r1b_db, monkeypatch):
    setup = _setup_rotation(date_to="2026-09-02")
    _enable_http_actor()
    _create_browser_admin("rcr3c.submit@test.local")
    original_preview = presensi._shift_rotation_preview_from_form
    call_count = {"value": 0}

    def slow_preview(*args, **kwargs):
        call_count["value"] += 1
        time.sleep(0.8)
        return original_preview(*args, **kwargs)

    monkeypatch.setattr(presensi, "_shift_rotation_preview_from_form", slow_preview)
    flask_app = _flask_app()
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    failures: list[str] = []

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 1280, "height": 900})
            _login_browser_context(context, base_url, "rcr3c.submit@test.local")
            page = context.new_page()
            _record_browser_failures(page, base_url, failures)
            page.goto(
                f"{base_url}/dashboard/admin/rosters?roster_tab=rotation&rotation_view=generate",
                wait_until="networkidle",
            )
            form = page.locator("[data-rotation-preview-form]")
            form.locator('[name="template_id"]').select_option(str(setup["template_id"]))
            form.locator('[name="date_from"]').fill("2026-09-01")
            form.locator('[name="date_to"]').fill("2026-09-02")
            form.locator('[name="work_mode_policy_id"]').select_option("1")
            form.locator(f'input[name="crew_ids"][value="{setup["crew_id"]}"]').check()
            button = form.locator('button[type="submit"]')
            with page.expect_navigation(wait_until="networkidle"):
                button.evaluate("button => { button.click(); button.click(); }")

            assert call_count["value"] == 1
            assert page.locator("[data-rotation-preview]").is_visible()
            conn = presensi._db_connect()
            try:
                batch_count = conn.execute(
                    "SELECT COUNT(*) FROM shift_r1g_bulk_batches WHERE operation_type = 'rotation_generate'"
                ).fetchone()[0]
            finally:
                conn.close()
            assert batch_count == 1
            context.close()
            browser.close()
    finally:
        server.stop()

    assert failures == []
