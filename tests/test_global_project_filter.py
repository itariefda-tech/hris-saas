from __future__ import annotations

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_leave_policy_toggle import _prepare_leave_db


def test_unified_project_filter_macro_renders_on_attendance_and_payroll(tmp_path, monkeypatch):
    """Verify that the shared project filter component is used across parent attendance and payroll."""
    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_module_access", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_is_pro", lambda *_args: True)
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda *_args: True)

    conn = presensi._db_connect()
    try:
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
            "VALUES (50301, 50100, 50200, 'Project Alpha', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)"
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "email": actor.email, "role": actor.role}

        # 1. Attendance Live Report
        res_attendance = client.get("/dashboard/admin/attendance?site_id=50300")
        assert res_attendance.status_code == 200
        html_att = res_attendance.get_data(as_text=True)
        assert 'project-scope-card' in html_att
        assert 'Lokasi Operasional / Project Scope' in html_att
        assert 'id="attendance-project-filter" name="site_id"' in html_att
        assert 'data-attendance-project-filter' in html_att
        assert 'global_project_filter.js' in html_att

        # 2. Manual Approval (Attendance & Leave)
        res_approvals = client.get("/dashboard/admin/approvals?site_id=50300")
        assert res_approvals.status_code == 200
        html_appr = res_approvals.get_data(as_text=True)
        assert 'project-scope-card' in html_appr
        assert 'Lokasi Operasional / Project Scope' in html_appr
        assert 'id="manual-approval-project-filter" name="site_id"' in html_appr
        assert 'data-manual-approval-project-filter' in html_appr

        # 3. Bulk Approval Review Page
        res_bulk = client.get("/dashboard/approvals/attendance-bulk?site_id=50300", follow_redirects=True)
        assert res_bulk.status_code == 200
        html_bulk = res_bulk.get_data(as_text=True)
        assert 'project-scope-card' in html_bulk
        assert 'name="site_id"' in html_bulk

        # 4. Payroll Workspace
        res_payroll = client.get("/dashboard/admin/payroll?site_id=50300")
        assert res_payroll.status_code == 200
        html_pay = res_payroll.get_data(as_text=True)
        assert 'project-scope-card' in html_pay
        assert 'payroll-scope-card' in html_pay
        assert 'Lokasi Operasional / Project Scope' in html_pay
        assert 'id="payrollProjectSelect" name="site_id"' in html_pay
        assert 'id="payrollProjectForm"' in html_pay

        # 5. Work Schedule (Matriks Roster)
        res_rosters = client.get("/dashboard/admin/rosters?site_id=50300")
        assert res_rosters.status_code == 200
        html_rosters = res_rosters.get_data(as_text=True)
        assert 'project-scope-card' in html_rosters
        assert 'roster-scope-card' in html_rosters
        assert 'work-rules-project-filter-panel' in html_rosters
        assert 'Lokasi Operasional / Project Scope' in html_rosters
        assert 'id="roster-daily-project-filter" name="site_id"' in html_rosters
        assert 'data-roster-project-filter' in html_rosters
        assert 'data-roster-workspace-filter' in html_rosters
        # Matches Attendance Live Report: no visible "Project" label before dropdown
        assert '<label class="label" for="roster-daily-project-filter">Project</label>' not in html_rosters
        assert '<label class="sr-only" for="roster-daily-project-filter">Project</label>' in html_rosters

        # 6. Work Schedule Add Roster
        res_rosters_add = client.get("/dashboard/admin/rosters/add?site_id=50300")
        assert res_rosters_add.status_code == 200
        html_rosters_add = res_rosters_add.get_data(as_text=True)
        assert 'project-scope-card' in html_rosters_add
        assert 'roster-scope-card' in html_rosters_add
        assert 'id="roster-daily-project-filter" name="site_id"' in html_rosters_add
        assert 'data-roster-project-filter' in html_rosters_add

        # 7. Work Rules (Policies) — Hierarchy: Top Filter -> Standalone Tabs -> Content Panels
        res_rules = client.get("/dashboard/admin/policies?site_id=50300")
        assert res_rules.status_code == 200
        html_rules = res_rules.get_data(as_text=True)
        assert 'project-scope-card' in html_rules
        assert 'work-rules-project-filter-panel' in html_rules
        assert 'Lokasi Operasional / Project Scope' in html_rules
        assert 'id="work-rules-project-filter" name="site_id"' in html_rules
        assert 'data-project-filter' in html_rules
        assert html_rules.index('work-rules-project-filter-panel') < html_rules.index('aria-label="Work Rules Workspace Tabs"') < html_rules.index('work-rules-content-panels')
        # Matches Attendance Live Report: no visible "Project" label before dropdown
        assert '<label class="label" for="work-rules-project-filter">Project</label>' not in html_rules
        assert '<label class="sr-only" for="work-rules-project-filter">Project</label>' in html_rules

        # 7b. Work Rules (Employee Capability tab)
        res_caps = client.get("/dashboard/admin/employee-capabilities?site_id=50300")
        if res_caps.status_code == 200:
            html_caps = res_caps.get_data(as_text=True)
            assert '<label class="label" for="capability-site-id">Project</label>' not in html_caps
            assert '<label class="sr-only" for="capability-site-id">Project</label>' in html_caps

        # 8. Work Time (Timesheet) — Hierarchy: Top Filter -> Standalone Tabs -> Content Panels
        res_time = client.get("/dashboard/admin/timesheets?site_id=50300")
        assert res_time.status_code == 200
        html_time = res_time.get_data(as_text=True)
        assert 'project-scope-card' in html_time
        assert 'work-time-scope-card' in html_time
        assert 'Lokasi Operasional / Project Scope' in html_time
        assert 'id="work-time-project-filter" name="site_id"' in html_time
        assert 'data-work-time-project-filter' in html_time
        assert html_time.index('work-time-scope-card') < html_time.index('aria-label="Work Time Workspace Tabs"') < html_time.index('tso-shell')
        # Matches Attendance Live Report: no visible "Project" label before dropdown
        assert '<label class="label" for="work-time-project-filter">Project</label>' not in html_time
        assert '<label class="sr-only" for="work-time-project-filter">Project</label>' in html_time

        # 9. Communication — Hierarchy: Top Filter -> Standalone Tabs -> Content Panels
        res_comm = client.get("/dashboard/admin/communication?communication_site_id=50300")
        assert res_comm.status_code == 200
        html_comm = res_comm.get_data(as_text=True)
        assert 'project-scope-card' in html_comm
        assert 'comm-project-filter-panel' in html_comm
        assert 'attendance-scope-card' in html_comm
        assert 'Lokasi Operasional / Project Scope' in html_comm
        assert 'id="communication-project-filter"' in html_comm
        assert 'name="site_id"' in html_comm
        assert 'data-communication-project-filter' in html_comm
        assert html_comm.index('comm-project-filter-panel') < html_comm.index('aria-label="Communication Sections"') < html_comm.index('comm-main')
        # Matches Attendance Live Report: no visible "Project" label before dropdown
        assert '<label class="label" for="communication-project-filter">Project</label>' not in html_comm
        assert '<label class="sr-only" for="communication-project-filter">Project</label>' in html_comm


