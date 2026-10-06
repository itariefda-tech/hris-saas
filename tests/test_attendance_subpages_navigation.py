from pathlib import Path
import re
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi


@pytest.fixture
def auth_client(tmp_path, monkeypatch):
    test_db = tmp_path / "test.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret-subpages")
    monkeypatch.setenv("DATABASE_PATH", str(test_db))
    monkeypatch.setattr(presensi, "DB_PATH", str(test_db))

    presensi._init_db()

    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (301, 'Test Tenant', 'test-tenant', 'outsourcing_workforce', 'active', ?)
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
    return client


def test_attendance_tabs_render_four_subpages(auth_client):
    """Verify that parent attendance navigation renders the 4 sub-pages:
    1. Live Report
    2. Tabel Report
    3. Matriks Periode Gaji
    4. Manual Approval
    """
    res = auth_client.get("/dashboard/admin/attendance?site_id=801")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    assert '<nav id="attendanceTabs"' in html
    assert "Live Report" in html
    assert "Tabel Report" in html
    assert ("Matriks Presensi" in html or "Matriks Periode Gaji" in html)
    assert "Manual Approval" in html

    # Verify link targets in the top nav
    assert 'href="/dashboard/admin/attendance?site_id=801"' in html
    assert 'view=range' in html
    assert 'view=matrix' in html
    assert '/dashboard/admin/approvals?site_id=801' in html


def test_sidebar_renders_four_attendance_subpages(auth_client):
    """Verify that the sidebar Attendance submenu contains the 4 sub-page links."""
    res = auth_client.get("/dashboard/admin/attendance?site_id=801")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    assert 'class="nav-children attendance-children"' in html
    matches = re.findall(r'<a class="nav-child-link[^"]*" href="([^"]*)" title="([^"]*)"', html)
    titles = [t[1] for t in matches]
    assert "Live Report" in titles
    assert "Tabel Report" in titles
    assert ("Matriks Presensi" in titles or "Matriks Periode Gaji" in titles)
    assert "Manual Approval" in titles


def test_mode_tampilan_dropdown_is_removed_and_live_has_no_filter(auth_client):
    """Verify:
    1. Toggle dropdown Mode Tampilan (<select id='attendanceReportView'>) is removed from all views.
    2. Live Presensi (view=live or default) has NO filter form.
    3. Tabel Report (view=range) has its filter form without mode dropdown.
    4. Matriks Periode Gaji (view=matrix) has its filter form without mode dropdown.
    """
    # 1. LIVE VIEW
    res_live = auth_client.get("/dashboard/admin/attendance?site_id=801&view=live")
    assert res_live.status_code == 200
    html_live = res_live.data.decode("utf-8")

    # In live view, no filter form should be rendered
    assert 'id="attendanceReportFilters"' not in html_live
    assert 'id="attendanceReportView"' not in html_live
    assert 'attendance-view-switcher' not in html_live

    # 2. RANGE VIEW
    res_range = auth_client.get("/dashboard/admin/attendance?site_id=801&view=range")
    assert res_range.status_code == 200
    html_range = res_range.data.decode("utf-8")

    assert 'id="attendanceReportFilters"' in html_range
    assert 'id="attendanceReportView"' not in html_range
    assert 'name="view" value="range"' in html_range
    assert 'id="attendanceReportRangeFrom"' in html_range
    assert 'id="attendanceReportRangeTo"' in html_range
    assert 'attendance-view-switcher' not in html_range

    # 3. MATRIX VIEW
    res_matrix = auth_client.get("/dashboard/admin/attendance?site_id=801&view=matrix")
    assert res_matrix.status_code == 200
    html_matrix = res_matrix.data.decode("utf-8")

    assert 'id="attendanceReportFilters"' in html_matrix
    assert 'id="attendanceReportView"' not in html_matrix
    assert 'name="view" value="matrix"' in html_matrix
    assert 'id="attendanceMatrixMonth"' in html_matrix
    assert 'attendance-view-switcher' not in html_matrix


def test_tabel_report_has_dropdown_filter_toolbar_and_separate_search(auth_client):
    """Verify Tabel Report (view=range):
    1. Label is 'Tabel Report'
    2. Toolbar has refresh button, icon-only filter button with badge, and dropdown panel
    3. Dropdown panel contains apply button and reset icon button inside it
    4. Separate search form is placed side-by-side in the 1-row right-aligned toolbar
    """
    res = auth_client.get("/dashboard/admin/attendance?site_id=801&view=range")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    assert "Tabel Report" in html
    assert "attendance-range-toolbar" in html
    assert "attendance-range-toolbar-controls" in html
    assert "attendance-range-refresh-btn" in html
    assert "data-attendance-filter-toggle" in html
    assert "attendance-filter-count" in html
    assert "data-attendance-filter-panel" in html
    assert "attendance-filter-panel-apply" in html
    assert "attendance-filter-panel-reset" in html
    assert "attendance-search-form" in html
    assert 'id="attendanceReportSearch"' in html
    assert "attendance-search-trigger" in html


def test_manual_approval_bulk_toggle_button_removed_and_direct_checkbox_used(auth_client):
    """Verify Manual Approval:
    1. Redundant toggle button (data-bulk-toggle="attendance") is removed.
    2. Direct checkbox column with select-all (data-attendance-select-all) and actions bar (data-bulk-actions="attendance") are retained.
    """
    res = auth_client.get("/dashboard/admin/approvals?site_id=801")
    assert res.status_code == 200
    html = res.data.decode("utf-8")

    assert 'data-bulk-toggle="attendance"' not in html
    assert 'data-attendance-select-all' in html
    assert 'data-bulk-actions="attendance"' in html
