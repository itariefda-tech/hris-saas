import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import EmployeeValidationError, MovementService
from services.organization import GradeService, JobLevelService, OrganizationUnitService, PositionService


@pytest.fixture()
def org6_db(tmp_path, monkeypatch):
    db_path = tmp_path / "organization_movement_integration.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-organization-org6")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Organization ORG6 Tenant', 'organization-org6', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        for user_id, email in (
            (9960, "org6.requester@test.local"),
            (9961, "org6.approver@test.local"),
            (9962, "org6.employee@test.local"),
        ):
            conn.execute(
                """
                INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
                VALUES (?, ?, ?, ?, 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
                """,
                (user_id, email, email, "employee" if user_id == 9962 else "tenant_admin"),
            )
        conn.execute(
            """
            INSERT OR IGNORE INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, employee_number
            ) VALUES (
                99601, 'EMP-ORG6', 'Organization Movement', 'org6.employee@test.local',
                '0899600001', 'Jl ORG6', 'Laki-laki', 'Belum Menikah',
                1, CURRENT_TIMESTAMP, 1, 'EMP-ORG6'
            )
            """
        )
        presensi._ensure_organization_structure_schema(conn)
        conn.execute(
            """
            INSERT INTO sites (id, client_id, name, address, created_at)
            VALUES (996, NULL, 'ORG6 Assignment Site', 'Jl Assignment', CURRENT_TIMESTAMP)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                address = excluded.address
            """
        )
        conn.execute(
            """
            INSERT INTO employee_employments (
                employee_id, tenant_id, employee_number, employment_status,
                employment_type, join_date, department_name, position_name,
                job_level_name, created_at, updated_at
            ) VALUES (
                99601, 1, 'EMP-ORG6', 'active', 'contract', '2026-01-01',
                'Legacy Operations', 'Legacy Guard', 'Legacy Staff',
                CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            ON CONFLICT(employee_id) DO UPDATE SET
                employment_status = excluded.employment_status,
                department_name = excluded.department_name,
                position_name = excluded.position_name,
                job_level_name = excluded.job_level_name,
                updated_at = CURRENT_TIMESTAMP
            """
        )
        conn.commit()
    finally:
        conn.close()
    return db_path


def _actor(user_id=9960, *, approve=False, apply=False):
    permissions = {
        "manage_employees": True,
        "manage_employees_actions": True,
        "employee_movement.create": True,
    }
    if approve:
        permissions["employee_movement.approve"] = True
    if apply:
        permissions["employee_movement.apply"] = True
    return {"id": user_id, "role": "tenant_admin", "tenant_id": 1, "permissions": permissions}


def _create_structure(conn):
    actor = {
        "id": 9960,
        "role": "tenant_admin",
        "tenant_id": 1,
        "permissions": {
            "organization.view": True,
            "organization.manage": True,
            "organization.structure.manage": True,
            "organization.position.manage": True,
            "organization.grade.manage": True,
        },
    }
    unit = OrganizationUnitService(conn).create_unit(actor, {"unit_code": "OPS", "unit_name": "Operations"})
    level = JobLevelService(conn).create_level(actor, {"level_code": "L3", "level_name": "Supervisor", "hierarchy_rank": 3})
    grade = GradeService(conn).create_grade(actor, {"grade_code": "G3", "grade_name": "Grade 3", "grade_rank": 3, "job_level_id": level["id"]})
    position = PositionService(conn).create_position(
        actor,
        {
            "position_code": "POS-MGR",
            "position_name": "Operations Manager",
            "organization_unit_id": unit["id"],
            "job_level_id": level["id"],
            "grade_id": grade["id"],
        },
    )
    conn.commit()
    return unit, level, grade, position


def _movement_payload(unit, level, grade, position, **overrides):
    payload = {
        "employee_id": 99601,
        "movement_type": "MUTATION",
        "effective_date": date.today().isoformat(),
        "reason": "Move to structured organization",
        "items": [
            {"field_name": "organization_unit_id", "after_value": unit["id"]},
            {"field_name": "position_id", "after_value": position["id"]},
        ],
    }
    payload.update(overrides)
    return payload


def test_movement_uses_organization_ids_snapshot_and_apply(org6_db):
    conn = sqlite3.connect(org6_db)
    conn.row_factory = sqlite3.Row
    try:
        unit, level, grade, position = _create_structure(conn)
        service = MovementService(conn)
        draft = service.create_request(_actor(), _movement_payload(unit, level, grade, position))

        by_field = {item["field_name"]: item for item in draft["items"]}
        assert by_field["organization_unit_id"]["after_ref_table"] == "departments"
        assert by_field["organization_unit_id"]["after_display"] == "OPS - Operations"
        assert by_field["position_id"]["after_display"] == "POS-MGR - Operations Manager"

        conflict_check = service._json_load(draft["conflict_check_json"])
        assert conflict_check["structure_refs"]["position_id"]["ref_id"] == position["id"]

        service.submit_request(_actor(), draft["id"])
        service.approve_request(_actor(9961, approve=True), draft["id"])
        applied = service.apply_approved_request(_actor(9961, approve=True, apply=True), draft["id"])
        assert applied["request_status"] == "APPLIED"

        promotion = service.create_request(_actor(), {
            "employee_id": 99601,
            "movement_type": "PROMOTION",
            "effective_date": date.today().isoformat(),
            "reason": "Align level and grade with structured position",
            "items": [
                {"field_name": "position_id", "after_value": position["id"]},
                {"field_name": "job_level_id", "after_value": level["id"]},
                {"field_name": "grade_id", "after_value": grade["id"]},
            ],
        })
        promotion_by_field = {item["field_name"]: item for item in promotion["items"]}
        assert promotion_by_field["job_level_id"]["after_display"] == "L3 - Supervisor"
        assert promotion_by_field["grade_id"]["after_display"] == "G3 - Grade 3"
        service.submit_request(_actor(), promotion["id"])
        service.approve_request(_actor(9961, approve=True), promotion["id"])
        service.apply_approved_request(_actor(9961, approve=True, apply=True), promotion["id"])

        employment = dict(conn.execute("SELECT organization_unit_id, department_id, position_id, job_level_id, grade_id, department_name, position_name, job_level_name FROM employee_employments WHERE employee_id = 99601").fetchone())
        assert employment["organization_unit_id"] == unit["id"]
        assert employment["department_id"] == unit["id"]
        assert employment["position_id"] == position["id"]
        assert employment["job_level_id"] == level["id"]
        assert employment["grade_id"] == grade["id"]
        assert employment["department_name"] == "Operations"
        assert employment["position_name"] == "Operations Manager"
        assert employment["job_level_name"] == "Supervisor"
    finally:
        conn.close()


