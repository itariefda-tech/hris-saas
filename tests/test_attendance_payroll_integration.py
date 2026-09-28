import json
import hashlib
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi

TEST_TENANT_ID = 91001


@pytest.fixture()
def payroll_db(tmp_path, monkeypatch):
    db_path = tmp_path / "payroll.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(presensi, "_company_profile_onboarding_gate_denial", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_subscription_status", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_module_access", lambda *_args, **_kwargs: None)
    monkeypatch.setattr(presensi, "_require_permission", lambda *_args, **_kwargs: None)
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        # `_init_db` provisions a bootstrap owner at id=1. This isolated fixture
        # deliberately owns that legacy numeric id for its employee contract.
        conn.execute("DELETE FROM users WHERE id = 1")
        conn.commit()
    finally:
        conn.close()
    presensi._set_global_addons([presensi.ADDON_HRIS_PRO_PLUS, presensi.ADDON_PAYROLL])
    return db_path


def _apply_canonical_roster_contract(conn, employee_user_id: int) -> None:
    policy = conn.execute(
        """
        SELECT p.id, v.id AS version_id, v.*
        FROM work_mode_policies p
        JOIN work_mode_policy_versions v ON v.id = p.current_version_id
        WHERE p.tenant_id IS NULL AND p.key = 'ONSITE'
        """
    ).fetchone()
    versioned = presensi._work_mode_policy_version_by_id_with_conn(conn, int(policy["version_id"]))
    now = presensi._now_ts()
    conn.execute(
        """
        UPDATE employee_rosters
        SET tenant_id = ?, work_mode_policy_id = ?, work_mode_policy_version_id = ?,
            work_mode_policy_snapshot = ?, work_mode_resolution_provenance = ?,
            published_at = ?
        WHERE employee_user_id = ?
        """,
        (
            TEST_TENANT_ID,
            int(policy["id"]),
            int(policy["version_id"]),
            json.dumps(presensi._work_mode_policy_snapshot(versioned), ensure_ascii=True, sort_keys=True),
            json.dumps(
                {
                    "strategy": "explicit_roster_policy_version",
                    "authoritative_source": "work_mode_policy_versions",
                    "policy_id": int(policy["id"]),
                    "policy_version_id": int(policy["version_id"]),
                    "source": "test_fixture",
                    "fallback_used": False,
                    "legacy_sources_consulted": [],
                    "resolved_at": now,
                },
                ensure_ascii=True,
                sort_keys=True,
            ),
            now,
            employee_user_id,
        ),
    )


def _ensure_approved_payroll_authority(db_path, employee_email: str, period: str) -> int:
    employee = presensi._employee_by_email(employee_email, only_active=False)
    cycle = presensi._resolve_pay_cycle(employee_email, period)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_timesheet_schema(conn)
        presensi._ensure_overtime_schema(conn)
        now = presensi._now_ts()
        timesheet_key = f"canonical-test:{employee['id']}:{cycle['period_start']}:{cycle['period_end']}"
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
                timesheet_key,
                presensi.TIMESHEET_VERSION,
                int(employee.get("tenant_id") or TEST_TENANT_ID),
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
                        "attendance_days": 2,
                        "present_days": 2,
                        "scheduled_work_days": 2,
                        "absent_days": 0,
                        "late_days": 0,
                        "under_minimum_work_days": 0,
                        "off_days": 0,
                        "net_work_minutes": 960,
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
                int(employee.get("tenant_id") or TEST_TENANT_ID),
                int(employee["id"]),
                cycle["period_start"],
                cycle["period_end"],
                "Canonical integration fixture cutoff",
                now,
                now,
            ),
        )
        conn.commit()
        return timesheet_id
    finally:
        conn.close()


