import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi
from services.employee import RehireService
from test_employee_movement_status_rehire_phase6 import _actor, _rehire_payload, rehire_phase6_db
from test_employee_movement_status_rehire_phase7 import _complete_onboarding, _session_user


def test_submit_sets_sla_notifies_approver_and_result_notifies_requester(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(_actor(960), _rehire_payload())
        submitted = service.submit_request(_actor(960), draft["id"])
        assert submitted["approval_due_at"]
        approver_notice = conn.execute(
            "SELECT * FROM notifications WHERE title = 'Approval Rehire menunggu' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert approver_notice is not None
        assert approver_notice["user_id"] != 960

        service.approve_request(_actor(961, approve=True), draft["id"])
        requester_notice = conn.execute(
            "SELECT * FROM notifications WHERE user_id = 960 AND title LIKE 'Rehire disetujui:%' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert requester_notice is not None
    finally:
        conn.close()


def test_sla_processor_is_idempotent_and_never_auto_approves(rehire_phase6_db):
    conn = sqlite3.connect(rehire_phase6_db)
    conn.row_factory = sqlite3.Row
    try:
        service = RehireService(conn)
        draft = service.create_draft(_actor(960), _rehire_payload())
        service.submit_request(_actor(960), draft["id"])
        conn.execute(
            "UPDATE employee_movement_requests SET approval_due_at = '2026-07-22 10:00:00' WHERE id = ?",
            (draft["id"],),
        )
        first = presensi._process_employee_workflow_approval_sla(conn, as_of="2026-07-22 12:00:00")
        second = presensi._process_employee_workflow_approval_sla(conn, as_of="2026-07-22 12:30:00")
        row = conn.execute(
            "SELECT request_status, approval_escalation_level, approval_escalated_at FROM employee_movement_requests WHERE id = ?",
            (draft["id"],),
        ).fetchone()
        assert first["escalations"] == 1
        assert first["auto_approved"] == 0
        assert second["escalations"] == 0
        assert second["notifications_created"] == 0
        assert row["request_status"] == "PENDING_APPROVAL"
        assert row["approval_escalation_level"] == 1
        assert row["approval_escalated_at"]
    finally:
        conn.close()


def test_http_workflow_action_replays_same_idempotency_key(rehire_phase6_db):
    _complete_onboarding(rehire_phase6_db)
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    headers = {"X-CSRF-Token": "csrf-phase7-rehire", "Idempotency-Key": "stage8-submit-once"}
    with flask_app.test_client() as client:
        _session_user(client)
        created = client.post(
            "/dashboard/admin/employees/rehire-requests",
            json=_rehire_payload(),
            headers={"X-CSRF-Token": "csrf-phase7-rehire"},
        )
        assert created.status_code == 201, created.get_data(as_text=True)
        request_id = created.get_json()["data"]["id"]
        first = client.post(f"/dashboard/admin/employees/rehire-requests/{request_id}/submit", json={}, headers=headers)
        second = client.post(f"/dashboard/admin/employees/rehire-requests/{request_id}/submit", json={}, headers=headers)
        inbox = client.get("/dashboard/admin/approvals")
    assert first.status_code == 200
    assert second.status_code == 200
    assert second.get_json()["data"]["idempotent_replay"] is True
    assert second.get_json()["data"]["id"] == request_id
    assert inbox.status_code == 200
    assert "Movement & Rehire" in inbox.get_data(as_text=True)
    assert second.get_json()["data"]["movement_number"] in inbox.get_data(as_text=True)


def test_approval_inbox_and_action_idempotency_are_wired_to_existing_ui():
    root = Path(presensi.__file__).resolve().parent
    approvals = (root / "templates/dashboard/admin_approvals.html").read_text(encoding="utf-8")
    movement_script = (root / "static/js/employee_movement_status.js").read_text(encoding="utf-8")
    assert 'data-tab="movement"' in approvals
    assert "Movement & Rehire" in approvals
    assert "Tidak ada Movement/Rehire menunggu approval" in approvals
    assert "tidak pernah melakukan auto-approve" in approvals
    assert 'headers: { "Idempotency-Key": idempotencyKey }' in movement_script
    assert "window.crypto?.randomUUID?.()" in movement_script
