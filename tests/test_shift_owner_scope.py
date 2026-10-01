import json
import sqlite3
from pathlib import Path

from werkzeug.datastructures import MultiDict

import app as presensi


def _owners(conn, tenant_id, suffix):
    client_id = int(conn.execute(
        """INSERT INTO clients(name,address,office_email,office_phone,pic_name,pic_title,pic_phone,tenant_id,is_active,created_at)
           VALUES(?, 'Address', ?, '021', 'PIC', 'Manager', '081', ?, 1, CURRENT_TIMESTAMP)""",
        (f"Client {suffix}", f"{suffix}@test.local", tenant_id),
    ).lastrowid)
    site_id = int(conn.execute(
        "INSERT INTO sites(client_id,name,is_active,tenant_id,created_at) VALUES(?,?,1,?,CURRENT_TIMESTAMP)",
        (client_id, f"Site {suffix}", tenant_id),
    ).lastrowid)
    employee_id = int(conn.execute(
        """INSERT INTO employees(nik,name,email,no_hp,address,gender,status_nikah,is_active,tenant_id,created_at)
           VALUES(?,?,?,'081','Address','M','single',1,?,CURRENT_TIMESTAMP)""",
        (f"EMP-{suffix}", f"Employee {suffix}", f"employee-{suffix}@test.local", tenant_id),
    ).lastrowid)
    conn.commit()
    return client_id, site_id, employee_id


def test_shift_scope_payload_keeps_clean_name_and_system_owner_marker(tmp_path, monkeypatch):
    db_path = tmp_path / "shift-scope.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    conn = presensi._db_connect()
    client_id, site_id, employee_id = _owners(conn, tenant_id, "scope")

    cases = (("CLIENT", "client_id", client_id, "CL"), ("SITE", "site_id", site_id, "ST"), ("EMPLOYEE", "employee_id", employee_id, "EM"))
    for scope_type, field, owner_id, marker in cases:
        payload, error = presensi._shift_payload_from_form(MultiDict({
            "name": "Shift Malam", "start_time": "22:00", "end_time": "06:00",
            "grace_minutes": "10", "minimum_work_minutes": "420", "is_active": "1",
            "scope_type": scope_type, field: str(owner_id),
        }), tenant_id)
        assert error is None
        assert payload["name"] == "Shift Malam"
        assert payload["scope_type"] == scope_type
        assert payload[field] == owner_id
        assert payload["code"] == "SM"
        assert payload.get("rules_json")
        rules = json.loads(payload["rules_json"])
        assert rules["scope_checksum"]
        assert rules["project_batch_tag"] == (f"PRJ-{owner_id}" if scope_type == "SITE" else f"SCP-{owner_id}")
        conn = presensi._db_connect()
        presensi._ensure_shift_workmode_payroll_schema(conn)
        presensi._validate_shift_scope_with_conn(conn, payload)
        conn.close()


def test_shift_scope_rejects_cross_tenant_owner(tmp_path, monkeypatch):
    db_path = tmp_path / "shift-scope-tenant.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    other = presensi._provision_tenant("Other Scope", presensi.TENANT_ORG_OUTSOURCING, slug="other-scope")
    conn = presensi._db_connect()
    _, foreign_site, _ = _owners(conn, other, "foreign")
    payload = {"tenant_id": tenant_id, "scope_type": "SITE", "site_id": foreign_site, "client_id": None, "employee_id": None}
    try:
        presensi._validate_shift_scope_with_conn(conn, payload)
    except ValueError as error:
        assert "tidak tersedia pada tenant" in str(error)
    else:
        raise AssertionError("cross-tenant Shift owner accepted")
    conn.close()