def _seed_employee_policy(db_path, *, schedule: str, scheme: str) -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
        conn.execute(
            """
            INSERT INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (?, 'Payroll Integration Tenant', 'payroll-integration-tenant',
                    'outsourcing_workforce', 'active', '2026-01-01 00:00:00')
            """,
            (TEST_TENANT_ID,),
        )
        presensi._ensure_default_tenant_subscription(conn, TEST_TENANT_ID)
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (1, 'Client A', 'Jakarta', 'hr@client.test', '021',
                'PIC', 'HR', '0812', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, address, is_active, created_at)
            VALUES (1, 1, 'Site A', 'Jakarta', 1, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                client_id, site_id, tier, created_at
            ) VALUES (1, 'employee@test.local', 'Employee One', 'employee',
                'hash', 1, 1, 1, 'pro', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, client_id, site_id, created_at
            ) VALUES (1, 'EMP001', 'Employee One', 'employee@test.local',
                '0812', 'Jakarta', 'M', 'single', 1, 1, 1, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, employee_id, client_id, site_id, shift_id,
                start_date, end_date, status, created_at
            ) VALUES (1, 1, 1, 1, 1, 9001, '2026-01-01', NULL, 'ACTIVE',
                '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO shifts (
                id, name, code, start_time, end_time, grace_minutes,
                minimum_work_minutes, is_overnight, is_off_day, is_active,
                created_at
            ) VALUES (
                9001, 'Attendance Integration Shift', 'ATT-INTEGRATION',
                '09:00', '17:00', 0, 420, 0, 0, 1,
                '2026-01-01 00:00:00'
            )
            """
        )
        roster_dates = {
            "2026-01-01", "2026-01-02", "2026-01-15", "2026-01-16",
            "2026-01-17", "2026-01-18", "2026-01-31", "2026-02-01",
            "2026-02-15", "2026-02-16", "2026-02-28", "2026-03-01",
            presensi._today_key(),
        }
        conn.executemany(
            """
            INSERT INTO employee_rosters (
                employee_id, employee_user_id, assignment_id, client_id,
                site_id, shift_id, work_mode, roster_date, status, source,
                created_at
            ) VALUES (
                1, 1, 1, 1, 1, 9001, 'ONSITE', ?, 'scheduled',
                'test_fixture', '2026-01-01 00:00:00'
            )
            """,
            [(roster_date,) for roster_date in sorted(roster_dates)],
        )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                id, scope_type, client_id, site_id, effective_from,
                payroll_scheme, payroll_schedule, cutoff_time, grace_minutes,
                created_at
            ) VALUES (1, 'SITE', 1, 1, '2026-01-01', ?, ?, '09:00', 0,
                '2026-01-01 00:00:00')
            """,
            (scheme, schedule),
        )
        for table in ("clients", "sites", "users", "employees", "assignments", "shifts", "employee_capability_attendance_rules"):
            conn.execute(f"UPDATE {table} SET tenant_id = ? WHERE id = 1", (TEST_TENANT_ID,))
        conn.execute(
            "UPDATE sites SET latitude = -6.2, longitude = 106.816666, radius_meters = 250 WHERE id = 1"
        )
        _apply_canonical_roster_contract(conn, 1)
        conn.execute(
            """
            INSERT INTO tenant_settings (tenant_id, payroll_policy_json, created_at, updated_at)
            VALUES (?, ?, '2026-01-01 00:00:00', '2026-01-01 00:00:00')
            ON CONFLICT(tenant_id) DO UPDATE SET payroll_policy_json = excluded.payroll_policy_json,
                                                 updated_at = excluded.updated_at
            """,
            (
                TEST_TENANT_ID,
                json.dumps(
                    {
                        "pay_cycle_cutoff": {
                            "payroll_schedule": schedule,
                            "cutoff_day": 15 if schedule == presensi.PAYROLL_SCHEDULE_MID_MONTH else 0,
                            "cutoff_time": "09:00",
                            "review_days": 0,
                            "close_behavior": "REVIEW",
                            "effective_from": "2026-01-01",
                        }
                    },
                    sort_keys=True,
                ),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def _insert_checkins(db_path, dates: list[str]) -> None:
    conn = sqlite3.connect(db_path)
    try:
        for idx, date_key in enumerate(dates, start=1):
            conn.execute(
                """
                INSERT INTO attendance (
                    employee_id, client_id, branch_id, employee_name,
                    employee_email, date, time, action, method, source, created_at
                ) VALUES (1, 1, 1, 'Employee One', 'employee@test.local',
                    ?, '08:00', 'checkin', 'gps', 'app', ?)
                """,
                (date_key, f"{date_key} 08:00:{idx:02d}"),
            )
        conn.commit()
    finally:
        conn.close()


def _seed_second_site_employee(db_path) -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, address, is_active, created_at)
            VALUES (2, 1, 'Site B', 'Bandung', 1, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                client_id, site_id, tier, created_at
            ) VALUES (2, 'employee2@test.local', 'Employee Two', 'employee',
                'hash', 1, 1, 2, 'pro', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, client_id, site_id, created_at
            ) VALUES (2, 'EMP002', 'Employee Two', 'employee2@test.local',
                '0813', 'Bandung', 'F', 'single', 1, 1, 2, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, employee_id, client_id, site_id, shift_id,
                start_date, end_date, status, created_at
            ) VALUES (2, 2, 2, 1, 2, 9001, '2026-01-01', NULL, 'ACTIVE',
                '2026-01-01 00:00:00')
            """
        )
        conn.executemany(
            """
            INSERT INTO employee_rosters (
                employee_id, employee_user_id, assignment_id, client_id,
                site_id, shift_id, work_mode, roster_date, status, source,
                created_at
            ) VALUES (
                2, 2, 2, 1, 2, 9001, 'ONSITE', ?,
                'scheduled', 'test_fixture', '2026-01-01 00:00:00'
            )
            """,
            [(roster_date,) for roster_date in sorted({"2026-01-16", presensi._today_key()})],
        )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                id, scope_type, client_id, site_id, effective_from,
                payroll_scheme, payroll_schedule, cutoff_time, grace_minutes,
                created_at
            ) VALUES (2, 'SITE', 1, 2, '2026-01-01',
                'PRORATED_ATTENDANCE', 'MID_MONTH', '09:00', 0,
                '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name,
                employee_email, date, time, action, method, source, created_at
            ) VALUES (2, 1, 2, 'Employee Two', 'employee2@test.local',
                '2026-01-16', '08:00', 'checkin', 'gps', 'app',
                '2026-01-16 08:00:00')
            """
        )
        for table in ("sites", "users", "employees", "assignments", "employee_capability_attendance_rules"):
            conn.execute(f"UPDATE {table} SET tenant_id = ? WHERE id = 2", (TEST_TENANT_ID,))
        _apply_canonical_roster_contract(conn, 2)
        conn.commit()
    finally:
        conn.close()


