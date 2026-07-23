import sqlite3
import sys
import json
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from services.employee import EmploymentService, MovementService, RehireService
from services.employee.errors import EmployeeValidationError
from services.employee.validation import validate_employment
from test_employee_movement_status_rehire_phase6 import (
    _actor,
    _rehire_payload,
    rehire_phase6_db,
)
from test_employee_movement_status_rehire_phase4 import (
    _payload as _movement_payload,
    _session_user as _movement_session_user,
    movement_phase4_db,
)
import app as presensi


def test_blacklisted_is_a_valid_persisted_employment_status():
    payload = validate_employment({"employment_status": "blacklisted"})
    assert payload.employment_status == "blacklisted"


def test_create_movement_modal_has_visible_validation_and_api_error_alert():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employees/movement_status.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_movement_status.js").read_text(encoding="utf-8")

    assert "data-movement-modal-message" in template
    assert 'role="alert"' in template
    assert "Create Movement gagal. Lengkapi atau perbaiki:" in script
    assert "Create Movement gagal: ${error.message" in script
    assert 'movementSubmitButton.textContent = "Menyimpan..."' in script
    assert 'event.target.closest("[data-movement-open-create]")' in script
    assert 'root.querySelectorAll("[data-movement-open-create]")' not in script
    assert "filename='js/employee_movement_status.js') }}?v=" in template
    assert "Minimal opener fallback" not in template
    assert 'href="#create-movement-modal"' not in template
    assert 'id="create-movement-modal"' not in template
    assert ".movement-modal:target" not in template