def test_tab_links_carry_selected_site_across_attendance_subpages(tmp_path, monkeypatch):
    """Verify that _live_report_tabs.html propagates site_id across attendance subpages."""
    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "email": actor.email, "role": actor.role}

        res = client.get("/dashboard/admin/attendance?site_id=50300")
        assert res.status_code == 200
        html = res.get_data(as_text=True)
        # Tab links must include site_id=50300
        assert '/dashboard/admin/attendance?site_id=50300' in html
        assert '/dashboard/admin/approvals?site_id=50300' in html


def test_global_project_filter_browser_cross_navigation_retention(tmp_path, monkeypatch):
    """Browser verification: selection on Attendance is preserved when switching to Approvals, Bulk, and Payroll."""
    from threading import Thread
    from werkzeug.serving import make_server

    actor, _employee = _prepare_leave_db(tmp_path, monkeypatch)
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_module_access", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_is_pro", lambda *_args: True)
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda *_args: True)

    conn = presensi._db_connect()
    try:
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) "
            "VALUES (50301, 50100, 50200, 'Project Alpha', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)"
        )
        conn.commit()
    finally:
        conn.close()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright is unavailable")

    edge = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    if not edge.exists():
        pytest.skip("Edge is unavailable")

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as test_client:
        with test_client.session_transaction() as session:
            session["user"] = {"id": actor.id, "email": actor.email, "role": actor.role}
        session_cookie = test_client.get_cookie("session")

    server = make_server("127.0.0.1", 0, flask_app)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=str(edge), headless=True)
            try:
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                context.add_cookies([{"name": "session", "value": session_cookie.value, "url": f"http://127.0.0.1:{server.server_port}"}])
                page = context.new_page()

                # Step 1: Open Attendance Live Report
                page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/admin/attendance")
                page.locator("#attendance-project-filter").select_option("50300")
                page.wait_for_url("**/dashboard/admin/attendance?site_id=50300")
                assert page.locator("#attendance-project-filter").input_value() == "50300"

                # Step 2: Navigate to Manual Approval via Binder Tab
                page.locator("#attendanceTabs").get_by_role("link", name="Manual Approval").click()
                page.wait_for_url("**/dashboard/admin/approvals?site_id=50300")
                assert page.locator("#manual-approval-project-filter").input_value() == "50300"

                # Step 3: Navigate to Bulk Approval route directly (redirects to Manual Approval with site_id retained)
                page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/approvals/attendance-bulk?site_id=50300")
                page.wait_for_url("**/dashboard/admin/approvals?site_id=50300")
                assert page.locator("#manual-approval-project-filter").input_value() == "50300"

                # Step 4: Navigate to Payroll via Sidebar Link
                page.locator(".sidebar").get_by_role("link", name="Payroll").click()
                page.wait_for_url("**/dashboard/admin/payroll?site_id=50300")
                assert page.locator("#payrollProjectSelect").input_value() == "50300"

                # Shared markup must also have shared computed geometry and controls.
                def filter_styles():
                    return page.locator('.project-scope-card').evaluate('''card => {
                        const result = {};
                        const fields = {
                            '.project-scope-header': ['padding', 'gap', 'borderBottomWidth'],
                            '.project-scope-body': ['padding', 'display'],
                            '.project-scope-form': ['display', 'gap', 'flexDirection', 'alignItems'],
                            '.project-scope-select': ['height', 'padding', 'borderRadius', 'borderWidth', 'backgroundColor', 'backgroundImage', 'appearance', 'fontSize'],
                            '.project-scope-badge': ['padding', 'borderRadius', 'backgroundColor', 'fontSize', 'fontWeight'],
                        };
                        for (const [selector, properties] of Object.entries(fields)) {
                            const style = getComputedStyle(card.querySelector(selector));
                            result[selector] = Object.fromEntries(properties.map(key => [key, style[key]]));
                        }
                        result.cardGap = getComputedStyle(card).rowGap;
                        return result;
                    }''')

                for width in (1440, 390):
                    page.set_viewport_size({'width': width, 'height': 900})
                    for theme in ('light', 'dark'):
                        page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/admin/attendance?site_id=50300")
                        page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
                        expected = filter_styles()
                        page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/admin/payroll?site_id=50300")
                        page.evaluate('theme => document.documentElement.dataset.theme = theme', theme)
                        assert filter_styles() == expected, (width, theme, filter_styles(), expected)
                        assert page.locator('.project-scope-header').evaluate('el => getComputedStyle(el).padding') == '11px 18px'
                        assert page.locator('.project-scope-body').evaluate('el => getComputedStyle(el).padding') == '13px 18px'
                        assert page.locator('.project-scope-body').bounding_box()['height'] < 130
                        assert page.locator('.project-scope-card #payrollSetupScopeAlert').count() == 0
                        assert page.locator('#payrollSetupScopeAlert').is_visible()
                        assert page.locator('.project-scope-card').evaluate('el => el.scrollWidth <= el.clientWidth')
                        page.locator('.project-scope-card').screenshot(path=str(tmp_path / f'payroll-filter-{theme}-{width}.png'))
                page.set_viewport_size({'width': 1440, 'height': 900})

                # Step 5: Navigate to Work Schedule (Matriks Roster)
                page.goto(f"http://127.0.0.1:{server.server_port}/dashboard/admin/rosters?site_id=50300")
                assert page.locator("#roster-daily-project-filter").input_value() == "50300"

                # Step 6: Navigate to Add Roster via cockpit nav and verify site_id preservation
                page.locator(".roster-cockpit-nav").get_by_role("link", name="Add Roster").click()
                page.wait_for_url("**/dashboard/admin/rosters/add?site_id=50300*")
                assert page.locator("#roster-daily-project-filter").input_value() == "50300"

                # Step 7: Visual capture
                page.screenshot(path=str(tmp_path / "global-filter-roster-preserved.png"), full_page=True)
            finally:
                browser.close()
    finally:
        server.shutdown()
        thread.join(timeout=5)

