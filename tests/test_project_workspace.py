from types import SimpleNamespace
import sqlite3
import re
from pathlib import Path

import pytest

import app as presensi
from project_workspace.context import (
    ProjectWorkspaceContextError,
    ProjectWorkspaceContextResolver,
)


def _resolver(*, site_tenant=1, site_allowed=True, client_scope=None, supervisor_sites=()):
    return ProjectWorkspaceContextResolver(
        resolve_tenant_id=lambda _user: 1,
        get_site=lambda site_id: {
            "id": site_id,
            "name": "Synthetic Project",
            "client_id": 10,
            "client_name": "Synthetic Client",
        },
        site_tenant_id=lambda _site_id: site_tenant,
        site_allowed=lambda _user, _site_id: site_allowed,
        effective_permissions=lambda _user: {"manage_assignments": True},
        client_scope_id=lambda _user: client_scope,
        supervisor_site_ids=lambda _user_id: supervisor_sites,
    )


def test_context_resolver_accepts_same_tenant_and_client_scope():
    user = SimpleNamespace(id=7, role="manager_operational")
    context = _resolver(client_scope=10).resolve(user, 101)

    assert context.tenant_id == 1
    assert context.site_id == 101
    assert context.client_id == 10
    assert context.access_source == "client"
    assert "workforce" in context.allowed_modules


@pytest.mark.parametrize(
    ("resolver", "user", "status", "code"),
    (
        (_resolver(site_tenant=2), SimpleNamespace(id=7, role="hr_superadmin"), 404, "project_not_found"),
        (_resolver(client_scope=11), SimpleNamespace(id=7, role="manager_operational"), 403, "project_client_scope_denied"),
        (_resolver(supervisor_sites=(102,)), SimpleNamespace(id=7, role="supervisor"), 403, "project_supervisor_scope_denied"),
    ),
)
def test_context_resolver_fails_closed_for_resource_scope(resolver, user, status, code):
    with pytest.raises(ProjectWorkspaceContextError) as captured:
        resolver.resolve(user, 101)

    assert captured.value.status_code == status
    assert captured.value.code == code


