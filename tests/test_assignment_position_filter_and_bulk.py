import sqlite3
from pathlib import Path
import pytest
import app as presensi

ROOT = Path(__file__).resolve().parents[1]


def test_static_template_assignment_bulk_and_position_filter():
    """Verify that templates have bulk selection, position filter, status filter, and hidden project row."""
    assign_src = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")

    # 1. Bulk mode header with dual checkbox
    assert "data-assignment-bulk-page" in assign_src
    assert "data-assignment-bulk-all" in assign_src
    assert "data-assignment-bulk-item" in assign_src
    assert "assignmentBulkToolbar" in assign_src
    assert "assignmentBulkActionForm" in assign_src

    # 2. Position filter on list and target project dropdown
    assert 'name="position_id"' in assign_src
    assert 'id="assignment-filter-position"' in assign_src
    assert 'name="status"' in assign_src
    assert 'id="assignment-list-filter-project"' in assign_src
    assert 'data-assignment-list-site-filter' in assign_src

    # 3. Target project in Buat Assignment panel is visible before Jabatan
    assert 'id="assignment-site"' in assign_src
    assert 'data-assignment-site-input' in assign_src
    assert 'data-assignment-site-select' in assign_src

    # 4. Total count in badges and pagination
    assert "total_assignments" in assign_src
    assert "total_pages" in assign_src

    # 5. Modal edit z-index isolation
    assert ".modal[id^=\"assignment-edit-\"]" in assign_src
    assert "z-index: 250 !important;" in assign_src

    # 6. Straight mode 1-row table & zebra decor (1 col 1 value, no stacked attendance-cell-pair)
    assert "attendance-cell-pair" not in assign_src
    assert "attendance-head-sub" not in assign_src
    assert "assignment-col-no" in assign_src
    assert "assignment-col-name" in assign_src
    assert "assignment-col-nip" in assign_src
    assert "assignment-col-period" in assign_src
    assert "assignment-col-position" in assign_src
    assert "assignment-col-client" in assign_src
    assert "assignment-col-site" in assign_src
    assert "assignment-col-status" in assign_src
    assert "assignment-col-action" in assign_src
    assert "assignment-table tbody tr:nth-child(even) td" in assign_src

    # 7. Column management & compact row padding
    assert 'data-component="ColumnSelector"' in assign_src
    assert 'data-column-selector-toggle' in assign_src
    assert 'data-column-selector-panel' in assign_src
    assert 'data-column-selector-table' in assign_src
    assert 'data-column-key="no"' in assign_src
    assert 'data-column-key="position"' in assign_src
    assert 'hris.assignmentList.ColumnSelector.v1' in assign_src
    assert 'assignment-action-trigger' in assign_src
    assert 'dropdown-menu--floating' in assign_src
    assert 'positionDropdown' in assign_src
    assert 'padding: 7px 12px !important;' in assign_src
    assert 'padding: 8px 12px !important;' in assign_src

    # 8. Standalone KPI deck, on/off toggle button, and ineligible employee shortcut buttons
    assert 'class="assignment-kpi-wrap"' in assign_src
    assert 'id="assignmentKpiWrap"' in assign_src
    assert 'assignmentKpiToggleBtn' in assign_src
    assert 'org-kpi-toggle-btn__badge' in assign_src
    assert 'org-kpi-toggle-btn__status' in assign_src
    assert 'data-assignment-kpi-toggle' in assign_src
    assert 'initAssignmentKpiToggle' in assign_src
    assert 'assignment_kpi_state' in assign_src
    assert 'assignment-readiness-detail-btn' in assign_src
    assert 'admin.employees_detail' in assign_src

    # Verify KPI wrap is placed before add-assignment panel
    kpi_pos = assign_src.find('id="assignmentKpiWrap"')
    add_panel_pos = assign_src.find('id="add-assignment"')
    assert kpi_pos != -1 and add_panel_pos != -1
    assert kpi_pos < add_panel_pos

    ws_css = (ROOT / "static/css/assignment_workspace.css").read_text(encoding="utf-8")
    assert "padding: 7px 12px !important;" in ws_css
    assert "html.hide-assignment-kpis .assignment-kpi-wrap" in ws_css
    assert ".assignment-kpi-toggle-btn" in ws_css
    assert ".assignment-readiness-detail-btn" in ws_css

    proj_style = (ROOT / "templates/dashboard/projects/_style.html").read_text(encoding="utf-8")
    assert "padding: 7px 12px !important;" in proj_style


