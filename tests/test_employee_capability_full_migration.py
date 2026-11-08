import shutil
import re

import app as presensi
from tests.test_employee_capability_phase3 import _authenticated_client
from tests.test_mobile_api_attendance import mobile_attendance_fixture, _login_mobile


def _seed_legacy_values_and_attendance(actor):
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        attendance_policy_id = conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, site_id, effective_from,
                allow_gps, allow_qr, require_selfie, auto_checkout,
                break_type, guard_tour_enabled, patrol_ops_enabled,
                created_at, updated_at
            ) VALUES (?, 'SITE', 50300, '2026-01-01', 0, 1, 1, 0,
                      'none', 0, 0, ?, ?)
            """,
            (actor.tenant_id, now, now),
        ).lastrowid
        leave_policy_id = conn.execute(
            """
            INSERT INTO employee_capability_leave_rules (
                tenant_id, scope_type, site_id, name, effective_from,
                enable_leave_request, annual_enabled, sick_enabled,
                permission_enabled, special_enabled, unpaid_enabled,
                status, created_at, updated_at
            ) VALUES (?, 'SITE', 50300, 'Legacy migration source', '2026-01-01',
                      1, 0, 1, 1, 1, 0, 'active', ?, ?)
            """,
            (actor.tenant_id, now, now),
        ).lastrowid
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, employee_email, date, time,
                action, method, source, created_at
            ) VALUES (?, 50500, 'employee@example.com', ?, '08:00:00',
                      'checkin', 'gps', 'migration-proof', ?)
            """,
            (actor.tenant_id, presensi._today_key(), now),
        )
        conn.commit()
        return int(attendance_policy_id), int(leave_policy_id)
    finally:
        conn.close()


def test_full_migration_preserves_attendance_and_retires_legacy_availability(tmp_path, monkeypatch):
    actor, _employee, _current_user, client = _authenticated_client(tmp_path, monkeypatch)
    attendance_policy_id, _leave_policy_id = _seed_legacy_values_and_attendance(actor)
    backup_path = tmp_path / "before-cutover.db"
    shutil.copy2(presensi.DB_PATH, backup_path)

    preflight = presensi._employee_capability_migration_preflight(
        tenant_id=actor.tenant_id
    )
    assert preflight["status"] == "READY"
    assert preflight["blocker_count"] == 0
    assert preflight["source_counts"] == {
        "employee_capability_attendance_rules": 1,
        "employee_capability_leave_rules": 1,
        "break_schedules": 0,
    }
    attendance_before = preflight["attendance_fingerprint"]

    applied = presensi._employee_capability_migration_apply(
        tenant_id=actor.tenant_id,
        expected_checksum=preflight["source_checksum"],
        backup_path=str(backup_path),
    )
    assert applied["status"] == "APPLIED"
    assert applied["attendance_unchanged"] is True
    assert applied["legacy_regulations_unchanged"] is True
    assert applied["legacy_availability_authority_retired"] is True
    assert applied["android_contract_changed"] is False
    assert applied["attendance_fingerprint_before"] == attendance_before
    assert applied["attendance_fingerprint_after"] == attendance_before

    work_rules = client.get("/dashboard/admin/policies?tab=policies")
    assert work_rules.status_code == 302
    assert work_rules.headers["Location"].endswith("/employee-capabilities")
    shift_rules = client.get(work_rules.headers["Location"])
    assert shift_rules.status_code == 200
    assert b"<span>Policies</span>" not in shift_rules.data
    assert b'id="policy-gps"' not in shift_rules.data
    assert b'id="leave-policy-enabled"' not in shift_rules.data
    capability_page = client.get("/dashboard/admin/employee-capabilities")
    assert capability_page.status_code == 200
    assert b"employee-capability-hero" not in capability_page.data
    assert b"employee-capability-notice" not in capability_page.data
    assert re.search(
        rb'<span class="hr-binder-tab__index">04</span>.*?'
        rb'<span class="hr-binder-tab__label">Employee Capability</span>',
        capability_page.data,
        re.DOTALL,
    )

    conn = presensi._db_connect()
    try:
        migrated = presensi._resolve_employee_capabilities_shadow(
            conn,
            tenant_id=actor.tenant_id,
            site_id=50300,
            employee_id=50500,
            as_of_date="2026-07-01",
            compatibility_values={
                "attendance.gps": True,
                "leave.annual": True,
                "attendance.break_time": True,
            },
        )
        assert migrated["cutover_active"] is True
        assert migrated["capabilities"]["attendance.gps"]["enabled"] is False
        assert migrated["capabilities"]["leave.annual"]["enabled"] is False
        assert migrated["capabilities"]["attendance.break_time"]["enabled"] is False

        source_setting = conn.execute(
            """
            SELECT id, revision FROM employee_capability_settings
            WHERE tenant_id = ? AND source_type = 'attendance_policy' AND source_id = ?
            """,
            (actor.tenant_id, attendance_policy_id),
        ).fetchone()
        before_value = conn.execute(
            """SELECT enabled FROM employee_capability_values
               WHERE setting_id = ? AND capability_key = 'attendance.gps'""",
            (source_setting["id"],),
        ).fetchone()["enabled"]
        retired = presensi._sync_legacy_policy_capabilities_with_conn(
            conn,
            source_type="attendance_policy",
            source_id=attendance_policy_id,
            payload={
                "tenant_id": actor.tenant_id,
                "scope_type": "SITE",
                "site_id": 50300,
                "effective_from": "2026-01-01",
                "allow_gps": 1,
            },
            actor=None,
        )
        after_value = conn.execute(
            """SELECT enabled FROM employee_capability_values
               WHERE setting_id = ? AND capability_key = 'attendance.gps'""",
            (source_setting["id"],),
        ).fetchone()["enabled"]
        assert retired["legacy_writer_retired"] is True
        assert before_value == after_value == 0
    finally:
        conn.rollback()
        conn.close()

    repeated = presensi._employee_capability_migration_apply(
        tenant_id=actor.tenant_id,
        expected_checksum="already-applied-does-not-rewrite",
        backup_path=str(backup_path),
    )
    assert repeated["status"] == "ALREADY_APPLIED"


