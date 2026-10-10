import hashlib
import hmac
import io
import json
import sqlite3
import sys
from pathlib import Path

import pytest
from flask import session
from werkzeug.datastructures import MultiDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from tests.test_outsource_enterprise_playwright_smoke import (
    _ServerThread,
    _free_port,
    _launch_chromium,
    _login_browser_context,
    sync_playwright,
)


def _payment_signature(payload: dict, secret: str) -> tuple[bytes, str]:
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    signature = hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()
    return raw, signature


@pytest.fixture()
def workforce_saas_baseline_db(tmp_path, monkeypatch):
    db_path = tmp_path / "workforce_saas_baseline.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-workforce-saas")
    presensi._init_db()

    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES
                (1, 'Client Alpha', 'Jakarta', 'alpha@test.local', '021',
                 'PIC Alpha', 'Ops', '0811', '2026-05-01 08:00:00'),
                (2, 'Client Beta', 'Bandung', 'beta@test.local', '022',
                 'PIC Beta', 'Ops', '0822', '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, is_active, created_at)
            VALUES
                (10, 1, 'Alpha Site', 1, '2026-05-01 08:00:00'),
                (20, 2, 'Beta Site', 1, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, client_id, site_id, created_at
            ) VALUES
                (100, 'alpha-admin@test.local', 'Alpha Admin', 'client_admin',
                 'hash', 1, 'enterprise', 1, 10, '2026-05-01 08:00:00'),
                (200, 'global-admin@test.local', 'Global Admin', 'hr_superadmin',
                 'hash', 1, 'enterprise', NULL, NULL, '2026-05-01 08:00:00'),
                (300, 'worker@test.local', 'Worker', 'employee',
                 'hash', 1, 'enterprise', 1, 10, '2026-05-01 08:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, client_id, site_id, branch_id,
                start_date, status, created_at
            ) VALUES
                (1000, 300, 1, 10, 10, '2026-05-01', 'ACTIVE', '2026-05-01 08:00:00'),
                (1001, 300, 2, 20, 20, '2026-05-01', 'ENDED', '2026-05-01 08:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    return db_path


def _session_user(client, *, user_id: int, email: str, role: str, client_id=None, site_id=None, tenant_id=None):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": user_id,
            "email": email,
            "role": role,
            "name": email,
            "tier": "enterprise",
            "client_id": client_id,
            "site_id": site_id,
            "tenant_id": tenant_id,
        }
        sess["csrf_token"] = "csrf-workforce-saas-baseline"


def _canonicalize_worker_scope() -> tuple[int, int]:
    tenant_id = presensi._default_tenant_id()
    employee_id = presensi._create_employee(
        nik="EMP-CANONICAL-300",
        name="Worker",
        email="worker@test.local",
        no_hp="0811000300",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        site_id=10,
        client_id=1,
        tenant_id=tenant_id,
    )
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 300", (tenant_id,))
        conn.execute(
            "UPDATE assignments SET tenant_id = ?, employee_id = ? WHERE id = 1000",
            (tenant_id, employee_id),
        )
        conn.commit()
    finally:
        conn.close()
    return tenant_id, employee_id


def _ensure_approved_payroll_authority(employee_email: str, period: str) -> int:
    employee = dict(presensi._employee_by_email(employee_email, only_active=False))
    cycle = presensi._resolve_pay_cycle(employee_email, period)
    conn = presensi._db_connect()
    try:
        presensi._ensure_timesheet_schema(conn)
        presensi._ensure_overtime_schema(conn)
        now = presensi._now_ts()
        conn.execute(
            """
            INSERT INTO timesheets (
                timesheet_key, timesheet_version, contract_version, tenant_id,
                employee_id, employee_user_id, employee_email, client_id, site_id,
                period_start, period_end, status, attendance_calculation_version,
                summary_json, source_calculation_ids_json, is_active,
                submitted_at, approved_at, locked_at, created_at, updated_at
            ) VALUES (?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'approved', ?, ?, '[]', 1,
                      ?, ?, ?, ?, ?)
            """,
            (
                f"workforce-baseline:{employee['id']}:{cycle['period_start']}:{cycle['period_end']}",
                presensi.TIMESHEET_VERSION,
                int(employee["tenant_id"]),
                int(employee["id"]),
                int(employee.get("user_id") or employee["id"]),
                employee_email,
                employee.get("client_id"),
                employee.get("site_id"),
                cycle["period_start"],
                cycle["period_end"],
                presensi.ATTENDANCE_CALCULATION_VERSION,
                json.dumps(
                    {
                        "attendance_days": 1,
                        "present_days": 1,
                        "scheduled_work_days": 1,
                        "absent_days": 0,
                        "late_days": 0,
                        "under_minimum_work_days": 0,
                        "off_days": 0,
                        "net_work_minutes": 480,
                    },
                    sort_keys=True,
                ),
                now,
                now,
                now,
                now,
                now,
            ),
        )
        timesheet_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
        conn.execute(
            """
            INSERT INTO overtime_period_locks (
                timesheet_id, tenant_id, employee_id, period_start, period_end,
                lock_version, status, is_active, reason, locked_at, created_at
            ) VALUES (?, ?, ?, ?, ?, 1, 'locked', 1, ?, ?, ?)
            """,
            (
                timesheet_id,
                int(employee["tenant_id"]),
                int(employee["id"]),
                cycle["period_start"],
                cycle["period_end"],
                "Workforce baseline canonical cutoff",
                now,
                now,
            ),
        )
        conn.commit()
        return timesheet_id
    finally:
        conn.close()


@pytest.mark.parametrize(
    "organization_type",
    [
        "single_branch",
        "multi_branch",
        "outsourcing_workforce",
    ],
)
def test_initial_tenant_admin_is_hr_superadmin_for_all_org_types(organization_type):
    assert presensi._initial_tenant_admin_role(organization_type) == "hr_superadmin"


def test_enterprise_suite_does_not_auto_enable_vertical_security_addons():
    addons = presensi._normalize_global_addons([presensi.ADDON_ENTERPRISE_TIER])

    assert presensi.ADDON_ENTERPRISE_TIER in addons
    assert presensi.ADDON_PATROL not in addons
    assert presensi.ADDON_PATROL_OPS not in addons


def test_outsourcing_security_recommends_patrol_and_guard_tour_addons():
    recommendation = presensi._package_recommendation_for_org_type(
        presensi.TENANT_ORG_OUTSOURCING,
        needs_guard_tour=True,
    )

    assert recommendation["recommended_package"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE
    assert recommendation["workforce_use_case"] == "security"
    assert recommendation["recommended_addons"] == [
        presensi.ADDON_PATROL,
        presensi.ADDON_PATROL_OPS,
    ]


def test_enterprise_profile_hides_vertical_menu_without_active_addons():
    profile = presensi._tenant_experience_profile(
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        presensi.TENANT_ORG_OUTSOURCING,
        addons=[],
    )
    visibility = presensi._dashboard_menu_visibility_for_profile(profile)

    assert visibility["guard_tour"] is False
    assert visibility["patroli_ops"] is False


def test_enterprise_profile_shows_vertical_menu_with_active_addons():
    profile = presensi._tenant_experience_profile(
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        presensi.TENANT_ORG_OUTSOURCING,
        addons=[presensi.ADDON_PATROL, presensi.ADDON_PATROL_OPS],
    )
    visibility = presensi._dashboard_menu_visibility_for_profile(profile)

    assert visibility["guard_tour"] is True
    assert visibility["patroli_ops"] is True


def test_policy_controls_toggle_guard_tour_and_patrol_ops_per_site(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant(
        "Outsource Policy Facilities",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="outsource-policy-facilities",
    )
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        source="test",
    )
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db,
        tenant_id=tenant_id,
        user_id=901,
        email="outsource.policy@test.local",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=901,
            email="outsource.policy@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        page = client.get("/dashboard/admin/policies?tab=policies&policy_child_tab=create")
        html = page.get_data(as_text=True)

        assert page.status_code == 200
        assert b"guard_tour_enabled" in page.data
        assert b"patrol_ops_enabled" in page.data
        assert 'data-policy-form' in html
        assert "Guard Tour" in html
        assert "Patroli Ops" in html

        created = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "scope_type": "SITE",
                "site_id": "10",
                "effective_from": "2026-06-01",
                "work_duration_minutes": "480",
                "grace_minutes": "10",
                "allow_gps": "1",
                "require_selfie": "0",
                "allow_qr": "1",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
                "guard_tour_enabled": "1",
                "patrol_ops_enabled": "1",
            },
        )

    assert created.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            """
            SELECT id, guard_tour_enabled, patrol_ops_enabled
            FROM employee_capability_attendance_rules
            WHERE tenant_id = ? AND site_id = 10
            ORDER BY id DESC
            LIMIT 1
            """,
            (tenant_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row is not None
    policy_id = row[0]
    assert row[1] == 1
    assert row[2] == 1

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=901,
            email="outsource.policy@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        updated = client.post(
            f"/dashboard/admin/policies/{policy_id}/update",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "scope_type": "SITE",
                "site_id": "10",
                "effective_from": "2026-06-01",
                "work_duration_minutes": "480",
                "grace_minutes": "10",
                "allow_gps": "1",
                "require_selfie": "0",
                "allow_qr": "1",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
                "guard_tour_enabled": "0",
                "patrol_ops_enabled": "0",
            },
        )

    assert updated.status_code == 302
    resolved = presensi._resolve_attendance_policy(10, 1, None, "2026-06-15")
    assert resolved["guard_tour_enabled"] == 0
    assert resolved["patrol_ops_enabled"] == 0


def test_client_admin_clients_api_is_limited_to_own_client(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
        )

        response = client.get("/api/clients")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert payload["data"] == [{"id": 1, "name": "Client Alpha"}]


def test_client_admin_sites_api_ignores_cross_client_filter(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
        )

        response = client.get("/api/sites?client_id=2")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert [site["id"] for site in payload["data"]] == [10]
    assert all(site["client_id"] == 1 for site in payload["data"])


def test_global_admin_sites_api_can_filter_by_requested_client(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=200,
            email="global-admin@test.local",
            role="hr_superadmin",
        )

        response = client.get("/api/sites?client_id=2")

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True
    assert [site["id"] for site in payload["data"]] == [20]
    assert all(site["client_id"] == 2 for site in payload["data"])


def test_assignment_listing_remains_anchored_to_site_client(workforce_saas_baseline_db):
    alpha_assignments = presensi._list_assignments_by_client(1)
    beta_assignments = presensi._list_assignments_by_client(2)

    assert [assignment["id"] for assignment in alpha_assignments] == [1000]
    assert [assignment["id"] for assignment in beta_assignments] == [1001]


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[1] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def test_phase2_3_schema_adds_tenant_and_hierarchy_foundation(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        assert {
            "tenants",
            "tenant_settings",
            "branches",
            "projects",
            "tenant_modules",
            "subscription_packages",
            "billing_plans",
            "subscriptions",
            "subscription_addons",
            "payment_webhook_events",
            "invoices",
            "tenant_api_keys",
            "tenant_api_usage_logs",
            "tenant_webhook_endpoints",
            "tenant_integrations",
            "operational_metric_snapshots",
            "patrol_analytics_snapshots",
            "workforce_intelligence_snapshots",
            "tenant_role_policies",
            "user_sessions",
            "sensitive_documents",
            "security_retention_runs",
            "login_monitoring_snapshots",
            "platform_background_jobs",
            "platform_health_snapshots",
            "platform_scaling_readiness_checks",
            "disaster_recovery_runs",
        } <= tables

        assert {"tenant_id", "organization_type"} <= _columns(conn, "clients")
        assert {"tenant_id", "branch_id", "project_id"} <= _columns(conn, "sites")
        assert {"tenant_id", "project_id"} <= _columns(conn, "assignments")
        assert {"tenant_id", "project_id"} <= _columns(conn, "attendance")
        assert {"tenant_id", "project_id", "site_id"} <= _columns(conn, "audit_logs")
        assert {"tenant_id", "branch_id", "project_id"} <= _columns(conn, "user_scopes")
        assert {"enable_shift_workmode_payroll_v2"} <= _columns(conn, "tenant_settings")

        tenant = conn.execute(
            "SELECT id, organization_type, status FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        assert tenant is not None
        assert tenant[1] == presensi.TENANT_ORG_OUTSOURCING
        assert tenant[2] == "active"

        settings = conn.execute(
            "SELECT tenant_id, timezone, locale FROM tenant_settings WHERE tenant_id = ?",
            (tenant[0],),
        ).fetchone()
        assert settings == (tenant[0], "Asia/Jakarta", "id-ID")
    finally:
        conn.close()


def test_shift_workmode_payroll_phase1_schema_is_additive(workforce_saas_baseline_db):
    presensi._init_db()
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tables = {
            row["name"]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        assert {
            "work_mode_policies",
            "employee_rosters",
        } <= tables
        assert "site_shift_availability" not in tables

        assert {
            "tenant_id",
            "code",
            "minimum_work_minutes",
            "is_overnight",
            "is_off_day",
            "updated_at",
        } <= _columns(conn, "shifts")
        assert {
            "work_mode_policy_id",
            "default_work_mode",
            "roster_required",
        } <= _columns(conn, "assignments")
        assert {
            "work_plan_dry_run_json",
            "official_calculation_source",
            "scheduled_work_days",
            "roster_source_days",
            "assignment_fallback_days",
            "off_days",
            "mobile_work_days",
            "onsite_work_days",
            "under_minimum_work_days",
            "potongan_under_minimum_work",
            "under_minimum_work_rate",
        } <= _columns(conn, "payroll")
        assert {
            "work_context",
            "mobile_task_context",
            "client_visit_context",
        } <= _columns(conn, "attendance")

        work_modes = {
            row["key"]: dict(row)
            for row in conn.execute(
                "SELECT * FROM work_mode_policies WHERE tenant_id IS NULL"
            ).fetchall()
        }
        assert {"ONSITE", "MOBILE", "HYBRID", "REMOTE", "CLIENT_VISIT"} <= set(work_modes)
        assert work_modes["ONSITE"]["requires_site_geofence"] == 1
        assert work_modes["MOBILE"]["allows_mobile_gps"] == 1
        assert work_modes["CLIENT_VISIT"]["requires_client_context"] == 1
        operational_modes = [row["key"] for row in presensi._list_operational_work_mode_policies(None, include_global=True)]
        assert operational_modes == ["ONSITE", "CLIENT_VISIT", "REMOTE"]

        assignment = conn.execute(
            "SELECT default_work_mode FROM assignments WHERE id = ?",
            (1000,),
        ).fetchone()
        assert assignment["default_work_mode"] is None
    finally:
        conn.close()


def test_shift_workmode_phase2_resolver_requires_roster(workforce_saas_baseline_db):
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    employee_id = presensi._create_employee(
        nik="EMP-R1C-300",
        name="Worker",
        email="worker@test.local",
        no_hp="0811000300",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        site_id=10,
        client_id=1,
        tenant_id=tenant_id,
    )

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO shifts (
                id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
            ) VALUES
                (501, 'Office Normal', 'OFFICE', '08:00', '17:00', 10, 480, 0, 0, 1, '2026-07-01 00:00:00'),
                (502, 'Ops Night', 'NIGHT', '17:00', '05:00', 15, 600, 1, 0, 1, '2026-07-01 00:00:00')
            """
        )
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 300", (tenant_id,))
        conn.execute(
            "UPDATE assignments SET tenant_id = ?, employee_id = ? WHERE id = 1000",
            (tenant_id, employee_id),
        )
        visit_policy = conn.execute(
            "SELECT id FROM work_mode_policies WHERE key = 'CLIENT_VISIT' AND tenant_id IS NULL"
        ).fetchone()
        visit_policy_id = int(visit_policy["id"])
        conn.commit()
    finally:
        conn.close()
    presensi._upsert_employee_roster(
        {
            "tenant_id": tenant_id,
            "employee_id": employee_id,
            "employee_user_id": 300,
            "assignment_id": 1000,
            "client_id": 1,
            "site_id": 10,
            "shift_id": 502,
            "work_mode_policy_id": visit_policy_id,
            "work_mode": "CLIENT_VISIT",
            "roster_date": "2026-07-08",
            "status": "scheduled",
            "source": "manual",
        }
    )

    assignment_plan = presensi._resolve_employee_work_plan(300, "2026-07-07")
    assert assignment_plan["source"] == "missing"
    assert assignment_plan["ready"] is False
    assert assignment_plan["shift_id"] is None
    assert assignment_plan["start_time"] is None
    assert assignment_plan["resolution_reason"] == "employee_roster_missing"
    assert assignment_plan["work_mode"] == "ONSITE"
    assert assignment_plan["work_mode_policy"]["requires_site_geofence"] is True

    roster_plan = presensi._resolve_employee_work_plan(300, "2026-07-08")
    assert roster_plan["source"] == "roster"
    assert roster_plan["ready"] is True
    assert roster_plan["assignment_id"] == 1000
    assert roster_plan["shift_id"] == 502
    assert roster_plan["start_time"] == "17:00"
    assert roster_plan["end_time"] == "05:00"
    assert roster_plan["is_overnight"] is True
    assert roster_plan["work_mode"] == "CLIENT_VISIT"
    assert roster_plan["work_mode_policy"]["allows_mobile_gps"] is True
    assert roster_plan["work_mode_policy"]["requires_task_context"] is True
    assert roster_plan["work_mode_policy"]["requires_client_context"] is True


def test_shift_workmode_phase3_attendance_readiness_and_snapshot_use_work_plan(workforce_saas_baseline_db):
    presensi._init_db()
    tenant_id, employee_id = _canonicalize_worker_scope()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO shifts (
                id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
            ) VALUES (
                601, 'Mobile Ops', 'MOBOPS', '13:00', '21:00',
                10, 480, 0, 0, 1, '2026-07-01 00:00:00'
            )
            """
        )
        client_visit_policy = conn.execute(
            "SELECT id FROM work_mode_policies WHERE key = 'CLIENT_VISIT' AND tenant_id IS NULL"
        ).fetchone()
        client_visit_policy_id = int(client_visit_policy["id"])
        conn.commit()
    finally:
        conn.close()
    presensi._upsert_employee_roster(
        {
            "tenant_id": tenant_id,
            "employee_id": employee_id,
            "employee_user_id": 300,
            "assignment_id": 1000,
            "client_id": 1,
            "site_id": 10,
            "shift_id": 601,
            "work_mode_policy_id": client_visit_policy_id,
            "work_mode": "CLIENT_VISIT",
            "roster_date": "2026-07-09",
            "status": "scheduled",
            "source": "manual",
        }
    )

    user = presensi.User(
        id=300,
        email="worker@test.local",
        role="employee",
        name="Worker",
        tier="enterprise",
        client_id=1,
        site_id=10,
        tenant_id=tenant_id,
    )
    readiness = presensi._attendance_readiness_for_user(
        user,
        action="checkin",
        method="gps",
        date_key="2026-07-09",
    )
    assert readiness["work_plan"]["source"] == "roster"
    assert readiness["work_plan"]["shift_id"] == 601
    assert readiness["work_plan"]["work_mode"] == "CLIENT_VISIT"
    assert readiness["location_validation"]["status"] == "mobile_gps"
    assert readiness["location_validation"]["requires_site_geofence"] is False

    employee = {"id": employee_id, "name": "Worker", "tenant_id": tenant_id}
    assignment = presensi._get_active_assignment(300)
    site = dict(presensi._get_site_by_id(10))
    record = presensi._create_attendance_record(
        employee=employee,
        employee_email="worker@test.local",
        action="checkin",
        method="gps",
        device_time="",
        source="test",
        assignment=assignment,
        site=site,
        policy={"allow_gps": 1, "allow_qr": 1, "require_selfie": 0, "strict_proof_required": 0},
        lat=0.0,
        lng=0.0,
        employee_user_id=300,
        work_plan=readiness["work_plan"],
        work_context="Area kerja lapangan",
        mobile_task_context="Patroli customer prioritas",
    )

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            """
            SELECT work_plan_source, scheduled_shift_id, scheduled_start,
                   scheduled_end, work_mode, location_validation_status,
                   work_context, mobile_task_context
            FROM attendance
            WHERE id = ?
            """,
            (record["id"],),
        ).fetchone()
    finally:
        conn.close()
    assert row["work_plan_source"] == "roster"
    assert row["scheduled_shift_id"] == 601
    assert row["scheduled_start"] == "13:00"
    assert row["scheduled_end"] == "21:00"
    assert row["work_mode"] == "CLIENT_VISIT"
    assert row["location_validation_status"] == "mobile_gps"
    assert row["work_context"] == "Area kerja lapangan"
    assert row["mobile_task_context"] == "Patroli customer prioritas"


def test_shift_workmode_phase3b_employee_v2_has_mobile_context_controls():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates" / "dashboard" / "employee_v2_page.html").read_text(encoding="utf-8")
    pages_js = (root / "static" / "js" / "employee_v2_pages.js").read_text(encoding="utf-8")

    assert "data-v2-work-context-panel" in template
    assert "data-v2-client-visit-context" in template
    assert "data-v2-mobile-task-context" in template
    assert "function renderWorkContext" in pages_js
    assert "function appendWorkContext" in pages_js
    assert 'formData.append("mobile_task_context"' in pages_js
    assert 'formData.append("client_visit_context"' in pages_js


def test_shift_workmode_phase4_payroll_dry_run_reads_work_plan_roster(workforce_saas_baseline_db):
    presensi._init_db()
    tenant_id, employee_id = _canonicalize_worker_scope()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO shifts (
                id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
            ) VALUES
                (701, 'Office Normal', 'OFFICE', '08:00', '17:00', 10, 480, 0, 0, 1, '2026-07-01 00:00:00'),
                (702, 'Off Day', 'OFF', '00:00', '00:00', 0, 0, 0, 1, 1, '2026-07-01 00:00:00')
            """
        )
        onsite_policy = conn.execute(
            "SELECT id FROM work_mode_policies WHERE key = 'ONSITE' AND tenant_id IS NULL"
        ).fetchone()
        onsite_policy_id = int(onsite_policy["id"])
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, employee_email, employee_name, date, time,
                action, method, source, created_at
            ) VALUES (
                ?, 'worker@test.local', 'Worker', '2026-07-01', '08:30',
                'checkin', 'gps', 'test', '2026-07-01 08:30:00'
            )
            """,
            (employee_id,),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, employee_email, employee_name, date, time,
                action, method, source, created_at
            ) VALUES (
                ?, 'worker@test.local', 'Worker', '2026-07-01', '13:00',
                'checkout', 'gps', 'test', '2026-07-01 13:00:00'
            )
            """,
            (employee_id,),
        )
        conn.commit()
    finally:
        conn.close()
    for shift_id, roster_date in ((701, "2026-07-01"), (702, "2026-07-02"), (701, "2026-07-03")):
        presensi._upsert_employee_roster(
            {
                "tenant_id": tenant_id,
                "employee_id": employee_id,
                "employee_user_id": 300,
                "assignment_id": 1000,
                "client_id": 1,
                "site_id": 10,
                "shift_id": shift_id,
                "work_mode_policy_id": onsite_policy_id,
                "work_mode": "ONSITE",
                "roster_date": roster_date,
                "status": "scheduled",
                "source": "manual",
            }
        )

    baseline = presensi._calculate_attendance_summary_by_cycle(
        "worker@test.local",
        "2026-07",
        "2026-07-01",
        "2026-07-03",
    )
    work_plan = presensi._calculate_attendance_summary_by_work_plan_cycle(
        "worker@test.local",
        "2026-07",
        "2026-07-01",
        "2026-07-03",
    )
    diff = presensi._attendance_summary_diff(baseline, work_plan)

    assert baseline["working_days"] == 3
    assert work_plan["working_days"] == 2
    assert work_plan["scheduled_work_days"] == 2
    assert work_plan["off_days"] == 1
    assert work_plan["attendance_days"] == 1
    assert work_plan["late_days"] == 1
    assert work_plan["absent_days"] == 1
    assert work_plan["under_minimum_work_days"] == 1
    assert work_plan["roster_source_days"] == 3
    assert work_plan["assignment_fallback_days"] == 0
    assert diff["working_days"] == {"baseline": 3, "work_plan": 2, "delta": -1}
    assert diff["under_minimum_work_days"] == {"baseline": 0, "work_plan": 1, "delta": 1}

    payroll_data = presensi._calculate_payroll("worker@test.local", "2026-07", 3100000)
    dry_run = payroll_data["work_plan_dry_run"]
    assert payroll_data["working_days"] == 31
    assert dry_run["work_plan"]["off_days"] == 1
    assert dry_run["work_plan"]["roster_source_days"] == 3
    assert dry_run["work_plan"]["scheduled_work_days"] == 2
    assert dry_run["work_plan"]["under_minimum_work_days"] == 1
    assert dry_run["diff"]["working_days"]["baseline"] == 31
    assert payroll_data["work_plan_dry_run_json"]

    with pytest.raises(ValueError, match="legacy_payroll_v2_control_retired"):
        presensi._set_shift_workmode_payroll_v2_enabled(tenant_id, True)
    with pytest.raises(ValueError, match="approved_timesheet_required_for_payroll"):
        presensi._create_payroll_record("worker@test.local", "2026-07", 3100000)


def test_shift_workmode_phase4b_payroll_dry_run_review_ui_markers():
    root = Path(presensi.__file__).resolve().parent
    admin_template = (root / "templates" / "dashboard" / "admin_payroll.html").read_text(encoding="utf-8")
    settings_template = (root / "templates" / "dashboard" / "admin_settings.html").read_text(encoding="utf-8")
    client_template = (root / "templates" / "dashboard" / "client.html").read_text(encoding="utf-8")
    client_js = (root / "static" / "js" / "client_dashboard.js").read_text(encoding="utf-8")

    assert "payrollDryRunSection" in admin_template
    assert "renderPayrollDryRun" in admin_template
    assert "Work Plan Diff" in admin_template
    assert "Work Plan Working Days" in admin_template
    assert "detailOfficialSource" in admin_template
    assert "data-payroll-v2-cutover" in settings_template
    assert "enable_shift_workmode_payroll_v2" in settings_template
    assert "payroll-dry-run-preview" in client_template
    assert "function payrollDryRunDetail" in client_js
    assert "Work Plan Working" in client_js
    assert "Official Source" in client_js


def test_shift_workmode_phase4c_payroll_v2_cutover_flag_is_retired(workforce_saas_baseline_db):
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    assert presensi._shift_workmode_payroll_v2_enabled(tenant_id) is False
    with pytest.raises(ValueError, match="legacy_payroll_v2_control_retired"):
        presensi._set_shift_workmode_payroll_v2_enabled(tenant_id, False)
    with pytest.raises(ValueError, match="legacy_payroll_v2_control_retired"):
        presensi._set_shift_workmode_payroll_v2_enabled(tenant_id, True)
    return

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 300", (tenant_id,))
        conn.execute(
            """
            INSERT INTO employees (
                id, tenant_id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, client_id, site_id, branch_id, created_at
            ) VALUES (
                300, ?, 'EMP-300', 'Worker', 'worker@test.local', '0811',
                'Jakarta', 'L', 'single', 1, 1, 10, 10, '2026-07-01 00:00:00'
            )
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO shifts (
                id, tenant_id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
            ) VALUES
                (801, ?, 'Office Normal', 'OFFICE', '08:00', '17:00', 10, 480, 0, 0, 1, '2026-07-01 00:00:00'),
                (802, ?, 'Off Day', 'OFF', '00:00', '00:00', 0, 0, 0, 1, 1, '2026-07-01 00:00:00')
            """,
            (tenant_id, tenant_id),
        )
        conn.execute(
            """
            UPDATE assignments
            SET tenant_id = ?, shift_id = 801, default_work_mode = 'ONSITE'
            WHERE id = 1000
            """,
            (tenant_id,),
        )
        onsite_policy = conn.execute(
            "SELECT id FROM work_mode_policies WHERE key = 'ONSITE' AND tenant_id IS NULL"
        ).fetchone()
        for shift_id, roster_date in ((801, "2026-07-01"), (802, "2026-07-02"), (801, "2026-07-03")):
            conn.execute(
                """
                INSERT INTO employee_rosters (
                    tenant_id, employee_user_id, assignment_id, client_id, site_id,
                    shift_id, work_mode_policy_id, work_mode, roster_date,
                    status, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    tenant_id,
                    300,
                    1000,
                    1,
                    10,
                    shift_id,
                    onsite_policy["id"],
                    "ONSITE",
                    roster_date,
                    "scheduled",
                    "manual",
                    "2026-07-01 00:00:00",
                ),
            )
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, employee_email, employee_name, date, time,
                action, method, source, created_at
            ) VALUES (
                ?, 300, 'worker@test.local', 'Worker', '2026-07-01', '08:30',
                'checkin', 'gps', 'test', '2026-07-01 08:30:00'
            )
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    presensi._set_shift_workmode_payroll_v2_enabled(tenant_id, False)
    baseline_payroll = presensi._calculate_payroll("worker@test.local", "2026-07", 3100000)
    assert baseline_payroll["official_calculation_source"] == "attendance_summary_by_cycle"
    assert baseline_payroll["payroll_v2_cutover_enabled"] == 0
    assert baseline_payroll["working_days"] == 31
    assert baseline_payroll["work_plan_dry_run"]["cutover_enabled"] is False

    presensi._set_shift_workmode_payroll_v2_enabled(tenant_id, True)
    work_plan_payroll = presensi._calculate_payroll("worker@test.local", "2026-07", 3100000)
    assert work_plan_payroll["official_calculation_source"] == "work_plan"
    assert work_plan_payroll["payroll_v2_cutover_enabled"] == 1
    assert work_plan_payroll["working_days"] == 2
    assert work_plan_payroll["absent_days"] == 1
    assert work_plan_payroll["off_days"] == 1
    assert work_plan_payroll["work_plan_dry_run"]["cutover_enabled"] is True

    payroll_id = presensi._create_payroll_record("worker@test.local", "2026-07", 3100000)
    payload = presensi._get_payroll_by_id(payroll_id)
    assert payload["official_calculation_source"] == "work_plan"
    assert payload["payroll_v2_cutover_enabled"] is True


