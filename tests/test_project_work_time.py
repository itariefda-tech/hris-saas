"""Project aliases must use canonical Work Time lifecycle with exact Site scope."""
import re
import pytest

import app as presensi
from tests.test_project_workspace import project_workspace_db, _login
from tests.test_project_workspace_priority_fixes import _clone
from tests.test_overtime_engine_ds4 import _prepare_ds4


@pytest.fixture
def project_client(project_workspace_db, monkeypatch):
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda *_a, **_k: True)
    conn = presensi._db_connect()
    _clone(conn, "sites", 901, id=904, name="Sibling Project")
    _clone(conn, "employees", 901, id=904, nik="PWT-904", employee_number="PWT-904",
           email="sibling@example.test", no_hp="08000904", name="Sibling Employee", full_name="Sibling Employee")
    _clone(conn, "assignments", 901, id=904, employee_id=904, site_id=904)
    _clone(conn, "timesheets", 901, id=904, employee_id=904, site_id=904,
           timesheet_key="sibling-timesheet", source_calculation_ids_json="[]")
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session["csrf_token"] = "project-work-time-csrf"
        yield client


def post(client, suffix, data=None, *, site=901):
    return client.post(f"/api/projects/{site}/{suffix}", json=data or {},
                       headers={"X-CSRF-Token": "project-work-time-csrf"})


def test_all_project_tabs_and_employee_period_scope(project_client):
    client = project_client
    for mode in ("timesheet", "overtime", "exceptions", "reconciliation"):
        page = client.get(f"/dashboard/admin/projects/901/work-time/{mode}?period=2026-09")
        assert page.status_code == 200
        assert "no-store" in page.headers["Cache-Control"]
        html = page.get_data(as_text=True)
        assert f'data-workspace-mode="{mode}"' in html
        assert 'name="client_id"' not in html
        assert 'name="site_id"' not in html
        assert "sibling@example.test" not in html
        assert 'data-project-api-prefix="/api/projects/901"' in html
    response = client.get("/api/projects/901/work-time/employees?period=2026-09")
    assert [row["id"] for row in response.json["data"]] == [901]
    assert client.get("/api/projects/901/work-time/employees?period_start=bad").status_code == 400
    assert client.get("/api/projects/901/work-time/employees?period=2025-09").json["data"] == []
    conn = presensi._db_connect()
    conn.execute("UPDATE assignments SET status='ENDED', end_date='2026-08-31' WHERE id=901")
    conn.commit()
    conn.close()
    assert client.get("/api/projects/901/work-time/employees?period=2026-08").json["data"][0]["id"] == 901
    assert client.get("/api/projects/901/work-time/employees?period=2026-09").json["data"] == []


def test_lists_exports_and_cross_site_idor(project_client):
    client = project_client
    assert [row["id"] for row in client.get("/api/projects/901/timesheets?limit=1").json["data"]] == [901]
    assert {row["id"] for row in client.get("/api/timesheets").json["data"]} == {901, 904}
    for suffix in ("timesheets/904", "timesheets/904/export.csv", "overtime/periods/904", "overtime/requests?timesheet_id=904"):
        assert client.get(f"/api/projects/901/{suffix}").status_code == 404
    for suffix in ("timesheets/904/submit", "timesheets/904/approve", "timesheets/904/reject",
                   "timesheets/904/reopen", "overtime/periods/904/lock", "overtime/periods/904/reopen"):
        assert post(client, suffix).status_code == 404
    assert post(client, "overtime/requests", {"timesheet_id": 904}).status_code == 404
    assert post(client, "timesheets/generate", {"employee_id": 904, "period_start": "2026-09-01", "period_end": "2026-09-30"}).status_code == 404
    assert client.get("/api/projects/902/timesheets").status_code == 404
    assert client.get("/api/projects/901/timesheets/901").status_code == 200
    assert client.get("/api/projects/901/timesheets/901/export.csv").status_code == 200
    assert client.get("/api/projects/901/timesheets/999999999999999999999999").status_code == 400
    for key in ("client_id", "site_id", "project_site_id", "tenant_id"):
        for value in ("", "904", "901&" + key + "=904"):
            assert client.get(f"/api/projects/901/timesheets?{key}={value}").status_code == 403
        assert post(client, "overtime/policies", {key: None}).status_code == 403
    assert client.post("/api/projects/901/timesheets/901/submit", json={}).status_code == 403
    params = "period_start=2026-09-01&period_end=2026-09-30"
    for suffix in ("work-time/exceptions", "work-time/reconciliation", "work-time/reconciliation/export.csv"):
        response = client.get(f"/api/projects/901/{suffix}?{params}")
        assert response.status_code == 200
        assert "sibling@example.test" not in response.get_data(as_text=True)
    conn = presensi._db_connect()
    conn.execute("""INSERT INTO payroll(employee_id, employee_email, site_id, period,
                 period_start, period_end, total_gaji, created_at)
                 VALUES(901, 'project.employee@example.test', 904, '2026-09',
                        '2026-09-01', '2026-09-30', 123, CURRENT_TIMESTAMP)""")
    conn.commit()
    conn.close()
    result = client.get(f"/api/projects/901/work-time/reconciliation?{params}")
    assert result.json["data"]["items"][0]["payroll"]["id"] is None
    assert result.json["data"]["items"][0]["authority_state"] == "BLOCKED"
    assert result.json["data"]["items"][0]["project_scope_blocker"] == "PAYROLL_OUTSIDE_PROJECT_SCOPE"


