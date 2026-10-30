from datetime import date
from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi


@pytest.fixture()
def attendance_matrix_db(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_matrix.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret-matrix")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    return db_path


def test_site_payroll_cutoff_scheme_defaults_and_updates(attendance_matrix_db):
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (101, 'Test Tenant', 'test-tenant', 'outsourcing_workforce', 'active', ?)
            """,
            (now,),
        )
        conn.commit()
    finally:
        conn.close()

    # Create site without payroll_cutoff_scheme (should default to MONTH_END)
    site_id_1 = presensi._create_site(
        client_id=None,
        name="Project Alpha",
        latitude=-6.2,
        longitude=106.8,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode="fixed",
        tenant_id=101,
    )
    site_1 = presensi._get_site_by_id(site_id_1)
    assert site_1["payroll_cutoff_scheme"] == "MONTH_END"

    # Create site with explicit MID_MONTH
    site_id_2 = presensi._create_site(
        client_id=None,
        name="Project Beta",
        latitude=-6.2,
        longitude=106.8,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode="fixed",
        tenant_id=101,
        payroll_cutoff_scheme="MID_MONTH",
    )
    site_2 = presensi._get_site_by_id(site_id_2)
    assert site_2["payroll_cutoff_scheme"] == "MID_MONTH"

    # Update site 1 to MID_MONTH
    presensi._update_site(
        site_id=site_id_1,
        client_id=None,
        name="Project Alpha Updated",
        latitude=-6.2,
        longitude=106.8,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode="fixed",
        payroll_cutoff_scheme="MID_MONTH",
    )
    site_1_updated = presensi._get_site_by_id(site_id_1)
    assert site_1_updated["payroll_cutoff_scheme"] == "MID_MONTH"


def test_build_attendance_matrix_schemes(attendance_matrix_db):
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (201, 'Tenant Matriks', 'tenant-matriks', 'outsourcing_workforce', 'active', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, name, timezone, payroll_cutoff_scheme, is_active, created_at)
            VALUES (501, 201, 'Project Matrix Alpha', 'Asia/Jakarta', 'MONTH_END', 1, ?),
                   (502, 201, 'Project Matrix Beta', 'Asia/Jakarta', 'MID_MONTH', 1, ?)
            """,
            (now, now),
        )
        # Create an employee in site 501 and site 502 with required schema fields
        conn.execute(
            """
            INSERT INTO employees (id, tenant_id, site_id, name, email, nik, no_hp, address, gender, status_nikah, is_active, created_at)
            VALUES (601, 201, 501, 'Budi Santoso', 'budi@test.local', 'EMP-001', '08123456789', 'Jl. Test 1', 'M', 'single', 1, ?),
                   (602, 201, 502, 'Siti Rahma', 'siti@test.local', 'EMP-002', '08123456780', 'Jl. Test 2', 'F', 'single', 1, ?)
            """,
            (now, now),
        )
        # Add attendance records for Budi (on site 501, October 2026)
        conn.execute(
            """
            INSERT INTO attendance (tenant_id, site_id, employee_email, date, time, action, late_flag, method, created_at)
            VALUES (201, 501, 'budi@test.local', '2026-10-01', '08:00', 'in', 0, 'gps', '2026-10-01 08:00:00'),
                   (201, 501, 'budi@test.local', '2026-10-01', '17:00', 'out', 0, 'gps', '2026-10-01 17:00:00'),
                   (201, 501, 'budi@test.local', '2026-10-02', '08:45', 'in', 1, 'gps', '2026-10-02 08:45:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    # 1. Test MONTH_END scheme (1 - Akhir Bulan)
    matrix_month_end = presensi._build_attendance_matrix(
        site_id=501,
        period_key="2026-10",
        payroll_schedule="MONTH_END",
    )
    assert matrix_month_end["period_start"] == "2026-10-01"
    assert matrix_month_end["period_end"] == "2026-10-31"
    assert matrix_month_end["scheme_label"] == "1 – akhir bulan"
    assert matrix_month_end["total_days"] == 31
    assert len(matrix_month_end["rows"]) == 1
    row_budi = matrix_month_end["rows"][0]
    assert row_budi["name"] == "Budi Santoso"
    assert row_budi["nik"] == "EMP-001"
    # Oct 1 should be 'H' (Hadir tepat waktu)
    cell_oct_1 = next(c for c in row_budi["cells"] if c["date"] == "2026-10-01")
    assert cell_oct_1["code"] == "H"
    # Oct 2 should be 'T' (Terlambat)
    cell_oct_2 = next(c for c in row_budi["cells"] if c["date"] == "2026-10-02")
    assert cell_oct_2["code"] == "T"
    assert row_budi["count_h"] >= 1
    assert row_budi["count_t"] >= 1
    assert row_budi["total_hadir"] >= 2

    # 2. Test MID_MONTH scheme (16 - 15 Bulan Berikutnya)
    matrix_mid_month = presensi._build_attendance_matrix(
        site_id=502,
        period_key="2026-10",
        payroll_schedule="MID_MONTH",
    )
    assert matrix_mid_month["period_start"] == "2026-09-16"
    assert matrix_mid_month["period_end"] == "2026-10-15"
    assert matrix_mid_month["scheme_label"] == "16 bulan sebelumnya – 15 bulan terpilih"
    assert matrix_mid_month["total_days"] == 30
    assert len(matrix_mid_month["rows"]) == 1
    assert matrix_mid_month["rows"][0]["name"] == "Siti Rahma"


def _render_matrix_web_route(attendance_matrix_db, monkeypatch):
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (301, 'Web Tenant', 'web-tenant', 'outsourcing_workforce', 'active', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO users (id, tenant_id, email, password_hash, role, is_active, created_at)
            VALUES (701, 301, 'admin@test.local', 'fakehash', 'admin', 1, ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, name, timezone, payroll_cutoff_scheme, is_active, created_at)
            VALUES (801, 301, 'Site Jakarta Ops', 'Asia/Jakarta', 'MID_MONTH', 1, ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO employees (id, tenant_id, site_id, name, email, nik, no_hp, address, gender, status_nikah, is_active, created_at)
            VALUES (901, 301, 801, 'Dewi Lestari', 'dewi@test.local', 'NIK-888', '081299998888', 'Jl. Sudirman', 'F', 'single', 1, ?)
            """,
            (now,),
        )
        conn.commit()
    finally:
        conn.close()

    admin_user = presensi.User(
        id=701,
        email="admin@test.local",
        role="hr_superadmin",
        name="Admin Test",
        tenant_id=301,
    )
    monkeypatch.setattr(presensi, "_current_user", lambda: admin_user)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *a, **k: None)

    client = presensi.create_app().test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 701

    # GET attendance live report with view=matrix
    resp = client.get("/dashboard/admin/attendance?site_id=801&view=matrix&month=2026-10")
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)

    # Verify presence of Matrix elements
    assert "Matriks Presensi" in html
    assert "attendance-matrix-table" in html
    assert "Dewi Lestari" in html
    assert "NIK-888" in html
    assert "16 bulan sebelumnya – 15 bulan terpilih" in html
    assert "16/09/2026" in html
    assert "15/10/2026" in html
    assert "Keterangan / Legenda Status" in html
    assert "Hadir Tepat Waktu" in html
    assert "Terlambat" in html
    assert "attendance-view-tab" in html
    assert "is-weekend-cell" not in html
    return html


