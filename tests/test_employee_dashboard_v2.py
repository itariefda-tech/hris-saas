import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.account_provisioning import ensure_employee_account_phase_k_schema
from services.assignment_identity_migration import AssignmentIdentityMigration
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


@pytest.fixture()
def employee_v2_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_v2.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-v2")
    presensi._init_db()
    return db_path


def _seed_employee_v2_data(db_path: Path) -> None:
    password_hash = presensi._generate_password_hash("secret123")
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tier, created_at, client_id, site_id
            ) VALUES (
                10, 'guard@acme.test', 'Guard Acme', 'employee', ?,
                1, 'basic', '2026-05-01 00:00:00', 1, 1
            )
            """,
            (password_hash,),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, created_at, site_id
            ) VALUES (
                10, 'G-0010', 'Guard Acme', 'guard@acme.test', '0812',
                'Jakarta', 'L', 'single', 1, '2026-05-01 00:00:00', 1
            )
            """
        )
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (
                1, 'Acme Security', 'Jakarta', 'office@acme.test', '021',
                'PIC', 'Ops', '0813', '2026-05-01 00:00:00'
            )
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, is_active, created_at)
            VALUES (1, 1, 'Gate Barat', 1, '2026-05-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                employee_user_id, client_id, site_id, job_title,
                start_date, status, created_at
            ) VALUES (
                10, 1, 1, 'Security Guard', '2026-05-01',
                'ACTIVE', '2026-05-01 00:00:00'
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def _seed_employee_v2_roster(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO shifts (
                id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active,
                created_at
            ) VALUES (
                91143, 'Employee V2 Test Shift', 'EMP-V2-TEST',
                '09:00', '17:00', 0, 420, 0, 0, 1,
                '2026-01-01 00:00:00'
            )
            """
        )
        assignment_id = conn.execute(
            "SELECT id FROM assignments WHERE employee_user_id = 10"
        ).fetchone()[0]
        tenant_id = conn.execute("SELECT tenant_id FROM users WHERE id = 10").fetchone()[0]
        conn.execute(
            "UPDATE employees SET tenant_id = ?, client_id = 1, site_id = 1 WHERE id = 10",
            (tenant_id,),
        )
        conn.execute("UPDATE assignments SET employee_id = 10 WHERE id = ?", (assignment_id,))
        conn.commit()
    finally:
        conn.close()
    work_mode_payload = {
        "tenant_id": tenant_id,
        "key": "ONSITE",
        "name": "Onsite Employee V2 Test",
        "description": "Canonical test policy for Employee V2 attendance.",
        "requires_site_geofence": 0,
        "allows_mobile_gps": 1,
        "requires_selfie": 0,
        "requires_task_context": 0,
        "requires_client_context": 0,
        "requires_approval": 0,
        "is_active": 1,
    }
    conn = sqlite3.connect(db_path)
    try:
        existing_policy = conn.execute(
            "SELECT id FROM work_mode_policies WHERE COALESCE(tenant_id, 0) = COALESCE(?, 0) AND key = 'ONSITE' LIMIT 1",
            (tenant_id,),
        ).fetchone()
    finally:
        conn.close()
    if existing_policy:
        work_mode_policy_id = int(existing_policy[0])
        presensi._update_work_mode_policy(work_mode_policy_id, work_mode_payload)
    else:
        work_mode_policy_id = presensi._create_work_mode_policy(work_mode_payload)
    conn = sqlite3.connect(db_path)
    try:
        work_mode_policy_version_id = conn.execute(
            "SELECT id FROM work_mode_policy_versions WHERE policy_id = ? ORDER BY version DESC LIMIT 1",
            (work_mode_policy_id,),
        ).fetchone()[0]
    finally:
        conn.close()
    payload, error = presensi._roster_payload_from_values(
        assignment_id=assignment_id,
        tenant_id=tenant_id,
        roster_date=presensi._today_key(),
        shift_id=91143,
        work_mode_policy_id=work_mode_policy_id,
        work_mode_policy_version_id=work_mode_policy_version_id,
        source="employee_v2_test_fixture",
    )
    assert error is None
    presensi._upsert_employee_roster(payload)


def _login_employee(client):
    return client.post(
        "/api/auth/login",
        json={
            "identifier": "guard@acme.test",
            "password": "secret123",
            "login_type": "email",
        },
    )


def test_employee_v2_resolves_employee_first_assignment_after_account_link(
    employee_v2_db,
):
    _seed_employee_v2_data(employee_v2_db)
    tenant_id = _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="Employee First Dashboard Tenant",
    )
    conn = sqlite3.connect(employee_v2_db)
    conn.row_factory = sqlite3.Row
    try:
        ensure_employee_account_phase_k_schema(conn)
        conn.commit()
        AssignmentIdentityMigration(conn).apply()
        assignment_id = int(
            conn.execute(
                "SELECT id FROM assignments WHERE employee_user_id=10"
            ).fetchone()["id"]
        )
        conn.execute(
            """
            UPDATE assignments
            SET employee_id=10, employee_user_id=NULL, tenant_id=?
            WHERE id=?
            """,
            (tenant_id, assignment_id),
        )
        conn.execute(
            """
            INSERT INTO employee_account_provisionings (
                tenant_id,employee_id,user_id,status,credential_version,
                credential_issued_at,credential_expires_at,created_by_user_id,
                updated_by_user_id,created_at,updated_at
            ) VALUES (?,10,10,'READY',1,CURRENT_TIMESTAMP,'2099-01-01T00:00:00+00:00',
                      10,10,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    employee_user = presensi.User(
        id=10,
        email="guard@acme.test",
        role="employee",
        name="Guard Acme",
        tier="basic",
        tenant_id=tenant_id,
        client_id=1,
        site_id=1,
    )
    with flask_app.test_request_context("/api/employee/dashboard-v2"):
        payload = presensi._employee_dashboard_v2_payload(employee_user)
    assert payload["profile"]["job_title"] == "Security Guard"
    assert payload["profile"]["site"] == "Gate Barat"
    assert payload["assignment"]["site_id"] == 1
    resolved = presensi._get_active_assignment(10)
    assert resolved is not None
    assert int(resolved["id"]) == assignment_id
    assert resolved["employee_user_id"] is None


def test_attendance_readiness_uses_assigned_site_timezone_for_live_business_date(
    employee_v2_db,
    monkeypatch,
):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="Attendance Site Timezone Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute("UPDATE sites SET timezone='Asia/Tokyo' WHERE id=1")
        conn.execute("UPDATE employee_rosters SET roster_date='2026-09-09' WHERE employee_user_id=10")
        conn.commit()
    finally:
        conn.close()

    requested_timezones = []

    def local_now(timezone_name=None):
        requested_timezones.append(timezone_name)
        return datetime(2026, 9, 9, 0, 5, 0) if timezone_name == "Asia/Tokyo" else datetime(2026, 9, 8, 22, 5, 0)

    monkeypatch.setattr(presensi, "_today_key", lambda: "2026-09-08")
    monkeypatch.setattr(presensi, "_attendance_local_now", local_now)
    employee_user = presensi.User(id=10, email="guard@acme.test", role="employee", name="Guard Acme", tier="basic")

    readiness = presensi._attendance_readiness_for_user(employee_user, action="checkin", method="gps")

    assert readiness["date"] == "2026-09-09"
    assert readiness["work_plan"]["source"] == "roster"
    assert "employee_roster_missing" not in {item["code"] for item in readiness["blockers"]}
    assert requested_timezones == ["Asia/Jakarta", "Asia/Tokyo"]


def test_employee_v2_canonical_employee_resolution_never_depends_on_matching_email(
    employee_v2_db,
):
    _seed_employee_v2_data(employee_v2_db)
    tenant_id = _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="Canonical Identity Dashboard Tenant",
    )
    conn = sqlite3.connect(employee_v2_db)
    conn.row_factory = sqlite3.Row
    try:
        ensure_employee_account_phase_k_schema(conn)
        conn.commit()
        AssignmentIdentityMigration(conn).apply()
        conn.execute(
            "UPDATE assignments SET employee_id=10, employee_user_id=NULL, tenant_id=? WHERE employee_user_id=10",
            (tenant_id,),
        )
        conn.execute(
            "UPDATE employees SET email='canonical.employee.identity@test.local' WHERE id=10"
        )
        conn.execute(
            """
            INSERT INTO employee_account_provisionings (
                tenant_id,employee_id,user_id,status,credential_version,
                credential_issued_at,credential_expires_at,created_by_user_id,
                updated_by_user_id,created_at,updated_at
            ) VALUES (?,10,10,'READY',1,CURRENT_TIMESTAMP,'2099-01-01T00:00:00+00:00',
                      10,10,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
            """,
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()

    user = presensi.User(
        id=10,
        email="guard@acme.test",
        role="employee",
        name="Guard Acme",
        tier="basic",
        tenant_id=tenant_id,
        client_id=1,
        site_id=1,
    )
    resolved_employee = presensi._employee_for_user(user)
    assert resolved_employee is not None
    assert int(resolved_employee["id"]) == 10
    assert resolved_employee["email"] == "canonical.employee.identity@test.local"
    assert presensi._employee_by_email(user.email, only_active=False) is None
    wrong_tenant_user = presensi.User(
        id=10,
        email="guard@acme.test",
        role="employee",
        name="Guard Acme",
        tier="basic",
        tenant_id=tenant_id + 1,
        client_id=1,
        site_id=1,
    )
    assert presensi._employee_for_user(wrong_tenant_user) is None

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_request_context("/api/employee/dashboard-v2"):
        payload = presensi._employee_dashboard_v2_payload(user)
    assert payload["profile"]["job_title"] == "Security Guard"
    assert payload["assignment"]["site_id"] == 1


def test_employee_v2_active_assignment_resolver_enforces_effective_dates(
    employee_v2_db,
):
    _seed_employee_v2_data(employee_v2_db)
    tenant_id = _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="Dated Assignment Dashboard Tenant",
    )
    today = date.fromisoformat(presensi._today_key())
    conn = sqlite3.connect(employee_v2_db)
    conn.row_factory = sqlite3.Row
    try:
        AssignmentIdentityMigration(conn).apply()
        assignment_id = int(
            conn.execute("SELECT id FROM assignments WHERE employee_user_id=10").fetchone()["id"]
        )
        conn.execute(
            """
            UPDATE assignments
            SET employee_id=10, tenant_id=?, start_date=?, end_date=?, job_title='Current Dated Role'
            WHERE id=?
            """,
            (
                tenant_id,
                (today - timedelta(days=5)).isoformat(),
                (today + timedelta(days=5)).isoformat(),
                assignment_id,
            ),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                tenant_id,employee_user_id,employee_id,client_id,site_id,job_title,
                start_date,end_date,status,created_at
            ) VALUES (?,?,?,?,?,'Future Role',?,NULL,'ACTIVE',CURRENT_TIMESTAMP)
            """,
            (
                tenant_id,
                10,
                10,
                1,
                1,
                (today + timedelta(days=10)).isoformat(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    current = presensi._get_active_assignment(10)
    assert current is not None
    assert current["job_title"] == "Current Dated Role"

    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute(
            "UPDATE assignments SET end_date=? WHERE id=?",
            ((today - timedelta(days=1)).isoformat(), assignment_id),
        )
        conn.commit()
    finally:
        conn.close()
    assert presensi._get_active_assignment(10) is None


def _enable_employee_dashboard_v2_for_client(client_id: int = 1) -> None:
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])


def _enable_employee_dashboard_v2_security_addons() -> None:
    presensi._set_global_addons(
        [
            presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
            presensi.ADDON_PATROL_OPS,
            presensi.ADDON_PATROL,
        ]
    )


def _stage5_employee_user() -> presensi.User:
    return presensi.User(
        id=50400,
        email="stage5@test.local",
        role="employee",
        name="Stage5 Worker",
        tier="enterprise",
        tenant_id=50100,
    )


def _attach_seed_employee_to_tenant(db_path: Path, *, organization_type: str, tenant_name: str) -> int:
    package_key = (
        presensi.SUBSCRIPTION_PACKAGE_HRIS_PRO
        if organization_type == presensi.TENANT_ORG_SINGLE_BRANCH
        else presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE
    )
    tenant_id = presensi._provision_tenant_foundation(
        tenant_name=tenant_name,
        organization_type=organization_type,
        selected_package=package_key,
    )["tenant_id"]
    conn = sqlite3.connect(db_path)
    try:
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE sites SET tenant_id = ?, client_id = 1 WHERE id = 1", (tenant_id,))
        conn.execute("UPDATE users SET tenant_id = ?, client_id = 1, site_id = 1 WHERE id = 10", (tenant_id,))
        conn.execute(
            "UPDATE assignments SET tenant_id = ?, client_id = 1, site_id = 1 WHERE employee_user_id = 10",
            (tenant_id,),
        )
        conn.commit()
    finally:
        conn.close()
    return tenant_id


def test_employee_v2_break_buttons_follow_event_based_break_scope(employee_v2_db, monkeypatch):
    employee_user = _stage5_employee_user()
    monkeypatch.setattr(presensi, "_today_key", lambda: "2026-07-18")
    monkeypatch.setattr(presensi, "_attendance_local_now", lambda _tz=None: presensi.datetime(2026, 7, 18, 9, 0, 0))
    monkeypatch.setattr(presensi, "_current_user", lambda: employee_user)
    _enable_employee_dashboard_v2_for_client()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            """
            UPDATE sites
            SET latitude = ?, longitude = ?, radius_meters = ?
            WHERE id = ?
            """,
            (-6.2, 106.816666, 250, 50300),
        )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, site_id, shift_id, effective_from,
                allow_gps, require_selfie, allow_qr, strict_proof_required,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, "SITE", 50300, 50600, "2026-07-01", 1, 0, 0, 0, presensi._now_ts(), presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, branch_id, employee_name,
                employee_email, date, time, action, method, source, assignment_id,
                site_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                50100,
                50500,
                50200,
                50300,
                "Stage5 Worker",
                "stage5@test.local",
                "2026-07-18",
                "08:00",
                "checkin",
                "gps",
                "app",
                50700,
                50300,
                "2026-07-18 08:00:00",
            ),
        )
        conn.commit()
    finally:
        conn.close()


    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-test"}
    with flask_app.test_client() as client:
        with client.session_transaction() as session:
            session["user"] = {"id": employee_user.id, "role": employee_user.role, "email": employee_user.email}
            session["csrf_token"] = "csrf-test"

        page_without_break = client.get("/dashboard/pegawai-enterprise/attendance")
        assert page_without_break.status_code == 200
        html_without_break = page_without_break.get_data(as_text=True)
        assert 'data-v2-attendance-action="break_start"' not in html_without_break
        assert 'data-v2-attendance-action="break_end"' not in html_without_break

        actor = presensi.User(
            id=59920,
            email="break.admin@test.local",
            role="hr_superadmin",
            name="Break Admin",
            tier="enterprise",
            tenant_id=50100,
        )
        presensi._create_break_schedule(
            {
                "name": "Event Based Site Break",
                "scope_type": "SITE",
                "site_id": 50300,
                "shift_id": 50600,
                "break_type": "event_based",
                "break_minutes": 0,
                "break_paid": 0,
                "break_min_minutes": 0,
                "break_max_minutes": 60,
                "status": "active",
                "effective_from": "2026-07-01",
            },
            actor,
        )

        monkeypatch.setenv("EMPLOYEE_CAPABILITY_ENFORCEMENT_ENABLED", "1")
        conn = presensi._db_connect()
        try:
            # The Break Schedule writer already created a SITE capability.
            # A tenant default cannot override it; exercise an explicit SITE override.
            setting_id = conn.execute(
                """
                INSERT INTO employee_capability_settings
                    (tenant_id, scope_type, site_id, effective_from, status, revision, created_at)
                VALUES (50100, 'SITE', 50300, '2026-01-01', 'active', 1, ?)
                """,
                (presensi._now_ts(),),
            ).lastrowid
            conn.execute(
                "INSERT INTO employee_capability_values (setting_id, capability_key, enabled, updated_at) VALUES (?, 'attendance.break_time', 0, ?)",
                (setting_id, presensi._now_ts()),
            )
            conn.commit()
        finally:
            conn.close()

        capability_off_page = client.get("/dashboard/pegawai-enterprise/attendance")
        assert capability_off_page.status_code == 200
        assert 'data-v2-attendance-action="break_start"' not in capability_off_page.get_data(as_text=True)
        capability_off_readiness = client.get("/api/attendance/readiness?action=break_start&method=gps")
        assert capability_off_readiness.status_code == 409
        assert "CAPABILITY_DISABLED" in {
            item["code"] for item in capability_off_readiness.get_json()["data"]["blockers"]
        }
        capability_off_start = client.post(
            "/api/attendance/break-start",
            data={"csrf_token": "csrf-test", "method": "gps", "lat": "-6.2", "lng": "106.816666"},
            headers=headers,
        )
        assert capability_off_start.status_code == 403

        conn = presensi._db_connect()
        try:
            conn.execute(
                "UPDATE employee_capability_values SET enabled = 1, updated_at = ? WHERE setting_id = ? AND capability_key = 'attendance.break_time'",
                (presensi._now_ts(), setting_id),
            )
            conn.commit()
        finally:
            conn.close()

        page_with_break = client.get("/dashboard/pegawai-enterprise/attendance")
        assert page_with_break.status_code == 200
        html_with_break = page_with_break.get_data(as_text=True)
        assert 'data-v2-attendance-action="break_start"' in html_with_break
        assert 'data-v2-attendance-action="break_end"' in html_with_break

        break_start = client.post(
            "/api/attendance/break-start",
            data={
                "csrf_token": "csrf-test",
                "method": "gps",
                "lat": "-6.2",
                "lng": "106.816666",
                "accuracy": "10",
                "device_time": "2026-07-18T09:00:00+07:00",
            },
            headers=headers,
        )
        assert break_start.status_code == 200
        assert break_start.get_json()["data"]["action"] == "break_start"

        conn = presensi._db_connect()
        try:
            conn.execute(
                "UPDATE employee_capability_values SET enabled = 0, updated_at = ? WHERE setting_id = ? AND capability_key = 'attendance.break_time'",
                (presensi._now_ts(), setting_id),
            )
            conn.commit()
        finally:
            conn.close()

        break_end = client.post(
            "/api/attendance/break-end",
            data={
                "csrf_token": "csrf-test",
                "method": "gps",
                "lat": "-6.2",
                "lng": "106.816666",
                "accuracy": "10",
                "device_time": "2026-07-18T09:30:00+07:00",
            },
            headers=headers,
        )
        assert break_end.status_code == 200
        assert break_end.get_json()["data"]["action"] == "break_end"

        # The existing daily-action unique index permits one persisted break
        # pair; readiness must not offer another start that would raise SQL 500.
        completed = client.get("/api/attendance/readiness?action=break_start&method=gps")
        assert completed.status_code == 409
        assert "break_completed" in {item["code"] for item in completed.get_json()["data"]["blockers"]}


def test_employee_v2_attendance_permission_renders_regularization_form(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    employee_user = presensi.User(
        id=10,
        email="guard@acme.test",
        role="employee",
        name="Guard Acme",
        tier="basic",
    )
    presensi._create_attendance_correction_request(
        {
            "employee_user_id": employee_user.id,
            "employee_email": employee_user.email,
            "work_date": "2026-07-18",
            "correction_type": "missing_punch",
            "after": {"action": "checkout", "checkout": "17:00", "time": "17:00"},
            "reason": "Forgot checkout after duty.",
        },
        employee_user,
        submit=False,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        page = client.get("/dashboard/pegawai-enterprise/attendance/permission")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'data-v2-regularization-form' in html
        assert 'name="regularization_type"' in html
        assert 'data-v2-regularization-list' in html
        assert 'data-v2-regularization-submit=' in html
        assert 'data-v2-regularization-cancel=' in html


def test_employee_without_enterprise_capability_stays_on_standard_dashboard(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        assert login.get_json()["next_url"] == "/dashboard/pegawai"

        enterprise = client.get("/dashboard/pegawai-enterprise")
        assert enterprise.status_code == 302
        assert enterprise.headers["Location"].endswith("/dashboard/pegawai")

        preview = client.get("/dashboard/pegawai?v=2")
        assert preview.status_code == 200
        assert "Employee HRIS" in preview.get_data(as_text=True)


def test_dashboard_v2_requires_only_owner_toggle_not_client_package(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    presensi._set_client_package(1, presensi.CLIENT_PACKAGE_PRO)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        assert login.get_json()["next_url"] == "/dashboard/pegawai-enterprise"
        enterprise = client.get("/dashboard/pegawai-enterprise")
        assert enterprise.status_code == 200

    presensi._set_global_addons([presensi.ADDON_HRIS_PRO])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        assert login.get_json()["next_url"] == "/dashboard/pegawai"

    presensi._set_global_addons([presensi.ADDON_ENTERPRISE_TIER])
    presensi._set_client_package(1, presensi.CLIENT_PACKAGE_PRO)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        assert login.get_json()["next_url"] == "/dashboard/pegawai-enterprise"


def test_employee_with_enterprise_capability_uses_v2_dashboard_and_payload(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        assert login.get_json()["next_url"] == "/dashboard/pegawai-enterprise"

        page = client.get("/dashboard/pegawai-enterprise")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'data-dashboard-v2-root' in html
        assert "Employee HRIS" in html
        assert "Patroli Hari Ini" not in html
        assert "Laporan Kejadian" not in html
        assert "Jumlah Insiden" not in html
        assert 'href="/dashboard/pegawai-enterprise/guardtur"' not in html
        assert 'href="/dashboard/pegawai-enterprise/emergency"' not in html

        payload = client.get("/api/employee/dashboard-v2")
        assert payload.status_code == 200
        data = payload.get_json()["data"]
        assert data["profile"]["site"] == "Gate Barat"
        assert data["capabilities"]["employee_dashboard_enterprise"] is True
        assert data["capabilities"]["patrol_ops"] is False
        assert data["capabilities"]["guard_tour"] is False
        facility_keys = [item["key"] for item in data["facilities"]]
        assert facility_keys[:5] == [
            "personal_profile",
            "personal_documents",
            "personal_hr",
            "personal_payroll",
            "personal_settings",
        ]
        assert facility_keys[5:10] == [
            "attendance_check",
            "page_9",
            "attendance_selfie",
            "attendance_permission",
            "attendance_report",
        ]
        assert "emergency_command" not in facility_keys
        assert "guard_mission" not in facility_keys
        assert len(data["facilities"]) == 10
        assert len(data["kpi_big"]) == 4
        assert [item["key"] for item in data["kpi_big"]] == [
            "attendance",
            "leave_status",
            "pending_actions",
            "company_updates",
        ]
        assert len(data["kpi_small"]) == 9
        assert not any(item["key"] == "incident_month" for item in data["kpi_small"])


def test_single_branch_employee_dashboards_use_company_and_work_location_labels(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        tenant_name="Single Branch Tenant",
    )
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200

        legacy = client.get("/dashboard/pegawai")
        assert legacy.status_code == 200
        legacy_html = legacy.get_data(as_text=True)
        assert "Single Branch Tenant" in legacy_html
        assert "LOKASI KERJA" in legacy_html
        assert "Group Lokasi Kerja" in legacy_html
        assert "Acme Security" not in legacy_html
        assert "Client belum ditetapkan" not in legacy_html

        payload = client.get("/api/employee/dashboard-v2").get_json()["data"]
        big_labels = {item["key"]: item["label"] for item in payload["kpi_big"]}
        small_labels = {item["key"]: item["label"] for item in payload["kpi_small"]}
        assert payload["profile"]["client"] == "Single Branch Tenant"
        assert payload["profile"]["site"] == "Gate Barat"
        assert payload["profile"]["scope"]["primary_label"] == "Perusahaan"
        assert payload["profile"]["scope"]["secondary_label"] == "Lokasi Kerja"
        assert payload["profile"]["scope"]["show_client"] is False
        assert big_labels["attendance"] == "Presensi Hari Ini"
        assert big_labels["leave_status"] == "Izin & Cuti"
        assert big_labels["pending_actions"] == "Aksi Pending"
        assert big_labels["company_updates"] == "Update Perusahaan"
        assert small_labels["late_days"] == "Hari Telat"
        assert small_labels["absence_days"] == "Tidak Masuk"
        assert small_labels["present_days"] == "Kehadiran"

        v2_page = client.get("/dashboard/pegawai-enterprise")
        assert v2_page.status_code == 200
        v2_html = v2_page.get_data(as_text=True)
        assert "Single Branch Tenant" in v2_html
        assert "Acme Security" not in v2_html


def test_single_branch_employee_v2_uses_user_site_when_assignment_missing(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        tenant_name="Single Branch Tenant",
    )
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute("DELETE FROM assignments WHERE employee_user_id = 10")
        conn.execute("UPDATE users SET client_id = NULL WHERE id = 10")
        conn.execute("UPDATE employees SET site_id = NULL WHERE id = 10")
        conn.commit()
    finally:
        conn.close()
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        payload = client.get("/api/employee/dashboard-v2").get_json()["data"]
        labels = {item["key"]: item["label"] for item in payload["kpi_small"]}
        values = {item["key"]: item["value"] for item in payload["kpi_small"]}

        assert payload["profile"]["client"] == "Single Branch Tenant"
        assert payload["profile"]["site"] == "Gate Barat"
        assert payload["profile"]["scope"]["secondary_label"] == "Lokasi Kerja"
        assert "Site belum aktif" not in str(payload)
        assert "Client belum ditetapkan" not in str(payload)
        assert labels["absence_days"] == "Tidak Masuk"
        assert values["absence_days"] == "0"
        assert labels["present_days"] == "Kehadiran"
        assert labels["late_days"] == "Hari Telat"


def test_multi_branch_employee_dashboards_use_company_and_branch_site_labels(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_MULTI_BRANCH,
        tenant_name="Multi Branch Tenant",
    )
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200

        legacy = client.get("/dashboard/pegawai")
        assert legacy.status_code == 200
        legacy_html = legacy.get_data(as_text=True)
        assert "Multi Branch Tenant" in legacy_html
        assert "CABANG / SITE" in legacy_html
        assert "Group Cabang / Site" in legacy_html
        assert "Acme Security" not in legacy_html

        payload = client.get("/api/employee/dashboard-v2").get_json()["data"]
        assert payload["profile"]["client"] == "Multi Branch Tenant"
        assert payload["profile"]["site"] == "Gate Barat"
        assert payload["profile"]["scope"]["primary_label"] == "Perusahaan"
        assert payload["profile"]["scope"]["secondary_label"] == "Cabang / Site"
        assert payload["profile"]["scope"]["show_client"] is False


def test_employee_v2_security_addons_expose_vertical_surfaces(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        page = client.get("/dashboard/pegawai-enterprise")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "Presensi Hari Ini" in html
        assert "Izin &amp; Cuti" in html
        assert 'href="/dashboard/pegawai-enterprise/guardtur"' in html
        assert 'href="/dashboard/pegawai-enterprise/emergency"' in html

        payload = client.get("/api/employee/dashboard-v2")
        assert payload.status_code == 200
        data = payload.get_json()["data"]
        facility_keys = [item["key"] for item in data["facilities"]]
        assert facility_keys[:5] == [
            "personal_profile",
            "personal_documents",
            "personal_hr",
            "personal_payroll",
            "personal_settings",
        ]
        assert facility_keys[5:10] == [
            "attendance_check",
            "page_9",
            "attendance_selfie",
            "attendance_permission",
            "attendance_report",
        ]
        assert facility_keys[10:15] == [
            "emergency_command",
            "patrol_gate",
            "patrol_handover",
            "patrol_incident",
            "patrol_evidence",
        ]
        assert facility_keys[15:20] == [
            "guard_mission",
            "guard_map",
            "guard_scanner",
            "guard_report",
            "guard_setup",
        ]
        assert "sos" not in set(facility_keys)
        assert "handover" not in {item["key"] for item in data["facilities"]}
        assert len(data["facilities"]) == 20
        facilities_by_key = {item["key"]: item for item in data["facilities"]}
        assert facilities_by_key["attendance_check"]["href"] == "/dashboard/pegawai-enterprise/attendance"
        assert facilities_by_key["page_9"]["href"] == "/dashboard/pegawai-enterprise/selfie"
        assert facilities_by_key["emergency_command"]["href"] == "/dashboard/pegawai-enterprise/emergency"
        assert facilities_by_key["patrol_gate"]["href"] == "/dashboard/pegawai-enterprise/patrol/gate"
        assert facilities_by_key["patrol_handover"]["href"] == "/dashboard/pegawai-enterprise/patrol"
        assert facilities_by_key["patrol_incident"]["href"] == "/dashboard/pegawai-enterprise/patrol/incident"
        assert facilities_by_key["patrol_evidence"]["href"] == "/dashboard/pegawai-enterprise/patrol/evidence"
        assert facilities_by_key["guard_mission"]["href"] == "/dashboard/pegawai-enterprise/guardtur"
        assert facilities_by_key["guard_map"]["href"] == "/dashboard/pegawai-enterprise/guardtur/map"
        assert facilities_by_key["guard_scanner"]["href"] == "/dashboard/pegawai-enterprise/guardtur/scanner"
        assert facilities_by_key["guard_report"]["href"] == "/dashboard/pegawai-enterprise/guardtur/report"
        assert facilities_by_key["guard_setup"]["href"] == "/dashboard/pegawai-enterprise/guardtur/setup"
        assert facilities_by_key["personal_profile"]["href"] == "/dashboard/pegawai-enterprise/personal"
        assert facilities_by_key["personal_documents"]["href"] == "/dashboard/pegawai-enterprise/personal/documents"
        assert facilities_by_key["personal_hr"]["href"] == "/dashboard/pegawai-enterprise/personal/hr"
        assert facilities_by_key["personal_payroll"]["href"] == "/dashboard/pegawai-enterprise/personal/payroll"
        assert facilities_by_key["personal_settings"]["href"] == "/dashboard/pegawai-enterprise/personal/settings"
        assert facilities_by_key["personal_profile"]["enabled"] is True
        assert facilities_by_key["personal_documents"]["enabled"] is True


def test_employee_v2_policy_can_enable_security_facilities_without_security_addons(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                scope_type, client_id, site_id, effective_from,
                allow_gps, require_selfie, allow_qr,
                guard_tour_enabled, patrol_ops_enabled,
                created_at, updated_at
            ) VALUES (
                'SITE', NULL, 1, '2026-01-01',
                1, 0, 1,
                1, 1,
                '2026-01-01 00:00:00', '2026-01-01 00:00:00'
            )
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        home = client.get("/dashboard/pegawai-enterprise")
        assert home.status_code == 200
        assert home.headers["Cache-Control"] == "no-store, private, max-age=0"
        home_html = home.get_data(as_text=True)
        assert 'href="/dashboard/pegawai-enterprise/guardtur"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/emergency"' in home_html
        assert 'data-nav-item-count="5"' in home_html
        assert 'bottom-nav-item--patrol' in home_html
        assert 'bottom-nav-item--guardtur' in home_html

        payload = client.get("/api/employee/dashboard-v2").get_json()["data"]
        assert payload["capabilities"]["guard_tour"] is True
        assert payload["capabilities"]["patrol_ops"] is True
        assert payload["capabilities"]["vertical_policy_source"] == "tenant_site_policy"
        assert payload["nav"]["patrol"] is True
        assert payload["nav"]["guardtur"] is True
        facility_keys = {item["key"] for item in payload["facilities"]}
        assert "guard_mission" in facility_keys
        assert "emergency_command" in facility_keys

        assert client.get("/dashboard/pegawai-enterprise/guardtur").status_code == 200
        assert client.get("/dashboard/pegawai-enterprise/emergency").status_code == 200


def test_employee_v2_policy_no_hides_security_icons_and_rejects_stale_partial(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                scope_type, client_id, site_id, effective_from,
                guard_tour_enabled, patrol_ops_enabled, created_at, updated_at
            ) VALUES (
                'SITE', NULL, 1, '2026-01-01', 0, 0,
                '2026-01-01 00:00:00', '2026-01-01 00:00:00'
            )
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        home = client.get("/dashboard/pegawai-enterprise")
        assert home.status_code == 200
        html = home.get_data(as_text=True)
        assert 'data-facility-key="emergency_command"' not in html
        assert 'data-facility-key="guard_mission"' not in html
        assert 'data-nav-key="patrol"' not in html
        assert 'data-nav-key="guardtur"' not in html
        assert client.get("/api/employee/dashboard-v2/partial/patrol").status_code == 404
        assert client.get("/api/employee/dashboard-v2/partial/guardtur").status_code == 404

    js = (Path(presensi.__file__).resolve().parent / "static/js/employee_v2.js").read_text(encoding="utf-8")
    assert "reconcileVerticalAccess(data)" in js
    assert "tile.remove()" in js


def test_employee_policy_overrides_site_policy_for_security_access(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                scope_type, client_id, site_id, employee_id, effective_from,
                guard_tour_enabled, patrol_ops_enabled, created_at, updated_at
            ) VALUES
                ('SITE', NULL, 1, NULL, '2026-01-01', 1, 1,
                 '2026-01-01 00:00:00', '2026-01-01 00:00:00'),
                ('EMPLOYEE', 1, 1, 10, '2026-01-01', 0, 0,
                 '2026-01-01 00:00:01', '2026-01-01 00:00:01')
            """
        )
        conn.commit()
    finally:
        conn.close()

    resolved = presensi._resolve_attendance_policy(
        site_id=1,
        client_id=1,
        shift_id=None,
        as_of_date="2026-07-21",
        employee_id=10,
    )
    assert resolved["policy_source"] == "tenant_employee_policy"
    assert resolved["guard_tour_enabled"] == 0
    assert resolved["patrol_ops_enabled"] == 0

    site_fallback = presensi._resolve_attendance_policy(
        site_id=1,
        client_id=1,
        shift_id=None,
        as_of_date="2026-07-21",
    )
    assert site_fallback["policy_source"] == "tenant_site_policy"
    assert site_fallback["guard_tour_enabled"] == 1
    assert site_fallback["patrol_ops_enabled"] == 1

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        home = client.get("/dashboard/pegawai-enterprise")
        assert home.status_code == 200
        html = home.get_data(as_text=True)
        assert 'data-nav-key="patrol"' not in html
        assert 'data-nav-key="guardtur"' not in html
        assert client.get("/api/employee/dashboard-v2/partial/patrol").status_code == 404
        assert client.get("/api/employee/dashboard-v2/partial/guardtur").status_code == 404


def test_employee_v2_owner_can_switch_bottom_nav_to_lite_fab(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    presensi._set_employee_v2_premium_fab_enabled(False)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        home = client.get("/dashboard/pegawai-enterprise")
        assert home.status_code == 200
        home_html = home.get_data(as_text=True)
        assert 'data-fab-variant="lite"' in home_html
        assert "employee-v2-bottom-nav--lite" in home_html
        assert 'href="/dashboard/pegawai-enterprise/attendance"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/guardtur"' in home_html

        guardtur = client.get("/dashboard/pegawai-enterprise/guardtur")
        assert guardtur.status_code == 200
        guardtur_html = guardtur.get_data(as_text=True)
        assert 'data-fab-variant="lite"' in guardtur_html
        assert 'bottom-nav-item--guardtur is-active' in guardtur_html
        assert 'data-nav-active-index="3"' in guardtur_html


def test_employee_v2_phase3_to_phase6_pages_are_capability_gated(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    routes = [
        "/dashboard/pegawai-enterprise/emergency",
        "/dashboard/pegawai-enterprise/attendance",
        "/dashboard/pegawai-enterprise/selfie",
        "/dashboard/pegawai-enterprise/patrol",
        "/dashboard/pegawai-enterprise/patrol/gate",
        "/dashboard/pegawai-enterprise/patrol/incident",
        "/dashboard/pegawai-enterprise/patrol/evidence",
        "/dashboard/pegawai-enterprise/guardtur",
        "/dashboard/pegawai-enterprise/guardtur/map",
        "/dashboard/pegawai-enterprise/guardtur/scanner",
        "/dashboard/pegawai-enterprise/guardtur/report",
        "/dashboard/pegawai-enterprise/guardtur/setup",
    ]

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        for route in routes:
            response = client.get(route)
            assert response.status_code == 302
            assert response.headers["Location"].endswith("/dashboard/pegawai")

    _enable_employee_dashboard_v2_security_addons()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        expected_titles = {
            "/dashboard/pegawai-enterprise/emergency": "Emergency Command Center",
            "/dashboard/pegawai-enterprise/attendance": "Masuk / Pulang",
            "/dashboard/pegawai-enterprise/selfie": "Selfie Validation",
            "/dashboard/pegawai-enterprise/patrol": "Handover & Laporan Dinas",
            "/dashboard/pegawai-enterprise/patrol/gate": "Gate Log & Visitor",
            "/dashboard/pegawai-enterprise/patrol/incident": "Insiden dan Penanganan",
            "/dashboard/pegawai-enterprise/patrol/evidence": "Documentation Center",
            "/dashboard/pegawai-enterprise/guardtur": "Mission Control",
            "/dashboard/pegawai-enterprise/guardtur/map": "Live Patrol Map",
            "/dashboard/pegawai-enterprise/guardtur/scanner": "Checkpoint Scanner",
            "/dashboard/pegawai-enterprise/guardtur/report": "Patrol Report & Resume",
            "/dashboard/pegawai-enterprise/guardtur/setup": "Guard Tour Setup",
        }
        for route, marker in expected_titles.items():
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'data-v2-page="' in html
            assert marker in html
            if route == "/dashboard/pegawai-enterprise/patrol":
                assert 'data-v2-page="patrol"' in html
                assert "Handover &amp; Laporan Dinas" in html
                assert 'data-v2-page="guardtur"' not in html
                assert 'data-v2-page="guardtur_map"' not in html
                assert 'data-v2-page="guardtur_scanner"' not in html
            if route == "/dashboard/pegawai-enterprise/attendance":
                assert "employee-v2-body--attendance" in html
                assert 'data-v2-page="attendance_check"' in html
                assert "Attendance Flow" not in html
                assert "Implementasi bertahap" not in html
            if route == "/dashboard/pegawai-enterprise/guardtur":
                assert 'data-v2-page="guardtur"' in html
                assert "Guard Tur" in html
                assert "employee-v2-body--patrol" in html
                assert "patrol-ops-strip" in html
                assert 'href="/dashboard/pegawai-enterprise/guardtur/scanner"' in html
            if route.startswith("/dashboard/pegawai-enterprise/guardtur/"):
                assert "employee-v2-body--guardtur" in html
                assert "guard-tour-menu-grid" in html
                assert '<a class="bottom-guardtur is-active" href="/dashboard/pegawai-enterprise/guardtur">' in html
                assert "phase10-bottom-nav-mobile-20260510" in html
                assert "gmi_logo.gif" in html
                assert "data-v2-client" in html
            if route == "/dashboard/pegawai-enterprise/guardtur/map":
                assert 'aria-label="Pilih route guard tour pada live map"' in html
                assert "Connected Workflow" in html
                assert "Map -&gt; Scanner -&gt; Report -&gt; Setup" in html or "Map -> Scanner -> Report -> Setup" in html
                assert "Checkpoint Corridor" in html
                assert "data-v2-map-checkpoints" in html
                assert "data-v2-load-patrol" in html
                assert "data-v2-route-link" in html


def test_employee_v2_guardtur_route_selector_is_route_input_toggle(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL,
    ])
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.executemany(
            """
            INSERT INTO patrol_routes (
                id, client_id, site_id, name, scan_mode, require_gps,
                require_selfie, is_active, created_at, updated_at
            ) VALUES (?, 1, 1, ?, ?, ?, ?, 1, '2026-05-16 08:00:00', '2026-05-16 08:00:00')
            """,
            [
                (301, "Route Barat", "qr", 1, 0),
                (302, "Route Lobby", "nfc", 0, 1),
            ],
        )
        conn.executemany(
            """
            INSERT INTO patrol_checkpoints (
                route_id, site_id, sequence_no, sequence_order, name,
                qr_code, nfc_tag, radius_meters, is_active, created_at, updated_at
            ) VALUES (?, 1, ?, ?, ?, ?, ?, 35, 1, '2026-05-16 08:00:00', '2026-05-16 08:00:00')
            """,
            [
                (301, 1, 1, "Barat Gate", "QR-BAR-1", "NFC-BAR-1"),
                (302, 1, 1, "Lobby Lift", "QR-LOB-1", "NFC-LOB-1"),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200

        parent_page = client.get("/dashboard/pegawai-enterprise/guardtur")
        assert parent_page.status_code == 200
        parent_html = parent_page.get_data(as_text=True)
        parent_selector = parent_html.split('aria-label="Pilih route guard tour"', 1)[1].split("</div>", 1)[0]
        assert "<summary>" in parent_selector
        assert 'data-v2-patrol-route-label' in parent_selector
        assert 'data-v2-patrol-route-choice' in parent_selector
        assert 'data-route-id="301"' in parent_selector
        assert 'data-route-id="302"' in parent_selector
        assert '<button class="patrol-route-chip' not in parent_selector

        map_page = client.get("/dashboard/pegawai-enterprise/guardtur/map?route_id=302")
        assert map_page.status_code == 200
        map_html = map_page.get_data(as_text=True)
        map_selector = map_html.split('aria-label="Pilih route guard tour pada live map"', 1)[1].split("</div>", 1)[0]
        assert "<summary>" in map_selector
        assert 'data-v2-patrol-route-label' in map_selector
        assert 'data-v2-patrol-route-choice' in map_selector
        assert 'data-route-id="301"' in map_selector
        assert 'data-route-id="302"' in map_selector
        assert "Route Lobby" in map_html
        assert "Lobby Lift" in map_html
        assert "guard-map-action-card" not in map_html
        assert "guard-map-setup-strip" not in map_html
        assert "Setup approval" not in map_html
        assert "data-v2-map-stage" in map_html
        assert "data-v2-map-checkpoints" in map_html
        assert '<button class="patrol-route-chip' not in map_selector

        scanner_page = client.get("/dashboard/pegawai-enterprise/guardtur/scanner?route_id=302")
        assert scanner_page.status_code == 200
        scanner_html = scanner_page.get_data(as_text=True)
        scanner_selector = scanner_html.split('aria-label="Pilih route guard tour untuk scan"', 1)[1].split("</div>", 1)[0]
        assert "<summary>" in scanner_selector
        assert 'data-v2-patrol-route-label' in scanner_selector
        assert 'data-v2-patrol-route-choice' in scanner_selector
        assert 'data-route-id="301"' in scanner_selector
        assert 'data-route-id="302"' in scanner_selector
        assert "Route Lobby" in scanner_html
        assert '<button class="patrol-route-chip' not in scanner_selector

        status_response = client.get("/api/patrol/status?route_id=302")
        assert status_response.status_code == 200
        status_json = status_response.get_json()
        assert status_json["data"]["route"]["name"] == "Route Lobby"
        assert status_json["data"]["checkpoints"][0]["name"] == "Lobby Lift"

        report_page = client.get("/dashboard/pegawai-enterprise/guardtur/report")
        assert report_page.status_code == 200
        report_html = report_page.get_data(as_text=True)
        assert "Route Existed" in report_html
        assert "Route Barat" in report_html
        assert "Route Lobby" in report_html
        assert "guard-route-existing-table" in report_html
        assert "data-v2-patrol-checkpoints" not in report_html
        assert "#1 Gudang" not in report_html

    css = Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.css"
    css_text = css.read_text(encoding="utf-8")
    assert ".guard-route-existing-table td:nth-child(1)" in css_text
    assert ".guard-route-existing-table td:nth-child(2)" in css_text
    assert ".guard-route-existing-table td:nth-child(3)" in css_text
    assert "width: 35%" in css_text
    assert "width: 30%" in css_text
    assert ".employee-v2-main[data-v2-page=\"guardtur_map\"] .guard-map-action-grid" not in css_text
    assert ".employee-v2-main[data-v2-page=\"guardtur_map\"] .guard-map-checkpoint-list" in css_text
    assert "[data-v2-page=\"guardtur_map\"], [data-v2-page=\"guardtur_scanner\"]" in css_text

    js = Path(presensi.__file__).resolve().parent / "static" / "js" / "employee_v2_pages.js"
    js_text = js.read_text(encoding="utf-8")
    assert "function selectedPatrolRoute(patrol)" in js_text
    assert "function selectPatrolRoute(choice)" in js_text
    assert "function renderPatrolMap(patrol)" in js_text
    assert "route_id=${encodeURIComponent(routeId)}" in js_text
    assert "[data-v2-patrol-route-label]" in js_text


def test_employee_guard_tour_setup_request_ignores_double_submit(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([presensi.ADDON_PATROL, presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    payload = {
        "setup_action": "route",
        "route_name": "Route Double Submit",
        "checkpoint_name": "Gerbang Timur",
        "scan_mode": "qr",
        "require_selfie": 1,
        "require_gps": 0,
        "strict_mode": 1,
        "min_scan_interval_seconds": "60",
        "radius_meters": "35",
    }

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
        headers = {"X-CSRF-Token": "csrf-test-token"}
        first = client.post("/api/employee/guard_tour/setup/request", json=payload, headers=headers)
        assert first.status_code == 200
        assert first.get_json()["ok"] is True

        second = client.post(
            "/api/employee/guard_tour/setup/request",
            json={**payload, "strict_mode": 0},
            headers=headers,
        )
        assert second.status_code == 200
        second_json = second.get_json()
        assert second_json["ok"] is True
        assert second_json["duplicate"] is True

    conn = sqlite3.connect(employee_v2_db)
    try:
        rows = conn.execute(
            """
            SELECT payload_json
            FROM guard_tour_setup_requests
            WHERE employee_email = ?
              AND status = 'pending'
            """,
            ("guard@acme.test",),
        ).fetchall()
        legacy_count = conn.execute(
            "SELECT COUNT(1) FROM leave_requests WHERE leave_type = 'guard_tour_setup'"
        ).fetchone()[0]
    finally:
        conn.close()

    assert legacy_count == 0
    assert len(rows) == 1
    assert '"strict_mode":1' in rows[0][0]


def test_employee_guard_tour_report_can_clear_rejected_setup(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([presensi.ADDON_PATROL, presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    rejected_id = presensi._create_leave_request(
        employee_email="guard@acme.test",
        employee_id=10,
        employee_user_id=10,
        assignment_id=1,
        client_id=1,
        site_id=1,
        leave_type="guard_tour_setup",
        date_from="2026-05-18",
        date_to="2026-05-18",
        reason='[Guard Tour Setup] {"kind":"guard_tour_setup","setup_action":"route","route_name":"Route Reject","checkpoint_name":"CP Reject"}',
        attachment=None,
        attachment_path=None,
    )
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute("UPDATE leave_requests SET status = 'rejected' WHERE id = ?", (rejected_id,))
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        report_page = client.get("/dashboard/pegawai-enterprise/guardtur/report")
        assert report_page.status_code == 200
        report_html = report_page.get_data(as_text=True)
        assert "Clear Rejected" in report_html
        assert 'data-page-size="5"' in report_html

        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
        response = client.post(
            f"/api/employee/guard_tour/setup/request/{rejected_id}/clear-rejected",
            headers={"X-CSRF-Token": "csrf-test-token"},
            json={},
        )
        assert response.status_code == 200
        assert response.get_json()["ok"] is True

    conn = sqlite3.connect(employee_v2_db)
    try:
        status = conn.execute("SELECT status FROM leave_requests WHERE id = ?", (rejected_id,)).fetchone()[0]
    finally:
        conn.close()
    assert status == "cancelled"


def test_employee_v2_attendance_phase4_subpages_render(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    routes = {
        "/dashboard/pegawai-enterprise/attendance/check": "Masuk / Pulang",
        "/dashboard/pegawai-enterprise/attendance/selfie-data-record": "Attendance Selfie Log",
        "/dashboard/pegawai-enterprise/attendance/selfie": "Live selfie capture",
        "/dashboard/pegawai-enterprise/attendance/permission": "Riwayat Perizinan",
        "/dashboard/pegawai-enterprise/attendance/report": "Attendance Log",
    }

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        attendance_page = client.get("/dashboard/pegawai-enterprise/attendance")
        assert attendance_page.status_code == 200
        attendance_html = attendance_page.get_data(as_text=True)
        attendance_menu_html = attendance_html.split('aria-label="Menu Attendance"', 1)[1].split("</section>", 1)[0]
        assert attendance_menu_html.index('aria-label="Masuk / Pulang"') < attendance_menu_html.index('aria-label="Selfie Validation"')
        assert attendance_menu_html.index('aria-label="Selfie Validation"') < attendance_menu_html.index('aria-label="Izin"')
        assert attendance_menu_html.index('aria-label="Report"') < attendance_menu_html.index('aria-label="Data record selfie"')
        assert 'href="/dashboard/pegawai-enterprise/attendance"' in attendance_menu_html
        assert 'href="/dashboard/pegawai-enterprise/attendance/selfie"' in attendance_menu_html
        assert "Pegawai</span>" not in attendance_html
        assert "Duty Status" not in attendance_html
        assert "MASUK" in attendance_html
        assert "PULANG" in attendance_html
        assert "attendance-duty-indicator" in attendance_html
        assert "attendance-method-badge" in attendance_html
        assert "Upload selfie attendance" not in attendance_html
        assert 'type="file" name="selfie"' not in attendance_html
        assert "data-v2-scan-qr" in attendance_html

        for route, marker in routes.items():
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert marker in html
            assert 'bottom-nav-item--attendance is-active' in html
            if route == "/dashboard/pegawai-enterprise/attendance/selfie":
                assert 'data-v2-cancel-selfie' in html
                assert "Batal" in html


def test_employee_v2_attendance_method_uses_owner_override(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_SINGLE_BRANCH,
        tenant_name="Owner Override Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                scope_type, client_id, site_id, effective_from,
                allow_gps, require_selfie, allow_qr, strict_proof_required,
                created_at, updated_at
            ) VALUES (
                'SITE', 1, 1, '2026-01-01',
                0, 0, 1, 1,
                '2026-01-01 00:00:00', '2026-01-01 00:00:00'
            )
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        blocked = client.get("/api/attendance/proof?action=checkin&method=gps")
        assert blocked.status_code == 400
        assert blocked.get_json()["message"] == "Metode GPS tidak diizinkan Attendance Policy."

    presensi._set_app_setting("attendance_method_policy", {"method": "gps"})
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        payload = client.get("/api/employee/dashboard-v2").get_json()["data"]
        method_config = payload["attendance"]["method_config"]
        assert method_config["effective_method"] == "gps"
        assert method_config["source"] == "credential_owner"
        assert method_config["policy_method"] == "qr"

        allowed = client.get("/api/attendance/proof?action=checkin&method=gps")
        assert allowed.status_code == 200, allowed.get_json()
        assert allowed.get_json()["ok"] is True


def test_employee_v2_attendance_route_group_keeps_liquid_on_attendance(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    attendance_group_routes = [
        "/dashboard/pegawai-enterprise/attendance/check",
        "/dashboard/pegawai-enterprise/attendance/selfie-data-record",
        "/dashboard/pegawai-enterprise/attendance/permission",
        "/dashboard/pegawai-enterprise/attendance/report",
        "/dashboard/pegawai-enterprise/selfie",
    ]

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        for route in attendance_group_routes:
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert "employee-v2-body--attendance" in html
            assert 'bottom-nav-item--attendance is-active' in html
            assert 'aria-current="page"' in html


def test_employee_v2_bottom_nav_uses_parent_group_for_child_pages(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL_OPS,
        presensi.ADDON_PATROL,
    ])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    routes = {
        "/dashboard/pegawai-enterprise/emergency": "patrol",
        "/dashboard/pegawai-enterprise/patrol": "patrol",
        "/dashboard/pegawai-enterprise/patrol/gate": "patrol",
        "/dashboard/pegawai-enterprise/patrol/incident": "patrol",
        "/dashboard/pegawai-enterprise/patrol/evidence": "patrol",
        "/dashboard/pegawai-enterprise/guardtur": "guardtur",
        "/dashboard/pegawai-enterprise/guardtur/map": "guardtur",
        "/dashboard/pegawai-enterprise/guardtur/scanner": "guardtur",
        "/dashboard/pegawai-enterprise/guardtur/report": "guardtur",
        "/dashboard/pegawai-enterprise/guardtur/setup": "guardtur",
        "/dashboard/pegawai-enterprise/personal": "report",
        "/dashboard/pegawai-enterprise/personal/documents": "report",
        "/dashboard/pegawai-enterprise/personal/hr": "report",
        "/dashboard/pegawai-enterprise/personal/payroll": "report",
        "/dashboard/pegawai-enterprise/personal/settings": "report",
    }

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        for route, parent_key in routes.items():
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert f"bottom-nav-item--{parent_key} is-active" in html


def test_employee_v2_sos_reuses_patrol_ops_emergency_endpoint(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([presensi.ADDON_PATROL_OPS, presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    presensi._set_client_package(1, presensi.CLIENT_PACKAGE_ENTERPRISE)
    presensi._set_client_addons(1, [presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        login = _login_employee(client)
        assert login.status_code == 200
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"

        response = client.post(
            "/api/patrol_ops/create",
            data={
                "csrf_token": "csrf-test-token",
                "category": "incident",
                "event_type": "emergency",
                "severity": "critical",
                "is_emergency": "1",
                "note": "Emergency signal from Security Guard System V2",
                "gps_unavailable_reason": "gps_unavailable",
                "client_request_id": "sos-v2-test-1",
            },
        )

    assert response.status_code == 200
    payload = response.get_json()
    assert payload["ok"] is True

    conn = sqlite3.connect(employee_v2_db)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            """
            SELECT category, event_type, severity, is_emergency, gps_unavailable_reason
            FROM patrol_operational_events
            WHERE client_request_id = ?
            """,
            ("sos-v2-test-1",),
        ).fetchone()
    finally:
        conn.close()

    assert row is not None
    assert row["category"] == "incident"
    assert row["event_type"] == "emergency"
    assert row["severity"] == "critical"
    assert row["is_emergency"] == 1
    assert row["gps_unavailable_reason"] == "gps_unavailable"


def test_employee_v2_phase7_ai_pages_redirect_to_hrd_archive(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        blocked = client.get("/dashboard/pegawai-enterprise/ai")
        assert blocked.status_code == 302
        assert blocked.headers["Location"].endswith("/dashboard/pegawai-enterprise/personal")
        blocked_investigation = client.get("/dashboard/pegawai-enterprise/ai/investigation")
        assert blocked_investigation.status_code == 302
        assert blocked_investigation.headers["Location"].endswith("/dashboard/pegawai-enterprise/personal")

    presensi._set_global_addons([presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE, presensi.ADDON_AI])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        page = client.get("/dashboard/pegawai-enterprise/ai")
        assert page.status_code == 302
        assert page.headers["Location"].endswith("/dashboard/pegawai-enterprise/personal")

        investigation = client.get("/dashboard/pegawai-enterprise/ai/investigation")
        assert investigation.status_code == 302
        assert investigation.headers["Location"].endswith("/dashboard/pegawai-enterprise/personal")


def test_employee_v2_phase8_personal_center_and_payload(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        page = client.get("/dashboard/pegawai-enterprise/personal")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert 'data-v2-page="personal"' in html
        assert "Profile Archive" in html
        assert "Employee Snapshot" in html
        assert "Status data profil" in html
        assert 'data-v2-panel-key="personal_documents"' in html

        documents_page = client.get("/dashboard/pegawai-enterprise/personal/documents")
        assert documents_page.status_code == 200
        documents_html = documents_page.get_data(as_text=True)
        assert 'data-v2-page="personal_documents"' in documents_html
        assert "Document Vault" in documents_html
        assert "Status Data" in documents_html
        assert "Storage Usage" in documents_html
        assert "Verifikasi biometrik" in documents_html
        assert "Belum tersedia" in documents_html

        hr_page = client.get("/dashboard/pegawai-enterprise/personal/hr")
        assert hr_page.status_code == 200
        hr_html = hr_page.get_data(as_text=True)
        assert 'data-v2-page="personal_hr"' in hr_html
        assert "HR Service" in hr_html
        assert "Administrative Request" in hr_html
        assert "Permission History" in hr_html
        assert "Communication Center" in hr_html
        assert hr_html.count("data-date-picker>") == 2
        assert hr_html.count('placeholder="DD-MM-YYYY"') == 2
        assert hr_html.count("data-date-picker-native") == 2
        payroll_page = client.get("/dashboard/pegawai-enterprise/personal/payroll")
        assert payroll_page.status_code == 200
        payroll_html = payroll_page.get_data(as_text=True)
        assert 'data-v2-page="personal_payroll"' in payroll_html
        assert "Payroll &amp; Employment" in payroll_html
        assert "Attendance Report" in payroll_html
        assert "Payroll & Salary" in payroll_html
        assert "Asset & Logistic" in payroll_html

        settings_page = client.get("/dashboard/pegawai-enterprise/personal/settings")
        assert settings_page.status_code == 200
        settings_html = settings_page.get_data(as_text=True)
        assert 'data-v2-page="personal_settings"' in settings_html
        assert "System Settings" in settings_html
        assert "Security & Account" in settings_html
        assert "Device & Patrol Health" in settings_html
        assert 'bottom-nav-item--report is-active' in settings_html

        payload = client.get("/api/employee/dashboard-v2/personal")
        assert payload.status_code == 200
        data = payload.get_json()["data"]
        assert data["profile"]["name"] == "Guard Acme"
        assert data["employee"]["nik"] == "G-0010"
        assert "attendance_report" in data
        assert "archive" in data


def test_employee_v2_personal_schedule_uses_canonical_roster_not_legacy_schedule(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="Canonical Roster Schedule Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute(
            """
            INSERT INTO employee_schedules (
                employee_id, client_id, site_id, shift_name, schedule_date,
                start_time, end_time, status, created_by, created_at
            ) VALUES (?, 1, 1, 'Legacy schedule must not render', ?, '01:00', '02:00',
                      'scheduled', 10, '2026-01-01 00:00:00')
            """,
            (10, presensi._today_key()),
        )
        conn.commit()
    finally:
        conn.close()

    user = presensi._user_row_to_user(presensi._get_user_by_id(10), "light")
    rows = presensi._employee_dashboard_v2_schedule_rows(user, employee_id=10)

    assert len(rows) == 1
    assert rows[0]["shift_name"] == "Employee V2 Test Shift"
    assert rows[0]["roster_source"] == "employee_v2_test_fixture"


def test_employee_v2_phase9_field_polish_accessibility_and_offline_states(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    routes = [
        "/dashboard/pegawai-enterprise/emergency",
        "/dashboard/pegawai-enterprise/attendance",
        "/dashboard/pegawai-enterprise/selfie",
        "/dashboard/pegawai-enterprise/patrol",
        "/dashboard/pegawai-enterprise/patrol/gate",
        "/dashboard/pegawai-enterprise/patrol/incident",
        "/dashboard/pegawai-enterprise/patrol/evidence",
        "/dashboard/pegawai-enterprise/guardtur",
        "/dashboard/pegawai-enterprise/guardtur/map",
        "/dashboard/pegawai-enterprise/guardtur/scanner",
        "/dashboard/pegawai-enterprise/guardtur/report",
        "/dashboard/pegawai-enterprise/guardtur/setup",
        "/dashboard/pegawai-enterprise/personal",
        "/dashboard/pegawai-enterprise/personal/documents",
        "/dashboard/pegawai-enterprise/personal/hr",
        "/dashboard/pegawai-enterprise/personal/payroll",
        "/dashboard/pegawai-enterprise/personal/settings",
    ]

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200

        home = client.get("/dashboard/pegawai-enterprise")
        assert home.status_code == 200
        home_html = home.get_data(as_text=True)
        assert 'class="skip-link"' in home_html
        assert "data-v2-network-banner" in home_html
        assert 'aria-label="Buka Dashboard Employee V1"' in home_html
        assert 'href="/dashboard/pegawai"' in home_html
        assert "Kembali ke dashboard legacy" not in home_html
        assert "data-v2-panic-sheet" not in home_html
        assert "data-v2-panic-open" not in home_html
        assert 'class="sos-band"' not in home_html
        assert 'class="front-emergency-entry"' not in home_html
        assert 'class="front-panic-button"' in home_html
        assert 'employee-v2-home' in home_html
        assert 'data-v2-job-title' in home_html
        assert "SECUREX" not in home_html
        assert "gmi_logo.gif" in home_html
        assert "Acme Security" in home_html
        assert "Gate Barat" in home_html
        assert "Fasilitas Security" not in home_html
        assert "data-v2-client" in home_html
        assert "data-v2-avatar-trigger" in home_html
        assert "data-v2-avatar-input" in home_html
        assert 'accept="image/*"' in home_html
        assert 'class="duty-stack"' not in home_html
        assert "Patrol-first dashboard" not in home_html
        assert "Ringkasan Operasional" not in home_html
        assert 'kpi-symbol--attendance' in home_html
        assert 'kpi-symbol--leave_status' in home_html
        assert 'kpi-small-icon--shift' in home_html
        assert 'class="kpi-small-row"' in home_html
        assert 'id="employee-v2-facilities-20"' in home_html
        assert 'data-facility-set="20"' in home_html
        assert "data-v2-facility-roll" in home_html
        assert "data-v2-facility-toggle" in home_html
        assert "facility-dot-menu is-collapsed" in home_html
        assert "facility-launcher facility-roll-button" in home_html
        assert "facility-tile facility-item" in home_html
        assert "--facility-index:" in home_html
        assert 'aria-controls="employee-v2-facilities-20"' in home_html
        assert 'aria-expanded="false"' in home_html
        assert 'class="facility-icon facility-icon--page_9"' in home_html
        assert 'class="facility-icon facility-icon--emergency_command"' in home_html
        assert 'class="facility-icon facility-icon--patrol_gate"' in home_html
        assert 'class="facility-icon facility-icon--patrol_handover"' in home_html
        assert 'class="facility-icon facility-icon--patrol_incident"' in home_html
        assert 'class="facility-icon facility-icon--patrol_evidence"' in home_html
        assert 'class="facility-icon facility-icon--guard_mission"' in home_html
        assert 'class="facility-icon facility-icon--guard_map"' in home_html
        assert 'class="facility-icon facility-icon--guard_scanner"' in home_html
        assert 'class="facility-icon facility-icon--guard_report"' in home_html
        assert 'class="facility-icon facility-icon--guard_setup"' in home_html
        assert 'class="facility-icon facility-icon--personal_profile"' in home_html
        assert 'class="facility-icon facility-icon--personal_documents"' in home_html
        assert 'class="facility-icon facility-icon--personal_hr"' in home_html
        assert 'class="facility-icon facility-icon--personal_payroll"' in home_html
        assert 'class="facility-icon facility-icon--personal_settings"' in home_html
        assert '<span class="facility-icon facility-icon--emergency_command" aria-hidden="true"></span>' in home_html
        assert 'header-icon--language' in home_html
        assert 'header-icon--refresh' in home_html
        assert 'header-icon--logout' in home_html
        assert 'nav-icon--patrol' in home_html
        assert '<span>PT</span>' not in home_html
        assert '<span>AB</span>' not in home_html
        assert 'href="/dashboard/pegawai-enterprise/guardtur"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/guardtur/map"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/guardtur/scanner"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/guardtur/report"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/guardtur/setup"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/ai"' not in home_html
        assert 'href="/dashboard/pegawai-enterprise/ai/investigation"' not in home_html
        assert 'href="/dashboard/pegawai-enterprise/personal/documents"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/personal/hr"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/personal/payroll"' in home_html
        assert 'href="/dashboard/pegawai-enterprise/personal/settings"' in home_html
        assert 'bottom-sos' not in home_html
        assert 'action="/logout"' in home_html
        assert 'name="csrf_token"' in home_html
        assert 'class="icon-button logout-button"' in home_html
        assert "phase10-bottom-nav-mobile-20260510" in home_html
        assert 'data-v2-profile-photo' in home_html
        assert '<span>G</span>' in home_html
        assert home_html.index('data-v2-job-title') < home_html.index('data-v2-duty-status')

        for route in routes:
            page = client.get(route)
            assert page.status_code == 200
            html = page.get_data(as_text=True)
            assert 'href="#v2-page-main"' in html
            assert 'id="v2-page-main"' in html
            assert 'class="employee-v2-topbar employee-v2-page-topbar"' in html
            assert '<a class="preview-badge" href="/dashboard/pegawai-enterprise">Home</a>' not in html
            assert 'class="topbar-photo"' in html
            assert 'header-icon--language' in html
            assert 'aria-label="Bahasa"' in html
            assert "data-v2-network-banner" in html
            assert 'aria-label="Buka Dashboard Employee V1"' in html
            assert 'href="/dashboard/pegawai"' in html
            assert "Kembali ke dashboard legacy" not in html
            assert 'aria-label="' in html
            assert 'action="/logout"' in html
            assert 'name="csrf_token"' in html
            assert "phase10-bottom-nav-mobile-20260510" in html
            if route == "/dashboard/pegawai-enterprise/emergency":
                assert "data-v2-panic-sheet" in html
                assert "data-v2-panic-open" in html
            if route == "/dashboard/pegawai-enterprise/patrol":
                assert 'data-v2-page="patrol"' in html
                assert "Handover & Laporan Dinas" in html
                assert 'data-v2-page="guardtur"' not in html
                assert 'data-v2-page="guardtur_scanner"' not in html
            if route in {
                "/dashboard/pegawai-enterprise/emergency",
                "/dashboard/pegawai-enterprise/patrol",
                "/dashboard/pegawai-enterprise/patrol/gate",
                "/dashboard/pegawai-enterprise/patrol/incident",
                "/dashboard/pegawai-enterprise/patrol/evidence",
            }:
                assert 'bottom-nav-item--patrol is-active' in html
                assert ("Gate Log &amp; Visitor" in html) or ("Gate Log & Visitor" in html)
                assert "Evidence" in html
            if route.startswith("/dashboard/pegawai-enterprise/guardtur"):
                assert 'bottom-nav-item--guardtur is-active' in html
                assert "--nav-active-index: 3" in html
                assert 'data-nav-active-index="3"' in html
                assert "Mission Control" in html
                assert "Checkpoint Scan" in html
                assert '<a class="bottom-home" href="/dashboard/pegawai-enterprise">' in html
                assert '<a class="bottom-guardtur is-active" href="/dashboard/pegawai-enterprise/guardtur">' in html
                assert 'bottom-sos' not in html
                assert 'href="/dashboard/pegawai-enterprise/attendance#history"' not in html
                assert 'nav-icon--report' in html
                if route.endswith("/setup"):
                    assert "qrcode@1.5.3" in html
                else:
                    assert "qrcode@1.5.3" not in html
            if route.startswith("/dashboard/pegawai-enterprise/personal"):
                assert 'bottom-nav-item--report is-active' in html
                assert "Profile Archive" in html
                assert "Document Vault" in html
                assert "HR Service" in html
                assert ("Payroll &amp; Employment" in html) or ("Payroll & Employment" in html)
                assert "System Settings" in html

    css = Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.css"
    css_text = css.read_text(encoding="utf-8")
    js_home = Path(presensi.__file__).resolve().parent / "static" / "js" / "employee_v2.js"
    js_home_text = js_home.read_text(encoding="utf-8")
    assert "document.querySelector(\"[data-v2-refresh]\")?.addEventListener(\"click\", refreshDashboard)" in js_home_text
    assert "render(dashboardData);\n  refreshDashboard();" not in js_home_text
    assert "env(safe-area-inset-bottom" in css_text
    assert "[hidden]" in css_text
    assert "display: none !important" in css_text
    assert ":focus-visible" in css_text
    assert "prefers-reduced-motion" in css_text
    assert ".skip-link" in css_text
    assert ".network-banner" in css_text
    assert ".kpi-big-grid" in css_text
    assert ".employee-v2-home" in css_text
    assert "border-radius: 20px" in css_text
    assert "min-height: clamp(50px, 14vw, 56px)" in css_text
    assert "clip-path: inset(50%)" in css_text
    assert ".employee-v2-home .employee-v2-topbar" in css_text
    assert "isolation: isolate" in css_text
    assert "min-height: 69px !important" in css_text
    assert "overflow: hidden" in css_text
    assert "border-radius: 0 0 24px 24px" in css_text
    assert "transform: rotate(-7deg)" in css_text
    assert ".employee-v2-home .app-shield img" in css_text
    assert "background: linear-gradient(135deg, #ffffff, #eef2f7 58%, #d9e0ea)" in css_text
    assert ".header-icon--language" in css_text
    assert ".nav-icon--home" in css_text
    assert 'body.employee-v2-home .kpi-big-card[data-kpi-key="attendance"]' in css_text
    assert 'body.employee-v2-home .kpi-big-card[data-kpi-key="leave_status"]' in css_text
    assert "body.employee-v2-home .kpi-big-card::before" in css_text
    assert "display: block" in css_text
    assert "0 18px 0 #f6d891" in css_text
    assert "0 36px 0 #8f6419" in css_text
    assert ".employee-v2-home .kpi-small-icon--checkpoint" in css_text
    assert "--tabler-shield-check-filled" in css_text
    assert "--heroicons-shield-check-solid" not in css_text
    assert "--lucide-shield-check: var(--tabler-shield-check-filled)" in css_text
    assert "--lucide-shield-alert: var(--tabler-shield-check-filled)" in css_text
    assert "--lucide-shield-check" in css_text
    assert "--lucide-fingerprint" in css_text
    assert "--lucide-siren" in css_text
    assert "--lucide-clipboard-list" in css_text
    assert "--lucide-camera" in css_text
    assert "--lucide-map-pin" in css_text
    assert "--lucide-languages" in css_text
    assert "stroke-width='2.25'" in css_text
    assert "--facility-icon: var(--lucide-shield-check)" in css_text
    assert "--small-icon: var(--lucide-alert-triangle)" in css_text
    assert "--kpi-icon: var(--lucide-clock)" in css_text
    assert "width: 21px" in css_text
    assert "-webkit-mask: var(--kpi-icon)" in css_text
    assert "-webkit-mask: var(--small-icon)" in css_text
    assert "-webkit-mask: var(--facility-icon)" in css_text
    assert "aspect-ratio: 1 / 1" in css_text
    assert "grid-template-columns: repeat(5, minmax(0, 1fr))" in css_text
    assert ".employee-v2-home .facility-section.is-collapsed::after" in css_text
    assert ".employee-v2-home .facility-section.is-expanded .facility-grid" in css_text
    assert ".employee-v2-home .facility-dot-menu.open .facility-grid" in css_text
    assert ".employee-v2-home .facility-roll-button" in css_text
    assert "background: #ead7b8" in css_text
    assert "border-color: rgba(143, 100, 25, .22)" in css_text
    assert "width: 20px" in css_text
    home_css_text = Path("static/css/employee_v2.home.css").read_text(encoding="utf-8")
    assert "body.employee-v2-home .dashboard-home .facility-grid .facility-tile > .facility-icon" in home_css_text
    assert "background: #ead7b8 !important" in css_text
    assert "background: #f4f6f8 !important" in home_css_text
    assert "border-color: rgba(132, 143, 156, .24) !important" in home_css_text
    assert "width: 30px !important" in home_css_text
    assert "aspect-ratio: 1 / 1 !important" in home_css_text
    assert "employeev2:after-init" in js_home_text
    assert 'event.detail?.pageKey !== "home"' in js_home_text
    assert "width: 20px !important" in css_text
    assert "width: 20px !important" in home_css_text
    assert "css/employee_v2.css" in home_html
    assert "css/employee_v2.home.css" in home_html
    assert "home-facility-control-r2-20260916" in home_html
    assert "transition-delay: calc(var(--facility-index, 0) * 35ms)" in css_text
    assert "transition-delay: calc(var(--facility-reverse-index, 0) * 15ms)" in css_text
    assert "applyFacilityState" in Path("static/js/employee_v2.js").read_text(encoding="utf-8")
    assert 'section.dataset.facilityExpanded !== "true"' in Path("static/js/employee_v2.js").read_text(encoding="utf-8")
    assert "--lucide-chevron-down" in css_text
    assert "padding: 3px 9px" in css_text
    assert "--kpi-accent" in css_text
    assert ".employee-v2-home .kpi-small-grid article::before" in css_text
    assert ".employee-v2-home .kpi-small-grid article::after" in css_text
    assert "border-radius: 13px" in css_text
    assert "radial-gradient(circle at 96% 90%, rgba(49, 133, 168, .11), transparent 34%)" in css_text
    assert "background-size: 12px 12px" in css_text
    assert "radial-gradient(circle at 70% 72%, #000 0 56%, transparent 78%)" in css_text
    assert "grid-template-columns: 30px minmax(0, 1fr)" in css_text
    assert "align-items: start" in css_text
    assert "align-self: start" in css_text
    assert "justify-self: start" in css_text
    assert "width: 30px" in css_text
    assert "width: 17px" in css_text
    assert ".employee-v2-home .kpi-small-grid article[data-kpi-key=\"checkpoint\"]" in css_text
    assert ".employee-v2-home .kpi-small-grid article:hover" in css_text
    assert "grid-template-columns: 44px minmax(0, 1fr)" in css_text
    assert "padding: 5px 10px" in css_text
    assert "align-self: center" in css_text
    assert "margin-bottom: 0" in css_text
    assert "grid-column: 1 / -1" in css_text
    assert "display: contents" in css_text
    assert "text-align: left" in css_text
    assert "line-height: 1.18" in css_text
    assert ".employee-v2-home .kpi-big-grid .kpi-big-card > div > small" in css_text
    assert ".employee-v2-home .kpi-big-card strong" in css_text
    home_css_text = Path("static/css/employee_v2.home.css").read_text(encoding="utf-8")
    assert "border-radius: calc(var(--radius-medium) + 15px)" in home_css_text
    assert "justify-self: end" in css_text
    assert "text-align: right" in css_text
    assert 'data-profile-label="Nama lengkap"' in home_html
    assert ".employee-v2-home .profile-copy p" in css_text
    assert ".employee-v2-home .profile-avatar img" in css_text
    assert ".employee-v2-home .profile-avatar.has-photo:not(.is-photo-broken) span" in css_text
    assert ".employee-v2-home .profile-avatar.is-photo-broken img" in css_text
    assert ".employee-v2-home .profile-copy .duty-pill" in css_text
    assert "grid-template-columns: minmax(0, 1fr) auto" in css_text
    assert "width: 58px" in css_text
    assert "height: 58px" in css_text
    assert "object-position: center" in css_text
    assert ".employee-v2-home .kpi-small-grid span" in css_text
    assert ".employee-v2-home .kpi-small-grid small" in css_text
    assert "margin-top: 8px" in css_text
    assert "white-space: nowrap" in css_text
    assert "text-overflow: ellipsis" in css_text
    patrol_css_text = (Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.patrol.css").read_text(encoding="utf-8")
    assert "Patrol Operations page refresh: follows the dashboard v2 premium security rhythm." in patrol_css_text
    assert "Patrol Operations page refresh: follows the dashboard v2 premium security rhythm." not in css_text
    assert "body.employee-v2-body--patrol" in patrol_css_text
    assert ".patrol-ops-strip" in patrol_css_text
    assert '[data-v2-page="patrol_gate"]' in patrol_css_text
    assert '[data-v2-page="patrol_incident"]' in patrol_css_text
    assert '[data-v2-page="patrol_evidence"]' in patrol_css_text
    assert '[data-v2-page="guardtur_map"]' in patrol_css_text
    assert '[data-v2-page="guardtur_scanner"]' in patrol_css_text
    assert '[data-v2-page="guardtur_report"]' in patrol_css_text
    assert '[data-v2-page="guardtur_setup"]' in patrol_css_text
    assert '.employee-v2-main:is([data-v2-page="patrol"], [data-v2-page="patrol_gate"], [data-v2-page="patrol_incident"], [data-v2-page="patrol_evidence"], [data-v2-page="guardtur"], [data-v2-page="guardtur_map"], [data-v2-page="guardtur_scanner"], [data-v2-page="guardtur_report"], [data-v2-page="guardtur_setup"]) .command-panel' in patrol_css_text
    assert '.employee-v2-main:is([data-v2-page="patrol"], [data-v2-page="patrol_gate"], [data-v2-page="patrol_incident"], [data-v2-page="patrol_evidence"], [data-v2-page="guardtur"], [data-v2-page="guardtur_map"], [data-v2-page="guardtur_scanner"], [data-v2-page="guardtur_report"], [data-v2-page="guardtur_setup"]) .tactical-map' in patrol_css_text
    assert "Shared floating bottom nav partial for every employee v2 page" in css_text
    assert 'data-nav-active-index="0"' in css_text
    assert 'data-nav-active-index="1"' in css_text
    assert 'data-nav-active-index="3"' in css_text
    assert "left: var(--dock-liquid-x)" in css_text
    assert "translate3d(var(--dock-liquid-x)" not in css_text
    assert ".employee-v2-body .employee-v2-bottom-nav" in css_text
    assert ".employee-v2-body .employee-v2-bottom-nav > a.bottom-home" in css_text
    assert ".employee-v2-body .employee-v2-bottom-nav .nav-icon::before" in css_text
    assert ".employee-v2-body--patrol .employee-v2-bottom-nav" not in css_text
    assert ".employee-v2-home .employee-v2-bottom-nav" not in css_text
    assert ".employee-v2-body--attendance .page-hero" in css_text
    attendance_css_text = (Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.attendance.css").read_text(encoding="utf-8")
    assert "Attendance page: shared bottom-nav partial, home-page rhythm." in attendance_css_text
    assert "Attendance page: shared bottom-nav partial, home-page rhythm." not in css_text
    assert ".employee-v2-body--attendance .attendance-action-panel" in attendance_css_text
    assert ".employee-v2-body--attendance .readiness-grid" in attendance_css_text
    assert ".employee-v2-body--attendance .attendance-menu-card {\n  min-height: 88px" not in attendance_css_text
    assert "height: 48px" in attendance_css_text
    assert "min-height: 48px" in attendance_css_text
    assert "Attendance child menu compact rhythm after CSS split." in attendance_css_text
    assert '.employee-v2-body--attendance .employee-v2-main[data-v2-page^="attendance"] .attendance-menu-grid' in attendance_css_text
    assert "grid-template-columns: repeat(5, minmax(0, 1fr))" in attendance_css_text
    personal_css_text = (Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.personal.css").read_text(encoding="utf-8")
    assert "Personal page extracted polish from shared Employee V2 CSS." in personal_css_text
    assert "Personal page extracted polish from shared Employee V2 CSS." not in css_text
    assert '[data-v2-page="personal_settings"]) .small-action' in personal_css_text
    assert "HRD child menu compact rhythm after CSS split." in personal_css_text
    assert ".employee-v2-body--smart-ops .employee-v2-page .patrol-ops-menu-grid.smart-ops-menu-grid" in personal_css_text
    assert "Single Employee V2 group background with one shared silhouette layer" in css_text
    assert "--employee-v2-unified-bg: #f4eee3" in css_text
    assert "body.employee-v2-body::before" in css_text
    assert "radial-gradient(ellipse 78% 34% at 50% -8%, rgba(212, 162, 76, .18), transparent 62%)" in css_text
    assert "repeating-linear-gradient(90deg, rgba(14, 34, 72, .03) 0 1px, transparent 1px 74px)" in css_text
    assert "background: var(--employee-v2-unified-bg, #f4eee3) !important" in attendance_css_text
    assert "background: var(--employee-v2-unified-bg, #f4eee3) !important" in personal_css_text
    assert "background: var(--employee-v2-unified-bg, #f4eee3) !important" in patrol_css_text
    assert "radial-gradient(ellipse 78% 34% at 50% -8%, rgba(212, 162, 76, .18), transparent 62%)" in personal_css_text
    assert "radial-gradient(ellipse 78% 34% at 50% -8%, rgba(212, 162, 76, .18), transparent 62%)" in patrol_css_text
    assert "Shared floating top header for every employee v2 page except the home dashboard" in css_text
    assert ".employee-v2-body:not(.employee-v2-home) .employee-v2-page-topbar" in css_text
    assert "top: calc(10px + env(safe-area-inset-top, 0px))" in css_text
    assert "radial-gradient(circle at 12% -24%, rgba(255, 226, 154, .3), transparent 38%)" in css_text
    assert "linear-gradient(135deg, #0b1f42, #102a59 58%, #14376c)" in css_text
    assert "repeating-linear-gradient(135deg, rgba(255, 255, 255, .06) 0 1px, transparent 1px 15px)" in css_text
    assert ".employee-v2-body--patrol .employee-v2-topbar" not in css_text
    assert ".employee-v2-body--attendance .employee-v2-topbar" not in css_text
    assert "overflow-x: hidden" in css_text
    assert "bottom: calc(12px + env(safe-area-inset-bottom, 0px)) !important" in css_text
    assert "left: 50% !important" in css_text
    assert "width: min(var(--dock-width), calc(100vw - 16px - env(safe-area-inset-left, 0px) - env(safe-area-inset-right, 0px))) !important" in css_text
    assert "right: auto !important" in css_text
    assert "width: auto !important" in css_text
    assert "max-width: calc(100vw - 16px - env(safe-area-inset-left, 0px) - env(safe-area-inset-right, 0px)) !important" in css_text
    assert "clamp(28px, 8.8vw, 34px)" in css_text
    assert "clamp(44px, 13.5vw, 52px)" in css_text
    assert "@supports (bottom: calc(1px + env(safe-area-inset-bottom)))" in css_text
    assert "transform: none !important" in css_text
    assert "translate3d(-50%, 0, 0)" not in css_text
    assert "box-sizing: border-box" in css_text
    assert "background: #fff7e6" in css_text
    assert "background: #d4a24c" in css_text
    assert "Shared floating bottom nav partial for every employee v2 page" in css_text
    assert "background: #f8fafc !important" in css_text
    assert "background: #d4a24c !important" not in css_text
    assert "rgba(214, 221, 232, .95)" in css_text

    js = Path(presensi.__file__).resolve().parent / "static" / "js" / "employee_v2.js"
    js_text = js.read_text(encoding="utf-8")
    assert "fallbackProfilePhoto" in js_text
    assert "bindProfilePhotoFallback" in js_text
    assert "renderProfilePhoto" in js_text
    assert 'avatar.classList.add("has-photo")' in js_text

    package_json = Path(presensi.__file__).resolve().parent / "package.json"
    package_text = package_json.read_text(encoding="utf-8")
    assert '"lucide-react"' in package_text


def test_employee_v2_profile_photo_uses_runtime_upload_route(employee_v2_db, tmp_path):
    _seed_employee_v2_data(employee_v2_db)
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute("UPDATE users SET selfie_path = ? WHERE id = 10", ("uploads/profiles/avatar.jpg",))
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    upload_root = tmp_path / "static"
    profile_dir = upload_root / "uploads" / "profiles"
    profile_dir.mkdir(parents=True)
    (profile_dir / "avatar.jpg").write_bytes(b"avatar-bytes")
    flask_app.static_folder = str(upload_root)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        _enable_employee_dashboard_v2_for_client()

        home = client.get("/dashboard/pegawai-enterprise")
        assert home.status_code == 200
        home_html = home.get_data(as_text=True)
        assert 'src="/uploads/profiles/avatar.jpg?v=' in home_html

        api = client.get("/api/employee/dashboard-v2")
        assert api.status_code == 200
        assert api.get_json()["data"]["profile"]["photo_url"].startswith("/uploads/profiles/avatar.jpg?v=")

        uploaded = client.get("/uploads/profiles/avatar.jpg")
        assert uploaded.status_code == 200
        assert uploaded.data == b"avatar-bytes"


def test_employee_v2_final_hardening_assets_and_guardrails(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_security_addons()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    root = Path(presensi.__file__).resolve().parent
    js_files = [
        root / "static" / "js" / "employee_v2.js",
        root / "static" / "js" / "employee_v2_pages.js",
        root / "static" / "js" / "employee_v2_api.js",
        root / "static" / "js" / "employee_v2_lifecycle.js",
        root / "static" / "js" / "employee_v2_navigation.js",
        root / "static" / "js" / "employee_v2_page_modules.js",
        root / "static" / "js" / "employee_v2_cache_debug.js",
    ]
    css_files = [
        root / "static" / "css" / "employee_v2.css",
        root / "static" / "css" / "employee_v2.base.css",
        root / "static" / "css" / "employee_v2.home.css",
        root / "static" / "css" / "employee_v2.attendance.css",
        root / "static" / "css" / "employee_v2.patrol.css",
        root / "static" / "css" / "employee_v2.personal.css",
    ]
    for path in js_files + css_files:
        assert path.exists(), path
        assert path.stat().st_size > 0

    # Measured 2026-08-10 baselines with bounded headroom. These remain
    # regression budgets, not targets; further splitting belongs to a dedicated
    # frontend-boundary refactor.
    assert (root / "static" / "css" / "employee_v2.css").stat().st_size < 180_000
    # Git's LF source budget must be identical on Windows CRLF checkouts.
    assert len((root / "static" / "css" / "employee_v2.attendance.css").read_bytes().replace(b"\r\n", b"\n")) < 65_000
    assert (root / "static" / "css" / "employee_v2.patrol.css").stat().st_size < 90_000
    assert (root / "static" / "css" / "employee_v2.personal.css").stat().st_size < 30_000
    assert (root / "static" / "js" / "employee_v2.js").stat().st_size < 35_000
    assert len((root / "static" / "js" / "employee_v2_pages.js").read_bytes().replace(b"\r\n", b"\n")) < 90_000
    for path in [p for p in css_files[1:] if p.name not in {"employee_v2.attendance.css", "employee_v2.patrol.css", "employee_v2.personal.css"}]:
        assert path.stat().st_size < 12_000
    for path in [p for p in js_files[2:] if p.name != "employee_v2_navigation.js"]:
        assert path.stat().st_size < 12_000
    assert (root / "static" / "js" / "employee_v2_navigation.js").stat().st_size < 15_000

    employee_v2_text = "\n".join(path.read_text(encoding="utf-8") for path in js_files)
    assert "console.log" not in employee_v2_text
    assert "EmployeeV2Api" in employee_v2_text
    assert "EmployeeV2Lifecycle" in employee_v2_text
    assert "AbortController" in employee_v2_text
    assert "syncPageStyles" in employee_v2_text
    assert "ensureStylesheet" in employee_v2_text
    assert "inflightPages" in employee_v2_text
    assert "groupFromPath" in employee_v2_text
    assert "isSameGroupUrl" in employee_v2_text
    assert "groupOrders" in employee_v2_text
    assert "warmGroupCache" in employee_v2_text
    assert "scheduleWarmGroupCache" in employee_v2_text
    assert "requestIdleCallback" in employee_v2_text
    assert "navigator.connection?.saveData" in employee_v2_text
    assert "EmployeeV2CacheDebug" in employee_v2_text
    assert "v2_clear_cache" in employee_v2_text
    assert "is-swap-pending" not in employee_v2_text
    assert "employee-v2-swap-enter" not in employee_v2_text
    assert "employee-v2-is-swapping" not in employee_v2_text
    assert 'document.addEventListener("touchstart"' in employee_v2_text
    assert "{ capture: true, passive: true }" in employee_v2_text
    assert "registerMediaCleanup" in employee_v2_text
    assert "clearInterval" in employee_v2_text
    assert 'const A = pageKey === "selfie" || pageKey.startsWith("attendance")' in employee_v2_text
    assert 'const O = pageKey === "emergency" || pageKey.startsWith("patrol")' in employee_v2_text
    assert 'const G = pageKey.startsWith("guardtur")' in employee_v2_text
    assert 'if (A) qs("[data-v2-camera-start]")' in employee_v2_text
    assert 'if (G) qsa("[data-v2-setup-action], [data-v2-setup-method]")' in employee_v2_text
    assert "ResizeObserver" not in employee_v2_text or "EmployeeV2Lifecycle" in employee_v2_text

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        home = client.get("/dashboard/pegawai-enterprise").get_data(as_text=True)
        attendance = client.get("/dashboard/pegawai-enterprise/attendance").get_data(as_text=True)
        guard_setup = client.get("/dashboard/pegawai-enterprise/guardtur/setup").get_data(as_text=True)
        guard_report = client.get("/dashboard/pegawai-enterprise/guardtur/report").get_data(as_text=True)
        assert "css/employee_v2.css?v=home-facility-control-r2-20260916" in home
        assert "css/employee_v2.css?v=selfie-front-20261217b" in attendance
        base_css_text = (root / "static" / "css" / "employee_v2.base.css").read_text(encoding="utf-8")
        assert "employee-v2-page-swap-in" not in base_css_text
        assert "employee-v2-swap-enter" not in base_css_text
        assert "employee-v2-is-swapping" not in base_css_text
        assert "is-swap-pending" not in base_css_text

    assert "employee_v2_api.js" in home
    assert "employee_v2_lifecycle.js" in attendance
    assert "employee_v2_navigation.js" in attendance
    assert "employee_v2_cache_debug.js" in home
    assert "employee_v2_cache_debug.js" in attendance
    assert "qrcode@1.5.3" in guard_setup
    assert "qrcode@1.5.3" not in guard_report
    assert "employee_v2_mock" not in home + attendance + guard_setup


def test_employee_v2_bottom_nav_css_defaults_to_fixed_three_icon_fab():
    css = (Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.css").read_text(encoding="utf-8")

    assert "FAB reset step: fixed 3-icon dock" in css
    assert "--dock-item-width: 61px !important" in css
    assert "grid-template-columns: repeat(3, 61px) !important" in css
    assert "--dock-width: calc(8px + 61px + 6px + 61px + 6px + 61px + 8px)" in css
    assert ".employee-v2-body .employee-v2-bottom-nav[data-floating-bottom-nav] .bottom-nav-liquid" in css
    assert "transform: none !important" in css


def test_employee_v2_home_shell_matches_group_page_horizontal_padding():
    css = (Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.css").read_text(encoding="utf-8")
    groups_css = (Path(presensi.__file__).resolve().parent / "static" / "css" / "employee_v2.groups.css").read_text(encoding="utf-8")

    assert "--employee-v2-group-x: 14px;" in groups_css
    assert "--employee-v2-group-x: 12px;" in groups_css
    assert "Home shell alignment with Employee V2 group pages" in css
    assert "body.employee-v2-home .employee-v2-layout" in css
    assert "width: min(var(--employee-v2-group-max), 100%) !important" in css
    assert "padding-left: var(--employee-v2-group-x) !important" in css
    assert "padding-right: var(--employee-v2-group-x) !important" in css
    assert "body.employee-v2-home > .employee-v2-bottom-nav[data-floating-bottom-nav]" in css
    assert "left: 50% !important" in css


def test_employee_v2_attendance_readiness_is_last_and_collapsed_by_default():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employee_v2_page.html").read_text(encoding="utf-8")
    css = (root / "static/css/employee_v2.attendance.css").read_text(encoding="utf-8")
    js = (root / "static/js/employee_v2_pages.js").read_text(encoding="utf-8")

    attendance_block = template[template.index('{% if v2_page.key == "attendance_check" %}'):]
    readiness_index = attendance_block.index('data-v2-attendance-readiness-panel')
    assert readiness_index > attendance_block.index('class="timeline-panel"')
    assert 'class="attendance-readiness-panel is-collapsed"' in attendance_block
    assert 'data-v2-attendance-readiness-toggle aria-expanded="false"' in attendance_block
    assert 'data-v2-attendance-readiness-content hidden' in attendance_block
    assert '.attendance-readiness-toggle[aria-expanded="true"]' in css
    assert "bindAttendanceReadinessCollapse()" in js
    assert 'safeFetch(`/api/attendance/readiness?${params.toString()}`, { cache: "no-store" })' in js
    assert 'class="readiness-grid attendance-device-readiness"' in attendance_block
    assert "data-v2-readiness-battery" not in attendance_block
    assert ".readiness-grid.attendance-device-readiness" in css
    assert "grid-template-columns: repeat(3, minmax(0, 1fr));" in css


def test_employee_v2_attendance_entry_loader_and_selfie_handoff_contract():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employee_v2_page.html").read_text(encoding="utf-8")
    base_css = (root / "static/css/employee_v2.css").read_text(encoding="utf-8")
    css = (root / "static/css/employee_v2.attendance.css").read_text(encoding="utf-8")
    js = (root / "static/js/employee_v2_pages.js").read_text(encoding="utf-8")

    assert 'data-v2-attendance-entry-loader' in template
    assert 'data-v2-confirm-selfie' in template
    assert 'data-v2-live-selfie-preview' in template
    assert 'MAX_ATTENDANCE_SELFIE_EDGE = 960' in js
    assert 'ATTENDANCE_ENTRY_LOADING_MAX_MS = 15_000' in js
    assert 'const readinessStatus = new Promise' in js
    assert 'refreshAttendanceReadiness("checkin", { onPrimarySettled: statusRendered })' in js
    assert 'await Promise.race([readinessStatus, fallback]);' in js
    assert 'ATTENDANCE_SELFIE_HANDOFF_MIN_MS = 5_000' in js
    assert 'prepareAttendanceEntry()' in js
    assert 'window.EmployeeV2GroupShell?.navigateToUrl?.(attendanceUrl)' in js
    assert 'dataUrlToBlob(liveSelfie.dataUrl)' in js
    assert '<strong>please wait</strong>' in template
    assert 'employee-v2-attendance-loader-orbit' in css
    assert 'employee-v2-attendance-entry-float' in css
    assert 'position: fixed;' in css
    assert 'top: 50%;' in css
    assert 'prefers-reduced-motion: reduce' in css
    assert 'attendance-transition-loader' in template
    assert 'employee-v2-attendance-handoff-float' in css
    assert 'data-v2-selfie-result-card' in template
    assert template.index('data-v2-selfie-result />') < template.index('data-v2-confirm-selfie')
    assert 'scrollIntoView({ behavior: "smooth", block: "center" })' in js
    assert '.selfie-layout .selfie-preview-card' in css
    assert 'aspect-ratio: 4 / 3;' in css
    assert 'object-position: 50% 50%;' in base_css
    assert '.camera-preview.is-user-facing' in base_css
    assert 'top: 50%;' in base_css
    assert 'transform: translate(-50%, -50%);' in base_css
    assert 'video.classList.toggle("is-user-facing", cameraFacing === "user");' in js
    assert 'aspectRatio: { ideal: 4 / 3 }' in js
    assert '.selfie-bank-stats {' in css
    assert css.count('grid-template-columns: repeat(3, minmax(0, 1fr));') >= 2
    assert '.selfie-capture-ready__preview' in css
    assert 'grid-template-columns: 38px minmax(0, 1fr) 46px;' in css


def test_employee_v2_attendance_announcement_and_camera_controls_contract():
    root = Path(presensi.__file__).resolve().parent
    group_template = (root / "templates/dashboard/employee_v2_attendance_group.html").read_text(encoding="utf-8")
    page_template = (root / "templates/dashboard/employee_v2_page.html").read_text(encoding="utf-8")
    groups_css = (root / "static/css/employee_v2.groups.css").read_text(encoding="utf-8")
    attendance_css = (root / "static/css/employee_v2.attendance.css").read_text(encoding="utf-8")
    js = (root / "static/js/employee_v2_pages.js").read_text(encoding="utf-8")
    js += (root / "static/js/employee_v2_page_modules.js").read_text(encoding="utf-8")

    assert 'data-v2-attendance-announcement-text' in group_template
    assert 'data-v2-announcement-open' in group_template
    assert 'data-v2-announcement-sheet' in group_template
    assert 'employeeV2AttendanceAnnouncementMarquee' in groups_css
    assert 'prefers-reduced-motion: reduce' in groups_css
    assert 'safeFetch("/api/announcement/list"' in js
    assert 'safeFetch("/api/announcement/read"' in js
    assert 'X-CSRF-Token' in js
    assert 'Attendance Action' not in page_template
    assert 'selfie-preview-head' in page_template
    assert 'selfie-camera-icon-button' in page_template
    assert 'data-v2-camera-start disabled>Camera<' not in page_template
    assert 'selfie-camera-actions [data-v2-camera-capture]' in attendance_css
    assert 'selfie-record-actions {' in attendance_css


def test_employee_v2_attendance_header_exposes_scoped_communication_announcements(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_COMMUNICATION_CHAT,
        presensi.ADDON_COMMUNICATION_ANNOUNCEMENT,
    ])
    presensi._set_communication_client_config(
        1,
        enabled=True,
        tier="pro_plus",
        message_limit_per_day=300,
        attachment_limit_mb=5,
    )
    presensi._save_announcement(
        title="Briefing Pagi",
        message="Tetap waspada dan lakukan serah terima tepat waktu.",
        target_type="global",
        target_id=None,
        actor=None,
        expired_at=None,
        is_mandatory=False,
    )
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        response = client.get("/dashboard/pegawai-enterprise/attendance/check")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert 'data-v2-announcement-open' in html
        assert 'data-v2-announcement-sheet' in html
        assert "Presensi masuk dan pulang memakai shared attendance" not in html
        announcement_response = client.get("/api/announcement/list")
        assert announcement_response.status_code == 200
        assert announcement_response.get_json()["data"][0]["title"] == "Briefing Pagi"


def test_employee_v2_selfie_log_reads_canonical_employee_evidence(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute("UPDATE assignments SET employee_id = 10 WHERE employee_user_id = 10")
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, employee_email, date, time, action, method, selfie_path, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (10, "retired-email@test.local", date.today().isoformat(), "08:00", "checkin", "gps_selfie", "uploads/attendance/selfie.jpg", "2026-09-16 08:00:00"),
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_request_context("/dashboard/employee/v2/attendance/selfie-bank"):
        payload = presensi._employee_dashboard_v2_selfie_bank_payload(
            presensi.User(id=10, email="guard@acme.test", role="employee")
        )

    assert payload["total"] == 1
    assert payload["items"][0]["action_label"] == "Check In"
    assert payload["items"][0]["image_url"]


def test_employee_v2_home_shows_attendance_times_from_canonical_employee_identity(employee_v2_db, monkeypatch):
    _seed_employee_v2_data(employee_v2_db)
    _attach_seed_employee_to_tenant(
        employee_v2_db,
        organization_type=presensi.TENANT_ORG_OUTSOURCING,
        tenant_name="Home Roster KPI Tenant",
    )
    _seed_employee_v2_roster(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    monkeypatch.setattr(presensi, "_today_key", lambda: "2026-09-08")
    monkeypatch.setattr(presensi, "_attendance_business_date_for_user", lambda _user: "2026-09-09")
    conn = sqlite3.connect(employee_v2_db)
    try:
        conn.execute("UPDATE assignments SET employee_id = 10 WHERE employee_user_id = 10")
        conn.execute("UPDATE employee_rosters SET roster_date = '2026-09-09' WHERE employee_user_id = 10")
        conn.executemany(
            """
            INSERT INTO attendance (
                employee_id, employee_email, date, time, action, method, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (10, "former-guard@acme.test", "2026-09-09", "08:03", "checkin", "gps_selfie", "2026-09-09 08:03:00"),
                (10, "former-guard@acme.test", "2026-09-09", "17:12", "checkout", "gps_selfie", "2026-09-09 17:12:00"),
            ],
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        page = client.get("/dashboard/pegawai-enterprise")
        assert page.status_code == 200
        html = page.get_data(as_text=True)
        assert "Jam Masuk" in html
        assert "Jam Pulang" in html
        assert "09:00" in html
        assert "17:00" in html
        assert "08:03" in html
        assert "17:12" in html

        data = client.get("/api/employee/dashboard-v2").get_json()["data"]
        values = {item["key"]: item["value"] for item in data["kpi_small"]}
        assert data["attendance"]["checkin_time"] == "08:03"
        assert data["attendance"]["checkout_time"] == "17:12"
        assert values["checkin_time"] == "09:00"
        assert values["checkout_time"] == "17:00"


def test_employee_v2_partial_endpoint_returns_main_fragment(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL,
        presensi.ADDON_PATROL_OPS,
    ])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        response = client.get("/api/employee/dashboard-v2/partial/guardtur_setup")
        assert response.status_code == 200
        payload = response.get_json()["data"]
        assert payload["page_key"] == "guardtur_setup"
        assert 'id="v2-page-main"' in payload["html"]
        assert 'data-v2-page="guardtur_setup"' in payload["html"]
        assert "employee-v2-bottom-nav" in payload["bottom_nav"]
        assert payload["payload"]["patrol"]["routes"] == []

        missing = client.get("/api/employee/dashboard-v2/partial/not-real")
        assert missing.status_code == 404


def test_employee_v2_attendance_group_shell_renders_child_panels_in_one_dom(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200

        response = client.get("/dashboard/pegawai-enterprise/attendance/permission")
        assert response.status_code == 200
        html = response.get_data(as_text=True)
        assert "data-v2-group-root" in html
        assert 'data-v2-group="attendance"' in html
        assert 'data-v2-active-panel="attendance_permission"' in html
        assert 'data-v2-panel-key="attendance_check"' in html
        assert 'data-v2-panel-key="attendance_selfie"' in html
        assert 'data-v2-panel-key="attendance_selfie_bank"' in html
        assert 'data-v2-panel-key="attendance_permission"' in html
        assert 'data-v2-panel-key="attendance_report"' in html
        assert "employee_v2_group_shell.js" in html
        assert 'data-fab-variant="lite"' in html
        assert "employee-v2-bottom-nav--lite" in html
        assert "window.__EMPLOYEE_V2_GROUP_PAYLOADS__" in html
        assert 'data-v2-panel-link data-v2-panel-key="attendance_permission"' in html


def test_employee_v2_group_shell_scopes_page_module_selectors():
    root = Path(presensi.__file__).resolve().parent
    pages_js = (root / "static" / "js" / "employee_v2_pages.js").read_text(encoding="utf-8")
    group_js = (root / "static" / "js" / "employee_v2_group_shell.js").read_text(encoding="utf-8")
    navigation_js = (root / "static" / "js" / "employee_v2_navigation.js").read_text(encoding="utf-8")
    group_css = (root / "static" / "css" / "employee_v2.groups.css").read_text(encoding="utf-8")

    assert "window.EmployeeV2GroupShell?.qs?.(selector)" in pages_js
    assert "window.EmployeeV2GroupShell?.qsa?.(selector)" in pages_js
    assert "function activePanel()" in group_js
    assert "isInsideHiddenPanel" in group_js
    assert "owner && owner !== panel" in group_js
    assert "employeev2:group-panel-cleanup" in group_js
    assert "employeev2:group-panel-after-show" in group_js
    assert "content-visibility: visible !important" in group_css
    assert "animation: none !important" in group_css
    assert (
        "EmployeeV2GroupShell?.navigateToUrl?.(new URL(location.href), { push: false })"
        in navigation_js
    )


def test_employee_v2_phase3_attendance_cutover_avoids_partial_html_swap(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    root = Path(presensi.__file__).resolve().parent
    navigation_js = (root / "static" / "js" / "employee_v2_navigation.js").read_text(encoding="utf-8")
    group_js = (root / "static" / "js" / "employee_v2_group_shell.js").read_text(encoding="utf-8")

    assert "EmployeeV2GroupShell?.navigateToUrl?.(url)) return" in navigation_js
    assert 'document.querySelector("[data-v2-group-root]") && isSameGroupUrl(url)' in navigation_js
    assert "function primeHistoryState()" in group_js
    assert "window.history.replaceState" in group_js
    assert "window.location.reload()" in group_js

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        for route, active in {
            "/dashboard/pegawai-enterprise/attendance": "attendance_check",
            "/dashboard/pegawai-enterprise/attendance/selfie": "attendance_selfie",
            "/dashboard/pegawai-enterprise/attendance/selfie-data-record": "attendance_selfie_bank",
            "/dashboard/pegawai-enterprise/attendance/permission": "attendance_permission",
            "/dashboard/pegawai-enterprise/attendance/report": "attendance_report",
        }.items():
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'data-v2-group="attendance"' in html
            assert f'data-v2-active-panel="{active}"' in html
            assert "employee_v2_group_shell.js" in html
            assert 'data-fab-variant="lite"' in html
            assert '"guard_setup_requests"' not in html.split("window.__EMPLOYEE_V2_GROUP_PAYLOADS__", 1)[1].split("</script>", 1)[0]


def test_employee_v2_batch1_personal_group_shell_renders_child_panels_in_one_dom(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    _enable_employee_dashboard_v2_for_client()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        for route, active in {
            "/dashboard/pegawai-enterprise/personal": "personal",
            "/dashboard/pegawai-enterprise/personal/documents": "personal_documents",
            "/dashboard/pegawai-enterprise/personal/hr": "personal_hr",
            "/dashboard/pegawai-enterprise/personal/payroll": "personal_payroll",
            "/dashboard/pegawai-enterprise/personal/settings": "personal_settings",
        }.items():
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'data-v2-group="personal"' in html
            assert f'data-v2-active-panel="{active}"' in html
            assert 'data-v2-panel-key="personal"' in html
            assert 'data-v2-panel-key="personal_documents"' in html
            assert 'data-v2-panel-key="personal_hr"' in html
            assert 'data-v2-panel-key="personal_payroll"' in html
            assert 'data-v2-panel-key="personal_settings"' in html
            assert "employee_v2_group_shell.js" in html
            assert 'data-fab-variant="lite"' in html
            assert "window.__EMPLOYEE_V2_GROUP_PAYLOADS__" in html
            group_payload_script = html.split("window.__EMPLOYEE_V2_GROUP_PAYLOADS__", 1)[1].split("</script>", 1)[0]
            assert '"guard_setup_requests"' not in group_payload_script
            assert '"operations"' not in group_payload_script
            assert '"patrol"' not in group_payload_script


def test_employee_v2_batch2_patrol_group_shell_renders_child_panels_in_one_dom(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL_OPS,
    ])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        for route, active in {
            "/dashboard/pegawai-enterprise/emergency": "emergency",
            "/dashboard/pegawai-enterprise/patrol/gate": "patrol_gate",
            "/dashboard/pegawai-enterprise/patrol": "patrol",
            "/dashboard/pegawai-enterprise/patrol/incident": "patrol_incident",
            "/dashboard/pegawai-enterprise/patrol/evidence": "patrol_evidence",
        }.items():
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'data-v2-group="patrol"' in html
            assert f'data-v2-active-panel="{active}"' in html
            assert 'data-v2-panel-key="emergency"' in html
            assert 'data-v2-panel-key="patrol_gate"' in html
            assert 'data-v2-panel-key="patrol"' in html
            assert 'data-v2-panel-key="patrol_incident"' in html
            assert 'data-v2-panel-key="patrol_evidence"' in html
            assert "employee_v2_group_shell.js" in html
            assert 'data-fab-variant="lite"' in html
            assert "window.__EMPLOYEE_V2_GROUP_PAYLOADS__" in html
            assert 'data-v2-panel-link data-v2-panel-key="patrol_incident"' in html
            group_payload_script = html.split("window.__EMPLOYEE_V2_GROUP_PAYLOADS__", 1)[1].split("</script>", 1)[0]
            assert '"guard_setup_requests"' not in group_payload_script
            assert '"personal"' not in group_payload_script


def test_employee_v2_batch3_guardtur_group_shell_renders_child_panels_in_one_dom(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL,
    ])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    root = Path(presensi.__file__).resolve().parent
    group_js = (root / "static" / "js" / "employee_v2_group_shell.js").read_text(encoding="utf-8")
    assert "ensureGuardSetupScript" in group_js
    assert "qrcode@1.5.3" in group_js
    assert "options?.url" in group_js

    with flask_app.test_client() as client:
        assert _login_employee(client).status_code == 200
        for route, active in {
            "/dashboard/pegawai-enterprise/guardtur": "guardtur",
            "/dashboard/pegawai-enterprise/guardtur/map?route_id=302": "guardtur_map",
            "/dashboard/pegawai-enterprise/guardtur/scanner?route_id=302": "guardtur_scanner",
            "/dashboard/pegawai-enterprise/guardtur/report?route_id=302": "guardtur_report",
            "/dashboard/pegawai-enterprise/guardtur/setup": "guardtur_setup",
        }.items():
            response = client.get(route)
            assert response.status_code == 200
            html = response.get_data(as_text=True)
            assert 'data-v2-group="guardtur"' in html
            assert f'data-v2-active-panel="{active}"' in html
            assert 'data-v2-panel-key="guardtur"' in html
            assert 'data-v2-panel-key="guardtur_map"' in html
            assert 'data-v2-panel-key="guardtur_scanner"' in html
            assert 'data-v2-panel-key="guardtur_report"' in html
            assert 'data-v2-panel-key="guardtur_setup"' in html
            assert "employee_v2_group_shell.js" in html
            assert 'data-fab-variant="lite"' in html
            assert "window.__EMPLOYEE_V2_GROUP_PAYLOADS__" in html
            assert '<a class="bottom-guardtur is-active" href="/dashboard/pegawai-enterprise/guardtur">' in html
            assert ("qrcode@1.5.3" in html) is (active == "guardtur_setup")
            group_payload_script = html.split("window.__EMPLOYEE_V2_GROUP_PAYLOADS__", 1)[1].split("</script>", 1)[0]
            assert '"personal"' not in group_payload_script
            if "route_id=302" in route:
                assert 'route_id=302' in html


def test_employee_v2_page_specific_payload_keeps_subpages_light(employee_v2_db):
    _seed_employee_v2_data(employee_v2_db)
    presensi._set_global_addons([
        presensi.ADDON_EMPLOYEE_DASHBOARD_ENTERPRISE,
        presensi.ADDON_PATROL,
        presensi.ADDON_PATROL_OPS,
        presensi.ADDON_AI,
    ])
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)

    with flask_app.test_request_context("/dashboard/pegawai-enterprise"):
        user = presensi.User(
            id=10,
            email="guard@acme.test",
            role="employee",
            name="Guard Acme",
        )
        home = presensi._employee_dashboard_v2_payload(user, "home")
        attendance = presensi._employee_dashboard_v2_payload(user, "attendance")
        personal = presensi._employee_dashboard_v2_payload(user, "personal")
        guard_map = presensi._employee_dashboard_v2_payload(user, "guardtur_map")
        guard_setup = presensi._employee_dashboard_v2_payload(user, "guardtur_setup")

    assert home["facilities"]
    assert home["kpi_small"]
    assert "routes" in guard_map["patrol"]
    assert guard_map["guard_setup_requests"]["items"] == []
    assert "routes" in guard_setup["patrol"]
    assert guard_setup["guard_setup_requests"]["items"] == []
    assert attendance["guard_setup_requests"]["items"] == []
    assert attendance["operations"]["month"]["incident"] == 0
    assert personal["operations"]["today"]["open"] == 0
    assert personal["patrol"]["routes"] == []
