from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from tests.test_assignment_ui_phase_d import assignment_phase_d_db
from tests.test_employee_import_phase10_playwright_e2e import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login,
    sync_playwright,
)


SIDE_EFFECT_TABLES = (
    "users",
    "notifications",
    "attendance",
    "attendance_events",
    "payroll",
    "payroll_employee_profiles",
)


def _table_counts(db_path) -> dict[str, int]:
    conn = sqlite3.connect(db_path)
    try:
        return {
            table: int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in SIDE_EFFECT_TABLES
        }
    finally:
        conn.close()


@pytest.fixture()
def assignment_phase_f_browser(assignment_phase_d_db, monkeypatch):
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    conn = sqlite3.connect(assignment_phase_d_db)
    conn.execute(
        "UPDATE users SET password_hash=? WHERE id=811",
        (presensi._generate_password_hash("secret123"),),
    )
    conn.commit()
    conn.close()

    before_side_effects = _table_counts(assignment_phase_d_db)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield assignment_phase_d_db, f"http://127.0.0.1:{port}", before_side_effects
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase_f_browser_activation_hard_reload_and_optional_account_contract(
    assignment_phase_f_browser,
):
    db_path, base_url, before_side_effects = assignment_phase_f_browser
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        context = browser.new_context(
            base_url=base_url,
            viewport={"width": 1440, "height": 1000},
        )
        _login(context, base_url, "phase-d.admin@example.test")
        page = context.new_page()
        page_errors: list[str] = []
        page.on("pageerror", lambda error: page_errors.append(str(error)))

        page.goto(
            f"{base_url}/dashboard/admin/assignments?tab=create",
            wait_until="networkidle",
        )
        assert page.get_by_role("navigation", name="Assignment Workspace Tabs").is_visible()
        assert page.get_by_role("link", name="HR Management", exact=True).get_attribute(
            "href"
        ).endswith("/dashboard/admin/assignments?tab=assignment")
        assert page.locator('[aria-label="HR Management submenu"]').get_by_role(
            "link", name="Assignment", exact=True
        ).get_attribute("aria-current") == "page"
        assert page.locator("#add-assignment").is_visible()
        create_status = page.locator("#assignment-create-form [name='status']")
        assert create_status.get_attribute("type") == "hidden"
        assert create_status.input_value() == "ACTIVE"
        assert not create_status.is_visible()
        requirements_trigger = page.locator("[data-assignment-requirements-open]")
        assert requirements_trigger.get_attribute("aria-expanded") == "false"
        requirements_trigger.click()
        requirements_dialog = page.locator("#assignment-requirements-dialog")
        assert requirements_dialog.is_visible()
        assert "bukan lagi syarat Assignment" in (requirements_dialog.text_content() or "")
        page.keyboard.press("Escape")
        assert not requirements_dialog.is_visible()
        assert requirements_trigger.get_attribute("aria-expanded") == "false"
        assert page.locator("input[name='employee_ids'][value='81101']").count() == 1
        assert page.locator("input[name='employee_ids'][value='81102']").count() == 1
        assert page.locator("input[name='employee_ids'][value='81103']").count() == 0
        draft_text = page.locator(
            "[data-assignment-excluded-employee='81103']"
        ).text_content() or ""
        assert "DRAFT" in draft_text
        assert "6/6 section" in draft_text

        csrf_token = page.locator("meta[name='csrf-token']").get_attribute("content")
        readiness_response = context.request.get(
            f"{base_url}/dashboard/admin/employees/81103/activation-readiness"
        )
        assert readiness_response.status == 200
        readiness = readiness_response.json()["data"]
        assert readiness["completeness"]["percent"] == 100
        assert readiness["assignment_eligible"] is False

        activated = context.request.post(
            f"{base_url}/dashboard/admin/employees/81103/activate",
            data={
                "target_status": "active",
                "expected_readiness_version": readiness["readiness_version"],
                "reason": "Phase F browser hard-reload evidence",
            },
            headers={"X-CSRF-Token": csrf_token or ""},
        )
        assert activated.status == 200, activated.text()
        activation_result = activated.json()["data"]
        assert activation_result["changed"] is True
        assert activation_result["side_effects"] == {
            "account_status": "not_available",
            "assignments": 0,
            "user_accounts": 0,
        }

        page.reload(wait_until="networkidle")
        assert page.locator("input[name='employee_ids'][value='81103']").count() == 1

        page.locator("input[name='employee_ids'][value='81101']").check()
        page.locator("input[name='employee_ids'][value='81102']").check()
        assert page.locator("[data-assignment-employee-count]").inner_text() == "2 dipilih"
        page.locator("#assignment-site").select_option("811")
        page.locator("#assignment-job-title").select_option("8112")
        page.locator("#assignment-start").fill("2026-08-24")
        page.locator("#assignment-create-form button[type='submit']").click()
        page.wait_for_url("**/dashboard/admin/assignments?tab=list")
        page.reload(wait_until="networkidle")
        assert "Eligible No Account" in page.locator("#assignment-list").inner_text()
        assignment_text = page.locator("#assignment-list").inner_text()
        assert "Eligible No Account" in assignment_text
        assert "Eligible With Account" in assignment_text
        employee_cells = page.locator("#assignment-list tbody tr[data-assignment-row] td:first-child").all_inner_texts()
        for cell in employee_cells:
            assert "Akun" not in cell
            assert "ACTIVE" not in cell
            assert "INACTIVE" not in cell
        edit_statuses = page.locator("select[id^='assignment-status-']")
        assert edit_statuses.count() == 2
        for status_select in edit_statuses.all():
            assert status_select.locator("option").evaluate_all(
                "options => options.map(option => option.value)"
            ) == ["ACTIVE", "ENDED"]
            assert status_select.input_value() == "ACTIVE"
        assert page_errors == []
        browser.close()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT employee_id, employee_user_id, COUNT(*) AS row_count
            FROM assignments
            GROUP BY employee_id, employee_user_id
            ORDER BY employee_id
            """
        ).fetchall()
        assert [tuple(row) for row in rows] == [
            (81101, None, 1),
            (81102, 812, 1),
        ]
        assert conn.execute(
            "SELECT COUNT(*) FROM assignments WHERE employee_id=81103"
        ).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM assignments WHERE status='ACTIVE'"
        ).fetchone()[0] == 2
        assert conn.execute(
            """
            SELECT COUNT(*) FROM employee_employment_histories
            WHERE employee_id=81103 AND change_type='employee_activation'
            """
        ).fetchone()[0] == 1
    finally:
        conn.close()
    assert _table_counts(db_path) == before_side_effects
