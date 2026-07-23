import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import app as presensi
from services.employee import EffectiveDateProcessingService, EmployeeValidationError, MovementService, RehireService
from test_employee_movement_status_rehire_phase4 import _payload, movement_phase4_db
from test_employee_movement_status_rehire_phase6 import _rehire_payload, rehire_phase6_db


def _actor(user_id=940, *, role="hr_superadmin", tenant_id=1):
    return {
        "id": user_id,
        "role": role,
        "tenant_id": tenant_id,
        "permissions": {
            "manage_employees": True,
            "manage_employees_view": True,
            "manage_employees_actions": True,
            "employee_movement.create": True,
            "employee_movement.approve": True,
            "employee_movement.apply": True,
        },
    }


def test_phase9_blocks_duplicate_open_field_effective_date_conflict(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        service = MovementService(conn)
        first = service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P9-CONFLICT-A",
                movement_type="MUTATION",
                items=[{"field_name": "department_name", "after_value": "Command Center"}],
            ),
        )
        with pytest.raises(EmployeeValidationError) as duplicate:
            service.create_request(
                _actor(),
                _payload(
                    movement_number="MOV-P9-CONFLICT-B",
                    movement_type="MUTATION",
                    items=[{"field_name": "department_name", "after_value": "Field Ops"}],
                ),
            )
        allowed = service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P9-CONFLICT-C",
                items=[{"field_name": "job_level_name", "after_value": "Senior Staff"}],
            ),
        )
        assert first["request_status"] == "DRAFT"
        assert duplicate.value.details["field"] == "department_name"
        assert allowed["request_status"] == "DRAFT"
    finally:
        conn.close()


def test_phase9_contract_stale_and_terminated_employee_apply_guards(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        service = MovementService(conn)
        conn.execute(
            """
            INSERT INTO employee_contracts (
                employee_id, employment_id, contract_number, contract_type,
                contract_status, start_date, end_date, notes, is_active,
                migration_source, created_at, created_by_user_id
            )
            SELECT 9401, id, 'P9-ACTIVE', 'contract', 'active', '2026-01-01',
                   '2026-12-31', 'Phase 9 active contract', 1,
                   'phase9_fixture', CURRENT_TIMESTAMP, 940
            FROM employee_employments WHERE employee_id = 9401
            """
        )
        contract_move = service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P9-CONTRACT-STALE",
                movement_type="CONTRACT_EXTENSION",
                items=[{"field_name": "contract_end_date", "after_value": "2027-12-31"}],
            ),
        )
        service.submit_request(_actor(), contract_move["id"])
        service.approve_request(_actor(), contract_move["id"])
        conn.execute("UPDATE employee_contracts SET end_date = '2026-11-30' WHERE employee_id = 9401 AND is_active = 1")
        with pytest.raises(EmployeeValidationError) as stale:
            service.apply_approved_request(_actor(), contract_move["id"])

        promotion = service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P9-TERMINATED",
                items=[{"field_name": "position_name", "after_value": "Lead Guard"}],
            ),
        )
        service.submit_request(_actor(), promotion["id"])
        service.approve_request(_actor(), promotion["id"])
        conn.execute("UPDATE employees SET is_active = 0 WHERE id = 9401")
        conn.execute("UPDATE employee_employments SET employment_status = 'terminated' WHERE employee_id = 9401")
        with pytest.raises(EmployeeValidationError) as terminated:
            service.apply_approved_request(_actor(), promotion["id"])

        contract_status = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id=?", (contract_move["id"],)).fetchone()
        promotion_status = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id=?", (promotion["id"],)).fetchone()
        assert stale.value.details["field"] == "contract_end_date"
        assert "employee sudah tidak aktif" in str(terminated.value)
        assert contract_status["request_status"] == "FAILED"
        assert promotion_status["request_status"] == "FAILED"
    finally:
        conn.close()


def test_phase9_rehire_duplicate_after_apply_and_audit_redaction(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    audit_events = []
    try:
        service = RehireService(conn, audit_hook=audit_events.append)
        draft = service.create_draft(_actor(user_id=960, role="tenant_admin"), _rehire_payload(rehire_number="REH-P9-APPLY"))
        service.submit_request(_actor(user_id=960, role="tenant_admin"), draft["id"])
        service.approve_request(_actor(user_id=962), draft["id"])
        service.apply_request(_actor(user_id=962), draft["id"])
        with pytest.raises(EmployeeValidationError) as duplicate:
            service.create_draft(_actor(user_id=962), _rehire_payload(rehire_number="REH-P9-DUPLICATE"))

        serialized_audit = json.dumps(audit_events, sort_keys=True)
        blocker_codes = {item["code"] for item in duplicate.value.details["blockers"]}
        assert "employee_active" in blocker_codes
        assert "former.p6@test.local" not in serialized_audit
        assert '"email": "[REDACTED]"' in serialized_audit
        assert "[SNAPSHOT_REDACTED]" in serialized_audit
    finally:
        conn.close()


def test_phase9_scheduler_respects_tenant_scope_and_keeps_partial_failures_isolated(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._ensure_employee_movement_status_rehire_schema(conn)
        service = MovementService(conn)
        processor = EffectiveDateProcessingService(conn)
        due = service.create_request(
            _actor(),
            _payload(
                movement_number="MOV-P9-SCOPED-DUE",
                movement_type="MUTATION",
                items=[{"field_name": "department_name", "after_value": "Command Center"}],
            ),
        )
        service.submit_request(_actor(), due["id"])
        service.approve_request(_actor(), due["id"])
        scoped = processor.process_due_requests(_actor(user_id=942, role="supervisor", tenant_id=1), as_of_date=date.today().isoformat())
        conn.commit()

        other_tenant = conn.execute("SELECT request_status, applied_at FROM employee_movement_requests WHERE id = 9499").fetchone()
        own_tenant = conn.execute("SELECT request_status, apply_error FROM employee_movement_requests WHERE id = ?", (due["id"],)).fetchone()
        assert scoped["selected"] == 1
        assert scoped["applied"] == 1
        assert dict(other_tenant) == {"request_status": "DRAFT", "applied_at": None}
        assert dict(own_tenant) == {"request_status": "APPLIED", "apply_error": None}
    finally:
        conn.close()