def test_shift_workmode_phase5_master_shift_and_work_mode_helpers(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
    finally:
        conn.close()

    shift_id = presensi._create_shift(
        "Ops Night",
        "17:00",
        "05:00",
        15,
        tenant_id=tenant_id,
        code="OPS_NIGHT",
        minimum_work_minutes=600,
        is_overnight=1,
        is_off_day=0,
        is_active=1,
    )
    off_id = presensi._create_shift(
        "Roster Off",
        "00:00",
        "00:00",
        0,
        tenant_id=tenant_id,
        code="OFF",
        minimum_work_minutes=0,
        is_overnight=0,
        is_off_day=1,
        is_active=1,
    )
    shifts = {row["id"]: row for row in presensi._list_shifts(tenant_id, include_global=True)}
    assert shifts[shift_id]["code"] == "OPS_NIGHT"
    assert shifts[shift_id]["is_overnight"] == 1
    assert shifts[shift_id]["minimum_work_minutes"] == 600
    assert shifts[off_id]["is_off_day"] == 1

    policy_id = presensi._create_work_mode_policy(
        {
            "tenant_id": tenant_id,
            "key": "FIELD_OPS",
            "name": "Field Ops",
            "description": "Absensi lapangan dengan catatan tugas.",
            "requires_site_geofence": 0,
            "allows_mobile_gps": 1,
            "requires_selfie": 1,
            "requires_task_context": 1,
            "requires_client_context": 0,
            "requires_approval": 0,
            "is_active": 1,
        }
    )
    policies = {row["id"]: row for row in presensi._list_work_mode_policies(tenant_id, include_global=True)}
    assert policies[policy_id]["key"] == "FIELD_OPS"
    assert policies[policy_id]["allows_mobile_gps"] == 1
    assert policies[policy_id]["requires_task_context"] == 1
    assert any(row["tenant_id"] is None and row["key"] == "ONSITE" for row in policies.values())


def test_shift_workmode_phase5_shift_code_autogenerates_from_name():
    payload, error = presensi._shift_payload_from_form(
        MultiDict(
            {
                "name": "Shift Pagi",
                "code": "KODE_MANUAL_DIABAIKAN",
                "start_time": "08:00",
                "end_time": "17:00",
                "grace_minutes": "10",
                "minimum_work_minutes": "480",
                "is_active": "1",
            }
        ),
        tenant_id=1,
    )

    assert error is None
    assert payload["code"] == "SP"


def test_shift_workmode_phase5_shift_code_input_is_disabled():
    root = Path(presensi.__file__).resolve().parent
    policies_template = (root / "templates" / "dashboard" / "admin_policies.html").read_text(encoding="utf-8")

    assert 'data-shift-code-target disabled' in policies_template
    assert 'name="code"' not in policies_template


def test_shift_workmode_phase5_minimum_work_defaults_off_and_delete_ui():
    payload, error = presensi._shift_payload_from_form(
        MultiDict(
            {
                "name": "Shift Bebas",
                "start_time": "08:00",
                "end_time": "17:00",
                "minimum_work_minutes": "",
                "is_active": "1",
            }
        ),
        tenant_id=1,
    )
    root = Path(presensi.__file__).resolve().parent
    policies_template = (root / "templates" / "dashboard" / "admin_policies.html").read_text(encoding="utf-8")
    dashboard_styles = (root / "static" / "css" / "dashboard.css").read_text(encoding="utf-8")

    assert error is None
    assert payload["minimum_work_minutes"] == 0
    assert 'placeholder="0 - (default off)"' in policies_template
    assert "settings_shift_master_delete" in policies_template
    assert 'class="table shift-table"' in policies_template
    assert "<th>Action</th>" in policies_template
    shift_table_markup = policies_template.split('<table class="table shift-table"', 1)[1].split("</table>", 1)[0]
    assert shift_table_markup.count('<col class="shift-col-') == 8
    assert '<col class="shift-col-name" />' in policies_template
    assert '<col class="shift-col-scope" />' in policies_template
    assert '<col class="shift-col-actions" />' in policies_template
    assert "shift-action-btn" in policies_template
    assert 'aria-label="Edit shift {{ sh.name }}"' in policies_template
    assert 'aria-label="Hapus shift {{ sh.name }}"' in policies_template
    assert ".shift-table .shift-col-name{\n  width:15%;" in dashboard_styles
    assert ".shift-table .shift-col-scope{\n  width:17%;" in dashboard_styles
    assert ".shift-table .shift-col-status{\n  width:18%;" in dashboard_styles
    assert ".shift-table .shift-status-cell .work-rules-badges{\n  flex-wrap:wrap;" in dashboard_styles
    assert ".shift-table .shift-col-actions{\n  width:84px;" in dashboard_styles
    assert '<span class="work-rules-badge {{ \'global\' if is_global else \'ok\' }}">Global</span>' in policies_template


def test_shift_workmode_phase5_admin_settings_ui_markers():
    root = Path(presensi.__file__).resolve().parent
    settings_template = (root / "templates" / "dashboard" / "admin_settings.html").read_text(encoding="utf-8")
    policies_template = (root / "templates" / "dashboard" / "admin_policies.html").read_text(encoding="utf-8")
    base_template = (root / "templates" / "dashboard" / "base.html").read_text(encoding="utf-8")
    assert "Shift & Work Mode" not in settings_template
    assert "data-shift-master-ui" not in settings_template
    assert "data-work-mode-policy-ui" not in settings_template
    assert "Work Rules" in policies_template
    attendance_policy_block = policies_template.split(
        '{% if policy_tab != "shift" and policy_child_tab == "create" %}',
        1,
    )[1].split(
        '{% if policy_tab != "shift" and policy_child_tab == "list" %}',
        1,
    )[0]
    assert 'class="card" id="attendance-policy"' in attendance_policy_block
    assert "card-collapsible" not in attendance_policy_block
    assert "is-collapsed" not in attendance_policy_block
    assert "data-collapsible" not in attendance_policy_block
    assert "collapse-reset" not in attendance_policy_block
    assert "collapse-toggle" not in attendance_policy_block
    assert "data-shift-master-ui" in policies_template
    assert "data-shift-setup-flow" not in policies_template
    assert "Setup Shift & Jam Kerja" not in policies_template
    assert "Buat master shift tenant, termasuk off-day dan overnight." not in policies_template
    assert "data-work-mode-policy-ui" in policies_template
    assert "settings_shift_master_create" in policies_template
    assert "is_off_day" in policies_template
    assert '{% if wm.key == "ONSITE" %}Office{% elif wm.key == "CLIENT_VISIT" %}Visit{% elif wm.key == "REMOTE" %}Remote{% else %}{{ wm.name }}{% endif %}' in policies_template
    assert "FIELD_OPS" not in policies_template
    assert 'title="HR Management"' in base_template
    assert '<span class="nav-label">HR Management</span>' in base_template
    assert 'title="Work Rules"' not in base_template
    assert "Shift Setup" not in base_template
    assert "tab='shift_workmode'" not in base_template


def test_shift_r1f_site_availability_is_read_only_and_assignment_shift_is_not_written(workforce_saas_baseline_db):
    presensi._init_db()
    _tenant_id, employee_id = _canonicalize_worker_scope()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 300", (tenant_id,))
        conn.commit()
    finally:
        conn.close()

    shift_id = presensi._create_shift(
        "Ops Day",
        "08:00",
        "17:00",
        10,
        tenant_id=tenant_id,
        code="OPS_DAY",
        minimum_work_minutes=480,
        is_active=1,
    )
    presensi._set_site_shift_availability(10, [shift_id], shift_id, tenant_id=tenant_id)
    availability = presensi._site_shift_availability_map(tenant_id)
    assert availability == {}
    conn = presensi._db_connect()
    try:
        assert presensi._table_exists(conn, "site_shift_availability") is False
    finally:
        conn.close()
    assert presensi._site_shift_available(10, shift_id, tenant_id=tenant_id) is True

    visit_policy = next(
        row
        for row in presensi._list_operational_work_mode_policies(tenant_id, include_global=True)
        if row["key"] == "CLIENT_VISIT"
    )
    assignment_id = presensi._create_assignment(
        300,
        10,
        shift_id,
        "Guard",
        "2026-07-03",
        None,
        "ACTIVE",
        work_mode_policy_id=visit_policy["id"],
        default_work_mode="CLIENT_VISIT",
        employee_id=employee_id,
    )
    assignment = presensi._get_assignment_by_id(assignment_id)
    assert "shift_id" not in assignment
    assert assignment["work_mode_policy_id"] is None
    assert assignment["default_work_mode"] is None

    listed = {row["id"]: row for row in presensi._list_assignments()}
    assert listed[assignment_id]["shift_id"] is None
    assert listed[assignment_id]["shift_name"] is None
    assert listed[assignment_id]["default_work_mode"] is None

    plan = presensi._resolve_employee_work_plan(300, "2026-07-03")
    assert plan["source"] == "missing"
    assert plan["shift_id"] is None
    assert plan["resolution_reason"] == "employee_roster_missing"


def test_shift_r1f_site_and_assignment_shift_ui_is_deprecated():
    root = Path(presensi.__file__).resolve().parent
    sites_template = (root / "templates" / "organization" / "locations" / "index.html").read_text(encoding="utf-8")
    assignments_template = (root / "templates" / "dashboard" / "admin_assignments.html").read_text(encoding="utf-8")

    assert "data-site-shift-availability-ui" not in sites_template
    assert "available_shift_ids" not in sites_template
    assert "default_shift_id" not in sites_template
    assert "site-work-mode" not in sites_template
    assert "shift_mode" not in sites_template
    assert "data-assignment-shift-ui" not in assignments_template
    assert "data-assignment-workmode-ui" not in assignments_template
    assert 'name="work_mode_policy_id"' not in assignments_template
    assert "data-assignment-shift-select" not in assignments_template
    assert "site_shift_availability|tojson" not in assignments_template
    assert "HYBRID" not in assignments_template
    assert "MOBILE" not in assignments_template


def test_shift_workmode_phase7_roster_upsert_overrides_assignment(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id IN (200, 300)", (tenant_id,))
        conn.execute(
            """
            INSERT INTO employees (
                id, tenant_id, client_id, site_id, branch_id, nik, name, email,
                no_hp, address, gender, status_nikah, is_active, created_at
            ) VALUES (
                3000, ?, 1, 10, 10, 'R1G-3000', 'Worker',
                'worker@test.local', '0800', '-', 'L', 'single', 1, ?
            )
            """,
            (tenant_id, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    office_shift_id = presensi._create_shift(
        "Office Day",
        "08:00",
        "17:00",
        10,
        tenant_id=tenant_id,
        code="OFFICE_DAY",
        minimum_work_minutes=480,
        is_active=1,
    )
    visit_shift_id = presensi._create_shift(
        "Visit Day",
        "10:00",
        "18:00",
        10,
        tenant_id=tenant_id,
        code="VISIT_DAY",
        minimum_work_minutes=420,
        is_active=1,
    )
    presensi._set_site_shift_availability(
        10,
        [office_shift_id, visit_shift_id],
        office_shift_id,
        tenant_id=tenant_id,
    )
    visit_policy = next(
        row
        for row in presensi._list_operational_work_mode_policies(tenant_id, include_global=True)
        if row["key"] == "CLIENT_VISIT"
    )
    assignment_id = presensi._create_assignment(
        300,
        10,
        office_shift_id,
        "Field Staff",
        "2026-07-01",
        None,
        "ACTIVE",
        work_mode_policy_id=visit_policy["id"],
        default_work_mode="CLIENT_VISIT",
    )
    actor = presensi.User(
        id=200,
        email="global-admin@test.local",
        role="hr_superadmin",
        name="Global Admin",
        tier="enterprise",
        tenant_id=tenant_id,
    )
    payload, error = presensi._roster_payload_from_form(
        {
            "assignment_id": str(assignment_id),
            "roster_date": "2026-07-03",
            "shift_id": str(visit_shift_id),
            "work_mode_policy_id": str(visit_policy["id"]),
            "status": "scheduled",
            "notes": "Visit client",
        },
        actor,
    )
    assert error is None

    roster_id = presensi._upsert_employee_roster(payload, actor)
    rosters = presensi._list_employee_rosters(
        tenant_id=tenant_id,
        date_from="2026-07-01",
        date_to="2026-07-31",
    )
    roster = next(row for row in rosters if row["id"] == roster_id)
    assert roster["shift_id"] == visit_shift_id
    assert roster["work_mode"] == "CLIENT_VISIT"
    assert roster["notes"] == "Visit client"

    assignment_plan = presensi._resolve_employee_work_plan(300, "2026-07-02")
    assert assignment_plan["source"] == "missing"
    assert assignment_plan["shift_id"] is None
    assert assignment_plan["resolution_reason"] == "employee_roster_missing"

    roster_plan = presensi._resolve_employee_work_plan(300, "2026-07-03")
    assert roster_plan["source"] == "roster"
    assert roster_plan["shift_id"] == visit_shift_id
    assert roster_plan["work_mode"] == "CLIENT_VISIT"


def test_shift_workmode_phase7_roster_ui_markers():
    root = Path(presensi.__file__).resolve().parent
    base_template = (root / "templates" / "dashboard" / "base.html").read_text(encoding="utf-8")
    hr_sidebar = (root / "templates" / "dashboard" / "_hr_management_sidebar_children.html").read_text(encoding="utf-8")
    roster_template = (root / "templates" / "dashboard" / "admin_rosters.html").read_text(encoding="utf-8")
    dashboard_css = (root / "static" / "css" / "dashboard.css").read_text(encoding="utf-8")

    assert '_hr_management_sidebar_children.html' in base_template
    assert "admin.rosters" in hr_sidebar
    assert "data-roster-ui" in roster_template
    assert "data-roster-form" in roster_template
    assert "admin.rosters_save" in roster_template
    assert 'class="roster-form-grid roster-daily-form-grid"' in roster_template
    assert (
        ".roster-daily-form-grid { grid-template-columns:104px repeat(4, minmax(0, 1fr)); align-items:start; }" in roster_template
        or ".roster-daily-form-grid { grid-template-columns:repeat(5, minmax(0, 1fr)); align-items:start; }" in roster_template
    )
    assert (
        ".roster-list-panel { display:grid; grid-template-columns:minmax(0,1fr); gap:14px; min-width:0; width:100%; }" in roster_template
        or ".roster-list-panel { display:grid; gap:14px; }" in roster_template
    )
    assert (
        ".roster-list-filter-grid { grid-template-columns:repeat(2, minmax(0, 1fr)) max-content; padding-bottom:14px;" in roster_template
        and ".roster-list-filter-grid--month { grid-template-columns:repeat(3, minmax(0, 1fr)) max-content; }" in roster_template
    )
    assert ".roster-list-filter-grid .btn-row { align-self:end; flex-wrap:nowrap; gap:6px; width:max-content; }" in roster_template
    assert "display:inline-flex; align-items:center; justify-content:center;" in roster_template
    assert ".roster-daily-form-grid .form-row { grid-template-columns:1fr; gap:6px; align-content:start; }" in roster_template
    assert "Office" in roster_template
    assert "Visit" in roster_template
    assert "Remote" in roster_template
    assert "HYBRID" not in roster_template
    assert "MOBILE" not in roster_template
    assert ">Roster Harian</span>" in roster_template
    assert ">Atur Roster Harian<" not in roster_template
    assert (
        "Daftar Hasil Roster" in roster_template
        or "Atur, cari, dan lihat roster berdasarkan bulan, site, dan employee." in roster_template
    )
    assert "Tambahkan assignment ke roster pada tanggal dan pola kerja yang dipilih." not in roster_template
    assert "Tanggal sumber paling awal dipindahkan ke tanggal target." in roster_template
    assert "Gunakan ketika roster sudah disiapkan di luar sistem dan perlu dimasukkan melalui file CSV." in roster_template
    assert 'class="card roster-list-panel"' in roster_template
    assert 'Roster Harian Child Tabs' not in roster_template
    assert '{% if roster_tab == "daily" %}' in roster_template
    assert '{% else %}' in roster_template
    assert ".hr-settings-shell .roster-daily-binder-tabs" in dashboard_css
    assert "width:180px;" in dashboard_css
    assert '{{ list_rosters|length }} roster' in roster_template
    assert ">Apply</button>" in roster_template
    assert "Belum ada roster pada filter yang dipilih." in roster_template
    assert "Create / Update" not in roster_template
    assert 'aria-label="Work Schedule Workspace Tabs"' not in roster_template
    assert 'roster-daily-binder-tabs' not in roster_template
    assert 'data-roster-copy-selected' in roster_template
    assert 'data-modal-open="rosterImportModal"' in roster_template
    assert "Jarak antarhari tetap sama" in roster_template
    assert "roster sudah disiapkan di luar sistem" in roster_template
    assert "Kunci roster yang sudah siap" in roster_template
    assert "Kesiapan Lock Roster" in roster_template
    assert "Sudah dikunci" in roster_template
    assert "tombol Submit Roster diklik" in roster_template
    assert ">Copy Roster</span>" not in roster_template
    assert ">Shift Massal</span>" not in roster_template
    assert ">Import CSV</span>" not in roster_template
    assert ">Finalisasi</span>" not in roster_template


def test_shift_workmode_phase7b_bulk_copy_import_and_lock_helpers(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id IN (200, 300)", (tenant_id,))
        conn.execute(
            """
            INSERT INTO employees (
                id, tenant_id, client_id, site_id, branch_id, nik, name, email,
                no_hp, address, gender, status_nikah, is_active, created_at
            ) VALUES (
                3000, ?, 1, 10, 10, 'R1G-3000', 'Worker',
                'worker@test.local', '0800', '-', 'L', 'single', 1, ?
            )
            """,
            (tenant_id, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    day_shift_id = presensi._create_shift(
        "Bulk Day",
        "08:00",
        "17:00",
        10,
        tenant_id=tenant_id,
        code="BULK_DAY",
        minimum_work_minutes=480,
        is_active=1,
    )
    night_shift_id = presensi._create_shift(
        "Bulk Night",
        "17:00",
        "05:00",
        10,
        tenant_id=tenant_id,
        code="BULK_NIGHT",
        minimum_work_minutes=600,
        is_overnight=1,
        is_active=1,
    )
    presensi._set_site_shift_availability(10, [day_shift_id, night_shift_id], day_shift_id, tenant_id=tenant_id)
    office_policy = next(
        row
        for row in presensi._list_operational_work_mode_policies(tenant_id, include_global=True)
        if row["key"] == "ONSITE"
    )
    assignment_id = presensi._create_assignment(
        300,
        10,
        day_shift_id,
        "Roster Staff",
        "2026-07-01",
        None,
        "ACTIVE",
        work_mode_policy_id=office_policy["id"],
        default_work_mode="ONSITE",
    )
    actor = presensi.User(
        id=200,
        email="global-admin@test.local",
        role="hr_superadmin",
        name="Global Admin",
        tier="enterprise",
        tenant_id=tenant_id,
    )

    generated = presensi._roster_bulk_generate_from_form(
        {
            "employee_ids": "3000",
            "date_from": "2026-07-01",
            "date_to": "2026-07-02",
            "shift_pattern_ids": f"{day_shift_id},{night_shift_id}",
            "work_mode_policy_id": str(office_policy["id"]),
        },
        actor,
    )
    assert generated["summary"]["would_create"] == 2
    applied = presensi._shift_r1g_apply_batch(
        generated["batch_key"],
        generated["source_checksum"],
        actor,
    )
    assert applied["processed"] == 2

    copied = presensi._roster_copy_from_form(
        {
            "employee_ids": "3000",
            "source_from": "2026-07-01",
            "source_to": "2026-07-02",
            "target_from": "2026-07-08",
        },
        actor,
    )
    assert copied["processed"] == 2
    assert copied["target_from"] == "2026-07-08"
    assert copied["target_to"] == "2026-07-09"

    class CsvFile:
        filename = "roster.csv"

        def read(self):
            return (
                "employee_id,roster_date,shift_id,work_mode_policy_id,status,notes\n"
                f"3000,2026-07-10,{day_shift_id},{office_policy['id']},scheduled,CSV import\n"
            ).encode("utf-8")

    imported = presensi._roster_import_csv_from_file(CsvFile(), actor)
    assert imported["processed"] == 1
    assert imported["target_from"] == "2026-07-10"
    assert imported["target_to"] == "2026-07-10"

    evidence = presensi._list_employee_rosters(
        tenant_id=tenant_id,
        employee_id=3000,
        date_from="2026-07-08",
        date_to="2026-07-10",
    )
    assert [(row["roster_date"], row["source"]) for row in evidence] == [
        ("2026-07-08", "copy"),
        ("2026-07-09", "copy"),
        ("2026-07-10", "import"),
    ]

    before_lock = presensi._work_mode_roster_publish_readiness(
        tenant_id=tenant_id,
        site_id=10,
        employee_user_id=None,
        date_from="2026-07-01",
        date_to="2026-07-10",
    )
    assert before_lock["ready"] is True
    assert before_lock["locked_count"] == 0
    assert before_lock["unlocked_count"] >= 5
    locked = presensi._lock_employee_rosters(
        tenant_id=tenant_id,
        site_id=10,
        date_from="2026-07-01",
        date_to="2026-07-10",
        actor=actor,
    )
    assert locked >= 5
    after_lock = presensi._work_mode_roster_publish_readiness(
        tenant_id=tenant_id,
        site_id=10,
        employee_user_id=None,
        date_from="2026-07-01",
        date_to="2026-07-10",
    )
    assert after_lock["ready"] is True
    assert after_lock["locked_count"] == after_lock["target_count"]
    assert after_lock["unlocked_count"] == 0
    backfilled = presensi._publish_employee_rosters(
        tenant_id=tenant_id,
        site_id=10,
        employee_user_id=300,
        date_from="2026-07-10",
        date_to="2026-07-10",
        actor=actor,
        allow_locked_backfill=True,
    )
    assert backfilled["status"] == "PUBLISHED"

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=200,
            email="global-admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        repeated_lock = client.post(
            "/dashboard/admin/rosters/lock",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "month": "2026-05",
                "site_id": "10",
                "employee_user_id": "300",
                "date_from": "2026-07-10",
                "date_to": "2026-07-10",
            },
            follow_redirects=False,
        )
        with client.session_transaction() as session:
            messages = [message for _category, message in session.get("_flashes", [])]
        copied_route = client.post(
            "/dashboard/admin/rosters/copy",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "month": "2026-07",
                "employee_ids": "3000",
                "source_from": "2026-07-08",
                "source_to": "2026-07-09",
                "target_from": "2026-08-01",
            },
            follow_redirects=False,
        )
        imported_route = client.post(
            "/dashboard/admin/rosters/import",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "month": "2026-07",
                "roster_csv": (
                    io.BytesIO(
                        (
                            "employee_id,roster_date,shift_id,work_mode_policy_id,status,notes\n"
                            f"3000,2026-08-03,{day_shift_id},{office_policy['id']},scheduled,Route import\n"
                        ).encode("utf-8")
                    ),
                    "roster.csv",
                ),
            },
            content_type="multipart/form-data",
            follow_redirects=False,
        )
        template_download = client.get("/dashboard/admin/rosters/import-template")
        roster_evidence = client.get(
            "/dashboard/admin/rosters/table?roster_tab=daily&month=2026-07&site_id=10"
        )

    assert repeated_lock.status_code == 302
    assert "month=2026-07" in repeated_lock.headers["Location"]
    assert any("publication sudah ada" in message for message in messages)
    assert copied_route.status_code == 302
    assert "roster_tab=daily" in copied_route.headers["Location"]
    assert "month=2026-08" in copied_route.headers["Location"]
    assert imported_route.status_code == 302
    assert "roster_tab=daily" in imported_route.headers["Location"]
    assert "month=2026-08" in imported_route.headers["Location"]
    assert template_download.status_code == 200
    assert template_download.mimetype == "text/csv"
    assert "template_import_roster.csv" in template_download.headers["Content-Disposition"]
    assert template_download.get_data(as_text=True).strip() == (
        "employee_id,roster_date,shift_id,work_mode_policy_id,status,notes"
    )
    roster_html = roster_evidence.get_data(as_text=True)
    assert roster_evidence.status_code == 200
    roster_table_html = roster_html.split('class="table-wrap roster-list-table"', 1)[1].split('data-roster-pagination', 1)[0]
    assert 'roster-lock-action is-published' in roster_table_html
    assert 'data-source="copy"' in roster_table_html
    assert 'data-source="import"' in roster_table_html
    assert 'data-roster-column="source">Salin Roster</td>' in roster_table_html
    assert 'data-roster-column="source">Import Roster</td>' in roster_table_html
    assert 'data-roster-column="status">Scheduled</td>' in roster_table_html
    assert 'data-roster-column="lock">Published</td>' in roster_table_html
    assert 'data-roster-column="shift_code_time">BULK_DAY | 08:00 - 17:00</td>' in roster_table_html
    locked_evidence = presensi._list_employee_rosters(
        tenant_id=tenant_id, employee_id=3000, date_from="2026-07-10", date_to="2026-07-10",
    )
    assert locked_evidence[0]["approved_by_name"] == "Global Admin"
    payload, error = presensi._roster_payload_from_values(
        employee_id=3000,
        employee_user_id=300,
        tenant_id=tenant_id,
        client_id=1,
        site_id=10,
        assignment_id=None,
        roster_date="2026-07-10",
        shift_id=night_shift_id,
        work_mode_policy_id=office_policy["id"],
        actor=actor,
    )
    assert error is None
    with pytest.raises(ValueError):
        presensi._upsert_employee_roster(payload, actor)


def test_shift_workmode_phase7b_bulk_ui_markers():
    root = Path(presensi.__file__).resolve().parent
    roster_template = (root / "templates" / "dashboard" / "admin_rosters.html").read_text(encoding="utf-8")

    assert 'id="roster-mode"' in roster_template
    assert 'id="roster-bulk-field" hidden' in roster_template
    assert 'data-r1g-employee-selection' in roster_template
    assert 'admin.rosters_save' in roster_template
    assert 'admin.rosters_bulk_apply' in roster_template
    assert 'data-r1g-bulk-preview' in roster_template
    assert "data-roster-copy" in roster_template
    assert "data-roster-import" in roster_template
    assert "data-roster-lock" in roster_template
    assert roster_template.count('class="roster-form-grid roster-holiday-form-grid"') >= 1
    assert '.roster-holiday-form-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(220px, 1fr)); gap:10px; align-items:start; }' in roster_template
    assert '.roster-holiday-form-grid .form-row { grid-template-columns:1fr; gap:6px; align-content:start; }' in roster_template
    assert "admin.rosters_copy" in roster_template
    assert "admin.rosters_import" in roster_template
    assert "admin.rosters_import_template" in roster_template
    assert "admin.rosters_lock" in roster_template
    assert "Kesiapan dihitung ulang saat tombol Submit Roster diklik" in roster_template
    assert "Download Template CSV" in roster_template
    assert "Locked" in roster_template
    assert "Belum di-lock" in roster_template
    assert "approved_by_name" in roster_template
    assert "updated_by_name" in roster_template
    assert "Riwayat Publikasi Work Schedule" in roster_template
    assert "Siap Attendance" in roster_template
    assert "data-roster-publication-history" in roster_template
    assert "{% if not publish_readiness.ready %}disabled" not in roster_template



def test_shift_workmode_phase8_employee_v2_readiness_work_plan_summary(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
        conn.execute(
            "UPDATE sites SET tenant_id = ?, latitude = ?, longitude = ?, radius_meters = ? WHERE id = 10",
            (tenant_id, -6.2, 106.8, 150),
        )
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id IN (200, 300)", (tenant_id,))
        conn.execute(
            """
            INSERT INTO employees (
                id, tenant_id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, client_id, site_id, branch_id, created_at
            ) VALUES (
                300, ?, 'EMP-300', 'Worker', 'worker@test.local', '0811',
                'Jakarta', 'L', 'single', 1, 1, 10, 10, '2026-07-01 00:00:00'
            )
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    shift_id = presensi._create_shift(
        "Remote Friday",
        "09:00",
        "18:00",
        10,
        tenant_id=tenant_id,
        code="REMOTE_FRI",
        minimum_work_minutes=480,
        is_active=1,
    )
    presensi._set_site_shift_availability(10, [shift_id], shift_id, tenant_id=tenant_id)
    remote_policy = next(
        row
        for row in presensi._list_operational_work_mode_policies(tenant_id, include_global=True)
        if row["key"] == "REMOTE"
    )
    assignment_id = presensi._create_assignment(
        300,
        10,
        shift_id,
        "Remote Staff",
        "2026-07-01",
        None,
        "ACTIVE",
        work_mode_policy_id=remote_policy["id"],
        default_work_mode="REMOTE",
    )
    actor = presensi.User(
        id=200,
        email="global-admin@test.local",
        role="hr_superadmin",
        name="Global Admin",
        tier="enterprise",
        tenant_id=tenant_id,
    )
    payload, error = presensi._roster_payload_from_values(
        assignment_id=assignment_id,
        roster_date=presensi._today_key(),
        shift_id=shift_id,
        work_mode_policy_id=remote_policy["id"],
        actor=actor,
    )
    assert error is None
    presensi._upsert_employee_roster(payload, actor)
    employee_user = presensi.User(
        id=300,
        email="worker@test.local",
        role="employee",
        name="Worker",
        tier="enterprise",
        tenant_id=tenant_id,
    )

    readiness = presensi._attendance_readiness_for_user(employee_user, action="checkin", method="gps")
    summary = readiness["work_plan_summary"]
    assert readiness["work_plan"]["source"] == "roster"
    assert summary["source_label"] == "Roster"
    assert summary["shift_name"] == "Remote Friday"
    assert summary["radius_label"] == "150 m"
    assert summary["work_mode"] == "REMOTE"
    assert summary["work_mode_label"] == "Remote"
    assert summary["requires_task_context"] is True
    assert summary["requires_site_geofence"] is False
    assert readiness["location_validation"]["status"] == "mobile_gps"

    app = presensi.create_app()
    with app.test_request_context():
        dashboard = presensi._employee_dashboard_v2_payload(employee_user, "attendance_check")
    assert dashboard["attendance"]["work_plan"]["work_mode_label"] == "Remote"
    assert dashboard["attendance"]["work_plan"]["source_label"] == "Roster"


def test_shift_workmode_phase8_employee_v2_ui_markers():
    root = Path(presensi.__file__).resolve().parent
    page_template = (root / "templates" / "dashboard" / "employee_v2_page.html").read_text(encoding="utf-8")
    pages_js = (root / "static" / "js" / "employee_v2_pages.js").read_text(encoding="utf-8")

    assert "data-v2-work-plan-card" in page_template
    assert "attendance-work-plan-row" in page_template
    assert "data-v2-work-plan-status" in page_template
    assert "data-v2-work-plan-radius" in page_template
    assert "data-v2-payroll-work-plan-summary" in page_template
    assert "work_plan_summary" in pages_js
    assert "data-v2-work-plan-source" not in page_template
    assert "data-v2-work-plan-geofence" not in page_template
    assert "Remote" in pages_js


def test_shift_workmode_phase9_payroll_work_plan_review_helper():
    record = {
        "official_calculation_source": "attendance_summary_by_cycle",
        "scheduled_work_days": 22,
        "roster_source_days": 18,
        "assignment_fallback_days": 4,
        "off_days": 2,
        "mobile_work_days": 3,
        "onsite_work_days": 17,
        "work_plan_dry_run": {
            "enabled": True,
            "diff": {
                "working_days": {"baseline": 26, "work_plan": 22, "delta": -4},
                "under_minimum_work_days": {"baseline": 0, "work_plan": 1, "delta": 1},
                "roster_source_days": {"baseline": 0, "work_plan": 18, "delta": 18},
            },
            "work_plan": {
                "scheduled_work_days": 22,
                "roster_source_days": 18,
                "assignment_fallback_days": 4,
                "off_days": 2,
            },
        },
    }

    review = presensi._payroll_work_plan_review(record)
    assert review["status"] == "critical_diff"
    assert review["label"] == "Critical Diff"
    assert review["assignment_fallback_days"] == 4
    assert review["critical_diff_keys"] == ["under_minimum_work_days", "working_days"]
    assert review["cutover_ready"] is False

    summary = presensi._payroll_work_plan_review_summary([{**record, "work_plan_review": review}])
    assert summary["total_records"] == 1
    assert summary["fallback_records"] == 1
    assert summary["critical_diff_records"] == 1
    assert summary["cutover_ready"] is False


def test_shift_workmode_phase9_payroll_retired_review_is_archival_only():
    root = Path(presensi.__file__).resolve().parent
    payroll_template = (root / "templates" / "dashboard" / "admin_payroll.html").read_text(encoding="utf-8")
    payroll_js = (root / "static" / "js" / "payroll_workspace.js").read_text(encoding="utf-8")
    client_js = (root / "static" / "js" / "client_dashboard.js").read_text(encoding="utf-8")

    assert "data-payroll-work-plan-review" not in payroll_template
    assert "payrollReviewStatus" not in payroll_template
    assert "payrollWorkPlanReviewNote" not in payroll_template
    assert "payrollDryRunSection" not in payroll_template
    assert "work_plan_review" in payroll_js  # historical CSV contract remains
    assert "Critical Diff Keys" in payroll_js
    assert "Under Minimum Work Days" in payroll_js
    assert "/work-plan-review/" not in payroll_js
    assert "under_minimum_work_days" in client_js
    assert "Potongan Kurang Minimum" in client_js
    assert "recent_roster_audit" not in payroll_template
    assert "btnApprovePayroll" in payroll_template


def test_shift_workmode_phase10_payroll_v2_cutover_status_is_retired(workforce_saas_baseline_db):
    presensi._init_db()
    status = presensi._shift_workmode_payroll_v2_status(presensi._default_tenant_id())
    assert status["enabled"] is False
    assert status["retired"] is True
    assert status["official_source"] == "approved_timesheet_and_overtime"
    assert status["historical_sources"] == ["work_plan", "attendance_summary_by_cycle"]
    assert status["readiness"] == {
        "ready": True,
        "status": "retired",
        "blockers": [],
        "warnings": [],
    }
    return

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 300", (tenant_id,))
        conn.execute(
            """
            INSERT INTO shifts (
                id, tenant_id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active, created_at
            ) VALUES (
                910, ?, 'Cutover Office', 'CUTOVER', '08:00', '17:00',
                10, 480, 0, 0, 1, '2026-07-01 00:00:00'
            )
            """,
            (tenant_id,),
        )
        policy = conn.execute(
            "SELECT id FROM work_mode_policies WHERE key = 'ONSITE' AND tenant_id IS NULL"
        ).fetchone()
        conn.execute(
            """
            UPDATE assignments
            SET tenant_id = ?, shift_id = 910, work_mode_policy_id = ?, default_work_mode = 'ONSITE',
                start_date = '2026-07-01', end_date = NULL, status = 'ACTIVE'
            WHERE id = 1000
            """,
            (tenant_id, policy["id"]),
        )
        conn.execute(
            """
            INSERT INTO employee_rosters (
                tenant_id, employee_user_id, assignment_id, client_id, site_id,
                shift_id, work_mode_policy_id, work_mode, roster_date,
                status, source, locked_at, created_at
            ) VALUES (?, 300, 1000, 1, 10, 910, ?, 'ONSITE', '2026-07-01',
                      'scheduled', 'manual', '2026-07-01 10:00:00', '2026-07-01 00:00:00')
            """,
            (tenant_id, policy["id"]),
        )
        conn.commit()
    finally:
        conn.close()

    readiness = presensi._payroll_v2_cutover_readiness(tenant_id, period="2026-07")

    assert readiness["ready"] is True
    assert readiness["counts"]["active_assignments"] >= 1
    assert readiness["counts"]["missing_default_shift"] == 0
    assert readiness["counts"]["missing_default_work_mode"] == 0
    assert readiness["counts"]["assignment_fallback_expected_days"] > 0
    assert readiness["warnings"]
    assert readiness["rollback"]["tenant_setting"] == presensi.TENANT_SETTING_ENABLE_SHIFT_WORKMODE_PAYROLL_V2
    assert {item["key"] for item in readiness["production_smoke"]} >= {"attendance", "roster", "payroll", "export", "employee_v2", "rollback"}


def test_shift_workmode_phase10_cutover_ui_markers():
    root = Path(presensi.__file__).resolve().parent
    settings_template = (root / "templates" / "dashboard" / "admin_settings.html").read_text(encoding="utf-8")

    assert "data-payroll-v2-cutover-readiness" in settings_template
    assert "Pre-Cutover Checklist" in settings_template
    assert "Production Smoke" in settings_template
    assert "Roster Completeness" in settings_template
    assert "Fallback Days" in settings_template
    assert "rollback env" in settings_template


def test_shift_workmode_phase11_work_plan_review_approval_contract():
    record = {
        "official_calculation_source": "work_plan",
        "scheduled_work_days": 22,
        "roster_source_days": 22,
        "assignment_fallback_days": 0,
        "work_plan_dry_run": {"diff": {}, "work_plan": {"scheduled_work_days": 22}},
    }

    review = presensi._payroll_work_plan_review(record)
    assert review["status"] == "ready"
    assert review["review_approved"] is False
    assert review["cutover_ready"] is False

    approved_review = presensi._payroll_work_plan_review({
        **record,
        "work_plan_review_approved_by": "hr@test.local",
        "work_plan_review_approved_at": "2026-07-03 10:00:00",
    })
    assert approved_review["review_approved"] is True
    assert approved_review["cutover_ready"] is True

    summary = presensi._payroll_work_plan_review_summary([
        {**record, "work_plan_review": review},
        {**record, "work_plan_review": approved_review},
    ])
    assert summary["approved_records"] == 1
    assert summary["pending_approval_records"] == 1
    assert summary["cutover_ready"] is False


def test_shift_workmode_phase11_monitoring_and_backfill_are_retired(workforce_saas_baseline_db):
    presensi._init_db()
    status = presensi._shift_workmode_payroll_v2_status(presensi._default_tenant_id())
    assert status["retired"] is True
    assert status["monitoring"] == {"period": None, "totals": {}, "tenants": []}
    assert status["pilot_runbooks"] == []
    return

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 300", (tenant_id,))
        conn.execute(
            """
            UPDATE assignments
            SET tenant_id = ?, shift_id = NULL, work_mode_policy_id = NULL, default_work_mode = NULL,
                start_date = '2026-07-01', status = 'ACTIVE'
            WHERE id = 1000
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    readiness = presensi._payroll_v2_cutover_readiness(tenant_id, period="2026-07")
    assert readiness["ready"] is False
    assert readiness["backfill"]["priority"] == "high"
    assert any("default shift" in action for action in readiness["backfill"]["actions"])

    monitoring = presensi._payroll_v2_cutover_monitoring("2026-07")
    assert monitoring["totals"]["tenants"] >= 1
    assert monitoring["totals"]["blocked"] >= 1
    assert any(row["tenant_id"] == tenant_id for row in monitoring["tenants"])


def test_shift_workmode_phase11_cutover_ui_and_endpoint_markers():
    root = Path(presensi.__file__).resolve().parent
    app_text = (root / "app.py").read_text(encoding="utf-8")
    payroll_template = (root / "templates" / "dashboard" / "admin_payroll.html").read_text(encoding="utf-8")
    settings_template = (root / "templates" / "dashboard" / "admin_settings.html").read_text(encoding="utf-8")

    assert "payroll_work_plan_review_approve" in app_text
    assert "work-plan-review/approve" in app_text
    assert "data-payroll-work-plan-approval" in payroll_template
    assert "btnApproveWorkPlanReview" in payroll_template
    assert "Work Plan Review Approved" in payroll_template
    assert "data-payroll-v2-backfill-plan" in settings_template
    assert "data-payroll-v2-tenant-monitor" in settings_template
    assert "Monitor Cutover Akun Bisnis" in settings_template


def test_shift_workmode_phase12_default_policy_and_override_contract(workforce_saas_baseline_db):
    presensi._init_db()
    tenant_id = presensi._default_tenant_id()
    assert presensi._normalize_payroll_v2_default_policy("global_default") == "global_default"
    with pytest.raises(ValueError, match="legacy_payroll_v2_control_retired"):
        presensi._set_payroll_v2_default_policy_mode(tenant_id, "global_default")
    with pytest.raises(ValueError, match="legacy_payroll_v2_control_retired"):
        presensi._set_shift_workmode_payroll_v2_enabled(tenant_id, False)
    assert presensi._shift_workmode_payroll_v2_enabled(tenant_id) is False


def test_shift_workmode_phase12_runbook_monitoring_is_retired(workforce_saas_baseline_db):
    presensi._init_db()
    status = presensi._shift_workmode_payroll_v2_status(presensi._default_tenant_id())
    assert status["retired"] is True
    assert status["pilot_runbooks"] == []
    return

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        tenant_id = tenant["id"]
    finally:
        conn.close()

    actor = presensi.User(
        id=200,
        email="global-admin@test.local",
        role="hr_superadmin",
        name="Global Admin",
        tier="enterprise",
        tenant_id=tenant_id,
    )
    result = presensi._record_payroll_v2_pilot_runbook(
        tenant_id=tenant_id,
        actor=actor,
        period="2026-07",
        checklist={
            "attendance": True,
            "roster": True,
            "payroll": True,
            "export": True,
            "employee_v2": True,
            "rollback": True,
            "note": "pilot smoke",
        },
    )
    assert result["period"] == "2026-07"
    assert result["passed"] == 6

    runbooks = presensi._recent_payroll_v2_pilot_runbooks(tenant_id)
    assert runbooks
    assert (runbooks[0].get("details") or {}).get("period") == "2026-07"


def test_shift_workmode_phase12_ui_and_endpoint_markers():
    root = Path(presensi.__file__).resolve().parent
    app_text = (root / "app.py").read_text(encoding="utf-8")
    payroll_template = (root / "templates" / "dashboard" / "admin_payroll.html").read_text(encoding="utf-8")
    settings_template = (root / "templates" / "dashboard" / "admin_settings.html").read_text(encoding="utf-8")

    assert "payroll_work_plan_review_bulk_approve" in app_text
    assert "settings_payroll_v2_default_policy" in app_text
    assert "settings_payroll_v2_pilot_runbook" in app_text
    assert "settings_payroll_v2_sync_schedules" in app_text
    assert "_sync_employee_schedules_to_rosters" in app_text
    assert "btnBulkApproveWorkPlanReview" not in payroll_template
    assert "payrollReviewPendingApproval" not in payroll_template
    assert "btnApprovePayroll" in payroll_template
    assert "data-payroll-v2-default-policy" in settings_template
    assert "data-payroll-v2-pilot-runbook" in settings_template
    assert "data-payroll-v2-schedule-sync" in settings_template


def test_phase4_subscription_catalog_and_default_subscription_are_seeded(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        packages = {
            row["package_key"]
            for row in conn.execute("SELECT package_key FROM subscription_packages").fetchall()
        }
        assert {
            presensi.SUBSCRIPTION_PACKAGE_BASIC,
            presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
            presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
            presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        } <= packages

        tenant = conn.execute(
            "SELECT id FROM tenants WHERE slug = ?",
            (presensi.TENANT_DEFAULT_SLUG,),
        ).fetchone()
        subscription = conn.execute(
            """
            SELECT package_key, status, is_current
            FROM subscriptions
            WHERE tenant_id = ? AND is_current = 1
            """,
            (tenant["id"],),
        ).fetchone()
        assert subscription["package_key"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO
        assert subscription["status"] == presensi.SUBSCRIPTION_STATUS_ACTIVE
        assert subscription["is_current"] == 1
    finally:
        conn.close()


def test_phase4_subscription_activation_enables_package_and_addon_modules(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase 4 Tenant", "outsourcing")

    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_PATROL, presensi.ADDON_API_ACCESS],
        source="test",
    )
    summary = presensi._tenant_subscription_summary(tenant_id)

    assert subscription["package_key"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE
    assert summary["access_allowed"] is True
    assert presensi.ADDON_PATROL in summary["addons"]
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_CLIENT_ORGANIZATION) is True
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_GUARD_TOUR) is True
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_API_ACCESS) is True


def test_phase4_subscription_lifecycle_controls_module_access(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Lifecycle Tenant", "multi_branch")
    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
        status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
        addons=[presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )

    presensi._set_tenant_subscription_status(
        subscription["id"],
        presensi.SUBSCRIPTION_STATUS_PAST_DUE,
        grace_until="2099-12-31",
    )
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_ADVANCED_REPORTING) is True

    presensi._set_tenant_subscription_status(
        subscription["id"],
        presensi.SUBSCRIPTION_STATUS_SUSPENDED,
    )
    summary = presensi._tenant_subscription_summary(tenant_id)
    assert summary["access_allowed"] is False
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_MULTI_BRANCH) is False


def test_phase5_payment_webhook_activates_subscription_invoice_and_api_key(workforce_saas_baseline_db, monkeypatch):
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "payment-secret")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    payload = {
        "event_id": "evt-paid-001",
        "type": presensi.PAYMENT_EVENT_PAYMENT_SUCCEEDED,
        "gateway": "test_gateway",
        "data": {
            "tenant": {
                "name": "Paid Tenant",
                "slug": "paid-tenant",
                "organization_type": "outsourcing",
            },
            "client_id": 1,
            "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
            "addons": [presensi.ADDON_API_ACCESS],
            "invoice_id": "INV-PAID-001",
            "amount": 1500000,
            "currency": "IDR",
            "period_start": "2026-05-01",
            "period_end": "2026-05-31",
            "auto_generate_api_key": True,
        },
    }
    raw, signature = _payment_signature(payload, "payment-secret")

    with flask_app.test_client() as client:
        response = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": signature},
        )
        duplicate = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": signature},
        )

    assert response.status_code == 200
    body = response.get_json()
    assert body["ok"] is True
    assert body["duplicate"] is False
    assert body["result"]["api_key"]["plaintext_token"].startswith("gmi_")
    assert duplicate.status_code == 200
    assert duplicate.get_json()["duplicate"] is True

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant = conn.execute("SELECT id FROM tenants WHERE slug = 'paid-tenant'").fetchone()
        subscription = conn.execute(
            "SELECT package_key, status FROM subscriptions WHERE tenant_id = ? AND is_current = 1",
            (tenant["id"],),
        ).fetchone()
        invoice = conn.execute("SELECT status, amount_paid FROM invoices WHERE external_invoice_id = 'INV-PAID-001'").fetchone()
        events = conn.execute("SELECT processing_status FROM payment_webhook_events WHERE event_id = 'evt-paid-001'").fetchall()
        tenant_keys = conn.execute("SELECT token_hash, token_prefix FROM tenant_api_keys WHERE tenant_id = ?", (tenant["id"],)).fetchall()
        client_tokens = conn.execute("SELECT token_hash, token_prefix FROM api_client_tokens WHERE client_id = 1").fetchall()
    finally:
        conn.close()

    assert subscription["package_key"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE
    assert subscription["status"] == presensi.SUBSCRIPTION_STATUS_ACTIVE
    assert invoice["status"] == presensi.INVOICE_STATUS_PAID
    assert invoice["amount_paid"] == 1500000
    assert [row["processing_status"] for row in events] == ["processed"]
    assert len(tenant_keys) == 1
    assert len(client_tokens) == 1
    assert tenant_keys[0]["token_hash"] != tenant_keys[0]["token_prefix"]


def test_phase5_payment_webhook_rejects_invalid_signature(workforce_saas_baseline_db, monkeypatch):
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "payment-secret")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    payload = {
        "event_id": "evt-bad-signature",
        "type": presensi.PAYMENT_EVENT_PAYMENT_SUCCEEDED,
        "data": {"tenant_name": "Bad Signature Tenant"},
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

    with flask_app.test_client() as client:
        response = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": "bad"},
        )

    assert response.status_code == 401
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        event = conn.execute(
            "SELECT signature_valid, processing_status FROM payment_webhook_events WHERE event_id = 'evt-bad-signature'"
        ).fetchone()
    finally:
        conn.close()
    assert event == (0, "rejected")


