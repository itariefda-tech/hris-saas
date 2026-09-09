import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi
from services.employee import EducationExperienceService, EmployeeDirectoryService, EmployeeValidationError
from services.organization import CertificateTypeService, OrganizationUnitService


@pytest.fixture()
def phase12_db(tmp_path, monkeypatch):
    path = tmp_path / "phase12.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(path))
    monkeypatch.setenv("FLASK_SECRET", "phase12-secret")
    presensi._init_db()
    conn = sqlite3.connect(path); conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (1,'P12','p12','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings (tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES (1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users (id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES (912,'p12@test.local','P12 Admin','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    for employee_id, number, name, phone in ((9121,'EMP-002','Beta User','081234567890'),(9122,'EMP-001','Alpha User','089999999999'),(9123,'EMP-003','Gamma User','087777777777')):
        conn.execute("INSERT INTO employees (id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at,tenant_id,employee_number) VALUES (?,?,?,?,?,'Jl Test','Laki-laki','Belum Menikah',1,CURRENT_TIMESTAMP,1,?)", (employee_id, number, name, f'{number.lower()}@test.local', phone, number))
    presensi._ensure_employee_core7_phase10_schema(conn)
    conn.execute("UPDATE employee_employments SET employment_status='active',department_id=10,position_id=20 WHERE employee_id IN (9121,9122)")
    conn.execute("UPDATE employee_employments SET employment_status='inactive',department_id=11,position_id=21 WHERE employee_id=9123")
    conn.execute("INSERT INTO employee_contracts (employee_id,contract_number,contract_status,end_date,is_active,created_at) VALUES (9122,'C-12','active',date('now','+20 days'),1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employee_compliance_records (employee_id,compliance_type,expiry_date,status,created_at) VALUES (9122,'kta',date('now','+15 days'),'verified',CURRENT_TIMESTAMP)")
    conn.commit(); conn.close()
    return path


def _actor():
    return {
        "id": 912,
        "role": "hr_superadmin",
        "tenant_id": 1,
        "permissions": {
            "manage_employees": True,
            "manage_employees_view": True,
            "organization.manage": True,
        },
    }


def test_certificate_master_drives_employee_dropdown_snapshot_and_filter(phase12_db):
    conn = sqlite3.connect(phase12_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_organization_structure_schema(conn)
        master = CertificateTypeService(conn).create_certificate_type(
            _actor(),
            {
                "certificate_code": "CERT-GP",
                "certificate_name": "Garda Pratama",
                "category": "SECURITY",
                "issuing_organization": "Polda Metro Jaya",
                "execution_date": "2026-01-10",
                "validity_type": "PERIOD",
                "validity_months": 36,
                "notes": "Sertifikat dasar keamanan",
            },
        )
        certification = EducationExperienceService(conn).upsert_record(
            _actor(), 9122, "certification",
            {"certificate_type_id": master["id"], "certificate_number": "GP-001"},
        )
        conn.execute(
            """
            INSERT INTO employee_certifications (
                employee_id, certification_name, certificate_number, created_at
            ) VALUES (9121, 'Garda Pratama', 'LEGACY-GP-001', CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
        result = EmployeeDirectoryService(conn).search(
            _actor(), tenant_id=1,
            filters={"certificate_type_id": str(master["id"])},
        )
    finally:
        conn.close()

    assert certification["certification_name"] == "Garda Pratama"
    assert certification["issuing_organization"] == "Polda Metro Jaya"
    assert certification["issue_date"] == "2026-01-10"
    assert certification["expiry_date"] == "2029-01-10"
    assert result["total"] == 2
    assert {item["id"] for item in result["items"]} == {9121, 9122}


def test_certificate_master_is_tenant_scoped_and_rendered_last_in_organization(phase12_db):
    conn = sqlite3.connect(phase12_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_organization_structure_schema(conn)
        master = CertificateTypeService(conn).create_certificate_type(
            _actor(),
            {
                "certificate_code": "ENG-B1",
                "certificate_name": "English B1",
                "category": "LANGUAGE",
                "validity_type": "LIFETIME",
            },
        )
        conn.execute("INSERT OR IGNORE INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (2,'Other','other','company','active',CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO employees (id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at,tenant_id,employee_number) VALUES (9199,'OTHER','Other Employee','other@test.local','081','Jl','Laki-laki','Belum Menikah',1,CURRENT_TIMESTAMP,2,'OTHER')")
        presensi._ensure_employee_core7_phase10_schema(conn)
        conn.commit()
        with pytest.raises(EmployeeValidationError):
            EducationExperienceService(conn).upsert_record(
                {"id": 999, "role": "hr_superadmin", "tenant_id": 2},
                9199, "certification", {"certificate_type_id": master["id"]},
            )
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        create_response = client.post(
            "/admin/organization/structure/certificates",
            json={
                "certificate_code": "ENG-C1",
                "certificate_name": "English C1",
                "category": "LANGUAGE",
                "validity_type": "LIFETIME",
            },
            headers={"X-CSRF-Token": "csrf-p12"},
        )
        organization_page = client.get("/dashboard/admin/organization-structure")
        employee_page = client.get(f"/dashboard/admin/employees?certificate_type_id={master['id']}")
        employee_detail = client.get("/dashboard/admin/employees/9122?tab=education-experience")
    organization_html = organization_page.get_data(as_text=True)
    assert create_response.status_code == 201, create_response.get_data(as_text=True)
    assert organization_page.status_code == 200, organization_html
    assert organization_html.index('data-org-tab-target="org-chart"') < organization_html.index('data-org-tab-target="org-certificates"')
    assert "Master Sertifikat" in organization_html
    assert employee_page.status_code == 200
    assert "Sertifikat" in employee_page.get_data(as_text=True)
    assert employee_detail.status_code == 200
    employee_detail_html = employee_detail.get_data(as_text=True)
    assert '"certificate_code": "ENG-B1"' in employee_detail_html
    assert '"certificate_name": "English B1"' in employee_detail_html


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {"id":912,"email":"p12@test.local","role":"hr_superadmin","name":"P12 Admin","tier":"enterprise","tenant_id":1}
        session["csrf_token"] = "csrf-p12"


def test_phase12_combined_filters_sort_and_server_pagination(phase12_db):
    conn = sqlite3.connect(phase12_db); conn.row_factory = sqlite3.Row
    result = EmployeeDirectoryService(conn).search(_actor(), tenant_id=1, filters={"status":"active","department_id":"10","compliance_expiry_days":"30","sort":"employee_number","direction":"asc"}, page=1, per_page=1)
    conn.close()
    assert result["total"] == 1
    assert result["items"][0]["directory_employee_number"] == "EMP-001"
    assert result["page"] == 1 and result["per_page"] == 1


def test_directory_project_filter_uses_unique_current_assignment_site(phase12_db):
    conn = sqlite3.connect(phase12_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO clients (id,tenant_id,name,address,office_email,office_phone,pic_name,pic_title,pic_phone,created_at)
            VALUES (1201,1,'Assignment Client','Jl Assignment','assignment.client@test.local','021','PIC','HR','0812',CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            "INSERT INTO sites (id,tenant_id,client_id,name,address,created_at) VALUES (1202,1,1201,'Assignment Site','Jl Assignment',CURRENT_TIMESTAMP)"
        )
        conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(913,'emp2@test.local','Employee Two','employee','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
        conn.execute(
            """INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,site_id,job_title,start_date,status,created_at)
               VALUES (1204,1,9121,913,1202,'Supervisor',date('now','-1 day'),'ACTIVE',CURRENT_TIMESTAMP)"""
        )
        conn.execute(
            """
            INSERT INTO assignments (id,tenant_id,employee_id,employee_user_id,site_id,job_title,start_date,status,created_at)
            VALUES (1203,1,9122,912,1202,'Security Officer',date('now','-1 day'),'ACTIVE',CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
        result = EmployeeDirectoryService(conn).search(
            _actor(), tenant_id=1,
            filters={"site_id": "1202", "sort": "name", "direction": "asc"},
        )
    finally:
        conn.close()

    assert result["total"] == 2
    assert {item["id"] for item in result["items"]} == {9121, 9122}

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        page = client.get("/dashboard/admin/employees?site_id=1202")
        export = client.get("/dashboard/admin/employees/export.csv?site_id=1202")
    page_html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert export.status_code == 200
    assert "Semua Project" in page_html
    assert page_html.count('<option value="1202"') == 1
    assert ">Assignment Site</option>" in page_html
    assert "Alpha User" in page_html
    assert "Beta User" in page_html


def test_directory_department_name_follows_tenant_scoped_structure_unit_rename(phase12_db):
    """The Employee Directory projects the canonical Unit name, not a stale employment snapshot."""
    conn = sqlite3.connect(phase12_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_organization_structure_schema(conn)
        unit = OrganizationUnitService(conn).create_unit(
            _actor(),
            {"unit_code": "AREA-01", "unit_name": "AREA-01", "unit_type": "DEPARTMENT"},
        )
        conn.execute(
            """
            UPDATE employee_employments
            SET department_id=?, organization_unit_id=?, department_name='AREA-01'
            WHERE employee_id=9122
            """,
            (unit["id"], unit["id"]),
        )
        OrganizationUnitService(conn).update_unit(
            _actor(), unit["id"], {"unit_name": "Operational Security 1"},
        )
        conn.commit()

        result = EmployeeDirectoryService(conn).search(
            _actor(), tenant_id=1,
            filters={"q": "Alpha", "sort": "name", "direction": "asc"},
        )
    finally:
        conn.close()

    assert result["total"] == 1
    assert result["items"][0]["directory_department_id"] == unit["id"]
    assert result["items"][0]["directory_department_name"] == "Operational Security 1"

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        listing = client.get("/dashboard/admin/employees?q=Alpha")
    assert listing.status_code == 200
    assert "Operational Security 1" in listing.get_data(as_text=True)


def test_phase12_ui_and_exports_are_masked_and_audited(phase12_db):
    app = presensi.create_app(); app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        page = client.get("/dashboard/admin/employees?q=Alpha&status=active&sort=employee_number")
        csv_response = client.get("/dashboard/admin/employees/export.csv?q=Alpha")
        xlsx_response = client.get("/dashboard/admin/employees/export.xlsx?q=Alpha")
    assert page.status_code == 200
    page_html = page.get_data(as_text=True)
    assert "Alpha User" in page_html
    assert "Export Employee" in page_html
    assert ">CSV</a>" in page_html
    assert ">XLSX</a>" in page_html
    assert "/dashboard/admin/employees/export.csv?q=Alpha" in page_html
    assert "/dashboard/admin/employees/export.xlsx?q=Alpha" in page_html
    assert csv_response.status_code == 200
    assert "089999999999" not in csv_response.get_data(as_text=True)
    assert "********9999" in csv_response.get_data(as_text=True)
    assert xlsx_response.status_code == 200 and xlsx_response.data.startswith(b"PK")
    conn = sqlite3.connect(phase12_db); conn.row_factory = sqlite3.Row
    audit_count = conn.execute("SELECT COUNT(*) FROM audit_logs WHERE action='employee_export'").fetchone()[0]
    conn.close()
    assert audit_count == 2