def test_update_project_payroll_scheme_route(attendance_matrix_db, monkeypatch):
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (401, 'Project Tenant', 'project-tenant', 'outsourcing_workforce', 'active', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO users (id, tenant_id, email, password_hash, role, is_active, created_at)
            VALUES (702, 401, 'superadmin@test.local', 'fakehash', 'hr_superadmin', 1, ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, name, timezone, payroll_cutoff_scheme, is_active, created_at)
            VALUES (802, 401, 'Site Surabaya', 'Asia/Jakarta', 'MONTH_END', 1, ?)
            """,
            (now,),
        )
        conn.execute(
            "UPDATE sites SET payroll_calculation_scheme='FULL_MONTHLY_DEDUCTION' WHERE id=802"
        )
        conn.commit()
    finally:
        conn.close()

    super_user = presensi.User(
        id=702,
        email="superadmin@test.local",
        role="hr_superadmin",
        name="Super Admin",
        tenant_id=401,
    )
    monkeypatch.setattr(presensi, "_current_user", lambda: super_user)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *a, **k: None)

    client = presensi.create_app().test_client()
    with client.session_transaction() as sess:
        sess["user_id"] = 702

    # POST to update payroll scheme to MID_MONTH
    post_resp = client.post(
        "/dashboard/admin/projects/802/setup/payroll-scheme",
        data={
            "payroll_cutoff_scheme": "MID_MONTH",
        },
        follow_redirects=True,
    )
    assert post_resp.status_code == 200

    site_after = presensi._get_site_by_id(802)
    assert site_after["payroll_cutoff_scheme"] == "MID_MONTH"
    assert site_after["payroll_calculation_scheme"] == "FULL_MONTHLY_DEDUCTION"


def test_attendance_work_mode_normalization_and_records(attendance_matrix_db):
    assert presensi._normalize_work_mode_key("WFO") == "ONSITE"
    assert presensi._normalize_work_mode_key("WFH") == "REMOTE"
    assert presensi._normalize_work_mode_key("onsite") == "ONSITE"
    assert presensi._normalize_work_mode_key("remote") == "REMOTE"
    assert presensi._normalize_work_mode_key("client_visit") == "CLIENT_VISIT"

    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (501, 'WorkMode Tenant', 'workmode-tenant', 'outsourcing_workforce', 'active', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, name, timezone, is_active, created_at)
            VALUES (901, 501, 'Site Jakarta', 'Asia/Jakarta', 1, ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_name, employee_email, date, time, action, method,
                source, site_id, work_mode, created_at
            ) VALUES (
                501, 'Alice Worker', 'alice@test.local', '2026-10-06', '08:00', 'in', 'gps',
                'mobile', 901, 'ONSITE', ?
            )
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_name, employee_email, date, time, action, method,
                source, site_id, work_mode, created_at
            ) VALUES (
                501, 'Bob Remote', 'bob@test.local', '2026-10-06', '08:05', 'in', 'gps_selfie',
                'mobile', 901, 'REMOTE', ?
            )
            """,
            (now,),
        )
        conn.commit()
    finally:
        conn.close()

    live_records = presensi._attendance_live(site_id=901)
    assert len(live_records) == 2
    alice = next(r for r in live_records if r["email"] == "alice@test.local")
    bob = next(r for r in live_records if r["email"] == "bob@test.local")
    assert alice["work_mode"] == "ONSITE"
    assert bob["work_mode"] == "REMOTE"

    email_rows = presensi._attendance_rows_for_emails({"alice@test.local", "bob@test.local"})
    assert len(email_rows) == 2
    assert any(r["work_mode"] == "ONSITE" for r in email_rows)
    assert any(r["work_mode"] == "REMOTE" for r in email_rows)


