import json
from datetime import date, timedelta

import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _stage7_setup(tmp_path, monkeypatch, name="attendance_writer_stage7.db"):
    db_path = tmp_path / name
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.delenv(presensi.ATTENDANCE_CANONICAL_WRITER_FLAG, raising=False)
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        conn.commit()
    finally:
        conn.close()
    return db_path


def _stage7_employee():
    return {"id": 50500, "name": "Stage5 Worker", "email": "stage5@test.local", "tenant_id": 50100}


def _stage7_assignment_site():
    conn = presensi._db_connect()
    try:
        assignment = dict(conn.execute("SELECT * FROM assignments WHERE id = ?", (50700,)).fetchone())
        site = dict(conn.execute("SELECT * FROM sites WHERE id = ?", (50300,)).fetchone())
    finally:
        conn.close()
    return assignment, site


def test_stage7_retired_flag_off_keeps_canonical_writer_mandatory(tmp_path, monkeypatch):
    _stage7_setup(tmp_path, monkeypatch, "attendance_writer_stage7_off.db")
    monkeypatch.setenv(presensi.ATTENDANCE_CANONICAL_WRITER_FLAG, "0")
    assignment, site = _stage7_assignment_site()

    record = presensi._create_attendance_record(
        employee=_stage7_employee(),
        employee_email="stage5@test.local",
        action="checkin",
        method="gps",
        device_time=None,
        source="app",
        assignment=assignment,
        site=site,
        employee_user_id=50400,
    )

    conn = presensi._db_connect()
    try:
        attendance_row = conn.execute("SELECT id, employee_id, site_id FROM attendance WHERE id = ?", (record["id"],)).fetchone()
        event_count = conn.execute("SELECT COUNT(1) AS total FROM attendance_events").fetchone()["total"]
    finally:
        conn.close()

    assert record["canonical_writer_enabled"] is True
    assert record["canonical_writer_event_id"]
    assert attendance_row["employee_id"] == 50500
    assert attendance_row["site_id"] == 50300
    assert event_count == 1


def test_stage7_flag_on_writes_canonical_event_and_preserves_legacy(tmp_path, monkeypatch):
    _stage7_setup(tmp_path, monkeypatch, "attendance_writer_stage7_on.db")
    monkeypatch.setenv(presensi.ATTENDANCE_CANONICAL_WRITER_FLAG, "1")
    assignment, site = _stage7_assignment_site()

    record = presensi._create_attendance_record(
        employee=_stage7_employee(),
        employee_email="stage5@test.local",
        action="check-in",
        method="gps_selfie",
        device_time="2026-07-18T08:00:00",
        source="app",
        assignment=assignment,
        site=site,
        policy={"gps_accuracy_warning_m": 50},
        accuracy="12",
        lat=-6.2,
        lng=106.8,
        selfie_sha256="stage7-selfie",
        employee_user_id=50400,
        device_meta_json='{"user_agent":"pytest"}',
    )

    conn = presensi._db_connect()
    try:
        attendance_row = conn.execute("SELECT * FROM attendance WHERE id = ?", (record["id"],)).fetchone()
        event_row = conn.execute(
            "SELECT * FROM attendance_events WHERE source_record_id = ?",
            (record["id"],),
        ).fetchone()
    finally:
        conn.close()

    assert record["canonical_writer_enabled"] is True
    assert record["canonical_context_ready"] is True
    assert record["canonical_writer_event_id"]
    assert attendance_row["employee_id"] == 50500
    assert attendance_row["assignment_id"] == 50700
    assert event_row["employee_id"] == 50500
    assert event_row["employee_user_id"] == 50400
    assert event_row["assignment_id"] == 50700
    assert event_row["site_id"] == 50300
    assert event_row["client_id"] == 50200
    assert event_row["event_type"] == "checkin"
    assert event_row["event_source"] == "self_service"
    assert event_row["source_request_id"] == f"attendance:{record['id']}"
    assert event_row["work_date"] == presensi._today_key()
    assert json.loads(event_row["raw_payload_json"])["source_record_id"] == record["id"]
    assert json.loads(event_row["metadata_json"])["official_report_payroll_cutover"] is False


def test_stage7_uses_assignment_as_of_date_not_future_transfer(tmp_path, monkeypatch):
    _stage7_setup(tmp_path, monkeypatch, "attendance_writer_stage7_transfer.db")
    monkeypatch.setenv(presensi.ATTENDANCE_CANONICAL_WRITER_FLAG, "1")
    tomorrow = (date.fromisoformat(presensi._today_key()) + timedelta(days=1)).isoformat()

    conn = presensi._db_connect()
    try:
        now = presensi._now_ts()
        conn.execute(
            "INSERT INTO sites (id, tenant_id, client_id, name, timezone, is_active, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (50301, 50100, 50200, "Future Transfer Site", "Asia/Jakarta", 1, now),
        )
        conn.execute("UPDATE assignments SET branch_id = ? WHERE id = ?", (50301, 50700))
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_user_id, employee_id, client_id, site_id, branch_id,
                shift_id, start_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (50701, 50100, 50400, 50500, 50200, 50301, 999999, 50600, tomorrow, "ACTIVE", now),
        )
        conn.commit()
    finally:
        conn.close()
    assignment, site = _stage7_assignment_site()

    record = presensi._create_attendance_record(
        employee=_stage7_employee(),
        employee_email="stage5@test.local",
        action="checkout",
        method="gps",
        device_time=None,
        source="app",
        assignment=assignment,
        site=site,
        employee_user_id=50400,
    )

    conn = presensi._db_connect()
    try:
        attendance_row = conn.execute("SELECT site_id, branch_id FROM attendance WHERE id = ?", (record["id"],)).fetchone()
        event_row = conn.execute("SELECT site_id, assignment_id FROM attendance_events WHERE source_record_id = ?", (record["id"],)).fetchone()
    finally:
        conn.close()

    assert attendance_row["site_id"] == 50300
    assert attendance_row["branch_id"] == 50300
    assert event_row["site_id"] == 50300
    assert event_row["assignment_id"] == 50700


def test_stage7_report_keeps_payroll_report_cutover_closed(tmp_path, monkeypatch):
    _stage7_setup(tmp_path, monkeypatch, "attendance_writer_stage7_report.db")
    monkeypatch.setenv(presensi.ATTENDANCE_CANONICAL_WRITER_FLAG, "1")
    assignment, site = _stage7_assignment_site()
    presensi._create_attendance_record(
        employee=_stage7_employee(),
        employee_email="stage5@test.local",
        action="checkin",
        method="manual",
        device_time=None,
        source="manual_request",
        assignment=assignment,
        site=site,
        employee_user_id=50400,
    )

    payload = presensi._attendance_canonical_writer_data_quality_report(sample_limit=5)
    checks = {check["key"]: check for check in payload["checks"]}

    assert payload["ready_for_stage7"] is True
    assert payload["feature_flag_enabled"] is True
    assert payload["legacy_attendance_preserved"] is True
    assert payload["official_report_payroll_cutover"] is False
    assert checks["canonical_writer_scope_mismatch"]["count"] == 0