def test_shift_scope_route_renders_owner_and_allows_same_name_per_scope(tmp_path, monkeypatch):
    db_path = tmp_path / "shift-scope-route.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path)); monkeypatch.setenv("FLASK_SECRET", "scope-route")
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    presensi._init_db(); tenant_id = presensi._default_tenant_id()
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = presensi._db_connect(); client_id, site_id, _ = _owners(conn, tenant_id, "route")
    conn.execute("INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(9901,'scope.admin@test.local','Scope Admin','hr_superadmin','hash',1,'enterprise',?,CURRENT_TIMESTAMP)", (tenant_id,)); conn.commit(); conn.close()
    flask_app = presensi.create_app(); flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"]={"id":9901,"email":"scope.admin@test.local","name":"Scope Admin","role":"hr_superadmin","tier":"enterprise","tenant_id":tenant_id}; session["csrf_token"]="scope-csrf"
        common={"csrf_token":"scope-csrf","name":"Shift Malam","start_time":"22:00","end_time":"06:00","grace_minutes":"10","minimum_work_minutes":"420","is_active":"1"}
        assert client.post("/dashboard/admin/settings/shift-workmode/shifts/create", data={**common,"scope_type":"SITE","site_id":str(site_id)}).status_code==302
        assert client.post("/dashboard/admin/settings/shift-workmode/shifts/create", data={**common,"scope_type":"CLIENT","client_id":str(client_id)}).status_code==302
        page=client.get("/dashboard/admin/policies?tab=shift&shift_tab=shift-setup")
        html=page.get_data(as_text=True)
        assert page.status_code==200
        assert 'class="work-rules-form shift-master-form"' in html
        assert 'class="shift-scope-layout"' in html
        assert 'class="shift-scope-toggle-row"' in html
        assert 'class="shift-scope-name-row"' in html
        assert 'class="shift-scope-owner-row"' in html
        assert 'data-shift-owner-client' in html
        assert 'data-shift-owner-site' in html
        assert 'data-shift-owner-employee disabled' in html
        assert 'data-client-id=' in html
        assert 'const siteOpen = true;' in html
        assert 'const employeeOpen = scope === "EMPLOYEE" && Boolean(siteSelect?.value);' in html
        assert 'option.disabled = !matches;' in html
        assert 'option.style.display = matches ? "" : "none";' in html
        assert ".shift-master-form { display:grid; grid-template-columns:" in html
        assert ".shift-scope-layout { display:flex; align-items:flex-start;" in html
        assert ".shift-scope-toggle-row { flex:0 0 auto; }" in html
        assert ".shift-scope-name-row .label { text-align:left;" in html
        assert ".shift-scope-owner-row { display:contents; }" in html
        assert ".shift-master-form .form-row," in html
        assert ".shift-master-form .form-row > .label," in html
        assert ".shift-master-form { grid-template-columns:repeat(3, minmax(0, 1fr)); }" in html
        assert ".shift-master-form { grid-template-columns:1fr; }" in html
        assert 'name="shift_scope_ui_create" value="SITE" checked data-shift-scope-radio' in html
        assert '<option value="SITE" selected>Site</option>' in html
        assert '> Project</label>' in html and '> Employee</label>' in html
        shift_section = html.split('id="shift-setup"', 1)[1].split("{% elif", 1)[0] if "{% elif" in html else html.split('id="shift-setup"', 1)[1]
        assert "Site / Branch / Project" not in shift_section
        assert html.count("Shift Malam") >= 2
        assert "Client route" in html and "Site route" in html
        other_conn = presensi._db_connect()
        try:
            other_site = int(other_conn.execute(
                "INSERT INTO sites(client_id,name,is_active,tenant_id,created_at) "
                "VALUES(?, 'Other Filter Site', 1, ?, CURRENT_TIMESTAMP)",
                (client_id, tenant_id),
            ).lastrowid)
            other_conn.commit()
        finally:
            other_conn.close()
        presensi._create_shift("Pagi Reguler", "07:00", "15:00", 0,
                               tenant_id=tenant_id, code="PR", scope_type="SITE", site_id=other_site)
        filtered = client.get(f"/dashboard/admin/policies?tab=shift&shift_tab=shift-setup&site_id={site_id}")
        assert filtered.status_code == 200
        filtered_html = filtered.get_data(as_text=True)
        assert "Pagi Reguler" not in filtered_html
        assert "Shift Malam" in filtered_html
    conn=sqlite3.connect(db_path); rows=conn.execute("SELECT name,scope_type,client_id,site_id,code,rules_json FROM shifts WHERE name='Shift Malam' ORDER BY scope_type").fetchall(); conn.close()
    assert len(rows)==2 and {row[1] for row in rows}=={"CLIENT","SITE"}
    assert [row[4] for row in rows] == ["SM", "SM"]
    assert all(row[5] and "scope_checksum" in row[5] for row in rows)

