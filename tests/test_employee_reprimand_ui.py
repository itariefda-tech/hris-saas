import sqlite3

import app as presensi


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 901,
            "email": "admin@test.local",
            "role": "hr_superadmin",
            "name": "Admin",
            "tier": "enterprise",
            "tenant_id": 1,
        }
        session["csrf_token"] = "csrf-reprimand"


def test_reprimand_ui_and_transaction(tmp_path, monkeypatch):
    db_path = tmp_path / "reprimand.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "reprimand-secret")
    presensi._init_db()
    conn = presensi._db_connect()
    conn.execute("INSERT INTO tenants(id,name,slug,status,created_at) VALUES(902,'Tenant B','tenant-b','active',CURRENT_TIMESTAMP)")
    conn.execute("UPDATE tenant_settings SET company_profile_required=0, company_profile_completed=1 WHERE tenant_id=1")
    conn.execute("INSERT OR REPLACE INTO tenant_modules(tenant_id,module_key,source,is_enabled,created_at,updated_at) VALUES(1,'employee_management','test',1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tenant_id,created_at) VALUES(901,'admin@test.local','Admin','hr_superadmin','hash',1,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employees(id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,is_active,tenant_id,created_at) VALUES(910,'EMP-10','EMP-10','Employee Ten','Employee Ten','ten@test.local','0810','Address','male','single',1,1,CURRENT_TIMESTAMP)")
    conn.execute("INSERT INTO employees(id,nik,employee_number,name,full_name,email,no_hp,address,gender,status_nikah,is_active,tenant_id,created_at) VALUES(920,'EMP-20','EMP-20','Foreign Employee','Foreign Employee','foreign@test.local','0820','Address','male','single',1,902,CURRENT_TIMESTAMP)")
    presensi._ensure_employee_movement_status_rehire_schema(conn)
    conn.commit(); conn.close()

    flask_app = presensi.create_app(); flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login(client)
        page = client.get("/dashboard/admin/employees/movement-status?movement_section=reprimand")
        html = page.get_data(as_text=True)
        assert page.status_code == 200
        assert "Reprimand · Surat Peringatan" in html
        assert '<span class="hr-binder-tab__index">03</span>' in html
        assert '<span class="hr-binder-tab__label">Reprimand</span>' in html
        assert '<span class="hr-binder-tab__index">04</span>' in html
        assert '<span class="hr-binder-tab__label">Employee Exit</span>' in html
        assert '<span class="hr-binder-tab__index">05</span>' in html
        assert '<span class="hr-binder-tab__label">Rehire</span>' in html
        assert all(value in html for value in ("SP 1", "SP 2", "SP 3", "Surat Peringatan Awal dan Terakhir"))

        created = client.post("/dashboard/admin/employees/reprimands", data={
            "csrf_token": "csrf-reprimand", "employee_id": "910", "reprimand_type": "SP1",
            "incident_date": "2026-09-01", "issue_date": "2026-09-04", "effective_until": "2026-12-04",
            "violation_summary": "Tidak mengikuti prosedur operasional.",
            "corrective_action": "Mengikuti briefing dan prosedur kerja.",
            "issuer_name": "HR Manager", "issuer_title": "Human Resources Manager", "status": "ISSUED",
        })
        denied = client.post("/dashboard/admin/employees/reprimands", data={
            "csrf_token": "csrf-reprimand", "employee_id": "920", "reprimand_type": "SP2",
            "incident_date": "2026-09-01", "issue_date": "2026-09-04",
            "violation_summary": "Foreign", "corrective_action": "Foreign",
            "issuer_name": "HR", "issuer_title": "Manager", "status": "ISSUED",
        })
        assert created.status_code == denied.status_code == 302

    conn = sqlite3.connect(db_path); conn.row_factory = sqlite3.Row
    rows = [dict(row) for row in conn.execute("SELECT employee_id,letter_number,reprimand_type,status FROM employee_reprimands")]
    conn.close()
    assert rows == [{"employee_id": 910, "letter_number": "SP/2026/00001", "reprimand_type": "SP1", "status": "ISSUED"}]
