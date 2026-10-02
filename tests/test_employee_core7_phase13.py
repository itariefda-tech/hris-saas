import io
import os
import re
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi
from services.assignment_identity_migration import AssignmentIdentityMigration
from services.employee import EmployeeService, EmployeeServiceForbidden


@pytest.fixture()
def phase13_db(tmp_path, monkeypatch):
    path = tmp_path / "phase13.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", "phase13-secret")
    monkeypatch.setenv("PRESENSI_EMPLOYEE_DOCUMENT_ROOT", str(tmp_path / "private"))
    presensi._init_db()
    conn = sqlite3.connect(path); conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (1,'P13','p13','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings (tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES (1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users (id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES (913,'p13@test.local','P13 Admin','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    client_columns = presensi._table_columns(conn, "clients")
    client_payload = {
        "id": 91301,
        "name": "P13 Client",
        "legal_name": "P13 Client Legal",
        "address": "Jl Client",
        "office_email": "client.p13@test.local",
        "office_phone": "02191301",
        "pic_name": "PIC Client",
        "pic_title": "HR",
        "pic_phone": "081391301",
        "tenant_id": 1,
        "status": "ACTIVE",
        "scope_type": "customer",
        "is_internal": 0,
        "is_active": 1,
        "created_at": "2026-07-14 08:00:00",
        "updated_at": "2026-07-14 08:00:00",
    }
    client_insert = {key: value for key, value in client_payload.items() if key in client_columns}
    conn.execute(
        f"INSERT OR IGNORE INTO clients ({', '.join(client_insert)}) VALUES ({', '.join('?' for _ in client_insert)})",
        tuple(client_insert.values()),
    )
    site_columns = presensi._table_columns(conn, "sites")
    site_payload = {
        "id": 91302,
        "client_id": 91301,
        "client_name": "P13 Client",
        "name": "P13 Site",
        "address": "Jl Site",
        "timezone": "Asia/Jakarta",
        "scope_type": "customer",
        "is_internal": 0,
        "is_active": 1,
        "created_at": "2026-07-14 08:00:00",
        "updated_at": "2026-07-14 08:00:00",
    }
    site_insert = {key: value for key, value in site_payload.items() if key in site_columns}
    conn.execute(
        f"INSERT OR IGNORE INTO sites ({', '.join(site_insert)}) VALUES ({', '.join('?' for _ in site_insert)})",
        tuple(site_insert.values()),
    )
    conn.execute("INSERT INTO employees (id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at,tenant_id,employee_number) VALUES (9131,'EMP-13','Phase Thirteen','employee13@test.local','0813131313','Jl Test','Laki-laki','Belum Menikah',1,CURRENT_TIMESTAMP,1,'EMP-13')")
    presensi._ensure_employee_core7_phase10_schema(conn)
    presensi._ensure_employee_core7_phase10_schema(conn)
    conn.commit()
    AssignmentIdentityMigration(conn).apply()
    conn.close()
    return path


def _login(client, csrf=True):
    with client.session_transaction() as session:
        session["user"] = {"id":913,"email":"p13@test.local","role":"hr_superadmin","name":"P13 Admin","tier":"enterprise","tenant_id":1}
        if csrf:
            session["csrf_token"] = "csrf-p13"


def test_phase13_permission_tenant_scope_and_sensitive_masking(phase13_db):
    conn = sqlite3.connect(phase13_db); conn.row_factory = sqlite3.Row
    with pytest.raises(EmployeeServiceForbidden):
        EmployeeService(conn).get_employee({"id": 1, "role": "employee", "tenant_id": 1, "permissions": {}}, 9131)
    with pytest.raises(EmployeeServiceForbidden):
        EmployeeService(conn).get_employee({"id": 2, "role": "tenant_admin", "tenant_id": 2, "permissions": {"employee.view": True}}, 9131)
    detail = EmployeeService(conn).get_personal_detail({"id":913,"role":"hr_superadmin","tenant_id":1}, 9131)
    conn.close()
    assert detail["sensitive_masked"] is True


def test_phase13_upload_csrf_signature_and_path_traversal(phase13_db):
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        missing_csrf = client.post("/dashboard/admin/employees/9131/documents/upload", data={"document_type":"ktp","file":(io.BytesIO(b"%PDF-1.4 test"),"ktp.pdf")}, content_type="multipart/form-data")
        spoofed = client.post("/dashboard/admin/employees/9131/documents/upload", data={"csrf_token":"csrf-p13","document_type":"ktp","file":(io.BytesIO(b"not a pdf"),"ktp.pdf")}, content_type="multipart/form-data")
    assert missing_csrf.status_code == 403
    assert spoofed.status_code == 400
    assert not os.path.exists(presensi._employee_document_storage_path("unused.pdf"))
    with pytest.raises(ValueError):
        presensi._employee_document_storage_path("../outside.pdf")
    with pytest.raises(ValueError):
        presensi._employee_document_storage_path("..\\outside.pdf")


def test_phase13_indexes_query_plan_and_accessibility_smoke(phase13_db):
    conn = sqlite3.connect(phase13_db); conn.row_factory = sqlite3.Row
    indexes = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='index'")}
    plan = " ".join(row["detail"] for row in conn.execute("EXPLAIN QUERY PLAN SELECT * FROM employee_contracts WHERE employee_id=? AND end_date<=date('now','+30 days') AND deleted_at IS NULL", (9131,)))
    conn.close()
    assert {"idx_employee_contracts_expiry", "idx_employee_compliance_records_expiry", "idx_employee_documents_expiry"} <= indexes
    assert "idx_employee_contracts_expiry" in plan
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/employees")
        combined_filter_response = client.get(
            "/dashboard/admin/employees?status=active&account_registration=unregistered"
        )
    html = response.get_data(as_text=True)
    combined_filter_html = combined_filter_response.get_data(as_text=True)
    assert response.status_code == 200
    assert combined_filter_response.status_code == 200
    assert 'aria-label="Filter pegawai"' in html
    assert 'Project / Site' in html
    assert 'employee-filter-field--project' in html
    assert '>Semua Project</option>' in html
    assert 'data-employee-list-refresh' in html
    assert 'aria-label="Refresh daftar employee"' in html
    assert html.index('data-employee-list-refresh') < html.index('data-employee-filter-toggle')
    assert 'aria-label="Cari employee"' in html
    assert 'data-employee-export-open' in html
    assert 'data-employee-export-modal' in html
    assert '>CSV</a>' in html
    assert '>XLSX</a>' in html
    assert 'employee-primary-actions' not in html
    assert "@media (max-width: 760px)" in html
    assert 'data-applied-filter-count="0"' in html
    assert 'data-applied-filter-count="2"' in combined_filter_html
    assert 'aria-label="Buka filter, 2 filter aktif"' in combined_filter_html
    assert 'data-employee-active-filter-summary' in combined_filter_html
    assert 'data-ui-route="ui.side-filter-panel.v1.employee-directory"' in combined_filter_html
    assert 'grid-template-columns: minmax(0, 1fr);' in combined_filter_html
    assert 'overflow-y: auto;' in combined_filter_html
    assert 'width: min(288px, calc(100vw - 32px));' in combined_filter_html
    assert 'padding: 8px 2px;' in combined_filter_html
    assert 'top: 0;' in combined_filter_html
    assert 'right: calc(100% + 10px);' in combined_filter_html
    assert 'transform: scale(1) translateX(0);' in combined_filter_html
    assert '>Employee' in combined_filter_html
    assert 'class="employee-filter-panel-badge"' in combined_filter_html
    assert 'aria-label="Reset filter"' in combined_filter_html
    assert 'data-employee-filter-reset' in combined_filter_html
    assert 'class="employee-filter-panel-apply" type="submit">Apply</button>' in combined_filter_html
    assert 'employee-filter-field--join' not in combined_filter_html
    assert 'data-employee-filter-category' not in combined_filter_html


def test_employee_list_counts_records_missing_required_core_profile_fields(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute(
        """INSERT INTO employees
           (id, nik, name, email, no_hp, address, gender, status_nikah, is_active, created_at, tenant_id, employee_number)
           VALUES (9132, 'EMP-13-INCOMPLETE', 'Incomplete Employee', 'pending-import+employee@example.invalid', '000123456789', 'Jl Test', 'Laki-laki', 'unknown', 1, CURRENT_TIMESTAMP, 1, 'EMP-13-INCOMPLETE')"""
    )
    conn.commit()
    conn.close()

    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/employees")

    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Perlu dilengkapi" in html
    assert 'title="Employee dengan data wajib yang belum lengkap"' in html
    assert 'data-employee-incomplete-open' in html
    assert 'id="employee-incomplete-modal"' in html
    assert "Incomplete Employee" in html
    assert "Kurang: Email kerja, Telepon, Status pernikahan" in html
    assert 'employee-month-kpi--action' not in html
    assert ">1</strong>" in html
    assert "See details" not in html

    with app.test_client() as client:
        _login(client)
        filtered = client.get("/dashboard/admin/employees?profile_completeness=incomplete")

    filtered_html = filtered.get_data(as_text=True)
    assert filtered.status_code == 200
    assert "Incomplete Employee" in filtered_html
    assert "Phase Thirteen" not in filtered_html
    assert 'name="profile_completeness"' in filtered_html
    assert 'value="incomplete" selected' in filtered_html

    with app.test_client() as client:
        _login(client)
        exported = client.get("/dashboard/admin/employees/export.csv?profile_completeness=incomplete")

    exported_csv = exported.get_data(as_text=True)
    assert exported.status_code == 200
    assert "Incomplete Employee" in exported_csv
    assert "Phase Thirteen" not in exported_csv


def test_employee_login_email_saved_from_detail_clears_incomplete_kpi(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute(
        """INSERT INTO employees
           (id, nik, name, email, no_hp, address, gender, status_nikah, is_active, created_at, tenant_id, employee_number)
           VALUES (9134, 'EMP-13-LOGIN', 'Login Email Employee', 'pending+login@example.invalid',
                   '0813131316', 'Jl Test', 'Laki-laki', 'Belum Menikah', 1, CURRENT_TIMESTAMP, 1, 'EMP-13-LOGIN')"""
    )
    conn.commit()
    conn.close()

    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        before = client.get("/dashboard/admin/employees?profile_completeness=incomplete")
        update = client.post(
            "/dashboard/admin/employees/9134/employment",
            json={"employment_status": "active", "work_email": "login.employee@company.test"},
            headers={"X-CSRF-Token": "csrf-p13"},
        )
        after = client.get("/dashboard/admin/employees?profile_completeness=incomplete")

    assert before.status_code == 200
    assert "Login Email Employee" in before.get_data(as_text=True)
    assert update.status_code == 200, update.get_json()
    assert update.get_json()["data"]["work_email"] == "login.employee@company.test"
    assert after.status_code == 200
    assert "Login Email Employee" not in after.get_data(as_text=True)


def test_employee_list_filters_registered_and_unregistered_accounts_tenant_safely(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute(
        "INSERT INTO users (id,email,name,role,password_hash,is_active,tenant_id,created_at) "
        "VALUES (915,'employee13@test.local','Registered Employee','employee','hash',0,1,CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO tenants (id,name,slug,organization_type,status,created_at) "
        "VALUES (2,'Foreign Account Tenant','foreign-account','company','active',CURRENT_TIMESTAMP)"
    )
    conn.execute(
        """INSERT INTO employees
           (id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at,tenant_id,employee_number)
           VALUES (9132,'EMP-13-UNREGISTERED','Tenant-safe Unregistered','unregistered13@test.local',
                   '0813131314','Jl Test','Laki-laki','Belum Menikah',1,CURRENT_TIMESTAMP,1,'EMP-13-UNREGISTERED')"""
    )
    conn.execute(
        "INSERT INTO users (id,email,name,role,password_hash,is_active,tenant_id,created_at) "
        "VALUES (916,'unregistered13@test.local','Foreign Matching Account','employee','hash',1,2,CURRENT_TIMESTAMP)"
    )
    conn.execute(
        """INSERT INTO employees
           (id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at,tenant_id,employee_number)
           VALUES (9133,'EMP-13-WRONG-ROLE','Wrong-role Unregistered','wrong-role13@test.local',
                   '0813131315','Jl Test','Laki-laki','Belum Menikah',1,CURRENT_TIMESTAMP,1,'EMP-13-WRONG-ROLE')"""
    )
    conn.execute(
        "INSERT INTO users (id,email,name,role,password_hash,is_active,tenant_id,created_at) "
        "VALUES (917,'wrong-role13@test.local','Wrong Role Account','client_admin','hash',1,1,CURRENT_TIMESTAMP)"
    )
    conn.commit()
    conn.close()

    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        registered = client.get("/dashboard/admin/employees?account_registration=registered")
        unregistered = client.get("/dashboard/admin/employees?account_registration=unregistered")
        invalid = client.get("/dashboard/admin/employees?account_registration=unsupported")
        searched = client.get(
            "/dashboard/admin/employees?q=Phase&account_registration=registered"
        )
        exported = client.get(
            "/dashboard/admin/employees/export.csv?account_registration=unregistered"
        )

    registered_html = registered.get_data(as_text=True)
    unregistered_html = unregistered.get_data(as_text=True)
    invalid_html = invalid.get_data(as_text=True)
    searched_html = searched.get_data(as_text=True)
    exported_csv = exported.get_data(as_text=True)

    assert registered.status_code == 200
    assert "Phase Thirteen" in registered_html
    assert "Tenant-safe Unregistered" not in registered_html
    assert "Wrong-role Unregistered" not in registered_html
    assert 'value="registered" selected' in registered_html

    assert unregistered.status_code == 200
    assert "Phase Thirteen" not in unregistered_html
    assert "Tenant-safe Unregistered" in unregistered_html
    assert "Wrong-role Unregistered" in unregistered_html
    assert 'value="unregistered" selected' in unregistered_html

    assert invalid.status_code == 200
    assert "Phase Thirteen" in invalid_html
    assert "Tenant-safe Unregistered" in invalid_html
    assert 'name="account_registration"' in invalid_html

    assert searched.status_code == 200
    assert 'type="hidden" name="account_registration" value="registered"' in searched_html
    assert "Phase Thirteen" in searched_html

    assert exported.status_code == 200
    assert "Phase Thirteen" not in exported_csv
    assert "Tenant-safe Unregistered" in exported_csv
    assert "Wrong-role Unregistered" in exported_csv


def test_assignment_workspace_is_tenant_scoped_and_hides_foreign_records(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute(
        "INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, created_at) VALUES (915, 'employee13@test.local', 'Own Tenant Employee', 'employee', 'hash', 1, 1, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO assignments (id, tenant_id, employee_id, employee_user_id, client_id, site_id, start_date, status, created_at) VALUES (91503, 1, 9131, 915, 91301, 91302, '2026-08-01', 'ACTIVE', CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO tenants (id, name, slug, organization_type, status, created_at) VALUES (2, 'Foreign', 'foreign', 'company', 'active', CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO users (id, email, name, role, password_hash, is_active, tenant_id, created_at) VALUES (914, 'foreign.employee@test.local', 'Foreign Tenant Employee', 'employee', 'hash', 1, 2, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO employees (id, nik, name, email, no_hp, address, gender, status_nikah, is_active, tenant_id, created_at) VALUES (9141, 'FOREIGN-001', 'Foreign Tenant Employee', 'foreign.employee@test.local', '0814000000', 'Jl Foreign', 'male', 'single', 1, 2, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO clients (id, tenant_id, name, address, office_email, office_phone, pic_name, pic_title, pic_phone, is_active, created_at) VALUES (91401, 2, 'Foreign Client', 'Jl Foreign', 'foreign.client@test.local', '021', 'PIC', 'HR', '0814', 1, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) VALUES (91402, 2, 91401, 'Foreign Site', 'Asia/Jakarta', 1, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO assignments (id, tenant_id, employee_id, employee_user_id, client_id, site_id, start_date, status, created_at) VALUES (91403, 2, 9141, 914, 91401, 91402, '2026-08-01', 'ACTIVE', CURRENT_TIMESTAMP)"
    )
    with pytest.raises(sqlite3.IntegrityError, match="assignment employee tenant mismatch"):
        conn.execute(
            "INSERT INTO assignments (id, tenant_id, employee_id, employee_user_id, client_id, site_id, start_date, status, created_at) VALUES (91404, 1, 9141, 914, 91401, 91402, '2026-08-01', 'ACTIVE', CURRENT_TIMESTAMP)"
        )
    conn.commit()
    conn.close()

    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        listed = client.get("/dashboard/admin/assignments")
        create = client.get("/dashboard/admin/assignments?tab=create")
        pkwt = client.get("/dashboard/admin/pkwt")
        denied_create = client.post(
            "/dashboard/admin/assignments/create",
            data={
                "csrf_token": "csrf-p13",
                "employee_id": "9141",
                "site_id": "91402",
                "start_date": "01-08-2026",
                "status": "ACTIVE",
            },
        )
        denied_update = client.post(
            "/dashboard/admin/assignments/91403/update",
            data={
                "csrf_token": "csrf-p13",
                "employee_id": "9131",
                "site_id": "91302",
                "start_date": "01-08-2026",
                "status": "ACTIVE",
            },
        )
        denied_end = client.post("/dashboard/admin/assignments/91403/end", data={"csrf_token": "csrf-p13"})
        denied_delete = client.post("/dashboard/admin/assignments/91403/delete", data={"csrf_token": "csrf-p13"})

    assert listed.status_code == 200
    assert create.status_code == 200
    assert pkwt.status_code == 200
    assert "Phase Thirteen" in listed.get_data(as_text=True)
    assert "Phase Thirteen" in create.get_data(as_text=True)
    assert "Foreign Tenant Employee" not in listed.get_data(as_text=True)
    assert "Foreign Tenant Employee" not in create.get_data(as_text=True)
    assert "Foreign Tenant Employee" not in pkwt.get_data(as_text=True)
    assert denied_create.status_code == 403
    assert denied_update.status_code == 404
    assert denied_end.status_code == 404
    assert denied_delete.status_code == 404

    conn = sqlite3.connect(phase13_db)
    statuses = dict(conn.execute("SELECT id, status FROM assignments WHERE id IN (91403, 91503)").fetchall())
    foreign_count = conn.execute("SELECT COUNT(*) FROM assignments WHERE tenant_id = 2").fetchone()[0]
    conn.close()
    assert statuses == {91403: "ACTIVE", 91503: "ACTIVE"}
    assert foreign_count == 1


def test_hr_management_navigation_defaults_to_assignment_form_and_exposes_workspace_children(phase13_db):
    root = Path(__file__).resolve().parents[1]
    base = (root / "templates/dashboard/base.html").read_text(encoding="utf-8")
    binder = (root / "templates/dashboard/_hr_management_sidebar_children.html").read_text(encoding="utf-8")
    employees = (root / "templates/dashboard/admin_employees.html").read_text(encoding="utf-8")

    assert "url_for('admin.assignments', tab='assignment')" in base
    assert "url_for('admin.employees')" not in binder
    assert "url_for('admin.assignments', tab='assignment')" in binder
    assert "url_for('admin.rosters')" in binder
    assert 'aria-label="HR Management submenu"' in binder
    assert binder.count('class="nav-child-link') == 4
    assert "bulk_operations" not in binder
    assert '_hr_management_sidebar_children.html' not in employees


def test_employee_detail_has_six_data_tabs_and_inline_update_forms(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute("INSERT INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (2,'Other Tenant','other-tenant','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO departments (id,name,tenant_id,is_active,created_at) VALUES (99201,'Other Tenant Unit',2,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO job_levels (id,name,tenant_id,is_active,created_at) VALUES (99202,'Other Tenant Level',2,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO positions (id,name,tenant_id,is_active,created_at) VALUES (99203,'Other Tenant Position',2,1,CURRENT_TIMESTAMP)")
    conn.commit()
    conn.close()
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/employees/9131?tab=employment")
        update_response = client.get("/dashboard/admin/employees/9131?tab=update")
        invalid = client.get("/dashboard/admin/employees/9131?tab=unknown")
        missing = client.get("/dashboard/admin/employees/999999")

    html = response.get_data(as_text=True)
    invalid_html = invalid.get_data(as_text=True)
    assert response.status_code == 200
    assert html.count('data-employee-create-parent-tab="') == 6
    assert html.count('class="employee-create-parent-panel') == 6
    assert len(re.findall(r'<button[^>]+data-employee-create-child-tab="', html)) == 12
    assert html.count('class="tab-btn hr-binder-tab employee-create-parent-tab') == 6
    assert 'action="/dashboard/admin/employees/9131/update"' in html
    assert "Other Tenant Unit" not in html
    assert "Other Tenant Level" not in html
    assert "Other Tenant Position" not in html
    assert 'data-initial-tab="employment"' in html
    assert html.count('data-employee-recorded-data="') == 13
    assert "Data Tersimpan" in html
    assert 'data-csrf-token=' in html
    assert "employee_data_tab6_detail.js" not in html
    assert 'class="btn secondary employee-detail-update-action"' not in html
    assert html.count('class="btn secondary employee-detail-movement-action"') == 2
    assert 'id="employee-create-form"' in html
    assert '>Update</button>' in html
    assert '>Update Employee</button>' not in html
    assert 'data-employee-import-open' not in html
    update_html = update_response.get_data(as_text=True)
    assert update_response.status_code == 200
    assert 'data-initial-tab="personal"' in update_html
    assert 'action="/dashboard/admin/employees/9131/update"' in update_html
    assert '/dashboard/admin/employees/9131/edit' not in html
    assert all(label in html for label in (
        "Personal", "Employment", "Experience",
        "Payroll", "Legal", "Additional",
    ))
    assert "Employment " + "Information" not in html
    assert invalid.status_code == 200
    assert 'data-active-tab="personal"' in invalid_html
    assert missing.status_code == 404

    with app.test_client() as client:
        _login(client)
        legacy_documents = client.get("/dashboard/admin/employees/9131?tab=documents")
    assert legacy_documents.status_code == 200
    assert 'data-active-tab="additional-information"' in legacy_documents.get_data(as_text=True)


def test_employee_form_organization_resolvers_are_exact_tenant_and_never_create(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute("INSERT INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (2,'Resolver Tenant','resolver-tenant','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO departments (id,name,tenant_id,is_active,created_at) VALUES (99101,'Shared Unit',1,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO departments (id,name,tenant_id,is_active,created_at) VALUES (99201,'Shared Unit',2,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO job_levels (id,name,tenant_id,is_active,created_at) VALUES (99102,'Shared Level',1,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO job_levels (id,name,tenant_id,is_active,created_at) VALUES (99202,'Shared Level',2,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO positions (id,name,tenant_id,is_active,created_at) VALUES (99103,'Shared Position',1,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO positions (id,name,tenant_id,is_active,created_at) VALUES (99203,'Shared Position',2,1,CURRENT_TIMESTAMP)")
    conn.commit()
    before = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("departments", "job_levels", "positions")
    }

    assert presensi._resolve_department_id_by_name(conn, "Shared Unit", 1) == 99101
    assert presensi._resolve_job_level_id_by_name(conn, "Shared Level", 1) == 99102
    assert presensi._resolve_position_id_by_name(conn, "Shared Position", 1) == 99103
    assert presensi._resolve_department_id_by_name(conn, "New Unit", 1) is None
    assert presensi._resolve_job_level_id_by_name(conn, "New Level", 1) is None
    assert presensi._resolve_position_id_by_name(conn, "New Position", 1) is None
    after = {
        table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in ("departments", "job_levels", "positions")
    }
    conn.close()
    assert after == before


def test_employee_legacy_root_update_endpoint_syncs_canonical_detail(phase13_db):
    conn = sqlite3.connect(phase13_db)
    for table in (
        "employee_personal_profiles", "employee_addresses", "employee_employments",
        "employee_educations", "employee_payroll_finance_profiles", "employee_bank_accounts",
        "employee_additional_profiles", "employee_skills", "employee_languages",
    ):
        conn.execute(f"DELETE FROM {table} WHERE employee_id=9131")
    conn.execute(
        """INSERT INTO employee_personal_profiles (
               employee_id,gender,birth_place,birth_date,religion,blood_type,
               marital_status,nationality,personal_email,primary_phone,secondary_phone,
               national_id_number,tax_number,created_at)
             VALUES (9131,'female','Bandung','1992-03-04','islam','AB','married',
                     'Indonesia','canonical.personal@test.local','08135550001','08135550002',
                     '3273000000000001','099999999999999',CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO employee_addresses (
               employee_id,address_type,address_line,province,city,district,subdistrict,
               postal_code,is_primary,created_at)
             VALUES (9131,'registered','Jl Canonical Detail','Jawa Barat','Bandung',
                     'Coblong','Dago','40135',1,CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO employee_employments (
               employee_id,tenant_id,employee_number,employment_status,employment_type,
               join_date,work_email,work_phone,department_name,position_name,job_level_name,
               project_or_division_name,created_at)
             VALUES (9131,1,'EMP-13','active','permanent','2026-02-01',
                     'canonical.work@test.local','08135550003','Operations','Supervisor',
                     'Senior','Project Canonical',CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO employee_educations (
               employee_id,education_level,institution_name,major,graduation_year,notes,created_at)
             VALUES (9131,'bachelor','Universitas Canonical','Informatika',2014,
                     'Lulus detail',CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO employee_payroll_finance_profiles (
               employee_id,tax_number,ptkp_status,bpjs_health_number,
               bpjs_employment_number,created_at)
             VALUES (9131,'099999999999999','K/1','000111222333','998877665544',
                     CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO employee_bank_accounts (
               employee_id,bank_name,bank_branch,account_number,account_holder_name,
               is_primary,created_at)
             VALUES (9131,'Bank Canonical','Bandung','1234567890','Phase Thirteen',
                     1,CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO employee_additional_profiles (
               employee_id,shirt_size,shoe_size,height_cm,weight_kg,general_notes,created_at)
             VALUES (9131,'L','42',170,65,'Catatan canonical',CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        "INSERT INTO employee_skills (employee_id,skill_name,sort_order,created_at) VALUES (9131,'Python',1,CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO employee_languages (employee_id,language_name,sort_order,created_at) VALUES (9131,'English',1,CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO departments (id,tenant_id,unit_code,name,status,is_active,created_at) VALUES (91399,2,'CROSS-TENANT','Cross Tenant Secret','ACTIVE',1,CURRENT_TIMESTAMP)"
    )
    conn.commit()
    conn.close()

    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        detail = client.get("/dashboard/admin/employees/9131/personal")
        legacy_edit = client.get("/dashboard/admin/employees/9131/edit")

    assert detail.status_code == 200
    assert detail.get_json()["data"]["personal"]["personal_email"] == "canonical.personal@test.local"
    assert legacy_edit.status_code == 302
    assert legacy_edit.headers["Location"].endswith("/dashboard/admin/employees/9131")

    with app.test_client() as client:
        _login(client)
        saved = client.post(
            "/dashboard/admin/employees/9131/update",
            data={
                "csrf_token": "csrf-p13",
                "employee_number": "EMP-13",
                "name": "Phase Thirteen",
                "email": "synced.update@test.local",
                "phone": "08135550999",
                "address": "Jl Canonical Detail Updated",
                "gender": "female",
                "marital_status": "married",
                "birth_place": "Bandung",
                "birth_date": "1992-03-04",
                "religion": "islam",
                "blood_type": "AB",
                "nationality": "Indonesia",
                "is_active": "1",
            },
            follow_redirects=False,
        )
        detail_after_save = client.get("/dashboard/admin/employees/9131/personal")
        detail_page = client.get("/dashboard/admin/employees/9131?tab=education-experience")

    assert saved.status_code == 302
    assert saved.headers["Location"].endswith("/dashboard/admin/employees/9131")
    assert detail_after_save.status_code == 200
    personal_after_save = detail_after_save.get_json()["data"]["personal"]
    assert personal_after_save["personal_email"] == "synced.update@test.local"
    assert personal_after_save["primary_phone"] == "08135550999"
    detail_html = detail_page.get_data(as_text=True)
    assert detail_page.status_code == 200
    assert "Data Tersimpan" in detail_html
    assert "Universitas Canonical" in detail_html
    assert "Bank Canonical" in detail_html
    assert "Python" in detail_html
    assert "English" in detail_html


def test_employee_sidebar_defaults_to_list_without_duplicate_parent_navigation(phase13_db):
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        list_response = client.get("/dashboard/admin/employees")
        create_response = client.get("/dashboard/admin/employees/create")
    list_html = list_response.get_data(as_text=True)
    create_html = create_response.get_data(as_text=True)
    assert list_response.status_code == 200
    assert create_response.status_code == 200
    assert "Data Tersimpan" not in create_html
    assert 'data-employee-recorded-data="' not in create_html
    assert 'aria-label="Employee Management Parent Tabs"' not in list_html
    assert 'aria-label="Employee Management Parent Tabs"' not in create_html
    assert "Employee Management</h3>" not in list_html
    assert "Pilih employee dari daftar untuk membuka enam binder Employee Data." not in list_html
    assert 'href="/dashboard/admin/employees" aria-current="page"' in list_html
    assert 'href="/dashboard/admin/employees/create"' in list_html
    assert 'role="menuitem">Update</a>' not in list_html
    assert '/dashboard/admin/employees/9131/edit' not in list_html
    dashboard_css = (Path(__file__).resolve().parents[1] / "static" / "css" / "dashboard.css").read_text(encoding="utf-8")
    employee_create_css = (Path(__file__).resolve().parents[1] / "static" / "css" / "employee_data_tab6_detail.css").read_text(encoding="utf-8")
    detail_js = (Path(__file__).resolve().parents[1] / "static" / "js" / "employee_data_tab6_detail.js").read_text(encoding="utf-8")
    assert ".nav-disclosure.active > .nav-parent-button.active" not in dashboard_css
    assert "box-shadow: 0 4px 0 0 #d4af37" in dashboard_css
    assert ".nav-child-link[aria-current=\"page\"]" in dashboard_css
    assert "border-left:3px solid var(--accent)" in dashboard_css
    assert "border-left-color:#b7791f" in dashboard_css
    assert "background:linear-gradient(90deg, rgba(212,175,55,.22), rgba(180,83,9,.08))" in dashboard_css
    assert "color:#6f4300" in dashboard_css
    assert "#employee-create-form {\n  display: grid;\n  gap: 0;" in employee_create_css
    assert ".employee-create-child-tabs {\n  display: flex;\n  flex-wrap: wrap;" in employee_create_css
    assert ".employee-detail-actions {\n  display: flex;\n  flex-wrap: wrap;\n  align-items: center;" in employee_create_css
    assert ".employee-detail-movement-action {" in employee_create_css
    assert "height: 34px;\n  padding: 0 12px;" in employee_create_css
    assert "width: 220px;\n  min-width: 220px;\n  max-width: 100%;\n  flex: 0 0 220px;" in employee_create_css
    assert 'class="card hr-binder employee-create-binder"' in create_html
    assert 'aria-label="Add Employee Parent Tabs"' in create_html
    assert ">No. BPJS Kesehatan</label>" in create_html
    assert ">No. BPJS Ketenagakerjaan</label>" in create_html
    assert "Nomor BPJS Kesehatan</label>" not in create_html
    assert "Nomor BPJS Ketenagakerjaan</label>" not in create_html
    assert 'bpjs_health_number: "No. BPJS Kesehatan"' in detail_js
    assert 'bpjs_employment_number: "No. BPJS Ketenagakerjaan"' in detail_js
    assert 'class="hr-binder-panel employee-create-binder-panel"' in create_html
    assert create_html.count('data-employee-create-parent-tab="') == 6
    assert create_html.count('class="employee-create-parent-panel') == 6
    assert len(re.findall(r'<button[^>]+data-employee-create-child-tab="', create_html)) == 12
    assert create_html.count('data-employee-create-child-panel="') == 12
    assert "Employee " + "Core " + "7" not in create_html
    assert 'data-employee-create-parent-tab="' + 'documents"' not in create_html
    assert 'data-employee-create-parent-panel="' + 'documents"' not in create_html
    assert '<div>Tambah Pegawai</div>' not in create_html
    assert 'card-collapsible is-collapsed" id="add-employee"' not in create_html
    assert all(label in create_html for label in (
        "Personal", "Employment", "Experience",
        "Payroll", "Legal", "Additional",
    ))
    assert "Basic Information" in create_html
    assert "Employment Detail" in create_html
    assert "Reporting Structure" in create_html
    assert "Work Information" in create_html
    assert "Certification" in create_html
    assert "Physical" in create_html
    assert "Documents" in create_html
    assert 'name="document_row_key" value="0"' in create_html
    assert 'name="document_file_0"' in create_html
    assert 'data-employee-document-add' in create_html
    assert "Identity &amp; Address" not in create_html
    assert "Family Information" in create_html
    assert "Emergency Contact" in create_html
    assert "Employment " + "Information" not in create_html
    assert 'href="/dashboard/admin/employees/9131"' in list_html
    assert ">Detail</a>" in list_html


@pytest.mark.parametrize("create_mode", ["classic", "v2"])
def test_employee_create_syncs_visible_tab6_fields_to_service_tables(phase13_db, create_mode):
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
      _login(client)
      response = client.post(
          "/dashboard/admin/employees/create",
          data={
              "csrf_token": "csrf-p13",
              "nik": "EMP-SYNC-1",
              "employee_create_mode": create_mode,
              "name": "Sync Employee",
              "email": "sync.employee@test.local",
              "no_hp": "08129990001",
              "gender": "Laki-laki",
              "status_nikah": "Menikah",
              "address": "Jl Sync KTP",
              "site_id": "91302",
              "place_of_birth": "Jakarta",
              "date_of_birth": "1990-01-02",
              "religion": "Islam",
              "blood_type": "O",
              "province": "DKI Jakarta",
              "city": "Jakarta Selatan",
              "district": "Kebayoran",
              "village": "Gandaria",
              "postal_code": "12140",
              "ktp_number": "3174000000000101",
              "npwp_number": "099999999999991",
              "join_date": "2026-01-15",
              "employment_status": "active",
              "employment_type": "outsourced",
              "last_working_date": "",
              "exit_reason": "",
              "department_name": "Operations Sync",
              "position_name": "Security Sync",
              "job_level_name": "Level Sync",
              "project_or_division_name": "Project Sync",
              "education_level": "S1",
              "institution_name": "Universitas Sync",
              "major": "Teknik",
              "graduation_year": "2012",
              "certification_name": "Gada Pratama",
              "certification_year": "2020",
              "bank_name": "BCA",
              "bank_branch": "Kebayoran",
              "bank_account_number": "1234567890",
              "bank_account_name": "Sync Employee",
              "ptkp_status": "K/1",
              "kta_ownership_status": "Ada",
              "kta_expiry_date": "2027-12-31",
              "skck_status": "Valid",
              "skck_expiry_date": "2026-12-31",
              "sim_a_ownership_status": "Ada",
              "sim_a_expiry_date": "2028-01-01",
              "sim_c_ownership_status": "Ada",
              "sim_c_expiry_date": "2028-02-01",
              "bpjs_kesehatan_number": "0001234567890",
              "bpjs_tk_number": "1234567890123",
              "shirt_size": "L",
              "shoe_size": "42",
              "height_cm": "172",
              "weight_kg": "70",
              "notes": "KET sync",
              "emergency_contact_name": "Emergency Sync",
              "emergency_contact_phone": "08128880001",
              "emergency_contact_relation": "Istri",
              "document_row_key": ["0", "1"],
              "document_type_0": "ktp",
              "document_name_0": "KTP Digital",
              "document_number_0": "3174000000000101",
              "issued_date_0": "2020-01-01",
              "document_file_0": (io.BytesIO(b"%PDF-1.4\nKTP digital"), "ktp-digital.pdf"),
              "document_type_1": "certificate",
              "document_name_1": "Sertifikat Digital",
              "expiry_date_1": "2028-12-31",
              "document_file_1": (io.BytesIO(b"%PDF-1.4\nSertifikat digital"), "sertifikat.pdf"),
          },
          content_type="multipart/form-data",
          headers={"Accept": "application/json"} if create_mode == "v2" else {},
      )
    assert response.status_code == (200 if create_mode == "v2" else 302)
    if create_mode == "v2":
        assert response.json["ok"] is True
        assert response.json["redirect_url"].startswith("/dashboard/admin/employees/")

    conn = sqlite3.connect(phase13_db); conn.row_factory = sqlite3.Row
    employee = conn.execute("SELECT id, is_active FROM employees WHERE email=?", ("sync.employee@test.local",)).fetchone()
    assert employee is not None
    assert employee["is_active"] == 1
    employee_id = int(employee["id"])
    personal = conn.execute("SELECT * FROM employee_personal_profiles WHERE employee_id=?", (employee_id,)).fetchone()
    address = conn.execute("SELECT * FROM employee_addresses WHERE employee_id=?", (employee_id,)).fetchone()
    emergency = conn.execute("SELECT * FROM employee_emergency_contacts WHERE employee_id=?", (employee_id,)).fetchone()
    employment = conn.execute("SELECT * FROM employee_employments WHERE employee_id=?", (employee_id,)).fetchone()
    education = conn.execute("SELECT * FROM employee_educations WHERE employee_id=?", (employee_id,)).fetchone()
    certification = conn.execute("SELECT * FROM employee_certifications WHERE employee_id=?", (employee_id,)).fetchone()
    payroll = conn.execute("SELECT * FROM employee_payroll_finance_profiles WHERE employee_id=?", (employee_id,)).fetchone()
    bank = conn.execute("SELECT * FROM employee_bank_accounts WHERE employee_id=?", (employee_id,)).fetchone()
    additional = conn.execute("SELECT * FROM employee_additional_profiles WHERE employee_id=?", (employee_id,)).fetchone()
    compliance = {row["compliance_type"]: dict(row) for row in conn.execute("SELECT * FROM employee_compliance_records WHERE employee_id=?", (employee_id,)).fetchall()}
    documents = [dict(row) for row in conn.execute(
        "SELECT * FROM employee_documents WHERE employee_id=? ORDER BY id", (employee_id,)
    ).fetchall()]
    conn.close()

    assert personal["birth_place"] == "Jakarta"
    assert personal["gender"] == "male"
    assert personal["marital_status"] == "married"
    assert address["city"] == "Jakarta Selatan"
    assert emergency["full_name"] == "Emergency Sync"
    assert employment["employment_status"] == "active"
    assert employment["employment_type"] == "outsourced"
    assert employment["department_name"] == "Operations Sync"
    assert employment["position_name"] == "Security Sync"
    assert employment["job_level_name"] == "Level Sync"
    assert employment["project_or_division_name"] == "Project Sync"
    assert education["institution_name"] == "Universitas Sync"
    assert certification["certification_name"] == "Gada Pratama"
    assert certification["issue_date"] == "2020-01-01"
    assert payroll["ptkp_status"] == "K/1"
    assert payroll["bpjs_health_number"] == "0001234567890"
    assert bank["bank_branch"] == "Kebayoran"
    assert additional["shirt_size"] == "L"
    assert float(additional["height_cm"]) == 172
    assert {"ktp", "npwp", "bpjs_kesehatan", "bpjs_tk", "kta", "skck", "sim_a", "sim_c"} <= set(compliance)
    assert compliance["kta"]["expiry_date"] == "2027-12-31"
    assert compliance["sim_c"]["status"] == "valid"
    assert [item["document_type"] for item in documents] == ["ktp", "certificate"]
    assert [item["document_name"] for item in documents] == ["KTP Digital", "Sertifikat Digital"]
    assert all(os.path.exists(presensi._employee_document_storage_path(item["storage_key"])) for item in documents)


def test_employee_create_rejects_invalid_document_before_creating_employee(phase13_db):
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/create",
            data={
                "csrf_token": "csrf-p13",
                "nik": "EMP-DOC-BAD",
                "name": "Invalid Document Employee",
                "email": "invalid.document@test.local",
                "no_hp": "08129990009",
                "gender": "Laki-laki",
                "status_nikah": "Belum Menikah",
                "address": "Jl Invalid Document",
                "site_id": "91302",
                "document_row_key": "0",
                "document_type_0": "ktp",
                "document_name_0": "KTP Rusak",
                "document_file_0": (io.BytesIO(b"bukan PDF"), "ktp-rusak.pdf"),
            },
            content_type="multipart/form-data",
        )
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard/admin/employees/create")

    conn = sqlite3.connect(phase13_db)
    employee_count = conn.execute(
        "SELECT COUNT(*) FROM employees WHERE email=?", ("invalid.document@test.local",)
    ).fetchone()[0]
    document_count = conn.execute(
        "SELECT COUNT(*) FROM employee_documents WHERE document_name='KTP Rusak'"
    ).fetchone()[0]
    conn.close()
    assert employee_count == 0
    assert document_count == 0


def test_admin_employee_update_persists_position_to_detail_and_directory(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute(
        """INSERT INTO assignments (
               employee_user_id, employee_id, tenant_id, client_id, site_id,
               job_title, start_date, status, created_at
           ) VALUES (NULL, 9131, 1, 91301, 91302, 'Komandan Regu', date('now'), 'ACTIVE', CURRENT_TIMESTAMP)"""
    )
    conn.commit()
    conn.close()
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/9131/update",
            data={
                "csrf_token": "csrf-p13", "employee_number": "EMP-13",
                "name": "Phase Thirteen", "email": "employee13@test.local",
                "phone": "0813131313", "address": "Jl Test", "gender": "male",
                "marital_status": "single",
                "employment_status": "active", "employment_type": "permanent", "join_date": "2026-01-15",
                "position_name": "Komandan Regu",
            },
        )
        assert response.status_code == 302
        employment = sqlite3.connect(phase13_db)
        employment.row_factory = sqlite3.Row
        row = employment.execute(
            "SELECT position_name FROM employee_employments WHERE employee_id=9131"
        ).fetchone()
        employment.close()
        assert row["position_name"] == "Komandan Regu"
        detail = client.get("/dashboard/admin/employees/9131/employment")
        listing = client.get("/dashboard/admin/employees?q=Phase%20Thirteen")
        assert detail.get_json()["data"]["employment"]["position_name"] == "Komandan Regu"
        assert "Komandan Regu" in listing.get_data(as_text=True)
        assert "P13 Site" in listing.get_data(as_text=True)
        assert "15-01-2026" in listing.get_data(as_text=True)


def test_admin_employee_update_changes_linked_employee_login_identity(phase13_db):
    conn = sqlite3.connect(phase13_db)
    conn.execute(
        """INSERT INTO users (
               id,email,name,role,password_hash,is_active,tier,tenant_id,created_at
           ) VALUES (919,'employee13@test.local','Phase Thirteen','employee',
                     'hash',1,'enterprise',1,CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO assignments (
               employee_user_id,employee_id,tenant_id,client_id,site_id,
               start_date,status,created_at
           ) VALUES (919,9131,1,91301,91302,date('now'),'ACTIVE',CURRENT_TIMESTAMP)"""
    )
    conn.commit()
    conn.close()

    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/9131/update",
            data={
                "csrf_token": "csrf-p13", "employee_number": "EMP-13",
                "name": "Phase Thirteen Updated", "email": "employee13.updated@test.local",
                "phone": "0813131313", "address": "Jl Test", "gender": "male",
                "marital_status": "single", "employment_status": "active",
                "employment_type": "permanent", "join_date": "2026-01-15",
            },
        )
    assert response.status_code == 302

    conn = sqlite3.connect(phase13_db); conn.row_factory = sqlite3.Row
    employee = conn.execute("SELECT name, email FROM employees WHERE id=9131").fetchone()
    login = conn.execute("SELECT name, email, password_hash FROM users WHERE id=919").fetchone()
    old_login = conn.execute(
        "SELECT id FROM users WHERE email='employee13@test.local'"
    ).fetchone()
    conn.close()
    assert employee["name"] == "Phase Thirteen Updated"
    assert employee["email"] == "employee13.updated@test.local"
    assert login["name"] == "Phase Thirteen Updated"
    assert login["email"] == "employee13.updated@test.local"
    assert login["password_hash"] == "hash"
    assert old_login is None


def test_detail_update_rehydrates_internal_ho_workforce_scope(phase13_db):
    presensi._set_tenant_ho_attendance_enabled(1, True)
    ho_status = presensi._internal_ho_scope_status(1, create=True)
    assert ho_status["ready"] is True

    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.post(
            "/dashboard/admin/employees/9131/update",
            data={
                "csrf_token": "csrf-p13", "employee_number": "EMP-13",
                "name": "Phase Thirteen", "email": "employee13@test.local",
                "phone": "0813131313", "address": "Jl Test", "gender": "male",
                "marital_status": "single", "workforce_scope": "internal_ho",
            },
        )
        detail = client.get("/dashboard/admin/employees/9131")

    assert response.status_code == 302
    conn = sqlite3.connect(phase13_db); conn.row_factory = sqlite3.Row
    employee = conn.execute("SELECT site_id, client_id FROM employees WHERE id=9131").fetchone()
    conn.close()
    assert employee["site_id"] == ho_status["site"]["id"]
    assert employee["client_id"] == ho_status["client"]["id"]
    html = detail.get_data(as_text=True)
    assert detail.status_code == 200
    assert '<option value="internal_ho" selected' in html


def test_assignment_entry_reuses_provisioned_account_after_employee_email_change(phase13_db):
    from services.account_provisioning import ensure_employee_account_phase_k_schema

    conn = sqlite3.connect(phase13_db)
    ensure_employee_account_phase_k_schema(conn)
    conn.execute(
        """INSERT INTO users (
               id,email,name,role,password_hash,is_active,tier,tenant_id,created_at
           ) VALUES (920,'evi.old@test.local','Evi Test','employee',
                     'preserved-hash',1,'enterprise',1,CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        """INSERT INTO employee_account_provisionings (
               tenant_id,employee_id,user_id,status,credential_version,
               credential_issued_at,credential_expires_at,
               created_by_user_id,updated_by_user_id,created_at,updated_at
           ) VALUES (1,9131,920,'SETUP_PENDING',1,CURRENT_TIMESTAMP,
                     datetime('now','+72 hours'),913,913,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)"""
    )
    conn.execute(
        "UPDATE employees SET email='evi.new@test.local' WHERE id=9131"
    )
    conn.commit()
    conn.close()

    result = presensi._assign_employee_user_to_site_for_scope(
        None,
        employee_id=9131,
        email="evi.new@test.local",
        name="Evi Test Updated",
        site_id=91302,
        tenant_id=1,
        portal="phase13_test",
    )

    assert result["ok"] is True
    assert result["employee_user_id"] == 920
    assert result["created_user"] is False
    conn = sqlite3.connect(phase13_db); conn.row_factory = sqlite3.Row
    user = conn.execute(
        "SELECT email,name,password_hash FROM users WHERE id=920"
    ).fetchone()
    duplicate = conn.execute(
        "SELECT id FROM users WHERE email='evi.new@test.local' AND id<>920"
    ).fetchone()
    assignment = conn.execute(
        "SELECT employee_id,employee_user_id FROM assignments WHERE employee_id=9131 AND status='ACTIVE'"
    ).fetchone()
    conn.close()
    assert dict(user) == {
        "email": "evi.new@test.local",
        "name": "Evi Test Updated",
        "password_hash": "preserved-hash",
    }
    assert duplicate is None
    assert assignment["employee_user_id"] == 920
