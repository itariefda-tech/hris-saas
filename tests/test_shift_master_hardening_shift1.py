import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from werkzeug.datastructures import MultiDict

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def shift1_db(tmp_path, monkeypatch):
    db_path = tmp_path / "shift1.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-shift1")
    presensi._init_db()
    conn = presensi._db_connect()
    presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
    conn.commit()
    conn.close()
    tenant_a = presensi._provision_tenant(
        "Shift Tenant A",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="shift-tenant-a",
    )
    tenant_b = presensi._provision_tenant(
        "Shift Tenant B",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="shift-tenant-b",
    )
    presensi._activate_tenant_subscription(
        tenant_a,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        source="test",
    )
    presensi._activate_tenant_subscription(
        tenant_b,
        presensi.SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE,
        source="test",
    )
    conn = sqlite3.connect(db_path)
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES
                (9101, ?, 'Shift Client A', 'Jakarta', 'client.a@test.local',
                 '021', 'PIC A', 'Ops', '0811', ?),
                (9201, ?, 'Shift Client B', 'Bandung', 'client.b@test.local',
                 '022', 'PIC B', 'Ops', '0822', ?)
            """,
            (tenant_a, presensi._now_ts(), tenant_b, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, is_active, created_at)
            VALUES
                (9101, ?, 9101, 'Shift Site A', 1, ?),
                (9201, ?, 9201, 'Shift Site B', 1, ?)
            """,
            (tenant_a, presensi._now_ts(), tenant_b, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO users (
                id, tenant_id, email, name, role, password_hash,
                is_active, tier, created_at
            ) VALUES
                (9101, ?, 'shift.admin.a@test.local', 'Shift Admin A',
                 'hr_superadmin', 'hash', 1, 'enterprise', ?),
                (9201, ?, 'shift.admin.b@test.local', 'Shift Admin B',
                 'hr_superadmin', 'hash', 1, 'enterprise', ?),
                (9102, ?, 'shift.worker.a@test.local', 'Shift Worker A',
                 'employee', 'hash', 1, 'enterprise', ?)
            """,
            (
                tenant_a,
                presensi._now_ts(),
                tenant_b,
                presensi._now_ts(),
                tenant_a,
                presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()
    return {"path": db_path, "tenant_a": tenant_a, "tenant_b": tenant_b}


def _create_day_shift(tenant_id, name="Day Shift", *, active=1, actor_user_id=None):
    return presensi._create_shift(
        name,
        "08:00",
        "17:00",
        10,
        tenant_id=tenant_id,
        minimum_work_minutes=480,
        is_active=active,
        actor_user_id=actor_user_id,
    )


def _session_admin(client, *, tenant_id):
    with client.session_transaction() as sess:
        sess["user"] = {
            "id": 9101,
            "email": "shift.admin.a@test.local",
            "role": "hr_superadmin",
            "name": "Shift Admin A",
            "tier": "enterprise",
            "tenant_id": tenant_id,
        }
        sess["csrf_token"] = "csrf-shift1"


def test_shift1_code_is_unique_per_tenant_and_index_exists(shift1_db):
    tenant_a = shift1_db["tenant_a"]
    tenant_b = shift1_db["tenant_b"]
    first_id = _create_day_shift(tenant_a, "Office Normal")

    with pytest.raises(ValueError, match="Kode shift sudah digunakan"):
        _create_day_shift(tenant_a, "Office Normal")

    other_tenant_id = _create_day_shift(tenant_b, "Office Normal")
    assert first_id != other_tenant_id

    conn = sqlite3.connect(shift1_db["path"])
    try:
        indexes = {
            row[1]: bool(row[2])
            for row in conn.execute("PRAGMA index_list(shifts)").fetchall()
        }
    finally:
        conn.close()
    assert indexes["idx_shifts_tenant_code_unique"] is True


@pytest.mark.parametrize(
    ("form", "message"),
    [
        (
            {
                "name": "Zero Duration",
                "start_time": "08:00",
                "end_time": "08:00",
                "is_active": "1",
            },
            "tidak boleh sama",
        ),
        (
            {
                "name": "Negative Grace",
                "start_time": "08:00",
                "end_time": "17:00",
                "grace_minutes": "-1",
                "is_active": "1",
            },
            "tidak boleh negatif",
        ),
        (
            {
                "name": "Impossible Minimum",
                "start_time": "08:00",
                "end_time": "12:00",
                "minimum_work_minutes": "300",
                "is_active": "1",
            },
            "melebihi durasi shift",
        ),
    ],
)
def test_shift1_form_validation_rejects_invalid_values(form, message):
    payload, error = presensi._shift_payload_from_form(MultiDict(form), tenant_id=1)
    assert payload is None
    assert message in error


def test_shift1_overnight_is_derived_and_off_day_rules_are_normalized():
    payload, error = presensi._shift_payload_from_form(
        MultiDict(
            {
                "name": "Night Ops",
                "start_time": "22:00",
                "end_time": "06:00",
                "grace_minutes": "15",
                "minimum_work_minutes": "420",
                "is_active": "1",
            }
        ),
        tenant_id=1,
    )
    assert error is None
    assert payload["is_overnight"] == 1

    off_payload, off_error = presensi._shift_payload_from_form(
        MultiDict(
            {
                "name": "Rest Day",
                "grace_minutes": "30",
                "minimum_work_minutes": "300",
                "is_off_day": "1",
                "is_active": "1",
            }
        ),
        tenant_id=1,
    )
    assert off_error is None
    assert off_payload["start_time"] == "00:00"
    assert off_payload["end_time"] == "00:00"
    assert off_payload["grace_minutes"] == 0
    assert off_payload["minimum_work_minutes"] == 0


def test_shift1_inactive_shift_is_kept_in_master_but_removed_from_operational_sources(shift1_db):
    tenant_id = shift1_db["tenant_a"]
    active_id = _create_day_shift(tenant_id, "Active Shift")
    inactive_id = _create_day_shift(tenant_id, "Inactive Shift", active=0)

    all_ids = {
        row["id"]
        for row in presensi._list_shifts(tenant_id, include_global=True)
    }
    active_ids = {
        row["id"]
        for row in presensi._list_shifts(
            tenant_id,
            include_global=True,
            active_only=True,
        )
    }
    assert {active_id, inactive_id} <= all_ids
    assert active_id in active_ids
    assert inactive_id not in active_ids
    assert presensi._site_shift_available(9101, active_id, tenant_id=tenant_id)
    assert not presensi._site_shift_available(9101, inactive_id, tenant_id=tenant_id)


def test_shift1_update_rejects_cross_tenant_and_records_actor(shift1_db):
    tenant_a = shift1_db["tenant_a"]
    tenant_b = shift1_db["tenant_b"]
    shift_id = _create_day_shift(
        tenant_b,
        "Tenant B Shift",
        actor_user_id=9201,
    )

    with pytest.raises(ValueError, match="tidak berada dalam tenant Anda"):
        presensi._update_shift(
            shift_id,
            "Hijacked Shift",
            "07:00",
            "16:00",
            10,
            tenant_id=tenant_a,
            code="HIJACKED_SHIFT",
            minimum_work_minutes=480,
            is_active=1,
            actor_user_id=9101,
        )

    presensi._update_shift(
        shift_id,
        "Tenant B Updated",
        "07:00",
        "16:00",
        10,
        tenant_id=tenant_b,
        minimum_work_minutes=480,
        is_active=1,
        actor_user_id=9201,
    )
    conn = sqlite3.connect(shift1_db["path"])
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute(
            "SELECT name, created_by_user_id, updated_by_user_id FROM shifts WHERE id = ?",
            (shift_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row["name"] == "Tenant B Updated"
    assert row["created_by_user_id"] == 9201
    assert row["updated_by_user_id"] == 9201


def test_shift1_cross_tenant_update_route_does_not_mutate_foreign_shift(shift1_db):
    shift_id = _create_day_shift(shift1_db["tenant_b"], "Protected Tenant B")
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_admin(client, tenant_id=shift1_db["tenant_a"])
        response = client.post(
            f"/dashboard/admin/settings/shift-workmode/shifts/{shift_id}/update",
            data={
                "csrf_token": "csrf-shift1",
                "name": "Route Hijack",
                "start_time": "08:00",
                "end_time": "17:00",
                "grace_minutes": "10",
                "minimum_work_minutes": "480",
                "is_active": "1",
            },
        )
    assert response.status_code == 302
    conn = sqlite3.connect(shift1_db["path"])
    try:
        name = conn.execute(
            "SELECT name FROM shifts WHERE id = ?",
            (shift_id,),
        ).fetchone()[0]
    finally:
        conn.close()
    assert name == "Protected Tenant B"


def test_shift1_delete_blocks_current_roster_but_preserves_historical_shift(shift1_db):
    tenant_id = shift1_db["tenant_a"]
    referenced_id = _create_day_shift(tenant_id, "Referenced Shift")
    historical_id = _create_day_shift(tenant_id, "Historical Shift")
    today = date.fromisoformat(presensi._today_key())
    conn = sqlite3.connect(shift1_db["path"])
    try:
        conn.execute(
            """
            INSERT INTO assignments (
                tenant_id, employee_user_id, client_id, site_id, branch_id,
                shift_id, start_date, status, created_at
            ) VALUES (?, 9102, 9101, 9101, 9101, ?, '2026-07-01', 'ACTIVE', ?)
            """,
            (tenant_id, referenced_id, presensi._now_ts()),
        )
        conn.execute(
            """INSERT INTO employee_rosters
               (tenant_id, employee_user_id, client_id, site_id, shift_id,
                roster_date, status, source, created_at)
               VALUES (?, 9102, 9101, 9101, ?, ?, 'scheduled', 'manual', ?)""",
            (tenant_id, referenced_id, today.isoformat(), presensi._now_ts()),
        )
        conn.execute(
            """INSERT INTO attendance
               (tenant_id, employee_id, date, time, action, scheduled_shift_id, created_at)
               VALUES (?, 9102, ?, '08:00', 'check_in', ?, ?)""",
            (tenant_id, (today - timedelta(days=1)).isoformat(), historical_id, presensi._now_ts()),
        )
        conn.execute(
            """INSERT INTO employee_rosters
               (tenant_id, employee_user_id, client_id, site_id, shift_id,
                roster_date, status, source, created_at)
               VALUES (?, 9102, 9101, 9101, ?, ?, 'scheduled', 'manual', ?)""",
            (tenant_id, historical_id, (today - timedelta(days=1)).isoformat(), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="roster hari ini atau mendatang"):
        presensi._delete_shift(referenced_id, tenant_id=tenant_id)

    presensi._delete_shift(historical_id, tenant_id=tenant_id)
    conn = sqlite3.connect(shift1_db["path"])
    try:
        remaining = conn.execute("SELECT id, is_active, is_deleted FROM shifts WHERE id IN (?, ?) ORDER BY id", (referenced_id, historical_id)).fetchall()
        attendance_shift = conn.execute("SELECT scheduled_shift_id FROM attendance WHERE scheduled_shift_id = ?", (historical_id,)).fetchone()
        historical_roster = conn.execute("SELECT shift_id FROM employee_rosters WHERE shift_id = ?", (historical_id,)).fetchone()
    finally:
        conn.close()
    assert remaining == [(referenced_id, 1, 0), (historical_id, 0, 1)]
    assert attendance_shift == (historical_id,)
    assert historical_roster == (historical_id,)
    assert all(row["id"] != historical_id for row in presensi._list_shifts(tenant_id, include_global=False))
    replacement_id = _create_day_shift(tenant_id, "Historical Shift")
    assert replacement_id != historical_id


def test_shift_code_index_upgrades_to_exclude_deleted_rows(shift1_db):
    conn = presensi._db_connect()
    try:
        conn.execute("DROP INDEX idx_shifts_tenant_code_unique")
        conn.execute(
            """CREATE UNIQUE INDEX idx_shifts_tenant_code_unique
               ON shifts(COALESCE(tenant_id, 0), COALESCE(scope_type, 'SITE'),
                         COALESCE(site_id, 0), COALESCE(client_id, 0),
                         COALESCE(employee_id, 0), upper(code))
               WHERE code IS NOT NULL AND trim(code) != ''"""
        )
        presensi._ensure_shift_workmode_payroll_schema(conn)
        definition = conn.execute(
            "SELECT sql FROM sqlite_master WHERE name = 'idx_shifts_tenant_code_unique'"
        ).fetchone()[0]
        assert "is_deleted = 0" in definition
    finally:
        conn.rollback()
        conn.close()
