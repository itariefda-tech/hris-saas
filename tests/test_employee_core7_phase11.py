import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import app as presensi


@pytest.fixture()
def phase11_db(tmp_path, monkeypatch):
    db_path = tmp_path / "phase11.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "phase11-secret")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("INSERT OR IGNORE INTO tenants (id,name,slug,organization_type,status,created_at) VALUES (1,'P11','p11','company','active',CURRENT_TIMESTAMP)")
    conn.execute("INSERT OR REPLACE INTO tenant_settings (tenant_id,timezone,locale,attendance_policy_json,payroll_policy_json,api_policy_json,module_preferences_json,company_profile_required,company_profile_completed,company_profile_completed_at,created_at,updated_at) VALUES (1,'Asia/Jakarta','id-ID','{}','{}','{}','{}',0,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users (id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES (911,'p11@test.local','P11 Admin','hr_superadmin','hash',1,'enterprise',1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employees (id,nik,name,email,no_hp,address,gender,status_nikah,is_active,created_at,tenant_id,employee_number) VALUES (9111,'EMP-11','Phase Eleven','employee@test.local','08123','Jl Test','Laki-laki','Belum Menikah',1,CURRENT_TIMESTAMP,1,'EMP-11')")
    presensi._ensure_employee_core7_phase10_schema(conn)
    conn.execute("UPDATE employee_personal_profiles SET gender='male',primary_phone='08123' WHERE employee_id=9111")
    conn.execute("UPDATE employee_addresses SET address_line='Jl Test',is_primary=1 WHERE employee_id=9111")
    conn.execute("INSERT OR IGNORE INTO employee_emergency_contacts (employee_id,full_name,relationship,phone_number,is_primary,created_at) VALUES (9111,'Contact','sibling','08124',1,CURRENT_TIMESTAMP)")
    conn.execute("UPDATE employee_employments SET employment_status='active',join_date='2025-01-01',position_id=1,department_id=1 WHERE employee_id=9111")
    conn.execute("INSERT INTO employee_contracts (employee_id,contract_number,contract_type,contract_status,start_date,end_date,is_active,created_at) VALUES (9111,'CTR-11','fixed_term','active','2025-01-01','2026-12-31',1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employee_educations (employee_id,education_level,institution_name,graduation_year,created_at) VALUES (9111,'bachelor','Universitas Test',2024,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employee_certifications (employee_id,certification_name,issue_date,created_at) VALUES (9111,'First Aid','2026-01-01',CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employee_compliance_records (employee_id,compliance_type,expiry_date,status,created_at) VALUES (9111,'kta',date('now','+30 days'),'verified',CURRENT_TIMESTAMP)")
    conn.commit()
    conn.close()
    return db_path


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {"id": 911, "email": "p11@test.local", "role": "hr_superadmin", "name": "P11 Admin", "tier": "enterprise", "tenant_id": 1}


def test_phase11_summary_is_actionable_and_aggregated(phase11_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/employees/9111/summary")
    data = response.get_json()["data"]
    assert response.status_code == 200
    assert data["completeness"] == {"percent": 57, "done": 4, "total": 7}
    assert {item["section"] for item in data["missing_required"]} == {"payroll_finance", "additional_information", "documents"}
    assert data["active_contract"]["contract_number"] == "CTR-11"
    assert data["latest_education"] == "Universitas Test"
    assert data["latest_certification"] == "First Aid"
    assert data["expiring_compliance"][0]["compliance_type"] == "kta"
    assert data["documents"] == {"total": 0, "verified": 0, "pending": 0}


def test_phase11_admin_ui_exposes_summary_without_raw_sensitive_fields(phase11_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/employees")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    assert 'data-summary-url=' in html
    assert 'data-core7-tab="summary-9111"' in html
    assert "Missing required data" in html
    assert "national_id_number" not in html.split('data-core7-panel="summary-9111"', 1)[1].split("</section>", 1)[0]