@pytest.fixture
def test_client(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test_assign_bulk.db")
    monkeypatch.setattr(presensi, "DB_PATH", db_path)
    monkeypatch.setenv("FLASK_SECRET", "test-assign-bulk-secret")
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    presensi._ensure_employee_core7_phase5_schema(conn)

    # Insert tenant & settings
    conn.execute("INSERT OR IGNORE INTO tenants (id, name, slug) VALUES (1, 'Test Tenant', 'test-tenant')")
    conn.execute(
        """INSERT OR REPLACE INTO tenant_settings (
            tenant_id, timezone, locale, attendance_policy_json,
            payroll_policy_json, api_policy_json, module_preferences_json,
            company_profile_required, company_profile_completed,
            company_profile_completed_at, created_at, updated_at
        ) VALUES (
            1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
            0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )"""
    )
    # Insert client and site
    conn.execute(
        """INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (
            10, 'Client A', 'Client A Ltd', 'Synthetic Address',
            'client@example.test', '0800000811', 'Synthetic PIC', 'PIC',
            '0800000812', 1, CURRENT_TIMESTAMP
        )"""
    )
    conn.execute("INSERT OR IGNORE INTO sites (id, tenant_id, client_id, name) VALUES (100, 1, 10, 'Site Project A')")

    # Insert positions
    conn.execute("INSERT INTO positions (id, tenant_id, name, position_code, created_at) VALUES (1, 1, 'Security Officer', 'SEC', CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO positions (id, tenant_id, name, position_code, created_at) VALUES (2, 1, 'Mekanik', 'MECH', CURRENT_TIMESTAMP)")

    # Insert users and employees
    for i in range(1, 6):
        uid = 10 + i
        conn.execute(
            "INSERT INTO users (id, tenant_id, email, password_hash, role, name, is_active) VALUES (?, 1, ?, 'hash', 'employee', ?, 1)",
            (uid, f"emp{i}@example.com", f"Employee {i}")
        )
        conn.execute(
            """INSERT INTO employees (
                id, tenant_id, nik, employee_number, name, full_name, email, no_hp,
                address, gender, status_nikah, site_id, client_id, is_active
            ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, 'Synthetic Address', 'male', 'single', 100, 10, 1)""",
            (i, f"EMP{i:03d}", f"EMP{i:03d}", f"Employee {i}", f"Employee {i}", f"emp{i}@example.com", f"0812345678{i}")
        )
        conn.execute(
            """INSERT INTO employee_employments (
                tenant_id, employee_id, employee_number, employment_status, position_id, position_name, created_at
            ) VALUES (1, ?, ?, 'permanent', ?, ?, CURRENT_TIMESTAMP)""",
            (i, f"EMP{i:03d}", 1 if i <= 3 else 2, 'Security Officer' if i <= 3 else 'Mekanik')
        )

    # Insert assignments: 3 Security Officer (pos 1), 2 Mekanik (pos 2)
    for i in range(1, 6):
        pos_id = 1 if i <= 3 else 2
        title = 'Security Officer' if i <= 3 else 'Mekanik'
        uid = 10 + i
        conn.execute(
            """INSERT INTO assignments (id, tenant_id, employee_id, employee_user_id, client_id, site_id, position_id, job_title, start_date, status)
            VALUES (?, 1, ?, ?, 10, 100, ?, ?, '2025-01-01', 'ACTIVE')""",
            (i, i, uid, pos_id, title)
        )

    # Insert admin user
    conn.execute(
        "INSERT INTO users (id, tenant_id, email, password_hash, role, name, is_active) VALUES (99, 1, 'admin@example.com', 'hash', 'hr_superadmin', 'Admin User', 1)"
    )
    conn.commit()
    conn.close()

    admin_user = presensi.User(
        id=99,
        email="admin@example.com",
        role="hr_superadmin",
        tenant_id=1,
        tier="enterprise",
        name="Admin User",
    )
    monkeypatch.setattr(presensi, "_current_user", lambda: admin_user)
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda u: {"assignments": True, "manage_project": True, "manage_assignments": True})
    monkeypatch.setattr(presensi, "_require_hr_or_client_admin", lambda u: None)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user_id"] = 99
            sess["tenant_id"] = 1
        yield client


