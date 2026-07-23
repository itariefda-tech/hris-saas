import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import EmployeeValidationError, RehireService


@pytest.fixture()
def rehire_phase6_db(tmp_path, monkeypatch):
    db_path = tmp_path / "employee_rehire_phase6.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-employee-rehire-phase6")
    presensi._init_db()
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (1, 'Rehire Phase 6 Tenant', 'rehire-phase-6', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO tenants (id, name, slug, organization_type, status, created_at)
            VALUES (2, 'Rehire Phase 6 Other Tenant', 'rehire-phase-6-other', 'outsourcing_workforce', 'active', CURRENT_TIMESTAMP)
            """
        )
        for user_id, email, role in (
            (960, "rehire.requester@test.local", "tenant_admin"),
            (961, "rehire.approver@test.local", "tenant_admin"),
            (962, "rehire.hr@test.local", "hr_superadmin"),
            (963, "former.p6@test.local", "employee"),
        ):
            conn.execute(
                """
                INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
                VALUES (?, ?, ?, ?, 'hash', ?, 'enterprise', 1, CURRENT_TIMESTAMP)
                """,
                (user_id, email, email, role, 0 if user_id == 963 else 1),
            )
        for employee_id, nik, number, name, email, phone, active in (
            (9601, "EMP-REH-P6", "EMP-REH-P6", "Former Phase Six", "former.p6@test.local", "0896000001", 0),
            (9602, "EMP-REH-BLOCK", "EMP-REH-BLOCK", "Blocked Rehire", "blocked.p6@test.local", "0896000002", 0),
            (9603, "EMP-REH-DUP", "EMP-REH-DUP", "Duplicate Former", "duplicate.p6@test.local", "0896000003", 0),
            (9604, "EMP-REH-DUP-OTHER", "EMP-REH-DUP-OTHER", "Duplicate Other", "duplicate.other.p6@test.local", "0896000004", 0),
        ):
            conn.execute(
                """
                INSERT OR IGNORE INTO employees (
                    id, nik, name, email, no_hp, address, gender, status_nikah,
                    is_active, created_at, tenant_id, employee_number
                ) VALUES (?, ?, ?, ?, ?, 'Jl Rehire', 'Laki-laki', 'Belum Menikah', ?, CURRENT_TIMESTAMP, 1, ?)
                """,
                (employee_id, nik, name, email, phone, active, number),
            )
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        conn.execute("INSERT INTO departments (id, tenant_id, unit_code, name, status, is_active, created_at) VALUES (61, 1, 'DEPT-CC', 'Command Center', 'ACTIVE', 1, CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO job_levels (id, tenant_id, level_code, name, hierarchy_rank, status, is_active, created_at) VALUES (62, 1, 'LVL-SR', 'Senior Staff', 10, 'ACTIVE', 1, CURRENT_TIMESTAMP)")
        conn.execute("INSERT INTO positions (id, tenant_id, position_code, name, organization_unit_id, job_level_id, status, is_active, created_at) VALUES (63, 1, 'POS-SG', 'Senior Guard', 61, 62, 'ACTIVE', 1, CURRENT_TIMESTAMP)")
        conn.execute(
            """
            INSERT OR IGNORE INTO clients (
                id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, created_at
            ) VALUES (
                17, 'Rehire Client', 'Jl Client', 'client.rehire@test.local',
                '021000', 'Client PIC', 'HR', '0817000', CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO shifts (id, name, start_time, end_time, created_at)
            VALUES (7, 'Rehire Shift', '08:00', '17:00', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO sites (id, client_id, name, address, created_at)
            VALUES (31, 17, 'Rehire Site', 'Jl Rehire Site', CURRENT_TIMESTAMP)
            """
        )
        for employee_id, number, status, position in (
            (9601, "EMP-REH-P6", "terminated", "Former Guard"),
            (9602, "EMP-REH-BLOCK", "terminated", "Blocked Guard"),
            (9603, "EMP-REH-DUP", "terminated", "Duplicate Guard"),
        ):
            conn.execute(
                """
                INSERT INTO employee_employments (
                    employee_id, tenant_id, employee_number, employment_status,
                    employment_type, join_date, last_working_date, exit_reason,
                    department_name, position_name, job_level_name, created_at, updated_at
                ) VALUES (?, 1, ?, ?, 'contract', '2025-01-01', '2025-12-31', 'Contract ended',
                    'Operations', ?, 'Staff', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT(employee_id) DO UPDATE SET
                    employment_status = excluded.employment_status,
                    last_working_date = excluded.last_working_date,
                    exit_reason = excluded.exit_reason,
                    department_name = excluded.department_name,
                    position_name = excluded.position_name,
                    job_level_name = excluded.job_level_name,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (employee_id, number, status, position),
            )
        conn.execute(
            """
            INSERT INTO employee_employment_periods (
                tenant_id, employee_id, period_number, employee_number,
                start_date, end_date, entry_type, exit_type, exit_reason,
                eligible_for_rehire, status, source, created_at, created_by_user_id
            ) VALUES
                (1, 9601, 1, 'EMP-REH-P6', '2025-01-01', '2025-12-31', 'INITIAL', 'CONTRACT_END', 'Contract ended', 1, 'ENDED', 'phase6_fixture', CURRENT_TIMESTAMP, 960),
                (1, 9602, 1, 'EMP-REH-BLOCK', '2025-01-01', '2025-12-31', 'INITIAL', 'TERMINATED', 'Policy block', 0, 'ENDED', 'phase6_fixture', CURRENT_TIMESTAMP, 960),
                (1, 9603, 1, 'EMP-REH-DUP', '2025-01-01', '2025-12-31', 'INITIAL', 'CONTRACT_END', 'Contract ended', 1, 'ENDED', 'phase6_fixture', CURRENT_TIMESTAMP, 960)
            """
        )
        conn.execute("UPDATE employees SET tenant_id = 2, employee_number = 'EMP-REH-DUP' WHERE id = 9604")
        conn.commit()
    finally:
        conn.close()
    return db_path


def _actor(user_id=960, *, role="tenant_admin", approve=False, apply=False):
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


def _rehire_payload(**overrides):
    payload = {
        "employee_id": 9601,
        "rehire_date": date.today().isoformat(),
        "reason": "Rehire experienced guard",
        "notes": "Phase 6 backend test",
        "employment_type": "contract",
        "department_id": 61,
        "position_id": 63,
        "job_level_id": 62,
        "contract_number": "REH-PKWT-P6",
        "contract_end_date": "2026-12-31",
        "assignment_payload": {
            "site_id": 31,
        },
        "account_policy": "REACTIVATE_ON_APPLY",
    }
    payload.update(overrides)
    return payload


def test_rehire_lookup_draft_submit_approve_apply_and_history(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    audit_events = []
    try:
        service = RehireService(conn, audit_hook=audit_events.append)
        lookup = service.lookup_former_employees(_actor(), "former")
        former = next(item for item in lookup if item["id"] == 9601)
        assert former["eligibility"]["eligible"] is True

        draft = service.create_draft(_actor(), _rehire_payload())
        assert draft["movement_type"] == "REHIRE"
        assert draft["request_status"] == "DRAFT"
        assert draft["eligibility"]["latest_period"]["status"] == "ENDED"

        submitted = service.submit_request(_actor(), draft["id"])
        assert submitted["request_status"] == "PENDING_APPROVAL"
        approved = service.approve_request(_actor(961, approve=True), draft["id"])
        assert approved["request_status"] == "APPROVED"
        applied = service.apply_request(_actor(961, approve=True, apply=True), draft["id"])
        assert applied["request_status"] == "APPLIED"
        assert applied["integration_status"]["assignment"]["status"] == "applied"
        assert applied["integration_status"]["assignment"]["assignment"]["site_id"] == 31
        assert applied["integration_status"]["account"]["status"] == "applied"
        assert applied["integration_status"]["account"]["user"]["id"] == 963

        employee = conn.execute("SELECT is_active FROM employees WHERE id=9601").fetchone()
        employment = conn.execute("SELECT employment_status, position_name, join_date FROM employee_employments WHERE employee_id=9601").fetchone()
        contract = conn.execute("SELECT contract_number, contract_status, is_active FROM employee_contracts WHERE employee_id=9601 ORDER BY id DESC LIMIT 1").fetchone()
        assignment = conn.execute("SELECT employee_id, employee_user_id, site_id, status FROM assignments WHERE employee_id=9601 ORDER BY id DESC LIMIT 1").fetchone()
        account = conn.execute("SELECT is_active FROM users WHERE id=963").fetchone()
        periods = conn.execute("SELECT id, period_number, entry_type, previous_period_id, status FROM employee_employment_periods WHERE employee_id=9601 ORDER BY period_number").fetchall()
        snapshot = conn.execute("SELECT after_snapshot_json FROM employee_movement_requests WHERE id=?", (draft["id"],)).fetchone()
        assert employee["is_active"] == 1
        assert dict(employment) == {"employment_status": "active", "position_name": "Senior Guard", "join_date": date.today().isoformat()}
        assert dict(contract) == {"contract_number": "REH-PKWT-P6", "contract_status": "active", "is_active": 1}
        assert dict(assignment) == {"employee_id": 9601, "employee_user_id": 963, "site_id": 31, "status": "ACTIVE"}
        assert account["is_active"] == 1
        assert [period["period_number"] for period in periods] == [1, 2]
        assert periods[1]["entry_type"] == "REHIRE"
        assert periods[1]["previous_period_id"] == periods[0]["id"]
        assert '"integration_status"' in snapshot["after_snapshot_json"]
        assert '"operational_assignment_snapshot"' in snapshot["after_snapshot_json"]
        history = service.get_history(_actor(), 9601)
        assert history[0]["request_status"] == "APPLIED"
        assert any(event["action"] == "employee_rehire_apply" for event in audit_events)
    finally:
        conn.close()


def test_rehire_duplicate_eligibility_idempotency_and_rollback(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        with pytest.raises(EmployeeValidationError) as blocked:
            service.create_draft(_actor(), _rehire_payload(employee_id=9602))
        assert blocked.value.details["blockers"][0]["code"] == "not_eligible"

        with pytest.raises(EmployeeValidationError) as duplicate:
            service.create_draft(_actor(), _rehire_payload(employee_id=9603))
        assert duplicate.value.details["field"] == "employee_number"

        draft = service.create_draft(_actor(), _rehire_payload(rehire_number="REH-IDEMPOTENT-P6"))
        service.submit_request(_actor(), draft["id"])
        service.approve_request(_actor(961, approve=True), draft["id"])
        service.apply_request(_actor(961, approve=True, apply=True), draft["id"])
        with pytest.raises(EmployeeValidationError):
            service.apply_request(_actor(961, approve=True, apply=True), draft["id"])

        conn.execute("UPDATE employee_employment_periods SET eligible_for_rehire = 1 WHERE employee_id = 9602")
        future = service.create_draft(
            _actor(962, role="hr_superadmin"),
            _rehire_payload(
                employee_id=9602,
                rehire_number="REH-ROLLBACK-P6",
                rehire_date=(date.today() + timedelta(days=5)).isoformat(),
            ),
        )
        service.submit_request(_actor(962, role="hr_superadmin"), future["id"])
        service.approve_request(_actor(962, role="hr_superadmin", approve=True), future["id"])
        with pytest.raises(EmployeeValidationError):
            service.apply_request(_actor(962, role="hr_superadmin", approve=True, apply=True), future["id"])
        failed = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id=?", (future["id"],)).fetchone()
        assert failed["request_status"] == "SCHEDULED"
        assert failed["apply_error"] is None
    finally:
        conn.close()
