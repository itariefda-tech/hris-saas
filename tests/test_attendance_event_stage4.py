import json

import app as presensi


def test_stage4_attendance_event_schema_and_contract(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_event_stage4.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))

    presensi._init_db()

    conn = presensi._db_connect()
    try:
        columns = presensi._table_columns(conn, "attendance_events")
        assert {
            "idempotency_key",
            "employee_id",
            "employee_user_id",
            "assignment_id",
            "event_type",
            "event_source",
            "work_date",
            "raw_payload_json",
            "context_snapshot_json",
        } <= columns
    finally:
        conn.close()

    context = {
        "identity": {"employee_id": 101, "user_id": 201, "employee_email": "stage4@test.local"},
        "assignment": {"assignment_id": 301, "tenant_id": 401, "client_id": 501, "site_id": 601},
        "site": {"id": 601, "tenant_id": 401, "client_id": 501, "timezone": "Asia/Jakarta"},
    }
    payload = {
        "action": "check-in",
        "event_source": "self_service",
        "event_time": "2026-07-18 08:00:00",
        "work_date": "2026-07-18",
        "device_hash": "device-1",
        "selfie_sha256": "abc123",
        "lat": -6.2,
        "lng": 106.8,
    }

    event = presensi._attendance_event_contract_from_payload(payload, context=context)
    same_event = presensi._attendance_event_contract_from_payload(payload, context=context)

    assert event["event_type"] == "checkin"
    assert event["event_source"] == "self_service"
    assert event["employee_id"] == 101
    assert event["employee_user_id"] == 201
    assert event["assignment_id"] == 301
    assert event["timezone"] == "Asia/Jakarta"
    assert event["idempotency_key"] == same_event["idempotency_key"]
    assert json.loads(event["raw_payload_json"])["device_hash"] == "device-1"
    assert json.loads(event["context_snapshot_json"])["assignment"]["site_id"] == 601


def test_stage4_report_detects_invalid_event_contract(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_event_stage4_invalid.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance_events (
                idempotency_key, event_type, event_source, work_date,
                raw_payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            ("bad-stage4", "unknown", "legacy_unknown", "2026-07-18", "{}", presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._attendance_event_data_quality_report(sample_limit=5)
    checks = {check["key"]: check for check in payload["checks"]}

    assert payload["ready_for_stage4"] is False
    assert checks["attendance_events_invalid_type_or_source"]["count"] == 1


def test_stage4_missing_punch_is_explicit_event_type(tmp_path, monkeypatch):
    db_path = tmp_path / "attendance_event_stage4_missing.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()

    event = presensi._attendance_event_contract_from_payload(
        {
            "event_type": "missing_checkout",
            "event_source": "system",
            "employee_email": "missing.stage4@test.local",
            "work_date": "2026-07-18",
            "metadata": {"reason": "no_checkout_after_shift_end"},
        }
    )

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance_events (
                idempotency_key, employee_email, event_type, event_source,
                work_date, raw_payload_json, metadata_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                event["idempotency_key"],
                event["employee_email"],
                event["event_type"],
                event["event_source"],
                event["work_date"],
                event["raw_payload_json"],
                event["metadata_json"],
                event["created_at"],
            ),
        )
        conn.commit()
    finally:
        conn.close()

    payload = presensi._attendance_event_data_quality_report(sample_limit=5)
    checks = {check["key"]: check for check in payload["checks"]}

    assert payload["blocker_count"] == 0
    assert checks["attendance_events_missing_punch_rows"]["rows"][0]["missing_punch_count"] == 1
