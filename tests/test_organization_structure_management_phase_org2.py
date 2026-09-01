import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import EmployeeServiceForbidden, EmployeeValidationError
from services.organization import (
    GradeService,
    JobLevelService,
    OrganizationChartService,
    OrganizationUnitService,
    PositionService,
)


@pytest.fixture()
def organization_db(tmp_path, monkeypatch):
    db_path = tmp_path / "organization_structure.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-organization-structure")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Organization Tenant', 'organization-tenant', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (2, 'Other Organization Tenant', 'other-organization-tenant', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (990, 'org.admin@test.local', 'Org Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (991, 'org.admin.tenant2@test.local', 'Org Admin Tenant 2', 'hr_superadmin', 'hash', 1, 'enterprise', 2, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenant_settings (
                tenant_id, timezone, locale, attendance_policy_json,
                payroll_policy_json, api_policy_json, module_preferences_json,
                company_profile_required, company_profile_completed, created_at, updated_at
            ) VALUES (1, 'Asia/Jakarta', 'id-ID', '{}', '{}', '{}', '{}', 0, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO company_profiles (
                tenant_id, company_name, legal_name, address_line_1, address_line_2,
                province, city, district, village, postal_code, country, timezone,
                default_currency, primary_contact_name, primary_contact_email,
                payroll_signer_name, payroll_signer_title, is_completed, completed_at,
                created_at, updated_at
            ) VALUES (
                1, 'Organization Tenant', 'Organization Tenant Legal', 'Jl Organization',
                'Tower Org', 'DKI Jakarta', 'Jakarta', 'Kebayoran', 'Gandaria',
                '12140', 'Indonesia', 'Asia/Jakarta', 'IDR', 'PIC Org',
                'pic.org@test.local', 'PIC Org', 'HR Manager', 1,
                CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            UPDATE company_profiles
            SET company_name = 'Organization Tenant',
                legal_name = 'Organization Tenant Legal',
                address_line_1 = 'Jl Organization',
                address_line_2 = 'Tower Org',
                province = 'DKI Jakarta',
                city = 'Jakarta',
                district = 'Kebayoran',
                village = 'Gandaria',
                postal_code = '12140',
                country = 'Indonesia',
                timezone = 'Asia/Jakarta',
                default_currency = 'IDR',
                primary_contact_name = 'PIC Org',
                primary_contact_email = 'pic.org@test.local',
                payroll_signer_name = 'PIC Org',
                payroll_signer_title = 'HR Manager',
                is_completed = 1,
                completed_at = CURRENT_TIMESTAMP
            WHERE tenant_id = 1
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, employee_number
            ) VALUES (
                9901, 'EMP-ORG-1', 'Organization Holder', 'holder.org@test.local',
                '0899000001', 'Jl Organization', 'Laki-laki', 'Belum Menikah',
                1, CURRENT_TIMESTAMP, 1, 'EMP-ORG-1'
            )
            """
        )
        presensi._ensure_organization_structure_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _actor(*, reveal_salary=False, tenant_id=1):
    permissions = {
        "organization.view": True,
        "organization.manage": True,
        "organization.structure.manage": True,
        "organization.position.manage": True,
        "organization.grade.manage": True,
    }
    if reveal_salary:
        permissions["organization.salary_range.view"] = True
    return {"id": 990, "role": "tenant_admin", "tenant_id": tenant_id, "permissions": permissions}


def _viewer_actor():
    return {"id": 990, "role": "tenant_admin", "tenant_id": 1, "permissions": {"organization.view": True}}


def _session_admin(client, *, tenant_id=1, user_id=None, email=None):
    user_id = user_id or (990 if tenant_id == 1 else 991)
    email = email or ("org.admin@test.local" if tenant_id == 1 else "org.admin.tenant2@test.local")
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": "hr_superadmin",
            "name": "Org Admin",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        sess["csrf_token"] = "csrf-organization"


def _columns(conn, table):
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _tables(conn):
    return {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}


def test_organization_schema_extends_active_sources_and_keeps_site_canonical(organization_db):
    conn = sqlite3.connect(organization_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_organization_structure_schema(conn)
        presensi._ensure_organization_structure_schema(conn)
        conn.commit()

        tables = _tables(conn)
        assert "sites" in tables
        assert "branches" in tables
        assert "organization_branches" not in tables
        assert "branch_sites" not in tables
        assert "grades" in tables

        assert {
            "tenant_id",
            "unit_code",
            "unit_type",
            "effective_start_date",
            "effective_end_date",
            "status",
            "sort_order",
            "legacy_source",
        } <= _columns(conn, "departments")
        assert {
            "tenant_id",
            "position_code",
            "organization_unit_id",
            "job_level_id",
            "grade_id",
            "reports_to_position_id",
            "headcount_limit",
            "status",
        } <= _columns(conn, "positions")
        assert {"tenant_id", "level_code", "hierarchy_rank", "status"} <= _columns(conn, "job_levels")
        assert {"organization_unit_id", "grade_id", "reports_to_position_id"} <= _columns(conn, "employee_employments")
    finally:
        conn.close()


def test_organization_structure_admin_routes_expose_services(organization_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-organization"}

    with flask_app.test_client() as client:
        _session_admin(client)
        created_unit = client.post(
            "/dashboard/admin/organization-structure/units",
            json={"unit_code": "OPS", "unit_name": "Operations", "unit_type": "DIVISION"},
            headers=headers,
        )
        unit_id = created_unit.get_json()["data"]["id"]
        created_level = client.post(
            "/dashboard/admin/organization-structure/levels",
            json={"level_code": "L3", "level_name": "Supervisor", "hierarchy_rank": 3},
            headers=headers,
        )
        created_grade = client.post(
            "/dashboard/admin/organization-structure/grades",
            json={"grade_code": "G3", "grade_name": "Grade 3", "grade_rank": 3, "minimum_salary": 4000000, "maximum_salary": 8000000},
            headers=headers,
        )
        created_position = client.post(
            "/dashboard/admin/organization-structure/positions",
            json={
                "position_code": "POS-MGR",
                "position_name": "Operations Manager",
                "organization_unit_id": unit_id,
                "job_level_id": created_level.get_json()["data"]["id"],
                "grade_id": created_grade.get_json()["data"]["id"],
            },
            headers=headers,
        )
        updated_unit = client.patch(
            f"/dashboard/admin/organization-structure/units/{unit_id}",
            json={"unit_name": "Operations Division"},
            headers=headers,
        )
        updated_level = client.patch(
            f"/dashboard/admin/organization-structure/levels/{created_level.get_json()['data']['id']}",
            json={"level_name": "Senior Supervisor", "hierarchy_rank": 4},
            headers=headers,
        )
        updated_grade = client.patch(
            f"/dashboard/admin/organization-structure/grades/{created_grade.get_json()['data']['id']}",
            json={"grade_name": "Grade 3A", "grade_rank": 4, "minimum_salary": 4500000, "maximum_salary": 8500000},
            headers=headers,
        )
        updated_position = client.patch(
            f"/dashboard/admin/organization-structure/positions/{created_position.get_json()['data']['id']}",
            json={"position_name": "Operations Lead", "organization_unit_id": unit_id},
            headers=headers,
        )
        inactive_position = client.post(
            f"/dashboard/admin/organization-structure/positions/{created_position.get_json()['data']['id']}/status",
            json={"status": "INACTIVE"},
            headers=headers,
        )
        deletable_position = client.post(
            "/dashboard/admin/organization-structure/positions",
            json={
                "position_code": "POS-TEMP",
                "position_name": "Temporary Operations",
                "organization_unit_id": unit_id,
            },
            headers=headers,
        )
        deleted_position = client.delete(
            f"/admin/organization/structure/positions/{deletable_position.get_json()['data']['id']}",
            json={},
            headers=headers,
        )
        page = client.get("/dashboard/admin/organization-structure")
        listing = client.get("/dashboard/admin/organization-structure/units")
        tree = client.get("/dashboard/admin/organization-structure/units/tree")
        chart = client.get("/dashboard/admin/organization-structure/chart")
        masked_grades = client.get("/dashboard/admin/organization-structure/grades")
        canonical_page = client.get("/admin/organization/structure")
        canonical_listing = client.get("/admin/organization/structure/units")
        canonical_tree = client.get("/admin/organization/structure/units/tree")
        canonical_chart = client.get("/admin/organization/structure/chart")

    assert created_unit.status_code == 201
    assert created_level.status_code == 201
    assert created_grade.status_code == 201
    assert created_position.status_code == 201
    assert updated_unit.get_json()["data"]["name"] == "Operations Division"
    assert updated_level.get_json()["data"]["name"] == "Senior Supervisor"
    assert updated_grade.get_json()["data"]["grade_name"] == "Grade 3A"
    assert updated_position.get_json()["data"]["name"] == "Operations Lead"
    assert inactive_position.get_json()["data"]["status"] == "INACTIVE"
    assert deletable_position.status_code == 201
    assert deleted_position.status_code == 200
    assert deleted_position.get_json()["data"]["deleted"] is True
    assert page.status_code == 200
    assert canonical_page.status_code == 200
    assert canonical_listing.status_code == 200
    assert canonical_tree.status_code == 200
    assert canonical_chart.status_code == 200
    assert b"Organization Structure" in page.data
    assert b"data-org-tabs" in page.data
    assert b"data-org-tab-target=\"org-positions\"" in page.data
    assert b"id=\"org-positions\" data-org-tab-panel hidden" in page.data
    assert b"id=\"org-units\" data-org-tab-panel" in page.data
    assert b"data-org-chart-filter=\"unit_type\"" in page.data
    assert b"data-org-chart-filter=\"position_state\"" in page.data
    assert b"organization-chart-summary" in page.data
    assert listing.status_code == 200
    assert listing.get_json()["data"][0]["unit_code"] == "OPS"
    assert tree.status_code == 200
    assert chart.status_code == 200
    assert chart.get_json()["data"][0]["positions"] == []
    assert chart.get_json()["data"][0]["summary"]["position_count"] == 0
    assert masked_grades.get_json()["data"][0]["minimum_salary"] is None


def test_new_tenant_organization_structure_is_empty_and_cannot_mutate_foreign_rows(organization_db):
    conn = sqlite3.connect(organization_db)
    conn.row_factory = sqlite3.Row
    try:
        units = OrganizationUnitService(conn)
        levels = JobLevelService(conn)
        grades = GradeService(conn)
        positions = PositionService(conn)
        unit = units.create_unit(_actor(), {"unit_code": "TENANT-A", "unit_name": "Tenant A Division"})
        level = levels.create_level(
            _actor(),
            {"level_code": "TENANT-A-L1", "level_name": "Tenant A Level", "hierarchy_rank": 101},
        )
        grade = grades.create_grade(
            _actor(),
            {"grade_code": "TENANT-A-G1", "grade_name": "Tenant A Grade", "grade_rank": 101},
        )
        position = positions.create_position(
            _actor(),
            {
                "position_code": "TENANT-A-P1",
                "position_name": "Tenant A Position",
                "organization_unit_id": unit["id"],
                "job_level_id": level["id"],
                "grade_id": grade["id"],
            },
        )
        conn.execute(
            """
            INSERT INTO departments (
                tenant_id, unit_code, name, unit_type, status, is_active,
                sort_order, legacy_source, created_at
            ) VALUES (NULL, 'LEGACY-NULL', 'Legacy Null Division', 'DIVISION',
                      'ACTIVE', 1, 0, 'legacy_test', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT INTO job_levels (
                tenant_id, level_code, name, hierarchy_rank, level_number,
                status, is_active, sort_order, legacy_source, created_at
            ) VALUES (NULL, 'LEGACY-NULL-L1', 'Legacy Null Level', 999, 999,
                      'ACTIVE', 1, 999, 'legacy_test', CURRENT_TIMESTAMP)
            """
        )
        conn.commit()
    finally:
        conn.close()

    provisioned = presensi._provision_tenant_foundation(
        tenant_name="Fresh Organization Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    assert provisioned["ok"] is True
    fresh_tenant_id = int(provisioned["tenant_id"])
    fresh_user_id = 992
    fresh_email = "org.admin.fresh@test.local"
    conn = sqlite3.connect(organization_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active, tier,
                tenant_id, created_at
            ) VALUES (?, ?, 'Fresh Org Admin', 'hr_superadmin', 'hash', 1,
                      'enterprise', ?, CURRENT_TIMESTAMP)
            """,
            (fresh_user_id, fresh_email, fresh_tenant_id),
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0,
                company_profile_completed = 1,
                updated_at = CURRENT_TIMESTAMP
            WHERE tenant_id = ?
            """,
            (fresh_tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-organization"}
    with flask_app.test_client() as client:
        _session_admin(
            client,
            tenant_id=fresh_tenant_id,
            user_id=fresh_user_id,
            email=fresh_email,
        )
        page = client.get("/dashboard/admin/organization-structure")
        unit_rows = client.get("/dashboard/admin/organization-structure/units")
        level_rows = client.get("/dashboard/admin/organization-structure/levels")
        grade_rows = client.get("/dashboard/admin/organization-structure/grades")
        position_rows = client.get("/dashboard/admin/organization-structure/positions")
        chart_rows = client.get("/dashboard/admin/organization-structure/chart")
        foreign_update = client.patch(
            f"/dashboard/admin/organization-structure/units/{unit['id']}",
            json={"unit_name": "Cross Tenant Mutation"},
            headers=headers,
        )
        foreign_level_update = client.patch(
            f"/dashboard/admin/organization-structure/levels/{level['id']}",
            json={"level_name": "Cross Tenant Level", "hierarchy_rank": 202},
            headers=headers,
        )
        foreign_grade_update = client.patch(
            f"/dashboard/admin/organization-structure/grades/{grade['id']}",
            json={"grade_name": "Cross Tenant Grade", "grade_rank": 202},
            headers=headers,
        )
        foreign_position_update = client.patch(
            f"/dashboard/admin/organization-structure/positions/{position['id']}",
            json={"position_name": "Cross Tenant Position"},
            headers=headers,
        )
        forged_create = client.post(
            "/dashboard/admin/organization-structure/units",
            json={"tenant_id": 1, "unit_code": "FORGED", "unit_name": "Forged Tenant"},
            headers=headers,
        )

    assert page.status_code == 200
    assert "Tenant A Division" not in page.get_data(as_text=True)
    assert "Legacy Null Division" not in page.get_data(as_text=True)
    assert unit_rows.get_json()["data"] == []
    assert level_rows.get_json()["data"] == []
    assert grade_rows.get_json()["data"] == []
    assert position_rows.get_json()["data"] == []
    assert chart_rows.get_json()["data"] == []
    assert foreign_update.status_code == 404
    assert foreign_level_update.status_code == 404
    assert foreign_grade_update.status_code == 404
    assert foreign_position_update.status_code == 404
    assert forged_create.status_code == 403

    conn = sqlite3.connect(organization_db)
    try:
        persisted_name = conn.execute("SELECT name FROM departments WHERE id = ?", (unit["id"],)).fetchone()[0]
        persisted_level = conn.execute("SELECT name FROM job_levels WHERE id = ?", (level["id"],)).fetchone()[0]
        persisted_grade = conn.execute("SELECT grade_name FROM grades WHERE id = ?", (grade["id"],)).fetchone()[0]
        persisted_position = conn.execute("SELECT name FROM positions WHERE id = ?", (position["id"],)).fetchone()[0]
    finally:
        conn.close()
    assert persisted_name == "Tenant A Division"
    assert persisted_level == "Tenant A Level"
    assert persisted_grade == "Tenant A Grade"
    assert persisted_position == "Tenant A Position"


def test_organization_structure_form_uses_holiday_style_compact_fields_with_wide_description():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/organization/structure/index.html").read_text(encoding="utf-8")
    dashboard_css = (root / "static/css/dashboard.css").read_text(encoding="utf-8")

    assert 'class="form-row organization-form-wide"' in template
    assert ".organization-form.form-grid{\n  grid-template-columns:repeat(auto-fit, minmax(220px, 1fr));" in dashboard_css
    assert ".organization-form.form-grid .form-row{\n  grid-template-columns:1fr;\n  gap:6px;" in dashboard_css
    assert ".organization-form.form-grid .organization-form-wide{\n  min-width:0;" in dashboard_css
    assert "@media (max-width:720px){" in dashboard_css


def test_organization_unit_service_validates_hierarchy_tenant_and_duplicates(organization_db):
    conn = sqlite3.connect(organization_db)
    conn.row_factory = sqlite3.Row
    try:
        service = OrganizationUnitService(conn)
        root = service.create_unit(_actor(), {"unit_code": "OPS", "unit_name": "Operations", "unit_type": "DIVISION"})
        child = service.create_unit(
            _actor(),
            {"unit_code": "OPS-SEC", "unit_name": "Security Operations", "parent_unit_id": root["id"]},
        )

        with pytest.raises(EmployeeValidationError):
            service.create_unit(_actor(), {"unit_code": "OPS", "unit_name": "Duplicate Operations"})
        with pytest.raises(EmployeeValidationError):
            service.update_unit(_actor(), root["id"], {"parent_unit_id": child["id"]})

        other = service.create_unit(
            _actor(tenant_id=2),
            {"tenant_id": 2, "unit_code": "OTHER", "unit_name": "Other Tenant Unit"},
        )
        with pytest.raises(EmployeeValidationError):
            service.create_unit(_actor(), {"unit_code": "BAD-PARENT", "unit_name": "Bad Parent", "parent_unit_id": other["id"]})

        tree = service.tree(_actor())
        operations = next(unit for unit in tree if unit["unit_code"] == "OPS")
        assert operations["children"][0]["unit_code"] == "OPS-SEC"
    finally:
        conn.close()


def test_job_level_grade_position_and_chart_services(organization_db):
    conn = sqlite3.connect(organization_db)
    conn.row_factory = sqlite3.Row
    try:
        units = OrganizationUnitService(conn)
        levels = JobLevelService(conn)
        grades = GradeService(conn)
        positions = PositionService(conn)

        unit = units.create_unit(_actor(), {"unit_code": "OPS", "unit_name": "Operations"})
        level = levels.create_level(_actor(), {"level_code": "L3", "level_name": "Supervisor", "hierarchy_rank": 3})
        grade = grades.create_grade(
            _actor(),
            {
                "grade_code": "G3",
                "grade_name": "Grade 3",
                "grade_rank": 3,
                "job_level_id": level["id"],
                "minimum_salary": 4000000,
                "maximum_salary": 8000000,
            },
        )
        manager = positions.create_position(
            _actor(),
            {
                "position_code": "POS-MGR",
                "position_name": "Operations Manager",
                "organization_unit_id": unit["id"],
                "job_level_id": level["id"],
                "grade_id": grade["id"],
            },
        )
        staff = positions.create_position(
            _actor(),
            {
                "position_code": "POS-STF",
                "position_name": "Operations Staff",
                "organization_unit_id": unit["id"],
                "reports_to_position_id": manager["id"],
            },
        )

        conn.execute(
            """
            INSERT INTO employee_employments (
                employee_id, tenant_id, employee_number, employment_status,
                employment_type, join_date, department_id, organization_unit_id,
                position_id, position_name, created_at, updated_at
            ) VALUES (
                9901, 1, 'EMP-ORG-1', 'active', 'permanent', '2026-01-01',
                ?, ?, ?, 'Operations Manager', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            ON CONFLICT(employee_id) DO UPDATE SET
                organization_unit_id = excluded.organization_unit_id,
                department_id = excluded.department_id,
                position_id = excluded.position_id,
                updated_at = CURRENT_TIMESTAMP
            """,
            (unit["id"], unit["id"], manager["id"]),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (
                990, 'Chart Client', 'Jl Chart', 'chart.client@test.local',
                '021990', 'Chart PIC', 'HR', '0899000', CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO sites (id, client_id, name, address, created_at)
            VALUES (991, 990, 'Chart Operational Site', 'Jl Site', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                employee_id, employee_user_id, client_id, site_id, branch_id,
                job_title, start_date, status, created_at, updated_at
            ) VALUES (
                9901, 9901, 990, 991, 991, 'Site Lead',
                '2026-07-18', 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()

        masked = grades.list_grades(_actor())
        assert masked[0]["minimum_salary"] is None
        assert grades.list_grades(_actor(reveal_salary=True), reveal_salary=True)[0]["minimum_salary"] == 4000000
        with pytest.raises(EmployeeServiceForbidden):
            grades.list_grades(_viewer_actor(), reveal_salary=True)
        with pytest.raises(EmployeeValidationError):
            grades.create_grade(_actor(), {"grade_code": "BAD", "grade_name": "Bad", "grade_rank": 4, "minimum_salary": 9, "maximum_salary": 1})
        with pytest.raises(EmployeeValidationError):
            positions.create_position(
                _actor(),
                {
                    "position_code": "POS-BAD",
                    "position_name": "Bad Reporting",
                    "organization_unit_id": unit["id"],
                    "reports_to_position_id": 999999,
                },
            )

        chart = OrganizationChartService(conn).chart(_actor())
        chart_unit = next(item for item in chart if item["id"] == unit["id"])
        by_code = {position["position_code"]: position for position in chart_unit["positions"]}
        assert chart_unit["summary"]["position_count"] == 2
        assert chart_unit["summary"]["filled_position_count"] == 1
        assert chart_unit["summary"]["vacant_position_count"] == 1
        assert chart_unit["summary"]["holder_count"] == 1
        assert by_code["POS-MGR"]["holders"][0]["employee_name"] == "Organization Holder"
        assert by_code["POS-MGR"]["holders"][0]["employee_number"] == "EMP-ORG-1"
        assert by_code["POS-MGR"]["holders"][0]["operational_assignment"]["site_name"] == "Chart Operational Site"
        assert by_code["POS-MGR"]["holders"][0]["operational_assignment"]["client_name"] == "Chart Client"
        assert by_code["POS-MGR"]["holders"][0]["operational_assignment"]["job_title"] == "Site Lead"
        assert by_code["POS-MGR"]["holders"][0]["operational_assignment"]["source"] == "assignment_operational_context"
        assert by_code["POS-MGR"]["is_vacant"] is False
        assert by_code["POS-STF"]["is_vacant"] is True
        assert by_code["POS-STF"]["reports_to_label"] == "POS-MGR - Operations Manager"
    finally:
        conn.close()


def test_position_delete_is_guarded_and_inactive_positions_are_hidden_from_chart(organization_db):
    conn = sqlite3.connect(organization_db)
    conn.row_factory = sqlite3.Row
    try:
        units = OrganizationUnitService(conn)
        positions = PositionService(conn)
        unit = units.create_unit(_actor(), {"unit_code": "HR", "unit_name": "Human Resources"})
        director = positions.create_position(
            _actor(),
            {"position_code": "HR-DIR", "position_name": "HR Director", "organization_unit_id": unit["id"]},
        )
        staff = positions.create_position(
            _actor(),
            {
                "position_code": "HR-STF",
                "position_name": "HR Staff",
                "organization_unit_id": unit["id"],
                "reports_to_position_id": director["id"],
            },
        )
        unused = positions.create_position(
            _actor(),
            {"position_code": "HR-TMP", "position_name": "Temporary HR", "organization_unit_id": unit["id"]},
        )
        lead = positions.create_position(
            _actor(),
            {"position_code": "HR-LEAD", "position_name": "HR Lead", "organization_unit_id": unit["id"]},
        )
        positions.create_position(
            _actor(),
            {
                "position_code": "HR-ASSIST",
                "position_name": "HR Assistant",
                "organization_unit_id": unit["id"],
                "reports_to_position_id": lead["id"],
            },
        )
        holder = conn.execute(
            """
            SELECT employee_id
            FROM employee_employments
            WHERE tenant_id = 1 AND deleted_at IS NULL
            LIMIT 1
            """
        ).fetchone()
        assert holder is not None
        conn.execute(
            "UPDATE employee_employments SET position_id = ? WHERE employee_id = ?",
            (director["id"], holder["employee_id"]),
        )
        conn.commit()

        with pytest.raises(EmployeeValidationError, match="employee"):
            positions.delete_position(_actor(), director["id"])
        with pytest.raises(EmployeeValidationError, match="atasan position"):
            positions.delete_position(_actor(), lead["id"])

        deleted = positions.delete_position(_actor(), unused["id"])
        assert deleted == {"id": unused["id"], "deleted": True}
        assert conn.execute("SELECT deleted_at FROM positions WHERE id = ?", (unused["id"],)).fetchone()["deleted_at"]

        positions.set_status(_actor(), director["id"], "INACTIVE")
        chart = OrganizationChartService(conn).chart(_actor())
        chart_unit = next(item for item in chart if item["id"] == unit["id"])
        chart_codes = {position["position_code"] for position in chart_unit["positions"]}
        assert "HR-DIR" not in chart_codes
        assert chart_codes == {"HR-STF", "HR-LEAD", "HR-ASSIST"}
        assert chart_unit["summary"]["position_count"] == 3
    finally:
        conn.close()


def test_position_actions_use_accessible_icons_and_delete_contract():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates" / "organization" / "structure" / "index.html").read_text(encoding="utf-8")
    script = (root / "static" / "js" / "organization_structure.js").read_text(encoding="utf-8")

    assert 'data-org-delete="{{ api.position_detail }}/{{ position.id }}"' in template
    assert 'aria-label="Edit position {{ position.name }}"' in template
    assert 'aria-label="Nonaktifkan position {{ position.name }}"' in template
    assert 'aria-label="Hapus position {{ position.name }}"' in template
    assert 'method: "DELETE"' in script
    assert "belum terhubung ke employee atau position bawahan" in script