def test_direct_employment_edit_cannot_set_or_release_exit_status(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        service = EmploymentService(conn)
        actor = _actor(940, role="hr_superadmin")
        current = dict(conn.execute("SELECT * FROM employee_employments WHERE employee_id = 9401").fetchone())
        with pytest.raises(EmployeeValidationError) as direct_blacklist:
            service.update_employment(actor, 9401, {**current, "employment_status": "blacklisted"})
        assert direct_blacklist.value.details["required_flow"] == "employee_movement_or_rehire"

        conn.execute("UPDATE employee_employments SET employment_status = 'blacklisted' WHERE employee_id = 9401")
        current["employment_status"] = "active"
        with pytest.raises(EmployeeValidationError) as direct_release:
            service.update_employment(actor, 9401, current)
        assert direct_release.value.details["before_status"] == "blacklisted"
    finally:
        conn.close()


def test_legacy_toggle_status_route_is_retired(movement_phase4_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    with flask_app.test_client() as client:
        _movement_session_user(client)
        response = client.post(
            "/dashboard/admin/employees/9401/toggle-status",
            headers={"X-CSRF-Token": "csrf-phase4-movement"},
        )
    # Global endpoint permission may reject this legacy route before its handler.
    # Both outcomes block the bypass; authorized callers receive the explicit 410.
    assert response.status_code in {403, 410}
    if response.status_code == 410:
        assert response.get_json()["code"] == "employee_status_toggle_retired"
        assert response.get_json()["details"]["required_flow"] == "movement_or_rehire"


def test_blacklisted_employee_is_hidden_and_blocked_from_rehire(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE employees SET is_active = 0 WHERE id = 9602")
        conn.execute("UPDATE employee_employments SET employment_status = 'blacklisted' WHERE employee_id = 9602")
        conn.execute("UPDATE employee_employment_periods SET eligible_for_rehire = 1 WHERE employee_id = 9602")
        conn.commit()

        service = RehireService(conn)
        lookup = service.lookup_former_employees(_actor(), "block")
        assert all(row["id"] != 9602 for row in lookup)

        eligibility = service._eligibility(9602)
        assert eligibility["eligible"] is False
        assert eligibility["blockers"][0]["code"] == "employee_blacklisted"

        with pytest.raises(EmployeeValidationError) as blocked:
            service.create_draft(_actor(), _rehire_payload(employee_id=9602))
        assert blocked.value.details["blockers"][0]["code"] == "employee_blacklisted"
    finally:
        conn.close()


def test_retired_employee_remains_eligible_for_rehire(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE employee_employments SET employment_status = 'retired' WHERE employee_id = 9601")
        conn.execute("UPDATE employees SET is_active = 0 WHERE id = 9601")
        conn.commit()
        eligibility = RehireService(conn)._eligibility(9601)
        assert eligibility["eligible"] is True
        assert eligibility["blockers"] == []
        lookup = RehireService(conn).lookup_former_employees(_actor(), "former")
        assert any(item["id"] == 9601 for item in lookup)
    finally:
        conn.close()


def test_blacklist_controls_deactivate_and_make_period_not_rehirable(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE employee_employments SET employment_status = 'blacklisted' WHERE employee_id = 9601")
        controls = EmploymentService(conn).apply_status_lifecycle(
            _actor(),
            9601,
            before_status="terminated",
            after_status="blacklisted",
            effective_date="2026-07-22",
            reason="Policy block",
        )
        conn.commit()

        employee = conn.execute("SELECT is_active FROM employees WHERE id = 9601").fetchone()
        period = conn.execute(
            "SELECT eligible_for_rehire, status FROM employee_employment_periods WHERE employee_id = 9601 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert controls["eligible_for_rehire"] is False
        assert employee["is_active"] == 0
        assert period["eligible_for_rehire"] == 0
        assert period["status"] == "ENDED"
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("exit_status", "eligible_for_rehire"),
    [
        ("inactive", 1),
        ("resigned", 1),
        ("terminated", 1),
        ("retired", 1),
        ("blacklisted", 0),
    ],
)
def test_exit_status_movement_closes_root_account_assignment_and_period(
    movement_phase4_db,
    exit_status,
    eligible_for_rehire,
):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE users SET email = 'movement.p4@test.local' WHERE id = 941")
        conn.execute(
            """
            INSERT INTO employee_employment_periods (
                employee_id, tenant_id, period_number, start_date, entry_type,
                eligible_for_rehire, status, source, created_at, created_by_user_id
            ) VALUES (9401, 1, 1, '2026-01-01', 'INITIAL', 1, 'ACTIVE', 'test', CURRENT_TIMESTAMP, 940)
            """
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO clients (id, name, address, office_email, office_phone, pic_name, pic_title, pic_phone, created_at)
            VALUES (940, 'Lifecycle Client', 'Lifecycle', 'lifecycle@test.local', '021', 'PIC', 'HR', '081', CURRENT_TIMESTAMP)
            """
        )
        conn.execute(
            "INSERT OR IGNORE INTO sites (id, client_id, name, address, created_at) VALUES (940, 940, 'Lifecycle Site', 'Lifecycle', CURRENT_TIMESTAMP)"
        )
        conn.execute(
            """
            INSERT INTO assignments (employee_id, employee_user_id, site_id, start_date, status, created_at, updated_at)
            VALUES (9401, 941, 940, '2026-01-01', 'ACTIVE', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
            """
        )
        service = MovementService(conn)
        request_row = service.create_request(
            _actor(940, role="hr_superadmin"),
            _movement_payload(
                movement_type="EMPLOYMENT_STATUS_CHANGE",
                reason=f"Lifecycle transition to {exit_status}",
                items=[{"field_name": "employment_status", "after_value": exit_status}],
            ),
        )
        service.submit_request(_actor(940, role="hr_superadmin"), request_row["id"])
        service.approve_request(_actor(940, role="hr_superadmin", approve=True), request_row["id"])
        applied = service.apply_approved_request(
            _actor(940, role="hr_superadmin", approve=True, apply=True),
            request_row["id"],
        )
        conn.commit()

        employee = conn.execute("SELECT is_active FROM employees WHERE id = 9401").fetchone()
        account = conn.execute("SELECT is_active FROM users WHERE id = 941").fetchone()
        assignment = conn.execute("SELECT status, end_date FROM assignments WHERE employee_id = 9401").fetchone()
        period = conn.execute(
            "SELECT status, end_date, eligible_for_rehire, exit_type FROM employee_employment_periods WHERE employee_id = 9401"
        ).fetchone()
        employment = conn.execute(
            "SELECT employment_status, last_working_date, exit_reason FROM employee_employments WHERE employee_id = 9401"
        ).fetchone()

        assert applied["request_status"] == "APPLIED"
        assert employee["is_active"] == 0
        assert account["is_active"] == 0
        assert assignment["status"] == "ENDED"
        assert assignment["end_date"]
        assert period["status"] == "ENDED"
        assert period["end_date"]
        assert period["eligible_for_rehire"] == eligible_for_rehire
        assert period["exit_type"] == exit_status.upper()
        assert employment["employment_status"] == exit_status
        assert employment["last_working_date"]
        assert employment["exit_reason"]
    finally:
        conn.close()


def test_blacklist_release_only_enables_rehire_without_reactivation(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("UPDATE employees SET is_active = 0 WHERE id = 9401")
        conn.execute("UPDATE employee_employments SET employment_status = 'blacklisted' WHERE employee_id = 9401")
        conn.execute("UPDATE users SET email = 'movement.p4@test.local', is_active = 0 WHERE id = 941")
        conn.execute(
            """
            INSERT INTO employee_employment_periods (
                employee_id, tenant_id, period_number, start_date, end_date, entry_type,
                eligible_for_rehire, status, source, created_at, created_by_user_id
            ) VALUES (9401, 1, 1, '2025-01-01', '2025-12-31', 'INITIAL', 0, 'ENDED', 'test', CURRENT_TIMESTAMP, 940)
            """
        )
        service = MovementService(conn)
        request_row = service.create_request(
            _actor(940, role="hr_superadmin"),
            _movement_payload(
                movement_type="EMPLOYMENT_STATUS_CHANGE",
                reason="Blacklist review approved; employee remains inactive pending Rehire.",
                items=[{"field_name": "employment_status", "after_value": "inactive"}],
            ),
        )
        service.submit_request(_actor(940, role="hr_superadmin"), request_row["id"])
        service.approve_request(_actor(940, role="hr_superadmin", approve=True), request_row["id"])
        applied = service.apply_approved_request(
            _actor(940, role="hr_superadmin", approve=True, apply=True),
            request_row["id"],
        )
        conn.commit()

        employee = conn.execute("SELECT is_active FROM employees WHERE id = 9401").fetchone()
        account = conn.execute("SELECT is_active FROM users WHERE id = 941").fetchone()
        period = conn.execute(
            "SELECT eligible_for_rehire, status FROM employee_employment_periods WHERE employee_id = 9401"
        ).fetchone()
        lifecycle = json.loads(applied["after_snapshot_json"])["employment_status_lifecycle"]
        assert lifecycle["status"] == "blacklist_released_to_inactive"
        assert lifecycle["next_required_flow"] == "REHIRE"
        assert employee["is_active"] == 0
        assert account["is_active"] == 0
        assert period["eligible_for_rehire"] == 1
        assert period["status"] == "ENDED"
    finally:
        conn.close()


def test_applied_blacklist_movement_blocks_employee_end_to_end(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    try:
        conn.execute(
            """
            INSERT INTO employee_employment_periods (
                employee_id, tenant_id, period_number, start_date, entry_type,
                eligible_for_rehire, status, source, created_at, created_by_user_id
            ) VALUES (9401, 1, 1, '2026-01-01', 'INITIAL', 1, 'ACTIVE', 'test', CURRENT_TIMESTAMP, 940)
            """
        )
        conn.commit()
    finally:
        conn.close()

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase4-movement"}
    payload = _movement_payload(
        movement_type="EMPLOYMENT_STATUS_CHANGE",
        reason="Pelanggaran berat; employee diblokir permanen.",
        items=[
            {
                "field_name": "employment_status",
                "after_value": "blacklisted",
                "after_display": "Blacklisted / Terblokir",
                "value_type": "text",
            }
        ],
    )
    with flask_app.test_client() as client:
        _movement_session_user(client)
        created = client.post("/dashboard/admin/employees/movements", json=payload, headers=headers)
        movement_id = created.get_json()["data"]["id"]
        client.post(f"/dashboard/admin/employees/movements/{movement_id}/submit", json={}, headers=headers)
        client.post(f"/dashboard/admin/employees/movements/{movement_id}/approve", json={}, headers=headers)
        applied = client.post(f"/dashboard/admin/employees/movements/{movement_id}/apply", json={}, headers=headers)

    assert applied.status_code == 200
    assert applied.get_json()["data"]["employment_after"]["employment_status"] == "blacklisted"
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        employee = conn.execute("SELECT is_active FROM employees WHERE id = 9401").fetchone()
        period = conn.execute(
            "SELECT eligible_for_rehire, status FROM employee_employment_periods WHERE employee_id = 9401 ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert employee["is_active"] == 0
        assert period["eligible_for_rehire"] == 0
        assert period["status"] == "ENDED"
        assert RehireService(conn)._eligibility(9401)["blockers"][0]["code"] == "employee_blacklisted"
    finally:
        conn.close()