def _seed_other_client_employee(db_path) -> None:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (2, 'Client B', 'Surabaya', 'hr@clientb.test', '031',
                'PIC B', 'HR', '0814', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, address, is_active, created_at)
            VALUES (3, 2, 'Site C', 'Surabaya', 1, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                client_id, site_id, tier, created_at
            ) VALUES (3, 'employee3@test.local', 'Employee Three', 'employee',
                'hash', 1, 2, 3, 'pro', '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, nik, name, email, no_hp, address, gender,
                status_nikah, is_active, client_id, site_id, created_at
            ) VALUES (3, 'EMP003', 'Employee Three', 'employee3@test.local',
                '0814', 'Surabaya', 'M', 'single', 1, 2, 3, '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, employee_user_id, client_id, site_id, start_date,
                end_date, status, created_at
            ) VALUES (3, 3, 2, 3, '2026-01-01', NULL, 'ACTIVE',
                '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                id, scope_type, client_id, site_id, effective_from,
                payroll_scheme, payroll_schedule, cutoff_time, grace_minutes,
                created_at
            ) VALUES (3, 'SITE', 2, 3, '2026-01-01',
                'PRORATED_ATTENDANCE', 'MID_MONTH', '09:00', 0,
                '2026-01-01 00:00:00')
            """
        )
        conn.execute("UPDATE clients SET tenant_id = ? WHERE id = 2", (TEST_TENANT_ID,))
        for table in ("sites", "users", "employees", "assignments", "employee_capability_attendance_rules"):
            conn.execute(f"UPDATE {table} SET tenant_id = ? WHERE id = 3", (TEST_TENANT_ID,))
        _apply_canonical_roster_contract(conn, 3)
        conn.commit()
    finally:
        conn.close()


def test_mid_month_pay_cycle_resolves_policy_period(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )

    cycle = presensi._resolve_pay_cycle("employee@test.local", "2026-02")

    assert cycle["period_start"] == "2026-01-16"
    assert cycle["period_end"] == "2026-02-15"
    assert cycle["pay_date"] == "2026-02-16"
    assert cycle["payroll_schedule"] == presensi.PAYROLL_SCHEDULE_MID_MONTH
    assert cycle["payroll_scheme"] == presensi.PAYROLL_SCHEME_PRORATED


def test_policy_resolution_uses_site_then_single_site_client_and_ignores_global(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                id, scope_type, client_id, site_id, effective_from,
                payroll_scheme, payroll_schedule, cutoff_time, grace_minutes,
                created_at
            ) VALUES (4, 'CLIENT', 1, NULL, '2026-01-01',
                'FULL_MONTHLY_DEDUCTION', 'MONTH_END', '10:00', 0,
                '2026-01-01 00:00:00')
            """
        )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                id, scope_type, client_id, site_id, effective_from,
                payroll_scheme, payroll_schedule, cutoff_time, grace_minutes,
                created_at
            ) VALUES (5, 'GLOBAL', NULL, NULL, '2026-01-01',
                'FULL_MONTHLY_DEDUCTION', 'MONTH_END', '11:00', 0,
                '2026-01-01 00:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    site_policy = presensi._resolve_attendance_policy(1, 1, None, "2026-02-01")
    assert site_policy["policy_id"] == 1
    assert site_policy["payroll_schedule"] == presensi.PAYROLL_SCHEDULE_MID_MONTH

    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute("DELETE FROM employee_capability_attendance_rules WHERE id = 1")
        conn.commit()
    finally:
        conn.close()

    client_policy = presensi._resolve_attendance_policy(1, 1, None, "2026-02-01")
    assert client_policy["policy_id"] == 4
    assert client_policy["cutoff_time"] == "10:00"

    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute("DELETE FROM employee_capability_attendance_rules WHERE id = 4")
        conn.commit()
    finally:
        conn.close()

    default_policy = presensi._resolve_attendance_policy(1, 1, None, "2026-02-01")
    assert "policy_id" not in default_policy
    assert default_policy["policy_source"] == "owner_platform_default"
    assert default_policy.get("cutoff_time") is None


def test_expired_matching_policy_returns_explicit_policy_gap(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute(
            "UPDATE employee_capability_attendance_rules SET effective_to = '2026-01-31' WHERE id = 1"
        )
        conn.commit()
    finally:
        conn.close()

    policy = presensi._resolve_attendance_policy(1, 1, None, "2026-02-01")

    assert policy["policy_source"] == "tenant_policy_gap"
    assert policy["policy_gap"] == 1
    assert policy["policy_locked"] == 0


def test_prorated_payroll_uses_only_attendance_inside_pay_cycle(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _insert_checkins(payroll_db, ["2026-01-15", "2026-01-16", "2026-02-15", "2026-02-16"])

    payroll = presensi._calculate_payroll("employee@test.local", "2026-02", 3100)

    assert payroll["period_start"] == "2026-01-16"
    assert payroll["period_end"] == "2026-02-15"
    assert payroll["working_days"] == 31
    assert payroll["attendance_days"] == 2
    assert payroll["potongan_absen"] == 0
    assert payroll["gross_salary"] == pytest.approx(200)
    assert payroll["total_gaji"] == pytest.approx(200)


def test_month_end_payroll_uses_calendar_month_window(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _insert_checkins(payroll_db, ["2026-01-31", "2026-02-01", "2026-02-28", "2026-03-01"])

    payroll = presensi._calculate_payroll("employee@test.local", "2026-02", 2800)

    assert payroll["period_start"] == "2026-02-01"
    assert payroll["period_end"] == "2026-02-28"
    assert payroll["working_days"] == 28
    assert payroll["attendance_days"] == 2
    assert payroll["gross_salary"] == pytest.approx(200)


def test_full_monthly_payroll_keeps_base_and_deducts_absence(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_FULL_MONTHLY,
    )
    _insert_checkins(payroll_db, ["2026-01-16", "2026-02-15"])

    payroll = presensi._calculate_payroll("employee@test.local", "2026-02", 3100)

    assert payroll["working_days"] == 31
    assert payroll["attendance_days"] == 2
    assert payroll["absent_days"] == 29
    assert payroll["gross_salary"] == 3100
    assert payroll["potongan_absen"] == pytest.approx(2900)
    assert payroll["total_gaji"] == pytest.approx(200)


def test_created_payroll_persists_snapshot_and_matches_list(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _insert_checkins(payroll_db, ["2026-01-16", "2026-02-15"])
    _ensure_approved_payroll_authority(payroll_db, "employee@test.local", "2026-02")

    payroll_id = presensi._create_payroll_record("employee@test.local", "2026-02", 3100)
    detail = presensi._get_payroll_by_id(payroll_id)
    rows = presensi._list_payroll_by_period("2026-02", client_id=1)

    assert detail is not None
    assert len(rows) == 1
    assert detail["period_start"] == "2026-01-16"
    assert detail["period_end"] == "2026-02-15"
    assert detail["site_id"] == 1
    assert detail["policy_id"] == 1
    assert detail["payroll_scheme"] == presensi.PAYROLL_SCHEME_PRORATED
    assert detail["calculation_version"] == presensi.PAYROLL_CALCULATION_VERSION
    assert rows[0]["site_id"] == 1
    assert rows[0]["total_gaji"] == detail["total_gaji"]


def test_legacy_payroll_null_snapshot_gets_safe_defaults(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute(
            """
            INSERT INTO payroll (
                employee_id, client_id, branch_id, employee_email, period,
                salary_base, attendance_days, absent_days, leave_days,
                total_gaji, created_at
            ) VALUES (1, 1, 1, 'employee@test.local', '2026-02',
                2800, 2, 26, 0, 200, '2026-02-28 00:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    presensi._init_db()
    detail = presensi._get_payroll_by_employee_period("employee@test.local", "2026-02")

    assert detail is not None
    assert detail["working_days"] == 28
    assert detail["calculation_version"] == "legacy"
    assert detail["site_id"] == 1


def test_employee_summary_uses_pay_cycle_metadata(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _insert_checkins(payroll_db, ["2026-01-15", "2026-01-16", "2026-02-15", "2026-02-16"])

    user = presensi.User(id=1, email="employee@test.local", role="employee", client_id=1, site_id=1)
    summary = presensi._attendance_pay_cycle_summary_for_user(user, "2026-02")

    assert summary["summary_type"] == "pay_cycle"
    assert summary["period_start"] == "2026-01-16"
    assert summary["period_end"] == "2026-02-15"
    assert summary["payroll_schedule"] == presensi.PAYROLL_SCHEDULE_MID_MONTH
    assert summary["present"] == 2


def test_client_payroll_list_defaults_to_active_site(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-payroll-list")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _seed_second_site_employee(payroll_db)
    _insert_checkins(payroll_db, ["2026-01-16"])
    _ensure_approved_payroll_authority(payroll_db, "employee@test.local", "2026-02")
    _ensure_approved_payroll_authority(payroll_db, "employee2@test.local", "2026-02")
    presensi._create_payroll_record("employee@test.local", "2026-02", 3100)
    presensi._create_payroll_record("employee2@test.local", "2026-02", 3100)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "client@test.local",
                "role": "client_admin",
                "name": "Client Admin",
                "tier": "pro",
                "client_id": 1,
                "site_id": 1,
            }

        response = client.get("/api/payroll/list?period=2026-02")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["ok"] is True
        assert [row["employee_email"] for row in payload["data"]] == ["employee@test.local"]

        filtered = client.get("/api/payroll/list?period=2026-02&site_id=2")
        assert filtered.status_code == 403

        schedule_filtered = client.get(
            "/api/payroll/list?period=2026-02&payroll_schedule=MONTH_END"
        )
        assert schedule_filtered.status_code == 200
        assert schedule_filtered.get_json()["data"] == []


def test_attendance_report_accepts_site_id_and_exposes_site_id(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-attendance-report-site")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _seed_second_site_employee(payroll_db)
    _insert_checkins(payroll_db, ["2026-01-16"])

    direct_rows = presensi._generate_attendance_report("2026-01-16", "2026-01-16", client_id=1, site_id=2)
    assert [row["employee_email"] for row in direct_rows] == ["employee2@test.local"]
    assert direct_rows[0]["site_id"] == 2

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
            }

        response = client.get(
            "/api/reports/attendance?start_date=2026-01-16&end_date=2026-01-16&client_id=1&site_id=2"
        )
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["ok"] is True
        assert [row["employee_email"] for row in payload["data"]] == ["employee2@test.local"]
        assert payload["data"][0]["site_id"] == 2


def test_attendance_checkin_checkout_regression(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-attendance-flow")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute("UPDATE sites SET latitude = 0, longitude = 0, radius_meters = 100 WHERE id = 1")
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
            sess["user"] = {
                "id": 1,
                "email": "employee@test.local",
                "role": "employee",
                "name": "Employee One",
                "tier": "pro",
                "client_id": 1,
                "site_id": 1,
            }

        form = {
            "csrf_token": "csrf-test-token",
            "method": "gps",
            "lat": "0",
            "lng": "0",
            "accuracy": "25",
            "device_time": "2026-01-01T08:00:00+00:00",
        }
        proof = client.get("/api/attendance/proof?action=checkin&method=gps")
        assert proof.status_code == 200
        form["attendance_proof"] = proof.get_json()["data"]["attendance_proof"]
        checkin = client.post("/api/attendance/checkin", data=form)
        assert checkin.status_code == 200
        assert checkin.get_json()["data"]["action"] == "checkin"

        proof = client.get("/api/attendance/proof?action=checkout&method=gps")
        assert proof.status_code == 200
        form["attendance_proof"] = proof.get_json()["data"]["attendance_proof"]
        checkout = client.post("/api/attendance/checkout", data=form)
        assert checkout.status_code == 200
        assert checkout.get_json()["data"]["action"] == "checkout"


def test_attendance_gps_requires_signed_proof(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-attendance-proof")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute("UPDATE sites SET latitude = 0, longitude = 0, radius_meters = 100 WHERE id = 1")
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
            sess["user"] = {
                "id": 1,
                "email": "employee@test.local",
                "role": "employee",
                "name": "Employee One",
                "tier": "pro",
                "client_id": 1,
                "site_id": 1,
            }
        response = client.post(
            "/api/attendance/checkin",
            data={"csrf_token": "csrf-test-token", "method": "gps", "lat": "0", "lng": "0"},
        )
        assert response.status_code == 400
        assert "Bukti presensi" in response.get_json()["message"]


def test_attendance_selfie_hash_duplicate_and_gps_integrity_flags(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    conn = sqlite3.connect(payroll_db)
    previous_ts = (datetime.now() - timedelta(minutes=5)).strftime("%Y-%m-%d %H:%M:%S")
    try:
        conn.execute("UPDATE sites SET latitude = 0, longitude = 0, radius_meters = 20000000 WHERE id = 1")
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, source, lat, lng, created_at
            ) VALUES (1, 1, 1, 'Employee One', 'employee@test.local',
                '2026-01-01', '08:00', 'checkin', 'gps', 'app', 0, 0,
                ?)
            """,
            (previous_ts,),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, source, selfie_sha256, created_at
            ) VALUES (1, 1, 1, 'Employee One', 'employee@test.local',
                '2026-01-02', '08:00', 'checkin', 'gps_selfie', 'app',
                'abc123', '2026-01-02 08:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    record = presensi._create_attendance_record(
        employee={"id": 1, "name": "Employee One"},
        employee_email="employee@test.local",
        action="checkout",
        method="gps_selfie",
        device_time="1999-01-01T00:00:00Z",
        source="app",
        selfie_path="uploads/attendance/test.jpg",
        assignment={"id": 1, "client_id": 1, "site_id": 1},
        site={"id": 1, "client_id": 1, "latitude": 1, "longitude": 1, "radius_meters": 20000000},
        policy={"policy_id": 1, "allow_gps": 1, "require_selfie": 1},
        accuracy="300",
        lat=1,
        lng=1,
        selfie_sha256="abc123",
        selfie_capture_mode="file_input_capture_hint",
        selfie_captured_at=datetime.now().isoformat(),
    )

    conn = sqlite3.connect(payroll_db)
    try:
        row = conn.execute(
            """
            SELECT selfie_sha256, selfie_duplicate_flag, selfie_duplicate_scope,
                   gps_accuracy_m, poor_accuracy_flag, device_time_skew_flag,
                   impossible_travel_flag, suspicious_speed_kmh,
                   selfie_capture_mode, gallery_selfie_fallback_flag,
                   risk_score, risk_level, risk_flags_json
            FROM attendance
            WHERE id = ?
            """,
            (record["id"],),
        ).fetchone()
    finally:
        conn.close()
    assert row[0] == "abc123"
    assert row[1] == 1
    assert row[2] == "same_employee"
    assert row[3] == 300
    assert row[4] == 1
    assert row[5] == 1
    assert row[6] == 1
    assert row[7] > 120
    assert row[8] == "file_input_capture_hint"
    assert row[9] == 1
    assert row[10] >= 60
    assert row[11] == "high"
    risk_codes = {flag["code"] for flag in json.loads(row[12])}
    assert {
        "poor_gps_accuracy",
        "device_time_skew",
        "impossible_travel",
        "duplicate_selfie_same_employee",
        "gallery_selfie_fallback",
    }.issubset(risk_codes)


def test_attendance_device_binding_flags_new_and_shared_devices(payroll_db):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _seed_second_site_employee(payroll_db)
    device_meta = json.dumps(
        {
            "platform": "Win32",
            "timezone": "Asia/Jakarta",
            "language": "id-ID",
            "screen_bucket": "desktop",
            "app_mode": "web",
        }
    )

    first = presensi._create_attendance_record(
        employee={"id": 1, "name": "Employee One"},
        employee_email="employee@test.local",
        action="checkin",
        method="gps",
        device_time=datetime.now().isoformat(),
        source="app",
        assignment={"id": 1, "client_id": 1, "site_id": 1},
        site={"id": 1, "client_id": 1, "latitude": 0, "longitude": 0, "radius_meters": 100},
        policy={"policy_id": 1, "allow_gps": 1},
        accuracy="20",
        lat=0,
        lng=0,
        employee_user_id=1,
        device_meta_json=device_meta,
    )
    repeat = presensi._create_attendance_record(
        employee={"id": 1, "name": "Employee One"},
        employee_email="employee@test.local",
        action="checkout",
        method="gps",
        device_time=datetime.now().isoformat(),
        source="app",
        assignment={"id": 1, "client_id": 1, "site_id": 1},
        site={"id": 1, "client_id": 1, "latitude": 0, "longitude": 0, "radius_meters": 100},
        policy={"policy_id": 1, "allow_gps": 1},
        accuracy="20",
        lat=0,
        lng=0,
        employee_user_id=1,
        device_meta_json=device_meta,
    )
    shared = presensi._create_attendance_record(
        employee={"id": 2, "name": "Employee Two"},
        employee_email="employee2@test.local",
        action="checkout",
        method="gps",
        device_time=datetime.now().isoformat(),
        source="app",
        assignment={"id": 2, "client_id": 1, "site_id": 2},
        site={"id": 2, "client_id": 1, "latitude": 0, "longitude": 0, "radius_meters": 100},
        policy={"policy_id": 2, "allow_gps": 1},
        accuracy="20",
        lat=0,
        lng=0,
        employee_user_id=2,
        device_meta_json=device_meta,
    )

    conn = sqlite3.connect(payroll_db)
    try:
        device_count = conn.execute("SELECT COUNT(*) FROM attendance_devices").fetchone()[0]
        rows = conn.execute(
            """
            SELECT new_device_flag, device_shared_flag, risk_score, risk_level, risk_flags_json
            FROM attendance
            WHERE id IN (?, ?, ?)
            ORDER BY id
            """,
            (first["id"], repeat["id"], shared["id"]),
        ).fetchall()
    finally:
        conn.close()

    assert device_count == 2
    assert rows[0][0] == 1
    assert rows[0][1] == 0
    assert rows[1][0] == 0
    assert rows[1][1] == 0
    assert rows[2][0] == 1
    assert rows[2][1] == 1
    assert rows[2][2] >= 60
    assert rows[2][3] == "high"
    shared_codes = {flag["code"] for flag in json.loads(rows[2][4])}
    assert {"new_device", "device_shared"}.issubset(shared_codes)


def test_attendance_forensic_export_and_face_match_reference_hash(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-forensic-attendance")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    static_dir = Path(presensi.__file__).resolve().parent / "static"
    reference_rel = "uploads/test_face/reference-exact.jpg"
    attendance_rel = "uploads/attendance/test-face-exact.jpg"
    reference_path = static_dir / reference_rel
    attendance_path = static_dir / attendance_rel
    content = b"phase8-reference-face-bytes"
    reference_path.parent.mkdir(parents=True, exist_ok=True)
    attendance_path.parent.mkdir(parents=True, exist_ok=True)
    reference_path.write_bytes(content)
    attendance_path.write_bytes(content)
    selfie_sha = hashlib.sha256(content).hexdigest()

    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute("UPDATE users SET selfie_path = ? WHERE id = 1", (reference_rel,))
        conn.commit()
    finally:
        conn.close()

    try:
        record = presensi._create_attendance_record(
            employee={"id": 1, "name": "Employee One"},
            employee_email="employee@test.local",
            action="checkin",
            method="gps_selfie",
            device_time=datetime.now().isoformat(),
            source="app",
            selfie_path=attendance_rel,
            assignment={"id": 1, "client_id": 1, "site_id": 1},
            site={"id": 1, "client_id": 1, "latitude": 0, "longitude": 0, "radius_meters": 100},
            policy={"policy_id": 1, "allow_gps": 1, "require_selfie": 1},
            accuracy="20",
            lat=0,
            lng=0,
            selfie_sha256=selfie_sha,
            selfie_capture_mode="live_capture",
            selfie_captured_at=datetime.now().isoformat(),
        )

        conn = sqlite3.connect(payroll_db)
        try:
            row = conn.execute(
                """
                SELECT face_match_status, face_match_score, face_match_reason
                FROM attendance
                WHERE id = ?
                """,
                (record["id"],),
            ).fetchone()
        finally:
            conn.close()

        assert row[0] == "match"
        assert row[1] == 100
        assert row[2] == "exact_reference_hash"

        live_rows = presensi._attendance_live(
            allowed_emails={"employee@test.local"},
            date_from=record["date"],
            date_to=record["date"],
        )
        assert live_rows[0]["forensic_id"] == record["id"]
        assert live_rows[0]["face_match_status"] == "match"

        flask_app = presensi.create_app()
        flask_app.config.update(TESTING=True)
        with flask_app.test_client() as client:
            with client.session_transaction() as sess:
                sess["user"] = {
                    "id": 0,
                    "email": "admin@test.local",
                    "role": "hr_superadmin",
                    "name": "Admin",
                    "tier": "pro",
                }
            detail = client.get(f"/api/attendance/forensic/{record['id']}")
            assert detail.status_code == 200
            detail_data = detail.get_json()["data"]
            assert detail_data["selfie"]["face_match_status"] == "match"
            assert detail_data["selfie"]["selfie_sha256"] == selfie_sha

            csv_response = client.get(
                f"/dashboard/admin/attendance/csv?site_id=1&from={record['date']}&to={record['date']}"
            )
            assert csv_response.status_code == 200
            csv_text = csv_response.get_data(as_text=True)
            assert "Face Match Status" in csv_text.splitlines()[0]
            assert selfie_sha in csv_text
    finally:
        for path in (reference_path, attendance_path):
            if path.exists():
                path.unlink()


def test_attendance_policy_requires_review_and_human_review_endpoint(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-attendance-review")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    record = presensi._create_attendance_record(
        employee={"id": 1, "name": "Employee One"},
        employee_email="employee@test.local",
        action="checkin",
        method="gps",
        device_time="1999-01-01T00:00:00Z",
        source="app",
        assignment={"id": 1, "client_id": 1, "site_id": 1},
        site={"id": 1, "client_id": 1, "latitude": 0, "longitude": 0, "radius_meters": 100},
        policy={
            "policy_id": 1,
            "allow_gps": 1,
            "gps_accuracy_warning_m": 50,
            "gps_accuracy_high_risk_m": 100,
            "high_risk_behavior": "require_review",
        },
        accuracy="500",
        lat=0,
        lng=0,
    )

    assert record["review_status"] == "pending_review"
    assert record["high_risk_action"] == "require_review"

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
            }
        response = client.post(
            f"/api/attendance/forensic/{record['id']}/review",
            json={
                "csrf_token": "csrf-test-token",
                "status": "valid",
                "note": "GPS buruk tapi diverifikasi supervisor.",
            },
        )
        assert response.status_code == 200
        payload = response.get_json()["data"]
        assert payload["review"]["status"] == "reviewed_valid"
        assert payload["review"]["reviewed_by_email"] == "admin@test.local"

    conn = sqlite3.connect(payroll_db)
    try:
        row = conn.execute(
            "SELECT review_status, review_note, reviewed_by_email FROM attendance WHERE id = ?",
            (record["id"],),
        ).fetchone()
    finally:
        conn.close()
    assert row[0] == "reviewed_valid"
    assert "diverifikasi" in row[1]
    assert row[2] == "admin@test.local"


def test_advanced_reporting_endpoints_return_analytics(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-advanced-reporting")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MONTH_END,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _insert_checkins(payroll_db, ["2026-01-16", "2026-01-17"])
    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute("UPDATE sites SET latitude = 0, longitude = 0, radius_meters = 100 WHERE id = 1")
        conn.execute(
            """
            UPDATE attendance
            SET time = '10:00', late_flag = 1, lat = 0.01, lng = 0.01,
                gps_distance_m = 1572, inside_radius_flag = 0,
                near_radius_flag = 0, suspicious_location_flag = 1,
                risk_score = 65, risk_level = 'high', risk_flags_json = ?
            WHERE date = '2026-01-17'
            """,
            (
                json.dumps(
                    [
                        {
                            "code": "device_shared",
                            "points": 50,
                            "severity": "high",
                            "message": "Device pernah dipakai akun lain.",
                        }
                    ]
                ),
            ),
        )
        conn.execute(
            """
            INSERT INTO attendance (
                employee_id, client_id, branch_id, employee_name,
                employee_email, date, time, action, method, source, created_at
            ) VALUES (1, 1, 1, 'Employee One', 'employee@test.local',
                '2026-01-16', '08:03', 'checkout', 'gps', 'app',
                '2026-01-16 08:03:00')
            """
        )
        conn.execute(
            """
            INSERT INTO leave_requests (
                employee_id, employee_user_id, assignment_id, employee_email,
                client_id, site_id, client_id_snapshot, site_id_snapshot, branch_id,
                leave_type, date_from, date_to, reason, status, created_at
            ) VALUES (1, 1, 1, 'employee@test.local', 1, 1, 1, 1, 1,
                'izin', '2026-01-18', '2026-01-18', 'Family', 'approved',
                '2026-01-17 12:00:00')
            """
        )
        conn.execute("UPDATE clients SET addons = ? WHERE id = 1", ('["reporting_advanced"]',))
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                client_id, site_id, tier, created_at
            ) VALUES (2, 'client@test.local', 'Client Admin', 'client_admin',
                'hash', 1, 1, 1, 'pro', '2026-01-01 00:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()
    presensi._set_global_addons([presensi.ADDON_REPORTING_ADVANCED])

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "name": "Admin",
                "tier": "pro",
            }
        query = "start_date=2026-01-16&end_date=2026-01-18&client_id=1"
        summary = client.get(f"/api/report/attendance/summary?{query}")
        assert summary.status_code == 200
        assert summary.get_json()["data"]["late_count"] == 1

        by_employee = client.get(f"/api/report/attendance/by-employee?{query}")
        assert by_employee.status_code == 200
        employee_rows = by_employee.get_json()["data"]
        assert employee_rows[0]["late_count"] == 1

        leave_pattern = client.get(f"/api/report/leave/pattern?{query}")
        assert leave_pattern.status_code == 200
        assert leave_pattern.get_json()["data"]["by_type"] == [{"total": 1, "type": "izin"}]

        geo_anomaly = client.get(f"/api/report/geo/anomaly?{query}")
        assert geo_anomaly.status_code == 200
        assert geo_anomaly.get_json()["data"][0]["reason"] == "outside_radius"

        anomaly = client.get(f"/api/report/anomaly?{query}")
        assert anomaly.status_code == 200
        anomaly_data = anomaly.get_json()["data"]
        assert anomaly_data["summary"]["rules"]["short_session"] == 1
        assert anomaly_data["summary"]["rules"]["outside_radius"] == 1
        assert anomaly_data["summary"]["rules"]["device_shared"] == 1
        assert anomaly_data["risk_scores"][0]["risk_score"] >= 60

        performance = client.get(f"/api/report/client/performance?{query}")
        assert performance.status_code == 200
        performance_row = performance.get_json()["data"][0]
        assert performance_row["client_name"] == "Client A"
        assert "compliance_score" in performance_row

        paged_performance = client.get(f"/api/report/client/performance?{query}&limit=1&offset=0")
        assert paged_performance.status_code == 200
        assert paged_performance.get_json()["pagination"]["limit"] == 1

        bad_pagination = client.get(f"/api/report/client/performance?{query}&limit=9999")
        assert bad_pagination.status_code == 400

        export = client.get(f"/api/report/export?{query}&report_type=client_performance&format=csv")
        assert export.status_code == 200
        assert export.mimetype == "text/csv"
        assert b"compliance_score" in export.data

        monkeypatch.setattr(presensi, "REPORT_EXPORT_MAX_ROWS", 0)
        limited_export = client.get(f"/api/report/export?{query}&report_type=client_performance&format=csv")
        assert limited_export.status_code == 400
        monkeypatch.setattr(presensi, "REPORT_EXPORT_MAX_ROWS", 5000)

        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
        schedule = client.post(
            "/api/report/schedule",
            json={
                "csrf_token": "csrf-test-token",
                "report_type": "client_performance",
                "frequency": "weekly",
                "format": "csv",
                "start_date": "2026-01-16",
                "end_date": "2026-01-18",
                "client_id": 1,
            },
        )
        assert schedule.status_code == 200
        assert schedule.get_json()["data"]["status"] == "active"

        custom = client.post(
            "/api/report/custom",
            json={
                "csrf_token": "csrf-test-token",
                "start_date": "2026-01-16",
                "end_date": "2026-01-18",
                "client_id": 1,
                "metrics": ["present", "late_count", "attendance_rate"],
                "dimensions": ["date", "client"],
                "template_name": "Daily client attendance",
                "save_template": True,
            },
        )
        assert custom.status_code == 200
        custom_payload = custom.get_json()
        assert custom_payload["template"]["name"] == "Daily client attendance"
        assert custom_payload["data"]["rows"][0]["client"] == "Client A"
        assert "attendance_rate" in custom_payload["data"]["rows"][0]

        templates = client.get("/api/report/templates")
        assert templates.status_code == 200
        assert templates.get_json()["data"][0]["name"] == "Daily client attendance"

        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 2,
                "email": "client@test.local",
                "role": "client_admin",
                "name": "Client Admin",
                "tier": "pro",
                "client_id": 1,
            }
        scoped = client.get("/api/report/client/performance?start_date=2026-01-16&end_date=2026-01-18&client_id=2")
        assert scoped.status_code == 403


def test_approved_payroll_is_immutable_for_regenerate_and_adjustment(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-payroll-immutable")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    conn = sqlite3.connect(payroll_db)
    try:
        conn.execute("UPDATE clients SET addons = ? WHERE id = 1", ('["payroll_plus"]',))
        conn.commit()
    finally:
        conn.close()
    _insert_checkins(payroll_db, ["2026-01-16"])
    _ensure_approved_payroll_authority(payroll_db, "employee@test.local", "2026-02")
    payroll_id = presensi._create_payroll_record("employee@test.local", "2026-02", 3100)
    presensi._approve_payroll_record(
        payroll_id,
        presensi.User(id=99, email="admin@test.local", role="hr_superadmin", tier="pro"),
    )

    with pytest.raises(ValueError, match="approved"):
        presensi._create_payroll_record("employee@test.local", "2026-02", 9999)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
            sess["user"] = {
                "id": 0,
                "email": "client@test.local",
                "role": "client_admin",
                "name": "Client Admin",
                "tier": "pro",
                "client_id": 1,
                "site_id": 1,
            }

        response = client.post(
            f"/api/payroll/{payroll_id}/update",
            json={"potongan_lain": 10, "tunjangan": 0},
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert response.status_code == 400
        assert "approved" in response.get_json()["message"].lower()


def test_payroll_profile_save_and_generate_refreshes_defaults(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-payroll-profile")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _insert_checkins(payroll_db, ["2026-01-16"])
    _ensure_approved_payroll_authority(payroll_db, "employee@test.local", "2026-02")
    presensi._set_app_setting(
        "payroll_bpjs_rates",
        {
            "employee": {"kesehatan": 0.1, "jht": 0, "jp": 0},
            "company": {"kesehatan": 0, "jht": 0, "jp": 0, "jkk": 0, "jkm": 0.2},
        },
    )

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["csrf_token"] = "csrf-test-token"
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "tenant_id": TEST_TENANT_ID,
                "name": "Admin",
                "tier": "pro",
            }

        saved = client.post(
            "/api/payroll/profile",
            json={
                "employee_email": "employee@test.local",
                "salary_base": 4500,
                "potongan_telat_rate": 25,
                "potongan_absen_rate": 75,
                "tax_status": "TK0",
                "bpjs_enabled": True,
                "allowances": {"jabatan": 300, "transport": 200, "makan": 100},
                "deductions": {"loan": 40, "penalty": 10},
            },
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert saved.status_code == 200
        saved_payload = saved.get_json()["data"]
        assert saved_payload["salary_base"] == 4500
        assert saved_payload["tax_status"] == "TK0"
        assert saved_payload["bpjs_enabled"] is True
        assert saved_payload["tunjangan"] == 600
        assert saved_payload["potongan_lain"] == 50
        assert saved_payload["allowances"]["transport"] == 200
        assert saved_payload["deductions"]["loan"] == 40

        loaded = client.get("/api/payroll/profile?employee_email=employee@test.local")
        assert loaded.status_code == 200
        assert loaded.get_json()["data"]["potongan_telat_rate"] == 25

        generated = client.post(
            "/api/payroll/generate",
            json={
                "employee_email": "employee@test.local",
                "period": "2026-02",
                "salary_base": 5100,
                "potongan_telat_rate": 30,
                "potongan_absen_rate": 80,
            },
            headers={"X-CSRF-Token": "csrf-test-token"},
        )
        assert generated.status_code == 200
        generated_payload = generated.get_json()["data"]
        assert generated_payload["tunjangan"] == 600
        assert generated_payload["potongan_lain"] == 50
        assert generated_payload["breakdown"]["allowances"]["items"]["jabatan"] == 300
        assert generated_payload["breakdown"]["deductions"]["custom"]["items"]["penalty"] == 10
        bpjs = generated_payload["breakdown"]["bpjs"]
        expected_gross = float(generated_payload["gross_salary"])
        assert generated_payload["payroll_mode"] == presensi.PAYROLL_MODE_ADVANCED
        assert bpjs["enabled"] is True
        assert bpjs["employee_total"] == pytest.approx(expected_gross * 0.1)
        assert bpjs["company_total"] == pytest.approx(expected_gross * 0.2)
        assert presensi.loads_breakdown(generated_payload["bpjs_json"])["employee_total"] == pytest.approx(
            expected_gross * 0.1
        )
        assert generated_payload["total_gaji"] == pytest.approx(
            expected_gross + 600 - 50 - bpjs["employee_total"]
        )
        payroll_list = client.get("/api/payroll/list?period=2026-02")
        assert payroll_list.status_code == 200
        assert [row["employee_email"] for row in payroll_list.get_json()["data"]] == ["employee@test.local"]

        refreshed = client.get("/api/payroll/profile?employee_email=employee@test.local")
        refreshed_payload = refreshed.get_json()["data"]
        assert refreshed_payload["salary_base"] == 5100
        assert refreshed_payload["potongan_telat_rate"] == 30
        assert refreshed_payload["potongan_absen_rate"] == 80


def test_advanced_payroll_generates_tax_thr_overtime_snapshots(payroll_db, monkeypatch):
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_FULL_MONTHLY,
    )

    monkeypatch.setattr(
        presensi,
        "_calculate_attendance_summary_by_cycle",
        lambda *args, **kwargs: {
            "attendance_days": 20,
            "late_days": 0,
            "absent_days": 0,
            "leave_days": 0,
            "working_days": 20,
            "period_start": "2026-01-16",
            "period_end": "2026-02-15",
        },
    )
    presensi._upsert_payroll_profile_for_employee(
        "employee@test.local",
        salary_base=120000000,
        tax_status="K0",
        bpjs_enabled=True,
        bpjs_kesehatan_enabled=True,
        bpjs_tk_enabled=True,
        overtime_rate=100000,
        thr_base_multiplier=1,
        allowances={"jabatan": 2000000},
        deductions={"loan": 500000},
    )
    _ensure_approved_payroll_authority(payroll_db, "employee@test.local", "2026-02")
    monkeypatch.setattr(
        presensi,
        "_approved_overtime_for_timesheet",
        lambda *_args, **_kwargs: {
            "items": [{"id": 81001, "overtime_calculation_id": 82001}],
            "approved_minutes": 600,
            "estimated_amount": 2_000_000,
        },
    )

    payroll_id = presensi._create_payroll_record(
        "employee@test.local",
        "2026-02",
        120000000,
        potongan_telat_rate=0,
        potongan_absen_rate=0,
        advanced_config={
            "is_thr_period": True,
            "tenure_months": 6,
            "overtime_hours": 10,
            "overtime_multiplier": 2,
        },
    )

    record = presensi._get_payroll_by_id(payroll_id)
    breakdown = record["breakdown"]
    assert record["payroll_mode"] == presensi.PAYROLL_MODE_ADVANCED
    assert breakdown["thr"]["amount"] == pytest.approx(60000000)
    assert breakdown["overtime"]["amount"] == pytest.approx(2000000)
    assert breakdown["tax"]["enabled"] is True
    assert breakdown["tax"]["monthly_tax"] > 0
    assert breakdown["bpjs"]["employee_total"] > 0
    assert presensi.loads_breakdown(record["tax_json"])["monthly_tax"] == pytest.approx(
        breakdown["tax"]["monthly_tax"]
    )
    assert presensi.loads_breakdown(record["thr_json"])["amount"] == pytest.approx(60000000)
    assert presensi.loads_breakdown(record["overtime_json"])["amount"] == pytest.approx(2000000)
    assert record["total_gaji"] == pytest.approx(breakdown["net"])


def test_client_admin_cannot_access_other_client_payroll(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-payroll-scope")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _seed_other_client_employee(payroll_db)
    _ensure_approved_payroll_authority(payroll_db, "employee3@test.local", "2026-02")
    payroll_id = presensi._create_payroll_record("employee3@test.local", "2026-02", 3100)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "client@test.local",
                "role": "client_admin",
                "name": "Client Admin",
                "tier": "pro",
                "client_id": 1,
                "site_id": 1,
            }

        detail = client.get(f"/api/payroll/{payroll_id}")
        assert detail.status_code == 403

        listing = client.get("/api/payroll/list?period=2026-02")
        assert listing.status_code == 200
        payload = listing.get_json()
        assert {row["employee_email"] for row in payload["data"]} == set()


def test_admin_can_filter_payroll_by_client(payroll_db, monkeypatch):
    monkeypatch.setenv("FLASK_SECRET", "test-secret-for-admin-client-filter")
    _seed_employee_policy(
        payroll_db,
        schedule=presensi.PAYROLL_SCHEDULE_MID_MONTH,
        scheme=presensi.PAYROLL_SCHEME_PRORATED,
    )
    _seed_other_client_employee(payroll_db)
    _ensure_approved_payroll_authority(payroll_db, "employee@test.local", "2026-02")
    _ensure_approved_payroll_authority(payroll_db, "employee3@test.local", "2026-02")
    presensi._create_payroll_record("employee@test.local", "2026-02", 3100)
    presensi._create_payroll_record("employee3@test.local", "2026-02", 3100)

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        with client.session_transaction() as sess:
            sess["user"] = {
                "id": 0,
                "email": "admin@test.local",
                "role": "hr_superadmin",
                "tenant_id": TEST_TENANT_ID,
                "name": "Admin",
                "tier": "pro",
            }

        response = client.get("/api/payroll/list?period=2026-02&client_id=2")
        assert response.status_code == 200
        payload = response.get_json()
        assert payload["ok"] is True
        assert [row["employee_email"] for row in payload["data"]] == ["employee3@test.local"]
