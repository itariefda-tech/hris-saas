from __future__ import annotations

import sqlite3

import pytest

import app as presensi
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _prepare_phase2
from tests.test_duty_coverage_phase3_planned import _enable_phase3, _insert_absent_leave
from tests.test_duty_coverage_phase4_apply import _setup_approved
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
def phase9_browser_base(duty_coverage_app):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context_a = contexts[tenant_a]
    context_b = contexts[tenant_b]
    _prepare_phase2(db_path, context_a, create_case=False)
    conn = sqlite3.connect(db_path)
    leave_id = _insert_absent_leave(conn, context_a, status="approved")
    for user_id in (
        context_a["manager_id"],
        context_a["assistant_id"],
        context_b["manager_id"],
    ):
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (presensi._generate_password_hash("secret123"), user_id),
        )
    conn.commit()
    conn.close()
    _enable_phase3(application, tenant_a)
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield application, db_path, context_a, context_b, leave_id, f"http://127.0.0.1:{port}"
    server.stop()


@pytest.fixture()
def phase9_browser_approved(duty_coverage_app):
    application, db_path, contexts, tenant_a, tenant_b = duty_coverage_app
    context_a = contexts[tenant_a]
    context_b = contexts[tenant_b]
    case_key, approved, leave_id, candidates = _setup_approved(
        application, db_path, context_a
    )
    conn = sqlite3.connect(db_path)
    for user_id in (
        context_a["manager_id"],
        context_a["assistant_id"],
        context_b["manager_id"],
    ):
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE id = ?",
            (presensi._generate_password_hash("secret123"), user_id),
        )
    conn.commit()
    conn.close()
    port = _free_port()
    server = _ServerThread(application, port)
    server.start()
    yield (
        db_path,
        context_a,
        context_b,
        case_key,
        approved,
        leave_id,
        candidates,
        f"http://127.0.0.1:{port}",
    )
    server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase9_browser_blockers_cancel_permission_idor_and_reload(
    phase9_browser_base, tmp_path
):
    _, db_path, context_a, context_b, leave_id, base_url = phase9_browser_base
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        operator = browser.new_context(viewport={"width": 1280, "height": 900})
        _browser_login(operator, base_url, context_a["manager_email"])
        page = operator.new_page()
        page.goto(
            f"{base_url}/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08&leave_request_id={leave_id}&duty_date=2026-08-20",
            wait_until="networkidle",
        )
        create = page.locator("[data-dc-create-dialog]")
        create.locator('[name="reason_note"]').fill("Kasus untuk matrix blocker browser.")
        create.get_by_role("button", name="Buat Kasus").click()
        page.get_by_text("Belum ada kandidat dipilih.", exact=True).wait_for()
        case_key = page.url.split("coverage_case=")[1].split("&")[0]

        search = page.locator("[data-dc-candidate-search]")
        search.locator('[name="q"]').fill("TidakAdaSamaSekali")
        search.get_by_role("button", name="Cari").click()
        page.get_by_text("Tidak ada kandidat pada scope site dan tanggal ini.").wait_for()

        search.locator('[name="q"]').fill("Attendance")
        search.get_by_role("button", name="Cari").click()
        blocked = page.locator(".dc-candidate").filter(has_text="Candidate Attendance")
        blocked.get_by_text("Terblokir", exact=True).wait_for()
        assert blocked.get_by_role("button", name="Pilih").is_disabled()
        assert "Attendance evidence" in blocked.inner_text()

        page.get_by_role("button", name="Batalkan").click()
        dialog = page.locator("[data-dc-action-dialog]")
        dialog.locator('[name="reason_note"]').fill("Tidak ada kandidat eligible pada window ini.")
        dialog.locator("[data-dc-action-submit]").click()
        page.locator("[data-dc-detail] .dc-chip").filter(has_text="Cancelled").wait_for()
        page.reload(wait_until="networkidle")
        assert page.locator("[data-dc-detail] .dc-chip").filter(has_text="Cancelled").count() == 1
        page.screenshot(path=tmp_path / "phase9-cancelled-idor.png", full_page=True)
        assert (tmp_path / "phase9-cancelled-idor.png").stat().st_size > 0

        assistant = browser.new_context()
        _browser_login(assistant, base_url, "duty-assistant@test.local")
        assistant_page = assistant.new_page()
        assistant_page.goto(
            f"{base_url}/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08",
            wait_until="networkidle",
        )
        assistant_csrf = assistant_page.evaluate(
            "JSON.parse(document.getElementById('dutyCoverageBootstrap').textContent).csrfToken"
        )
        denied = assistant.request.post(
            f"{base_url}/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/apply",
            data={
                "expected_revision": 1,
                "candidate_freshness_token": "invalid",
                "request_key": "phase9-browser-denied-0001",
            },
            headers={"X-CSRF-Token": assistant_csrf},
        )
        assert denied.status == 403

        foreign = browser.new_context()
        _browser_login(foreign, base_url, context_b["manager_email"])
        missing = foreign.request.get(
            f"{base_url}/dashboard/admin/rosters/duty-coverage/cases/{case_key}"
        )
        assert missing.status == 404
        assistant.close()
        foreign.close()
        operator.close()
        browser.close()

    conn = sqlite3.connect(db_path)
    assert conn.execute(
        "SELECT status FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()[0] == "CANCELLED"
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_rosters WHERE source_reference = ?", (case_key,)
    ).fetchone()[0] == 0
    conn.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase9_browser_network_retry_two_tabs_double_submit_and_reload(
    phase9_browser_approved, tmp_path
):
    db_path, context_a, _, case_key, _, _, _, base_url = phase9_browser_approved
    case_url = (
        f"{base_url}/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08"
        f"&coverage_binder=needs_action&coverage_case={case_key}"
    )
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        session = browser.new_context(viewport={"width": 1280, "height": 900})
        _browser_login(session, base_url, context_a["manager_email"])
        first = session.new_page()
        failed_once = {"value": False}

        def fail_detail_once(route):
            if not failed_once["value"]:
                failed_once["value"] = True
                route.abort()
            else:
                route.continue_()

        first.route(f"**/cases/{case_key}/planned", fail_detail_once)
        first.goto(case_url, wait_until="networkidle")
        first.get_by_text("Detail gagal dimuat", exact=True).wait_for()
        first.get_by_role("button", name="Coba lagi").click()
        first.get_by_role("button", name="Apply ke Roster").wait_for()
        first.unroute(f"**/cases/{case_key}/planned", fail_detail_once)

        second = session.new_page()
        second.goto(case_url, wait_until="networkidle")
        second.get_by_role("button", name="Apply ke Roster").wait_for()
        first.get_by_role("button", name="Apply ke Roster").click()
        second.get_by_role("button", name="Apply ke Roster").click()
        first_submit = first.locator("[data-dc-action-submit]")
        second_submit = second.locator("[data-dc-action-submit]")
        with first.expect_response("**/planned/apply") as first_response:
            with second.expect_response("**/planned/apply") as second_response:
                first_submit.dblclick()
                second_submit.click()
        statuses = sorted([first_response.value.status, second_response.value.status])
        assert statuses == [200, 409]

        for page in (first, second):
            page.reload(wait_until="networkidle")
            page.locator("[data-dc-detail] .dc-chip").filter(has_text="Applied").wait_for()
        first.screenshot(path=tmp_path / "phase9-two-tabs-applied.png", full_page=True)
        assert (tmp_path / "phase9-two-tabs-applied.png").stat().st_size > 0
        assert first.locator("[data-duty-coverage-root]").get_attribute("aria-busy") is None
        session.close()
        browser.close()

    conn = sqlite3.connect(db_path)
    case = conn.execute(
        "SELECT status, replacement_roster_id FROM duty_coverage_cases WHERE case_key = ?",
        (case_key,),
    ).fetchone()
    assert case[0] == "APPLIED"
    assert int(case[1]) > 0
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_rosters WHERE source_reference = ?", (case_key,)
    ).fetchone()[0] == 1
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_events WHERE event_type = 'PLANNED_APPLIED'"
    ).fetchone()[0] == 1
    conn.close()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase9_browser_leave_then_roster_blocker_never_partially_applies(
    phase9_browser_approved, tmp_path
):
    db_path, context_a, _, case_key, _, leave_id, candidates, base_url = (
        phase9_browser_approved
    )
    conn = sqlite3.connect(db_path)
    conn.execute(
        "UPDATE leave_requests SET status = 'pending' WHERE id = ?", (leave_id,)
    )
    conn.commit()
    conn.close()
    case_url = (
        f"{base_url}/dashboard/admin/rosters?roster_tab=duty-coverage&month=2026-08"
        f"&coverage_binder=needs_action&coverage_case={case_key}"
    )
    with sync_playwright() as playwright:
        browser = _launch_chromium(playwright)
        session = browser.new_context(viewport={"width": 1280, "height": 900})
        _browser_login(session, base_url, context_a["manager_email"])
        page = session.new_page()
        page.goto(case_url, wait_until="networkidle")
        page.get_by_text("Leave: Pending", exact=True).wait_for()
        assert page.get_by_role("button", name="Apply ke Roster").count() == 0
        assert "Leave" in page.locator("[data-dc-detail]").inner_text()

        conn = sqlite3.connect(db_path)
        conn.execute(
            "UPDATE leave_requests SET status = 'approved' WHERE id = ?", (leave_id,)
        )
        candidate = candidates["available"]
        conn.execute(
            """
            INSERT INTO employee_rosters(
                tenant_id, employee_id, employee_user_id, assignment_id,
                client_id, site_id, shift_id, roster_date, status, source,
                created_by_user_id, updated_by_user_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, '2026-08-20', 'scheduled', 'manual',
                      ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """,
            (
                context_a["tenant_id"],
                candidate["employee_id"],
                candidate["user_id"],
                candidate["assignment_id"],
                context_a["client_id"],
                context_a["site_id"],
                context_a["shift_id"],
                context_a["manager_id"],
                context_a["manager_id"],
            ),
        )
        conn.commit()
        conn.close()
        page.reload(wait_until="networkidle")
        assert page.get_by_role("button", name="Apply ke Roster").count() == 0
        assert "candidate" in page.locator("[data-dc-detail]").inner_text().lower()
        page.screenshot(path=tmp_path / "phase9-roster-blocker.png", full_page=True)
        assert (tmp_path / "phase9-roster-blocker.png").stat().st_size > 0
        session.close()
        browser.close()

    conn = sqlite3.connect(db_path)
    case = conn.execute(
        "SELECT status, replacement_roster_id FROM duty_coverage_cases WHERE case_key = ?",
        (case_key,),
    ).fetchone()
    assert case[0] == "APPROVED"
    assert case[1] is None
    assert conn.execute(
        "SELECT COUNT(*) FROM employee_rosters WHERE source_reference = ?", (case_key,)
    ).fetchone()[0] == 0
    conn.close()
