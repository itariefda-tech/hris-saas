import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.assignment import AssignmentService
from services.employee.errors import EmployeeValidationError


@pytest.fixture()
def shift2_db(tmp_path, monkeypatch):
    db_path = tmp_path / "shift2.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    presensi._shift_r1h_install_legacy_test_contract_with_conn(conn)
    conn.commit()
    conn.close()
    tenant_a = presensi._provision_tenant(
        "Assignment Tenant A",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="assignment-tenant-a",
    )
    tenant_b = presensi._provision_tenant(
        "Assignment Tenant B",
        presensi.TENANT_ORG_OUTSOURCING,
        slug="assignment-tenant-b",
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES
                (8101, ?, 'Assignment Client A', 'Jakarta', 'assign.a@test.local',
                 '021', 'PIC A', 'Ops', '0811', ?),
                (8201, ?, 'Assignment Client B', 'Bandung', 'assign.b@test.local',
                 '022', 'PIC B', 'Ops', '0822', ?)
            """,
            (tenant_a, presensi._now_ts(), tenant_b, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO sites (
                id, tenant_id, client_id, name, is_active, created_at
            ) VALUES
                (8101, ?, 8101, 'Assignment Site A', 1, ?),
                (8102, ?, 8101, 'Inactive Site A', 0, ?),
                (8201, ?, 8201, 'Assignment Site B', 1, ?)
            """,
            (
                tenant_a,
                presensi._now_ts(),
                tenant_a,
                presensi._now_ts(),
                tenant_b,
                presensi._now_ts(),
            ),
        )
        conn.execute(
            """
            INSERT INTO users (
                id, tenant_id, email, name, role, password_hash,
                is_active, tier, created_at
            ) VALUES
                (8101, ?, 'assign.worker.a@test.local', 'Worker A',
                 'employee', 'hash', 1, 'enterprise', ?),
                (8201, ?, 'assign.worker.b@test.local', 'Worker B',
                 'employee', 'hash', 1, 'enterprise', ?)
            """,
            (tenant_a, presensi._now_ts(), tenant_b, presensi._now_ts()),
        )
        conn.execute(
            """
            INSERT INTO employees (
                id, tenant_id, nik, name, email, no_hp, address,
                gender, status_nikah, is_active, created_at
            ) VALUES
                (8101, ?, 'EMP-A', 'Worker A', 'assign.worker.a@test.local',
                 '08101', 'Jakarta', 'M', 'single', 1, ?),
                (8201, ?, 'EMP-B', 'Worker B', 'assign.worker.b@test.local',
                 '08201', 'Bandung', 'F', 'single', 1, ?)
            """,
            (tenant_a, presensi._now_ts(), tenant_b, presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    default_shift = presensi._create_shift(
        "Site A Default",
        "08:00",
        "17:00",
        10,
        tenant_id=tenant_a,
        minimum_work_minutes=480,
    )
    alternate_shift = presensi._create_shift(
        "Site A Alternate",
        "09:00",
        "18:00",
        10,
        tenant_id=tenant_a,
        minimum_work_minutes=480,
    )
    unavailable_shift = presensi._create_shift(
        "Site A Unavailable",
        "10:00",
        "19:00",
        10,
        tenant_id=tenant_a,
        minimum_work_minutes=480,
    )
    inactive_shift = presensi._create_shift(
        "Site A Inactive",
        "07:00",
        "16:00",
        10,
        tenant_id=tenant_a,
        minimum_work_minutes=480,
        is_active=0,
    )
    foreign_shift = presensi._create_shift(
        "Site B Shift",
        "08:00",
        "17:00",
        10,
        tenant_id=tenant_b,
        minimum_work_minutes=480,
    )
    presensi._set_site_shift_availability(
        8101,
        [default_shift, alternate_shift],
        default_shift,
        tenant_id=tenant_a,
    )
    presensi._set_site_shift_availability(
        8201,
        [foreign_shift],
        foreign_shift,
        tenant_id=tenant_b,
    )
    return {
        "path": db_path,
        "tenant_a": tenant_a,
        "tenant_b": tenant_b,
        "default_shift": default_shift,
        "alternate_shift": alternate_shift,
        "unavailable_shift": unavailable_shift,
        "inactive_shift": inactive_shift,
        "foreign_shift": foreign_shift,
    }


def _assignment_payload(**overrides):
    payload = {
        "employee_user_id": 8101,
        "site_id": 8101,
        "start_date": "2026-08-01",
        "status": "ACTIVE",
    }
    payload.update(overrides)
    return payload


def test_r1f_does_not_materialize_site_default_into_assignment(shift2_db):
    conn = presensi._db_connect()
    try:
        service = AssignmentService(conn)
        row = service.create_assignment(_assignment_payload())
        conn.commit()
    finally:
        conn.close()
    assert row["shift_id"] is None
    assert row["site_id"] == 8101
    assert row["branch_id"] == 8101


def test_r1f_ignores_deprecated_assignment_shift_input_with_warning(shift2_db):
    conn = presensi._db_connect()
    try:
        audit_events = []
        service = AssignmentService(conn, audit_hook=audit_events.append)
        accepted = service.create_assignment(
            _assignment_payload(shift_id=shift2_db["alternate_shift"])
        )
        warnings = list(service.compatibility_warnings)
        conn.commit()
    finally:
        conn.close()
    assert accepted["shift_id"] is None
    assert warnings
    assert "deprecated" in warnings[0]
    assert "Employee Roster" in warnings[0]
    assert audit_events[-1]["compatibility_warnings"] == warnings


def test_r1f_shift_input_is_not_an_assignment_tenant_authority(shift2_db):
    conn = presensi._db_connect()
    try:
        service = AssignmentService(conn)
        row = service.create_assignment(
            _assignment_payload(shift_id=shift2_db["foreign_shift"])
        )
        assert row["shift_id"] is None
        assert service.compatibility_warnings
        with pytest.raises(EmployeeValidationError, match="tenant Site"):
            service.create_assignment(
                _assignment_payload(employee_user_id=8201, start_date="2026-09-01")
            )
    finally:
        conn.close()


def test_assignment_tenant_scope_falls_back_to_client_and_remains_fail_closed(shift2_db):
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE sites SET tenant_id = NULL WHERE id = 8101")
        service = AssignmentService(conn)
        with pytest.raises(EmployeeValidationError, match="tenant Site"):
            service.create_assignment(
                _assignment_payload(employee_user_id=8201, start_date="2026-09-01")
            )
        accepted = service.create_assignment(_assignment_payload())
    finally:
        conn.close()

    assert accepted["tenant_id"] == shift2_db["tenant_a"]


def test_shift2_rejects_inactive_site_and_invalid_period(shift2_db):
    conn = presensi._db_connect()
    try:
        service = AssignmentService(conn)
        with pytest.raises(EmployeeValidationError, match="Site assignment sedang tidak aktif"):
            service.create_assignment(_assignment_payload(site_id=8102))
        with pytest.raises(EmployeeValidationError, match="tidak boleh sebelum"):
            service.create_assignment(
                _assignment_payload(
                    start_date="2026-08-10",
                    end_date="2026-08-09",
                )
            )
        with pytest.raises(EmployeeValidationError, match="format YYYY-MM-DD"):
            service.create_assignment(
                _assignment_payload(start_date="10-08-2026")
            )
    finally:
        conn.close()


def test_shift2_new_assignment_closes_previous_without_date_overlap(shift2_db):
    conn = presensi._db_connect()
    try:
        service = AssignmentService(conn)
        first = service.create_assignment(
            _assignment_payload(start_date="2026-08-01")
        )
        second = service.create_assignment(
            _assignment_payload(
                shift_id=shift2_db["alternate_shift"],
                start_date="2026-09-01",
            )
        )
        conn.commit()
        previous = conn.execute(
            "SELECT status, end_date FROM assignments WHERE id = ?",
            (first["id"],),
        ).fetchone()
    finally:
        conn.close()
    assert dict(previous) == {"status": "ENDED", "end_date": "2026-08-31"}
    assert second["start_date"] == "2026-09-01"


def test_shift2_backdated_assignment_is_capped_before_existing_future_assignment(shift2_db):
    conn = presensi._db_connect()
    try:
        service = AssignmentService(conn)
        future = service.create_assignment(
            _assignment_payload(start_date="2026-10-01")
        )
        backdated = service.create_assignment(
            _assignment_payload(
                shift_id=shift2_db["alternate_shift"],
                start_date="2026-09-01",
            )
        )
        conn.commit()
    finally:
        conn.close()
    assert future["start_date"] == "2026-10-01"
    assert future["status"] == "ACTIVE"
    assert backdated["end_date"] == "2026-09-30"


def test_shift2_rejects_two_active_assignments_with_same_start_date(shift2_db):
    conn = presensi._db_connect()
    try:
        service = AssignmentService(conn)
        service.create_assignment(_assignment_payload(start_date="2026-08-01"))
        with pytest.raises(EmployeeValidationError, match="tanggal yang sama"):
            service.create_assignment(
                _assignment_payload(
                    shift_id=shift2_db["alternate_shift"],
                    start_date="2026-08-01",
                )
            )
    finally:
        conn.close()


def test_r1f_preserves_legacy_assignment_shift_as_read_only_evidence(shift2_db):
    conn = presensi._db_connect()
    try:
        service = AssignmentService(conn)
        created = service.create_assignment(
            _assignment_payload()
        )
        conn.execute(
            "UPDATE assignments SET shift_id = ? WHERE id = ?",
            (shift2_db["alternate_shift"], created["id"]),
        )
        conn.execute(
            "UPDATE shifts SET is_active = 0 WHERE id = ?",
            (shift2_db["alternate_shift"],),
        )
        updated = service.update_assignment(
            created["id"],
            _assignment_payload(
                shift_id=shift2_db["alternate_shift"],
                job_title="Updated without changing historical Shift",
            ),
        )
        conn.commit()
    finally:
        conn.close()
    assert updated["shift_id"] == shift2_db["alternate_shift"]
    assert updated["job_title"] == "Updated without changing historical Shift"
    assert service.compatibility_warnings


def test_r1f_low_level_app_helper_also_ignores_assignment_shift(shift2_db):
    conn = presensi._db_connect()
    try:
        assignment_id = presensi._create_assignment_with_conn(
            conn,
            employee_user_id=8101,
            site_id=8101,
            shift_id=shift2_db["foreign_shift"],
            job_title="Deprecated Input",
            start_date="2026-08-01",
            end_date=None,
            status="ACTIVE",
        )
        row = conn.execute(
            "SELECT shift_id FROM assignments WHERE id = ?",
            (assignment_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row["shift_id"] is None


def test_r1f_pending_assignment_keeps_legacy_shift_column_read_only(shift2_db):
    conn = presensi._db_connect()
    try:
        pending_id = presensi._create_pending_assignment_with_conn(
            conn,
            employee_email="pending-r1f@example.test",
            site_id=8101,
            shift_id=shift2_db["alternate_shift"],
            job_title="Pending",
            start_date="2026-08-01",
            end_date=None,
            status="ACTIVE",
            actor=None,
            source="r1f-test",
        )
        row = conn.execute(
            "SELECT shift_id FROM pending_employee_assignments WHERE id = ?",
            (pending_id,),
        ).fetchone()
    finally:
        conn.close()
    assert row["shift_id"] is None


def test_shift2_work_plan_quality_report_detects_raw_assignment_overlap(shift2_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO assignments (
                tenant_id, employee_id, employee_user_id, client_id, site_id,
                branch_id, shift_id, start_date, end_date, status, created_at
            ) VALUES
                (?, 8101, 8101, 8101, 8101, 8101, ?, '2026-08-01',
                 '2026-08-31', 'ENDED', ?),
                (?, 8101, 8101, 8101, 8101, 8101, ?, '2026-08-31',
                 NULL, 'ACTIVE', ?)
            """,
            (
                shift2_db["tenant_a"],
                shift2_db["default_shift"],
                presensi._now_ts(),
                shift2_db["tenant_a"],
                shift2_db["alternate_shift"],
                presensi._now_ts(),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    report = presensi._work_plan_data_quality_report()
    checks = {item["key"]: item for item in report["checks"]}
    assert checks["assignment_effective_period_overlap"]["count"] == 1