def test_phase5_payment_failed_sets_past_due_grace_and_invoice(workforce_saas_baseline_db, monkeypatch):
    monkeypatch.setenv("PAYMENT_WEBHOOK_SECRET", "payment-secret")
    tenant_id = presensi._provision_tenant("Grace Tenant", "multi_branch", slug="grace-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
        status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
        addons=[presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    payload = {
        "event_id": "evt-failed-001",
        "type": presensi.PAYMENT_EVENT_PAYMENT_FAILED,
        "data": {
            "tenant_id": tenant_id,
            "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
            "addons": [presensi.ADDON_REPORTING_ADVANCED],
            "invoice_id": "INV-FAILED-001",
            "amount_due": 900000,
            "grace_until": "2099-12-31",
        },
    }
    raw, signature = _payment_signature(payload, "payment-secret")

    with flask_app.test_client() as client:
        response = client.post(
            "/api/payment/webhook",
            data=raw,
            content_type="application/json",
            headers={"X-Payment-Signature": signature},
        )

    assert response.status_code == 200
    summary = presensi._tenant_subscription_summary(tenant_id)
    assert summary["subscription"]["status"] == presensi.SUBSCRIPTION_STATUS_PAST_DUE
    assert summary["subscription"]["grace_until"] == "2099-12-31"
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_ADVANCED_REPORTING) is True

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        invoice = conn.execute(
            "SELECT status, amount_due FROM invoices WHERE external_invoice_id = 'INV-FAILED-001'"
        ).fetchone()
    finally:
        conn.close()
    assert invoice == (presensi.INVOICE_STATUS_PAST_DUE, 900000)


def test_phase6_tenant_api_key_management_rotation_and_revocation(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("API Tenant", "outsourcing", slug="api-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="ERP Key",
        scopes=["attendance", "employee"],
        source="test",
    )

    lookup = presensi._tenant_api_key_lookup(plaintext)
    assert lookup["id"] == key_row["id"]
    assert presensi._tenant_api_key_has_scope(lookup, "attendance") is True
    assert presensi._tenant_api_key_has_scope(lookup, "payroll") is False

    rotated, rotated_plaintext = presensi._rotate_tenant_api_key(key_row["id"])
    assert rotated is not None
    assert rotated_plaintext.startswith("gmi_")
    assert presensi._tenant_api_key_lookup(plaintext) is None
    assert presensi._tenant_api_key_lookup(rotated_plaintext)["id"] == rotated["id"]

    revoked = presensi._revoke_tenant_api_key(rotated["id"])
    assert revoked["status"] == presensi.TENANT_API_KEY_STATUS_REVOKED
    assert presensi._tenant_api_key_lookup(rotated_plaintext) is None


def test_phase6_tenant_api_authorization_logs_usage_and_rate_limits(workforce_saas_baseline_db, monkeypatch):
    tenant_id = presensi._provision_tenant("Usage Tenant", "outsourcing", slug="usage-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="BI Key",
        scopes=["reporting"],
        source="test",
    )

    ok, key, reason = presensi._authorize_tenant_api_request(plaintext, "reporting", "/api/platform/reports")
    assert ok is True
    assert key["id"] == key_row["id"]
    assert reason is None

    ok, _, reason = presensi._authorize_tenant_api_request(plaintext, "payroll", "/api/platform/payroll")
    assert ok is False
    assert reason == "scope_denied"

    monkeypatch.setattr(presensi, "TENANT_API_DEFAULT_DAILY_LIMIT", 2)
    ok, _, reason = presensi._authorize_tenant_api_request(plaintext, "reporting", "/api/platform/reports")
    assert ok is False
    assert reason == "rate_limited"

    state = presensi._tenant_api_rate_state(tenant_id, key_row["id"])
    assert state["key_total"] == 3
    assert state["key_blocked"] is True

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT status_code, scope, error_reason
            FROM tenant_api_usage_logs
            WHERE tenant_id = ?
            ORDER BY id
            """,
            (tenant_id,),
        ).fetchall()
    finally:
        conn.close()
    assert rows == [(200, "reporting", None), (403, "payroll", "scope_denied"), (429, "reporting", "rate_limited")]


def test_phase6_webhook_and_integration_registry(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Integration Tenant", "multi_branch", slug="integration-tenant")

    endpoint = presensi._register_tenant_webhook_endpoint(
        tenant_id,
        "ERP Webhook",
        "https://erp.example.test/webhooks/hris",
        ["attendance.created", "employee.updated"],
        secret="webhook-secret",
    )
    assert endpoint["status"] == presensi.WEBHOOK_ENDPOINT_STATUS_ACTIVE
    listed = presensi._list_tenant_webhook_endpoints(tenant_id)
    assert listed[0]["event_types"] == ["attendance.created", "employee.updated"]
    assert "secret_hash" not in listed[0]
    paused = presensi._set_tenant_webhook_status(endpoint["id"], presensi.WEBHOOK_ENDPOINT_STATUS_PAUSED)
    assert paused["status"] == presensi.WEBHOOK_ENDPOINT_STATUS_PAUSED
    assert presensi._list_tenant_webhook_endpoints(tenant_id) == []

    integration = presensi._upsert_tenant_integration(
        tenant_id,
        "External ERP",
        "External ERP",
        provider="custom_erp",
        config={"base_url": "https://erp.example.test"},
    )
    assert integration["integration_key"] == "external_erp"
    integrations = presensi._list_tenant_integrations(tenant_id)
    assert integrations[0]["provider"] == "custom_erp"
    assert integrations[0]["config"]["base_url"] == "https://erp.example.test"


def test_phase7_enterprise_security_foundation_covers_policy_sessions_documents_retention_and_login_monitoring(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Security Tenant", "outsourcing", slug="security-tenant")
    user = presensi.User(
        id=701,
        email="security.admin@test.local",
        role="client_admin",
        name="Security Admin",
        tier="enterprise",
        tenant_id=tenant_id,
        client_id=1,
        site_id=10,
    )

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (701, 'security.admin@test.local', 'Security Admin', 'client_admin',
                'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    policy = presensi._set_tenant_role_policy(
        tenant_id,
        "client_admin",
        {"sensitive_document.view": True, "audit.view": True},
    )
    assert policy["scope_type"] == "TENANT"
    assert presensi._tenant_user_has_permission(user, "sensitive_document.view") is True

    presensi._log_audit_event(
        "security_test",
        1,
        "CHECK",
        user,
        "Security audit check.",
        {"client_id": 1, "site_id": 10},
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        audit = conn.execute(
            """
            SELECT tenant_id, site_id
            FROM audit_logs
            WHERE entity_type = 'security_test'
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()
    assert audit["tenant_id"] == tenant_id
    assert audit["site_id"] == 10

    session_row = presensi._record_user_session(user)
    assert session_row["status"] == presensi.SECURITY_SESSION_ACTIVE
    assert presensi._list_user_sessions(701)[0]["id"] == session_row["id"]
    revoked = presensi._revoke_user_session(session_row["id"])
    assert revoked["status"] == presensi.SECURITY_SESSION_REVOKED
    assert presensi._list_user_sessions(701) == []

    document = presensi._register_sensitive_document(
        tenant_id,
        "Kontrak Rahasia",
        "contract",
        content="secret-content",
        classification=presensi.SECURITY_DOCUMENT_CONFIDENTIAL,
        employee_email="security.admin@test.local",
    )
    assert document["content_hash"]
    assert presensi._document_access_allowed(user, document) is True
    other_user = presensi.User(
        id=702,
        email="other@test.local",
        role="employee",
        tenant_id=tenant_id,
    )
    assert presensi._document_access_allowed(other_user, document) is False

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO audit_logs (
                entity_type, entity_id, action, actor_email, actor_user_id,
                tenant_id, client_id, branch_id, actor_role, summary,
                details_json, created_at
            ) VALUES ('retention_test', 1, 'OLD', 'system@test.local', NULL,
                ?, 1, 10, 'system', 'Old audit', '{}', '2020-01-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    retention = presensi._record_retention_evaluation(tenant_id, as_of="2026-05-28")
    assert any(item["data_type"] == "audit_logs" and item["eligible_count"] >= 1 for item in retention)

    for _ in range(5):
        presensi._record_login_attempt("security.admin@test.local", "10.1.1.1", False)
    monitoring = presensi._login_monitoring_summary(
        tenant_id,
        "security.admin@test.local",
        "10.1.1.1",
        window_minutes=60,
    )
    assert monitoring["failed_count"] >= 5
    assert monitoring["risk_level"] in {
        presensi.OPERATIONAL_RISK_HIGH,
        presensi.OPERATIONAL_RISK_CRITICAL,
    }


def test_phase9_1_login_monitoring_is_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Login Tenant A", "outsourcing", slug="login-tenant-a")
    tenant_b = presensi._provision_tenant("Login Tenant B", "outsourcing", slug="login-tenant-b")

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (801, 'login.a@test.local', 'Login A', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (802, 'login.b@test.local', 'Login B', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_a, tenant_b),
        )
        conn.commit()
    finally:
        conn.close()

    for _ in range(2):
        presensi._record_login_attempt("login.a@test.local", "10.9.0.1", False)
    for _ in range(4):
        presensi._record_login_attempt("login.b@test.local", "10.9.0.2", False)

    summary_a = presensi._login_monitoring_summary(tenant_a, window_minutes=60)
    summary_b = presensi._login_monitoring_summary(tenant_b, window_minutes=60)

    assert summary_a["failed_count"] == 2
    assert summary_b["failed_count"] == 4


def test_phase9_1_retention_evaluation_is_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Retention Tenant A", "outsourcing", slug="retention-tenant-a")
    tenant_b = presensi._provision_tenant("Retention Tenant B", "outsourcing", slug="retention-tenant-b")

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO audit_logs (
                entity_type, entity_id, action, actor_email, actor_user_id,
                tenant_id, actor_role, summary, details_json, created_at
            ) VALUES
                ('retention_test', 1, 'OLD', 'system@test.local', NULL, ?, 'system', 'Tenant A old audit', '{}', '2020-01-01 00:00:00'),
                ('retention_test', 2, 'OLD', 'system@test.local', NULL, ?, 'system', 'Tenant B old audit', '{}', '2020-01-01 00:00:00')
            """,
            (tenant_a, tenant_b),
        )
        conn.commit()
    finally:
        conn.close()

    retention_a = presensi._record_retention_evaluation(tenant_a, as_of="2026-05-28")
    retention_b = presensi._record_retention_evaluation(tenant_b, as_of="2026-05-28")
    audit_a = next(item for item in retention_a if item["data_type"] == "audit_logs")
    audit_b = next(item for item in retention_b if item["data_type"] == "audit_logs")

    assert audit_a["eligible_count"] == 1
    assert audit_b["eligible_count"] == 1


def test_phase9_1_login_monitoring_background_job_is_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Job Tenant A", "outsourcing", slug="job-tenant-a")
    tenant_b = presensi._provision_tenant("Job Tenant B", "outsourcing", slug="job-tenant-b")

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (811, 'job.a@test.local', 'Job A', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (812, 'job.b@test.local', 'Job B', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_a, tenant_b),
        )
        conn.commit()
    finally:
        conn.close()

    for _ in range(3):
        presensi._record_login_attempt("job.a@test.local", "10.9.1.1", False)
    for _ in range(6):
        presensi._record_login_attempt("job.b@test.local", "10.9.1.2", False)

    job = presensi._enqueue_background_job(
        presensi.SCALING_JOB_LOGIN_MONITORING,
        tenant_a,
        {"window_minutes": 60},
        priority=1,
    )
    completed = presensi._run_background_job(job["id"])
    result = json.loads(completed["result_json"])

    assert completed["status"] == presensi.SCALING_JOB_COMPLETED
    assert result["tenant_id"] == tenant_a
    assert result["failed_count"] == 3

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        snapshot = conn.execute(
            """
            SELECT tenant_id, failed_count, payload_json
            FROM login_monitoring_snapshots
            WHERE tenant_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (tenant_a,),
        ).fetchone()
    finally:
        conn.close()
    assert snapshot["tenant_id"] == tenant_a
    assert snapshot["failed_count"] == 3
    assert json.loads(snapshot["payload_json"])["tenant_id"] == tenant_a


def test_phase10_session_route_guard_denies_employee_and_missing_module(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Guard Tenant Basic", "outsourcing", slug="guard-tenant-basic")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        source="test",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (901, 'guard.basic.admin@test.local', 'Basic Admin', 'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (902, 'guard.basic.employee@test.local', 'Basic Employee', 'employee', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id, tenant_id),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=902,
            email="guard.basic.employee@test.local",
            role="employee",
            tenant_id=tenant_id,
        )
        employee_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

        _session_user(
            client,
            user_id=901,
            email="guard.basic.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        module_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert employee_response.status_code == 403
    assert module_response.status_code == 403
    assert module_response.get_json()["reason"] == "module_access_denied"


def test_phase10_session_route_guard_denies_suspended_and_expired_trial_subscription(workforce_saas_baseline_db):
    suspended_tenant = presensi._provision_tenant("Guard Suspended Tenant", "outsourcing", slug="guard-suspended-tenant")
    trial_tenant = presensi._provision_tenant("Guard Trial Tenant", "outsourcing", slug="guard-trial-tenant")
    suspended_subscription = presensi._activate_tenant_subscription(
        suspended_tenant,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
        source="test",
    )
    presensi._set_tenant_subscription_status(suspended_subscription["id"], presensi.SUBSCRIPTION_STATUS_SUSPENDED)
    presensi._activate_tenant_subscription(
        trial_tenant,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        status=presensi.SUBSCRIPTION_STATUS_TRIAL,
        period_end="2000-01-01",
        source="test",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES
                (911, 'guard.suspended@test.local', 'Suspended Admin', 'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00'),
                (912, 'guard.trial@test.local', 'Trial Admin', 'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (suspended_tenant, trial_tenant),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=911,
            email="guard.suspended@test.local",
            role="hr_superadmin",
            tenant_id=suspended_tenant,
        )
        suspended_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

        _session_user(
            client,
            user_id=912,
            email="guard.trial@test.local",
            role="hr_superadmin",
            tenant_id=trial_tenant,
        )
        trial_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert suspended_response.status_code == 402
    assert suspended_response.get_json()["reason"] == "subscription_inactive"
    assert trial_response.status_code == 402
    assert trial_response.get_json()["reason"] == "subscription_inactive"


def test_phase10_expired_trial_browser_navigation_renders_accessible_alert(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant(
        "Expired Trial Alert Tenant",
        "outsourcing",
        slug="expired-trial-alert-tenant",
    )
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        status=presensi.SUBSCRIPTION_STATUS_TRIAL,
        period_end="2000-01-01",
        source="test",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (913, 'expired.alert@test.local', 'Expired Trial Admin',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=913,
            email="expired.alert@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        browser_response = client.get(
            "/dashboard/admin/employees/create",
            headers={
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Sec-Fetch-Dest": "document",
            },
        )
        api_response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
            headers={"Accept": "application/json"},
        )

    html = browser_response.get_data(as_text=True)
    assert browser_response.status_code == 402
    assert browser_response.mimetype == "text/html"
    assert 'data-subscription-expired-alert' in html
    assert 'role="alertdialog"' in html
    assert 'aria-modal="true"' in html
    assert 'aria-describedby="subscription-expired-description subscription-expired-help"' in html
    assert "Masa Trial Telah Berakhir" in html
    assert "Hubungi administrator perusahaan atau tim layanan" in html
    assert "subscription_expired.js" in html
    assert api_response.status_code == 402
    assert api_response.is_json
    assert api_response.get_json()["reason"] == "subscription_inactive"


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_phase10_expired_trial_alert_browser_keyboard_and_light_theme(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant(
        "Expired Trial Browser Tenant",
        "outsourcing",
        slug="expired-trial-browser-tenant",
    )
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        status=presensi.SUBSCRIPTION_STATUS_TRIAL,
        period_end="2000-01-01",
        source="test",
    )
    email = "expired.alert.browser@test.local"
    user_id = presensi._create_user(
        name="Expired Trial Browser Admin",
        email=email,
        role="hr_superadmin",
        password="secret123",
        tenant_id=tenant_id,
        tier="enterprise",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.execute(
            "UPDATE users SET theme_preference = 'light' WHERE id = ?",
            (user_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"

    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 390, "height": 844})
            _login_browser_context(context, base_url, email)
            page = context.new_page()
            failures: list[str] = []
            page.on("pageerror", lambda error: failures.append(f"pageerror: {error}"))
            page.on(
                "console",
                lambda message: failures.append(f"console: {message.text}")
                if message.type == "error" and "Failed to load resource" not in message.text
                else None,
            )
            response = page.goto(
                f"{base_url}/dashboard/admin/employees/create",
                wait_until="networkidle",
            )
            dialog = page.locator("[data-subscription-expired-dialog]")
            retry = page.locator("[data-subscription-expired-retry]")
            logout = dialog.get_by_role("button", name="Keluar")

            assert response is not None and response.status == 402
            assert dialog.is_visible()
            assert dialog.get_attribute("role") == "alertdialog"
            assert page.locator("html").get_attribute("data-theme") == "light"
            assert page.evaluate("document.activeElement === document.querySelector('[data-subscription-expired-dialog]')")

            page.keyboard.press("Tab")
            assert retry.evaluate("element => element === document.activeElement")
            page.keyboard.press("Shift+Tab")
            assert logout.evaluate("element => element === document.activeElement")
            page.keyboard.press("Escape")
            assert dialog.is_visible()
            assert failures == []

            context.close()
            browser.close()
    finally:
        server.stop()


def test_phase10_tenant_api_key_guard_enforces_scope_and_subscription(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("API Guard Tenant", "outsourcing", slug="api-guard-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="Attendance Only",
        scopes=["attendance"],
        source="test",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        ok_response = client.get(
            "/api/platform/attendance/summary",
            headers={"X-API-Key": plaintext},
        )
        denied_response = client.get(
            "/api/platform/payroll/summary",
            headers={"X-API-Key": plaintext},
        )

    assert ok_response.status_code == 200
    assert ok_response.get_json()["data"]["tenant_id"] == tenant_id
    assert denied_response.status_code == 403
    assert denied_response.get_json()["reason"] == "scope_denied"

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT status_code, scope, error_reason
            FROM tenant_api_usage_logs
            WHERE tenant_id = ? AND api_key_id = ?
            ORDER BY id
            """,
            (tenant_id, key_row["id"]),
        ).fetchall()
    finally:
        conn.close()
    assert rows == [(200, "attendance", None), (403, "payroll", "scope_denied")]


def test_phase10_tenant_api_key_guard_denies_inactive_subscription(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("API Suspended Tenant", "outsourcing", slug="api-suspended-tenant")
    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="Suspended API Key",
        scopes=["attendance"],
        source="test",
    )
    presensi._set_tenant_subscription_status(subscription["id"], presensi.SUBSCRIPTION_STATUS_SUSPENDED)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        response = client.get(
            "/api/platform/attendance/summary",
            headers={"X-API-Key": plaintext},
        )

    assert response.status_code == 402
    assert response.get_json()["reason"] == "subscription_inactive"

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            """
            SELECT status_code, scope, error_reason
            FROM tenant_api_usage_logs
            WHERE tenant_id = ? AND api_key_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (tenant_id, key_row["id"]),
        ).fetchone()
    finally:
        conn.close()
    assert row == (402, "attendance", "subscription_inactive")


def test_phase11_tenant_admin_client_and_site_api_are_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Management Tenant A", "outsourcing", slug="management-tenant-a")
    tenant_b = presensi._provision_tenant("Management Tenant B", "outsourcing", slug="management-tenant-b")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_a,))
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 2", (tenant_b,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_a,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 20", (tenant_b,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (921, 'tenant.admin.a@test.local', 'Tenant Admin A',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_a,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=921,
            email="tenant.admin.a@test.local",
            role="hr_superadmin",
            tenant_id=tenant_a,
        )
        clients_response = client.get("/api/clients")
        sites_response = client.get("/api/sites")
        cross_site_response = client.get("/api/sites?client_id=2")

    assert [item["id"] for item in clients_response.get_json()["data"]] == [1]
    assert [item["id"] for item in sites_response.get_json()["data"]] == [10]
    assert cross_site_response.get_json()["data"] == []


def test_phase11_branch_admin_site_api_is_branch_scoped(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Branch Scope Tenant", "outsourcing", slug="branch-scope-tenant")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id IN (10, 20)", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (922, 'branch.admin@test.local', 'Branch Admin',
                'client_admin', 'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=922,
            email="branch.admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
            tenant_id=tenant_id,
        )
        response = client.get("/api/sites")

    site_ids = [item["id"] for item in response.get_json()["data"]]
    assert site_ids == [10]
    assert 20 not in site_ids


def test_phase11_package_downgrade_blocks_enterprise_module(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Downgrade Tenant", "outsourcing", slug="downgrade-tenant")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (923, 'downgrade.admin@test.local', 'Downgrade Admin',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        source="test",
    )
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_OPERATIONAL_MONITORING) is True
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        source="test",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=923,
            email="downgrade.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        response = client.post(
            "/api/tenant/operational/snapshot",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_OPERATIONAL_MONITORING) is False
    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase11_client_admin_cannot_access_platform_owner_route(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            client_id=1,
            site_id=10,
        )
        response = client.get("/api/owner/addons")

    assert response.status_code == 403


def test_phase11_api_key_cannot_request_other_tenant(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("API Tenant A", "outsourcing", slug="api-tenant-a")
    tenant_b = presensi._provision_tenant("API Tenant B", "outsourcing", slug="api-tenant-b")
    presensi._activate_tenant_subscription(
        tenant_a,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    _key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_a,
        label="Tenant A Key",
        scopes=["attendance"],
        source="test",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        response = client.get(
            f"/api/platform/attendance/summary?tenant_id={tenant_b}",
            headers={"X-API-Key": plaintext},
        )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "tenant_scope_denied"


def test_phase12_employee_cannot_access_payroll_route(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=300,
            email="worker@test.local",
            role="employee",
            client_id=1,
            site_id=10,
        )
        response = client.get("/api/payroll/list")

    assert response.status_code == 403


def test_phase12_suspended_tenant_denied_on_payroll_route(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Suspended Payroll Tenant", "outsourcing", slug="suspended-payroll-tenant")
    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        source="test",
    )
    presensi._set_global_addons([presensi.ADDON_PAYROLL])
    presensi._set_tenant_subscription_status(subscription["id"], presensi.SUBSCRIPTION_STATUS_SUSPENDED)
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (941, 'suspended.payroll@test.local', 'Suspended Payroll',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=941, email="suspended.payroll@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/payroll/list")

    assert response.status_code == 402
    assert response.get_json()["reason"] == "subscription_inactive"


def test_phase12_package_without_payroll_module_denied(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Basic Payroll Tenant", "outsourcing", slug="basic-payroll-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        source="test",
    )
    presensi._set_global_addons([presensi.ADDON_PAYROLL])
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (942, 'basic.payroll@test.local', 'Basic Payroll',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=942, email="basic.payroll@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/payroll/list")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase6_hris_pro_payroll_module_generates_and_lists_without_legacy_addon(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase 6 Payroll Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    tenant_id = result["tenant_id"]
    presensi._set_global_addons([])

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        site = conn.execute(
            "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
            (tenant_id,),
        ).fetchone()
    finally:
        conn.close()

    admin_id = presensi._create_user(
        name="Phase 6 Payroll Admin",
        email="phase6.payroll.admin@test.local",
        role="hr_superadmin",
        password="secret123",
        tier="enterprise",
        tenant_id=tenant_id,
    )
    employee_user_id = presensi._create_user(
        name="Phase 6 Payroll Employee",
        email="phase6.payroll.employee@test.local",
        role="employee",
        password="secret123",
        client_id=site["client_id"],
        site_id=site["id"],
        tier="pro",
        tenant_id=tenant_id,
    )
    presensi._create_employee(
        nik="NIK-PHASE6-PAYROLL",
        name="Phase 6 Payroll Employee",
        email="phase6.payroll.employee@test.local",
        no_hp="0812666006",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=1,
        site_id=site["id"],
        client_id=site["client_id"],
        tenant_id=tenant_id,
    )
    assignment_id = presensi._create_assignment(
        employee_user_id=employee_user_id,
        site_id=site["id"],
        shift_id=None,
        job_title="Staff",
        start_date="2026-06-01",
        end_date=None,
        status="active",
    )

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        employee_id = conn.execute(
            "SELECT id FROM employees WHERE email = ?",
            ("phase6.payroll.employee@test.local",),
        ).fetchone()[0]
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, site_id, assignment_id,
                employee_name, employee_email, date, time, action, method,
                source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                employee_id,
                site["client_id"],
                site["id"],
                site["id"],
                assignment_id,
                "Phase 6 Payroll Employee",
                "phase6.payroll.employee@test.local",
                "2026-06-10",
                "08:00",
                "checkin",
                "manual",
                "test",
                "2026-06-10 08:00:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    _ensure_approved_payroll_authority(
        "phase6.payroll.employee@test.local",
        "2026-06",
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=admin_id,
            email="phase6.payroll.admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        generated = client.post(
            "/api/payroll/generate",
            json={
                "csrf_token": "csrf-workforce-saas-baseline",
                "period": "2026-06",
                "employee_email": "phase6.payroll.employee@test.local",
                "salary_base": 3100000,
            },
        )
        listed = client.get("/api/payroll/list?period=2026-06")
        payroll_id = (generated.get_json() or {}).get("data", {}).get("id")
        detail = client.get(f"/api/payroll/{payroll_id}")
        updated = client.post(
            f"/api/payroll/{payroll_id}/update",
            json={
                "csrf_token": "csrf-workforce-saas-baseline",
                "potongan_lain": 25000,
                "tunjangan": 50000,
            },
        )
        approved = client.post(
            f"/api/payroll/{payroll_id}/approve",
            json={"csrf_token": "csrf-workforce-saas-baseline"},
        )
        update_after_approve = client.post(
            f"/api/payroll/{payroll_id}/update",
            json={
                "csrf_token": "csrf-workforce-saas-baseline",
                "potongan_lain": 10000,
                "tunjangan": 10000,
            },
        )

    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_PAYROLL) is True
    assert presensi.ADDON_PAYROLL not in presensi._global_addons()
    assert generated.status_code == 200
    assert generated.get_json()["data"]["attendance_days"] == 1
    assert listed.status_code == 200
    rows = listed.get_json()["data"]
    assert [row["employee_email"] for row in rows] == ["phase6.payroll.employee@test.local"]
    assert detail.status_code == 200
    assert detail.get_json()["data"]["employee_email"] == "phase6.payroll.employee@test.local"
    assert updated.status_code == 200
    assert updated.get_json()["data"]["potongan_lain"] == 25000
    assert approved.status_code == 200
    assert approved.get_json()["data"]["status"] == "approved"
    assert update_after_approve.status_code == 400
    assert update_after_approve.get_json()["message"] == "Payroll approved tidak dapat diubah."


def test_phase12_attendance_approval_requires_permission(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Approval Permission Tenant", "outsourcing", slug="approval-permission-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO, source="test")
    presensi._set_tenant_role_policy(
        tenant_id,
        "hr_superadmin",
        {"approve_requests": False, "manage_attendance": False},
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (943, 'no.approval@test.local', 'No Approval',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=943, email="no.approval@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.post(
            "/api/attendance/approve",
            json={"id": 1, "csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "permission_denied"


def test_phase12_employee_crud_requires_manage_employees(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Employee Permission Tenant", "outsourcing", slug="employee-permission-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_BASIC, source="test")
    presensi._set_tenant_role_policy(
        tenant_id,
        "hr_superadmin",
        {"manage_employees": False, "manage_employees_view": False},
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (944, 'no.employee.manage@test.local', 'No Employee Manage',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=944, email="no.employee.manage@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/employees")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "permission_denied"


def test_phase12_package_without_guard_tour_module_denied(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("No Guard Tour Tenant", "outsourcing", slug="no-guard-tour-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    presensi._set_global_addons([presensi.ADDON_PATROL])
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (945, 'no.guardtour@test.local', 'No Guard Tour',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=945, email="no.guardtour@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.post(
            "/api/admin/guard_tour/setup/route",
            json={"site_id": 10, "csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase12_sensitive_route_writes_audit_log(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Audit Payroll Tenant", "outsourcing", slug="audit-payroll-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO, source="test")
    presensi._set_global_addons([presensi.ADDON_PAYROLL])
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (946, 'audit.payroll@test.local', 'Audit Payroll',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=946, email="audit.payroll@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/payroll/list?period=2026-05")

    assert response.status_code == 200
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            "SELECT action, tenant_id, actor_user_id FROM audit_logs WHERE action = 'payroll_access' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()
    assert row == ("payroll_access", tenant_id, 946)


def _employee_form_payload(**overrides):
    payload = {
        "csrf_token": "csrf-workforce-saas-baseline",
        "nik": "NIK-P13",
        "name": "Phase 13 Employee",
        "email": "phase13.employee@test.local",
        "no_hp": "0812999000",
        "address": "Jakarta",
        "gender": "L",
        "status_nikah": "single",
        "start_date": "2026-05-01",
        "status": "ACTIVE",
    }
    payload.update(overrides)
    return payload


def test_phase13_employee_cannot_access_legacy_employee_form(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=300, email="worker@test.local", role="employee", client_id=1, site_id=10)
        response = client.post("/client/employees/create", data=_employee_form_payload())

    assert response.status_code == 403


def test_phase13_branch_admin_cannot_manage_employee_other_site_with_strict_scope(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Strict Employee Tenant", "outsourcing", slug="strict-employee-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id IN (10, 20)", (tenant_id,))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (951, 'strict.branch@test.local', 'Strict Branch',
                'client_admin', 'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, site_id, client_id, branch_id, created_at
            ) VALUES (951, 'NIK951', 'Other Site', 'other.site@test.local', '0812951',
                'Jakarta', 'L', 'single', 1, 20, 1, 20, '2026-05-01 00:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=951,
            email="strict.branch@test.local",
            role="client_admin",
            tenant_id=tenant_id,
            client_id=1,
            site_id=10,
        )
        response = client.post(
            "/client/employees/951/update",
            data=_employee_form_payload(email="other.site@test.local", nik="NIK951", no_hp="0812951"),
        )

    assert response.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute("SELECT name FROM employees WHERE id = 951").fetchone()
    finally:
        conn.close()
    assert row[0] == "Other Site"


def test_phase13_client_employee_lifecycle_writers_fail_closed(
    workforce_saas_baseline_db, monkeypatch
):
    tenant_id = presensi._provision_tenant("Employee Audit Tenant", "outsourcing", slug="employee-audit-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 100", (tenant_id,))
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=100,
            email="alpha-admin@test.local",
            role="client_admin",
            tenant_id=tenant_id,
            client_id=1,
            site_id=10,
        )
        create_response = client.post("/client/employees/create", data=_employee_form_payload())
        conn = sqlite3.connect(workforce_saas_baseline_db)
        try:
            employee_id = conn.execute(
                "SELECT id FROM employees WHERE email = ?",
                ("phase13.employee@test.local",),
            ).fetchone()[0]
        finally:
            conn.close()
        update_response = client.post(
            f"/client/employees/{employee_id}/update",
            data=_employee_form_payload(name="Lifecycle bypass", is_active="0"),
        )

        def unexpected_legacy_delete(*_args, **_kwargs):
            raise AssertionError("legacy delete helper must not be called")

        monkeypatch.setattr(
            presensi, "_delete_assignments_for_employee", unexpected_legacy_delete
        )
        monkeypatch.setattr(
            presensi, "_delete_pending_assignments_for_email", unexpected_legacy_delete
        )
        monkeypatch.setattr(presensi, "_delete_employee", unexpected_legacy_delete)
        delete_response = client.post(
            "/client/employees/delete",
            data={"csrf_token": "csrf-workforce-saas-baseline", "email": "phase13.employee@test.local"},
        )

    assert create_response.status_code == 302
    assert update_response.status_code == 302
    assert delete_response.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        employee = conn.execute(
            "SELECT name, is_active FROM employees WHERE email = ?",
            ("phase13.employee@test.local",),
        ).fetchone()
        actions = [
            row[0]
            for row in conn.execute(
                """
                SELECT action FROM audit_logs
                WHERE action IN (
                    'employee_create',
                    'employee_delete',
                    'employee_update_blocked',
                    'employee_delete_blocked'
                )
                ORDER BY id
                """
            ).fetchall()
        ]
    finally:
        conn.close()
    assert employee == ("Phase 13 Employee", 1)
    assert actions == [
        "employee_create",
        "employee_update_blocked",
        "employee_delete_blocked",
    ]


def test_phase13_advanced_report_export_requires_module_and_writes_audit(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Report Export Tenant", "outsourcing", slug="report-export-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (952, 'report.export@test.local', 'Report Export',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=952, email="report.export@test.local", role="hr_superadmin", tenant_id=tenant_id)
        denied = client.get("/api/report/export")

    assert denied.status_code == 403
    assert denied.get_json()["reason"] == "module_access_denied"

    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    presensi._set_global_addons([presensi.ADDON_REPORTING_ADVANCED])
    with flask_app.test_client() as client:
        _session_user(client, user_id=952, email="report.export@test.local", role="hr_superadmin", tenant_id=tenant_id)
        ok = client.get("/api/report/export?start_date=2026-05-01&end_date=2026-05-01")

    assert ok.status_code == 200
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute("SELECT action FROM audit_logs WHERE action = 'report_export' ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    assert row == ("report_export",)


def test_phase13_ai_export_requires_module(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("AI Export Tenant", "outsourcing", slug="ai-export-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (953, 'ai.export@test.local', 'AI Export',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=953, email="ai.export@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/admin/ai-analysis/export")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "module_access_denied"


def test_phase13_subscription_and_api_key_disabled_routes_write_audit(workforce_saas_baseline_db):
    tenant_id = presensi._default_tenant_id()
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE users SET tenant_id = ? WHERE id = 200", (tenant_id,))
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=200,
            email="global-admin@test.local",
            role="hr_superadmin",
            tenant_id=tenant_id,
        )
        sub_response = client.post("/dashboard/admin/settings/subscription/update", data={"csrf_token": "csrf-workforce-saas-baseline"})
        key_response = client.post("/dashboard/admin/settings/subscription/1/api-access/token", data={"csrf_token": "csrf-workforce-saas-baseline"})

    assert sub_response.status_code == 302
    assert key_response.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        all_actions = conn.execute(
            "SELECT action, summary FROM audit_logs ORDER BY id DESC LIMIT 10"
        ).fetchall()
        actions = {
            row[0]
            for row in conn.execute(
                "SELECT action FROM audit_logs WHERE action IN ('subscription_change', 'api_key_create')"
            ).fetchall()
        }
    finally:
        conn.close()
    assert actions == {"subscription_change", "api_key_create"}, (
        sub_response.headers.get("Location"),
        key_response.headers.get("Location"),
        all_actions,
    )


def test_phase14_support_operator_cannot_bypass_tenant_isolation(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Support Tenant A", "outsourcing", slug="support-tenant-a")
    tenant_b = presensi._provision_tenant("Support Tenant B", "outsourcing", slug="support-tenant-b")
    presensi._set_tenant_role_policy(
        tenant_a,
        "admin_asistent",
        {"impersonate_support_access": True},
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (961, 'support.operator@test.local', 'Support Operator',
                'admin_asistent', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_a,),
        )
        conn.commit()
    finally:
        conn.close()

    user = presensi.User(
        id=961,
        email="support.operator@test.local",
        name="Support Operator",
        role="admin_asistent",
        tier="enterprise",
        tenant_id=tenant_a,
    )
    allowed, reason = presensi._support_access_policy(
        user,
        tenant_id=tenant_a,
        target_tenant_id=tenant_b,
        expires_at=(presensi.datetime.now() + presensi.timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"),
        reason="emergency",
    )

    assert allowed is False
    assert reason == "tenant_scope_denied"


def test_phase14_employee_cannot_access_admin_blueprint(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=300, email="worker@test.local", role="employee", client_id=1, site_id=10)
        response = client.get("/dashboard/admin/settings")

    assert response.status_code in {302, 403}
    assert response.status_code != 200


def test_phase14_branch_admin_cannot_manage_tenant_global_setting(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=100, email="alpha-admin@test.local", role="client_admin", client_id=1, site_id=10)
        response = client.post(
            "/dashboard/admin/settings/theme/update",
            data={"csrf_token": "csrf-workforce-saas-baseline", "theme_preference": "light"},
        )

    assert response.status_code in {302, 403}
    assert response.status_code != 200


def test_phase14_tenant_admin_cannot_access_platform_owner_route(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=200, email="global-admin@test.local", role="hr_superadmin")
        response = client.get("/api/owner/addons")

    assert response.status_code == 403


def test_phase14_api_key_revoked_is_rejected(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Revoked API Tenant", "outsourcing", slug="revoked-api-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="Revoked Key",
        scopes=["attendance"],
        source="test",
    )
    presensi._revoke_tenant_api_key(key_row["id"])

    ok, _key, reason = presensi._authorize_tenant_api_request(plaintext, "attendance", "/api/platform/attendance/summary")

    assert ok is False
    assert reason == "invalid_api_key"


def test_phase14_api_key_rotate_invalidates_old_key(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Rotate API Tenant", "outsourcing", slug="rotate-api-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="Rotate Key",
        scopes=["attendance"],
        source="test",
    )
    rotated, rotated_plaintext = presensi._rotate_tenant_api_key(key_row["id"])

    assert rotated is not None
    assert presensi._tenant_api_key_lookup(plaintext) is None
    assert presensi._tenant_api_key_lookup(rotated_plaintext)["id"] == rotated["id"]


def test_phase14_impersonation_support_requires_audit_log(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Support Audit Tenant", "outsourcing", slug="support-audit-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    presensi._set_tenant_role_policy(tenant_id, "admin_asistent", {"impersonate_support_access": True})
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (962, 'support.audit@test.local', 'Support Audit',
                'admin_asistent', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_request_context("/support/impersonate"):
        user = presensi.User(
            id=962,
            email="support.audit@test.local",
            name="Support Audit",
            role="admin_asistent",
            tier="enterprise",
            tenant_id=tenant_id,
        )
        denied = presensi._require_support_impersonation_access(
            user,
            target_user_id=300,
            target_tenant_id=tenant_id,
            expires_at=(presensi.datetime.now() + presensi.timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"),
            reason="emergency",
        )

    assert denied is None
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            "SELECT action FROM audit_logs WHERE action = 'support_impersonation_access' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    finally:
        conn.close()
    assert row == ("support_impersonation_access",)


def test_phase14_export_reports_permission_required_for_export_route(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Export Permission Tenant", "outsourcing", slug="export-permission-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    presensi._set_global_addons([presensi.ADDON_REPORTING_ADVANCED])
    presensi._set_tenant_role_policy(tenant_id, "hr_superadmin", {"view_reports": True, "export_reports": False})
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (963, 'export.no@test.local', 'No Export',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=963, email="export.no@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/api/report/export")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "permission_denied"


def test_phase14_manage_roles_required_for_role_management_route(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Role Permission Tenant", "outsourcing", slug="role-permission-tenant")
    presensi._activate_tenant_subscription(tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE, source="test")
    presensi._set_tenant_role_policy(tenant_id, "hr_superadmin", {"manage_roles": False})
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (964, 'roles.no@test.local', 'No Roles',
                'hr_superadmin', 'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=964, email="roles.no@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.post(
            "/dashboard/admin/settings/roles/update",
            data={"csrf_token": "csrf-workforce-saas-baseline", "role": "admin_asistent"},
        )

    assert response.status_code == 403
    assert response.get_json()["reason"] == "permission_denied"


def _owner_console_session(client):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 0,
            "email": "owner@test.local",
            "role": presensi.OWNER_ROLE_PLATFORM,
            "name": "Owner",
            "tier": "enterprise",
        }
        sess["csrf_token"] = "csrf-workforce-saas-baseline"


def _seed_phase15_tenant(db_path, *, tenant_id: int, user_id: int, email: str, status: str = "active"):
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (?, ?, 'Tenant Admin', 'hr_superadmin',
                'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (user_id, email, tenant_id),
        )
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (?, ?, ?, 'Jakarta', ?, '021', 'PIC', 'Ops', '0811', '2026-05-01 00:00:00')
            """,
            (7000 + tenant_id, tenant_id, f"Tenant Client {tenant_id}", f"client{tenant_id}@test.local"),
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, is_active, created_at)
            VALUES (?, ?, ?, ?, 1, '2026-05-01 00:00:00')
            """,
            (8000 + tenant_id, tenant_id, 7000 + tenant_id, f"Tenant Site {tenant_id}"),
        )
        conn.commit()
    finally:
        conn.close()
    subscription = presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        status=status,
        source="test",
    )
    return subscription


def test_phase15_employee_cannot_access_platform_console(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=300, email="worker@test.local", role="employee", client_id=1, site_id=10)
        response = client.get("/platform/console")

    assert response.status_code == 403


def test_phase15_tenant_admin_cannot_access_platform_console(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase15 Tenant Admin", "outsourcing", slug="phase15-tenant-admin")
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_id, user_id=971, email="phase15.admin@test.local")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=971, email="phase15.admin@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/platform/console")

    assert response.status_code == 403


def test_phase15_platform_owner_can_access_platform_console(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase15 Owner Tenant", "outsourcing", slug="phase15-owner-tenant")
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_id, user_id=972, email="phase15.owner.tenant@test.local")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_console_session(client)
        response = client.get("/platform/console")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Platform Owner Console" in html
    assert "Phase15 Owner Tenant" in html


def test_phase15_tenant_admin_can_access_own_tenant_console(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase15 Tenant Console", "outsourcing", slug="phase15-tenant-console")
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_id, user_id=973, email="phase15.tenant.console@test.local")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=973, email="phase15.tenant.console@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/tenant/console")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Konsol Admin Akun Bisnis" in html
    assert "Phase15 Tenant Console" in html


def test_phase15_tenant_admin_cannot_access_other_tenant_console(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant("Phase15 Tenant A", "outsourcing", slug="phase15-tenant-a")
    tenant_b = presensi._provision_tenant("Phase15 Tenant B", "outsourcing", slug="phase15-tenant-b")
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_a, user_id=974, email="phase15.tenant.a@test.local")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=974, email="phase15.tenant.a@test.local", role="hr_superadmin", tenant_id=tenant_a)
        response = client.get(f"/tenant/console?tenant_id={tenant_b}")

    assert response.status_code == 403
    assert response.get_json()["reason"] == "tenant_scope_denied"


def test_phase15_revoked_api_key_visible_and_rejected(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase15 API Tenant", "outsourcing", slug="phase15-api-tenant")
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_id, user_id=975, email="phase15.api@test.local")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_API_ACCESS],
        source="test",
    )
    key_row, plaintext = presensi._generate_tenant_api_key(
        tenant_id,
        label="Phase15 Revoked",
        scopes=["attendance"],
        source="test",
    )
    presensi._revoke_tenant_api_key(key_row["id"])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=975, email="phase15.api@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/tenant/api-keys")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "Phase15 Revoked" in html
    assert "revoked" in html
    assert presensi._tenant_api_key_lookup(plaintext) is None


def test_phase15_suspended_subscription_displays_blocked(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase15 Suspended Tenant", "outsourcing", slug="phase15-suspended-tenant")
    _seed_phase15_tenant(
        workforce_saas_baseline_db,
        tenant_id=tenant_id,
        user_id=976,
        email="phase15.suspended@test.local",
        status=presensi.SUBSCRIPTION_STATUS_SUSPENDED,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=976, email="phase15.suspended@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/tenant/console")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "suspended" in html


def test_phase15_module_disabled_displays_disabled(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase15 Module Tenant", "outsourcing", slug="phase15-module-tenant")
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_id, user_id=977, email="phase15.module@test.local")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=977, email="phase15.module@test.local", role="hr_superadmin", tenant_id=tenant_id)
        response = client.get("/tenant/modules")

    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert presensi.MODULE_API_ACCESS in html
    assert "disabled" in html


def test_phase15_support_access_attempt_records_audit(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Phase15 Support Tenant", "outsourcing", slug="phase15-support-tenant")
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_id, user_id=978, email="phase15.support@test.local")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_console_session(client)
        response = client.post(
            "/platform/security",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "tenant_id": str(tenant_id),
                "target_user_id": "978",
                "reason": "tenant_approved",
                "expires_at": "2026-05-01 01:00:00",
            },
        )

    assert response.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            """
            SELECT action, tenant_id
            FROM audit_logs
            WHERE action = 'support_impersonation_access'
            ORDER BY id DESC
            LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()
    assert row == ("support_impersonation_access", tenant_id)


def test_phase16_1_single_branch_recommends_pro(workforce_saas_baseline_db):
    recommendation = presensi._package_recommendation_for_org_type(presensi.TENANT_ORG_SINGLE_BRANCH)

    assert recommendation["recommended_package"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO
    assert recommendation["recommended_bundle"] is None
    assert recommendation["experience_profile"] == presensi.EXPERIENCE_PROFILE_SINGLE_COMPANY_PRO
    assert presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS in recommendation["allowed_packages"]
    assert presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE in recommendation["allowed_packages"]


def test_phase16_1_multi_branch_recommends_pro_plus(workforce_saas_baseline_db):
    recommendation = presensi._package_recommendation_for_org_type(presensi.TENANT_ORG_MULTI_BRANCH)

    assert recommendation["recommended_package"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS
    assert recommendation["recommended_bundle"] == presensi.PRODUCT_BUNDLE_PRO_PLUS
    assert recommendation["experience_profile"] == presensi.EXPERIENCE_PROFILE_MULTI_BRANCH_PRO_BUNDLE
    assert any(addon["key"] == presensi.PRODUCT_BUNDLE_PRO_PLUS for addon in recommendation["eligible_addons"])
    assert presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO not in recommendation["allowed_packages"]
    assert presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE in recommendation["allowed_packages"]


def test_phase16_1_outsource_requires_enterprise(workforce_saas_baseline_db):
    ok, package_key, recommendation = presensi._validate_onboarding_package(
        presensi.TENANT_ORG_OUTSOURCING,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
    )

    assert ok is False
    assert package_key == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS
    assert recommendation["mandatory_package"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE
    assert recommendation["experience_profile"] == presensi.EXPERIENCE_PROFILE_ENTERPRISE_WORKFORCE_OPS
    assert any(addon["key"] == presensi.ADDON_BILLING_ENGINE for addon in recommendation["eligible_addons"])


def test_phase16_1_tenant_provisioning_creates_internal_ho_baseline_without_customer_defaults(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 Hierarchy Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        trial_days=14,
    )

    assert result["ok"] is True
    hierarchy = result["hierarchy"]
    assert hierarchy["client_id"] is None
    assert hierarchy["branch_id"] is None
    assert hierarchy["project_id"] is None
    assert hierarchy["site_id"] is None
    assert hierarchy["internal_ho"]["ready"] is True
    tenant_id = result["tenant_id"]
    assert presensi._internal_ho_scope_status(tenant_id)["ready"] is True
    assert presensi._tenant_operational_readiness(tenant_id)["active_site_count"] == 1


def test_phase16_1_tenant_provisioning_creates_default_roles(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 Roles Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        trial_days=14,
    )

    assert result["ok"] is True
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        roles = {
            row[0]
            for row in conn.execute(
                "SELECT role_key FROM tenant_role_policies WHERE tenant_id = ?",
                (result["tenant_id"],),
            ).fetchall()
        }
    finally:
        conn.close()
    assert {"hr_superadmin", "admin_asistent", "supervisor", "client_admin"} <= roles


def test_phase16_1_tenant_provisioning_creates_starter_api_key(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 API Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        trial_days=14,
    )

    assert result["ok"] is True
    assert result["starter_api_key"]["plaintext_token"].startswith("gmi_")
    keys = presensi._list_tenant_api_keys(result["tenant_id"], include_inactive=True)
    assert len(keys) == 1
    assert keys[0]["label"] == "Starter Integration Key"


def test_phase16_1_basic_trial_creates_expire_date(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 Trial Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        trial_days=14,
    )

    tenant = dict(presensi._get_tenant_by_id(result["tenant_id"]))
    assert tenant["trial_started_at"]
    assert tenant["trial_expires_at"]
    assert tenant["trial_status"] == presensi.TRIAL_STATUS_ACTIVE


def test_phase16_1_expired_trial_restricts_premium_module(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 Expired Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        trial_days=14,
    )
    tenant_id = result["tenant_id"]
    subscription = presensi._get_current_tenant_subscription(tenant_id)
    yesterday = (presensi.date.today() - presensi.timedelta(days=1)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE tenants SET trial_expires_at = ?, trial_status = 'expired' WHERE id = ?", (yesterday, tenant_id))
        conn.execute("UPDATE subscriptions SET current_period_end = ? WHERE id = ?", (yesterday, subscription["id"]))
        conn.commit()
    finally:
        conn.close()

    assert presensi._refresh_tenant_trial_status(tenant_id) == presensi.TRIAL_STATUS_EXPIRED
    assert presensi._tenant_module_enabled(tenant_id, presensi.MODULE_API_ACCESS) is False


def test_owner_extends_expired_trial_with_atomic_dates_and_audit(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Owner Extension Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        trial_days=14,
    )
    tenant_id = result["tenant_id"]
    old = presensi._get_current_tenant_subscription(tenant_id)
    yesterday = (presensi.date.today() - presensi.timedelta(days=1)).isoformat()
    new_end = (presensi.date.today() + presensi.timedelta(days=14)).isoformat()
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        conn.execute("UPDATE tenants SET trial_expires_at = ? WHERE id = ?", (yesterday, tenant_id))
        conn.execute("UPDATE subscriptions SET current_period_end = ? WHERE id = ?", (yesterday, old["id"]))
    assert presensi._refresh_tenant_trial_status(tenant_id) == presensi.TRIAL_STATUS_EXPIRED

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_console_session(client)
        detail = client.get(f"/platform/tenants/{tenant_id}")
        assert b"Setujui Perpanjangan" in detail.data
        invalid = client.post(
            f"/platform/tenants/{tenant_id}/access",
            data={"csrf_token": "csrf-workforce-saas-baseline", "subscription_id": old["id"],
                  "decision": "extend_trial", "period_end": yesterday, "reason": "UAT tambahan"},
        )
        assert invalid.status_code == 302
        assert presensi._get_current_tenant_subscription(tenant_id)["id"] == old["id"]
        accepted = client.post(
            f"/platform/tenants/{tenant_id}/access",
            data={"csrf_token": "csrf-workforce-saas-baseline", "subscription_id": old["id"],
                  "decision": "extend_trial", "period_end": new_end, "reason": "UAT tambahan"},
        )
        assert accepted.status_code == 302
        stale = client.post(
            f"/platform/tenants/{tenant_id}/access",
            data={"csrf_token": "csrf-workforce-saas-baseline", "subscription_id": old["id"],
                  "decision": "extend_trial", "period_end": new_end, "reason": "Duplikat"},
        )
        assert stale.status_code == 302
        history_page = client.get(f"/platform/tenants/{tenant_id}")
        assert b"UAT tambahan" in history_page.data

    current = presensi._get_current_tenant_subscription(tenant_id)
    tenant = dict(presensi._get_tenant_by_id(tenant_id))
    assert current["id"] != old["id"]
    assert current["current_period_end"] == tenant["trial_expires_at"] == new_end
    assert current["access_term"] == "trial"
    assert tenant["onboarding_state"] == presensi.ONBOARDING_STATE_READY
    assert presensi._tenant_subscription_summary(tenant_id)["access_allowed"] is True
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        assert conn.execute("SELECT is_current FROM subscriptions WHERE id = ?", (old["id"],)).fetchone()[0] == 0
        assert conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE tenant_id = ? AND action = 'EXTEND_TRIAL'",
            (tenant_id,),
        ).fetchone()[0] == 1


@pytest.mark.parametrize("decision,access_term", [
    ("activate_fixed", "fixed"),
    ("activate_perpetual", "perpetual"),
])
def test_owner_converts_expired_trial_without_api_key(decision, access_term, workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name=f"Owner {access_term} Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        trial_days=14,
    )
    tenant_id = result["tenant_id"]
    old = presensi._get_current_tenant_subscription(tenant_id)
    yesterday = (presensi.date.today() - presensi.timedelta(days=1)).isoformat()
    paid_end = (presensi.date.today() + presensi.timedelta(days=30)).isoformat()
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        conn.execute("UPDATE tenants SET trial_expires_at = ? WHERE id = ?", (yesterday, tenant_id))
        conn.execute("UPDATE subscriptions SET current_period_end = ? WHERE id = ?", (yesterday, old["id"]))
    assert presensi._refresh_tenant_trial_status(tenant_id) == presensi.TRIAL_STATUS_EXPIRED

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_console_session(client)
        response = client.post(
            f"/platform/tenants/{tenant_id}/access",
            data={"csrf_token": "csrf-workforce-saas-baseline", "subscription_id": old["id"],
                  "decision": decision, "period_end": paid_end if access_term == "fixed" else "",
                  "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
                  "reason": "Kontrak disetujui"},
        )
        assert response.status_code == 302
        page = client.get(f"/platform/tenants/{tenant_id}")
        assert b"Kontrak disetujui" in page.data
        assert b"Setujui Perpanjangan" not in page.data
        onboarding_page = client.get(f"/platform/onboarding/{tenant_id}")
        assert onboarding_page.status_code == 200
        assert b"Akses Saat Ini" in onboarding_page.data

    current = presensi._get_current_tenant_subscription(tenant_id)
    assert current["status"] == presensi.SUBSCRIPTION_STATUS_ACTIVE
    assert current["access_term"] == access_term
    assert current["current_period_end"] == (paid_end if access_term == "fixed" else None)
    assert presensi._tenant_subscription_summary(tenant_id)["access_allowed"] is True
    assert presensi._refresh_tenant_trial_status(tenant_id) == presensi.TRIAL_STATUS_EXPIRED
    assert dict(presensi._get_tenant_by_id(tenant_id))["onboarding_state"] == presensi.ONBOARDING_STATE_READY
    assert presensi._list_tenant_api_keys(tenant_id, include_inactive=True) == []
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db, tenant_id=tenant_id, user_id=995,
        email="tenant.access@test.local",
    )
    with flask_app.test_client() as client:
        _session_user(
            client, user_id=995, email="tenant.access@test.local",
            role="hr_superadmin", tenant_id=tenant_id,
        )
        tenant_page = client.get("/tenant/onboarding/status")
        assert tenant_page.status_code == 200
        assert b"Model Akses" in tenant_page.data
        assert b"Trial expires" not in tenant_page.data
    if access_term == "fixed":
        assert presensi._subscription_access_allowed(
            current, today=presensi.date.today() + presensi.timedelta(days=31)
        ) is False
    else:
        assert presensi._activate_tenant_subscription(
            tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
            source="payment_webhook", status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
        )["id"] == current["id"]
        assert presensi._set_tenant_subscription_status(
            old["id"], presensi.SUBSCRIPTION_STATUS_CANCELLED,
            source="payment_webhook",
        )["id"] == current["id"]
        for index, event_type in enumerate((
            presensi.PAYMENT_EVENT_PAYMENT_FAILED,
            presensi.PAYMENT_EVENT_SUBSCRIPTION_CANCELLED,
            presensi.PAYMENT_EVENT_PAYMENT_SUCCEEDED,
        )):
            event = presensi._process_payment_event({
                "event_id": f"late-owner-{index}", "type": event_type,
                "data": {"tenant_id": tenant_id, "invoice_id": f"LATE-OWNER-{index}",
                         "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
                         "amount": 1000, "period_end": yesterday},
            })
            assert event["access_decision_preserved"] is True
            assert event["api_key"] is None
            assert presensi._get_current_tenant_subscription(tenant_id)["id"] == current["id"]
            assert presensi._tenant_subscription_summary(tenant_id)["access_allowed"] is True
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE tenant_id = ? AND action = ?",
            (tenant_id, decision.upper()),
        ).fetchone()[0] == 1


def test_tenant_access_decision_requires_owner_and_csrf(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Owner Guard Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    tenant_id = result["tenant_id"]
    old = presensi._get_current_tenant_subscription(tenant_id)
    data = {"csrf_token": "csrf-workforce-saas-baseline", "subscription_id": old["id"],
            "decision": "activate_perpetual", "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
            "reason": "Kontrak"}
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=200, email="global-admin@test.local", role="hr_superadmin")
        assert client.post(f"/platform/tenants/{tenant_id}/access", data=data).status_code == 403
        _owner_console_session(client)
        assert client.post(
            f"/platform/tenants/{tenant_id}/access", data={**data, "csrf_token": "bad"}
        ).status_code == 403
        assert client.post(
            f"/platform/tenants/{tenant_id}/access",
            data={**data, "period_end": (presensi.date.today() + presensi.timedelta(days=30)).isoformat()},
        ).status_code == 302
        assert client.post(
            f"/platform/tenants/{tenant_id}/access",
            data={**data, "package_key": "UNKNOWN_PACKAGE"},
        ).status_code == 302
    assert presensi._get_current_tenant_subscription(tenant_id)["id"] == old["id"]


def test_tenant_access_request_waits_for_owner_and_records_atomic_decision(workforce_saas_baseline_db):
    created = presensi._provision_tenant_foundation(
        tenant_name="Access Request Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    tenant_id = created["tenant_id"]
    initial = presensi._get_current_tenant_subscription(tenant_id)
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db, tenant_id=tenant_id, user_id=996,
        email="tenant.request@test.local",
    )
    end = (presensi.date.today() + presensi.timedelta(days=60)).isoformat()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=996, email="tenant.request@test.local",
                      role="hr_superadmin", tenant_id=tenant_id)
        submitted = client.post("/tenant/access-requests", data={
            "csrf_token": "csrf-workforce-saas-baseline", "decision": "extend_trial",
            "period_end": end, "reason": "Butuh evaluasi tambahan",
        })
        assert submitted.status_code == 302
        assert client.get("/tenant/onboarding/status").status_code == 200
        duplicate = client.post("/tenant/access-requests", data={
            "csrf_token": "csrf-workforce-saas-baseline", "decision": "extend_trial",
            "period_end": end, "reason": "Duplikat",
        })
        assert duplicate.status_code == 302
    assert presensi._get_current_tenant_subscription(tenant_id)["id"] == initial["id"]
    pending = presensi._list_tenant_access_requests(tenant_id=tenant_id)
    assert len(pending) == 1 and pending[0]["status"] == "pending"
    request_id = pending[0]["id"]
    with flask_app.test_client() as client:
        _session_user(client, user_id=996, email="tenant.request@test.local",
                      role="hr_superadmin", tenant_id=tenant_id)
        assert client.post(f"/platform/tenant-requests/access/{request_id}/decision", data={
            "csrf_token": "csrf-workforce-saas-baseline", "action": "approve",
        }).status_code == 403
        _owner_console_session(client)
        assert client.post(f"/platform/tenant-requests/access/{request_id}/decision", data={
            "csrf_token": "wrong", "action": "approve",
        }).status_code == 403
        assert client.get("/platform/tenant-requests").status_code == 200
        approved = client.post(f"/platform/tenant-requests/access/{request_id}/decision", data={
            "csrf_token": "csrf-workforce-saas-baseline", "action": "approve",
            "period_end": end, "review_reason": "Evaluasi diterima",
        })
        assert approved.status_code == 302
        assert client.post(f"/platform/tenant-requests/access/{request_id}/decision", data={
            "csrf_token": "csrf-workforce-saas-baseline", "action": "approve",
        }).status_code == 302
    current = presensi._get_current_tenant_subscription(tenant_id)
    assert current["id"] != initial["id"]
    assert current["current_period_end"] == end
    decided = presensi._list_tenant_access_requests(tenant_id=tenant_id)[0]
    assert decided["status"] == "approved"
    assert decided["applied_subscription_id"] == current["id"]
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        assert conn.execute(
            "SELECT COUNT(*) FROM audit_logs WHERE entity_type = 'tenant_access_request' AND entity_id = ?",
            (request_id,),
        ).fetchone()[0] == 2


def test_registration_old_onboarding_cannot_bypass_review_or_retry_partial_failure(
    workforce_saas_baseline_db, monkeypatch,
):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        submitted = client.post("/tenant/register", data={
            "company_name": "Protected Registration", "organization_type": presensi.TENANT_ORG_SINGLE_BRANCH,
            "contact_name": "PIC Protected", "contact_email": "protected@test.local",
            "contact_phone": "081222000111",
        })
        assert submitted.status_code == 200
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        request_id = conn.execute(
            "SELECT id FROM tenant_registration_requests WHERE contact_email = 'protected@test.local'"
        ).fetchone()[0]
        before_count = conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
    form = {"csrf_token": "csrf-workforce-saas-baseline", "registration_request_id": str(request_id),
            "tenant_name": "Another Company", "organization_type": presensi.TENANT_ORG_SINGLE_BRANCH,
            "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO, "contact_name": "Other",
            "contact_email": "other@test.local", "contact_phone": "081222000222"}
    with flask_app.test_client() as client:
        _owner_console_session(client)
        blocked = client.post("/platform/onboarding/create", data=form)
        assert blocked.status_code == 302
        assert blocked.headers["Location"].endswith(f"/platform/tenant-requests/{request_id}")
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        assert conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0] == before_count

    partial = presensi._provision_tenant_foundation(
        tenant_name="Failed Partial Tenant", organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    monkeypatch.setattr(presensi, "_provision_tenant_foundation", lambda **_kwargs: {
        "ok": False, "tenant_id": partial, "message": "Simulated provision failure",
    })
    with flask_app.test_client() as client:
        _owner_console_session(client)
        failed = client.post(f"/platform/tenant-requests/{request_id}/approve", data={
            "csrf_token": "csrf-workforce-saas-baseline",
        })
        assert failed.status_code == 302
        assert client.post(f"/platform/tenant-requests/{request_id}/approve", data={
            "csrf_token": "csrf-workforce-saas-baseline",
        }).status_code == 302
        detail = client.get(f"/platform/tenant-requests/{request_id}")
        assert b"Provisioning perlu ditinjau" in detail.data
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        state = conn.execute(
            "SELECT status, failed_tenant_id, converted_tenant_id FROM tenant_registration_requests WHERE id = ?",
            (request_id,),
        ).fetchone()
        assert state == ("provision_failed", partial, None)
    assert presensi._claim_tenant_registration_request(request_id, None) is False


def test_access_request_becomes_stale_after_subscription_changes(workforce_saas_baseline_db):
    created = presensi._provision_tenant_foundation(
        tenant_name="Stale Access Request", organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    tenant_id = created["tenant_id"]
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db, tenant_id=tenant_id, user_id=997,
        email="tenant.stale@test.local",
    )
    end = (presensi.date.today() + presensi.timedelta(days=45)).isoformat()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=997, email="tenant.stale@test.local",
                      role="hr_superadmin", tenant_id=tenant_id)
        assert client.post("/tenant/access-requests", data={
            "csrf_token": "csrf-workforce-saas-baseline", "decision": "extend_trial",
            "period_end": end, "reason": "Perpanjang evaluasi",
        }).status_code == 302
    request_id = presensi._list_tenant_access_requests(tenant_id=tenant_id)[0]["id"]
    payment_subscription = presensi._activate_tenant_subscription(
        tenant_id, presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        source="payment_webhook", status=presensi.SUBSCRIPTION_STATUS_ACTIVE,
    )
    assert presensi._list_tenant_access_requests(tenant_id=tenant_id)[0]["status"] == "stale"
    with flask_app.test_client() as client:
        _owner_console_session(client)
        decision = client.post(f"/platform/tenant-requests/access/{request_id}/decision", data={
            "csrf_token": "csrf-workforce-saas-baseline", "action": "approve",
        })
        assert decision.status_code == 302
    assert presensi._get_current_tenant_subscription(tenant_id)["id"] == payment_subscription["id"]
    assert presensi._list_tenant_access_requests(tenant_id=tenant_id)[0]["status"] == "stale"


def test_existing_subscriptions_gain_legacy_access_term_without_losing_access(workforce_saas_baseline_db):
    tenant_id = presensi._default_tenant_id()
    before = presensi._get_current_tenant_subscription(tenant_id)
    with sqlite3.connect(workforce_saas_baseline_db) as conn:
        conn.execute("ALTER TABLE subscriptions DROP COLUMN access_term")
    presensi._init_db()
    after = presensi._get_current_tenant_subscription(tenant_id)
    assert after["id"] == before["id"]
    assert after["access_term"] == "legacy"
    assert presensi._subscription_access_allowed(after) == presensi._subscription_access_allowed(before)


@pytest.mark.skipif(sync_playwright is None, reason="Playwright is not installed")
def test_owner_access_browser_perpetual_flow(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Owner Browser Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    tenant_id = result["tenant_id"]
    email = "owner.access.browser@test.local"
    presensi._create_user(
        name="Platform Owner", email=email, role=presensi.OWNER_ROLE_PLATFORM,
        password="secret123", tier="enterprise",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    port = _free_port()
    server = _ServerThread(flask_app, port)
    server.start()
    base_url = f"http://127.0.0.1:{port}"
    try:
        with sync_playwright() as playwright:
            browser = _launch_chromium(playwright)
            context = browser.new_context(base_url=base_url, viewport={"width": 390, "height": 844})
            _login_browser_context(context, base_url, email)
            page = context.new_page()
            response = page.goto(f"{base_url}/platform/tenants/{tenant_id}", wait_until="networkidle")
            assert response is not None and response.status == 200
            form = page.locator("[data-access-conversion]")
            assert form.is_visible()
            form.locator('[name="decision"]').select_option("activate_perpetual")
            assert form.locator('[name="period_end"]').is_disabled()
            assert not form.locator("[data-access-end-row]").is_visible()
            form.locator('[name="reason"]').fill("Pembelian permanen disetujui")
            form.get_by_role("button", name="Aktifkan Akses").click()
            page.wait_for_url(f"**/platform/tenants/{tenant_id}")
            assert page.get_by_text("Pembelian permanen disetujui").is_visible()
            assert not page.get_by_role("button", name="Setujui Perpanjangan").count()
            center = page.goto(f"{base_url}/platform/tenant-requests#access", wait_until="networkidle")
            assert center is not None and center.status == 200
            assert page.get_by_role("heading", name="Pusat Persetujuan Akun Bisnis").is_visible()
            assert page.locator("#access").get_by_text("Owner Browser Tenant").is_visible()
            context.close()
            browser.close()
    finally:
        server.stop()
    assert presensi._get_current_tenant_subscription(tenant_id)["access_term"] == "perpetual"


def test_phase16_1_tenant_onboarding_route_is_tenant_scoped(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 Scoped A",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 Scoped B",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    _seed_phase15_tenant(workforce_saas_baseline_db, tenant_id=tenant_a, user_id=979, email="phase16.scoped@test.local")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=979, email="phase16.scoped@test.local", role="hr_superadmin", tenant_id=tenant_a)
        own = client.get("/tenant/onboarding/status")
        other = client.get(f"/tenant/onboarding/status?tenant_id={tenant_b}")

    assert own.status_code == 200
    assert "Status Onboarding Akun Bisnis" in own.get_data(as_text=True)
    assert other.status_code == 403
    assert other.get_json()["reason"] == "tenant_scope_denied"


def test_phase16_1_onboarding_audit_log_recorded(workforce_saas_baseline_db):
    actor = presensi.User(
        id=0,
        email="owner@test.local",
        role=presensi.OWNER_ROLE_PLATFORM,
        name="Owner",
        tier="enterprise",
    )
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.1 Audit Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        actor=actor,
    )

    assert result["ok"] is True
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        actions = {
            row[0]
            for row in conn.execute(
                """
                SELECT action
                FROM audit_logs
                WHERE tenant_id = ?
                  AND action IN (
                    'tenant_provision_started',
                    'tenant_provision_completed',
                    'onboarding_package_selected',
                    'onboarding_trial_started'
                  )
                """,
                (result["tenant_id"],),
            ).fetchall()
        }
    finally:
        conn.close()
    assert {
        "tenant_provision_started",
        "tenant_provision_completed",
        "onboarding_package_selected",
        "onboarding_trial_started",
    } <= actions


def _insert_phase16_tenant_admin(db_path, *, tenant_id: int, user_id: int, email: str) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (?, ?, 'Phase16 Tenant Admin', 'hr_superadmin',
                'hash', 1, 'enterprise', ?, '2026-05-01 00:00:00')
            """,
            (user_id, email, tenant_id),
        )
        conn.commit()
    finally:
        conn.close()


def test_phase16_2_onboarding_full_flow_and_console_smoke(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_console_session(client)
        create = client.post(
            "/platform/onboarding/create",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "tenant_name": "Phase16.2 Demo Tenant",
                "organization_type": presensi.TENANT_ORG_SINGLE_BRANCH,
                "package_key": presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
                "trial_days": "14",
                "contact_name": "Phase16.2 Tenant Admin",
                "contact_email": "phase16.2.owner@test.local",
                "contact_phone": "081234567890",
            },
        )
        assert create.status_code == 200
        assert create.headers["Cache-Control"] == "no-store, private"
        assert b"data-initial-admin-password" in create.data
        detail_path = f"/platform/onboarding/{presensi._get_user_by_email('phase16.2.owner@test.local')['tenant_id']}"
        detail = client.get(detail_path)
        platform_console = client.get("/platform/console")
        platform_tenants = client.get("/platform/tenants")
        onboarding_form = client.get("/platform/onboarding")

    assert detail.status_code == 200
    assert platform_console.status_code == 200
    assert platform_tenants.status_code == 200
    assert onboarding_form.status_code == 200
    tenant_id = int(detail_path.rstrip("/").split("/")[-1])
    tenant = dict(presensi._get_tenant_by_id(tenant_id))
    detail_html = detail.get_data(as_text=True)
    assert tenant["name"] == "Phase16.2 Demo Tenant"
    assert "Phase16.2 Demo Tenant" in detail_html, (detail_path, detail_html[:1000])
    assert tenant["onboarding_state"] == presensi.ONBOARDING_STATE_READY

    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db,
        tenant_id=tenant_id,
        user_id=981,
        email="phase16.2.admin@test.local",
    )
    with flask_app.test_client() as client:
        _session_user(client, user_id=981, email="phase16.2.admin@test.local", role="hr_superadmin", tenant_id=tenant_id)
        tenant_console = client.get("/tenant/console")
        tenant_modules = client.get("/tenant/modules")
        tenant_security = client.get("/tenant/security")
        tenant_status = client.get("/tenant/onboarding/status")

    assert tenant_console.status_code == 200
    assert tenant_modules.status_code == 200
    assert tenant_security.status_code == 200
    assert tenant_status.status_code == 200
    assert "Konsol Admin Akun Bisnis" in tenant_console.get_data(as_text=True)
    assert "Status Onboarding Akun Bisnis" in tenant_status.get_data(as_text=True)


def test_tenant_registration_public_submit_and_owner_review_flow(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        before_tenant_count = conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
    finally:
        conn.close()

    with flask_app.test_client() as client:
        public_page = client.get("/tenant/register")
        submit = client.post(
            "/tenant/register",
            data={
                "company_name": "Tenant Registration Single",
                "organization_type": presensi.TENANT_ORG_SINGLE_BRANCH,
                "estimated_employees": "42",
                "estimated_branches": "1",
                "needs_guard_tour": "1",
                "contact_name": "PIC Single",
                "contact_email": "pic.single@test.local",
                "contact_phone": "08123456789",
                "notes": "Need attendance first.",
            },
        )

    assert public_page.status_code == 200
    assert submit.status_code == 200
    assert "Request diterima" in submit.get_data(as_text=True)

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        after_tenant_count = conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
        row = conn.execute(
            """
            SELECT id, company_name, organization_type, recommended_package, status
            FROM tenant_registration_requests
            WHERE contact_email = 'pic.single@test.local'
            """
        ).fetchone()
        submitted_audit = conn.execute(
            """
            SELECT 1 FROM audit_logs
            WHERE action = 'tenant_registration_submitted'
            ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()

    assert after_tenant_count == before_tenant_count
    assert row is not None
    request_id = row[0]
    assert row[2] == presensi.TENANT_ORG_SINGLE_BRANCH
    assert row[3] == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO
    assert row[4] == presensi.TENANT_REGISTRATION_PENDING
    assert submitted_audit is not None

    with flask_app.test_client() as client:
        _session_user(client, user_id=200, email="global-admin@test.local", role="hr_superadmin")
        blocked = client.get("/platform/tenant-requests")

    assert blocked.status_code == 403

    with flask_app.test_client() as client:
        _owner_console_session(client)
        listing = client.get("/platform/tenant-requests")
        detail = client.get(f"/platform/tenant-requests/{request_id}")
        approve = client.post(
            f"/platform/tenant-requests/{request_id}/approve",
            data={"csrf_token": "csrf-workforce-saas-baseline"},
        )
        convert = client.post(
            f"/platform/tenant-requests/{request_id}/convert-to-onboarding",
            data={"csrf_token": "csrf-workforce-saas-baseline"},
        )
        tenant_detail = client.get(convert.headers["Location"])

    assert listing.status_code == 200
    assert detail.status_code == 200
    assert approve.status_code == 200
    assert approve.headers["Cache-Control"] == "no-store, private"
    assert b"data-initial-admin-password" in approve.data
    assert convert.status_code == 302
    assert convert.headers["Location"].startswith("/platform/tenants/")
    assert tenant_detail.status_code == 200
    assert "Tenant Registration Single" in tenant_detail.get_data(as_text=True)

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        converted = conn.execute(
            """
            SELECT status, converted_tenant_id
            FROM tenant_registration_requests
            WHERE id = ?
            """,
            (request_id,),
        ).fetchone()
        audit_actions = {
            row[0]
            for row in conn.execute(
                """
                SELECT action FROM audit_logs
                WHERE action IN (
                    'tenant_registration_approved',
                    'tenant_provision_started',
                    'tenant_provision_completed'
                )
                """
            ).fetchall()
        }
        initial_admin = conn.execute(
            "SELECT tenant_id, role, is_active FROM users WHERE email = ?",
            ("pic.single@test.local",),
        ).fetchone()
        final_tenant_count = conn.execute("SELECT COUNT(*) FROM tenants").fetchone()[0]
    finally:
        conn.close()

    assert converted[0] == presensi.TENANT_REGISTRATION_CONVERTED
    assert converted[1] is not None
    assert final_tenant_count == before_tenant_count + 1
    assert initial_admin == (converted[1], "hr_superadmin", 1)
    assert "tenant_registration_approved" in audit_actions
    assert "tenant_provision_started" in audit_actions
    assert "tenant_provision_completed" in audit_actions


def test_tenant_registration_recommendations_and_reject(workforce_saas_baseline_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        multi = client.post(
            "/tenant/register",
            data={
                "company_name": "Tenant Registration Multi",
                "organization_type": presensi.TENANT_ORG_MULTI_BRANCH,
                "contact_name": "PIC Multi",
                "contact_email": "pic.multi@test.local",
                "contact_phone": "08120000001",
            },
        )
        outsource = client.post(
            "/tenant/register",
            data={
                "company_name": "Tenant Registration Outsource",
                "organization_type": presensi.TENANT_ORG_OUTSOURCING,
                "contact_name": "PIC Outsource",
                "contact_email": "pic.outsource@test.local",
                "contact_phone": "08120000002",
            },
        )

    assert multi.status_code == 200
    assert outsource.status_code == 200

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        multi_row = conn.execute(
            "SELECT id, recommended_package FROM tenant_registration_requests WHERE contact_email = 'pic.multi@test.local'"
        ).fetchone()
        outsource_row = conn.execute(
            "SELECT recommended_package FROM tenant_registration_requests WHERE contact_email = 'pic.outsource@test.local'"
        ).fetchone()
    finally:
        conn.close()

    assert multi_row[1] == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS
    assert outsource_row[0] == presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE

    with flask_app.test_client() as client:
        _owner_console_session(client)
        missing_reason = client.post(
            f"/platform/tenant-requests/{multi_row[0]}/reject",
            data={"csrf_token": "csrf-workforce-saas-baseline"},
        )
        assert missing_reason.status_code == 302
        assert presensi._get_tenant_registration_request(multi_row[0])["status"] == presensi.TENANT_REGISTRATION_PENDING
        reject = client.post(
            f"/platform/tenant-requests/{multi_row[0]}/reject",
            data={"csrf_token": "csrf-workforce-saas-baseline", "review_reason": "Data belum memenuhi syarat"},
        )

    assert reject.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rejected = conn.execute(
            "SELECT status FROM tenant_registration_requests WHERE id = ?",
            (multi_row[0],),
        ).fetchone()
        rejected_audit = conn.execute(
            """
            SELECT 1 FROM audit_logs
            WHERE action = 'tenant_registration_rejected'
            ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()

    assert rejected[0] == presensi.TENANT_REGISTRATION_REJECTED
    assert rejected_audit is not None


def test_phase6_onboarding_prefill_shows_recommendation_profile(workforce_saas_baseline_db):
    registration, error = presensi._create_tenant_registration_request(
        {
            "company_name": "Phase6 Multi Prefill",
            "organization_type": presensi.TENANT_ORG_MULTI_BRANCH,
            "contact_name": "PIC Phase6",
            "contact_email": "pic.phase6@test.local",
            "contact_phone": "0812666000",
        }
    )
    assert error is None
    assert registration is not None

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_console_session(client)
        response = client.get(f"/platform/onboarding?registration_request_id={registration['id']}")

    assert response.status_code == 302
    assert response.headers["Location"].endswith(f"/platform/tenant-requests/{registration['id']}")
    with flask_app.test_client() as client:
        _owner_console_session(client)
        detail = client.get(response.headers["Location"])
    assert "Phase6 Multi Prefill" in detail.get_data(as_text=True)


def test_phase2_experience_profile_resolver_maps_package_org_and_bundle():
    basic = presensi._tenant_experience_profile(
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        presensi.TENANT_ORG_SINGLE_BRANCH,
    )
    single_pro = presensi._tenant_experience_profile(
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        presensi.TENANT_ORG_SINGLE_BRANCH,
    )
    pro_bundle = presensi._tenant_experience_profile(
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
        presensi.TENANT_ORG_SINGLE_BRANCH,
        addons=[presensi.PRODUCT_BUNDLE_PRO_PLUS],
    )
    multi = presensi._tenant_experience_profile(
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
        presensi.TENANT_ORG_MULTI_BRANCH,
    )
    enterprise = presensi._tenant_experience_profile(
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        presensi.TENANT_ORG_OUTSOURCING,
    )

    assert basic["key"] == presensi.EXPERIENCE_PROFILE_STARTER_BASIC
    assert single_pro["key"] == presensi.EXPERIENCE_PROFILE_SINGLE_COMPANY_PRO
    assert pro_bundle["key"] == presensi.EXPERIENCE_PROFILE_MULTI_BRANCH_PRO_BUNDLE
    assert pro_bundle["bundle_key"] == presensi.PRODUCT_BUNDLE_PRO_PLUS
    assert multi["key"] == presensi.EXPERIENCE_PROFILE_MULTI_BRANCH_PRO_BUNDLE
    assert multi["bundle_key"] == presensi.PRODUCT_BUNDLE_PRO_PLUS
    assert enterprise["key"] == presensi.EXPERIENCE_PROFILE_ENTERPRISE_WORKFORCE_OPS
    assert enterprise["is_enterprise_workforce"] is True
    assert enterprise["notes"]["menu_behavior_changed"] is False
    assert enterprise["notes"]["route_behavior_changed"] is False


def test_phase3_dashboard_menu_masking_uses_experience_profile(workforce_saas_baseline_db):
    basic = presensi._provision_tenant(
        "Phase3 Basic Menu",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        slug="phase3-basic-menu",
    )
    presensi._activate_tenant_subscription(
        basic,
        presensi.SUBSCRIPTION_PACKAGE_BASIC,
        source="test",
    )
    single = presensi._provision_tenant_foundation(
        tenant_name="Phase3 Single Menu",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    multi = presensi._provision_tenant_foundation(
        tenant_name="Phase3 Multi Menu",
        organization_type=presensi.TENANT_ORG_MULTI_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
    )["tenant_id"]
    enterprise = presensi._provision_tenant_foundation(
        tenant_name="Phase3 Enterprise Menu",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    for user_id, tenant_id, email in [
        (990, basic, "phase3.basic@test.local"),
        (991, single, "phase3.single@test.local"),
        (992, multi, "phase3.multi@test.local"),
        (993, enterprise, "phase3.enterprise@test.local"),
    ]:
        _insert_phase16_tenant_admin(
            workforce_saas_baseline_db,
            tenant_id=tenant_id,
            user_id=user_id,
            email=email,
        )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.executemany(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            [(tenant_id,) for tenant_id in (basic, single, multi, enterprise)],
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=990, email="phase3.basic@test.local", role="hr_superadmin", tenant_id=basic)
        basic_response = client.get("/dashboard/admin/")
        _session_user(client, user_id=991, email="phase3.single@test.local", role="hr_superadmin", tenant_id=single)
        single_response = client.get("/dashboard/admin/")
        _session_user(client, user_id=992, email="phase3.multi@test.local", role="hr_superadmin", tenant_id=multi)
        multi_response = client.get("/dashboard/admin/")
        _session_user(client, user_id=993, email="phase3.enterprise@test.local", role="hr_superadmin", tenant_id=enterprise)
        enterprise_response = client.get("/dashboard/admin/")

    assert basic_response.status_code == 200
    assert single_response.status_code == 200
    assert multi_response.status_code == 200
    assert enterprise_response.status_code == 200
    basic_html = basic_response.get_data(as_text=True)
    single_html = single_response.get_data(as_text=True)
    multi_html = multi_response.get_data(as_text=True)
    enterprise_html = enterprise_response.get_data(as_text=True)

    assert '<span class="nav-label">Organization</span>' in basic_html
    assert "/dashboard/admin/assignments" not in basic_html
    assert "/dashboard/admin/payroll" not in basic_html
    assert "/dashboard/admin/attendance" in basic_html

    assert '<span class="nav-label">Organization</span>' in single_html
    assert '<span class="nav-label">HR Management</span>' in single_html
    assert "/dashboard/admin/assignments" not in single_html
    assert "/dashboard/admin/billing" not in single_html
    assert "/dashboard/admin/contract" not in single_html
    assert '<span class="nav-label">Organization</span>' in multi_html
    assert '<span class="nav-label">HR Management</span>' in multi_html
    assert "/dashboard/admin/assignments" not in multi_html

    assert '<span class="nav-label">Organization</span>' in enterprise_html
    assert '<span class="nav-label">HR Management</span>' in enterprise_html

    single_visibility = presensi._dashboard_menu_visibility_for_profile(
        presensi._tenant_experience_profile(
            presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
            presensi.TENANT_ORG_SINGLE_BRANCH,
        )
    )
    enterprise_visibility = presensi._dashboard_menu_visibility_for_profile(
        presensi._tenant_experience_profile(
            presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
            presensi.TENANT_ORG_OUTSOURCING,
        )
    )
    assert single_visibility["clients"] is False
    assert single_visibility["sites"] is True
    assert single_visibility["assignments"] is False
    assert single_visibility["site_label"] == "Work Location"
    assert single_visibility["billing"] is False
    assert single_visibility["contract"] is False
    assert enterprise_visibility["clients"] is True
    assert enterprise_visibility["sites"] is True
    assert enterprise_visibility["assignments"] is True
    assert enterprise_visibility["site_label"] == "Sites"
    assert enterprise_visibility["billing"] is True
    assert enterprise_visibility["contract"] is True


def test_phase5_admin_routes_follow_experience_profile_visibility(workforce_saas_baseline_db):
    single = presensi._provision_tenant_foundation(
        tenant_name="Phase5 Single Guard",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    multi = presensi._provision_tenant_foundation(
        tenant_name="Phase5 Multi Guard",
        organization_type=presensi.TENANT_ORG_MULTI_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
    )["tenant_id"]
    enterprise = presensi._provision_tenant_foundation(
        tenant_name="Phase5 Enterprise Guard",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    for user_id, tenant_id, email in [
        (994, single, "phase5.single@test.local"),
        (995, multi, "phase5.multi@test.local"),
        (996, enterprise, "phase5.enterprise@test.local"),
    ]:
        _insert_phase16_tenant_admin(
            workforce_saas_baseline_db,
            tenant_id=tenant_id,
            user_id=user_id,
            email=email,
        )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.executemany(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            [(tenant_id,) for tenant_id in (single, multi, enterprise)],
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=994, email="phase5.single@test.local", role="hr_superadmin", tenant_id=single)
        single_clients = client.get("/dashboard/admin/clients")
        single_sites = client.get("/dashboard/admin/sites?tab=add-site")
        single_assignments = client.get("/dashboard/admin/assignments")

        _session_user(client, user_id=995, email="phase5.multi@test.local", role="hr_superadmin", tenant_id=multi)
        multi_clients = client.get("/dashboard/admin/clients")
        multi_sites = client.get("/dashboard/admin/sites?tab=add-site")
        multi_assignments = client.get("/dashboard/admin/assignments")

        _session_user(client, user_id=996, email="phase5.enterprise@test.local", role="hr_superadmin", tenant_id=enterprise)
        enterprise_clients = client.get("/dashboard/admin/clients")
        enterprise_sites = client.get("/dashboard/admin/sites?tab=add-site")
        enterprise_assignments = client.get("/dashboard/admin/assignments")

    assert single_clients.status_code == 403
    assert single_clients.get_json()["reason"] == "experience_profile_denied"
    assert single_sites.status_code == 200
    single_sites_html = single_sites.get_data(as_text=True)
    assert "Site single branch adalah lokasi kerja utama untuk validasi GPS absensi." in single_sites_html
    assert "Tambah site dinonaktifkan untuk single branch" in single_sites_html
    assert "Akses PIC Dashboard Client" in single_sites_html
    assert 'for="site-client"' not in single_sites_html
    assert "Pilih client" not in single_sites_html
    assert "site-edit-" in single_sites_html
    assert single_assignments.status_code == 403

    assert multi_clients.status_code == 403
    assert multi_sites.status_code == 200
    multi_sites_html = multi_sites.get_data(as_text=True)
    assert "Akses PIC Dashboard Client" in multi_sites_html
    assert "Akses PIC Dashboard Client diatur dari profil Client setelah Site dibuat." in multi_sites_html
    assert 'for="site-client"' not in multi_sites_html
    assert "Pilih client" not in multi_sites_html
    assert multi_assignments.status_code == 403

    assert enterprise_clients.status_code == 200
    assert enterprise_sites.status_code == 200
    enterprise_sites_html = enterprise_sites.get_data(as_text=True)
    assert "Akses PIC Dashboard Client" in enterprise_sites_html
    assert 'for="site-client"' in enterprise_sites_html
    assert "Pilih client" in enterprise_sites_html
    assert enterprise_assignments.status_code == 200


def test_single_branch_site_setup_is_required_once_and_blocks_extra_site(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Single Site Setup Guard",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db,
        tenant_id=tenant_id,
        user_id=997,
        email="single.site.setup@test.local",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=997, email="single.site.setup@test.local", role="hr_superadmin", tenant_id=tenant_id)
        page = client.get("/dashboard/admin/sites")
        add_page = client.get("/dashboard/admin/sites?tab=add-site")
        assert page.status_code == 200
        assert add_page.status_code == 200
        html = page.get_data(as_text=True)
        add_html = add_page.get_data(as_text=True)
        assert "Daftar Work Location" in html
        assert "Tambah Work Location" in add_html
        assert "Akses PIC Dashboard Client" in html
        assert 'for="site-client"' not in add_html
        assert "Pilih client" not in add_html
        assert "site-coordinate-grid" in add_html
        assert "site-location-button" in add_html
        assert 'data-target-radius="site-radius"' in add_html
        assert 'data-target-radius="site-radius-' in html
        assert "initialSetupModal" in html
        assert "Tambah site dinonaktifkan untuk single branch" in add_html

        conn = sqlite3.connect(workforce_saas_baseline_db)
        conn.row_factory = sqlite3.Row
        try:
            site = conn.execute(
                "SELECT id, client_id FROM sites WHERE tenant_id = ? ORDER BY id LIMIT 1",
                (tenant_id,),
            ).fetchone()
        finally:
            conn.close()
        update = client.post(
            f"/dashboard/admin/settings/sites/{site['id']}/update",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "client_id": str(site["client_id"] or ""),
                "name": "Kantor Utama",
                "pic_name": "Koordinator Kantor",
                "pic_email": "koordinator.kantor@test.local",
                "timezone": "Asia/Jakarta",
                "work_mode": "ONSITE",
                "shift_mode": "2",
                "latitude": "-6.200000",
                "longitude": "106.800000",
                "radius_meters": "100",
                "notes": "Lokasi absensi utama",
            },
            follow_redirects=True,
        )
        assert update.status_code == 200
        updated_html = update.get_data(as_text=True)
        assert "initialSetupModal" not in updated_html
        assert "Kantor Utama" in updated_html

        blocked = client.post(
            "/dashboard/admin/settings/sites/create",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "client_id": "1",
                "name": "Lokasi Tambahan",
                "pic_email": "pic.extra@test.local",
                "latitude": "-6.2",
                "longitude": "106.8",
                "radius_meters": "100",
            },
            follow_redirects=True,
        )
        assert blocked.status_code == 200
        assert "Paket Single branch hanya memiliki satu lokasi kerja" in blocked.get_data(as_text=True)

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        count = conn.execute("SELECT COUNT(*) AS total FROM sites WHERE tenant_id = ?", (tenant_id,)).fetchone()["total"]
    finally:
        conn.close()
    assert count == 1


def test_phase8_product_access_context_prefers_subscription_with_manual_override(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Phase8 Source Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    subscription = presensi._get_current_tenant_subscription(tenant_id)
    assert subscription is not None
    presensi._set_subscription_addons(
        int(subscription["id"]),
        [presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    presensi._set_owner_console_addons([presensi.ADDON_CALENDAR], tenant_id)

    context = presensi._tenant_product_access_context(tenant_id)
    assert context["source_of_truth"] == "subscription_package_bundle_addon"
    assert context["package_key"] == presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO
    assert presensi.ADDON_HRIS_PRO in context["package_baseline"]
    assert presensi.ADDON_REPORTING_ADVANCED in context["subscription_addons"]
    assert context["manual_override_active"] is True
    assert presensi.ADDON_CALENDAR in context["manual_overrides"]
    assert presensi.ADDON_REPORTING_ADVANCED in context["effective_addons"]
    assert presensi.ADDON_CALENDAR in context["effective_addons"]

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_request_context("/dashboard/admin/"):
        session["user"] = {
            "id": 997,
            "email": "phase8.source@test.local",
            "role": "hr_superadmin",
            "tenant_id": tenant_id,
        }
        request_addons = presensi._global_addons()

    assert presensi.ADDON_HRIS_PRO in request_addons
    assert presensi.ADDON_REPORTING_ADVANCED in request_addons
    assert presensi.ADDON_CALENDAR in request_addons


def test_single_branch_admin_can_create_employee(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Single Employee Create",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (998, 'single.employee.admin@test.local', 'Single Admin', 'admin_asistent',
                'hash', 1, 'pro', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=998,
            email="single.employee.admin@test.local",
            role="admin_asistent",
            tenant_id=tenant_id,
        )
        response = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_form_payload(
                nik="NIK-SINGLE-001",
                name="Single Branch Employee",
                email="single.branch.employee@test.local",
                no_hp="081288801",
            ),
        )

    assert response.status_code == 302
    created = presensi._employee_by_email("single.branch.employee@test.local", only_active=False)
    assert created is not None
    assert created["is_active"] == 1
    assert created["tenant_id"] == tenant_id
    created_user = presensi._get_user_by_email("single.branch.employee@test.local")
    assert created_user is not None
    assert created_user["role"] == "employee"
    assert created_user["tenant_id"] == tenant_id
    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        assignment = conn.execute(
            """
            SELECT *
            FROM assignments
            WHERE employee_user_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (int(created_user["id"]),),
        ).fetchone()
    finally:
        conn.close()
    assert assignment is not None
    assert assignment["tenant_id"] == tenant_id
    assert assignment["status"] == "ACTIVE"
    assert presensi._get_active_assignment(int(created_user["id"])) is not None


def test_single_branch_employee_login_uses_tenant_dashboard_v2_override(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name="Single Employee V2",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
    )["tenant_id"]
    tenant = presensi._get_tenant_by_id(tenant_id)
    company_code = tenant["company_code"]
    assert company_code
    presensi._set_owner_console_addons(
        [presensi.ADDON_HRIS_PRO_PLUS, presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE],
        tenant_id,
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, created_at
            ) VALUES (999, 'single.employee.v2.admin@test.local', 'Single V2 Admin', 'admin_asistent',
                'hash', 1, 'pro_plus', ?, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    selfie_path = None
    with flask_app.test_client() as client:
        _session_user(
            client,
            user_id=999,
            email="single.employee.v2.admin@test.local",
            role="admin_asistent",
            tenant_id=tenant_id,
        )
        create = client.post(
            "/dashboard/admin/employees/create",
            data=_employee_form_payload(
                nik="NIK-SINGLE-V2-001",
                name="Single Branch V2 Employee",
                email="single.branch.v2.employee@test.local",
                no_hp="081288802",
            ),
        )
        assert create.status_code == 302

        signup = client.post(
            "/api/auth/signup",
            data={
                "company_code": company_code,
                "invite_code": "SUDAHBYADMIN",
                "login_type": "email",
                "identifier": "single.branch.v2.employee@test.local",
                "email": "single.branch.v2.employee@test.local",
                "password": "secret123",
                "password2": "secret123",
                "selfie": (io.BytesIO(b"\xff\xd8\xff\xe0testjpeg\xff\xd9"), "selfie.jpg"),
            },
            content_type="multipart/form-data",
        )
        assert signup.status_code == 200
        assert signup.get_json()["ok"] is True

        login = client.post(
            "/api/auth/login",
            json={
                "login_type": "email",
                "identifier": "single.branch.v2.employee@test.local",
                "password": "secret123",
            },
        )
        assert login.status_code == 200
        assert login.get_json()["next_url"] == "/dashboard/pegawai-enterprise"

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        employee = conn.execute(
            "SELECT tenant_id FROM employees WHERE lower(email) = ?",
            ("single.branch.v2.employee@test.local",),
        ).fetchone()
        user = conn.execute(
            "SELECT tenant_id, selfie_path FROM users WHERE lower(email) = ?",
            ("single.branch.v2.employee@test.local",),
        ).fetchone()
    finally:
        conn.close()
    assert employee is not None
    assert int(employee["tenant_id"]) == tenant_id
    assert user is not None
    assert int(user["tenant_id"]) == tenant_id
    selfie_path = user["selfie_path"]
    if selfie_path:
        saved_file = Path(presensi.__file__).resolve().parent / "static" / selfie_path
        if saved_file.exists():
            saved_file.unlink()


def test_employee_signup_rejects_wrong_company_code(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Company Code A",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Company Code B",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    code_b = presensi._get_tenant_by_id(tenant_b)["company_code"]
    presensi._create_employee(
        nik="NIK-CODE-A-001",
        name="Company Code Employee",
        email="company.code.employee@test.local",
        no_hp="081288803",
        address="Jakarta",
        gender="L",
        status_nikah="single",
        notes=None,
        is_active=0,
        tenant_id=tenant_a,
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        response = client.post(
            "/api/auth/signup",
            data={
                "company_code": code_b,
                "invite_code": "SUDAHBYADMIN",
                "login_type": "email",
                "identifier": "company.code.employee@test.local",
                "email": "company.code.employee@test.local",
                "password": "secret123",
                "password2": "secret123",
                "selfie": (io.BytesIO(b"\xff\xd8\xff\xe0testjpeg\xff\xd9"), "selfie.jpg"),
            },
            content_type="multipart/form-data",
        )

    assert response.status_code == 400
    assert response.get_json()["message"] == "Data pegawai tidak cocok dengan kode perusahaan."


def test_phase16_2_package_module_trial_gating_final(workforce_saas_baseline_db):
    single = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 Single",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    multi = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 Multi",
        organization_type=presensi.TENANT_ORG_MULTI_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO_PLUS,
    )
    restricted = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 Outsource Restricted",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    enterprise = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 Enterprise",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )

    assert single["ok"] is True
    assert multi["ok"] is True
    assert enterprise["ok"] is True
    assert restricted["ok"] is False
    assert restricted["reason"] == "package_restricted"
    assert presensi._tenant_module_enabled(single["tenant_id"], presensi.MODULE_CLIENT_ORGANIZATION) is False
    assert presensi._tenant_module_enabled(multi["tenant_id"], presensi.MODULE_MULTI_BRANCH) is True
    assert presensi._tenant_module_enabled(enterprise["tenant_id"], presensi.MODULE_API_ACCESS) is True

    subscription = presensi._get_current_tenant_subscription(enterprise["tenant_id"])
    yesterday = (presensi.date.today() - presensi.timedelta(days=1)).strftime("%Y-%m-%d")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            "UPDATE tenants SET trial_expires_at = ?, trial_status = 'expired' WHERE id = ?",
            (yesterday, enterprise["tenant_id"]),
        )
        conn.execute(
            "UPDATE subscriptions SET current_period_end = ? WHERE id = ?",
            (yesterday, subscription["id"]),
        )
        conn.commit()
    finally:
        conn.close()

    assert presensi._refresh_tenant_trial_status(enterprise["tenant_id"]) == presensi.TRIAL_STATUS_EXPIRED
    assert presensi._tenant_module_enabled(enterprise["tenant_id"], presensi.MODULE_API_ACCESS) is False


def test_phase16_2_api_lifecycle_scope_and_audit_final(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 API Lifecycle",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )
    tenant_id = result["tenant_id"]
    key = presensi._list_tenant_api_keys(tenant_id, include_inactive=True)[0]
    plaintext = result["starter_api_key"]["plaintext_token"]

    ok, _row, reason = presensi._authorize_tenant_api_request(plaintext, "attendance", "/api/platform/attendance/summary")
    assert ok is True
    assert reason is None

    ok, _row, reason = presensi._authorize_tenant_api_request(plaintext, "payroll", "/api/platform/payroll/summary")
    assert ok is False
    assert reason == "scope_denied"

    rotated, rotated_plaintext = presensi._rotate_tenant_api_key(key["id"])
    assert rotated is not None
    assert presensi._tenant_api_key_lookup(plaintext) is None
    assert presensi._tenant_api_key_lookup(rotated_plaintext)["id"] == rotated["id"]

    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db,
        tenant_id=tenant_id,
        user_id=982,
        email="phase16.2.api.admin@test.local",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=982, email="phase16.2.api.admin@test.local", role="hr_superadmin", tenant_id=tenant_id)
        revoke = client.post(
            f"/tenant/api-keys/{rotated['id']}/revoke",
            data={"csrf_token": "csrf-workforce-saas-baseline"},
        )

    assert revoke.status_code == 302
    assert presensi._tenant_api_key_lookup(rotated_plaintext) is None
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            "SELECT action FROM audit_logs WHERE tenant_id = ? AND action = 'api_key_revoke' ORDER BY id DESC LIMIT 1",
            (tenant_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row == ("api_key_revoke",)


def test_phase16_2_tenant_isolation_and_support_audit_final(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 Isolation A",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 Isolation B",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )["tenant_id"]
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db,
        tenant_id=tenant_a,
        user_id=983,
        email="phase16.2.isolation@test.local",
    )
    presensi._set_tenant_role_policy(tenant_a, "admin_asistent", {"impersonate_support_access": True})
    support_user = presensi.User(
        id=983,
        email="phase16.2.isolation@test.local",
        role="admin_asistent",
        name="Support",
        tier="enterprise",
        tenant_id=tenant_a,
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client, user_id=983, email="phase16.2.isolation@test.local", role="hr_superadmin", tenant_id=tenant_a)
        own = client.get("/tenant/onboarding/status")
        other = client.get(f"/tenant/onboarding/status?tenant_id={tenant_b}")

    assert own.status_code == 200
    assert other.status_code == 403
    assert other.get_json()["reason"] == "tenant_scope_denied"

    with flask_app.test_request_context("/support/impersonate"):
        denied = presensi._require_support_impersonation_access(
            support_user,
            target_user_id=300,
            target_tenant_id=tenant_b,
            expires_at=(presensi.datetime.now() + presensi.timedelta(minutes=15)).strftime("%Y-%m-%d %H:%M:%S"),
            reason="emergency",
        )

    assert denied[1] == 403
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            """
            SELECT action
            FROM audit_logs
            WHERE actor_user_id = ? AND action = 'support_impersonation_access'
            ORDER BY id DESC
            LIMIT 1
            """,
            (983,),
        ).fetchone()
    finally:
        conn.close()
    assert row == ("support_impersonation_access",)


def test_phase16_2_final_ui_jinja_smoke_routes(workforce_saas_baseline_db):
    result = presensi._provision_tenant_foundation(
        tenant_name="Phase16.2 Smoke Tenant",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )
    tenant_id = result["tenant_id"]
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db,
        tenant_id=tenant_id,
        user_id=984,
        email="phase16.2.smoke@test.local",
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _owner_console_session(client)
        platform_routes = [
            "/platform/console",
            "/platform/tenants",
            f"/platform/tenants/{tenant_id}",
            "/platform/security",
            "/platform/api-keys",
            "/platform/onboarding",
            f"/platform/onboarding/{tenant_id}",
        ]
        platform_responses = [client.get(route) for route in platform_routes]

    assert all(response.status_code == 200 for response in platform_responses)
    assert all("Traceback" not in response.get_data(as_text=True) for response in platform_responses)

    with flask_app.test_client() as client:
        _session_user(client, user_id=984, email="phase16.2.smoke@test.local", role="hr_superadmin", tenant_id=tenant_id)
        tenant_routes = [
            "/tenant/console",
            "/tenant/modules",
            "/tenant/security",
            "/tenant/api-keys",
            "/tenant/onboarding/status",
        ]
        tenant_responses = [client.get(route) for route in tenant_routes]

    assert all(response.status_code == 200 for response in tenant_responses)
    assert all("Traceback" not in response.get_data(as_text=True) for response in tenant_responses)


def test_single_branch_admin_policy_setup_hides_outsource_fields_and_saves_site_policy(
    workforce_saas_baseline_db,
):
    result = presensi._provision_tenant_foundation(
        tenant_name="Single Branch Policy Tenant",
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO,
    )
    tenant_id = result["tenant_id"]
    _insert_phase16_tenant_admin(
        workforce_saas_baseline_db,
        tenant_id=tenant_id,
        user_id=985,
        email="single.policy@test.local",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute(
            """
            UPDATE tenant_settings
            SET company_profile_required = 0, company_profile_completed = 1
            WHERE tenant_id = ?
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        _session_user(client, user_id=985, email="single.policy@test.local", role="hr_superadmin", tenant_id=tenant_id)
        page = client.get("/dashboard/admin/policies?tab=policies&policy_child_tab=create")
        html = page.get_data(as_text=True)

        assert page.status_code == 200
        assert "Site" in html
        assert 'for="policy-client"' not in html
        assert 'for="policy-site"' in html

        created = client.post(
            "/dashboard/admin/policies/create",
            data={
                "csrf_token": "csrf-workforce-saas-baseline",
                "scope_type": "CLIENT",
                "client_id": "999",
                "site_id": "999",
                "effective_from": "2026-06-01",
                "work_duration_minutes": "480",
                "grace_minutes": "10",
                "allow_gps": "1",
                "require_selfie": "0",
                "allow_qr": "1",
                "auto_checkout": "0",
                "payroll_scheme": presensi.PAYROLL_SCHEME_PRORATED,
                "payroll_schedule": presensi.PAYROLL_SCHEDULE_MONTH_END,
            },
        )

    assert created.status_code == 302
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        row = conn.execute(
            """
            SELECT tenant_id, scope_type, client_id, site_id,
                   work_duration_minutes, grace_minutes
            FROM employee_capability_attendance_rules
            WHERE tenant_id = ?
            ORDER BY id DESC
            LIMIT 1
            """,
            (tenant_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row[0] == tenant_id
    assert row[1] == "SITE"
    assert row[2] is None
    assert row[3] is not None
    assert row[4] is None
    assert row[5] is None


def test_phase8_operational_workforce_snapshot_rolls_up_attendance_patrol_and_intelligence(workforce_saas_baseline_db):
    tenant_id = presensi._provision_tenant("Operations Tenant", "outsourcing", slug="operations-tenant")
    presensi._activate_tenant_subscription(
        tenant_id,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        addons=[presensi.ADDON_PATROL, presensi.ADDON_AI, presensi.ADDON_REPORTING_ADVANCED],
        source="test",
    )
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            "UPDATE sites SET is_active = 0 WHERE tenant_id = ? AND id != 10",
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, tenant_id, client_id, site_id, created_at
            ) VALUES (401, 'guard.ops@test.local', 'Guard Ops', 'employee',
                'hash', 1, 'enterprise', ?, 1, 10, '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, client_id, site_id, branch_id,
                tenant_id, start_date, status, created_at
            ) VALUES (4001, 401, 1, 10, 10, ?, '2026-05-01', 'ACTIVE', '2026-05-01 00:00:00')
            """,
            (tenant_id,),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, assignment_id, site_id, late_flag, created_at
            ) VALUES (401, 1, 10, 'Guard Ops', 'guard.ops@test.local',
                '2026-05-28', '08:30', 'checkin', 'qr', 4001, 10, 1, '2026-05-28 08:30:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_routes (
                id, client_id, site_id, name, scan_mode, is_active, created_at
            ) VALUES (810, 1, 10, 'Night Patrol', 'qr', 1, '2026-05-28 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_checkpoints (
                id, route_id, site_id, sequence_no, name, qr_code, is_active, created_at
            ) VALUES
                (811, 810, 10, 1, 'Gate', 'QR-GATE', 1, '2026-05-28 00:00:00'),
                (812, 810, 10, 2, 'Warehouse', 'QR-WH', 1, '2026-05-28 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_tours (
                id, route_id, assignment_id, employee_user_id, employee_email,
                site_id, client_id, date, started_at, ended_at, status,
                total_checkpoints, completed_checkpoints, created_at
            ) VALUES (820, 810, 4001, 401, 'guard.ops@test.local',
                10, 1, '2026-05-28', '2026-05-28 20:00:00',
                '2026-05-28 20:30:00', 'completed', 2, 1, '2026-05-28 20:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO patrol_scans (
                tour_id, route_id, employee_email, checkpoint_id, checkpoint_sequence,
                expected_sequence, method, timestamp, validation_status, created_at
            ) VALUES (820, 810, 'guard.ops@test.local', 811, 1, 1,
                'qr', '2026-05-28 20:05:00', ?, '2026-05-28 20:05:00')
            """,
            (presensi.PATROL_SCAN_VALID,),
        )
        conn.execute(
            """
            INSERT INTO patrol_operational_events (
                client_id, site_id, assignment_id, employee_user_id, employee_email,
                employee_name, category, event_type, severity, is_emergency,
                status, note, created_at
            ) VALUES (1, 10, 4001, 401, 'guard.ops@test.local',
                'Guard Ops', 'incident', 'emergency', 'critical', 1,
                'open', 'Gate incident', '2026-05-28 21:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    for _ in range(3):
        presensi._record_login_attempt("guard.ops@test.local", "10.0.0.8", False)

    snapshot = presensi._refresh_operational_workforce_snapshot(
        tenant_id,
        "2026-05-28",
        "2026-05-28",
    )

    assert snapshot["metrics"]["active_clients"] == 1
    assert snapshot["metrics"]["active_sites"] == 1
    assert snapshot["metrics"]["active_assignments"] >= 1
    assert snapshot["metrics"]["late_count"] == 1
    assert snapshot["metrics"]["critical_patrol_events"] == 1
    assert snapshot["metrics"]["security_failed_logins"] == 3
    assert snapshot["patrol_analytics"]["total_tours"] == 1
    assert snapshot["patrol_analytics"]["missed_checkpoints"] == 1
    assert snapshot["patrol_analytics"]["completion_rate"] == 50
    assert any(
        "login monitoring" in recommendation.lower()
        for recommendation in snapshot["workforce_intelligence"]["recommendations"]
    )
    assert snapshot["workforce_intelligence"]["risk_level"] in {
        presensi.OPERATIONAL_RISK_MEDIUM,
        presensi.OPERATIONAL_RISK_HIGH,
        presensi.OPERATIONAL_RISK_CRITICAL,
    }
    assert snapshot["operational_snapshot_id"]
    assert snapshot["patrol_snapshot_id"]
    assert snapshot["intelligence_snapshot_id"]

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM operational_metric_snapshots WHERE tenant_id = ?),
                (SELECT COUNT(*) FROM patrol_analytics_snapshots WHERE tenant_id = ?),
                (SELECT COUNT(*) FROM workforce_intelligence_snapshots WHERE tenant_id = ?)
            """,
            (tenant_id, tenant_id, tenant_id),
        ).fetchone()
    finally:
        conn.close()
    assert rows == (1, 1, 1)


def test_phase9_enterprise_scaling_foundation_runs_jobs_health_readiness_and_backup(workforce_saas_baseline_db, tmp_path):
    tenant_id = presensi._provision_tenant("Scaling Tenant", "outsourcing", slug="scaling-tenant")
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 10", (tenant_id,))
        conn.commit()
    finally:
        conn.close()

    jobs = presensi._schedule_tenant_scaling_jobs(tenant_id, for_date="2026-05-28")
    health_job = presensi._enqueue_background_job(presensi.SCALING_JOB_HEALTH_SNAPSHOT, priority=5)
    assert {job["job_type"] for job in jobs} == {
        presensi.SCALING_JOB_OPERATIONAL_SNAPSHOT,
        presensi.SCALING_JOB_SECURITY_RETENTION,
        presensi.SCALING_JOB_LOGIN_MONITORING,
    }
    assert health_job["status"] == presensi.SCALING_JOB_PENDING

    completed = presensi._run_due_background_jobs(limit=10, now="2099-01-01 00:00:00")
    assert len(completed) == 4
    assert {job["status"] for job in completed} == {presensi.SCALING_JOB_COMPLETED}

    readiness = presensi._record_scaling_readiness_check()
    assert readiness["blocker_count"] == 0
    assert readiness["status"] in {
        presensi.SCALING_READINESS_READY,
        presensi.SCALING_READINESS_WARNING,
    }

    backup = presensi._create_disaster_recovery_backup(str(tmp_path / "backups"))
    assert backup["status"] == "completed"
    assert Path(backup["backup_path"]).exists()
    assert backup["backup_size_bytes"] > 0

    health = presensi._record_platform_health_snapshot()
    assert health["tenant_count"] >= 1
    assert health["database_driver"] == "sqlite"
    assert health["last_backup_at"] is not None

    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        rows = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM platform_background_jobs WHERE status = ?),
                (SELECT COUNT(*) FROM platform_health_snapshots),
                (SELECT COUNT(*) FROM platform_scaling_readiness_checks),
                (SELECT COUNT(*) FROM disaster_recovery_runs WHERE status = 'completed')
            """,
            (presensi.SCALING_JOB_COMPLETED,),
        ).fetchone()
    finally:
        conn.close()
    assert rows == (4, 2, 1, 1)


def test_phase2_3_backfills_default_tenant_branch_project_and_assignments(workforce_saas_baseline_db):
    presensi._init_db()

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        clients = conn.execute("SELECT id, tenant_id FROM clients ORDER BY id").fetchall()
        assert {row["id"] for row in clients} == {1, 2}
        assert all(row["tenant_id"] for row in clients)

        branches = conn.execute("SELECT id, tenant_id, client_id, code FROM branches ORDER BY client_id").fetchall()
        assert [row["client_id"] for row in branches] == [1, 2]
        assert [row["code"] for row in branches] == ["CLIENT-1-DEFAULT", "CLIENT-2-DEFAULT"]

        projects = conn.execute("SELECT id, tenant_id, client_id, branch_id FROM projects ORDER BY client_id").fetchall()
        assert [row["client_id"] for row in projects] == [1, 2]
        assert all(row["branch_id"] for row in projects)

        sites = conn.execute("SELECT id, tenant_id, branch_id, project_id FROM sites ORDER BY id").fetchall()
        assert [row["id"] for row in sites] == [10, 20]
        assert all(row["tenant_id"] and row["branch_id"] and row["project_id"] for row in sites)

        assignments = conn.execute("SELECT id, tenant_id, branch_id, project_id FROM assignments ORDER BY id").fetchall()
        assert [row["id"] for row in assignments] == [1000, 1001]
        assert all(row["tenant_id"] and row["branch_id"] and row["project_id"] for row in assignments)
    finally:
        conn.close()


def test_tenant_scope_resolution_helpers_preserve_client_site_boundaries(workforce_saas_baseline_db):
    presensi._init_db()

    alpha_user = presensi.User(
        id=100,
        email="alpha-admin@test.local",
        role="client_admin",
        name="Alpha Admin",
        tier="enterprise",
        client_id=1,
        site_id=10,
    )

    assert presensi._resolve_tenant_id_for_client(1)
    assert presensi._resolve_tenant_id_for_site(10) == presensi._resolve_tenant_id_for_client(1)
    assert presensi._resolve_tenant_id_for_user(alpha_user) == presensi._resolve_tenant_id_for_client(1)
    assert presensi._tenant_scope_allows_client(alpha_user, 1) is True
    assert presensi._tenant_scope_allows_client(alpha_user, 2) is False
    assert presensi._tenant_scope_allows_site(alpha_user, 10) is True
    assert presensi._tenant_scope_allows_site(alpha_user, 20) is False


def test_admin_clients_page_only_lists_current_tenant_clients(workforce_saas_baseline_db):
    tenant_a = presensi._provision_tenant_foundation(
        tenant_name="Tenant Alpha",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    tenant_b = presensi._provision_tenant_foundation(
        tenant_name="Tenant Beta",
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        selected_package=presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
    )["tenant_id"]
    conn = sqlite3.connect(workforce_saas_baseline_db)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_a,))
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 2", (tenant_b,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 10", (tenant_a,))
        conn.execute("UPDATE sites SET tenant_id = ? WHERE id = 20", (tenant_b,))
        conn.commit()
    finally:
        conn.close()

    tenant_a_clients = presensi._list_clients_for_tenant(tenant_a)
    tenant_a_client_names = {client["name"] for client in tenant_a_clients}
    assert "Client Alpha" in tenant_a_client_names
    assert "Client Beta" not in tenant_a_client_names

    tenant_a_admin = presensi.User(
        id=998,
        email="tenant.alpha.clients@test.local",
        role="hr_superadmin",
        name="Tenant Alpha Admin",
        tier="enterprise",
        tenant_id=tenant_a,
    )
    assert presensi._tenant_scope_allows_client(tenant_a_admin, 1) is True
    assert presensi._tenant_scope_allows_client(tenant_a_admin, 2) is False


def test_tenant_onboarding_helper_creates_multi_branch_hierarchy(workforce_saas_baseline_db):
    result = presensi._onboard_tenant_organization(
        tenant_name="Tenant Baru",
        organization_type="multi_branch",
        owner_user_id=200,
        client_id=1,
        default_site_name="Tenant Baru HQ",
    )

    assert result["tenant_id"]
    assert result["organization_type"] == presensi.TENANT_ORG_MULTI_BRANCH
    assert result["branch_id"]
    assert result["project_id"]
    assert result["site_id"]

    conn = sqlite3.connect(workforce_saas_baseline_db)
    conn.row_factory = sqlite3.Row
    try:
        owner = conn.execute("SELECT tenant_id FROM users WHERE id = 200").fetchone()
        assert owner["tenant_id"] == result["tenant_id"]

        site = conn.execute(
            "SELECT tenant_id, client_id, branch_id, project_id FROM sites WHERE id = ?",
            (result["site_id"],),
        ).fetchone()
        assert site["tenant_id"] == result["tenant_id"]
        assert site["client_id"] == 1
        assert site["branch_id"] == result["branch_id"]
        assert site["project_id"] == result["project_id"]
    finally:
        conn.close()