def test_mixed_snapshot_excluded_from_lists_details_and_writes(project_client):
    client = project_client
    conn = presensi._db_connect()
    _clone(conn, "attendance_calculations", 901, id=904, site_id=904, calculation_key="foreign-calculation")
    conn.execute("UPDATE timesheets SET source_calculation_ids_json='[901,904]' WHERE id=901")
    conn.commit()
    conn.close()
    assert client.get("/api/projects/901/timesheets").json["data"] == []
    for suffix in ("timesheets/901", "timesheets/901/export.csv", "overtime/periods/901"):
        assert client.get(f"/api/projects/901/{suffix}").status_code == 409
    assert post(client, "timesheets/901/reopen").status_code == 409
    result = client.get("/api/projects/901/work-time/reconciliation?period_start=2026-09-01&period_end=2026-09-30")
    assert result.status_code == 200
    assert result.json["data"]["items"] == []
    # Global owner remains available; no second employee-period snapshot is created.
    assert client.get("/api/timesheets/901").status_code == 200
    response = post(client, "timesheets/generate", {"employee_id": 901, "period_start": "2026-09-01", "period_end": "2026-09-30"})
    assert response.status_code == 403


def test_project_policy_is_persisted_with_forced_scope_and_not_tenant_wide(project_client):
    client = project_client
    data = {"name": "Project Policy", "effective_from": "2026-10-01", "minimum_eligible_minutes": 30,
            "rounding_minutes": 30, "maximum_daily_minutes": 240, "weekday_multiplier": 1.5,
            "rest_day_multiplier": 2, "holiday_multiplier": 2}
    response = post(client, "overtime/policies", data)
    assert response.status_code == 201, response.json
    policy = response.json["data"]
    assert (policy["tenant_id"], policy["client_id"], policy["site_id"]) == (901, 901, 901)
    assert client.get("/api/projects/904/overtime/policies").json["data"] == []
    assert client.get("/api/projects/901/overtime/policies").json["data"][0]["id"] == policy["id"]
    child = post(client, "overtime/coverage-policies", {"overtime_policy_id": policy["id"],
        "name": "Project Coverage", "effective_from": "2026-10-01", "compensation_mode": "FULL_SHIFT_OVERTIME",
        "maximum_work_minutes": 480, "maximum_consecutive_work_days": 24, "rest_enforcement_mode": "manual_optional"})
    assert child.status_code == 201, child.json
    assert child.json["data"]["site_id"] == 901
    assert post(client, "overtime/coverage-policies", {"overtime_policy_id": policy["id"]}, site=904).status_code == 404
    assert client.get("/api/projects/904/overtime/coverage-policies").json["data"] == []


