import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import EmployeeServiceForbidden, RehireService
from test_employee_movement_status_rehire_phase6 import _actor, _rehire_payload, rehire_phase6_db


def _generic_employee_manager(user_id: int) -> dict:
    return {
        "id": user_id,
        "role": "tenant_admin",
        "tenant_id": 1,
        "permissions": {"manage_employees": True, "manage_employees_actions": True},
    }


def test_rehire_request_approve_apply_require_separate_permissions(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        with pytest.raises(EmployeeServiceForbidden):
            service.create_draft(_generic_employee_manager(960), _rehire_payload())

        draft = service.create_draft(_actor(960), _rehire_payload())
        service.submit_request(_actor(960), draft["id"])

        with pytest.raises(EmployeeServiceForbidden):
            service.approve_request(_generic_employee_manager(961), draft["id"])
        approved = service.approve_request(_actor(961, approve=True), draft["id"])
        assert approved["request_status"] == "APPROVED"

        with pytest.raises(EmployeeServiceForbidden):
            service.apply_request(_actor(962, approve=True), draft["id"])
        applied = service.apply_request(_actor(962, apply=True), draft["id"])
        assert applied["request_status"] == "APPLIED"
    finally:
        conn.close()


def test_stage6_ui_uses_capabilities_and_rehire_modal_error_targeting():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employees/movement_status.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_movement_status.js").read_text(encoding="utf-8")

    assert 'id="movement-capabilities"' in template
    assert "movement_capabilities.request" in template
    assert "data-rehire-modal-message" in template
    assert "capabilities.approve" in script
    assert "capabilities.apply" in script
    assert "setRehireModalError(error)" in script
    assert '"assignment_payload.site_id": "rehire_site_id"' in script
    assert 'setAttribute("aria-invalid", "true")' in script


def test_stage6_permission_catalog_exposes_separate_workflow_roles():
    assert {
        "employee_movement.create",
        "employee_movement.approve",
        "employee_movement.apply",
        "employee_movement.cancel",
    } <= set(presensi.ROLE_PERMISSION_KEYS)
    assert presensi.ROLE_PERMISSION_LABELS["employee_movement.create"] == "Movement/Rehire: Requester"
    assert presensi.ROLE_PERMISSION_LABELS["employee_movement.approve"] == "Movement/Rehire: Approver"
    assert presensi.ROLE_PERMISSION_LABELS["employee_movement.apply"] == "Movement/Rehire: Applier"


def test_stage6_modal_has_one_controller_and_lists_sync_without_refresh():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employees/movement_status.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_movement_status.js").read_text(encoding="utf-8")

    assert ".movement-modal:target" not in template
    assert "Minimal opener fallback" not in template
    assert 'href="#create-movement-modal"' not in template
    assert 'id="create-movement-modal"' not in template
    assert script.count('querySelectorAll("[data-movement-open-create]")') == 1
    assert 'event.target.closest("[data-movement-open-create]")' not in script
    assert "movementOpenButtons.forEach" in script
    assert "const syncMovementRow = (movement)" in script
    assert "const syncRehireRow = (rehire)" in script
    assert "syncMovementRow(data);" in script
    assert "syncRehireRow(data);" in script
    assert "Refresh halaman untuk memperbarui posisi list" not in script
    assert "data-movement-total" in template
    assert "data-rehire-total" in template
