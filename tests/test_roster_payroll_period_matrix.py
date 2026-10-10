"""Payroll-cycle roster projections use disposable resources only."""
from datetime import datetime
import re

import pytest
from flask import template_rendered

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db, _actor, _payload
from tests.test_shift_rotation_routes_rcr3a import _enable_http_actor, _login
from tests.test_shift_rotation_ui_rcr3b import _flask_app
from tests.test_project_workspace import project_workspace_db, _login as _project_login
from tests.test_daily_roster_bulk_mode import _setup as _bulk_setup, _form as _bulk_form
from tests.roster_browser_transport import buffer_roster_documents
from tests.test_outsource_enterprise_playwright_smoke import (
    sync_playwright, _ServerThread, _free_port, _launch_chromium, _login_browser_context,
)


@pytest.mark.parametrize("scheme,month,start,end", [
    ("MONTH_END", "2026-10", "2026-10-01", "2026-10-31"),
    ("MID_MONTH", "2026-10", "2026-09-16", "2026-10-15"),
    ("MID_MONTH", "2026-01", "2025-12-16", "2026-01-15"),
    ("MONTH_END", "2028-02", "2028-02-01", "2028-02-29"),
    ("MID_MONTH", "2028-03", "2028-02-16", "2028-03-15"),
])
def test_matrix_payroll_period_boundaries(scheme, month, start, end):
    period = presensi._roster_matrix_period({"payroll_cutoff_scheme": scheme}, month)
    assert (period["month_key"], period["date_from"], period["date_to"]) == (month, start, end)


def test_matrix_legacy_dates_and_site_local_default(monkeypatch):
    site = {"payroll_cutoff_scheme": "MID_MONTH", "timezone": "Asia/Makassar"}
    seen = []
    def local_now(tz):
        seen.append(tz)
        return datetime(2026, 10, 1)
    monkeypatch.setattr(presensi, "_attendance_local_now", local_now)
    assert presensi._roster_matrix_period(site)["month_key"] == "2026-10"
    assert seen == ["Asia/Makassar"]
    assert presensi._roster_matrix_period(site, legacy_period_start="2026-09-16")["month_key"] == "2026-10"
    assert presensi._roster_matrix_period(site, legacy_period_start="2026-10-15")["month_key"] == "2026-10"
    assert presensi._roster_matrix_period(site, "2026-11", "2026-09-16")["month_key"] == "2026-11"
    with pytest.raises(ValueError):
        presensi._roster_matrix_period(site, "2026-13")


