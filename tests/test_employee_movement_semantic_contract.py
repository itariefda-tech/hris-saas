import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.employee import EmployeeValidationError, MovementService
from test_employee_movement_status_rehire_phase4 import _payload, movement_phase4_db
import app as presensi


def _actor():
    return {
        "id": 940,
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


def test_create_rejects_fields_outside_movement_type_contract(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        service = MovementService(conn)
        with pytest.raises(EmployeeValidationError) as promotion:
            service.create_request(
                _actor(),
                _payload(
                    movement_type="PROMOTION",
                    items=[{"field_name": "employment_status", "after_value": "blacklisted"}],
                ),
            )
        assert promotion.value.details["stage"] == "create"
        assert promotion.value.details["field"] == "employment_status"

        with pytest.raises(EmployeeValidationError) as contract:
            service.create_request(
                _actor(),
                _payload(
                    movement_type="CONTRACT_EXTENSION",
                    items=[{"field_name": "department_name", "after_value": "Finance"}],
                ),
            )
        assert contract.value.details["movement_type"] == "CONTRACT_EXTENSION"
        assert contract.value.details["field"] == "department_name"
    finally:
        conn.close()


def test_update_and_submit_revalidate_semantic_contract(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        service = MovementService(conn)
        draft = service.create_request(_actor(), _payload())
        with pytest.raises(EmployeeValidationError) as update_error:
            service.update_draft(
                _actor(),
                draft["id"],
                _payload(
                    movement_type="CONTRACT_EXTENSION",
                    items=[{"field_name": "position_name", "after_value": "Lead Guard"}],
                ),
            )
        assert update_error.value.details["stage"] == "update"

        conn.execute(
            "UPDATE employee_movement_request_items SET field_name = 'employment_status', after_value = 'inactive' WHERE movement_request_id = ? AND field_name = 'position_name'",
            (draft["id"],),
        )
        with pytest.raises(EmployeeValidationError) as submit_error:
            service.submit_request(_actor(), draft["id"])
        assert submit_error.value.details["stage"] == "submit"
        assert submit_error.value.details["field"] == "employment_status"
    finally:
        conn.close()


def test_contract_extension_supports_multiple_items_in_one_request(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        service = MovementService(conn)
        draft = service.create_request(
            _actor(),
            _payload(
                movement_type="CONTRACT_EXTENSION",
                reason="Renew contract through semantic multi-item request",
                items=[
                    {"field_name": "contract_number", "after_value": "PKWT-SEM-2027"},
                    {"field_name": "contract_type", "after_value": "contract"},
                    {"field_name": "contract_status", "after_value": "active"},
                    {"field_name": "contract_start_date", "after_value": "2027-01-01", "value_type": "date"},
                    {"field_name": "contract_end_date", "after_value": "2027-12-31", "value_type": "date"},
                    {"field_name": "contract_notes", "after_value": "Renewal 2027"},
                ],
            ),
        )
        assert len(draft["items"]) == 6
        service.submit_request(_actor(), draft["id"])
        service.approve_request(_actor(), draft["id"])
        applied = service.apply_approved_request(_actor(), draft["id"])
        conn.commit()

        contract = conn.execute(
            """
            SELECT contract_number, contract_type, contract_status, start_date, end_date, notes, is_active
            FROM employee_contracts WHERE employee_id = 9401 ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
        assert applied["request_status"] == "APPLIED"
        assert dict(contract) == {
            "contract_number": "PKWT-SEM-2027",
            "contract_type": "contract",
            "contract_status": "active",
            "start_date": "2027-01-01",
            "end_date": "2027-12-31",
            "notes": "Renewal 2027",
            "is_active": 1,
        }
    finally:
        conn.close()


def test_contract_extension_requires_end_date_at_create(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        with pytest.raises(EmployeeValidationError) as missing:
            MovementService(conn).create_request(
                _actor(),
                _payload(
                    movement_type="CONTRACT_EXTENSION",
                    items=[{"field_name": "contract_number", "after_value": "PKWT-INCOMPLETE"}],
                ),
            )
        assert missing.value.details["missing_fields"] == ["contract_end_date"]
    finally:
        conn.close()


def test_movement_ui_uses_contextual_fields_and_contract_multi_item_payload():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employees/movement_status.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_movement_status.js").read_text(encoding="utf-8")
    assert "data-movement-contract-fields" in template
    assert 'name="contract_end_date"' in template
    assert "movementFieldOptions" in script
    assert "syncMovementSemanticFields" in script
    assert '["contract_number", "contract_type", "contract_status", "contract_start_date", "contract_end_date", "contract_notes"]' in script
    assert "form.elements.contract_end_date.required = isContract" in script