def test_permissions_fail_closed(project_client, monkeypatch):
    original = presensi._effective_permissions_for
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda user: {**original(user), "view_payroll": False})
    assert project_client.get("/dashboard/admin/projects/901/work-time/reconciliation").status_code == 403
    assert project_client.get("/api/projects/901/work-time/reconciliation").status_code == 403
    page = project_client.get("/dashboard/admin/projects/901/work-time")
    assert page.status_code == 200
    assert b'hr-binder-tab__label">Rekonsiliasi' not in page.data
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda user: {**original(user), "view_attendance": False})
    assert project_client.get("/api/projects/901/timesheets").status_code == 403
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda user: {**original(user), "manage_policies": False})
    assert project_client.get("/api/projects/901/timesheets").status_code == 403


def test_project_and_global_share_canonical_overtime_lifecycle(tmp_path, monkeypatch):
    sheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    conn.execute("UPDATE tenants SET organization_type='outsourcing_workforce' WHERE id=?", (actor.tenant_id,))
    conn.commit()
    conn.close()
    monkeypatch.setattr(presensi, "_current_user", lambda: actor)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_a, **_k: None)
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": actor.id, "role": actor.role, "email": actor.email}
            session["csrf_token"] = "project-work-time-csrf"
        response = post(client, "timesheets/generate", {"employee_id": 50500, "period_start": "2026-07-18", "period_end": "2026-07-18"}, site=50300)
        assert response.status_code == 409, response.json
        assert response.json["reason"] == "timesheet_approved_immutable"
        response = post(client, "overtime/requests", {"timesheet_id": sheet["id"], "work_date": "2026-07-18", "requested_minutes": 120, "reason": "Synthetic Project operation"}, site=50300)
        assert response.status_code == 201, response.json
        request_id = response.json["data"]["id"]
        for action in ("submit", "approve"):
            result = post(client, f"overtime/requests/{request_id}/{action}", site=50300)
            assert result.status_code == 200, result.json
        global_request = client.get(f"/api/overtime/requests/{request_id}").json["data"]
        assert global_request["status"] == "approved"
        assert global_request["calculation"]["estimated_amount"] == 225000
        result = post(client, f"overtime/periods/{sheet['id']}/lock", {"reason": "Synthetic lock"}, site=50300)
        assert result.status_code == 200, result.json
        assert client.get(f"/api/overtime/periods/{sheet['id']}").json["data"]["status"] == "locked"
        result = post(client, f"overtime/periods/{sheet['id']}/reopen", {"reason": "Synthetic correction"}, site=50300)
        assert result.status_code == 200, result.json
        reopened = post(client, f"timesheets/{sheet['id']}/reopen", {"reason": "Synthetic timesheet correction"}, site=50300)
        assert reopened.status_code == 201, reopened.json
        new_id = reopened.json["data"]["id"]
        assert new_id != sheet["id"]
        for action in ("submit", "approve"):
            result = post(client, f"timesheets/{new_id}/{action}", site=50300)
            assert result.status_code == 200, result.json
        assert client.get(f"/api/timesheets/{new_id}").json["data"]["status"] == "approved"