def test_matrix_view_pdf_totals_and_project_scheme_share_range(r1b_db, monkeypatch):
    _enable_http_actor()
    for day in ("2026-09-15", "2026-09-16", "2026-09-30", "2026-10-01", "2026-10-15", "2026-10-16"):
        presensi._upsert_employee_roster(_payload(date=day, site_id=91200, client_id=91100), _actor())
    conn = presensi._db_connect()
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=91200")
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,end_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91200,'2026-07-01','2026-09-30','ACTIVE',CURRENT_TIMESTAMP)")
    conn.commit()
    before = [tuple(r) for r in conn.execute("SELECT * FROM employee_rosters ORDER BY id")]
    conn.close()
    app = _flask_app()
    contexts = []
    def capture(sender, template, context, **extra):
        contexts.append(context)
    template_rendered.connect(capture, app)
    pdf_matrices = []
    renderer = presensi.render_roster_matrix_pdf
    def render(matrix, **kwargs):
        pdf_matrices.append(matrix)
        return renderer(matrix, **kwargs)
    monkeypatch.setattr(presensi, "render_roster_matrix_pdf", render)
    try:
        with app.test_client() as client:
            _login(client)
            page = client.get("/dashboard/admin/rosters?site_id=91200&month=2026-10&list_month=2026-08")
            assert page.status_code == 200
            context = contexts[-1]
            matrix = context["all_roster_matrix"]
            assert (matrix["days"][0]["date"], matrix["days"][-1]["date"]) == ("2026-09-16", "2026-10-15")
            assert len(matrix["days"]) == 30
            assert matrix["grand_total_hk"] == 4
            assert len(matrix['rows']) == 2  # Includes an Assignment ending in the previous calendar month.
            assert (context["lock_date_from"], context["lock_date_to"]) == ("2026-09-16", "2026-10-15")
            assert context["matrix_month_key"] == "2026-10"
            assert context["list_month_key"] == "2026-08"
            assert 'id="roster-period-month" type="month" name="month" value="2026-10"' in page.get_data(as_text=True)
            pdf = client.get("/dashboard/admin/rosters/matrix/export.pdf?site_id=91200&month=2026-10")
            assert pdf.status_code == 200 and pdf.data.startswith(b"%PDF-")
            assert pdf_matrices[-1]["days"] == matrix["days"]
            assert pdf_matrices[-1]["grand_total_hk"] == matrix["grand_total_hk"]
            assert "2026-09-16_2026-10-15" in pdf.headers["Content-Disposition"]
            assert client.get("/dashboard/admin/rosters?site_id=91200&month=bad").status_code == 400
            assert client.get("/dashboard/admin/rosters/matrix/export.pdf?site_id=91200&month=bad").status_code == 400
            assert client.get("/dashboard/admin/rosters/matrix/export.pdf?site_id=92200&month=2026-10").status_code == 404
            conn = presensi._db_connect()
            conn.execute("UPDATE sites SET payroll_cutoff_scheme='MONTH_END' WHERE id=91200")
            conn.commit()
            conn.close()
            assert client.get("/dashboard/admin/rosters?site_id=91200&month=2026-10").status_code == 200
            calendar_matrix = contexts[-1]["all_roster_matrix"]
            assert calendar_matrix["days"][0]["date"] == "2026-10-01"
            assert calendar_matrix["days"][-1]["date"] == "2026-10-31"
            assert calendar_matrix["grand_total_hk"] == 3
            assert len(calendar_matrix['rows']) == 1
            rotation_page = client.get('/dashboard/admin/rosters/table?site_id=91200&roster_tab=rotation&month=2026-11&list_month=2026-08')
            assert rotation_page.status_code == 200
            html = rotation_page.get_data(as_text=True)
            list_form = re.search(r'<form[^>]*class="[^"]*roster-list-filter-grid[^"]*"[^>]*>(.*?)</form>', html, re.S).group(1)
            assert 'name="month" value="2026-11"' in list_form
            reset_url = re.search(r'class="[^"]*roster-filter-reset" href="([^"]*)"', list_form).group(1)
            assert 'month=2026-11' in reset_url and 'list_month=2026-08' in reset_url
    finally:
        template_rendered.disconnect(capture, app)
    conn = presensi._db_connect()
    assert [tuple(r) for r in conn.execute("SELECT * FROM employee_rosters ORDER BY id")] == before
    conn.close()


@pytest.mark.parametrize("mode", ["per_employee", "bulk"])
def test_apply_opens_payroll_period_containing_roster_date(r1b_db, mode):
    _bulk_setup()
    _enable_http_actor()
    conn = presensi._db_connect()
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=91200")
    conn.commit()
    conn.close()
    data = _bulk_form(csrf_token='csrf-rcr3a', roster_date='2026-09-16') if mode == 'bulk' else {
        'csrf_token': 'csrf-rcr3a', 'roster_mode': mode,
        'month': '2026-09', 'roster_date': '2026-09-16',
        'assignment_id': '91600', 'client_id': '91100', 'site_id': '91200',
        'site_filter_id': '91200', 'shift_id': '91500', 'work_mode_policy_id': '1',
    }
    with _flask_app().test_client() as client:
        _login(client)
        preview = client.post('/dashboard/admin/rosters/daily/preview', data=data)
        assert preview.status_code == 200, preview.get_data(as_text=True)
        apply_data = {'csrf_token': 'csrf-rcr3a', 'preview_kind': preview.json['preview_kind']}
        if mode == 'bulk':
            apply_data.update(batch_key=preview.json['batch_key'], source_checksum=preview.json['source_checksum'])
        else:
            apply_data['preview_token'] = preview.json['preview_token']
        applied = client.post('/dashboard/admin/rosters/daily/apply', data=apply_data)
        assert applied.status_code == 200, applied.get_data(as_text=True)
        url = applied.json['redirect_url']
        assert 'month=2026-10' in url and 'list_month=2026-09' in url
        assert 'period_start' not in url
        assert client.get(url).status_code == 200
    conn = presensi._db_connect()
    assert [row[0] for row in conn.execute('SELECT roster_date FROM employee_rosters')] == ['2026-09-16'] * (2 if mode == 'bulk' else 1)
    conn.close()


