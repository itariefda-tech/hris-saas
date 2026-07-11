import io
import os
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi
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
    conn.execute("INSERT INTO employees (id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at,tenant_id,employee_number) VALUES (9131,'EMP-13','Phase Thirteen','employee13@test.local','0813131313','Jl Test','Laki-laki','Belum Menikah',1,CURRENT_TIMESTAMP,1,'EMP-13')")
    presensi._ensure_employee_core7_phase10_schema(conn)
    presensi._ensure_employee_core7_phase10_schema(conn)
    conn.commit(); conn.close()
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
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'aria-label="Filter pegawai"' in html
    assert 'aria-label="Cari employee"' in html
    assert "@media (max-width: 720px)" in html