def test_list_and_count_assignments_with_position_filter(test_client):
    # Test _count_assignments and _list_assignments
    total = presensi._count_assignments(tenant_id=1, site_id=100)
    assert total == 5

    total_sec = presensi._count_assignments(tenant_id=1, site_id=100, position_id=1)
    assert total_sec == 3
    sec_rows = presensi._list_assignments(tenant_id=1, site_id=100, position_id=1)
    assert len(sec_rows) == 3
    assert all(r["job_title"] == "Security Officer" for r in sec_rows)

    total_mech = presensi._count_assignments(tenant_id=1, site_id=100, position_id=2)
    assert total_mech == 2
    mech_rows = presensi._list_assignments(tenant_id=1, site_id=100, position_id=2)
    assert len(mech_rows) == 2
    assert all(r["job_title"] == "Mekanik" for r in mech_rows)


def test_bulk_end_and_archive_actions(test_client):
    # Bulk end assignment 1 and 2
    resp = test_client.post(
        "/dashboard/admin/assignments/bulk-action",
        data={
            "action": "end",
            "assignment_ids": ["1", "2"],
            "scope_all": "0",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200

    conn = presensi._db_connect()
    try:
        a1 = conn.execute("SELECT status FROM assignments WHERE id = 1").fetchone()
        a2 = conn.execute("SELECT status FROM assignments WHERE id = 2").fetchone()
        a3 = conn.execute("SELECT status FROM assignments WHERE id = 3").fetchone()
        assert a1["status"] == "ENDED"
        assert a2["status"] == "ENDED"
        assert a3["status"] == "ACTIVE"
    finally:
        conn.close()

    # Bulk archive assignment 3
    resp_arch = test_client.post(
        "/dashboard/admin/assignments/bulk-action",
        data={
            "action": "archive",
            "assignment_ids": ["3"],
            "scope_all": "0",
        },
        follow_redirects=True,
    )
    assert resp_arch.status_code == 200

    conn = presensi._db_connect()
    try:
        a3_arch = conn.execute("SELECT status, archived_at FROM assignments WHERE id = 3").fetchone()
        assert a3_arch["status"] == "ARCHIVED"
        assert a3_arch["archived_at"] is not None
    finally:
        conn.close()


def test_bulk_all_scope_end(test_client):
    # Bulk end all in site 100 with position_id 2 (Mekanik: id 4 and 5)
    resp = test_client.post(
        "/dashboard/admin/assignments/bulk-action",
        data={
            "action": "end",
            "scope_all": "1",
            "site_id": "100",
            "position_id": "2",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200

    conn = presensi._db_connect()
    try:
        a4 = conn.execute("SELECT status FROM assignments WHERE id = 4").fetchone()
        a5 = conn.execute("SELECT status FROM assignments WHERE id = 5").fetchone()
        assert a4["status"] == "ENDED"
        assert a5["status"] == "ENDED"
    finally:
        conn.close()