def test_project_workspace_uses_payroll_month_independent_of_authoring(project_workspace_db):
    conn = presensi._db_connect()
    conn.execute("UPDATE sites SET payroll_cutoff_scheme='MID_MONTH' WHERE id=901")
    conn.commit()
    conn.close()
    application = presensi.create_app()
    application.config.update(TESTING=True)
    contexts = []
    def capture(sender, template, context, **extra):
        contexts.append(context)
    template_rendered.connect(capture, application)
    try:
        with application.test_client() as client:
            _project_login(client)
            response = client.get("/dashboard/admin/projects/901/scheduling?month=2026-10&daily_month=2026-12")
            assert response.status_code == 200
            context = contexts[-1]
            matrix = context["all_roster_matrix"]
            assert context["matrix_month_key"] == "2026-10"
            assert context["daily_month_key"] == "2026-12"
            assert matrix["days"][0]["date"] == "2026-09-16"
            assert matrix["days"][-1]["date"] == "2026-10-15"
            assert 'name="site_id" value="901"' in response.get_data(as_text=True)
    finally:
        template_rendered.disconnect(capture, application)


@pytest.mark.skipif(sync_playwright is None, reason="Playwright unavailable")
def test_browser_month_project_change_and_chronological_headers(r1b_db):
    _enable_http_actor()
    conn = presensi._db_connect()
    conn.execute("INSERT INTO sites (id,tenant_id,client_id,name,timezone,is_active,payroll_cutoff_scheme,created_at) VALUES (91201,91000,91100,'Paycycle Project','Asia/Jakarta',1,'MID_MONTH',?)", (presensi._now_ts(),))
    conn.execute("INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,client_id,site_id,start_date,status,created_at) VALUES (91601,91000,91301,91401,91100,91201,'2026-07-01','ACTIVE',?)", (presensi._now_ts(),))
    conn.commit()
    conn.close()
    presensi._create_user(name="Period HR", email="period.hr@test.local", role="hr_superadmin", password="secret123", tenant_id=91000, tier="enterprise")
    server = _ServerThread(_flask_app(), _free_port())
    server.start()
    base = f"http://127.0.0.1:{server.server.server_port}"
    try:
        with sync_playwright() as pw:
            browser = _launch_chromium(pw)
            context = browser.new_context(base_url=base, viewport={"width":1440,"height":950})
            buffer_roster_documents(context)
            _login_browser_context(context, base, "period.hr@test.local")
            page = context.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto("/dashboard/admin/rosters?site_id=91200&month=2026-10", wait_until="networkidle")
            dates = lambda: page.locator(".roster-period-matrix-panel th.col-date-th").evaluate_all("nodes => nodes.map(n => n.title.slice(0,10))")
            assert dates()[0] == "2026-10-01" and dates()[-1] == "2026-10-31"
            page.locator("#roster-daily-project-filter").select_option("91201")
            page.wait_for_url("**site_id=91201*", wait_until="networkidle")
            assert page.locator("#roster-period-month").input_value() == "2026-10"
            assert dates()[0] == "2026-09-16" and dates()[-1] == "2026-10-15"
            assert dates() == sorted(dates())
            page.reload(wait_until="networkidle")
            assert dates()[0] == "2026-09-16"
            for width in (1440,390):
                page.set_viewport_size({"width":width,"height":950})
                for theme in ("light","dark"):
                    page.evaluate("theme => document.documentElement.dataset.theme=theme", theme)
                    label = page.locator('label[for="roster-period-month"]').bounding_box()
                    field = page.locator("#roster-period-month").bounding_box()
                    assert label["x"] + label["width"] <= field["x"]
                    assert field["x"] + field["width"] <= width
                    assert label["y"] < field["y"] + field["height"]
            assert not errors
            browser.close()
    finally:
        server.stop()
