import sqlite3
from pathlib import Path

import pytest

import app as presensi
from tests.test_overtime_engine_ds4 import _prepare_ds4


def _insert_policy(conn, *, overtime_policy_id, tenant_id=50100, client_id=None, site_id=None,
                   effective_from="2026-01-01", effective_to=None, rest=None,
                   maximum_minutes=480, consecutive_days=24):
    conn.execute(
        """
        INSERT INTO overtime_coverage_compensation_policies (
            overtime_policy_id, tenant_id, client_id, site_id, name, policy_version,
            effective_from, effective_to, compensation_mode,
            eligible_prior_roster_state, auto_candidate_behavior, rate_source,
            minimum_rest_hours, maximum_work_minutes, maximum_consecutive_work_days,
            status, created_at
        ) VALUES (?, ?, ?, ?, 'Coverage full shift', ?, ?, ?, 'FULL_SHIFT_OVERTIME',
                  'off_day', 'draft_only', 'payroll_profile_overtime_rate', ?, ?, ?,
                  'active', ?)
        """,
        (
            overtime_policy_id, tenant_id, client_id, site_id,
            presensi.OVERTIME_COVERAGE_COMPENSATION_POLICY_VERSION,
            effective_from, effective_to, rest, maximum_minutes, consecutive_days,
            presensi._now_ts(),
        ),
    )
    return int(conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"])


def test_phase1_schema_is_additive_and_migration_is_rerunnable(tmp_path, monkeypatch):
    db_path = tmp_path / "coverage_compensation_phase1.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        migration = Path("migrations/20260830_overtime_coverage_compensation_phase1.sql").read_text()
        conn.executescript(migration)
        conn.executescript(migration)
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(overtime_coverage_compensation_policies)")}
        assert {"overtime_policy_id", "compensation_mode", "minimum_rest_hours", "rest_enforcement_mode", "maximum_work_minutes", "maximum_consecutive_work_days"} <= columns
        assert conn.execute("SELECT COUNT(*) AS total FROM overtime_coverage_compensation_policies").fetchone()["total"] == 0
    finally:
        conn.close()


def test_phase1_resolver_prefers_site_then_client_then_tenant_with_fallbacks(tmp_path, monkeypatch):
    _timesheet, _actor = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        overtime_policy = conn.execute("SELECT id FROM overtime_policies LIMIT 1").fetchone()["id"]
        _insert_policy(conn, overtime_policy_id=overtime_policy)
        _insert_policy(conn, overtime_policy_id=overtime_policy, client_id=50200)
        site_id = _insert_policy(conn, overtime_policy_id=overtime_policy, client_id=50200, site_id=50300)
        conn.commit()

        resolved = presensi._resolve_overtime_coverage_compensation_policy(
            conn, tenant_id=50100, client_id=50200, site_id=50300, work_date="2026-07-18"
        )
        assert resolved["id"] == site_id
        assert resolved["compensation_mode"] == "FULL_SHIFT_OVERTIME"
        assert resolved["auto_candidate_behavior"] == "draft_only"
        assert resolved["rate_source"] == "payroll_profile_overtime_rate"
        assert resolved["rest_enforcement_mode"] == "manual_optional"
        assert resolved["maximum_work_minutes"] == 480
        assert resolved["maximum_consecutive_work_days"] == 24
    finally:
        conn.close()


def test_phase1_policy_fallbacks_and_overlap_guard(tmp_path, monkeypatch):
    _timesheet, _actor = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        overtime_policy = conn.execute("SELECT id FROM overtime_policies LIMIT 1").fetchone()["id"]
        _insert_policy(conn, overtime_policy_id=overtime_policy, client_id=50200, site_id=50300, rest=None)
        conn.commit()
        resolved = presensi._resolve_overtime_coverage_compensation_policy(
            conn, tenant_id=50100, client_id=50200, site_id=50300, work_date="2026-07-18"
        )
        assert resolved["minimum_rest_hours"] is None
        assert resolved["rest_enforcement_mode"] == "manual_optional"
        assert resolved["maximum_work_minutes"] == 480
        assert resolved["maximum_consecutive_work_days"] == 24
        conn.execute("DELETE FROM overtime_coverage_compensation_policies")
        _insert_policy(conn, overtime_policy_id=overtime_policy, client_id=50200, site_id=50300)
        with pytest.raises(sqlite3.IntegrityError, match="policy_overlap"):
            _insert_policy(conn, overtime_policy_id=overtime_policy, client_id=50200, site_id=50300)
        conn.rollback()
    finally:
        conn.close()


def test_phase1_service_requires_full_shift_and_exact_parent_scope(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        overtime_policy = conn.execute("SELECT id FROM overtime_policies LIMIT 1").fetchone()["id"]
    finally:
        conn.close()
    fallback = presensi._create_overtime_coverage_compensation_policy(
        {"overtime_policy_id": overtime_policy, "name": "Fallback guard", "effective_from": "2026-01-01", "effective_to": "2026-12-31", "compensation_mode": "FULL_SHIFT_OVERTIME"}, actor
    )
    assert fallback["minimum_rest_hours"] is None
    assert fallback["rest_enforcement_mode"] == "manual_optional"
    assert fallback["maximum_work_minutes"] == 480
    assert fallback["maximum_consecutive_work_days"] == 24
    with pytest.raises(ValueError, match="guard_invalid"):
        presensi._create_overtime_coverage_compensation_policy(
            {"overtime_policy_id": overtime_policy, "name": "Invalid zero", "effective_from": "2027-01-01", "compensation_mode": "FULL_SHIFT_OVERTIME", "maximum_work_minutes": 0}, actor
        )
    with pytest.raises(ValueError, match="scope_mismatch"):
        presensi._create_overtime_coverage_compensation_policy(
            {"overtime_policy_id": overtime_policy, "name": "Wrong scope", "effective_from": "2026-01-01", "compensation_mode": "FULL_SHIFT_OVERTIME", "client_id": 50200, "minimum_rest_hours": 8, "maximum_work_minutes": 720, "maximum_consecutive_work_days": 6}, actor
        )
    created = presensi._create_overtime_coverage_compensation_policy(
        {"overtime_policy_id": overtime_policy, "name": "Target policy", "effective_from": "2027-01-01", "compensation_mode": "FULL_SHIFT_OVERTIME", "minimum_rest_hours": 8, "rest_enforcement_mode": "enforced", "maximum_work_minutes": 720, "maximum_consecutive_work_days": 22}, actor
    )
    assert created["eligible_prior_roster_state"] == "off_day"
    assert created["auto_candidate_behavior"] == "draft_only"
    assert created["rest_enforcement_mode"] == "enforced"
