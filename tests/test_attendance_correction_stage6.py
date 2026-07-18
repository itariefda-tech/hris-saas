import json

import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _stage6_actor() -> presensi.User:
    return presensi.User(
        id=59000,
        email="stage6.approver@test.local",
        role="hr_superadmin",
        name="Stage6 Approver",
        tier="enterprise",
        tenant_id=50100,
    )


def test_stage6_correction_request_links_dry_run_without_writer_cutover(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_correction_stage6.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, branch_id, employee_name, employee_email,
                date, time, action, method, source, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50100, 50500, 50200, 50300, "Stage5 Worker", "stage5@test.local", "2026-07-18", "08:20", "checkin", "gps", "test", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    conn = presensi._db_connect()
    try:
        before_count = conn.execute("SELECT COUNT(*) AS total FROM attendance").fetchone()["total"]
    finally:
        conn.close()
    request_row = presensi._create_attendance_correction_request(
        {
            "employee_id": 50500,
            "work_date": "2026-07-18",
            "correction_type": "update_event",
            "before": {"checkin": "08:20"},
            "after": {"checkin": "08:05"},
            "reason": "Supervisor verified actual arrival time.",
        },
        _stage6_actor(),
        submit=True,
    )

    assert request_row["status"] == "PENDING"
    assert request_row["dry_run_calculation_key"]
    assert json.loads(request_row["dry_run_after_json"])["correction_preview_only"] is True

    approved = presensi._transition_attendance_correction_request(
        request_row["id"],
        action="APPROVE",
        actor=_stage6_actor(),
        note="Approved for dry-run review.",
    )

    assert approved["status"] == "APPROVED"

    conn = presensi._db_connect()
    try:
        after_count = conn.execute("SELECT COUNT(*) AS total FROM attendance").fetchone()["total"]
        history_actions = [
            row["action"]
            for row in conn.execute(
                "SELECT action FROM attendance_correction_histories WHERE correction_request_id = ? ORDER BY id",
                (request_row["id"],),
            ).fetchall()
        ]
    finally:
        conn.close()

    assert after_count == before_count
    assert history_actions == ["SUBMIT", "APPROVE"]


def test_stage6_report_detects_invalid_correction_contract(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_correction_stage6_invalid.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance_correction_requests (
                correction_key, correction_version, work_date, correction_type, status,
                before_json, after_json, reason, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            ("bad-stage6", presensi.ATTENDANCE_CORRECTION_VERSION, "2026-07-18", "unknown", "BROKEN", "{}", "{}", "bad", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._attendance_correction_data_quality_report(sample_limit=5)
    checks = {check["key"]: check for check in payload["checks"]}

    assert payload["ready_for_stage6"] is False
    assert checks["corrections_invalid_status_or_type"]["count"] == 1


def test_stage6_reject_requires_pending_and_records_history(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_correction_stage6_reject.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.commit()
    finally:
        conn.close()

    draft = presensi._create_attendance_correction_request(
        {
            "employee_id": 50500,
            "work_date": "2026-07-18",
            "correction_type": "missing_punch",
            "before": {},
            "after": {"checkout": "17:00"},
            "reason": "Employee forgot checkout.",
        },
        _stage6_actor(),
        submit=False,
    )

    try:
        presensi._transition_attendance_correction_request(draft["id"], action="REJECT", actor=_stage6_actor(), note="Needs submit first.")
    except ValueError as exc:
        assert "Status correction request" in str(exc)
    else:
        raise AssertionError("Rejecting draft correction should fail.")

    pending = presensi._transition_attendance_correction_request(draft["id"], action="SUBMIT", actor=_stage6_actor())
    rejected = presensi._transition_attendance_correction_request(pending["id"], action="REJECT", actor=_stage6_actor(), note="Insufficient evidence.")

    assert rejected["status"] == "REJECTED"

    conn = presensi._db_connect()
    try:
        history_actions = [
            row["action"]
            for row in conn.execute(
                "SELECT action FROM attendance_correction_histories WHERE correction_request_id = ? ORDER BY id",
                (draft["id"],),
            ).fetchall()
        ]
    finally:
        conn.close()

    assert history_actions == ["DRAFT", "SUBMIT", "REJECT"]