def test_project_work_time_browser_all_tabs_reload_retry_and_policy(project_client, tmp_path):
    pytest.importorskip("playwright.sync_api")
    from playwright.sync_api import sync_playwright, expect
    from tests.test_outsource_enterprise_playwright_smoke import _free_port, _launch_chromium
    from threading import Thread
    from werkzeug.serving import make_server

    port = _free_port()
    application = project_client.application
    server = make_server("127.0.0.1", port, application, threaded=True)
    worker = Thread(target=server.serve_forever, daemon=True)
    worker.start()
    base = f"http://127.0.0.1:{port}"
    cookie = project_client.get_cookie(application.config["SESSION_COOKIE_NAME"])
    errors, requests = [], []
    try:
        with sync_playwright() as runtime:
            browser = _launch_chromium(runtime, args=["--disable-gpu"])
            context = browser.new_context(base_url=base, viewport={"width": 1440, "height": 1000})
            context.add_cookies([{"name": cookie.key, "value": cookie.value, "url": base}])
            page = context.new_page()
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.on("request", lambda request: requests.append(request.url))
            for width in (1440, 390):
                page.set_viewport_size({"width": width, "height": 1000})
                for mode, status in (("timesheet", "tso-page"), ("overtime", "tso-page"),
                                     ("exceptions", "wtex"), ("reconciliation", "wtrc")):
                    page.wait_for_timeout(300)
                    response = page.goto(f"{base}/dashboard/admin/projects/901/work-time/{mode}?period=2026-09", wait_until="networkidle")
                    assert response.status == 200
                    expect(page.locator(f"[data-{status}-status]")).to_have_class(re.compile(r"\bis-ok\b"), timeout=15000)
                    expect(page.locator('select[name="client_id"],select[name="site_id"]')).to_have_count(0)
                    expect(page.locator('[data-tso-root]')).not_to_contain_text("Sibling Employee")
                    if width == 1440:
                        page.wait_for_timeout(200)
                        reloaded = page.reload(wait_until="networkidle")
                        assert reloaded.status == 200
                        expect(page.locator(f"[data-{status}-status]")).to_have_class(re.compile(r"\bis-ok\b"), timeout=15000)
                    assert page.locator('[data-tso-root]').evaluate("el => el.getBoundingClientRect().right <= innerWidth + 1")
                for theme in ("light", "dark"):
                    page.evaluate("theme => document.documentElement.dataset.theme=theme", theme)
                    expect(page.locator('[data-tso-root]')).to_be_visible()
            page.set_viewport_size({"width": 1440, "height": 1000})
            page.goto(f"{base}/dashboard/admin/projects/901/work-time/timesheet?period=2026-09", wait_until="networkidle")
            page.locator('[data-tso-detail-id="901"]').click()
            expect(page.locator('[data-tso-single-modal][open]')).to_be_visible()
            page.locator('[data-tso-single-modal] [data-tso-single-close]').first.click()
            assert page.locator('[data-tso-root] a[href$="export.csv"]').first.get_attribute("href").startswith("/api/projects/901/")
            assert "timesheet_id=901" in page.url
            page.reload(wait_until="networkidle")
            assert "timesheet_id=901" in page.url
            page.get_by_role("navigation", name="Work Time Workspace Tabs").get_by_role("link", name="02 Overtime").click()
            expect(page).to_have_url(re.compile(r"/work-time/overtime\?"))
            expect(page.locator('[data-tso-detail]')).to_be_visible()
            assert "timesheet_id=901" in page.url
            page.go_back(wait_until="domcontentloaded")
            expect(page).to_have_url(re.compile(r"/work-time/timesheet\?"))
            page.go_forward(wait_until="domcontentloaded")
            expect(page).to_have_url(re.compile(r"/work-time/overtime\?"))
            page.goto(f"{base}/dashboard/admin/projects/901/work-time/overtime?period=2026-09", wait_until="networkidle")
            form = page.locator('[data-tso-policy-form]')
            form.locator('[name="name"]').fill("Browser Project Policy")
            form.locator('[name="effective_from"]').fill("2026-10-01")
            form.locator('[data-tso-policy-submit]').click()
            expect(page.locator('[data-tso-page-status]')).to_contain_text("disimpan")
            page.reload(wait_until="networkidle")
            expect(page.locator('[name="overtime_policy_id"]')).to_contain_text("Browser Project Policy")
            page.route("**/api/projects/901/work-time/exceptions?*", lambda route: route.fulfill(status=503, json={"ok": False, "message": "Synthetic failure"}))
            page.goto(f"{base}/dashboard/admin/projects/901/work-time/exceptions?period=2026-09", wait_until="networkidle")
            expect(page.locator('[data-wtex-retry]')).to_be_visible()
            page.unroute("**/api/projects/901/work-time/exceptions?*")
            page.locator('[data-wtex-retry]').click()
            expect(page.locator('[data-wtex-retry]')).to_have_count(0)
            expect(page.locator('[data-wtex-status]')).to_have_class(re.compile(r"\bis-ok\b"))
            assert not any("/api/timesheets" in url or "/api/overtime" in url or "/api/work-time" in url for url in requests)
            assert errors == []
            page.screenshot(path=str(tmp_path / "project-work-time-desktop.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            page.screenshot(path=str(tmp_path / "project-work-time-mobile.png"), full_page=True)
            context.close()
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        worker.join(timeout=5)
