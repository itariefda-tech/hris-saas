import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import EmployeeValidationError, RehireService
from test_employee_movement_status_rehire_phase6 import _actor, _rehire_payload, rehire_phase6_db


def test_keep_disabled_account_policy_is_applied_without_fake_pending_status(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(
            _actor(),
            _rehire_payload(rehire_number="REH-KEEP-DISABLED", account_policy="KEEP_DISABLED"),
        )
        service.submit_request(_actor(), draft["id"])
        service.approve_request(_actor(961, approve=True), draft["id"])
        applied = service.apply_request(_actor(961, approve=True, apply=True), draft["id"])
        conn.commit()

        employment = conn.execute(
            "SELECT department_id, department_name, position_id, position_name, job_level_id, job_level_name FROM employee_employments WHERE employee_id = 9601"
        ).fetchone()
        account = conn.execute("SELECT is_active FROM users WHERE id = 963").fetchone()
        assert applied["integration_status"]["account"]["status"] == "kept_disabled"
        assert applied["integration_status"]["account"]["policy"] == "KEEP_DISABLED"
        assert account["is_active"] == 0
        assert dict(employment) == {
            "department_id": 61,
            "department_name": "Command Center",
            "position_id": 63,
            "position_name": "Senior Guard",
            "job_level_id": 62,
            "job_level_name": "Senior Staff",
        }
    finally:
        conn.close()


def test_rehire_rejects_legacy_names_roster_fields_and_fake_payroll_hooks(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        with pytest.raises(EmployeeValidationError) as legacy_name:
            service.create_draft(_actor(), _rehire_payload(department_name="Free Text Department"))
        assert legacy_name.value.details["field"] == "department_name"

        with pytest.raises(EmployeeValidationError) as roster_owned:
            service.create_draft(
                _actor(),
                _rehire_payload(assignment_payload={"site_id": 31, "shift_id": 7, "work_mode": "onsite"}),
            )
        assert roster_owned.value.details["required_flow"] == "employee_roster"

        with pytest.raises(EmployeeValidationError) as fake_hook:
            service.create_draft(_actor(), _rehire_payload(payroll_payload={"payroll_group": "monthly"}))
        assert fake_hook.value.details["required_flow"] == "post_rehire_onboarding"
        assert fake_hook.value.details["unsupported_hooks"] == ["payroll"]
    finally:
        conn.close()


def test_rehire_ui_contains_only_structured_master_and_account_policy_fields():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employees/movement_status.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_movement_status.js").read_text(encoding="utf-8")
    assert 'name="department_id"' in template
    assert 'name="position_id"' in template
    assert 'name="job_level_id"' in template
    assert 'name="rehire_client_id"' in template
    assert 'name="rehire_site_id"' in template
    assert 'value="KEEP_DISABLED"' in template
    assert 'value="REACTIVATE_ON_APPLY"' in template
    assert 'name="assignment_payload"' not in template
    assert 'name="payroll_hooks"' not in template
    assert "parseKeyValuePayload" not in script
    assert "requested_from_ui" not in script
    assert "payload.assignment_payload = { site_id:" in script
