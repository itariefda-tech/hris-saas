import sqlite3
import threading
import re
from pathlib import Path
import pytest
from werkzeug.serving import make_server

import app as presensi
from tests.test_employee_dashboard_v2 import (
    employee_v2_db,
    _seed_employee_v2_data,
    _seed_employee_v2_roster,
    _attach_seed_employee_to_tenant,
    _login_employee,
    _enable_employee_dashboard_v2_for_client,
    _enable_employee_dashboard_v2_security_addons,
)
from tests.test_outsource_enterprise_playwright_smoke import (
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def test_dsbev1_renders_mobile_hris_frame_isolated_from_admin_and_v2(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200

        v1_resp = client.get("/dashboard/pegawai")
        assert v1_resp.status_code == 200
        v1_html = v1_resp.get_data(as_text=True)
        app_js = (Path(__file__).resolve().parents[1] / "static/js/dsbev1_app.js").read_text(encoding="utf-8")
        mobile_css = (Path(__file__).resolve().parents[1] / "static/css/dsbev1_mobile.css").read_text(encoding="utf-8")

        assert "css/dsbev1_theme.css" in v1_html
        assert "css/dsbev1_mobile.css" in v1_html
        assert "js/dsbev1_app.js" in v1_html
        assert "js/dsbev1_comm.js" in v1_html
        assert "js/dsbev1_ess.js" in v1_html

        assert "css/dashboard.css" not in v1_html
        assert "css/employee_mobile.css" not in v1_html
        assert "js/dashboard_employee_mobile.js" not in v1_html
        assert "css/employee_v2" not in v1_html
        assert "js/employee_v2" not in v1_html
        assert 'class="dsb-sidebar"' not in v1_html

        assert 'class="app-shell"' in v1_html
        assert 'data-dsbev1-contract="v1"' in v1_html
        assert 'data-dsbev1-shell="employee-v1"' in v1_html
        assert 'data-dsbev1-region="header"' in v1_html
        assert 'data-dsbev1-region="tabbar"' in v1_html
        assert 'data-dsbev1-pane="home"' in v1_html
        assert 'data-dsbev1-pane="requests"' in v1_html
        assert 'class="app-header"' in v1_html
        assert 'class="app-tabbar"' in v1_html
        assert 'data-dsbev1-nav-item="attendance"' in v1_html
        assert 'data-dsbev1-nav-item="profile"' in v1_html
        assert 'hris-profile-card' in v1_html
        assert 'data-home-panel="schedule"' in v1_html
        assert 'data-home-panel="presence"' in v1_html
        assert 'data-home-panel="info"' in v1_html
        assert 'data-home-panel="report"' in v1_html
        assert 'data-home-panel-card="presence"' in v1_html
        assert 'data-home-panel-card="info"' in v1_html
        assert 'id="homeInfoRegistrationCard"' in v1_html
        assert 'id="homeInfoLogisticsCard"' in v1_html
        assert 'data-home-info-module="registration"' in v1_html
        assert 'data-home-info-module="logistics"' in v1_html
        assert 'id="homeQuickActions"' in v1_html
        assert 'data-presence-scroll-anchor' in v1_html
        assert 'homeQuickActions' in app_js
        assert 'presenceScrollAnchor' in app_js
        assert 'scrollToPresenceAnchor' in app_js
        assert 'const anchorEl = homeQuickActions' not in app_js
        assert 'homeQuickActions.scrollIntoView' in app_js
        assert 'homeQuickActionPanels = new Set(["presence", "info", "report"])' in app_js
        assert '/api/onboarding-logistics/me' in app_js
        assert 'id="badgeStatusMethod"' in v1_html
        assert "#tenantLogo.app-avatar" in mobile_css
        assert "object-fit: contain;" in mobile_css
        assert "background: transparent;" in mobile_css
        assert 'id="presenceViewToggle"' in v1_html
        assert 'id="dsbRequestHistoryCard"' in v1_html
        assert 'data-dsb-history-toggle="overtime"' in v1_html
        assert 'id="regSheet"' in v1_html
        assert 'id="regDetailModal"' in v1_html
        assert 'id="btnOpenRegSheet"' in v1_html
        assert 'id="leaveSheet" hidden' in v1_html
        assert 'id="regSheet" hidden' in v1_html
        assert 'id="modal-employee-shift-swap-legacy" hidden' in v1_html
        assert '<dialog class="dsb-sheet" id="leaveSheet"' not in v1_html
        assert '<dialog class="dsb-sheet" id="regSheet"' not in v1_html
        assert '<dialog class="dsb-sheet" id="modal-employee-shift-swap-legacy"' not in v1_html
        assert 'id="dsbRegularizationHistoryPanel"' in v1_html
        assert 'id="regPendingCount"' in v1_html
        assert 'aria-label="Ringkasan periode ini"' in v1_html
        assert v1_html.index('id="attendanceSummaryTitle"') < v1_html.index('>Izin atau Pengajuan</h1>')
        assert ".report-grid {\n    display: grid;\n    grid-template-columns: repeat(4, minmax(0, 1fr));" in mobile_css

        home_pane = v1_html.split('data-dsbev1-pane="home"', 1)[1].split('data-dsbev1-pane="requests"', 1)[0]
        assert 'id="legacySchedule"' in home_pane
        assert 'id="legacyAttendanceReport"' in home_pane
        assert 'id="daily-report-card"' not in v1_html
        assert 'class="hris-stat-grid"' in v1_html
        assert 'class="hris-quick-grid"' in v1_html
        assert 'data-tab="5"' in v1_html
        assert 'data-pane="5"' in v1_html

        v2_resp = client.get("/dashboard/pegawai-enterprise")
        assert v2_resp.status_code == 200
        v2_html = v2_resp.get_data(as_text=True)
        assert "css/employee_v2.css" in v2_html
        assert "js/employee_v2.js" in v2_html
        assert "dsbev1_" not in v2_html


def test_dsbev1_mobile_patrol_ops_and_guard_tour_surfaces(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        html = client.get("/dashboard/pegawai").get_data(as_text=True)
        assert 'data-dsbev1-pane="guard-tour"' in html
        assert 'data-gt-stage' in html
        assert 'id="gtStageTabSim" role="tab" aria-selected="true" data-gt-stage-tab="simulation"' in html
        assert 'id="gtStageTabMap" role="tab" aria-selected="false" tabindex="-1" data-gt-stage-tab="live-map"' in html
        assert 'data-gt-stage-panel="simulation" role="tabpanel" aria-labelledby="gtStageTabSim">' in html
        assert 'data-gt-stage-panel="live-map" role="tabpanel" aria-labelledby="gtStageTabMap" hidden>' in html
        assert 'id="dsbev1GuardTourSimSvg"' in html
        assert 'data-gt-sim-scenario="normal"' in html
        assert 'data-gt-sim-scenario="night"' in html
        assert 'data-gt-sim-scenario="sos"' in html
        assert 'data-gt-sim-night-toggle' in html
        assert 'data-gt-sim-ticker' in html
        assert 'data-gt-sim-play' in html
        assert 'data-gt-sim-scrubber' in html
        assert 'data-gt-sim-test-scan' in html
        assert 'id="dsbev1GuardTourMap"' in html
        assert 'data-gt-scan' in html
        assert 'data-gt-checkpoints' in html
        assert 'data-gt-setup-requests' in html
        assert 'js/dsbev1_guard_tour.js' in html
        assert 'css/dsbev1_guard_tour.css' in html
        assert "Desain halaman Guard Tour sengaja dikesampingkan pada rangka mobile Dashboard Employee V1 (DSBEV1)" not in html
        assert "Desain halaman Patrol Ops sengaja dikesampingkan pada rangka mobile Dashboard Employee V1 (DSBEV1)" not in html
        assert 'data-dsb-patrol-ops' in html
        assert 'data-dsb-ops-sos-panel' in html
        assert 'data-dsb-ops-real-sos' in html
        assert 'data-dsb-ops-demo-sos' in html
        assert 'data-dsb-ops-sos-stage' in html
        assert 'data-dsb-patrol-form="activity"' in html
        assert 'data-dsb-patrol-form="handover"' in html
        assert 'data-dsb-patrol-form="gate"' in html
        assert 'data-dsb-patrol-form="incident"' in html
        assert 'data-dsb-patrol-form="evidence"' in html
        assert 'css/dsbev1_patrol_ops.css' in html
        assert 'js/dsbev1_patrol_ops.js' in html


def test_dsbev1_patrol_ops_reuses_scoped_event_api(employee_v2_db, monkeypatch):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="DSBEV1 Patrol Ops Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE, presensi.ADDON_PATROL_OPS])
    monkeypatch.setattr(presensi, "_now_ts", lambda: f"{presensi._today_key()} 10:00:00")
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        html = client.get("/dashboard/pegawai").get_data(as_text=True)
        csrf_match = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', html)
        assert csrf_match
        csrf_token = csrf_match.group(1)

        timeline_before = client.get("/api/patrol_ops/timeline")
        assert timeline_before.status_code == 200
        assert timeline_before.get_json()["ok"] is True

        created = client.post(
            "/api/patrol_ops/create",
            data={
                "csrf_token": csrf_token,
                "category": "activity",
                "event_type": "routine_patrol",
                "note": "Area/post: perimeter timur — Pintu, lampu, dan fire exit aman.",
                "device_time": "2026-12-17T08:00:00Z",
                "client_request_id": "dsbev1-test-patrol-ops-1",
            },
            headers={"X-CSRF-Token": csrf_token},
        )
        assert created.status_code == 200, created.get_data(as_text=True)
        assert created.get_json()["data"]["id"]

        timeline_after = client.get("/api/patrol_ops/timeline")
        assert timeline_after.status_code == 200
        rows = timeline_after.get_json()["data"]
        assert any("perimeter timur" in (row.get("note") or "") for row in rows)


def test_dsbev1_patrol_ops_browser_form_persists_and_refreshes_timeline(employee_v2_db, monkeypatch):
    assert sync_playwright is not None, "Browser verification requires Playwright"
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="DSBEV1 Patrol Ops Browser Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE, presensi.ADDON_PATROL_OPS])
    monkeypatch.setattr(presensi, "_now_ts", lambda: f"{presensi._today_key()} 10:00:00")
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(
                base_url=base,
                viewport={"width": 390, "height": 844},
                geolocation={"latitude": -6.2, "longitude": 106.816666},
                permissions=["geolocation"],
            )
            context.set_default_timeout(30000)
            _login_browser_context(context, base, "guard@acme.test")
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.goto(base + "/dashboard/pegawai", wait_until="domcontentloaded")
            page.locator('#floatingNav [data-tab="3"]').click()
            page.locator('[data-dsb-patrol-open="activity"]').click()
            activity_form = page.locator('[data-dsb-patrol-form="activity"]')
            activity_form.wait_for(state="visible")
            activity_form.locator('input[name="patrol_area"]').fill("Perimeter Timur")
            activity_form.locator('textarea[name="note"]').fill("Pintu, lampu, dan fire exit aman.")
            activity_form.locator('button[type="submit"]').click()
            page.wait_for_function(
                "() => document.querySelector('[data-dsb-patrol-timeline]')?.textContent.includes('Perimeter Timur')"
            )
            assert page.locator('[data-dsb-patrol-kpi="total"]').inner_text() == "1"
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.mark.parametrize("width,height", [(360, 780), (390, 844), (1366, 900)])
def test_dsbev1_mobile_hris_shell_browser_layout_and_flows(employee_v2_db, width, height):
    assert sync_playwright is not None, "Browser verification requires Playwright"
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="DSBEV1 Mobile HRIS Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(
                base_url=base,
                viewport={"width": width, "height": height},
                geolocation={"latitude": -6.2, "longitude": 106.816666},
                permissions=["geolocation"],
            )
            context.set_default_timeout(30000)
            _login_browser_context(context, base, "guard@acme.test")
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(base + "/dashboard/pegawai", wait_until="domcontentloaded")
            page.wait_for_function(
                "() => document.getElementById('presenceStatusTitle')?.textContent !== 'Memeriksa kesiapan presensi...'"
            )
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            # Mobile app frame constraints: compact single-row header, docked bottom tabbar, 480px shell cap
            shell_box = page.locator(".app-shell").bounding_box()
            header_box = page.locator(".app-header").bounding_box()
            tabbar_box = page.locator("#floatingNav").bounding_box()
            assert shell_box and shell_box["width"] <= 480.5
            assert header_box and header_box["height"] <= 80
            assert tabbar_box and tabbar_box["y"] >= height - 85 and tabbar_box["width"] <= 480.5

            # Theme toggle works cleanly
            initial_theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
            page.locator("[data-theme-toggle]").click()
            next_theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
            assert next_theme in {"dark", "light"} and next_theme != initial_theme

            # Verify Laporan inline card & 1-row date range do not overflow or overlap
            page.locator('[data-home-panel="report"]').click()
            report_card = page.locator('[data-home-panel-card="report"]')
            report_card.wait_for(state="visible")
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
            report_bounds = report_card.evaluate("""card => {
              const cr = card.getBoundingClientRect();
              const sel = card.querySelector('select[name="period"]').getBoundingClientRect();
              const start = card.querySelector('input[name="start"]').getBoundingClientRect();
              const end = card.querySelector('input[name="end"]').getBoundingClientRect();
              return {
                cardLeft: cr.left, cardRight: cr.right,
                selLeft: sel.left, selRight: sel.right,
                startLeft: start.left, startRight: start.right, startTop: start.top,
                endLeft: end.left, endRight: end.right, endTop: end.top,
              };
            }""")
            assert report_bounds["selLeft"] >= report_bounds["cardLeft"] - 1
            assert report_bounds["selRight"] <= report_bounds["cardRight"] + 1
            assert report_bounds["startLeft"] >= report_bounds["cardLeft"] - 1
            assert report_bounds["endRight"] <= report_bounds["cardRight"] + 1
            assert report_bounds["startRight"] <= report_bounds["endLeft"] + 1
            assert abs(report_bounds["startTop"] - report_bounds["endTop"]) <= 2

            # Presensi uses a dedicated anchor immediately before the 4-button section.
            page.locator('[data-home-panel="presence"]').click()
            page.wait_for_timeout(1200)
            presence_scroll_metrics = page.evaluate("""() => {
              const anchor = document.querySelector('[data-presence-scroll-anchor]');
              const quick = document.getElementById('homeQuickActions');
              if (!anchor || !quick) return null;
              const ar = anchor.getBoundingClientRect();
              const qr = quick.getBoundingClientRect();
              return { anchorTop: ar.top, quickTop: qr.top, scrollY: window.scrollY };
            }""")
            assert presence_scroll_metrics and 0 <= presence_scroll_metrics["quickTop"] < 120, presence_scroll_metrics

            # Informasi uses one shared card surface with a left/right toggle
            page.locator('[data-home-panel="info"]').click()
            page.locator("#homeInfoRegistrationCard").wait_for(state="visible")
            assert page.locator("#homeInfoLogisticsCard").is_hidden()
            page.locator('[data-home-info-module="logistics"]').click()
            page.locator("#homeInfoLogisticsCard").wait_for(state="visible")
            assert page.locator("#homeInfoRegistrationCard").is_hidden()

            # Switch to Requests/Izin tab (pane 1) and submit regularization via modal
            page.locator('#floatingNav [data-tab="1"]').click()
            page.locator("#dsbRequestHistoryCard").wait_for(state="visible")
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            page.locator('[data-dsb-request-toggle="overtime"]').click()
            page.locator("#overtimeSheet").wait_for(state="visible")
            assert page.locator("#regSheet").is_hidden()

            page.locator("#btnOpenRegSheet").click()
            page.locator("#regSheet").wait_for(state="visible")
            page.locator("#dsbRegType").select_option("missing_checkout")
            page.locator("#dsbRegDate").fill("2026-09-14")
            page.locator("#dsbRegTime").fill("17:30")
            page.locator("#dsbRegReason").fill("Lupa check-out mobile UAT")
            page.locator("#btnRegSubmit").click()
            page.locator('[data-dsb-history-toggle="regularization"]').click()
            page.locator("#dsbRegList .story-item").first.wait_for(state="visible")
            page.locator("#dsbRegList .story-item").first.click()
            page.locator("#regDetailModal").wait_for(state="visible")
            assert "Lupa check-out mobile UAT" in page.locator("#regDetailReason").inner_text()
            page.locator("#regDetailClose").click()

            # Toggle shared history to Tukar Jaga on pane 1
            page.locator('[data-dsb-history-toggle="shift"]').click()
            page.locator("#dsbShiftSwapList").wait_for(state="visible")

            # Switch to Profile tab (pane 5) -> resets collapsibles and home panel to Jadwal
            page.locator('#floatingNav [data-tab="5"]').click()
            page.locator("#dsbSelfieGalleryCard").wait_for(state="visible")
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")
            assert page.locator('[data-dsbev1-pane="requests"]').evaluate("el => !el.classList.contains('is-active')")
            assert page.locator('[data-home-panel="schedule"]').evaluate("el => el.classList.contains('is-selected')")

            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    with sqlite3.connect(employee_v2_db) as conn:
        row = conn.execute(
            "SELECT work_date, reason, status FROM attendance_correction_requests ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert row is not None
        assert row[0] == "2026-09-14"
        assert row[1] == "Lupa check-out mobile UAT"
        assert row[2] == "PENDING"


def test_dsbev1_footer_navigation_polish_accessibility_and_external_theme_resilience(employee_v2_db):
    assert sync_playwright is not None, "Browser verification requires Playwright"
    _seed_employee_v2_data(employee_v2_db)
    tenant_id = _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="DSBEV1 Footer Navigation Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    all_addons = [
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL_OPS,
        presensi.ADDON_PATROL,
        presensi.ADDON_COMMUNICATION_CHAT,
        presensi.ADDON_COMMUNICATION_ANNOUNCEMENT,
        presensi.ADDON_COMMUNICATION_INCIDENT,
    ]
    presensi._set_global_addons(all_addons)
    presensi._set_owner_console_addons(all_addons, tenant_id)
    presensi._set_communication_client_config(
        1, enabled=True, tier="enterprise", message_limit_per_day=50, attachment_limit_mb=5
    )
    presensi._set_communication_site_config(
        1, enabled=True, message_limit_per_day=50, attachment_limit_mb=5
    )
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(
                base_url=base,
                viewport={"width": 320, "height": 640},
                geolocation={"latitude": -6.2, "longitude": 106.816666},
                permissions=["geolocation"],
            )
            context.set_default_timeout(30000)
            _login_browser_context(context, base, "guard@acme.test")
            page = context.new_page()
            page.route("**/api/app/settings-revision", lambda route: route.abort())
            page_errors = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(base + "/dashboard/pegawai", wait_until="domcontentloaded")
            page.wait_for_function(
                "() => document.getElementById('presenceStatusTitle')?.textContent !== 'Memeriksa kesiapan presensi...'"
            )
            page.wait_for_function(
                "() => !document.querySelector('#leaveStory .muted')?.textContent?.includes('Memuat')"
            )
            page.wait_for_function(
                "() => !document.querySelector('#employeeChatRoomList .muted')?.textContent?.includes('Memuat')"
            )

            # All 6 tabs fit cleanly at 320px width with WCAG target sizing and no label truncation
            for lang in ("id", "en"):
                page.evaluate(f"window.setLang('{lang}')")
                page.wait_for_function(f"() => document.documentElement.getAttribute('lang') === '{lang}'")
                metrics = page.evaluate("""() => {
                    const buttons = Array.from(document.querySelectorAll('#floatingNav .nav-btn[data-tab]:not([hidden])'));
                    return buttons.map(btn => {
                        const rect = btn.getBoundingClientRect();
                        const label = btn.querySelector('.nav-label');
                        return {
                            tab: btn.dataset.tab,
                            width: rect.width,
                            height: rect.height,
                            labelOverflow: label ? (label.scrollWidth - label.clientWidth) : 0,
                            ariaLabel: (btn.getAttribute('aria-label') || '').toLowerCase(),
                            labelText: (label?.textContent || '').trim().toLowerCase(),
                        };
                    });
                }""")
                assert len(metrics) == 6
                for item in metrics:
                    assert item["width"] >= 44, item
                    assert item["height"] >= 44, item
                    assert item["labelOverflow"] <= 0.5, item
                    assert item["labelText"] in item["ariaLabel"], item

            # Clean DSBEV1 tabs (0, 1, 5) have zero horizontal overflow down to 320px width
            for tab_id in ("1", "5", "0"):
                page.locator(f'#floatingNav [data-tab="{tab_id}"]').click()
                assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            # Badge updates cleanly without overflow & icons are 2x enlarged (38px) inside circular liquid orb
            icon_metrics = page.locator('#floatingNav [data-tab="0"] .nav-icon svg').evaluate(
                "el => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return { cssW: cs.width, cssH: cs.height, w: r.width, h: r.height }; }"
            )
            assert icon_metrics["cssW"] == "38px" and icon_metrics["cssH"] == "38px", icon_metrics
            assert 38 <= icon_metrics["w"] <= 41 and 38 <= icon_metrics["h"] <= 41, icon_metrics
            orb_loc = page.locator("#floatingNav [data-dsbev1-nav-orb]")
            assert orb_loc.get_attribute("data-ready") == "true"
            page.wait_for_function(
                "() => { const r = document.querySelector('[data-dsbev1-nav-orb]').getBoundingClientRect(); return Math.abs(r.width - r.height) <= 1.0 && r.width >= 44; }"
            )
            page.wait_for_function(
                "() => !document.querySelector('[data-dsbev1-nav-orb]')?.getAnimations().some(animation => animation.playState === 'running')"
            )
            orb_styles_0 = orb_loc.evaluate(
                "el => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return { w: r.width, h: r.height, br: cs.borderRadius, op: cs.opacity }; }"
            )
            assert abs(orb_styles_0["w"] - orb_styles_0["h"]) <= 1.0, orb_styles_0
            assert orb_styles_0["br"] == "50%" and orb_styles_0["op"] == "1", orb_styles_0
            btn0_before_content = page.locator('#floatingNav [data-tab="0"]').evaluate(
                "el => ({ bg: getComputedStyle(el).backgroundColor, before: getComputedStyle(el, '::before').content })"
            )
            assert btn0_before_content["bg"] == "rgba(0, 0, 0, 0)"
            assert btn0_before_content["before"] == "none"

            orb_x0 = orb_loc.bounding_box()["x"]
            page.locator('#floatingNav [data-tab="1"]').click()
            page.wait_for_function(
                f"() => {{ const r = document.querySelector('[data-dsbev1-nav-orb]').getBoundingClientRect(); return r.x - ({orb_x0}) > 20 && Math.abs(r.width - r.height) <= 1.0; }}"
            )
            orb_x1 = orb_loc.bounding_box()["x"]
            assert orb_x1 > orb_x0
            page.locator('#floatingNav [data-tab="0"]').click()
            page.wait_for_function(
                f"() => {{ const r = document.querySelector('[data-dsbev1-nav-orb]').getBoundingClientRect(); return Math.abs(r.x - ({orb_x0})) <= 2 && Math.abs(r.width - r.height) <= 1.0; }}"
            )

            page.evaluate("window.DSBEV1Core.setTabBadge('leave', 3); window.DSBEV1Core.setTabBadge('comm', 120);")
            assert page.locator('#floatingNav [data-tab-badge="leave"]').is_visible()
            assert page.locator('#floatingNav [data-tab-badge="leave"]').inner_text() == "3"
            assert page.locator('#floatingNav [data-tab-badge="comm"]').is_visible()
            assert page.locator('#floatingNav [data-tab-badge="comm"]').inner_text() == "99+"

            # Revoke security addons while on another view, verify [hidden] stays enforced even under external theme overrides
            page.add_style_tag(content="""
                button { border: 2px solid #dc2626; margin: 6px; padding: 14px; }
                .nav-btn { display: flex; }
                :root {
                    --app-tabbar-bottom-gap: 8px;
                    --app-tabbar-inline-gap: 10px;
                    --app-tabbar-radius: 18px;
                    --app-tabbar-item-active-color: #7c3aed;
                    --app-tabbar-orb-bg: linear-gradient(135deg, #7c3aed, #a855f7);
                }
            """)
            presensi._set_global_addons([])
            presensi._set_owner_console_addons([], tenant_id)
            presensi._set_communication_site_config(
                1, enabled=False, message_limit_per_day=50, attachment_limit_mb=5
            )
            page.evaluate('window.dispatchEvent(new Event("online"))')
            page.wait_for_function(
                "() => window.__employeeLegacyCapabilities?.guard_tour === false"
                " && window.__employeeLegacyCapabilities?.chat === false"
            )

            assert page.locator('#floatingNav [data-tab="2"]').is_hidden()
            assert page.locator('#floatingNav [data-tab="3"]').is_hidden()
            assert page.locator('#floatingNav [data-tab="4"]').is_hidden()

            # Floating-dock external skin tokens keep #floatingNav centered, compact, and immune to external button resets
            nav_box = page.locator("#floatingNav").bounding_box()
            assert nav_box is not None
            assert nav_box["x"] >= 9.5 and nav_box["width"] <= 301
            assert nav_box["y"] >= 640 - 85
            assert page.evaluate("el => el.scrollWidth <= el.clientWidth", page.locator("#floatingNav").element_handle())

            # Clicking tab 1 syncs aria-current, data-dsbev1-active-tab, active token color, and clean button box
            page.locator('#floatingNav [data-tab="1"]').click()
            assert page.locator('#floatingNav [data-tab="1"]').get_attribute("aria-current") == "page"
            assert page.locator('#floatingNav').get_attribute("data-dsbev1-active-tab") == "1"
            page.wait_for_function(
                "() => getComputedStyle(document.querySelector('#floatingNav [data-tab=\"1\"]')).color === 'rgb(124, 58, 237)'"
            )
            page.wait_for_function(
                "() => { const r = document.querySelector('[data-dsbev1-nav-orb]').getBoundingClientRect(); return Math.abs(r.width - r.height) <= 1.0; }"
            )
            orb_after = page.locator("#floatingNav [data-dsbev1-nav-orb]").evaluate(
                "el => { const r = el.getBoundingClientRect(); return { w: r.width, h: r.height, bg: getComputedStyle(el).backgroundImage }; }"
            )
            assert abs(orb_after["w"] - orb_after["h"]) <= 1.0, orb_after
            assert "124, 58, 237" in orb_after["bg"], orb_after
            tab1_styles = page.locator('#floatingNav [data-tab="1"]').evaluate(
                "el => { const s = getComputedStyle(el); return { marginTop: s.marginTop, borderTopWidth: s.borderTopWidth }; }"
            )
            assert tab1_styles["marginTop"] == "0px" and tab1_styles["borderTopWidth"] == "0px"
            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_dsbev1_profile_photo_upload_and_reload_render(employee_v2_db):
    import io
    import re

    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        assert _login_employee(client).status_code == 200
        page_resp = client.get("/dashboard/pegawai")
        assert page_resp.status_code == 200
        page_html = page_resp.get_data(as_text=True)
        csrf_match = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', page_html)
        assert csrf_match
        csrf_token = csrf_match.group(1)

        # Tiny valid JPEG-like bytes for _validate_upload (only checks mimetype + filename + size)
        upload_resp = client.post(
            "/api/user/profile_photo",
            data={
                "csrf_token": csrf_token,
                "avatar": (io.BytesIO(b"\xff\xd8\xff\xe0" + b"\x00" * 64), "profile.jpg", "image/jpeg"),
            },
            content_type="multipart/form-data",
        )
        assert upload_resp.status_code == 200, upload_resp.get_data(as_text=True)
        payload = upload_resp.get_json()
        assert payload["ok"] is True
        assert "/uploads/profiles/" in payload["path"]

        reload_resp = client.get("/dashboard/pegawai")
        assert reload_resp.status_code == 200
        reload_html = reload_resp.get_data(as_text=True)
        assert "/uploads/profiles/" in reload_html
        assert "/static/uploads/profiles/" not in reload_html


def test_dsbev1_leave_capability_sync_and_admin_pending_flow(employee_v2_db):
    import re
    from datetime import date, timedelta

    _seed_employee_v2_data(employee_v2_db)
    tenant_id = _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="DSBEV1 Leave Capability Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    app = presensi.create_app()
    app.config.update(TESTING=True)

    with app.test_client() as emp_client:
        assert _login_employee(emp_client).status_code == 200
        page_resp = emp_client.get("/dashboard/pegawai")
        assert page_resp.status_code == 200
        html = page_resp.get_data(as_text=True)

        assert 'class="leave-quick-actions"' not in html
        assert 'class="dsbev1-info-module-toggle dsbev1-request-toggle"' in html
        assert 'data-dsb-request-toggle="leave"' in html
        assert 'data-dsb-request-toggle="shift"' in html
        assert 'data-dsb-request-toggle="regularization"' in html
        assert 'data-dsb-request-toggle="overtime"' in html
        request_toggle_order = [
            html.index('data-dsb-request-toggle="leave"'),
            html.index('data-dsb-request-toggle="overtime"'),
            html.index('data-dsb-request-toggle="regularization"'),
            html.index('data-dsb-request-toggle="shift"'),
        ]
        assert request_toggle_order == sorted(request_toggle_order)
        history_toggle_order = [
            html.index('data-dsb-history-toggle="leave"'),
            html.index('data-dsb-history-toggle="overtime"'),
            html.index('data-dsb-history-toggle="regularization"'),
            html.index('data-dsb-history-toggle="shift"'),
        ]
        assert history_toggle_order == sorted(history_toggle_order)
        assert 'id="overtimeSheet" hidden' in html
        assert 'id="btnOpenLeaveSheet"' in html
        assert 'data-dsb-open-shift-swap' in html
        assert 'id="btnBulkAttendanceLink"' in html
        assert 'id="leaveType"' in html
        assert 'id="dsbRegType"' in html
        assert 'id="leaveTypeToggles"' not in html
        assert 'id="regTypeToggles"' not in html

        cap_resp = emp_client.get("/api/employee/capabilities")
        assert cap_resp.status_code == 200
        cap_data = cap_resp.get_json()["data"]
        assert "leave.request" in cap_data["capabilities"]
        assert "attendance.bulk_regularization" in cap_data["capabilities"]

        state_resp = emp_client.get("/api/employee/legacy-state")
        assert state_resp.status_code == 200
        state_data = state_resp.get_json()["data"]
        assert state_data["capabilities"]["leave"] is bool(cap_data["capabilities"]["leave.request"]["enabled"])
        assert isinstance(state_data["leave_types"], list)

        csrf_match = re.search(r'<meta\s+name="csrf-token"\s+content="([^"]+)"', html)
        assert csrf_match
        csrf_token = csrf_match.group(1)

        target_day = (date.today() + timedelta(days=3)).isoformat()
        leave_resp = emp_client.post(
            "/api/leave/request",
            data={
                "csrf_token": csrf_token,
                "type": "izin",
                "permission_type": "annual",
                "request_action": "submit",
                "date_from": target_day,
                "date_to": target_day,
                "reason": "Keperluan keluarga terverifikasi",
            },
        )
        assert leave_resp.status_code == 200, leave_resp.get_data(as_text=True)
        created = leave_resp.get_json()["data"]
        assert created["status"] == "pending"

    with sqlite3.connect(employee_v2_db) as conn:
        pw_hash = conn.execute("SELECT password_hash FROM users WHERE id = 10").fetchone()[0]
        conn.execute(
            """
            INSERT INTO users (name, email, password_hash, role, is_active, tenant_id, created_at, updated_at)
            VALUES ('Super Admin Test', 'superadmin@acme.test', ?, 'hr_superadmin', 1, ?, '2026-01-01', '2026-01-01')
            """,
            (pw_hash, tenant_id),
        )
        conn.commit()

    with app.test_client() as admin_client:
        login_admin = admin_client.post(
            "/api/auth/login",
            json={"identifier": "superadmin@acme.test", "password": "secret123", "login_type": "email"},
        )
        assert login_admin.status_code == 200
        pending_resp = admin_client.get("/api/leave/pending")
        assert pending_resp.status_code == 200
        pending_rows = pending_resp.get_json()["data"]
        assert any(
            int(row["id"]) == int(created["id"]) and row["employee_email"] == "guard@acme.test"
            for row in pending_rows
        )


def test_dsbev1_guard_tour_simulation_default_open_and_live_map_secondary_tab(employee_v2_db):
    assert sync_playwright is not None, "Browser verification requires Playwright"
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(base_url=base, viewport={"width": 390, "height": 844})
            context.set_default_timeout(30000)
            _login_browser_context(context, base, "guard@acme.test")
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(base + "/dashboard/pegawai", wait_until="domcontentloaded")
            page.locator('#floatingNav [data-dsbev1-nav-item="guard-tour"]').click()
            page.locator('[data-dsbev1-pane="guard-tour"]').wait_for(state="visible")

            # 1-stage tabs: Simulasi Patroli default open, Map Asli secondary tab hidden
            assert page.locator("#gtStageTabSim").get_attribute("aria-selected") == "true"
            assert page.locator("#gtStageTabMap").get_attribute("aria-selected") == "false"
            assert page.locator('[data-gt-stage-panel="simulation"]').is_visible()
            assert page.locator('[data-gt-stage-panel="live-map"]').is_hidden()
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            # Drone zoom mode default active (1.85x Nadir tracking walking guard) + walking sprites
            assert page.locator('[data-sim-guards-layer] [aria-label*="Petugas berjalan"]').count() >= 1
            assert page.locator("[data-sim-trail-layer] circle").count() == 7
            zoomed_vb = page.locator("#dsbev1GuardTourSimSvg").get_attribute("viewBox") or ""
            zoomed_parts = [float(x) for x in zoomed_vb.split()]
            assert len(zoomed_parts) == 4 and zoomed_parts[2] < 500, zoomed_vb
            assert page.locator("[data-gt-sim-scale-label]").text_content() == "14 m"

            # Layer toggles work (Drone toggles zoom between 1.85x follow & 1.0x overview)
            drone_chip = page.locator('[data-gt-sim-layer="drone"]')
            assert drone_chip.get_attribute("aria-pressed") == "true"
            drone_chip.click()
            assert drone_chip.get_attribute("aria-pressed") == "false"
            assert page.locator("#dsbev1GuardTourSimSvg").get_attribute("viewBox") == "0.00 0.00 800.00 502.00"
            assert page.locator("[data-gt-sim-scale-label]").text_content() == "25 m"

            sat_chip = page.locator('[data-gt-sim-layer="satelit"]')
            assert sat_chip.get_attribute("aria-pressed") == "true"
            sat_chip.click()
            assert sat_chip.get_attribute("aria-pressed") == "false"
            assert page.locator("#dsbev1GuardTourSimViewport").get_attribute("data-sim-satelit") == "0"
            sat_chip.click()
            assert sat_chip.get_attribute("aria-pressed") == "true"

            # Scenario presets (Normal / Patroli Malam / Emergency SOS) & Night Mode toggle
            night_btn = page.locator("[data-gt-sim-night-toggle]")
            assert night_btn.get_attribute("aria-pressed") == "false"
            page.locator('[data-gt-sim-scenario="night"]').click()
            assert page.locator("#dsbev1GuardTourSimViewport").get_attribute("data-sim-night") == "1"
            assert night_btn.get_attribute("aria-pressed") == "true"
            assert page.locator("[data-gt-sim-tele-status]").text_content() == "NIGHT PATROL"

            page.locator('[data-gt-sim-scenario="sos"]').click()
            assert page.locator("#dsbev1GuardTourSimViewport").get_attribute("data-sim-scenario") == "sos"
            assert page.locator('[data-gt-sim-scenario="sos"]').evaluate("el => getComputedStyle(el).color") == "rgb(255, 255, 255)"
            assert page.locator("[data-sim-sos-layer] circle").count() >= 2
            assert "SOS AKTIF" in (page.locator("[data-gt-sim-banner-text]").text_content() or "")

            night_btn.click()
            assert night_btn.get_attribute("aria-pressed") == "false"
            assert page.locator("#dsbev1GuardTourSimViewport").get_attribute("data-sim-night") == "0"

            page.locator('[data-gt-sim-scenario="normal"]').click()
            assert page.locator("#dsbev1GuardTourSimViewport").get_attribute("data-sim-scenario") == "normal"
            assert page.locator("[data-sim-sos-layer] circle").count() == 0

            # Playback controls & scrubber
            speed_btn = page.locator("[data-gt-sim-speed]")
            assert speed_btn.text_content() == "1×"
            speed_btn.click()
            assert speed_btn.text_content() == "1.5×"

            play_btn = page.locator("[data-gt-sim-play]")
            play_btn.click()
            assert play_btn.get_attribute("aria-label") == "Putar simulasi"

            page.locator("[data-gt-sim-scrubber]").evaluate(
                "el => { el.value = '50'; el.dispatchEvent(new Event('input', { bubbles: true })); }"
            )
            assert page.locator("[data-gt-sim-pct]").text_content() == "50%"

            # Selecting checkpoint node updates mobile inspector & simulator scan test button
            first_node = page.locator("[data-sim-nodes-layer] .dsbev1-gt-sim-node").first
            first_node.click()
            cp_name_selected = page.locator("[data-gt-sim-cp-name]").text_content()
            assert cp_name_selected and len(cp_name_selected.strip()) > 0
            page.locator("[data-gt-sim-test-scan]").click()
            feedback = page.locator("[data-gt-sim-feedback]").text_content() or ""
            assert "Simulasi scan" in feedback

            # Switch to secondary Map Asli tab -> simulation hidden, live map visible & sized
            page.locator("#gtStageTabMap").click()
            assert page.locator("#gtStageTabMap").get_attribute("aria-selected") == "true"
            assert page.locator("#gtStageTabSim").get_attribute("aria-selected") == "false"
            assert page.locator('[data-gt-stage-panel="simulation"]').is_hidden()
            assert page.locator('[data-gt-stage-panel="live-map"]').is_visible()
            map_box = page.locator("#dsbev1GuardTourMap").bounding_box()
            assert map_box and map_box["height"] >= 220 and map_box["width"] > 280
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_dsbev1_patrol_ops_emergency_sos_demo_and_real_form_wiring(employee_v2_db):
    assert sync_playwright is not None, "Browser verification requires Playwright"
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    app = presensi.create_app()
    app.config.update(TESTING=True)
    port = _free_port()
    server = make_server("127.0.0.1", port, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as p:
            browser = _launch_chromium(p)
            context = browser.new_context(base_url=base, viewport={"width": 390, "height": 844})
            context.set_default_timeout(30000)
            _login_browser_context(context, base, "guard@acme.test")
            page = context.new_page()
            page_errors = []
            page.on("pageerror", lambda err: page_errors.append(str(err)))

            page.goto(base + "/dashboard/pegawai", wait_until="domcontentloaded")
            page.locator('#floatingNav [data-tab="3"]').click()
            page.locator('[data-dsbev1-pane="patrol-ops"]').wait_for(state="visible")
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            demo_stage = page.locator("[data-dsb-ops-sos-stage]")
            assert demo_stage.is_hidden()
            page.locator("[data-dsb-ops-demo-sos]").click()
            demo_stage.wait_for(state="visible")
            assert page.locator('[data-sos-step="1"]').evaluate("el => el.classList.contains('is-active')")
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth")

            # Jump from Patroli Ops SOS demo straight to Guard Tour Drone SOS scenario
            jump_btn = page.locator("[data-dsb-ops-open-gt-sos]")
            if jump_btn.is_visible():
                jump_btn.click()
                page.locator('[data-dsbev1-pane="guard-tour"]').wait_for(state="visible")
                page.wait_for_function(
                    "() => document.querySelector('#dsbev1GuardTourSimViewport')?.getAttribute('data-sim-scenario') === 'sos'"
                )
                page.locator('#floatingNav [data-tab="3"]').click()
                page.locator('[data-dsbev1-pane="patrol-ops"]').wait_for(state="visible")

            page.locator("[data-dsb-ops-demo-reset]").click()
            assert demo_stage.is_hidden()

            # Real SOS button selects incident emergency form with critical flags
            page.locator("[data-dsb-ops-real-sos]").click()
            incident_form = page.locator('[data-dsb-patrol-form="incident"]')
            assert incident_form.is_visible()
            assert incident_form.locator('select[name="event_type"]').input_value() == "emergency"
            assert incident_form.locator('select[name="severity"]').input_value() == "critical"
            assert incident_form.locator('input[name="is_emergency"]').is_checked()

            assert page_errors == []
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
