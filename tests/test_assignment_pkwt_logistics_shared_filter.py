import sqlite3
from pathlib import Path
import pytest
import app as presensi

ROOT = Path(__file__).resolve().parents[1]


def test_static_template_shared_filter_and_form_cleanups():
    """Verify that templates use the shared project_scope_filter and eliminate redundant scope/project selectors from forms."""
    assign_src = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")
    pkwt_src = (ROOT / "templates/dashboard/_pkwt_assignment_workspace.html").read_text(encoding="utf-8")
    logistics_src = (ROOT / "templates/dashboard/_logistics_assignment_workspace.html").read_text(encoding="utf-8")
    admin_pkwt_src = (ROOT / "templates/dashboard/admin_pkwt.html").read_text(encoding="utf-8")

    # 1. All templates use project_scope_filter
    assert 'project_scope_filter(' in assign_src
    assert 'project_scope_filter(' in admin_pkwt_src
    assert 'assignmentProjectFilterForm' in assign_src

    # 2. Assignment create form does not have <select name="site_id"> for new assignments
    assert '<select class="input" id="assignment-site" name="site_id"' not in assign_src
    assert '<input type="hidden" name="site_id"' in assign_src

    # 3. Assignment list filter does not have Scope radio toggle or client/site selectors
    assert '<legend class="label">Scope</legend>' not in assign_src
    assert 'data-assignment-filter-client' not in assign_src
    assert 'data-assignment-filter-site' not in assign_src

    # 4. Logistics create form does not have <select name="site_id">
    assert '<select class="input" name="site_id"' not in logistics_src
    assert '<input type="hidden" name="site_id"' in logistics_src

    # 5. PKWT workspace carries project site id to data attribute and API
    assert 'data-project-site-id="{{ project_context.site_id if project_context else (assignment_filters.site_id or \'\') }}"' in pkwt_src
    assert 'data-project-site-id="{{ project_context.site_id if project_context else (assignment_filters.site_id or \'\') }}"' in logistics_src


