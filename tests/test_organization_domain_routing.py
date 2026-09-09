from pathlib import Path
import sqlite3

import app as presensi
import pytest


@pytest.fixture()
def organization_client_optional_db(tmp_path, monkeypatch):
    db_path = tmp_path / "organization-client-optional.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(
        presensi,
        "_company_profile_onboarding_gate_denial",
        lambda *_args, **_kwargs: None,
    )
    monkeypatch.setenv("FLASK_SECRET", "organization-client-optional-secret")
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE tenants SET organization_type='outsourcing_workforce' WHERE id=?",
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (
                99001, 'client-form.admin@example.test', 'Client Form Admin',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, CURRENT_TIMESTAMP
            )
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    return db_path, tenant_id


def _login_client_form_admin(client, tenant_id):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 99001,
            "email": "client-form.admin@example.test",
            "name": "Client Form Admin",
            "role": "hr_superadmin",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        session["csrf_token"] = "csrf-client-form-optional"


def test_organization_blueprint_contract_and_legacy_aliases(tmp_path, monkeypatch):
    monkeypatch.setattr(presensi, "DB_PATH", str(tmp_path / "organization_domain.db"))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-organization-domain")
    flask_app = presensi.create_app()
    rules = {(rule.endpoint, rule.rule) for rule in flask_app.url_map.iter_rules()}

    assert {
        ("organization.company", "/admin/organization/company"),
        ("organization.clients", "/admin/organization/clients"),
        ("organization.locations", "/admin/organization/locations"),
        ("organization.structure", "/admin/organization/structure"),
    } <= rules
    assert {
        ("admin.company_profile_settings", "/dashboard/admin/settings/company-profile"),
        ("admin.clients", "/dashboard/admin/clients"),
        ("admin.sites", "/dashboard/admin/sites"),
        ("admin.organization_structure_page", "/dashboard/admin/organization-structure"),
    } <= rules


def test_organization_permission_aliases_match_existing_contracts():
    assert presensi._permission_for_admin_endpoint("organization.clients") == "manage_clients_view"
    assert presensi._permission_for_admin_endpoint("organization.clients_create") == "manage_clients_add"
    assert presensi._permission_for_admin_endpoint("organization.locations") == "manage_site"
    assert presensi._permission_for_admin_endpoint("organization.structure") == "manage_employees_view"
    assert presensi._permission_for_admin_endpoint("organization.structure_units_create") == "manage_employees_actions"


def test_organization_templates_use_canonical_namespace():
    root = Path(presensi.__file__).resolve().parent
    template_root = root / "templates" / "organization"
    expected = {
        template_root / "_tabs.html",
        template_root / "company" / "index.html",
        template_root / "clients" / "index.html",
        template_root / "clients" / "profile.html",
        template_root / "locations" / "index.html",
        template_root / "structure" / "index.html",
    }
    assert all(path.is_file() for path in expected)

    source = "\n".join(path.read_text(encoding="utf-8") for path in expected)
    assert "url_for('organization.company')" in source
    assert "url_for('organization.clients'" in source
    assert "url_for('organization.locations'" in source
    assert "url_for('admin.clients')" not in source
    assert "url_for('admin.sites')" not in source


def test_site_form_delegates_dashboard_pic_access_to_client_profile():
    root = Path(presensi.__file__).resolve().parent
    site_template = (root / "templates/organization/locations/index.html").read_text(encoding="utf-8")
    client_template = (root / "templates/organization/clients/profile.html").read_text(encoding="utf-8")

    assert 'name="pic_name"' not in site_template
    assert 'name="pic_email"' not in site_template
    assert "Akses PIC Dashboard Client dikelola dari profil Client" in site_template
    assert 'name="site_ids"' in client_template
    assert "organization.client_contacts_sites" in client_template