def test_full_migration_blocks_shift_specific_availability_conflict(tmp_path, monkeypatch):
    actor, _employee, _current_user, _client = _authenticated_client(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        for shift_id, allow_gps in ((7001, 1), (7002, 0)):
            conn.execute(
                """
                INSERT INTO shifts (
                    id, tenant_id, name, is_active, scope_type, site_id, created_at
                ) VALUES (?, ?, ?, 1, 'SITE', 50300, ?)
                """,
                (shift_id, actor.tenant_id, f"Shift {shift_id}", now),
            )
            conn.execute(
                """
                INSERT INTO employee_capability_attendance_rules (
                    tenant_id, scope_type, site_id, shift_id, effective_from,
                    allow_gps, allow_qr, require_selfie, auto_checkout,
                    created_at, updated_at
                ) VALUES (?, 'SITE', 50300, ?, '2026-01-01', ?, 1, 0, 0, ?, ?)
                """,
                (actor.tenant_id, shift_id, allow_gps, now, now),
            )
        conn.commit()
    finally:
        conn.close()

    preflight = presensi._employee_capability_migration_preflight(
        tenant_id=actor.tenant_id
    )
    assert preflight["status"] == "BLOCKED"
    assert "shift_specific_availability_conflict" in {
        item["code"] for item in preflight["blockers"]
    }


def test_android_attendance_contract_is_preserved_after_cutover(
    mobile_attendance_fixture, tmp_path
):
    fixture = mobile_attendance_fixture
    backup_path = tmp_path / "android-before-cutover.db"
    shutil.copy2(presensi.DB_PATH, backup_path)
    preflight = presensi._employee_capability_migration_preflight(tenant_id=9501)
    assert preflight["ready"] is True
    presensi._employee_capability_migration_apply(
        tenant_id=9501,
        expected_checksum=preflight["source_checksum"],
        backup_path=str(backup_path),
    )
    presensi._write_employee_capability_setting(
        tenant_id=9501,
        scope_type="SITE",
        client_id=None,
        site_id=9701,
        position_id=None,
        employee_id=None,
        effective_from="2026-01-01",
        effective_to=None,
        status="active",
        capabilities={"attendance.gps": False},
        actor=None,
    )

    client = fixture["app"].test_client()
    headers = _login_mobile(client, fixture["email"], fixture["password"])
    response = client.get("/api/v1/mobile/attendance/today", headers=headers)
    assert response.status_code == 200
    data = response.get_json()["data"]
    assert set(("allow_gps", "allow_qr", "require_selfie")) <= set(data["policy"])
    assert data["policy"]["allow_gps"] is False
    assert data["capabilities"]["attendance.gps"]["enabled"] is False
    assert "capability_revision" in data