@pytest.fixture()
def project_workspace_db(tmp_path, monkeypatch):
    db_path = tmp_path / "project-workspace.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "project-workspace-test-secret")
    presensi._init_db()
    conn = presensi._db_connect()
    conn.executemany(
        """
        INSERT OR IGNORE INTO tenants (
            id, name, slug, organization_type, status, created_at
        ) VALUES (?, ?, ?, 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
        """,
        (
            (901, "Project Tenant", "project-tenant"),
            (902, "Other Tenant", "other-project-tenant"),
        ),
    )
    conn.executemany(
        """
        INSERT OR REPLACE INTO tenant_settings (
            tenant_id, timezone, locale, attendance_policy_json,
            payroll_policy_json, api_policy_json, module_preferences_json,
            company_profile_required, company_profile_completed,
            company_profile_completed_at, created_at, updated_at
        ) VALUES (?, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}',
                  0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """,
        ((901,), (902,)),
    )
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            901, 'project.admin@example.test', 'Project Admin', 'hr_superadmin',
            'hash', 1, 'enterprise', 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.executemany(
        """
        INSERT INTO clients (
            id, name, legal_name, address, office_email, office_phone,
            pic_name, pic_title, pic_phone, tenant_id, created_at
        ) VALUES (?, ?, ?, 'Synthetic Address', ?, '0800000901',
                  'Synthetic PIC', 'PIC', '0800000902', ?, CURRENT_TIMESTAMP)
        """,
        (
            (901, "Project Client", "Project Client Ltd", "project.client@example.test", 901),
            (902, "Other Client", "Other Client Ltd", "other.client@example.test", 902),
        ),
    )
    conn.executemany(
        """
        INSERT INTO sites (
            id, client_id, client_name, name, address, timezone, is_active,
            tenant_id, created_at
        ) VALUES (?, ?, ?, ?, 'Synthetic Address', 'Asia/Jakarta', 1, ?, CURRENT_TIMESTAMP)
        """,
        (
            (901, 901, "Project Client", "Project Alpha", 901),
            (902, 902, "Other Client", "Opaque Project", 902),
        ),
    )
    conn.execute(
        """
        INSERT INTO employees (
            id, nik, employee_number, name, full_name, email, no_hp, address,
            gender, status_nikah, is_active, tenant_id, created_at
        ) VALUES (
            901, 'PW-901', 'PW-901', 'Project Employee', 'Project Employee',
            'project.employee@example.test', '0800000903', 'Synthetic Address',
            'male', 'single', 1, 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO users (
            id, email, name, role, password_hash, is_active, tier, tenant_id, created_at
        ) VALUES (
            903, 'project.employee@example.test', 'Project Employee', 'employee',
            'hash', 1, 'pro', 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO positions (
            id, name, is_active, tenant_id, position_code, status, created_at
        ) VALUES (901, 'Operator', 1, 901, 'POS-PW-OP', 'ACTIVE', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO employee_employments (
            employee_id, tenant_id, employee_number, employment_status,
            position_id, created_at
        ) VALUES (901, 901, 'PW-901', 'active', 901, CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO assignments (
            id, employee_user_id, employee_id, client_id, site_id, position_id,
            job_title, start_date, status, tenant_id, created_at
        ) VALUES (
            901, 903, 901, 901, 901, 901, 'Operator', '2026-01-01',
            'ACTIVE', 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO employee_contracts (
            employee_id, contract_number, contract_type, contract_status,
            start_date, end_date, is_active, created_at
        ) VALUES (
            901, 'PW-PKWT-001', 'PKWT', 'ACTIVE', '2026-01-01',
            '2026-12-31', 1, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO shifts (
            id, tenant_id, name, code, start_time, end_time, is_active,
            scope_type, client_id, site_id, created_at
        ) VALUES (
            901, 901, 'Project Morning', 'PW-MORNING', '08:00', '17:00', 1,
            'SITE', NULL, 901, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO employee_rosters (
            id, tenant_id, employee_user_id, employee_id, assignment_id,
            client_id, site_id, shift_id, roster_date, status, source,
            locked_at, created_at
        ) VALUES (
            901, 901, 903, 901, 901, 901, 901, 901, '2026-09-07',
            'scheduled', 'manual', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO roster_publications (
            id, publication_key, tenant_id, client_id, site_id, date_from,
            date_to, status, employee_count, roster_count, workday_count,
            locked_count, source_checksum, summary_json, published_at, created_at
        ) VALUES (
            901, 'pub_project_901', 901, 901, 901, '2026-09-07', '2026-09-07',
            'PUBLISHED', 1, 1, 1, 1, 'synthetic-checksum', '{}',
            CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO roster_publication_items (
            publication_id, roster_id, employee_id, roster_date,
            shift_id, roster_checksum, created_at
        ) VALUES (901, 901, 901, '2026-09-07', 901, 'synthetic-roster-checksum', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT INTO attendance_events (
            idempotency_key, tenant_id, employee_id, employee_user_id,
            assignment_id, client_id, site_id, event_type, event_source,
            event_time, work_date, event_status, raw_payload_json, created_at
        ) VALUES (
            'project-event-901', 901, 901, 903, 901, 901, 901, 'checkin',
            'synthetic', '2026-09-07 08:00:00', '2026-09-07', 'accepted', '{}',
            CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO attendance_calculations (
            id, calculation_key, result_version, calculation_version, tenant_id,
            employee_id, employee_user_id, assignment_id, client_id, site_id,
            work_date, source_system, status, lifecycle_status, result_json,
            is_active, created_at
        ) VALUES (
            901, 'project-calc-901', 1, 'synthetic.v1', 901, 901, 903, 901, 901, 901,
            '2026-09-07', 'attendance_events', 'approved', 'approved', '{}', 1,
            CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO leave_requests (
            employee_id, employee_user_id, assignment_id, employee_email,
            client_id, site_id, client_id_snapshot, site_id_snapshot,
            leave_type, date_from, date_to, reason, status, created_at
        ) VALUES (
            901, 903, 901, 'project.employee@example.test', 901, 901, 901, 901,
            'annual', '2026-09-07', '2026-09-07', 'Synthetic leave', 'approved',
            CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO timesheets (
            id, timesheet_key, timesheet_version, contract_version, tenant_id,
            employee_id, employee_user_id, employee_email, assignment_id,
            client_id, site_id, period_start, period_end, status,
            attendance_calculation_version, summary_json,
            source_calculation_ids_json, is_active, locked_at,
            approval_revision, created_at
        ) VALUES (
            901, 'project-timesheet-901', 2, 'timesheet.v1', 901,
            901, 903, 'project.employee@example.test', 901, 901, 901,
            '2026-09-01', '2026-09-30', 'approved', 'synthetic.v1', '{}',
            '[901]', 1, CURRENT_TIMESTAMP, 3, CURRENT_TIMESTAMP
        )
        """
    )
    conn.execute(
        """
        INSERT INTO overtime_period_locks (
            id, timesheet_id, tenant_id, employee_id, period_start, period_end,
            lock_version, status, is_active, reason, locked_at, created_at
        ) VALUES (
            901, 901, 901, 901, '2026-09-01', '2026-09-30', 4, 'locked', 1,
            'Synthetic Project Workspace readiness', CURRENT_TIMESTAMP,
            CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()
    return db_path


def _login(client):
    with client.session_transaction() as session:
        session["user"] = {
            "id": 901,
            "email": "project.admin@example.test",
            "role": "hr_superadmin",
            "name": "Project Admin",
            "tier": "enterprise",
            "tenant_id": 901,
        }


def test_project_directory_workspace_and_workforce_are_scoped_read_models(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    tracked_tables = ("assignments", "employees", "employee_contracts", "sites")
    with sqlite3.connect(project_workspace_db) as conn:
        before = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in tracked_tables
        }

    with flask_app.test_client() as client:
        _login(client)
        directory = client.get("/dashboard/admin/projects")
        overview = client.get("/dashboard/admin/projects/901")
        workforce = client.get("/dashboard/admin/projects/901/workforce/employees")

    assert directory.status_code == 200
    assert b"Project Alpha" in directory.data
    assert b"Opaque Project" not in directory.data
    assert overview.status_code == 200
    assert b"Active Manpower" in overview.data
    assert b"Ringkasan hari ini:" not in overview.data
    assert b"Buka Reports" not in overview.data
    assert b"/dashboard/admin/projects/901/reports" in overview.data
    assert b">1<" in overview.data
    assert b"/dashboard/admin/projects/901/attendance?from=" in overview.data
    assert b"/dashboard/admin/attendance?site_id=901" not in overview.data
    assert b"/dashboard/admin/projects/901/work-time/exceptions?period=" in overview.data
    assert b"/dashboard/admin/work-time-review?" not in overview.data
    assert b"/dashboard/admin/projects/901/workforce/positions" in overview.data
    assert workforce.status_code == 200
    assert b"Project Employee" in workforce.data
    assert b"/dashboard/admin/projects/901/assignments" in workforce.data
    with sqlite3.connect(project_workspace_db) as conn:
        after = {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in tracked_tables
        }
    assert after == before


def test_project_workforce_employees_header_has_standard_presence_and_selector(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute(
            """
            INSERT INTO sites (
                id, client_id, client_name, name, address, timezone, is_active,
                tenant_id, created_at
            ) VALUES (999, 901, 'Project Client', 'Project Beta', 'Synthetic Address', 'Asia/Jakarta', 1, 901, CURRENT_TIMESTAMP)
            """
        )
    with flask_app.test_client() as client:
        _login(client)
        workforce = client.get("/dashboard/admin/projects/901/workforce/employees")
        assert workforce.status_code == 200
        assert b"data-project-presence-updated" in workforce.data
        assert b"otomatis setiap 60 detik" in workforce.data
        assert b"Hadir Live" in workforce.data
        assert b"Belum Hadir" in workforce.data
        assert b'id="projectWorkspaceSelector"' in workforce.data
        assert b'value="/dashboard/admin/projects/901"' in workforce.data
        assert b'value="/dashboard/admin/projects/999"' in workforce.data
        assert b"Project Beta" in workforce.data
        assert b"project-workspace" in workforce.data
        assert b"project-employee-workspace" in workforce.data
        assert b'aria-label="Project Workforce Navigation"' in workforce.data
        assert b"/dashboard/admin/projects/901/assignments" in workforce.data
        assert b"/dashboard/admin/projects/901/workforce/positions" in workforce.data
        assert b"Employee Capability" in workforce.data
        assert b".project-employee-workspace .employee-list-shell" in workforce.data
        assert b"margin-top: -17.5px" in workforce.data


def test_project_content_has_no_bulk_workspace_or_contextual_entrypoint(project_workspace_db, monkeypatch):
    # Render all Project tabs under the same synthetic feature setup as the
    # existing Payroll/Reports projection tests; this does not change app guards.
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda *_args, **_kwargs: True)
    application = presensi.create_app()
    application.config.update(TESTING=True)
    with application.test_client() as client:
        _login(client)
        for suffix in ('', '/workforce/employees', '/scheduling', '/attendance', '/work-time', '/payroll', '/reports', '/setup'):
            response = client.get('/dashboard/admin/projects/901' + suffix)
            assert response.status_code == 200, suffix
            html = response.get_data(as_text=True)
            sidebar, content = html.split('<main class="content">', 1)
            content = content.split('</main>', 1)[0]
            # The shared sidebar can navigate between independent working methods.
            assert sidebar.count('href="/dashboard/admin/bulk-operations"') in (1, 2)
            if suffix != '/workforce/employees':
                assert '/bulk-operations' not in content
            assert 'data-bulk-workspace' not in content
            assert 'bulk_operations_workspace.js' not in html
        assert client.get('/dashboard/admin/projects/901/bulk-operations').status_code == 404
    assert not any(
        'bulk' in rule.rule or 'bulk_operations' in rule.endpoint
        for rule in application.url_map.iter_rules()
        if rule.rule.startswith('/dashboard/admin/projects/')
    )


def test_project_workspace_layout_uses_one_panel_rhythm_and_defers_empty_pkwt_detail():
    style = Path("templates/dashboard/projects/_style.html").read_text(encoding="utf-8")
    workspace = Path("templates/dashboard/projects/workspace.html").read_text(encoding="utf-8")
    overview_intro = workspace.split("{% if project_view == 'overview' %}", 1)[1].split(
        '<div class="project-dashboard-kpis">', 1
    )[0]
    assert "project-context-header__actions" not in overview_intro
    assert "project_overview.unavailable_metrics" in overview_intro
    pkwt_template = Path("templates/dashboard/_pkwt_assignment_workspace.html").read_text(
        encoding="utf-8"
    )

    assert "--project-panel-space: 16px;" in style
    assert (
        ".project-dashboard-kpis { display:grid; grid-template-columns:repeat(4, 1fr); "
        "gap:16px; margin:0; }"
    ) in style
    assert (
        ".project-dashboard-charts, .project-dashboard-reports { display:grid; "
        "grid-template-columns:repeat(2, 1fr); gap:16px; margin:0; }"
    ) in style
    assert ".pkwt-panel[hidden],.pkwt-detail[hidden]{display:none}" in pkwt_template
    assert 'data-pkwt-detail hidden' in pkwt_template
    assert 'detail.hidden=false;' in pkwt_template


def test_project_directory_renders_one_project_per_horizontal_row():
    template = Path("templates/dashboard/projects/index.html").read_text(encoding="utf-8")

    assert ".project-directory__grid{display:grid;grid-template-columns:minmax(0,1fr);gap:10px}" in template
    assert ".project-card{display:grid;grid-template-columns:minmax(240px,1fr) auto auto auto;" in template
    assert "repeat(auto-fit,minmax(270px,1fr))" not in template
    project_card = template.split('<article class="card project-card">', 1)[1].split("</article>", 1)[0]
    assert project_card.index('class="project-card__identity"') < project_card.index(
        "{{ 'Active' if project.is_active else 'Inactive' }}"
    )
    assert project_card.index("{{ 'Active' if project.is_active else 'Inactive' }}") < project_card.index(
        'class="project-card__meta"'
    )
    assert project_card.index('class="project-card__meta"') < project_card.index(
        'class="project-card__actions"'
    )


def test_project_directory_filter_keeps_client_control_roomy():
    template = Path("templates/dashboard/projects/index.html").read_text(encoding="utf-8")

    assert "grid-template-columns:minmax(360px,1fr) minmax(310px,.65fr) minmax(200px,.4fr) auto" in template
    assert ".project-directory__filters .form-row{grid-template-columns:96px minmax(0,1fr);gap:6px}" in template
    assert '<button class="btn primary" type="submit">Apply</button>' in template


def test_project_route_keeps_cross_tenant_site_opaque(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/projects/902")

    assert response.status_code == 404
    assert b"Project tidak ditemukan" in response.data
    assert b"Opaque Project" not in response.data


def test_project_pkwt_projection_requires_exact_assignment_containment(project_workspace_db):
    from services import pkwt

    conn = presensi._db_connect()
    pkwt.ensure_schema(conn)
    conn.execute(
        "UPDATE employee_contracts SET assignment_id = 901, tenant_id = 901"
    )
    conn.commit()
    conn.close()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        contained = client.get("/dashboard/admin/projects/901/workforce/pkwt")

    assert contained.status_code == 200
    assert b"ACTIVE" in contained.data
    assert b"31-12-2026" in contained.data


def test_project_pkwt_entrypoint_scopes_options_api_and_writes(project_workspace_db):
    from services import pkwt

    with sqlite3.connect(project_workspace_db) as conn:
        pkwt.ensure_schema(conn)
        conn.execute(
            "INSERT INTO sites(id, client_id, name, tenant_id, is_active, created_at) "
            "VALUES (904,901,'Sibling Project',901,1,CURRENT_TIMESTAMP)"
        )
        conn.execute(
            """INSERT INTO employees(
                   id, nik, employee_number, name, full_name, email, no_hp,
                   address, gender, status_nikah, is_active, tenant_id, created_at
               ) VALUES (
                   904, 'PW-904', 'PW-904', 'Sibling Employee', 'Sibling Employee',
                   'sibling.employee@example.test', '0800000904', 'Synthetic Address',
                   'male', 'single', 1, 901, CURRENT_TIMESTAMP
               )"""
        )
        conn.execute(
            """INSERT INTO users(
                   id, email, name, role, password_hash, is_active, tier,
                   tenant_id, created_at
               ) VALUES (
                   904, 'sibling.employee@example.test', 'Sibling Employee',
                   'employee', 'hash', 1, 'pro', 901, CURRENT_TIMESTAMP
               )"""
        )
        conn.execute(
            """INSERT INTO assignments(
                   id, employee_user_id, employee_id, client_id, site_id,
                   job_title, start_date, status, tenant_id, created_at
               ) VALUES (
                   904, 904, 904, 901, 904, 'Sibling Operator', '2026-01-01',
                   'ACTIVE', 901, CURRENT_TIMESTAMP
               )"""
        )
        sibling_contract_id = conn.execute(
            """INSERT INTO employee_contracts(
                   employee_id, assignment_id, contract_number, contract_type,
                   contract_status, start_date, end_date, is_active, tenant_id,
                   created_at
               ) VALUES (
                   904, 904, 'PW-PKWT-904', 'PKWT', 'ACTIVE', '2026-01-01',
                   '2027-12-31', 1, 901, CURRENT_TIMESTAMP
               )"""
        ).lastrowid
        conn.execute(
            "UPDATE employee_contracts SET assignment_id=901, tenant_id=901 WHERE employee_id=901"
        )
        conn.commit()

    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        page = client.get("/dashboard/admin/projects/901/pkwt")
        assert page.status_code == 200
        assert b'data-project-site-id="901"' in page.data
        assert b'PW-901' in page.data
        assert b'PW-904' not in page.data

        scoped = client.get("/api/employment-contracts?project_site_id=901")
        assert scoped.status_code == 200
        scoped_items = scoped.get_json()["data"]
        assert scoped_items
        assert {item["assignment"]["site_id"] for item in scoped_items} == {901}

        global_response = client.get("/api/employment-contracts")
        assert global_response.status_code == 200
        assert sibling_contract_id in {item["id"] for item in global_response.get_json()["data"]}

        assert client.get(
            f"/api/employment-contracts/{sibling_contract_id}?project_site_id=901"
        ).status_code == 404

    with sqlite3.connect(project_workspace_db) as conn:
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_project_scheduling_renders_scoped_roster_workspace_with_existing_writers(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        daily_response = client.get(
            "/dashboard/admin/projects/901/scheduling?month=2026-09&roster_tab=daily"
        )
        daily_add_response = client.get(
            "/dashboard/admin/projects/901/scheduling?roster_page=add&roster_tab=daily"
        )
        response = client.get(
            "/dashboard/admin/projects/901/scheduling?month=2026-09&roster_page=matrix&roster_tab=rotation"
        )
        table_response = client.get(
            "/dashboard/admin/projects/901/scheduling?month=2026-09&roster_page=table&roster_tab=rotation"
        )
        add_project_response = client.get(
            "/dashboard/admin/projects/901/scheduling?roster_page=add&roster_tab=rotation"
        )
        global_response = client.get(
            "/dashboard/admin/rosters?month=2026-09&roster_tab=daily&site_id=901"
        )
        add_response = client.get(
            "/dashboard/admin/rosters/add?roster_tab=daily&site_id=901"
        )
        policy = client.get(
            "/dashboard/admin/policies?tab=shift&shift_tab=shift-setup&client_id=901&site_id=901"
        )

    assert response.status_code == 200
    assert daily_response.status_code == 200
    assert daily_add_response.status_code == 200
    assert table_response.status_code == 200
    assert add_project_response.status_code == 200
    assert global_response.status_code == 200
    assert b"Project Morning" in response.data
    assert b"pub_project_901" not in response.data
    assert b'aria-label="Project Navigation"' in response.data
    assert b'aria-label="Project Scheduling Navigation"' in response.data
    assert b'data-project-site-id="901"' in response.data
    assert b'aria-label="Navigasi Roster"' in response.data
    assert response.data.index(b">Matriks Roster</a>") < response.data.index(b">Tabel Roster</a>") < response.data.index(b">Add Roster</a>")
    assert b'data-roster-method-switch="rotation" aria-selected="true"' not in response.data
    assert b'data-roster-group-setup' not in response.data
    assert b"Daftar Hasil Roster" not in response.data
    assert b"Matriks Work Schedule" in response.data
    assert b"Daftar Hasil Roster" not in response.data
    assert b'data-roster-attendance-coverage' not in response.data
    assert b'id="roster-daily-project-filter"' not in response.data
    assert b'work-rules-project-filter-panel' not in response.data
    assert b"Roster Projection" not in response.data
    assert b'data-roster-method-switch="daily" aria-selected="true"' not in daily_response.data
    assert b'data-daily-roster-authoring' in daily_add_response.data
    assert b"Setup Shift" in daily_response.data
    assert b'data-modal-open="matrixShiftSetupModal"' not in daily_response.data
    assert b"Mode Roster" in daily_add_response.data
    assert b'id="roster-daily-project-filter"' not in daily_response.data
    assert b'<option value="">Pilih Employee</option>' in daily_add_response.data
    assert b'data-roster-employee-filter disabled' not in daily_add_response.data
    assert b'Pilih Site terlebih dahulu' not in daily_add_response.data
    assert b'id="roster-daily-project-filter"' in global_response.data
    assert b'work-rules-project-filter-panel' in global_response.data
    assert b'data-daily-roster-authoring data-preview-url=' not in global_response.data
    assert b"Daftar Hasil Roster" in table_response.data
    assert b"pub_project_901" in table_response.data
    assert b'class="table-wrap roster-list-table"' in table_response.data
    assert b'class="roster-matrix-table"' not in table_response.data
    assert b'data-project-site-id="901"' in table_response.data
    assert b'id="roster-daily-project-filter"' not in table_response.data
    assert b'data-roster-method-switch="rotation" aria-selected="true"' in add_project_response.data
    assert b'class="table-wrap roster-list-table"' not in add_project_response.data
    assert b'class="roster-matrix-table"' not in add_project_response.data
    assert b'aria-label="Navigasi Roster"' in add_project_response.data
    assert add_response.status_code == 200
    assert b'data-daily-roster-authoring' in add_response.data
    assert b'action="/dashboard/admin/projects/901/scheduling' in response.data
    assert b"roster_tab=list" not in response.data
    assert b"crew_site_id=" not in response.data
    assert policy.status_code == 200
    assert b'value="901" selected' in policy.data

    with flask_app.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session["csrf_token"] = "project-roster-csrf"
        invalid_create = client.post(
            "/dashboard/admin/rosters/save",
            data={
                "csrf_token": "project-roster-csrf",
                "project_site_id": "901",
                "return_roster_tab": "daily",
                "month": "2026-09",
                "site_filter_id": "901",
                "site_id": "901",
            },
        )
        scope_escape = client.post(
            "/dashboard/admin/rosters/save",
            data={
                "csrf_token": "project-roster-csrf",
                "project_site_id": "901",
                "return_roster_tab": "daily",
                "month": "2026-09",
                "site_filter_id": "902",
                "site_id": "902",
            },
        )
    assert invalid_create.status_code == 302
    assert invalid_create.headers["Location"].startswith(
        "/dashboard/admin/projects/901/scheduling?roster_tab=daily&month=2026-09"
    )
    assert scope_escape.status_code == 404


def test_project_daily_roster_uses_locked_project_context_without_site_selection(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        response = client.get(
            "/dashboard/admin/projects/901/scheduling?month=2026-09&roster_tab=daily"
        )

    assert response.status_code == 200
    assert b'data-project-site-id="901"' in response.data
    assert b'id="roster-daily-project-filter"' not in response.data
    assert b'<option value="">Pilih Employee</option>' in response.data
    assert b'data-roster-employee-filter disabled' not in response.data
    assert b'Pilih Site terlebih dahulu' not in response.data


def test_project_attendance_is_exact_site_read_projection(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        response = client.get(
            "/dashboard/admin/projects/901/attendance?from=2026-09-07&to=2026-09-07"
        )

    assert response.status_code == 200
    assert b"EVIDENCE_RECORDED" in response.data
    assert b"Project Employee" in response.data
    assert b"/dashboard/admin/projects/901/reports/attendance.csv?from=2026-09-07&amp;to=2026-09-07" in response.data
    assert b"/dashboard/admin/attendance?site_id=901" not in response.data
    assert b"<strong>1</strong>" in response.data


def test_project_work_time_projects_versions_locks_and_canonical_deep_links(project_workspace_db, monkeypatch):
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda *_a, **_k: True)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/projects/901/work-time?period=2026-09")
        reconciliation = client.get("/api/projects/901/work-time/reconciliation?period_start=2026-09-01&period_end=2026-09-30")

    assert response.status_code == 200
    for mode in ("timesheet", "overtime", "exceptions", "reconciliation"):
        assert f"/dashboard/admin/projects/901/work-time/{mode}?period_start=2026-09-01&amp;period_end=2026-09-30".encode() in response.data
    assert b'data-project-api-prefix="/api/projects/901"' in response.data
    assert reconciliation.status_code == 200
    chain = reconciliation.get_json()["data"]["items"][0]
    assert chain["authority_state"] == "READY_FOR_PAYROLL"
    assert chain["timesheet"]["version"] == 2
    assert chain["timesheet"]["approval_revision"] == 3
    assert chain["overtime"]["period_lock_version"] == 4


def test_project_payroll_explains_blockers_and_never_exposes_a_project_writer(
    project_workspace_db, monkeypatch
):
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda *_args, **_kwargs: True)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        blocked = client.get("/dashboard/admin/projects/901/payroll?period=2026-08")
        ready = client.get("/dashboard/admin/projects/901/payroll?period=2026-09")

    assert blocked.status_code == 200
    assert b"PUBLISHED_ROSTER_REQUIRED" in blocked.data
    assert b"FINAL_ATTENDANCE_REQUIRED" in blocked.data
    assert b"APPROVED_LOCKED_TIMESHEET_REQUIRED" in blocked.data
    assert b"Open canonical Payroll" not in blocked.data
    assert b"Generate Payroll tidak tersedia dari Project" in blocked.data
    assert ready.status_code == 200
    assert b"approved_timesheet_and_overtime" in ready.data
    assert b"Open canonical Payroll" in ready.data
    assert b"/dashboard/admin/payroll?period=2026-09&amp;client_id=901&amp;site_id=901" in ready.data


def test_project_reports_are_scoped_and_export_canonical_attendance(
    project_workspace_db, monkeypatch
):
    monkeypatch.setattr(presensi, "_payroll_enabled", lambda *_args, **_kwargs: True)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        report = client.get(
            "/dashboard/admin/projects/901/reports?from=2026-09-07&to=2026-09-07&period=2026-09"
        )
        exported = client.get(
            "/dashboard/admin/projects/901/reports/attendance.csv?from=2026-09-07&to=2026-09-07"
        )

    assert report.status_code == 200
    assert b"Project Operational Report" in report.data
    assert b"Project Employee" in report.data
    assert b"approved_timesheet_and_overtime" in report.data
    assert b"/dashboard/admin/projects/901/reports/attendance.csv?from=2026-09-07&amp;to=2026-09-07" in report.data
    assert exported.status_code == 200
    assert exported.mimetype == "text/csv"
    assert "project-901-attendance-2026-09-07-2026-09-07.csv" in exported.headers["Content-Disposition"]
    assert b"Project Employee" in exported.data
    assert b"Opaque Project" not in exported.data
    assert b",901,901" in exported.data


def test_project_reports_require_report_permission(project_workspace_db, monkeypatch):
    monkeypatch.setattr(
        presensi,
        "_effective_permissions_for",
        lambda _user: {"view_attendance": True, "view_reports": False},
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        report = client.get("/dashboard/admin/projects/901/reports")
        exported = client.get("/dashboard/admin/projects/901/reports/attendance.csv")

    assert report.status_code == 403
    assert exported.status_code == 403


@pytest.mark.parametrize("section", ("scheduling", "attendance", "work-time", "payroll", "reports"))
def test_project_batch2_routes_keep_cross_tenant_site_opaque(project_workspace_db, section):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)
        response = client.get(f"/dashboard/admin/projects/902/{section}")

    assert response.status_code == 404
    assert b"Project tidak ditemukan" in response.data
    assert b"Opaque Project" not in response.data


def test_project_routes_and_templates_do_not_introduce_parallel_domain_owners():
    source = "\n".join(
        (
            Path("project_workspace/context.py").read_text(encoding="utf-8"),
            Path("project_workspace/queries.py").read_text(encoding="utf-8"),
        )
    )
    forbidden = (
        "CREATE TABLE project_employees",
        "CREATE TABLE project_rosters",
        "CREATE TABLE project_attendance",
        "ProjectRosterService",
        "ProjectPayrollService",
        "ProjectAttendanceService",
    )
    assert not any(value in source for value in forbidden)

    workspace = Path("templates/dashboard/projects/workspace.html").read_text(encoding="utf-8")
    queries = Path("project_workspace/queries.py").read_text(encoding="utf-8")
    canonical_work_time = Path("templates/dashboard/admin_timesheet_overtime.html").read_text(
        encoding="utf-8"
    )
    assert "/api/payroll/generate" not in workspace
    assert "approved_timesheet_and_overtime" in queries
    assert "initialScope.get('period_start')" in canonical_work_time
    assert "initialScope.get('site_id')" in canonical_work_time


def test_project_route_map_is_unique_and_workspace_has_no_business_post_route(project_workspace_db):
    flask_app = presensi.create_app()
    rules = [
        rule for rule in flask_app.url_map.iter_rules()
        if rule.rule.startswith("/dashboard/admin/projects")
    ]
    identities = [(rule.rule, tuple(sorted(rule.methods - {"HEAD", "OPTIONS"}))) for rule in rules]

    assert len(identities) == len(set(identities))
    assert not any("POST" in methods for _rule, methods in identities if not (_rule.endswith("/setup/payroll-scheme") or _rule.endswith("/export-pdf")))
    assert {
        "/dashboard/admin/projects",
        "/dashboard/admin/projects/<int:site_id>",
        "/dashboard/admin/projects/<int:site_id>/workforce",
        "/dashboard/admin/projects/<int:site_id>/scheduling",
        "/dashboard/admin/projects/<int:site_id>/attendance",
        "/dashboard/admin/projects/<int:site_id>/work-time",
        "/dashboard/admin/projects/<int:site_id>/payroll",
        "/dashboard/admin/projects/<int:site_id>/reports",
        "/dashboard/admin/projects/<int:site_id>/reports/attendance.csv",
        "/dashboard/admin/projects/<int:site_id>/setup",
    }.issubset({rule for rule, _methods in identities})


def test_project_presence_api_uses_site_date_scope_and_permission(project_workspace_db, monkeypatch):
    from datetime import datetime, timezone
    from zoneinfo import ZoneInfo

    instant = datetime(2026, 9, 6, 18, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(presensi, "_attendance_local_now", lambda zone: instant.astimezone(ZoneInfo(zone)))
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        response = client.get("/dashboard/admin/projects/901/presence")
        assert response.status_code == 200
        assert response.headers["Cache-Control"] == "no-store"
        assert response.json["work_date"] == "2026-09-07"
        assert response.json["present"] == 1 and response.json["not_arrived"] == 0
        assert client.get("/dashboard/admin/projects/902/presence").status_code == 404
        for page in ("/dashboard/admin/projects/901", "/dashboard/admin/projects/901/assignments", "/dashboard/admin/projects/901/scheduling/shift-setup"):
            html = client.get(page)
            assert html.status_code == 200 and b"data-project-present" in html.data
        permissions = presensi._effective_permissions_for
        monkeypatch.setattr(presensi, "_effective_permissions_for", lambda user: {**permissions(user), "view_attendance": False})
        assert client.get("/dashboard/admin/projects/901/presence").status_code == 403
        assert b"data-project-present" not in client.get("/dashboard/admin/projects/901").data


def test_project_operational_forms_lock_scope_and_keep_global_entrypoints(project_workspace_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with app.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session["csrf_token"] = "project-capability-csrf"
        assignment = client.get("/dashboard/admin/projects/901/assignments?scope=all&site_id=902")
        pkwt = client.get("/dashboard/admin/projects/901/pkwt")
        shift = client.get("/dashboard/admin/projects/901/scheduling/shift-setup?tab=policies")
        capability = client.get("/dashboard/admin/projects/901/workforce/employee-capabilities")
        sched_capability = client.get("/dashboard/admin/projects/901/scheduling/employee-capabilities")
        break_time = client.get("/dashboard/admin/projects/901/scheduling/break-time")
        holiday = client.get("/dashboard/admin/projects/901/scheduling/holiday")
        assert assignment.status_code == pkwt.status_code == shift.status_code == capability.status_code == sched_capability.status_code == break_time.status_code == holiday.status_code == 200
        assert b'aria-label="Project Navigation"' in assignment.data
        assert b'Project Workforce Navigation' in assignment.data
        assert b'project-parent-tabs' in assignment.data
        assert b'project-workforce-tabs' in assignment.data
        assert b'Employees' in assignment.data and b'PKWT' in assignment.data
        assert b'project_site_id=901' in assignment.data
        assert b'data-assignment-filter-site' not in assignment.data.split(b'<script>')[0]
        assert b'name="site_id" value="901"' in assignment.data
        assert b'project-workspace project-workforce-workspace' in assignment.data
        assert b'project-panel-eyebrow">Workforce Assignment' in assignment.data
        assert b'project-table-wrap project-assignment-table-wrap' in assignment.data
        assert b'project-workspace project-workforce-workspace' in pkwt.data
        assert b'project-pkwt-workspace' in pkwt.data
        assert b'project-kpis project-pkwt-kpis' in pkwt.data
        assert b'project-panel-eyebrow">Contract Authoring' in pkwt.data
        assert b'Project Morning' in shift.data
        assert b'aria-label="Project Navigation"' in shift.data
        assert b'Project Scheduling Navigation' in shift.data
        assert b'project-parent-tabs' in shift.data
        assert b'project_site_id=901' in shift.data
        assert b'data-shift-owner-site' not in shift.data.split(b'<script>')[0]
        assert re.search(
            rb'<a class="[^"]*project-parent-tab active"[^>]*aria-current="page">\s*'
            rb'(?:<span class="hr-binder-tab__icon"[^>]*>.*?</span>\s*)?'
            rb'<span class="hr-binder-tab__index">01</span>\s*'
            rb'<span class="hr-binder-tab__label">Shift</span>',
            shift.data, re.DOTALL,
        )
        assert re.search(
            rb'<a class="[^"]*project-parent-tab active"[^>]*aria-current="page">\s*'
            rb'(?:<span class="hr-binder-tab__icon"[^>]*>.*?</span>\s*)?'
            rb'<span class="hr-binder-tab__index">03</span>\s*'
            rb'<span class="hr-binder-tab__label">Break Time</span>',
            break_time.data, re.DOTALL,
        )
        assert re.search(
            rb'<a class="[^"]*project-parent-tab active"[^>]*aria-current="page">\s*'
            rb'(?:<span class="hr-binder-tab__icon"[^>]*>.*?</span>\s*)?'
            rb'<span class="hr-binder-tab__index">04</span>\s*'
            rb'<span class="hr-binder-tab__label">Holiday</span>',
            holiday.data, re.DOTALL,
        )
        assert b'aria-label="Project Workforce Navigation"' in capability.data
        assert b"employee-capability-hero" not in capability.data
        assert b"employee-capability-notice" not in capability.data
        assert b'data-project-site-id="901"' in capability.data
        assert b'data-capability-project-panel' not in capability.data
        assert b'id="capability-site-id"' not in capability.data
        assert b'project.employee@example.test' in capability.data
        assert re.search(
            rb'<a class="[^"]*project-parent-tab active"[^>]*aria-current="page">\s*'
            rb'(?:<span class="hr-binder-tab__icon"[^>]*>.*?</span>\s*)?'
            rb'<span class="hr-binder-tab__index">(?:05|06)</span>\s*'
            rb'<span class="hr-binder-tab__label">Employee Capability</span>',
            capability.data, re.DOTALL,
        )
        assert client.get("/dashboard/admin/projects/902/assignments").status_code == 404
        assert client.get("/dashboard/admin/projects/902/scheduling/shift-setup").status_code == 404
        assert client.get("/dashboard/admin/projects/902/workforce/employee-capabilities").status_code == 404
        assert client.get("/dashboard/admin/projects/902/scheduling/employee-capabilities").status_code == 404
        assert client.get(
            "/api/admin/employee-capabilities/effective"
            "?scope_type=TENANT&project_site_id=901&date=2026-09-25"
        ).status_code == 422
        project_effective = client.get(
            "/api/admin/employee-capabilities/effective"
            "?scope_type=SITE&site_id=901&project_site_id=901&date=2026-09-25"
        )
        assert project_effective.status_code == 200
        project_saved = client.post(
            "/api/admin/employee-capabilities/settings",
            json={
                "scope_type": "SITE",
                "site_id": 901,
                "project_site_id": 901,
                "effective_from": "2026-09-25",
                "capabilities": {"attendance.break_time": False},
            },
            headers={"X-CSRF-Token": "project-capability-csrf"},
        )
        assert project_saved.status_code == 200
        assert project_saved.get_json()["data"]["setting"]["site_id"] == 901
        global_assignment = client.get("/dashboard/admin/assignments")
        assert global_assignment.status_code == 200
        assert b'project-workforce-workspace' not in global_assignment.data
        global_shift = client.get("/dashboard/admin/policies?tab=shift&shift_tab=shift-setup")
        assert global_shift.status_code == 200
        assert b'data-shift-owner-site' in global_shift.data


def test_project_shift_actions_persist_reload_and_reject_scope_escape(project_workspace_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute("INSERT INTO sites(id, client_id, name, tenant_id, is_active, created_at) VALUES (904,901,'Sibling Project',901,1,CURRENT_TIMESTAMP)")
    page = "/dashboard/admin/projects/901/scheduling/shift-setup"
    base = "/dashboard/admin/settings/shift-workmode/shifts"
    payload = {"csrf_token":"project-actions", "name":"Project Night", "scope_type":"SITE", "site_id":"901", "start_time":"20:00", "end_time":"04:00", "is_active":"1"}
    with app.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session["csrf_token"] = "project-actions"
        response = client.post(base + "/create?project_site_id=901", data=payload)
        assert response.status_code == 402  # canonical subscription gate is retained
        presensi._activate_tenant_subscription(901, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
        response = client.post(base + "/create?project_site_id=901", data=payload)
        assert response.status_code == 302 and response.location.endswith(page)
        with sqlite3.connect(project_workspace_db) as conn:
            row = conn.execute("SELECT id,site_id,scope_type FROM shifts WHERE name='Project Night'").fetchone()
        assert row and row[1:] == (901, "SITE")
        assert b'Project Night' in client.get(page).data
        for overrides in ({"site_id":"904"}, {"scope_type":"CLIENT", "client_id":"901"}):
            assert client.post(base + "/create?project_site_id=901", data={**payload, **overrides}).status_code == 400
        assert client.post(base + f"/{row[0]}/update?project_site_id=904", data={**payload,"site_id":"904"}).status_code == 404
        updated = client.post(base + f"/{row[0]}/update?project_site_id=901", data={**payload,"name":"Project Evening"})
        assert updated.location.endswith(page)
        assert b'Project Evening' in client.get(page).data
        invalid = client.post(base + "/create?project_site_id=901", data={**payload,"name":""})
        assert invalid.location.endswith(page)
        deleted = client.post(base + f"/{row[0]}/delete?project_site_id=901", data={"csrf_token":"project-actions"})
        assert deleted.location.endswith(page)
        with sqlite3.connect(project_workspace_db) as conn:
            assert conn.execute("SELECT id FROM shifts WHERE id=? AND is_deleted=0",(row[0],)).fetchone() is None
            assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_project_assignment_actions_reject_sibling_scope_and_keep_return(project_workspace_db):
    app = presensi.create_app()
    app.config.update(TESTING=True)
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute("INSERT INTO sites(id, client_id, name, tenant_id, is_active, created_at) VALUES (904,901,'Sibling Project',901,1,CURRENT_TIMESTAMP)")
    base = "/dashboard/admin/assignments"
    with app.test_client() as client:
        _login(client)
        with client.session_transaction() as session:
            session["csrf_token"] = "project-actions"
        csrf = {"csrf_token":"project-actions"}
        assert client.post(base + "/901/end?project_site_id=904",data=csrf).status_code == 404
        assert client.post(base + "/901/delete?project_site_id=904",data=csrf).status_code == 404
        assert client.post(base + "/901/update?project_site_id=901",data={**csrf,"employee_id":"901","site_id":"904"}).status_code == 400
        assert client.post(base + "/create?project_site_id=901",data={**csrf,"employee_id":"901","site_id":"904"}).status_code == 400
        missing = client.post(base + "/create?project_site_id=901",data={**csrf,"site_id":"901"})
        assert missing.location.endswith("/projects/901/assignments")
        ended = client.post(base + "/901/end?project_site_id=901",data=csrf)
        assert ended.location.endswith("/projects/901/assignments")
        assert client.get(ended.location).status_code == 200
        with sqlite3.connect(project_workspace_db) as conn:
            assert conn.execute("SELECT status FROM assignments WHERE id=901").fetchone()[0] == "ENDED"
            assert conn.execute("PRAGMA foreign_key_check").fetchall() == []


def test_project_attendance_subtabs_and_deep_links(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        # 1. Base route and all subtabs render 200 OK
        resp_base = client.get("/dashboard/admin/projects/901/attendance?from=2026-09-07&to=2026-09-07")
        assert resp_base.status_code == 200
        assert b"Rekap Kalkulasi" in resp_base.data

        resp_events = client.get("/dashboard/admin/projects/901/attendance/events?from=2026-09-07&to=2026-09-07")
        assert resp_events.status_code == 200
        assert b"Project Employee" in resp_events.data
        assert b"Checkin" in resp_events.data or b"checkin" in resp_events.data

        resp_calc = client.get("/dashboard/admin/projects/901/attendance/calculations?from=2026-09-07&to=2026-09-07")
        assert resp_calc.status_code == 200
        assert b"Rekap Kalkulasi Harian" in resp_calc.data
        assert b"Project Employee" in resp_calc.data

        resp_corr = client.get("/dashboard/admin/projects/901/attendance/corrections?from=2026-09-07&to=2026-09-07")
        assert resp_corr.status_code == 200
        assert b"Koreksi" in resp_corr.data

        resp_leave = client.get("/dashboard/admin/projects/901/attendance/leave?from=2026-09-07&to=2026-09-07")
        assert resp_leave.status_code == 200
        assert b"Cuti" in resp_leave.data
        assert b"Project Employee" in resp_leave.data
        assert b"Annual" in resp_leave.data

        # 2. Backward compatibility redirect: ?tab= redirect to dedicated view
        redirect_calc = client.get("/dashboard/admin/projects/901/attendance?tab=calculations&from=2026-09-07&to=2026-09-07")
        assert redirect_calc.status_code == 302
        assert "/projects/901/attendance/calculations" in redirect_calc.location

        redirect_corr = client.get("/dashboard/admin/projects/901/attendance?tab=corrections&from=2026-09-07&to=2026-09-07")
        assert redirect_corr.status_code == 302
        assert "/projects/901/attendance/corrections" in redirect_corr.location

        redirect_leave = client.get("/dashboard/admin/projects/901/attendance?tab=leave&from=2026-09-07&to=2026-09-07")
        assert redirect_leave.status_code == 302
        assert "/projects/901/attendance/leave" in redirect_leave.location

        # 3. Invalid view returns 404
        assert client.get("/dashboard/admin/projects/901/attendance/invalid_view").status_code == 404

        # 4. Cross-tenant isolation: site 902 belongs to tenant 902
        assert client.get("/dashboard/admin/projects/902/attendance").status_code == 404
        assert client.get("/dashboard/admin/projects/902/attendance/calculations").status_code == 404


def test_project_attendance_filters_and_corrections_projection(project_workspace_db):
    # Insert a manual attendance request for site 901
    with sqlite3.connect(project_workspace_db) as conn:
        conn.execute(
            """
            INSERT INTO manual_attendance_requests (
                branch_id, employee_id, employee_name, date, action,
                time, reason, status, created_by_user_id, created_by_email, created_by_role, created_at
            ) VALUES (
                901, 901, 'Project Employee', '2026-09-07', 'checkin',
                '08:05:00', 'Lupa punch in mobile', 'PENDING', 903, 'project.employee@example.test', 'employee', CURRENT_TIMESTAMP
            )
            """
        )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        # 1. Corrections view displays the inserted manual request
        corr_resp = client.get("/dashboard/admin/projects/901/attendance/corrections?from=2026-09-07&to=2026-09-07")
        assert corr_resp.status_code == 200
        assert b"Lupa punch in mobile" in corr_resp.data
        assert b"Manual Request" in corr_resp.data
        assert b"PENDING" in corr_resp.data

        # 2. Search filter on events: matching vs non-matching
        search_match = client.get("/dashboard/admin/projects/901/attendance/events?from=2026-09-07&to=2026-09-07&q=Project")
        assert search_match.status_code == 200
        assert b"Project Employee" in search_match.data

        search_nomatch = client.get("/dashboard/admin/projects/901/attendance/events?from=2026-09-07&to=2026-09-07&q=NobodyFound")
        assert search_nomatch.status_code == 200
        assert b"Belum ada Attendance event" in search_nomatch.data

        # 3. Event type filter on events: checkin matches, checkout does not
        type_checkin = client.get("/dashboard/admin/projects/901/attendance/events?from=2026-09-07&to=2026-09-07&event_type=checkin")
        assert type_checkin.status_code == 200
        assert b"Project Employee" in type_checkin.data

        type_checkout = client.get("/dashboard/admin/projects/901/attendance/events?from=2026-09-07&to=2026-09-07&event_type=checkout")
        assert type_checkout.status_code == 200
        assert b"Belum ada Attendance event" in type_checkout.data



def test_project_scheduling_roster_and_patrol_ui_contracts(project_workspace_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _login(client)

        # 1. Roster workspace renders parent binder tab and project-workspace section seamlessly attached to frame
        roster_resp = client.get("/dashboard/admin/projects/901/scheduling")
        assert roster_resp.status_code == 200
        assert b'class="project-workspace project-roster-workspace"' in roster_resp.data
        assert b'class="roster-shell project-binder-frame" id="rosterWorkspace"' in roster_resp.data
        assert b'class="hr-settings-shell roster-workspace"' not in roster_resp.data
        # Ensure roster_workspace.css attaches project-binder-frame seamlessly and does not clobber tabs globally
        with open("static/css/roster_workspace.css", "rb") as css_f:
            css_data = css_f.read()
        assert b".roster-method-panel .tab-btn.hr-binder-tab" in css_data
        assert b"\n.tab-btn.hr-binder-tab {" not in css_data
        assert b"#rosterWorkspace > *:not(.project-binder-frame)" in css_data
        assert b".project-workspace #rosterWorkspace.project-binder-frame" in css_data

        # 2. Patrol workspace renders with correct breadcrumb, no negative margin binder-frame, and filtered queries
        patrol_resp = client.get("/dashboard/admin/projects/901/patrol?from=2026-09-07&to=2026-09-07&category=incident")
        assert patrol_resp.status_code == 200
        # Breadcrumb shows Patroli, not Workforce
        assert b"<span>/</span><span>Patroli</span>" in patrol_resp.data
        assert b"<span>/</span><span>Workforce</span>" not in patrol_resp.data
        # Uses clean .project-patrol-workspace without .project-binder-frame clipping
        assert b'class="project-patrol-workspace"' in patrol_resp.data
        assert b'class="project-binder-frame project-patrol-workspace"' not in patrol_resp.data
        # KPI cards present
        assert b"Total Kejadian" in patrol_resp.data
        assert b"Selesai / Teratasi" in patrol_resp.data
        assert b"Dalam Penanganan" in patrol_resp.data
        assert b"Insiden Kritis" in patrol_resp.data