def test_client_pic_can_be_mapped_to_multiple_sites_and_switch_dashboard_scope(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    client_id = presensi._create_client(
        name="Client Multi Site",
        legal_name=None,
        address="",
        office_email="",
        office_phone="",
        pic_name="",
        pic_title="",
        pic_phone="",
        notes=None,
        tenant_id=tenant_id,
    )
    site_ids = [
        presensi._create_site(
            client_id=client_id,
            name=site_name,
            latitude=-6.2,
            longitude=106.8,
            radius_meters=100,
            notes=None,
            timezone="Asia/Jakarta",
            work_mode=None,
            tenant_id=tenant_id,
        )
        for site_name in ("Site S1", "Site S2")
    ]
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login_client_form_admin(client, tenant_id)
        created = client.post(
            f"/admin/organization/clients/{client_id}/contacts/create",
            data={
                "csrf_token": "csrf-client-form-optional",
                "contact_type": "OPERATIONAL",
                "name": "PIC A",
                "email": "pic.a.multi@example.test",
                "site_ids": [str(site_id) for site_id in site_ids],
            },
        )

    assert created.status_code == 302
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    pic = dict(conn.execute(
        "SELECT id, client_id, site_id, must_change_password FROM users WHERE email = ?",
        ("pic.a.multi@example.test",),
    ).fetchone())
    mappings = [
        tuple(row)
        for row in conn.execute(
            "SELECT client_id, site_id FROM client_user_sites WHERE user_id = ? ORDER BY site_id",
            (pic["id"],),
        ).fetchall()
    ]
    conn.close()
    assert mappings == [(client_id, site_ids[0]), (client_id, site_ids[1])]
    assert pic["site_id"] == site_ids[0]
    assert pic["must_change_password"] == 1

    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {
                "id": pic["id"],
                "email": "pic.a.multi@example.test",
                "name": "PIC A",
                "role": "client_admin",
                "client_id": client_id,
                "site_id": site_ids[0],
                "tenant_id": tenant_id,
            }
        switched = client.get(f"/dashboard/client?site_id={site_ids[1]}")
        with client.session_transaction() as session:
            selected_site_id = session.get("client_active_site_id")

    assert switched.status_code == 200
    assert "Site S1" in switched.get_data(as_text=True)
    assert "Site S2" in switched.get_data(as_text=True)
    assert selected_site_id == site_ids[1]


def test_client_pic_access_migration_consolidates_legacy_site_pic(tmp_path):
    db_path = tmp_path / "legacy-client-pic.db"
    conn = sqlite3.connect(db_path)
    conn.executescript(
        """
        CREATE TABLE clients (id INTEGER PRIMARY KEY, name TEXT);
        CREATE TABLE sites (
            id INTEGER PRIMARY KEY, client_id INTEGER, name TEXT,
            pic_name TEXT, pic_email TEXT
        );
        CREATE TABLE users (
            id INTEGER PRIMARY KEY, email TEXT, role TEXT,
            client_id INTEGER, site_id INTEGER
        );
        CREATE TABLE client_contacts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, client_id INTEGER NOT NULL,
            contact_type TEXT NOT NULL, name TEXT NOT NULL, title TEXT,
            phone TEXT, email TEXT, is_primary INTEGER DEFAULT 0, notes TEXT,
            created_at TEXT, updated_at TEXT
        );
        INSERT INTO clients VALUES (10, 'Legacy Client');
        INSERT INTO sites VALUES
            (101, 10, 'S1', 'PIC Legacy', 'pic.legacy@example.test'),
            (102, 10, 'S2', 'PIC Legacy', 'pic.legacy@example.test');
        INSERT INTO users VALUES
            (201, 'pic.legacy@example.test', 'client_admin', 10, 101);
        """
    )
    migration = (
        Path(presensi.__file__).resolve().parent
        / "migrations/20260909_client_pic_site_access.sql"
    ).read_text(encoding="utf-8")
    conn.executescript(migration)
    contact = conn.execute(
        "SELECT client_id, email, user_id FROM client_contacts"
    ).fetchall()
    mappings = conn.execute(
        "SELECT user_id, client_id, site_id FROM client_user_sites ORDER BY site_id"
    ).fetchall()
    conn.close()

    assert contact == [(10, "pic.legacy@example.test", 201)]
    assert mappings == [(201, 10, 101), (201, 10, 102)]


def test_company_profile_light_kpis_use_the_shared_gold_cream_palette():
    root = Path(presensi.__file__).resolve().parent
    source = (root / "templates" / "organization" / "company" / "index.html").read_text(encoding="utf-8")

    assert 'html[data-theme="light"] .company-profile-kpi-grid .kpi-card' in source
    assert "rgba(217,161,44,.22)" in source
    assert "rgba(255,250,235,.98)" in source


def test_client_form_requires_only_client_name_and_client_is_available_for_site(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login_client_form_admin(client, tenant_id)
        form = client.get("/admin/organization/clients?tab=add-client")
        created = client.post(
            "/admin/organization/clients/create",
            data={
                "csrf_token": "csrf-client-form-optional",
                "client_name": "Project Baru",
            },
            follow_redirects=False,
        )
        missing_name = client.post(
            "/admin/organization/clients/create",
            data={"csrf_token": "csrf-client-form-optional", "client_name": ""},
            follow_redirects=False,
        )

    html = form.get_data(as_text=True)
    assert form.status_code == 200
    assert 'name="client_name"' in html
    assert 'name="client_name" placeholder="Contoh: PT Sinar Berkah" required' in html
    for field in (
        "legal_name", "address", "office_email", "office_phone",
        "pic_name", "pic_title", "pic_phone", "notes",
    ):
        field_markup = html.split(f'name="{field}"', 1)[1].split(">", 1)[0]
        assert "required" not in field_markup
    assert created.status_code == 302
    assert "tab=clients" in created.headers["Location"]
    assert missing_name.status_code == 302
    assert "tab=add-client" in missing_name.headers["Location"]
    site_client_options = presensi._list_clients_for_tenant(tenant_id)
    assert "Project Baru" in {row["name"] for row in site_client_options}

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        row = dict(
            conn.execute(
                """
                SELECT id,name,legal_name,address,office_email,office_phone,
                       pic_name,pic_title,pic_phone,notes,tenant_id,is_active
                FROM clients WHERE name='Project Baru'
                """
            ).fetchone()
        )
        client_count = conn.execute(
            "SELECT COUNT(*) FROM clients WHERE tenant_id=? AND scope_type='customer'",
            (tenant_id,),
        ).fetchone()[0]
    finally:
        conn.close()
    assert row["tenant_id"] == tenant_id
    assert client_count == 1
    assert row["is_active"] == 1
    assert row["legal_name"] is None
    assert row["notes"] is None
    assert all(
        row[field] == ""
        for field in ("address", "office_email", "office_phone", "pic_name", "pic_title", "pic_phone")
    )


def test_client_update_can_clear_optional_fields_but_not_client_name(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    client_id = presensi._create_client(
        name="Client Lengkap",
        legal_name="PT Client Lengkap",
        address="Jakarta",
        office_email="office@example.test",
        office_phone="021",
        pic_name="PIC",
        pic_title="HRD",
        pic_phone="0811",
        notes="Catatan",
        tenant_id=tenant_id,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login_client_form_admin(client, tenant_id)
        updated = client.post(
            f"/admin/organization/clients/{client_id}/update",
            data={
                "csrf_token": "csrf-client-form-optional",
                "client_name": "Client Ringkas",
                "is_active": "1",
            },
            follow_redirects=False,
        )
        rejected = client.post(
            f"/admin/organization/clients/{client_id}/update",
            data={
                "csrf_token": "csrf-client-form-optional",
                "client_name": "",
                "is_active": "1",
            },
            follow_redirects=False,
        )

    assert updated.status_code == 302
    assert rejected.status_code == 302
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        row = dict(conn.execute("SELECT * FROM clients WHERE id=?", (client_id,)).fetchone())
    finally:
        conn.close()
    assert row["name"] == "Client Ringkas"
    assert row["legal_name"] is None
    assert row["notes"] is None
    assert all(
        row[field] == ""
        for field in ("address", "office_email", "office_phone", "pic_name", "pic_title", "pic_phone")
    )


def test_site_edit_persists_client_and_revokes_legacy_pic_access_for_the_old_client(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    conn = presensi._db_connect()
    try:
        client_ids = []
        for name in ("Client Lama", "Client Baru"):
            cursor = conn.execute(
                """INSERT INTO clients(name,address,office_email,office_phone,pic_name,pic_title,pic_phone,tenant_id,is_active,created_at)
                   VALUES(?,'Address','office@example.test','021','PIC','Manager','081',?,1,CURRENT_TIMESTAMP)""",
                (name, tenant_id),
            )
            client_ids.append(int(cursor.lastrowid))
        old_client_id, new_client_id = client_ids
        site_id = int(conn.execute(
            """INSERT INTO sites(client_id,client_name,name,timezone,latitude,longitude,radius_meters,pic_name,pic_email,is_active,tenant_id,created_at)
               VALUES(?,?,'Site Transfer','Asia/Jakarta',-6.2,106.8,100,'Site PIC','site.pic@example.test',1,?,CURRENT_TIMESTAMP)""",
            (old_client_id, "Client Lama", tenant_id),
        ).lastrowid)
        conn.execute(
            """INSERT INTO users(email,name,role,password_hash,is_active,client_id,site_id,tenant_id,created_at)
               VALUES('site.pic@example.test','Site PIC','client_admin','hash',1,?,?,?,CURRENT_TIMESTAMP)""",
            (old_client_id, site_id, tenant_id),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app(); flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login_client_form_admin(client, tenant_id)
        response = client.post(
            f"/admin/organization/locations/{site_id}/update",
            data={
                "csrf_token": "csrf-client-form-optional",
                "client_id": str(new_client_id),
                "name": "Site Transfer",
                "timezone": "Asia/Jakarta",
                "latitude": "-6.2",
                "longitude": "106.8",
                "radius_meters": "100",
                "pic_name": "Site PIC",
                "pic_email": "site.pic@example.test",
                },
            )
        with client.session_transaction() as session:
            messages = [message for _category, message in session.get("_flashes", [])]
    assert response.status_code == 302
    conn = sqlite3.connect(db_path); conn.row_factory = sqlite3.Row
    site = dict(conn.execute("SELECT client_id,client_name FROM sites WHERE id=?", (site_id,)).fetchone())
    coordinator = dict(conn.execute("SELECT client_id,site_id FROM users WHERE email='site.pic@example.test'").fetchone())
    conn.close()
    assert site == {"client_id": new_client_id, "client_name": "Client Baru"}, messages
    assert coordinator == {"client_id": old_client_id, "site_id": None}

    conn = sqlite3.connect(db_path)
    foreign_client_id = int(conn.execute(
        """INSERT INTO clients(name,address,office_email,office_phone,pic_name,pic_title,pic_phone,tenant_id,is_active,created_at)
           VALUES('Foreign Client','Address','foreign@example.test','021','PIC','Manager','081',902,1,CURRENT_TIMESTAMP)"""
    ).lastrowid)
    conn.commit(); conn.close()
    with flask_app.test_client() as client:
        _login_client_form_admin(client, tenant_id)
        rejected = client.post(
            f"/admin/organization/locations/{site_id}/update",
            data={
                "csrf_token": "csrf-client-form-optional", "client_id": str(foreign_client_id),
                "name": "Site Transfer", "timezone": "Asia/Jakarta", "latitude": "-6.2",
                "longitude": "106.8", "radius_meters": "100", "pic_name": "Site PIC",
                "pic_email": "site.pic@example.test",
            },
        )
    assert rejected.status_code == 302
    conn = sqlite3.connect(db_path)
    assert conn.execute("SELECT client_id FROM sites WHERE id=?", (site_id,)).fetchone()[0] == new_client_id
    conn.close()


def test_internal_ho_site_coordinates_persist_with_existing_hr_coordinator(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    conn = presensi._db_connect()
    client_id = int(conn.execute(
        """INSERT INTO clients(name,address,office_email,office_phone,pic_name,pic_title,pic_phone,tenant_id,is_active,scope_type,is_internal,created_at)
           VALUES('Internal HO','Address','ho@example.test','021','PIC','HR','081',?,1,'internal_ho',1,CURRENT_TIMESTAMP)""", (tenant_id,)
    ).lastrowid)
    site_id = int(conn.execute(
        """INSERT INTO sites(client_id,client_name,name,timezone,latitude,longitude,radius_meters,pic_name,pic_email,is_active,tenant_id,scope_type,is_internal,is_default,created_at)
           VALUES(?,'Internal HO','Head Office','Asia/Jakarta',-6.2,106.816666,100,'HR Coordinator','client-form.admin@example.test',1,?,'internal_ho',1,1,CURRENT_TIMESTAMP)""",
        (client_id, tenant_id),
    ).lastrowid)
    conn.commit(); conn.close()
    flask_app = presensi.create_app(); flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _login_client_form_admin(client, tenant_id)
        response = client.post(f"/admin/organization/locations/{site_id}/update", data={
            "csrf_token":"csrf-client-form-optional", "client_id":str(client_id), "name":"Head Office",
            "timezone":"Asia/Jakarta", "latitude":"-6.251234", "longitude":"106.612345",
            "radius_meters":"100", "pic_name":"HR Coordinator", "pic_email":"client-form.admin@example.test",
        })
    assert response.status_code == 302
    conn = sqlite3.connect(db_path); conn.row_factory=sqlite3.Row
    site = dict(conn.execute("SELECT latitude,longitude,radius_meters FROM sites WHERE id=?",(site_id,)).fetchone())
    role = conn.execute("SELECT role FROM users WHERE email='client-form.admin@example.test'").fetchone()[0]
    conn.close()
    assert site == {"latitude":-6.251234,"longitude":106.612345,"radius_meters":100}
    assert role == "hr_superadmin"
