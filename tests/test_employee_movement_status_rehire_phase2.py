import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def movement_phase2_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_movement_phase2.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-movement-phase2")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Movement Phase 2 Tenant', 'movement-phase-2', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
            VALUES (920, 'movement.phase2@test.local', 'Movement Phase 2 Admin', 'hr_superadmin', 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, employee_number
            ) VALUES (
                9201, 'EMP-MOV-P2', 'Movement Phase Two', 'movement.p2@test.local',
                '0892000001', 'Jl Movement', 'Laki-laki', 'Belum Menikah',
                1, CURRENT_TIMESTAMP, 1, 'EMP-MOV-P2'
            )
            """
        )
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}


def _indexes(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA index_list({table})").fetchall()}


def test_employee_movement_phase2_schema_is_additive_and_idempotent(movement_phase2_db):
    presensi._init_db()
    conn = sqlite3.connect(movement_phase2_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        conn.commit()

        tables = _tables(conn)
        assert {
            "employee_movement_requests",
            "employee_movement_request_items",
            "employee_employment_periods",
        } <= tables

        request_columns = _columns(conn, "employee_movement_requests")
        assert {
            "tenant_id",
            "employee_id",
            "movement_number",
            "movement_type",
            "request_status",
            "requested_by_user_id",
            "requested_at",
            "effective_date",
            "reason",
            "notes",
            "supporting_document_id",
            "baseline_snapshot_json",
            "before_snapshot_json",
            "after_snapshot_json",
            "conflict_check_json",
            "approved_by_user_id",
            "approved_at",
            "rejected_by_user_id",
            "rejected_at",
            "rejection_reason",
            "applied_by_user_id",
            "applied_at",
            "apply_error",
            "cancelled_by_user_id",
            "cancelled_at",
            "cancellation_reason",
            "source",
            "created_at",
            "updated_at",
            "deleted_at",
        } <= request_columns

        item_columns = _columns(conn, "employee_movement_request_items")
        assert {
            "movement_request_id",
            "field_name",
            "before_value",
            "before_display",
            "before_ref_table",
            "before_ref_id",
            "after_value",
            "after_display",
            "after_ref_table",
            "after_ref_id",
            "value_type",
            "created_at",
            "deleted_at",
        } <= item_columns

        period_columns = _columns(conn, "employee_employment_periods")
        assert {
            "tenant_id",
            "employee_id",
            "period_number",
            "employee_number",
            "start_date",
            "end_date",
            "entry_type",
            "exit_type",
            "exit_reason",
            "eligible_for_rehire",
            "rehire_notes",
            "previous_period_id",
            "status",
            "source",
            "created_at",
            "updated_at",
            "deleted_at",
        } <= period_columns
    finally:
        conn.close()


def test_employee_movement_phase2_constraints_and_indexes(movement_phase2_db):
    conn = sqlite3.connect(movement_phase2_db)
    conn.row_factory = sqlite3.Row
    try:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO employee_movement_requests (
                    tenant_id, employee_id, movement_number, movement_type,
                    request_status, requested_by_user_id, requested_at,
                    effective_date, reason, created_at
                ) VALUES (1, 9201, 'MOV-BAD', 'BAD_TYPE', 'DRAFT', 920, CURRENT_TIMESTAMP, '2026-08-01', 'Invalid', CURRENT_TIMESTAMP)
                """
            )

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO employee_movement_requests (
                    tenant_id, employee_id, movement_number, movement_type,
                    request_status, requested_by_user_id, requested_at,
                    effective_date, reason, created_at
                ) VALUES (1, 9201, 'MOV-BAD-STATUS', 'PROMOTION', 'UNKNOWN', 920, CURRENT_TIMESTAMP, '2026-08-01', 'Invalid', CURRENT_TIMESTAMP)
                """
            )

        cur = conn.execute(
            """
            INSERT INTO employee_movement_requests (
                tenant_id, employee_id, movement_number, movement_type,
                request_status, requested_by_user_id, requested_at,
                effective_date, reason, baseline_snapshot_json,
                before_snapshot_json, after_snapshot_json, conflict_check_json,
                created_at, created_by_user_id
            ) VALUES (
                1, 9201, 'MOV-0001', 'PROMOTION', 'DRAFT', 920,
                CURRENT_TIMESTAMP, '2026-08-01', 'Promotion request',
                '{"employment_status":"active"}',
                '{"position_id":1,"position_name":"Staff"}',
                '{"position_id":2,"position_name":"Senior Staff"}',
                '{"source":"phase2-test"}',
                CURRENT_TIMESTAMP, 920
            )
            """
        )
        request_id = cur.lastrowid
        conn.execute(
            """
            INSERT INTO employee_movement_request_items (
                movement_request_id, field_name, before_value, before_display,
                before_ref_table, before_ref_id, after_value, after_display,
                after_ref_table, after_ref_id, value_type, created_at,
                created_by_user_id
            ) VALUES (
                ?, 'position_id', '1', 'Staff', 'positions', 1,
                '2', 'Senior Staff', 'positions', 2, 'integer',
                CURRENT_TIMESTAMP, 920
            )
            """,
            (request_id,),
        )

        conn.execute(
            """
            INSERT INTO employee_employment_periods (
                tenant_id, employee_id, period_number, employee_number,
                start_date, entry_type, status, created_at, created_by_user_id
            ) VALUES (1, 9201, 1, 'EMP-MOV-P2', '2026-01-01', 'INITIAL', 'ACTIVE', CURRENT_TIMESTAMP, 920)
            """
        )
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO employee_employment_periods (
                    tenant_id, employee_id, period_number, employee_number,
                    start_date, entry_type, status, created_at, created_by_user_id
                ) VALUES (1, 9201, 2, 'EMP-MOV-P2', '2027-01-01', 'REHIRE', 'ACTIVE', CURRENT_TIMESTAMP, 920)
                """
            )

        assert {
            "idx_employee_movement_requests_employee_status",
            "idx_employee_movement_requests_tenant_status",
            "idx_employee_movement_requests_effective",
        } <= _indexes(conn, "employee_movement_requests")
        assert "idx_employee_movement_items_request_field" in _indexes(conn, "employee_movement_request_items")
        assert {
            "idx_employee_employment_periods_employee_status",
            "idx_employee_employment_periods_tenant_status",
            "idx_employee_employment_periods_single_active",
        } <= _indexes(conn, "employee_employment_periods")
    finally:
        conn.close()

