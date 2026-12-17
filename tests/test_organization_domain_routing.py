from pathlib import Path
import sqlite3

import app as presensi
import pytest
from flask import session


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


def test_company_profile_readiness_kpis_use_standard_org_kpis():
    root = Path(presensi.__file__).resolve().parent
    source = (root / "templates" / "organization" / "company" / "index.html").read_text(encoding="utf-8")

    assert 'class="org-kpis"' in source
    assert 'class="org-kpi org-kpi--blue"' in source
    assert "Status Kesiapan Company Profile" not in source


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


def test_client_pic_created_with_default_password_can_login_to_client_dashboard(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    client_id = presensi._create_client(
        name="PMR Test",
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
    site_id = presensi._create_site(
        client_id=client_id,
        name="PMR Bitung",
        latitude=-6.2,
        longitude=106.8,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode=None,
        tenant_id=tenant_id,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login_client_form_admin(client, tenant_id)
        created = client.post(
            f"/admin/organization/clients/{client_id}/contacts/create",
            data={
                "csrf_token": "csrf-client-form-optional",
                "contact_type": "OPERATIONAL",
                "name": "Andi Rahman",
                "email": "pic.bitung@example.test",
                "site_ids": [str(site_id)],
            },
        )
        assert created.status_code == 302
        assert "tab=contacts" in (created.headers.get("Location") or "")

    with flask_app.test_client() as pic_client:
        login_resp = pic_client.post(
            "/api/auth/login",
            json={"identifier": "pic.bitung@example.test", "password": presensi.CLIENT_PIC_DEFAULT_PASSWORD},
        )
        assert login_resp.status_code == 200
        payload = login_resp.get_json()
        assert payload["ok"] is True
        assert payload["next_url"] == "/dashboard/client"
        dash = pic_client.get("/dashboard/client")
        assert dash.status_code == 200
        assert "PMR Bitung" in dash.get_data(as_text=True)


def test_client_dashboard_api_scope_follows_selected_active_site(
    organization_client_optional_db,
):
    _db_path, tenant_id = organization_client_optional_db
    client_id = presensi._create_client(
        name="PMR Scope",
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
    first_site_id = presensi._create_site(
        client_id=client_id,
        name="PMR Scope One",
        latitude=-6.2,
        longitude=106.8,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode=None,
        tenant_id=tenant_id,
    )
    second_site_id = presensi._create_site(
        client_id=client_id,
        name="PMR Scope Two",
        latitude=-6.21,
        longitude=106.81,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode=None,
        tenant_id=tenant_id,
    )
    user_id = presensi._create_user(
        name="PIC Scope",
        email="pic.scope@example.test",
        role="client_admin",
        password=presensi.CLIENT_PIC_DEFAULT_PASSWORD,
        client_id=client_id,
        site_id=first_site_id,
        tenant_id=tenant_id,
        must_change_password=0,
    )
    presensi._set_client_user_sites(user_id, client_id, [first_site_id, second_site_id])
    actor = presensi.User(
        id=user_id,
        email="pic.scope@example.test",
        role="client_admin",
        client_id=client_id,
        site_id=first_site_id,
        tenant_id=tenant_id,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_request_context("/dashboard/client"):
        session["client_active_site_id"] = second_site_id
        assert presensi._client_dashboard_site_id(actor) == second_site_id
        with pytest.raises(PermissionError, match="client_dashboard_site_scope_denied"):
            presensi._assert_client_dashboard_site_scope(actor, first_site_id)


def test_client_pic_reset_password_sets_default_and_clears_rate_limit(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    client_id = presensi._create_client(
        name="PMR Reset",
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
    site_id = presensi._create_site(
        client_id=client_id,
        name="PMR Bitung Reset",
        latitude=-6.2,
        longitude=106.8,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode=None,
        tenant_id=tenant_id,
    )
    existing_user_id = presensi._create_user(
        name="PIC Lama",
        email="pic.reset@example.test",
        role="client_admin",
        password="old-unknown-password",
        client_id=client_id,
        site_id=site_id,
        tenant_id=tenant_id,
        must_change_password=1,
    )
    presensi._set_client_user_sites(existing_user_id, client_id, [site_id])
    contact_id = presensi._create_client_contact(
        client_id=client_id,
        contact_type="OPERATIONAL",
        name="PIC Lama",
        title=None,
        phone=None,
        email="pic.reset@example.test",
        is_primary=1,
        notes=None,
        user_id=existing_user_id,
    )
    conn = sqlite3.connect(db_path)
    for _ in range(presensi.LOGIN_RATE_LIMIT_MAX):
        conn.execute(
            "INSERT INTO login_attempts(identifier, ip_address, success, created_at) VALUES (?, '127.0.0.1', 0, CURRENT_TIMESTAMP)",
            ("pic.reset@example.test",),
        )
    conn.commit()
    conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as admin_client:
        _login_client_form_admin(admin_client, tenant_id)
        reset_resp = admin_client.post(
            f"/admin/organization/clients/contacts/{contact_id}/reset-password",
            data={"csrf_token": "csrf-client-form-optional"},
        )
        assert reset_resp.status_code == 302
        assert "tab=contacts" in (reset_resp.headers.get("Location") or "")

    with flask_app.test_client() as pic_client:
        login_resp = pic_client.post(
            "/api/auth/login",
            json={"identifier": "pic.reset@example.test", "password": presensi.CLIENT_PIC_DEFAULT_PASSWORD},
        )
        assert login_resp.status_code == 200
        assert login_resp.get_json()["next_url"] == "/dashboard/client"
        dash = pic_client.get("/dashboard/client")
        assert dash.status_code == 200
        assert "PMR Bitung Reset" in dash.get_data(as_text=True)


def test_client_dashboard_policy_toggles_and_employee_capability_multi_entrypoint(
    organization_client_optional_db,
):
    db_path, tenant_id = organization_client_optional_db
    client_id = presensi._create_client(
        name="PMR Policy",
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
    site_id = presensi._create_site(
        client_id=client_id,
        name="PMR Bitung Policy",
        latitude=-6.2,
        longitude=106.8,
        radius_meters=100,
        notes=None,
        timezone="Asia/Jakarta",
        work_mode=None,
        tenant_id=tenant_id,
    )
    pic_user_id = presensi._create_user(
        name="PIC Policy",
        email="pic.policy@example.test",
        role="client_admin",
        password=presensi.CLIENT_PIC_DEFAULT_PASSWORD,
        client_id=client_id,
        site_id=site_id,
        tenant_id=tenant_id,
        must_change_password=0,
    )
    presensi._set_client_user_sites(pic_user_id, client_id, [site_id])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    # 1. HR Superadmin saves custom Dashboard Client policy (even trying to omit report_kehadiran)
    with flask_app.test_client() as admin_client:
        _login_client_form_admin(admin_client, tenant_id)
        saved = admin_client.post(
            f"/admin/organization/clients/{client_id}/dashboard-policy/save",
            data={
                "csrf_token": "csrf-client-form-optional",
                "edit_site": "1",
                "edit_policy": "1",
                "izin_kehadiran": "1",
                "izin_overtime": "1",
                # report_kehadiran omitted intentionally -> must remain True
                "patrol_ops": "1",
                "guard_tour": "1",
                "payroll": "1",
            },
        )
        assert saved.status_code == 302
        assert "tab=dashboard-policy" in (saved.headers.get("Location") or "")

    policy = presensi._get_client_dashboard_policy(client_id)
    assert policy["report_kehadiran"] is True
    assert policy["izin_overtime"] is True
    assert policy["patrol_ops"] is True
    assert policy["guard_tour"] is True
    assert policy["payroll"] is True

    # 2. Client Admin sees enabled panels, no legacy client_policies_* form, and can update site + capability
    with flask_app.test_client() as pic_client:
        login_resp = pic_client.post(
            "/api/auth/login",
            json={"identifier": "pic.policy@example.test", "password": presensi.CLIENT_PIC_DEFAULT_PASSWORD},
        )
        assert login_resp.status_code == 200
        dash_html = pic_client.get("/dashboard/client").get_data(as_text=True)
        with pic_client.session_transaction() as sess:
            pic_csrf = sess.get("csrf_token") or "csrf-pic-test"
            sess["csrf_token"] = pic_csrf
        assert "client_policies_update" not in dash_html
        assert "client_policies_create" not in dash_html
        assert 'id="clientCapabilityForm"' in dash_html
        assert 'id="overtime"' in dash_html
        assert 'id="clientOvertimeTable"' in dash_html
        assert 'id="overtimeHistoryList"' in dash_html
        assert 'id="overtimeDecisionForm"' in dash_html
        assert 'id="patrol-ops-report"' in dash_html
        assert 'id="patrol-setup"' in dash_html
        assert 'id="payroll"' in dash_html
        assert 'data-modal-open="siteModal"' in dash_html

        # Multi-entrypoint Edit Site
        site_update = pic_client.post(
            "/client/site/update",
            data={
                "csrf_token": pic_csrf,
                "name": "PMR Bitung Updated",
                "timezone": "Asia/Makassar",
                "latitude": "1.4451",
                "longitude": "125.1892",
                "radius_meters": "150",
                "notes": "Updated via Client Dashboard",
            },
        )
        assert site_update.status_code == 302
        updated_site = presensi._get_site_by_id(site_id)
        assert updated_site["name"] == "PMR Bitung Updated"
        assert int(updated_site["radius_meters"]) == 150

        # Multi-entrypoint Employee Capability save
        cap_save = pic_client.post(
            "/api/admin/employee-capabilities/settings",
            headers={"X-CSRF-Token": pic_csrf},
            json={
                "scope_type": "SITE",
                "site_id": site_id,
                "effective_from": presensi._today_key(),
                "status": "active",
                "capabilities": {"attendance.gps": True, "attendance.qr": False},
            },
        )
        assert cap_save.status_code == 200
        assert cap_save.get_json()["ok"] is True

    # 3. Turn off optional toggles -> Report Kehadiran stays visible, optional panels hidden, edit_site blocked
    with flask_app.test_client() as admin_client:
        _login_client_form_admin(admin_client, tenant_id)
        admin_client.post(
            f"/admin/organization/clients/{client_id}/dashboard-policy/save",
            data={"csrf_token": "csrf-client-form-optional"},
        )

    with flask_app.test_client() as pic_client:
        pic_client.post(
            "/api/auth/login",
            json={"identifier": "pic.policy@example.test", "password": presensi.CLIENT_PIC_DEFAULT_PASSWORD},
        )
        dash_html = pic_client.get("/dashboard/client").get_data(as_text=True)
        assert 'id="attendance-report"' in dash_html
        assert 'id="clientCapabilityForm"' not in dash_html
        assert 'id="overtime"' not in dash_html
        assert 'id="leave"' not in dash_html
        assert 'id="patrol-ops-report"' not in dash_html
        assert 'id="patrol-setup"' not in dash_html
        assert 'id="payroll"' not in dash_html
        assert 'data-modal-open="siteModal"' not in dash_html

        with pic_client.session_transaction() as sess:
            pic_csrf = sess.get("csrf_token") or "csrf-pic-test"
            sess["csrf_token"] = pic_csrf
        blocked_site = pic_client.post(
            "/client/site/update",
            data={
                "csrf_token": pic_csrf,
                "name": "Should Not Update",
                "latitude": "1.0",
                "longitude": "100.0",
                "radius_meters": "50",
            },
        )
        assert blocked_site.status_code == 302
        assert presensi._get_site_by_id(site_id)["name"] == "PMR Bitung Updated"


def test_client_dashboard_mobile_skin_matches_dsbev1_navy_contract():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates" / "dashboard" / "client.html").read_text(encoding="utf-8")
    styles = (root / "static" / "css" / "client_dashboard.css").read_text(encoding="utf-8")

    assert 'data-client-dashboard-contract="v2"' in template
    assert "#061e43" in styles
    assert "#09285c" in styles
    assert ".client-mobile-nav svg" in styles
    assert "width: 42px" in styles
    assert "position: sticky" not in styles
