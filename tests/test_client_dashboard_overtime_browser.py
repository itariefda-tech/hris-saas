import pytest

import app as presensi
from tests.test_overtime_engine_ds4 import _prepare_ds4
from tests.test_overtime_client_authorization import _prepare_authorization_db
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def _setup_client_overtime_browser_fixture(tmp_path, monkeypatch, *, policy_overrides=None):
    timesheet, tenant_actor = _prepare_ds4(tmp_path, monkeypatch)
    client_actor = presensi.User(
        id=59902,
        email="client.overtime.browser@test.local",
        role="client_admin",
        name="Client Overtime PIC",
        tier="enterprise",
        tenant_id=50100,
        client_id=50200,
        site_id=50300,
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, client_id, site_id, tier, created_at
            ) VALUES (?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?)
            """,
            (
                client_actor.id,
                client_actor.email,
                client_actor.name,
                client_actor.role,
                presensi._generate_password_hash("secret123"),
                client_actor.tenant_id,
                client_actor.client_id,
                client_actor.site_id,
                client_actor.tier,
                presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._set_client_user_sites(client_actor.id, 50200, [50300])
    presensi._save_client_dashboard_policy(50200, policy_overrides or {"izin_overtime": True})
    request_row = presensi._create_overtime_request(
        timesheet_id=timesheet["id"],
        work_date="2026-07-18",
        requested_minutes=60,
        reason="Arahan PIC secara verbal; penambahan jam kerja.",
        actor=tenant_actor,
        overtime_type="hours",
        overtime_category="shift_extension",
        submit=True,
    )
    return timesheet, tenant_actor, client_actor, request_row


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_client_dashboard_overtime_approval_and_history_browser(tmp_path, monkeypatch):
    timesheet, tenant_actor, client_actor, request_row = _setup_client_overtime_browser_fixture(
        tmp_path, monkeypatch
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    server = _ServerThread(flask_app, _free_port())
    server.start()
    base_url = f"http://127.0.0.1:{server.server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = None
            try:
                context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
                _login_browser_context(context, base_url, client_actor.email)
                page = context.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto("/dashboard/client?pane=1", wait_until="networkidle")
                page.locator('[data-client-nav="work"]').first.click()

                row = page.locator(f'#clientOvertimeRows tr[data-overtime-row="{request_row["id"]}"]')
                row.wait_for(state="visible")
                assert "Stage5 Worker" in row.inner_text()
                assert "Penambahan jam shift" in row.inner_text()
                assert "1 jam" in row.inner_text()
                row.scroll_into_view_if_needed()
                row.locator("td").first.click()
                assert "arahan pic secara verbal" in page.locator("#clientOvertimeDetail").inner_text().lower()
                row.locator('[data-overtime-decision="approve"]').click()
                with page.expect_response(lambda response: f"/api/overtime/requests/{request_row['id']}/approve" in response.url):
                    page.locator("#overtimeDecisionSubmit").click()

                assert row.locator(".status-badge").inner_text() == "Approved"
                history_item = page.locator(f'#overtimeHistoryList [data-overtime-history-id="{request_row["id"]}"]')
                history_item.wait_for(state="visible")
                assert "menunggu lock periode" in history_item.inner_text().lower()
                assert "menunggu lock periode" in page.locator("#clientOvertimeDetail").inner_text().lower()

                presensi._transition_overtime_period(
                    timesheet["id"],
                    action="LOCK",
                    actor=tenant_actor,
                    reason="Finalisasi periode Overtime browser test.",
                )
                page.locator("#overtimeHistoryReload").click()
                history_item.locator(".overtime-history-item__meta").get_by_text("Siap Payroll", exact=True).wait_for(state="visible")
                assert "Siap Payroll" in history_item.inner_text()

                page.set_viewport_size({"width": 390, "height": 844})
                assert page.locator("#overtimeHistory").is_visible()
                overflowing = page.evaluate(
                    """() => [...document.querySelectorAll('body *')]
                      .filter((el) => el.getBoundingClientRect().right > window.innerWidth + 1)
                      .map((el) => {
                        let ancestor = el.parentElement;
                        let clip = '';
                        while (ancestor && ancestor !== document.body) {
                          const overflow = getComputedStyle(ancestor).overflowX;
                          if (['hidden', 'clip', 'auto', 'scroll'].includes(overflow)) {
                            clip = `${ancestor.tagName.toLowerCase()}.${typeof ancestor.className === 'string' ? ancestor.className : ''}`;
                            break;
                          }
                          ancestor = ancestor.parentElement;
                        }
                        return {
                          tag: el.tagName.toLowerCase(), id: el.id,
                          className: typeof el.className === 'string' ? el.className : '',
                          right: Math.round(el.getBoundingClientRect().right), clip
                        };
                      })
                      .filter((el) => !el.clip)
                      .slice(0, 12)
                      .concat([{ rootWidth: document.documentElement.scrollWidth, viewport: window.innerWidth }])"""
                )
                assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"), overflowing
                assert errors == []
            finally:
                if context is not None:
                    context.close()
                browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_client_pic_approval_activates_dsbev1_overtime_badge(tmp_path, monkeypatch):
    employee, client_pic, today, _plan, _policy = _prepare_authorization_db(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        for user_id in (employee.id, client_pic.id):
            conn.execute(
                "UPDATE users SET password_hash = ? WHERE id = ?",
                (presensi._generate_password_hash("secret123"), user_id),
            )
        conn.commit()
    finally:
        conn.close()
    presensi._set_client_user_sites(client_pic.id, client_pic.client_id, [client_pic.site_id])
    presensi._save_client_dashboard_policy(client_pic.client_id, {"izin_overtime": True})
    authorization = presensi._create_overtime_authorization(
        work_date=today,
        requested_minutes=90,
        reason="PIC meminta penyelesaian pekerjaan setelah jadwal.",
        actor=employee,
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    server = _ServerThread(flask_app, _free_port())
    server.start()
    base_url = f"http://127.0.0.1:{server.server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            client_context = browser.new_context(base_url=base_url, viewport={"width": 1440, "height": 1000})
            employee_context = None
            try:
                _login_browser_context(client_context, base_url, client_pic.email)
                client_page = client_context.new_page()
                errors = []
                client_page.on("pageerror", lambda error: errors.append(str(error)))
                client_page.goto("/dashboard/client?pane=1", wait_until="networkidle")
                authorization_row = client_page.locator("#clientOvertimeAuthorizationRows tr").filter(
                    has_text="Stage5 Worker"
                )
                authorization_row.wait_for(state="visible")
                assert "1 jam 30 menit diminta" in authorization_row.inner_text()
                authorization_row.locator('[data-overtime-authorization-decision="approve"]').click()
                with client_page.expect_response(
                    lambda response: f"/api/overtime/authorizations/{authorization['id']}/approve" in response.url
                ) as approval_response:
                    client_page.locator("#overtimeDecisionSubmit").click()
                approved_payload = approval_response.value.json()["data"]
                assert approved_payload["status"] == "approved"
                assert approved_payload["checkout_at"] is None, approved_payload
                assert approved_payload["live_over_cap_minutes"] == 0, {
                    key: approved_payload.get(key)
                    for key in (
                        "work_date", "scheduled_start", "scheduled_end", "is_overnight",
                        "timezone", "live_status", "live_overtime_minutes", "live_over_cap_minutes",
                    )
                }
                with client_page.expect_response(
                    lambda response: response.url.endswith("/api/overtime/authorizations?limit=100")
                ) as refresh_response:
                    client_page.locator("#overtimeAuthorizationReload").click()
                assert refresh_response.value.json()["data"][0]["status"] == "approved"
                client_page.wait_for_timeout(100)
                assert "Approved" in authorization_row.inner_text(), authorization_row.inner_text()

                employee_context = browser.new_context(base_url=base_url, viewport={"width": 390, "height": 844})
                _login_browser_context(employee_context, base_url, employee.email)
                employee_page = employee_context.new_page()
                employee_page.on("pageerror", lambda error: errors.append(str(error)))
                with employee_page.expect_response(
                    lambda response: response.url.endswith("/api/overtime/authorizations?limit=100")
                ) as employee_authorizations_response:
                    employee_page.goto("/dashboard/pegawai", wait_until="networkidle")
                employee_authorizations = employee_authorizations_response.value.json()["data"]
                assert len(employee_authorizations) == 1, employee_authorizations
                assert employee_authorizations[0]["status"] == "approved"
                assert employee_authorizations[0]["checkout_at"] is None
                badge = employee_page.locator("#dsbOvertimeActiveBadge")
                badge_state = badge.evaluate(
                    "el => ({hidden: el.hidden, text: el.innerText, title: el.querySelector('[data-dsb-overtime-badge-title]')?.textContent})"
                )
                assert badge_state["hidden"] is False, {
                    "badge": badge_state,
                    "authorization": {
                        key: employee_authorizations[0].get(key)
                        for key in ("status", "checkout_at", "live_status", "approved_minutes")
                    },
                    "page_errors": errors,
                }
                assert "Overtime disetujui Client" in badge.inner_text()
                assert "maksimum 1 jam 30 menit" in badge.inner_text()
                assert employee_page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
                assert errors == []
            finally:
                if employee_context is not None:
                    employee_context.close()
                client_context.close()
                browser.close()
    finally:
        server.stop()


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_client_dashboard_desktop_and_mobile_card_spacing_consistency(tmp_path, monkeypatch):
    _timesheet, _tenant_actor, client_actor, _request_row = _setup_client_overtime_browser_fixture(
        tmp_path,
        monkeypatch,
        policy_overrides={
            "edit_site": True,
            "tambah_pegawai": True,
            "edit_policy": True,
            "izin_kehadiran": True,
            "izin_overtime": True,
            "report_kehadiran": True,
            "guard_tour": True,
            "patrol_ops": True,
            "payroll": True,
        },
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    server = _ServerThread(flask_app, _free_port())
    server.start()
    base_url = f"http://127.0.0.1:{server.server.server_port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            try:
                for vp_name, viewport, expected_gap in (
                    ("desktop", {"width": 1440, "height": 1000}, 16),
                    ("mobile", {"width": 390, "height": 844}, 14),
                ):
                    context = browser.new_context(base_url=base_url, viewport=viewport)
                    try:
                        _login_browser_context(context, base_url, client_actor.email)
                        page = context.new_page()
                        errors = []
                        page.on("pageerror", lambda error: errors.append(str(error)))
                        page.goto("/dashboard/client", wait_until="networkidle")
                        page.locator("#clientOvertimeRows tr[data-overtime-row]").first.wait_for(state="attached")

                        for nav_key in ("overview", "people", "attendance", "work", "modules", "settings"):
                            if vp_name == "mobile":
                                if nav_key == "modules":
                                    page.evaluate("window.ClientDashboard && window.ClientDashboard.setPage('modules')")
                                else:
                                    page.locator(f'.client-mobile-nav [data-client-nav="{nav_key}"]').click()
                            else:
                                page.locator(f'.client-sidebar [data-client-nav="{nav_key}"]').first.click()
                            if nav_key == "people":
                                page.locator("[data-client-show-inactive]").click()

                            metrics = page.evaluate(
                                """(key) => {
                                  const section = document.querySelector(`[data-client-page="${key}"]`);
                                  const isVisible = (el) => {
                                    const r = el.getBoundingClientRect();
                                    const s = getComputedStyle(el);
                                    return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden';
                                  };
                                  const stackSelectors = '.client-kpi-marquee, .content-grid, .surface-card';
                                  const cards = Array.from(section.querySelectorAll(stackSelectors)).filter((el) => {
                                    if (!isVisible(el)) return false;
                                    if (el.classList.contains('surface-card') && el.closest('.content-grid')) return false;
                                    return true;
                                  });
                                  const verticalGaps = [];
                                  for (let i = 1; i < cards.length; i += 1) {
                                    const prev = cards[i - 1].getBoundingClientRect();
                                    const curr = cards[i].getBoundingClientRect();
                                    verticalGaps.push(Math.round(curr.top - prev.bottom));
                                  }
                                  const gridGaps = Array.from(section.querySelectorAll('.content-grid'))
                                    .filter(isVisible)
                                    .map((g) => parseInt(getComputedStyle(g).rowGap || getComputedStyle(g).gap, 10));
                                  const visibleKpiGrids = Array.from(section.querySelectorAll('.client-kpi-grid')).filter(isVisible).length;
                                  const mirroredPending = Array.from(section.querySelectorAll('[data-kpi-mirror-for="overtimePendingCount"]'))
                                    .map((el) => el.textContent.trim());
                                  return {
                                    verticalGaps,
                                    gridGaps,
                                    visibleKpiGrids,
                                    mirroredPending,
                                    overflow: document.documentElement.scrollWidth > window.innerWidth,
                                  };
                                }""",
                                nav_key,
                            )
                            assert metrics["overflow"] is False, (vp_name, nav_key, metrics)
                            assert all(gap == expected_gap for gap in metrics["verticalGaps"]), (vp_name, nav_key, metrics)
                            assert all(gap == expected_gap for gap in metrics["gridGaps"]), (vp_name, nav_key, metrics)
                            if nav_key in ("overview", "work"):
                                assert metrics["visibleKpiGrids"] == (1 if vp_name == "desktop" else 2), (vp_name, nav_key, metrics)
                            if vp_name == "mobile" and nav_key == "work":
                                assert metrics["mirroredPending"] == ["1"], metrics
                        assert errors == []
                    finally:
                        context.close()
            finally:
                browser.close()
    finally:
        server.stop()
