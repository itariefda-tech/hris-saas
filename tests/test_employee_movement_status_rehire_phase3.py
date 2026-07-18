import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import MovementService, EmployeeServiceForbidden, EmployeeValidationError


@pytest.fixture()
def movement_phase3_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_movement_phase3.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-movement-phase3")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Movement Phase 3 Tenant', 'movement-phase-3', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        for user_id, email, role in (
            (930, "requester.phase3@test.local", "tenant_admin"),
            (931, "approver.phase3@test.local", "tenant_admin"),
            (932, "hrsuper.phase3@test.local", "hr_superadmin"),
        ):
            conn.execute(
                """
                INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
                VALUES (?, ?, ?, ?, 'hash', 1, 'enterprise', 1, CURRENT_TIMESTAMP)
                """,
                (user_id, email, email, role),
            )
        conn.execute(
            """
            INSERT OR IGNORE INTO employees (
                id, nik, name, email, no_hp, address, gender, status_nikah,
                is_active, created_at, tenant_id, employee_number
            ) VALUES (
                9301, 'EMP-MOV-P3', 'Movement Phase Three', 'movement.p3@test.local',
                '0893000001', 'Jl Movement 3', 'Laki-laki', 'Belum Menikah',
                1, CURRENT_TIMESTAMP, 1, 'EMP-MOV-P3'
            )
            """
        )
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        conn.execute(
            """
            INSERT INTO employee_employments (
                employee_id, tenant_id, employee_number, employment_status,
                employment_type, join_date, department_name, position_name,
                job_level_name, created_at, updated_at
            ) VALUES (
                9301, 1, 'EMP-MOV-P3', 'active', 'contract', '2026-01-01',
                'Operations', 'Guard', 'Staff', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
            )
            ON CONFLICT(employee_id) DO UPDATE SET
                employment_status = excluded.employment_status,
                employment_type = excluded.employment_type,
                join_date = excluded.join_date,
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


def _actor(user_id=930, *, role="tenant_admin", approve=False, apply=False):
    permissions = {
        "manage_employees": True,
        "manage_employees_actions": True,
        "employee_movement.create": True,
    }
    if approve:
        permissions["employee_movement.approve"] = True
    if apply:
        permissions["employee_movement.apply"] = True
    return {"id": user_id, "role": role, "tenant_id": 1, "permissions": permissions}


def _request_payload(**overrides):
    payload = {
        "employee_id": 9301,
        "movement_type": "PROMOTION",
        "effective_date": date.today().isoformat(),
        "reason": "Promotion to senior guard",
        "notes": "Phase 3 service test",
        "items": [
            {
                "field_name": "position_name",
                "after_value": "Senior Guard",
                "after_display": "Senior Guard",
                "value_type": "text",
            },
            {
                "field_name": "job_level_name",
                "after_value": "Senior Staff",
                "after_display": "Senior Staff",
                "value_type": "text",
            },
        ],
    }
    payload.update(overrides)
    return payload


def test_movement_service_create_submit_approve_apply_and_history(movement_phase3_db):
    conn = sqlite3.connect(movement_phase3_db)
    conn.row_factory = sqlite3.Row
    audit_events = []
    try:
        service = MovementService(conn, audit_hook=audit_events.append)
        created = service.create_request(_actor(), _request_payload())
        assert created["request_status"] == "DRAFT"
        assert created["movement_type"] == "PROMOTION"
        assert [item["field_name"] for item in created["items"]] == ["position_name", "job_level_name"]

        submitted = service.submit_request(_actor(), created["id"])
        assert submitted["request_status"] == "PENDING_APPROVAL"

        approved = service.approve_request(_actor(931, approve=True), created["id"])
        assert approved["request_status"] == "APPROVED"

        applied = service.apply_approved_request(_actor(931, approve=True, apply=True), created["id"])
        assert applied["request_status"] == "APPLIED"
        assert applied["applied_by_user_id"] == 931

        employment = conn.execute("SELECT position_name, job_level_name FROM employee_employments WHERE employee_id=9301").fetchone()
        assert dict(employment) == {"position_name": "Senior Guard", "job_level_name": "Senior Staff"}
        history = service.get_history(_actor(), 9301)
        assert history[0]["request_status"] == "APPLIED"
        assert history[0]["items"][0]["before_value"] == "Guard"
        assert any(event["action"] == "employee_movement_apply" for event in audit_events)
        assert conn.execute("SELECT COUNT(*) FROM employee_employment_histories WHERE employee_id=9301").fetchone()[0] >= 1
    finally:
        conn.close()


def test_movement_service_update_draft_reject_cancel_and_self_approve_guard(movement_phase3_db):
    conn = sqlite3.connect(movement_phase3_db)
    conn.row_factory = sqlite3.Row
    try:
        service = MovementService(conn)
        created = service.create_request(_actor(), _request_payload())
        updated = service.update_draft(
            _actor(),
            created["id"],
            _request_payload(
                reason="Mutation to command center",
                movement_type="MUTATION",
                items=[
                    {
                        "field_name": "department_name",
                        "after_value": "Command Center",
                        "after_display": "Command Center",
                        "value_type": "text",
                    }
                ],
            ),
        )
        assert updated["movement_type"] == "MUTATION"
        assert updated["items"][0]["field_name"] == "department_name"

        submitted = service.submit_request(_actor(), created["id"])
        assert submitted["request_status"] == "PENDING_APPROVAL"
        with pytest.raises(EmployeeServiceForbidden):
            service.approve_request(_actor(930, approve=True), created["id"])

        rejected = service.reject_request(_actor(931, approve=True), created["id"], "Insufficient justification")
        assert rejected["request_status"] == "REJECTED"

        cancel_candidate = service.create_request(_actor(), _request_payload(movement_number="MOV-CANCEL-P3"))
        cancelled = service.cancel_request(_actor(931, approve=True), cancel_candidate["id"], "No longer needed")
        assert cancelled["request_status"] == "CANCELLED"
    finally:
        conn.close()


def test_movement_service_future_effective_date_and_conflict_guard(movement_phase3_db):
    conn = sqlite3.connect(movement_phase3_db)
    conn.row_factory = sqlite3.Row
    try:
        service = MovementService(conn)
        future = service.create_request(
            _actor(),
            _request_payload(
                movement_number="MOV-FUTURE-P3",
                effective_date=(date.today() + timedelta(days=7)).isoformat(),
            ),
        )
        service.submit_request(_actor(), future["id"])
        scheduled = service.approve_request(_actor(931, approve=True), future["id"])
        assert scheduled["request_status"] == "SCHEDULED"
        with pytest.raises(EmployeeValidationError):
            service.apply_approved_request(_actor(931, approve=True, apply=True), future["id"])

        conflict = service.create_request(_actor(), _request_payload(movement_number="MOV-CONFLICT-P3"))
        service.submit_request(_actor(), conflict["id"])
        service.approve_request(_actor(931, approve=True), conflict["id"])
        conn.execute("UPDATE employee_employments SET position_name='Changed Outside Movement' WHERE employee_id=9301")
        with pytest.raises(EmployeeValidationError):
            service.apply_approved_request(_actor(931, approve=True, apply=True), conflict["id"])
        failed = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id=?", (conflict["id"],)).fetchone()
        assert failed["request_status"] == "FAILED"
        assert "Movement conflict" in failed["apply_error"]
    finally:
        conn.close()

