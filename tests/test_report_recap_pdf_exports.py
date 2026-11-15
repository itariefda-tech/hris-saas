import json
import sqlite3
from pathlib import Path
import pytest
import app as presensi

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def test_client_app(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test_pdf_export.db")
    monkeypatch.setattr(presensi, "DB_PATH", db_path)
    monkeypatch.setenv("FLASK_SECRET", "test-pdf-export-secret")
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    presensi._ensure_employee_core7_phase5_schema(conn)

    # Insert test tenant, client, and sites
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
    conn.execute(
        """INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (
            10, 'Client Alpha', 'Client Alpha Ltd', 'Address Alpha',
            'client@example.test', '0800000811', 'PIC Alpha', 'PIC',
            '0800000812', 1, CURRENT_TIMESTAMP
        )"""
    )
    conn.execute("INSERT OR IGNORE INTO sites (id, tenant_id, client_id, name) VALUES (101, 1, 10, 'Project Alpha Site')")
    conn.execute("INSERT OR IGNORE INTO sites (id, tenant_id, client_id, name) VALUES (102, 1, 10, 'Project Beta Site')")

    # Insert users and employees
    conn.execute("INSERT OR IGNORE INTO users (id, tenant_id, email, name, role, is_active, password_hash) VALUES (1, 1, 'hr@test.local', 'HR Admin', 'hr_superadmin', 1, 'hash')")
    conn.execute("INSERT OR IGNORE INTO users (id, tenant_id, email, name, role, is_active, password_hash) VALUES (11, 1, 'budi@test.local', 'Budi Santoso', 'employee', 1, 'hash')")
    conn.execute("INSERT OR IGNORE INTO users (id, tenant_id, email, name, role, is_active, password_hash) VALUES (12, 1, 'siti@test.local', 'Siti Rahma', 'employee', 1, 'hash')")

    for emp_id, nik, name, email in [
        (1, "EMP001", "Budi Santoso", "budi@test.local"),
        (2, "EMP002", "Siti Rahma", "siti@test.local"),
    ]:
        conn.execute(
            """INSERT INTO employees (
                id, nik, employee_number, name, full_name, email, no_hp, address,
                gender, status_nikah, is_active, tenant_id, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Synthetic Address',
                      'male', 'single', 1, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)""",
            (emp_id, nik, nik, name, name, email, f"081234567{emp_id}"),
        )

    # Insert assignments
    conn.execute(
        """INSERT INTO assignments (id, tenant_id, client_id, site_id, employee_id, employee_user_id, status, start_date, job_title)
           VALUES (1001, 1, 10, 101, 1, 11, 'ACTIVE', '2026-01-01', 'Security Officer')"""
    )
    conn.execute(
        """INSERT INTO assignments (id, tenant_id, client_id, site_id, employee_id, employee_user_id, status, start_date, job_title)
           VALUES (1002, 1, 10, 102, 2, 12, 'ACTIVE', '2026-02-01', 'Leader Regu')"""
    )

    # Insert PKWT contracts
    from services import pkwt
    pkwt.ensure_schema(conn)
    conn.execute(
        """INSERT INTO employee_contracts (
            id, tenant_id, employee_id, assignment_id, contract_type, contract_number,
            agreement_date, start_date, end_date, contract_status, document_status, created_at, updated_at
        ) VALUES (
            2001, 1, 1, 1001, 'PKWT', 'PKWT-001-ALPHA', '2026-01-01', '2026-01-01', '2026-12-31', 'ACTIVE', 'GENERATED', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )"""
    )

    # Insert Logistics checklists
    from services import logistics_onboarding
    logistics_onboarding.ensure_schema(conn)
    conn.execute(
        """INSERT INTO employee_onboarding_checklists (
            id, tenant_id, employee_id, site_id, assignment_id, form_date, status,
            candidate_name, project_name, position_name, operational_induction_passed,
            completeness_status, created_at, updated_at
        ) VALUES (
            3001, 1, 1, 101, 1001, '2026-01-02', 'ACTIVE', 'Budi Santoso', 'Project Alpha Site', 'Security Officer',
            1, 'LENGKAP', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )"""
    )
    conn.execute(
        """INSERT INTO employee_registration_fees (
            checklist_id, tenant_id, employee_id, total_fee, down_payment, remaining_balance,
            monthly_installment, installment_count, status, created_at, updated_at
        ) VALUES (
            3001, 1, 1, 1500000, 500000, 1000000, 500000, 2, 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )"""
    )

    conn.commit()
    conn.close()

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


def test_assignment_export_pdf_endpoint(test_client_app):
    # 1. Unfiltered export (all columns)
    resp = test_client_app.post(
        "/dashboard/admin/assignments/export-pdf",
        data={"csrf_token": "test-csrf"},
        headers={"X-CSRF-Token": "test-csrf"},
    )
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF-")
    assert "attachment; filename=" in resp.headers.get("Content-Disposition", "")
    assert ".pdf" in resp.headers.get("Content-Disposition", "")

    # 2. Filtered by site_id, period_start, period_end and selected columns
    resp_filtered = test_client_app.post(
        "/dashboard/admin/assignments/export-pdf",
        data={
            "csrf_token": "test-csrf",
            "site_id": "101",
            "status": "ACTIVE",
            "period_start": "2026-01-01",
            "period_end": "2026-12-31",
            "columns": ["no", "name", "position", "status"],
        },
        headers={"X-CSRF-Token": "test-csrf"},
    )
    assert resp_filtered.status_code == 200
    assert resp_filtered.mimetype == "application/pdf"
    assert resp_filtered.data.startswith(b"%PDF-")

    # 3. Project scoped assignments export with POST
    resp_proj = test_client_app.post(
        "/dashboard/admin/projects/101/assignments/export-pdf",
        data={
            "csrf_token": "test-csrf",
            "status": "ACTIVE",
            "columns": ["no", "name", "position", "status"],
        },
        headers={"X-CSRF-Token": "test-csrf"},
    )
    assert resp_proj.status_code == 200
    assert resp_proj.mimetype == "application/pdf"
    assert resp_proj.data.startswith(b"%PDF-")


def test_pkwt_export_pdf_endpoint(test_client_app):
    # 1. GET export
    resp = test_client_app.get("/dashboard/admin/pkwt/export-pdf")
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF-")
    assert "Rekap_PKWT_" in resp.headers.get("Content-Disposition", "")

    # 2. POST with filter and selected columns
    resp_post = test_client_app.post(
        "/dashboard/admin/pkwt/export-pdf",
        data={
            "csrf_token": "test-csrf",
            "site_id": "101",
            "status": "ACTIVE",
            "columns": ["no", "name", "nik", "contract", "status"],
        },
        headers={"X-CSRF-Token": "test-csrf"},
    )
    assert resp_post.status_code == 200
    assert resp_post.mimetype == "application/pdf"
    assert resp_post.data.startswith(b"%PDF-")


def test_logistics_export_pdf_endpoint(test_client_app):
    # 1. GET export
    resp = test_client_app.get("/dashboard/admin/logistics/export-pdf")
    assert resp.status_code == 200
    assert resp.mimetype == "application/pdf"
    assert resp.data.startswith(b"%PDF-")
    assert "Rekap_Logistik_" in resp.headers.get("Content-Disposition", "")

    # 2. POST with filter and selected columns
    resp_post = test_client_app.post(
        "/dashboard/admin/logistics/export-pdf",
        data={
            "csrf_token": "test-csrf",
            "site_id": "101",
            "status": "LENGKAP",
            "columns": ["no", "name", "nik", "total_fee", "status", "induction"],
        },
        headers={"X-CSRF-Token": "test-csrf"},
    )
    assert resp_post.status_code == 200
    assert resp_post.mimetype == "application/pdf"
    assert resp_post.data.startswith(b"%PDF-")


def test_logistics_single_form_pdf_endpoints(test_client_app):
    """Verify single checklist form PDF generation endpoints."""
    # 1. API endpoint
    api_resp = test_client_app.get("/api/onboarding-logistics/3001/export-pdf")
    assert api_resp.status_code == 200
    assert api_resp.mimetype == "application/pdf"
    assert api_resp.data.startswith(b"%PDF-")
    assert "Form-Ceklist-Kepegawaian-3001.pdf" in api_resp.headers.get("Content-Disposition", "")

    # 2. Admin dashboard route
    dash_resp = test_client_app.get("/dashboard/admin/logistics/3001/pdf")
    assert dash_resp.status_code == 200
    assert dash_resp.mimetype == "application/pdf"
    assert dash_resp.data.startswith(b"%PDF-")

    # 3. Project scoped route
    proj_resp = test_client_app.get("/dashboard/admin/projects/101/logistics/3001/pdf")
    assert proj_resp.status_code == 200
    assert proj_resp.mimetype == "application/pdf"
    assert proj_resp.data.startswith(b"%PDF-")

    # 4. Project mismatch returns 404
    mismatch_resp = test_client_app.get("/dashboard/admin/projects/102/logistics/3001/pdf")
    assert mismatch_resp.status_code == 404


def test_flyout_filter_panels_and_logistics_save_pdf():
    """Verify flyout filter panel structure and logistics save-to-pdf button across the 3 workspaces."""
    assign_src = (ROOT / "templates/dashboard/admin_assignments.html").read_text(encoding="utf-8")
    pkwt_src = (ROOT / "templates/dashboard/_pkwt_assignment_workspace.html").read_text(encoding="utf-8")
    logistics_src = (ROOT / "templates/dashboard/_logistics_assignment_workspace.html").read_text(encoding="utf-8")

    # 1. Assignment has flyout filter panel & controls
    assert 'class="employee-filter-shell" data-assignment-filter-shell' in assign_src
    assert 'data-assignment-filter-toggle' in assign_src
    assert 'class="employee-filter-panel" id="assignmentFilterPanel"' in assign_src
    assert 'data-assignment-filter-apply' in assign_src
    assert 'data-assignment-filter-reset' in assign_src
    assert 'data-assignment-filter-count' in assign_src

    # Assignment has straight scroll controls and export modal
    assert 'data-straight-scroll-btn="left"' in assign_src
    assert 'data-straight-scroll-btn="right"' in assign_src
    assert 'id="assignmentExportOpenBtn"' in assign_src
    assert 'id="assignment-export-modal"' in assign_src
    assert 'id="assignmentExportPdfBtn"' in assign_src
    assert 'name="period_start"' in assign_src
    assert 'name="period_end"' in assign_src
    assert 'employee-filter-field--period-start' in assign_src
    assert 'employee-filter-field--period-end' in assign_src
    assert 'justify-content:flex-end' in assign_src or 'justify-content: flex-end' in assign_src
    # Obsolete date mode radios removed
    assert 'name="date_mode"' not in assign_src
    assert 'name="filter_date"' not in assign_src
    assert 'name="filter_month"' not in assign_src
    assert 'name="filter_year"' not in assign_src

    # 2. PKWT has flyout filter panel & controls
    assert 'class="employee-filter-shell" data-pkwt-filter-shell' in pkwt_src
    assert 'data-pkwt-filter-toggle' in pkwt_src
    assert 'class="employee-filter-panel" id="pkwtFilterPanel"' in pkwt_src
    assert 'data-pkwt-filter-apply' in pkwt_src
    assert 'data-pkwt-filter-reset' in pkwt_src
    assert 'data-pkwt-filter-count' in pkwt_src
    assert 'data-straight-scroll-btn="left"' in pkwt_src
    assert 'data-straight-scroll-btn="right"' in pkwt_src
    assert 'id="pkwtExportOpenBtn"' in pkwt_src
    assert 'id="pkwt-export-modal"' in pkwt_src
    assert 'id="pkwtExportPdfRecapBtn"' in pkwt_src
    assert 'data-pkwt-search-btn' in pkwt_src
    assert 'name="period_start"' in pkwt_src
    assert 'name="period_end"' in pkwt_src
    assert 'employee-filter-field--period-start' in pkwt_src
    assert 'employee-filter-field--period-end' in pkwt_src
    assert 'employee-filter-field--position' in pkwt_src

    # 3. Logistics has flyout filter panel & controls
    assert 'class="employee-filter-shell" data-logistics-filter-shell' in logistics_src
    assert 'data-logistics-filter-toggle' in logistics_src
    assert 'class="employee-filter-panel" id="logisticsFilterPanel"' in logistics_src
    assert 'data-logistics-filter-apply' in logistics_src
    assert 'data-logistics-filter-reset' in logistics_src
    assert 'data-logistics-filter-count' in logistics_src
    assert 'data-straight-scroll-btn="left"' in logistics_src
    assert 'data-straight-scroll-btn="right"' in logistics_src
    assert 'id="logisticsExportOpenBtn"' in logistics_src
    assert 'id="logistics-export-modal"' in logistics_src
    assert 'id="logisticsExportPdfRecapBtn"' in logistics_src
    assert 'data-logistics-search-btn' in logistics_src
    assert 'name="period_start"' in logistics_src
    assert 'name="period_end"' in logistics_src
    assert 'employee-filter-field--period-start' in logistics_src
    assert 'employee-filter-field--period-end' in logistics_src
    assert 'employee-filter-field--position' in logistics_src

    # 4. Logistics create form has save-to-pdf button
    assert 'data-logistics-save-pdf' in logistics_src
    assert 'Simpan & Ekspor PDF' in logistics_src