def test_shift_employee_scope_options_use_active_assignment_site(tmp_path, monkeypatch):
    db_path = tmp_path / "shift-employee-options.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "shift-employee-options")
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = presensi._db_connect()
    client_id, site_id, employee_id = _owners(conn, tenant_id, "assigned")
    other_site_id = int(conn.execute(
        "INSERT INTO sites(client_id,name,is_active,tenant_id,created_at) VALUES(?,?,1,?,CURRENT_TIMESTAMP)",
        (client_id, "Other Site", tenant_id),
    ).lastrowid)
    employee_user_id = int(conn.execute(
        "INSERT INTO users(email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(?,?, 'employee','hash',1,'enterprise',?,CURRENT_TIMESTAMP)",
        ("employee-assigned@test.local", "Employee assigned", tenant_id),
    ).lastrowid)
    conn.execute(
        "UPDATE employees SET email=? WHERE id=?",
        ("employee-assigned@test.local", employee_id),
    )
    conn.execute(
        "INSERT INTO assignments(tenant_id,employee_user_id,employee_id,client_id,site_id,start_date,status,created_at) VALUES(?,?,?,?,?,date('now','-1 day'),'ACTIVE',CURRENT_TIMESTAMP)",
        (tenant_id, employee_user_id, employee_id, client_id, site_id),
    )
    conn.execute(
        "INSERT INTO users(id,email,name,role,password_hash,is_active,tier,tenant_id,created_at) VALUES(9902,'shift.options@test.local','Shift Options','hr_superadmin','hash',1,'enterprise',?,CURRENT_TIMESTAMP)",
        (tenant_id,),
    )
    conn.commit()
    conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": 9902, "email": "shift.options@test.local", "name": "Shift Options", "role": "hr_superadmin", "tier": "enterprise", "tenant_id": tenant_id}
        response = client.get("/dashboard/admin/policies?tab=shift&shift_tab=shift-setup")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert f'value="{employee_id}" data-client-id="{client_id}" data-site-id="{site_id}"' in html
    assert f'value="{employee_id}" data-client-id="{client_id}" data-site-id="{other_site_id}"' not in html


def test_shift_scope_migration_backfills_and_enforces_owner(tmp_path):
    migration = (Path(__file__).resolve().parents[1] / "migrations" / "20260904_shift_owner_scope.sql").read_text()
    db_path = tmp_path / "migration.db"; conn = sqlite3.connect(db_path)
    conn.executescript("""
      CREATE TABLE clients(id INTEGER PRIMARY KEY);
      CREATE TABLE sites(id INTEGER PRIMARY KEY);
      CREATE TABLE employees(id INTEGER PRIMARY KEY);
      CREATE TABLE shifts(id INTEGER PRIMARY KEY,tenant_id INTEGER,name TEXT,code TEXT,is_active INTEGER);
      CREATE TABLE site_shift_bindings(shift_id INTEGER,site_id INTEGER);
      CREATE TABLE employee_rosters(shift_id INTEGER,site_id INTEGER,employee_id INTEGER);
      INSERT INTO sites VALUES(7);
      INSERT INTO shifts VALUES(1,5,'Malam-PR','MALAM_PR',1);
      INSERT INTO employee_rosters VALUES(1,7,65);
    """)
    conn.executescript(migration)
    row = conn.execute("SELECT scope_type,site_id,name,code FROM shifts WHERE id=1").fetchone()
    assert row == ("SITE", 7, "Malam", "MALAM_ST_7")
    try:
        conn.execute("INSERT INTO shifts(id,tenant_id,name,code,is_active) VALUES(2,5,'Pagi','PAGI',1)")
    except sqlite3.IntegrityError as error:
        assert "exactly one owner" in str(error)
    else:
        raise AssertionError("unscoped tenant Shift accepted")
    conn.close()


def test_shift_scope_migration_rejects_ambiguous_evidence(tmp_path):
    migration = (Path(__file__).resolve().parents[1] / "migrations" / "20260904_shift_owner_scope.sql").read_text()
    conn = sqlite3.connect(tmp_path / "ambiguous.db")
    conn.executescript("""
      CREATE TABLE clients(id INTEGER PRIMARY KEY); CREATE TABLE sites(id INTEGER PRIMARY KEY);
      CREATE TABLE employees(id INTEGER PRIMARY KEY);
      CREATE TABLE shifts(id INTEGER PRIMARY KEY,tenant_id INTEGER,name TEXT,code TEXT,is_active INTEGER);
      CREATE TABLE site_shift_bindings(shift_id INTEGER,site_id INTEGER);
      CREATE TABLE employee_rosters(shift_id INTEGER,site_id INTEGER,employee_id INTEGER);
      INSERT INTO shifts VALUES(1,5,'Malam','MALAM',1);
      INSERT INTO employee_rosters VALUES(1,7,65),(1,8,66);
    """)
    try:
        conn.executescript(migration)
    except sqlite3.IntegrityError as error:
        assert "ambiguous or missing" in str(error)
    else:
        raise AssertionError("ambiguous Shift ownership was migrated")
    conn.close()
