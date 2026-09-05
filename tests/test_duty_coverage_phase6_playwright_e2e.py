from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import _enable_phase3, _insert_absent_leave
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    sync_playwright,
)


def _browser_login(context, base_url, email):
    response = context.request.post(
        f"{base_url}/api/auth/login",
        data={"identifier": email, "password": "secret123", "login_type": "email"},
    )
    assert response.status == 200, response.text()


@pytest.fixture()
def phase6_browser(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context, create_case=False)
    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE users SET password_hash = ? WHERE id = ?",
        (presensi._generate_password_hash("secret123"), context["manager_id"]),
    )
    leave_id = _insert_absent_leave(conn, context, status="approved")
    reviewer = conn.execute(
        """
        INSERT INTO users(email, name, role, password_hash, is_active, tier,
                          tenant_id, created_at, updated_at)
        VALUES ('phase6-reviewer@test.local', 'Phase 6 Reviewer', 'hr_superadmin', ?,
                1, 'enterprise', ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        (presensi._generate_password_hash("secret123"), tenant_a),
    )
    reviewer_id = int(reviewer.lastrowid)
    conn.commit()
    conn.close()
    _enable_phase3(application, tenant_a)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield application, db_path, context, leave_id, reviewer_id, f"http://127.0.0.1:{port}"
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_roster_daily_child_workflow_defaults_and_scopes_form_to_list(phase6_browser):
    _, _, context, _, _, base_url = phase6_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        session = browser.new_context(viewport={"width": 1440, "height": 960})
        _browser_login(session, base_url, context["manager_email"])
        page = session.new_page()
        page.goto(
            f"{base_url}/dashboard/admin/rosters?roster_tab=daily&month=2026-08",
            wait_until="networkidle",
        )

        parent_tabs = page.get_by_role("navigation", name="Work Schedule Workspace Tabs")
        daily_tabs = page.get_by_role("navigation", name="Roster Harian Child Tabs")
        assert parent_tabs.get_by_role("link", name="Salin Roster").count() == 0
        assert parent_tabs.get_by_role("link", name="Import Roster").count() == 0
        assert daily_tabs.get_by_role("link", name="Daftar Roster").get_attribute("aria-current") == "page"
        assert page.locator("[data-roster-form]").is_visible()
        assert page.locator(".roster-list-panel").is_visible()
        publication_button = page.get_by_role("button", name="Lihat status publikasi roster")
        assert publication_button.is_visible()
        assert "is-attention" in (publication_button.get_attribute("class") or "")
        publication_button.click()
        publication_modal = page.locator("#rosterPublicationInfoModal")
        assert publication_modal.get_attribute("aria-hidden") == "false"
        publication_message = publication_modal.inner_text()
        assert "Work Schedule" in publication_message
        assert any(
            phrase in publication_message
            for phrase in ("belum dipublikasikan", "perlu Lock Roster Ulang", "sudah aktif")
        )
        publication_modal.get_by_role("button", name="Tutup").click()
        assert publication_modal.get_attribute("aria-hidden") == "true"
        daily_tab_boxes = daily_tabs.get_by_role("link").evaluate_all(
            "tabs => tabs.map(tab => tab.getBoundingClientRect().toJSON())"
        )
        assert all(179 <= box["width"] <= 181 for box in daily_tab_boxes)
        assert daily_tabs.bounding_box()["y"] < page.locator(".roster-list-panel").bounding_box()["y"]
        assert page.locator(".roster-list-panel").bounding_box()["y"] < page.locator(
            "[data-roster-form]"
        ).bounding_box()["y"]

        daily_tabs.get_by_role("link", name="Salin Roster").click()
        page.wait_for_load_state("networkidle")
        assert "daily_view=copy" in page.url
        assert page.locator("[data-roster-form]").count() == 0
        assert page.get_by_role("button", name="Lihat status publikasi roster").count() == 0
        assert page.locator("[data-roster-copy]").is_visible()
        assert page.locator(".roster-list-panel").count() == 0

        page.get_by_role("navigation", name="Roster Harian Child Tabs").get_by_role("link", name="Daftar Roster").click()
        page.wait_for_load_state("networkidle")
        page.get_by_role("button", name="Import", exact=True).click()
        page.locator("#rosterImportModal").wait_for(state="visible")
        assert page.locator("[data-roster-form]").count() == 1
        assert page.get_by_role("button", name="Lihat status publikasi roster").count() == 1
        assert page.locator("[data-roster-import]").is_visible()
        assert page.get_by_role("link", name="Download Template CSV").is_visible()

        session.close()
        browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase6_browser_planned_flow_reload_history_mobile_dark_and_accessibility(phase6_browser, tmp_path):
    _, db_path, context, leave_id, _, base_url = phase6_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        session = browser.new_context(viewport={"width": 1440, "height": 960})
        _browser_login(session, base_url, context["manager_email"])
        page = session.new_page()
        page_errors = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))
        page.goto(
            f"{base_url}/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08&leave_request_id={leave_id}&duty_date=2026-08-20",
            wait_until="networkidle",
        )
        create = page.locator("[data-dc-create-dialog]")
        assert create.evaluate("el => el.open")
        assert create.evaluate("el => el.contains(document.activeElement)")
        assert create.locator('[name="leave_request_id"]').input_value() == str(leave_id)
        page.keyboard.press("Escape")
        assert not create.evaluate("el => el.open")

        page.locator("[data-dc-open-create]").click()
        create.locator('[name="reason_note"]').fill("")
        create.get_by_role("button", name="Tutup dialog").click()
        assert not create.evaluate("el => el.open")

        page.locator("[data-dc-open-create]").click()
        create.get_by_role("button", name="Batal").click()
        assert not create.evaluate("el => el.open")

        page.locator("[data-dc-open-create]").click()
        create.locator('[name="reason_note"]').fill("Pengganti untuk Leave approved.")
        create.get_by_role("button", name="Buat Kasus").click()
        page.get_by_text("Belum ada kandidat dipilih.", exact=True).wait_for()

        search = page.locator("[data-dc-candidate-search]")
        search.locator('[name="q"]').fill("Available")
        search.get_by_role("button", name="Cari").click()
        candidate = page.locator(".dc-candidate").filter(has_text="Candidate Available")
        candidate.get_by_role("button", name="Pilih").click()
        page.get_by_role("button", name="Catat Consent").wait_for()

        page.get_by_role("button", name="Catat Consent").click()
        action = page.locator("[data-dc-action-dialog]")
        action.locator('[name="confirmation_note"]').fill("Kandidat bersedia melalui telepon.")
        action.locator("[data-dc-action-submit]").click()
        page.get_by_role("button", name="Tandai Siap").wait_for()
        page.get_by_role("button", name="Tandai Siap").click()
        action.locator("[data-dc-action-submit]").click()
        page.get_by_role("button", name="Ajukan Approval").wait_for()
        page.get_by_role("button", name="Ajukan Approval").click()
        action.locator("[data-dc-action-submit]").click()
        page.get_by_role("button", name="Approve", exact=True).wait_for()
        page.get_by_role("button", name="Approve", exact=True).click()
        action.locator("[data-dc-action-submit]").click()
        page.get_by_role("button", name="Apply ke Roster").wait_for()

        page.reload(wait_until="networkidle")
        page.get_by_role("button", name="Apply ke Roster").wait_for()
        page.get_by_role("button", name="Apply ke Roster").click()
        action.locator("[data-dc-action-submit]").click()
        page.locator("[data-dc-detail] .dc-panel-head .dc-chip").filter(has_text="Applied").wait_for()
        assert "Roster pengganti berhasil diterapkan" in page.locator("[data-dc-toast]").inner_text()
        assert page.locator('[data-dc-binder="history"]').get_attribute("aria-pressed") == "true"

        page.locator('[data-dc-binder="in_progress"]').click()
        assert "coverage_binder=in_progress" in page.url
        page.go_back(wait_until="networkidle")
        assert page.locator('[data-dc-binder="history"]').get_attribute("aria-pressed") == "true"
        page.go_forward(wait_until="networkidle")
        assert page.locator('[data-dc-binder="in_progress"]').get_attribute("aria-pressed") == "true"

        if page.locator("html").get_attribute("data-theme") != "dark":
            with page.expect_response("**/api/user/theme"):
                page.locator("[data-theme-toggle]").click()
        assert page.locator("html").get_attribute("data-theme") == "dark"
        page.set_viewport_size({"width": 390, "height": 844})
        page.reload(wait_until="networkidle")
        assert page.locator("html").get_attribute("data-theme") == "dark"
        assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        assert page.evaluate("(() => { const ids=[...document.querySelectorAll('[id]')].map(el=>el.id); return ids.length === new Set(ids).size; })()")
        assert page.locator("[data-duty-coverage-root]").count() == 1
        page.screenshot(path=tmp_path / "phase6-planned-mobile-dark.png", full_page=True)
        assert (tmp_path / "phase6-planned-mobile-dark.png").stat().st_size > 0
        assert page_errors == []

        conn = sqlite3.connect(db_path)
        assert conn.execute("SELECT COUNT(*) FROM duty_coverage_cases WHERE status='APPLIED'").fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM notifications").fetchone()[0] >= 1
        conn.close()
        session.close()
        browser.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase6_browser_emergency_apply_then_different_reviewer(phase6_browser, tmp_path):
    _, db_path, context, _, _, base_url = phase6_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        operator = browser.new_context(viewport={"width": 1280, "height": 900})
        _browser_login(operator, base_url, context["manager_email"])
        page = operator.new_page()
        page.goto(
            f"{base_url}/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08",
            wait_until="networkidle",
        )
        page.locator("[data-dc-open-create]").click()
        create = page.locator("[data-dc-create-dialog]")
        create.locator('[name="mode"]').select_option("emergency")
        roster_select = create.locator('[name="original_roster_id"]')
        absent_option = roster_select.locator("option").filter(has_text="Absent A")
        roster_select.select_option(absent_option.get_attribute("value"))
        create.locator('[name="reason_note"]').fill("No show pada briefing awal shift.")
        create.get_by_role("button", name="Buat Kasus").click()
        page.get_by_text("Belum ada kandidat dipilih.", exact=True).wait_for()

        search = page.locator("[data-dc-candidate-search]")
        search.locator('[name="q"]').fill("Available")
        search.get_by_role("button", name="Cari").click()
        page.locator(".dc-candidate").filter(has_text="Candidate Available").get_by_role("button", name="Pilih").click()
        page.get_by_role("button", name="Emergency Apply").click()
        action = page.locator("[data-dc-action-dialog]")
        action.locator('[name="confirmation_note"]').fill("Kandidat menyatakan bersedia melalui telepon.")
        action.locator('[name="reason_note"]').fill("Employee asal tidak hadir saat briefing.")
        action.locator('[name="explicit_confirmation"]').check()
        action.locator("[data-dc-action-submit]").click()
        page.locator("[data-dc-detail] .dc-panel-head .dc-chip").filter(has_text="Review Pending").wait_for()
        case_url = page.url
        page.screenshot(path=tmp_path / "phase6-emergency-review-pending.png", full_page=True)
        operator.close()

        reviewer = browser.new_context(viewport={"width": 1024, "height": 820})
        _browser_login(reviewer, base_url, "phase6-reviewer@test.local")
        review_page = reviewer.new_page()
        review_page.goto(case_url, wait_until="networkidle")
        review_page.get_by_role("button", name="Review Emergency").click()
        review_dialog = review_page.locator("[data-dc-action-dialog]")
        review_dialog.locator('[name="review_note"]').fill("Evidence briefing dan persetujuan kandidat telah diverifikasi.")
        review_dialog.locator("[data-dc-action-submit]").click()
        review_page.locator("[data-dc-detail] .dc-panel-head .dc-chip").filter(has_text="Reviewed").wait_for()
        recovery_button = review_page.get_by_role("button", name="Pulihkan Roster")
        recovery_button.wait_for()
        recovery_button.click()
        recovery_dialog = review_page.locator("[data-dc-action-dialog]")
        recovery_dialog.locator('[name="reason_note"]').fill(
            "Koordinasi emergency dibatalkan sebelum aktivitas downstream."
        )
        recovery_dialog.locator('[name="explicit_confirmation"]').check()
        recovery_dialog.locator("[data-dc-action-submit]").click()
        review_page.locator("[data-dc-detail] .dc-panel-head .dc-chip").filter(has_text="Closed").wait_for()
        review_page.evaluate("localStorage.setItem('theme', 'light')")
        review_page.reload(wait_until="networkidle")
        assert review_page.locator("html").get_attribute("data-theme") == "light"
        assert review_page.locator("[data-dc-detail] .dc-panel-head .dc-chip").filter(has_text="Closed").count() == 1
        assert review_page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
        reviewer.close()
        browser.close()

    conn = sqlite3.connect(db_path)
    stored = conn.execute(
        "SELECT status, reviewed_by_user_id, replacement_roster_id FROM duty_coverage_cases WHERE mode='emergency'"
    ).fetchone()
    assert stored[0] == "CLOSED"
    assert int(stored[1]) > 0
    assert stored[2] is None
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE event_type = 'RECOVERY_COMPLETED'"
    ).fetchone()[0] == 1
    conn.close()