def test_movement_structure_reference_validation_and_stale_guard(org6_db):
    conn = sqlite3.connect(org6_db)
    conn.row_factory = sqlite3.Row
    try:
        unit, level, grade, position = _create_structure(conn)
        service = MovementService(conn)

        with pytest.raises(EmployeeValidationError):
            service.create_request(_actor(), _movement_payload(unit, level, grade, position, movement_number="MOV-BAD-ORG6", items=[{"field_name": "position_id", "after_value": 999999}]))

        draft = service.create_request(_actor(), _movement_payload(unit, level, grade, position, movement_number="MOV-STALE-ORG6"))
        service.submit_request(_actor(), draft["id"])
        service.approve_request(_actor(9961, approve=True), draft["id"])
        conn.execute("UPDATE positions SET updated_at = '2099-01-01 00:00:00' WHERE id = ?", (position["id"],))
        conn.commit()

        with pytest.raises(EmployeeValidationError) as exc:
            service.apply_approved_request(_actor(9961, approve=True, apply=True), draft["id"])
        assert "organization structure berubah" in str(exc.value)
        failed = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id = ?", (draft["id"],)).fetchone()
        assert failed["request_status"] == "FAILED"
        assert "organization structure berubah" in failed["apply_error"]
    finally:
        conn.close()


def test_movement_assignment_integration_keeps_operational_snapshot_separate(org6_db):
    conn = sqlite3.connect(org6_db)
    conn.row_factory = sqlite3.Row
    try:
        unit, level, grade, position = _create_structure(conn)
        service = MovementService(conn)
        draft = service.create_request(
            _actor(),
            _movement_payload(
                unit,
                level,
                grade,
                position,
                movement_number="MOV-ASSIGN-ORG6",
                assignment_payload={
                    "site_id": 996,
                },
            ),
        )
        after_snapshot = service._json_load(draft["after_snapshot_json"])
        assert int(after_snapshot["position_id"]) == int(position["id"])
        assert after_snapshot["assignment_payload"]["site_id"] == 996
        assert "operational_assignment_snapshot" not in after_snapshot

        service.submit_request(_actor(), draft["id"])
        service.approve_request(_actor(9961, approve=True), draft["id"])
        applied = service.apply_approved_request(_actor(9961, approve=True, apply=True), draft["id"])

        assert applied["request_status"] == "APPLIED"
        assert applied["assignment_after"]["site_id"] == 996
        refreshed = service.get_request(_actor(), draft["id"])
        refreshed_after = service._json_load(refreshed["after_snapshot_json"])
        assert int(refreshed_after["position_id"]) == int(position["id"])
        assert refreshed_after["operational_assignment_snapshot"]["site_id"] == 996
        assert refreshed_after["operational_assignment_snapshot"]["job_title"] == "Operations Manager"

        assignment = dict(conn.execute("SELECT employee_id, employee_user_id, site_id, job_title, status FROM assignments WHERE employee_id = 99601").fetchone())
        assert assignment == {
            "employee_id": 99601,
            "employee_user_id": 9962,
            "site_id": 996,
            "job_title": "Operations Manager",
            "status": "ACTIVE",
        }
    finally:
        conn.close()


def test_movement_assignment_stale_guard_blocks_changed_assignment(org6_db):
    conn = sqlite3.connect(org6_db)
    conn.row_factory = sqlite3.Row
    try:
        unit, level, grade, position = _create_structure(conn)
        conn.execute(
            """
            INSERT INTO assignments (
                employee_id, employee_user_id, site_id, branch_id, job_title,
                start_date, status, created_at, updated_at
            ) VALUES (99601, 9962, 996, 996, 'Old Site', '2026-01-01', 'ACTIVE', CURRENT_TIMESTAMP, '2026-01-01 00:00:00')
            """
        )
        conn.commit()
        service = MovementService(conn)
        draft = service.create_request(
            _actor(),
            _movement_payload(
                unit,
                level,
                grade,
                position,
                movement_number="MOV-ASSIGN-STALE-ORG6",
                assignment_payload={
                    "site_id": 996,
                },
            ),
        )
        service.submit_request(_actor(), draft["id"])
        service.approve_request(_actor(9961, approve=True), draft["id"])
        conn.execute("UPDATE assignments SET updated_at = '2099-01-01 00:00:00' WHERE employee_id = 99601")
        conn.commit()

        with pytest.raises(EmployeeValidationError) as exc:
            service.apply_approved_request(_actor(9961, approve=True, apply=True), draft["id"])
        assert "Assignment sudah berubah" in str(exc.value)
        failed = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id = ?", (draft["id"],)).fetchone()
        assert failed["request_status"] == "FAILED"
        assert "Assignment sudah berubah" in failed["apply_error"]
    finally:
        conn.close()