def test_attendance_work_mode_template_and_css():
    root = Path(__file__).resolve().parents[1]
    template = (root / "templates/dashboard/admin_attendance.html").read_text(encoding="utf-8")
    assert 'name="work_mode"' in template
    assert 'attendance-workmode-badge' in template
    assert 'attendance-filter-field--workmode' in template

    css = (root / "static/css/attendance_global.css").read_text(encoding="utf-8")
    assert '.attendance-workmode-badge' in css
    assert '.attendance-workmode-badge--onsite' in css
    assert '.attendance-workmode-badge--remote' in css
    assert '.attendance-workmode-badge--visit' in css
    assert '.attendance-workmode-badge--hybrid' in css


def test_matrix_uses_roster_off_flag_and_not_weekends(attendance_matrix_db, monkeypatch):
    test_build_attendance_matrix_schemes(attendance_matrix_db)
    from datetime import datetime
    monkeypatch.setattr(presensi, "_attendance_local_now", lambda tz: datetime(2026, 10, 31, 12))
    conn = presensi._db_connect()
    try:
        conn.execute("INSERT INTO users (id, tenant_id, email, password_hash, role, created_at) VALUES (1601,201,'changed@test.local','fake','employee',?)", (presensi._now_ts(),))
        conn.execute("INSERT INTO shifts (id,tenant_id,site_id,scope_type,name,code,start_time,end_time,is_off_day,created_at) VALUES (1701,201,501,'SITE','Libur','OF','00:00','00:00',1,?), (1702,201,501,'SITE','Office Pagi','OP','08:00','17:00',0,?)", (presensi._now_ts(),presensi._now_ts()))
        # Canonical Employee ID must work despite a different login email.
        for day, shift, status in [("2026-10-03",1702,"scheduled"), ("2026-10-04",1702,"scheduled"), ("2026-10-05",1701,"scheduled"), ("2026-10-06",1702,"off"), ("2026-10-07",1701,"cancelled")]:
            conn.execute("INSERT INTO employee_rosters (tenant_id,employee_id,employee_user_id,site_id,shift_id,roster_date,status,created_at) VALUES (201,601,1601,501,?,?,?,?)", (shift,day,status,presensi._now_ts()))
        # Legacy roster without Employee ID remains readable.
        conn.execute("INSERT INTO users (id,tenant_id,email,password_hash,role,created_at) VALUES (1602,201,'budi@test.local','fake','employee',?)", (presensi._now_ts(),))
        conn.execute("INSERT INTO employee_rosters (tenant_id,employee_user_id,site_id,shift_id,roster_date,status,created_at) VALUES (201,1602,501,1701,'2026-10-08','scheduled',?)", (presensi._now_ts(),))
        conn.commit()
    finally:
        conn.close()
    matrix = presensi._build_attendance_matrix(501, "2026-10")
    row = matrix["rows"][0]
    cells = {cell["date"]: cell for cell in row["cells"]}
    assert cells["2026-10-03"]["code"] == "A"  # Saturday is scheduled work.
    assert cells["2026-10-04"]["code"] == "A"  # Sunday is scheduled work.
    assert cells["2026-10-05"]["code"] == "OFF"  # Flag, no English 'off' in name.
    assert cells["2026-10-06"]["code"] == "OFF"
    assert cells["2026-10-07"]["title"] == "Belum ada roster"
    assert cells["2026-10-08"]["code"] == "OFF"
    assert cells["2026-10-10"]["title"] == "Belum ada roster"
    assert row["count_off"] == 3
    assert row["count_a"] == matrix["kpi_absent"] == 2
    assert matrix["daily_totals"]["2026-10-05"]["off"] == 1
    assert matrix["daily_totals"]["2026-10-05"]["absent"] == 0