@pytest.fixture
def client_with_sites(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test_shared_filter.db")
    monkeypatch.setattr(presensi, "DB_PATH", db_path)
    monkeypatch.setenv("FLASK_SECRET", "test-shared-filter-secret")
    presensi._init_db()

    init_conn = sqlite3.connect(db_path)
    init_conn.row_factory = sqlite3.Row
    presensi._ensure_employee_core7_phase5_schema(init_conn)

    # Insert test tenant, client, and sites
    init_conn.execute("INSERT OR IGNORE INTO tenants (id, name, slug) VALUES (1, 'Test Tenant', 'test-tenant')")
    init_conn.execute(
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
    init_conn.execute(
        """INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (
            10, 'Client Alpha', 'Client Alpha Ltd', 'Synthetic Address',
            'client@example.test', '0800000811', 'Synthetic PIC', 'PIC',
            '0800000812', 1, CURRENT_TIMESTAMP
        )"""
    )
    init_conn.execute("INSERT OR IGNORE INTO sites (id, tenant_id, client_id, name) VALUES (101, 1, 10, 'Project Alpha Site')")
    init_conn.execute("INSERT OR IGNORE INTO sites (id, tenant_id, client_id, name) VALUES (102, 1, 10, 'Project Beta Site')")

    # Insert users and employees
    init_conn.execute("INSERT OR IGNORE INTO users (id, tenant_id, email, name, role, is_active, password_hash) VALUES (1, 1, 'hr@test.local', 'HR Admin', 'hr_superadmin', 1, 'hash')")
    init_conn.execute("INSERT OR IGNORE INTO users (id, tenant_id, email, name, role, is_active, password_hash) VALUES (11, 1, 'budi@test.local', 'Budi Santoso', 'employee', 1, 'hash')")
    init_conn.execute("INSERT OR IGNORE INTO users (id, tenant_id, email, name, role, is_active, password_hash) VALUES (12, 1, 'siti@test.local', 'Siti Rahma', 'employee', 1, 'hash')")
    for emp_id, nik, name, email in [
        (1, "EMP001", "Budi Santoso", "budi@test.local"),
        (2, "EMP002", "Siti Rahma", "siti@test.local"),
    ]:
        init_conn.execute(
            """INSERT INTO employees (
                id, nik, employee_number, name, full_name, email, no_hp, address,
                gender, status_nikah, is_active, tenant_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Synthetic Address',
                      'male', 'single', 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
            (emp_id, nik, nik, name, name, email, f"081234567{emp_id}"),
        )

    # Insert assignment for employee 1 at site 101, employee 2 at site 102
    init_conn.execute(
        """INSERT INTO assignments (id, tenant_id, client_id, site_id, employee_id, employee_user_id, status, start_date)
           VALUES (1001, 1, 10, 101, 1, 11, 'ACTIVE', '2026-01-01')"""
    )
    init_conn.execute(
        """INSERT INTO assignments (id, tenant_id, client_id, site_id, employee_id, employee_user_id, status, start_date)
           VALUES (1002, 1, 10, 102, 2, 12, 'ACTIVE', '2026-01-01')"""
    )
    init_conn.commit()
    init_conn.close()

    def _get_test_conn():
        c = sqlite3.connect(db_path)
        c.row_factory = sqlite3.Row
        return c

    test_user = presensi.User(
        id=1,
        email="hr@test.local",
        role="hr_superadmin",
        tenant_id=1,
        tier="enterprise",
        name="HR Admin",
    )
    monkeypatch.setattr(presensi, "_current_user", lambda: test_user)
    monkeypatch.setattr(presensi, "_get_user_by_id", lambda uid: {"id": 1, "email": "hr@test.local", "role": "hr_superadmin", "tier": "enterprise", "tenant_id": 1, "is_active": 1, "name": "HR Admin"})
    monkeypatch.setattr(presensi, "_effective_permissions_for", lambda u: {"manage_assignments": True, "pkwt_view": True, "logistics_view": True})
    monkeypatch.setattr(presensi, "_require_hr_or_client_admin", lambda u: None)
    monkeypatch.setattr(presensi, "_touch_user_session", lambda sid: True)
    monkeypatch.setattr(presensi, "_init_db", lambda: None)
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda u, e=None: None)
    monkeypatch.setattr(presensi, "_ensure_demo_trial_tenant_from_env", lambda: None)
    monkeypatch.setattr(presensi, "_db_connect", _get_test_conn)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": 1,
                "email": "hr@test.local",
                "role": "hr_superadmin",
                "name": "HR Admin",
                "tier": "enterprise",
                "tenant_id": 1,
            }
            session["csrf_token"] = "test-csrf"
            session["session_record_id"] = 123
        yield client


def test_shared_filter_assignment_tab_unfiltered_and_filtered(client_with_sites):
    # 1. Unfiltered request
    res = client_with_sites.get("/dashboard/admin/assignments")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'id="assignmentProjectFilterForm"' in html
    assert 'id="assignment-project-filter"' in html
    assert 'Pilih Project (Semua)' in html
    # Both assignments listed
    assert 'Project Alpha Site' in html
    assert 'Project Beta Site' in html

    # 2. Filtered by site_id=101
    res_filtered = client_with_sites.get("/dashboard/admin/assignments?site_id=101")
    assert res_filtered.status_code == 200
    html_filtered = res_filtered.get_data(as_text=True)
    assert 'Project Aktif:' in html_filtered
    assert 'Project Alpha Site' in html_filtered
    # Target site fixed in create form
    assert 'value="101"' in html_filtered


def test_shared_filter_pkwt_tab_filters_employees_by_project(client_with_sites):
    # When site_id=101 is selected, only Budi (employee_id=1) has an assignment in site 101
    res = client_with_sites.get("/dashboard/admin/assignments?tab=pkwt&site_id=101")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'id="assignmentProjectFilterForm"' in html
    assert 'data-pkwt-root' in html
    assert 'data-project-site-id="101"' in html
    # Employee 1 is in pkwt_employees for site 101
    assert 'Budi Santoso' in html
    # Employee 2 (Siti) belongs to site 102, so should not be in pkwt_employees options
    assert 'Siti Rahma' not in html


def test_shared_filter_logistics_tab_filters_employees_by_project(client_with_sites):
    # When site_id=101 is selected, logistics form has site_id=101 and employee list is scoped
    res = client_with_sites.get("/dashboard/admin/assignments?tab=logistics&site_id=101")
    assert res.status_code == 200
    html = res.get_data(as_text=True)
    assert 'id="assignmentProjectFilterForm"' in html
    assert 'data-logistics-root' in html
    assert 'data-project-site-id="101"' in html
    assert 'FORM CEKLIST PROSES KEPEGAWAIAN' in html
    # Employee 1 is listed for site 101
    assert 'Budi Santoso' in html
    # Employee 2 is not in pkwt_assignments for site 101
    assert 'Siti Rahma' not in html


def test_direct_pkwt_and_logistics_routes_render_unified_cockpit(client_with_sites):
    # Route /dashboard/admin/logistics
    res_log = client_with_sites.get("/dashboard/admin/logistics?site_id=101")
    assert res_log.status_code == 200
    html_log = res_log.get_data(as_text=True)
    assert 'id="assignmentProjectFilterForm"' in html_log
    assert 'FORM CEKLIST PROSES KEPEGAWAIAN' in html_log

    # Route /dashboard/admin/pkwt
    res_pkwt = client_with_sites.get("/dashboard/admin/pkwt?site_id=101")
    assert res_pkwt.status_code == 200
    html_pkwt = res_pkwt.get_data(as_text=True)
    assert 'id="assignmentProjectFilterForm"' in html_pkwt
    assert 'data-pkwt-root' in html_pkwt
