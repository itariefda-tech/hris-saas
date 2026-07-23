import json
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import EmployeeValidationError, MovementService
from test_employee_movement_status_rehire_phase4 import _payload, _session_user, movement_phase4_db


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


def _seed_masters_and_assignment(conn):
    conn.execute(
        "INSERT INTO departments (id, tenant_id, unit_code, name, status, is_active, created_at) VALUES (4101, 1, 'DEPT-OPS2', 'Operations Two', 'ACTIVE', 1, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO departments (id, tenant_id, unit_code, name, status, is_active, created_at) VALUES (4199, 2, 'DEPT-OTHER', 'Other Tenant Department', 'ACTIVE', 1, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        "INSERT INTO job_levels (id, tenant_id, level_code, name, hierarchy_rank, status, is_active, created_at) VALUES (4201, 1, 'LVL-SR2', 'Senior Two', 20, 'ACTIVE', 1, CURRENT_TIMESTAMP)"
    )
    conn.execute(
        """
        INSERT INTO positions (
            id, tenant_id, position_code, name, organization_unit_id, job_level_id,
            status, is_active, created_at
        ) VALUES (4301, 1, 'POS-LEAD2', 'Lead Guard Two', 4101, 4201, 'ACTIVE', 1, CURRENT_TIMESTAMP)
        """
    )
    for client_id, name in ((4401, "Old Client"), (4402, "New Client")):
        conn.execute(
            """
            INSERT INTO clients (
                id, tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, is_active, created_at
            ) VALUES (?, 1, ?, 'Address', ?, '021', 'PIC', 'HR', '081', 1, CURRENT_TIMESTAMP)
            """,
            (client_id, name, f"{client_id}@test.local"),
        )
    for site_id, client_id, name in ((4501, 4401, "Old Site"), (4502, 4402, "New Site")):
        conn.execute(
            """
            INSERT INTO sites (id, tenant_id, client_id, name, address, is_active, created_at)
            VALUES (?, 1, ?, ?, 'Address', 1, CURRENT_TIMESTAMP)
            """,
            (site_id, client_id, name),
        )
    conn.execute("UPDATE users SET email = 'movement.p4@test.local' WHERE id = 941")
    conn.execute(
        """
        INSERT INTO assignments (
            employee_id, employee_user_id, tenant_id, client_id, site_id, branch_id,
            job_title, start_date, status, created_at, updated_at
        ) VALUES (9401, 941, 1, 4401, 4501, 4501, 'Guard', '2026-01-01', 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
        """
    )
    conn.commit()


def _apply(service, payload):
    draft = service.create_request(_actor(), payload)
    service.submit_request(_actor(), draft["id"])
    service.approve_request(_actor(), draft["id"])
    return service.apply_approved_request(_actor(), draft["id"])


def test_master_ids_sync_names_and_mutation_creates_new_assignment_period(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        _seed_masters_and_assignment(conn)
        service = MovementService(conn)
        promotion = _apply(
            service,
            _payload(
                movement_number="MOV-ORG-PROMOTION",
                items=[{"field_name": "position_id", "after_value": 4301}],
            ),
        )
        mutation = _apply(
            service,
            _payload(
                movement_number="MOV-ORG-MUTATION",
                movement_type="MUTATION",
                items=[{"field_name": "department_id", "after_value": 4101}],
                assignment_payload={"site_id": 4502},
            ),
        )
        conn.commit()

        employment = conn.execute(
            "SELECT position_id, position_name, department_id, organization_unit_id, department_name FROM employee_employments WHERE employee_id = 9401"
        ).fetchone()
        assignments = conn.execute(
            "SELECT site_id, client_id, status, start_date, end_date FROM assignments WHERE employee_id = 9401 ORDER BY id"
        ).fetchall()
        employee = conn.execute("SELECT client_id, site_id, branch_id FROM employees WHERE id = 9401").fetchone()

        assert promotion["employment_after"]["position_name"] == "Lead Guard Two"
        assert dict(employment) == {
            "position_id": 4301,
            "position_name": "Lead Guard Two",
            "department_id": 4101,
            "organization_unit_id": 4101,
            "department_name": "Operations Two",
        }
        assert mutation["assignment_after"]["site_id"] == 4502
        assert len(assignments) == 2
        assert assignments[0]["status"] == "ENDED"
        assert assignments[0]["end_date"] == (date.today() - timedelta(days=1)).isoformat()
        assert assignments[1]["status"] == "ACTIVE"
        assert assignments[1]["site_id"] == 4502
        assert assignments[1]["client_id"] == 4402
        assert assignments[1]["start_date"] == date.today().isoformat()
        assert dict(employee) == {"client_id": 4402, "site_id": 4502, "branch_id": 4502}
        snapshot = json.loads(mutation["after_snapshot_json"])["assignment_payload"]
        assert "shift_id" not in snapshot
        assert "work_mode" not in snapshot
        assert "default_work_mode" not in snapshot
    finally:
        conn.close()


def test_movement_rejects_cross_tenant_master_and_roster_owned_fields(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        _seed_masters_and_assignment(conn)
        service = MovementService(conn)
        with pytest.raises(EmployeeValidationError) as cross_tenant:
            service.create_request(
                _actor(),
                _payload(
                    movement_type="MUTATION",
                    items=[{"field_name": "department_id", "after_value": 4199}],
                    assignment_payload={"site_id": 4502},
                ),
            )
        assert cross_tenant.value.details["field"] == "department_id"

        with pytest.raises(EmployeeValidationError) as roster_owned:
            service.create_request(
                _actor(),
                _payload(
                    movement_type="ROTATION",
                    items=[{"field_name": "department_id", "after_value": 4101}],
                    assignment_payload={"site_id": 4502, "shift_id": 7, "work_mode": "onsite"},
                ),
            )
        assert roster_owned.value.details["required_flow"] == "employee_roster"
        assert set(roster_owned.value.details["forbidden_fields"]) == {"shift_id", "work_mode"}
    finally:
        conn.close()


def test_movement_page_scopes_master_data_to_current_tenant(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        _seed_masters_and_assignment(conn)
    finally:
        conn.close()
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _session_user(client)
        page = client.get("/dashboard/admin/employees/movement-status")
    html = page.get_data(as_text=True)
    assert page.status_code == 200
    assert "Operations Two" in html
    assert "Lead Guard Two" in html
    assert "Senior Two" in html
    assert "New Client" in html
    assert "New Site" in html
    assert "Other Tenant Department" not in html
    script = (Path(presensi.__file__).resolve().parent / "static/js/employee_movement_status.js").read_text(encoding="utf-8")
    assert "payload.assignment_payload = { site_id:" in script
    assert "payload.assignment_payload = { site_id: Number(form.elements.placement_site_id.value) }" in script