def test_holiday_generated_off_is_visible_in_attendance_matrix(tmp_path, monkeypatch):
    from datetime import timedelta
    from tests.test_holiday_calendar_crud import _prepare_holiday_db
    actor = _prepare_holiday_db(tmp_path, monkeypatch)
    day = (date.today() + timedelta(days=2)).isoformat()
    holiday = presensi._create_holiday({"name": "Libur Project", "holiday_date": day,
        "holiday_type": "site", "pay_status": "paid", "status": "active", "site_id": 50300}, actor)
    assert holiday["roster_sync"]["created"] == 1
    matrix = presensi._build_attendance_matrix(50300, day[:7])
    assert matrix["rows"]
    cell = next(c for c in matrix["rows"][0]["cells"] if c["date"] == day)
    assert cell["code"] == "OFF"
    assert matrix["daily_totals"][day]["off"] == 1


def test_matrix_alternating_rows_browser(attendance_matrix_db, monkeypatch):
    from playwright.sync_api import sync_playwright
    from tests.test_outsource_enterprise_playwright_smoke import _launch_chromium
    html = _render_matrix_web_route(attendance_matrix_db, monkeypatch)
    css = (Path(__file__).resolve().parents[1] / "static/css/attendance_global.css").read_text(encoding="utf-8")
    with sync_playwright() as pw:
        browser = _launch_chromium(pw)
        page = browser.new_page()
        page.set_content(html)
        page.add_style_tag(content=":root {--panel:#ffffff;--accent:#2563eb;--border:#cbd5e1;}" + css)
        page.evaluate("""() => {
            const body = document.querySelector('#attendanceMatrixTable tbody');
            body.append(body.firstElementChild.cloneNode(true));
        }""")
        for theme in ("light", "dark"):
            page.evaluate("theme => { document.documentElement.dataset.theme = theme; document.documentElement.style.setProperty('--panel', theme === 'dark' ? '#101a30' : '#ffffff'); }", theme)
            colors = page.locator('#attendanceMatrixTable tbody tr').evaluate_all("rows => rows.map(r => getComputedStyle(r.querySelector('td')).backgroundColor)")
            assert colors[0] != colors[1]
            assert page.locator('#attendanceMatrixTable .is-weekend-cell').count() == 0
            page.set_viewport_size({"width": 390, "height": 844})
            assert page.locator('#attendanceMatrixTable').is_visible()
        browser.close()


def test_attendance_matrix_web_route(attendance_matrix_db, monkeypatch):
    _render_matrix_web_route(attendance_matrix_db, monkeypatch)
