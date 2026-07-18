import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app as presensi
from services.employee import EffectiveDateProcessingService, MovementService, RehireService
from test_employee_movement_status_rehire_phase4 import _payload, movement_phase4_db


def _actor(user_id=940):
    return {
        "id": user_id,
        "role": "hr_superadmin",
        "tenant_id": 1,
        "permissions": {
            "manage_employees": True,
            "manage_employees_actions": True,
            "employee_movement.create": True,
            "employee_movement.approve": True,
            "employee_movement.apply": True,
        },
    }


def _seed_rehire_candidate(conn):
    conn.execute(
        """
        INSERT OR IGNORE INTO sites (id, name, address, created_at)
        VALUES (8, 'Phase 8 Rehire Site', 'Jl Phase 8', CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO users (id, email, name, role, password_hash, is_active, tier, tenant_id, created_at)
        VALUES (980, 'rehire.phase8@test.local', 'rehire.phase8@test.local', 'employee', 'hash', 0, 'enterprise', 1, CURRENT_TIMESTAMP)
        """
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO employees (
            id, nik, name, email, no_hp, address, gender, status_nikah,
            is_active, created_at, tenant_id, employee_number
        ) VALUES (
            9801, 'EMP-REH-P8', 'Rehire Phase Eight', 'rehire.phase8@test.local',
            '0898000001', 'Jl Rehire 8', 'Laki-laki', 'Belum Menikah',
            0, CURRENT_TIMESTAMP, 1, 'EMP-REH-P8'
        )
        """
    )
    conn.execute(
        """
        INSERT INTO employee_employments (
            employee_id, tenant_id, employee_number, employment_status,
            employment_type, join_date, last_working_date, exit_reason,
            department_name, position_name, job_level_name, created_at, updated_at
        ) VALUES (
            9801, 1, 'EMP-REH-P8', 'terminated', 'contract', '2025-01-01',
            '2025-12-31', 'Contract ended', 'Operations', 'Guard', 'Staff',
            CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
        )
        ON CONFLICT(employee_id) DO UPDATE SET
            employment_status = excluded.employment_status,
            last_working_date = excluded.last_working_date,
            exit_reason = excluded.exit_reason,
            updated_at = CURRENT_TIMESTAMP
        """
    )
    conn.execute(
        """
        INSERT INTO employee_employment_periods (
            tenant_id, employee_id, period_number, employee_number,
            start_date, end_date, entry_type, exit_type, exit_reason,
            eligible_for_rehire, status, source, created_at, created_by_user_id
        ) VALUES (
            1, 9801, 1, 'EMP-REH-P8', '2025-01-01', '2025-12-31',
            'INITIAL', 'CONTRACT_END', 'Contract ended', 1, 'ENDED',
            'phase8_fixture', CURRENT_TIMESTAMP, 940
        )
        """
    )


def test_phase8_effective_date_processor_due_skip_failure_and_retry(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    audit_events = []
    try:
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        _seed_rehire_candidate(conn)
        movement_service = MovementService(conn, audit_hook=audit_events.append)
        rehire_service = RehireService(conn, audit_hook=audit_events.append)
        processor = EffectiveDateProcessingService(conn, audit_hook=audit_events.append)

        due_success = movement_service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P8-DUE",
                items=[{"field_name": "department_name", "after_value": "Command Center"}],
            ),
        )
        movement_service.submit_request(_actor(), due_success["id"])
        movement_service.approve_request(_actor(), due_success["id"])

        due_failure = movement_service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P8-FAIL",
                items=[{"field_name": "job_level_name", "after_value": "Senior Staff"}],
            ),
        )
        movement_service.submit_request(_actor(), due_failure["id"])
        movement_service.approve_request(_actor(), due_failure["id"])
        conn.execute("UPDATE employee_employments SET job_level_name = 'Lead', updated_at = CURRENT_TIMESTAMP WHERE employee_id = 9401")

        future = movement_service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P8-FUTURE",
                effective_date=(date.today() + timedelta(days=5)).isoformat(),
                items=[{"field_name": "position_name", "after_value": "Future Guard"}],
            ),
        )
        movement_service.submit_request(_actor(), future["id"])
        movement_service.approve_request(_actor(), future["id"])

        rehire = rehire_service.create_draft(
            _actor(),
            {
                "employee_id": 9801,
                "rehire_number": "REH-P8-DUE",
                "rehire_date": date.today().isoformat(),
                "reason": "Scheduled rehire phase 8",
                "employment_type": "contract",
                "department_name": "Command Center",
                "position_name": "Rehire Guard",
                "assignment_payload": {"site_id": 8},
                "reactivate_account": True,
            },
        )
        rehire_service.submit_request(_actor(), rehire["id"])
        rehire_service.approve_request(_actor(), rehire["id"])

        first_run = processor.process_due_requests(_actor(), as_of_date=date.today().isoformat())
        conn.commit()

        assert first_run["selected"] == 3
        assert first_run["applied"] == 2
        assert first_run["failed"] == 1
        assert {item["movement_number"]: item["status"] for item in first_run["results"]} == {
            "MOV-P8-DUE": "applied",
            "MOV-P8-FAIL": "failed",
            "REH-P8-DUE": "applied",
        }

        failed = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id=?", (due_failure["id"],)).fetchone()
        future_row = conn.execute("SELECT request_status, applied_at FROM employee_movement_requests WHERE id=?", (future["id"],)).fetchone()
        assert failed["request_status"] == "FAILED"
        assert "Movement conflict" in failed["apply_error"]
        assert dict(future_row) == {"request_status": "SCHEDULED", "applied_at": None}

        second_run = processor.process_due_requests(_actor(), as_of_date=date.today().isoformat())
        assert second_run["selected"] == 0

        conn.execute(
            """
            UPDATE employee_movement_request_items
            SET before_value = 'Lead', before_display = 'Lead'
            WHERE movement_request_id = ? AND field_name = 'job_level_name'
            """,
            (due_failure["id"],),
        )
        retry_run = processor.process_due_requests(_actor(), as_of_date=date.today().isoformat(), retry_failed=True)
        conn.commit()

        retried = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id=?", (due_failure["id"],)).fetchone()
        assert retry_run["selected"] == 1
        assert retry_run["applied"] == 1
        assert dict(retried) == {"request_status": "APPLIED", "apply_error": None}
        assert any(event["action"] == "employee_effective_date_apply_failed" for event in audit_events)
    finally:
        conn.close()


def test_phase8_cli_command_json_output(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    runner = flask_app.test_cli_runner()

    result = runner.invoke(
        args=[
            "employee-effective-date-apply",
            "--as-of",
            date.today().isoformat(),
            "--json-output",
        ]
    )

    assert result.exit_code == 0
    assert '"selected": 0' in result.output
