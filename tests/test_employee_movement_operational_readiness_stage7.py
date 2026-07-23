import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import MovementService, RehireService
from test_employee_movement_status_rehire_phase4 import _payload as _movement_payload
from test_employee_movement_status_rehire_phase4 import movement_phase4_db
from test_employee_movement_status_rehire_phase6 import _actor, _rehire_payload, rehire_phase6_db


def _movement_actor():
    return {
        "id": 940,
        "role": "hr_superadmin",
        "tenant_id": 1,
        "permissions": {
            "manage_employees": True,
            "manage_employees_actions": True,
            "employee_movement.create": True,
        },
    }


def test_draft_and_submit_have_distinct_workflow_actor_semantics(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(_actor(960), _rehire_payload())
        draft_row = conn.execute(
            "SELECT created_by_user_id, created_at, requested_by_user_id, requested_at FROM employee_movement_requests WHERE id = ?",
            (draft["id"],),
        ).fetchone()
        assert draft_row["created_by_user_id"] == 960
        assert draft_row["created_at"]
        assert draft_row["requested_by_user_id"] is None
        assert draft_row["requested_at"] is None

        service.submit_request(_actor(960), draft["id"])
        submitted = conn.execute(
            "SELECT requested_by_user_id, requested_at FROM employee_movement_requests WHERE id = ?",
            (draft["id"],),
        ).fetchone()
        assert submitted["requested_by_user_id"] == 960
        assert submitted["requested_at"]
    finally:
        conn.close()


def test_movement_draft_gets_requester_only_when_submitted(movement_phase4_db):
    conn = sqlite3.connect(movement_phase4_db)
    conn.row_factory = sqlite3.Row
    try:
        service = MovementService(conn)
        draft = service.create_request(_movement_actor(), _movement_payload())
        before_submit = conn.execute(
            "SELECT created_by_user_id, requested_by_user_id, requested_at FROM employee_movement_requests WHERE id = ?",
            (draft["id"],),
        ).fetchone()
        assert before_submit["created_by_user_id"] == 940
        assert before_submit["requested_by_user_id"] is None
        assert before_submit["requested_at"] is None

        service.submit_request(_movement_actor(), draft["id"])
        after_submit = conn.execute(
            "SELECT requested_by_user_id, requested_at FROM employee_movement_requests WHERE id = ?",
            (draft["id"],),
        ).fetchone()
        assert after_submit["requested_by_user_id"] == 940
        assert after_submit["requested_at"]
    finally:
        conn.close()


def test_stage7_action_dialog_loading_lock_and_timeline_are_wired():
    root = Path(presensi.__file__).resolve().parent
    template = (root / "templates/dashboard/employees/movement_status.html").read_text(encoding="utf-8")
    script = (root / "static/js/employee_movement_status.js").read_text(encoding="utf-8")

    assert "data-workflow-action-modal" in template
    assert "data-workflow-action-reason" in template
    assert "data-workflow-action-error" in template
    assert "prompt(" not in script
    assert "confirm(" not in script
    assert "const inFlightActions = new Set()" in script
    assert "if (inFlightActions.has(actionKey)) return" in script
    assert 'actionSubmitButton.textContent = "Memproses..."' in script
    assert 'setAttribute("aria-busy", "true")' in script
    assert "const workflowTimeline = (record = {})" in script
    assert "Diajukan requester" in script
    assert "Disetujui approver" in script
    assert "Diterapkan applier" in script
    assert "Retry Apply" in script
    assert "movement-operational-alert" in script
