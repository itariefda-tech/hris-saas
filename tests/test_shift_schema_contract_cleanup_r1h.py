from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.assignment import AssignmentService
from tests.test_shift_employee_canonical_r1b import r1b_db


def _clear_legacy_shift_contracts(conn):
    conn.execute("UPDATE assignments SET shift_id = NULL")
    conn.execute("UPDATE pending_employee_assignments SET shift_id = NULL")
    conn.execute("UPDATE employee_employments SET default_shift_id = NULL")
    conn.execute("DELETE FROM site_shift_availability")
    conn.commit()


def test_r1h_zero_use_gate_blocks_destructive_cleanup(r1b_db):
    conn = presensi._db_connect()
    try:
        gate = presensi._shift_r1h_zero_use_gate_with_conn(conn)
        assert gate["ready"] is False
        assert gate["blocker_count"] > 0

        result = presensi._shift_r1h_cleanup_with_conn(conn)
        assert result["applied"] is False
        assert result["rehearsed"] is False
        assert "shift_id" in presensi._table_columns(conn, "assignments")
    finally:
        conn.close()


def test_r1h_rehearsal_apply_and_bootstrap_do_not_recreate_contract(r1b_db):
    conn = presensi._db_connect()
    try:
        _clear_legacy_shift_contracts(conn)
        gate = presensi._shift_r1h_zero_use_gate_with_conn(conn)
        before = presensi._shift_r1h_schema_snapshot_with_conn(conn)

        rehearsal = presensi._shift_r1h_cleanup_with_conn(conn)
        assert rehearsal["rehearsed"] is True
        assert rehearsal["applied"] is False
        assert presensi._shift_r1h_schema_snapshot_with_conn(conn) == before

        applied = presensi._shift_r1h_cleanup_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=gate["source_checksum"],
        )
        assert applied["applied"] is True
        assert applied["foreign_key_violations"] == []
        assert "shift_id" not in presensi._table_columns(conn, "assignments")
        assert "shift_id" not in presensi._table_columns(conn, "pending_employee_assignments")
        assert "default_shift_id" not in presensi._table_columns(conn, "employee_employments")
        assert "shift_mode" not in presensi._table_columns(conn, "sites")
        assert "shift_data" not in presensi._table_columns(conn, "sites")
        assert not presensi._table_exists(conn, "site_shift_availability")

        presensi._ensure_shift_workmode_payroll_schema(conn)
        assert "shift_id" not in presensi._table_columns(conn, "assignments")
        assert not presensi._table_exists(conn, "site_shift_availability")
    finally:
        conn.close()


def test_r1h_rollback_restores_legacy_schema_and_archived_site_metadata(r1b_db):
    conn = presensi._db_connect()
    try:
        _clear_legacy_shift_contracts(conn)
        conn.execute(
            "UPDATE sites SET shift_mode = '2', shift_data = ? WHERE id = 91200",
            ('[{"name":"legacy"}]',),
        )
        conn.commit()
        gate = presensi._shift_r1h_zero_use_gate_with_conn(conn)
        presensi._shift_r1h_cleanup_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=gate["source_checksum"],
        )

        rollback = presensi._shift_r1h_rollback_with_conn(conn)
        assert rollback["rolled_back"] is True
        assert rollback["foreign_key_violations"] == []
        assert "shift_id" in presensi._table_columns(conn, "assignments")
        assert "default_shift_id" in presensi._table_columns(conn, "employee_employments")
        assert presensi._table_exists(conn, "site_shift_availability")
        site = conn.execute(
            "SELECT shift_mode, shift_data FROM sites WHERE id = 91200"
        ).fetchone()
        assert site["shift_mode"] == "2"
        assert site["shift_data"] == '[{"name":"legacy"}]'
    finally:
        conn.close()


def test_r1h_assignment_service_ignores_removed_shift_field(r1b_db):
    conn = presensi._db_connect()
    try:
        _clear_legacy_shift_contracts(conn)
        gate = presensi._shift_r1h_zero_use_gate_with_conn(conn)
        presensi._shift_r1h_cleanup_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=gate["source_checksum"],
        )
        service = AssignmentService(conn)
        created = service.create_assignment(
            {
                "employee_id": 91301,
                "employee_user_id": 91401,
                "site_id": 91200,
                "shift_id": 91500,
                "start_date": "2027-01-01",
                "status": "ACTIVE",
            }
        )
        assert "shift_id" not in created
        assert service.compatibility_warnings
    finally:
        conn.close()


def test_r1h_runtime_sources_no_longer_write_assignment_shift():
    root = Path(presensi.__file__).resolve().parent
    assignment_source = (root / "services" / "assignment.py").read_text(encoding="utf-8")
    employee_source = (root / "services" / "employee" / "core_service.py").read_text(encoding="utf-8")

    assert '"shift_id = ?"' not in assignment_source
    assert '"shift_id",' not in assignment_source
    assert "default_shift_id = excluded.default_shift_id" not in employee_source
