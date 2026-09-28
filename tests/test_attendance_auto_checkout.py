import json

import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


def _prepare_auto_checkout_db(tmp_path, monkeypatch, *, overnight: bool = False, enabled: bool = True):
    db_path = tmp_path / "attendance_auto_checkout.db"
    monkeypatch.setenv("FLASK_SECRET", "test-secret")
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    presensi._init_db()
    conn = presensi._db_connect()
    try:
        _seed_stage5_base(conn)
        if overnight:
            conn.execute(
                "UPDATE shifts SET start_time = '20:00', end_time = '04:00', is_overnight = 1 WHERE id = 50600"
            )
        conn.execute(
            """
            INSERT INTO employee_capability_attendance_rules (
                tenant_id, scope_type, site_id, shift_id, effective_from,
                auto_checkout, created_at
            ) VALUES (?, 'SITE', ?, ?, ?, ?, ?)
            """,
            (50100, 50300, 50600, "2026-07-01", 1 if enabled else 0, presensi._now_ts()),
        )
        context = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=50500,
            work_date="2026-07-18",
        )
        event_time = "2026-07-18 19:45:00" if overnight else "2026-07-18 07:45:00"
        event = presensi._attendance_event_contract_from_payload(
            {
                "action": "checkin",
                "event_source": "self_service",
                "event_time": event_time,
                "work_date": "2026-07-18",
            },
            context=context,
        )
        checkin_event_id = presensi._insert_attendance_event_contract_with_conn(conn, event)
        conn.commit()
    finally:
        conn.close()
    return int(checkin_event_id), context


def test_auto_checkout_materializes_once_and_flows_to_timesheet(tmp_path, monkeypatch):
    checkin_event_id, context = _prepare_auto_checkout_db(tmp_path, monkeypatch)
    assert presensi._work_plan_contract(context["work_plan"])["auto_checkout"] is True

    not_due = presensi._attendance_auto_checkout_process(
        as_of="2026-07-18T09:59:00+00:00",
        tenant_id=50100,
    )
    created = presensi._attendance_auto_checkout_process(
        as_of="2026-07-18T10:00:00+00:00",
        tenant_id=50100,
    )
    repeated = presensi._attendance_auto_checkout_process(
        as_of="2026-07-18T11:00:00+00:00",
        tenant_id=50100,
    )

    assert not_due["created_count"] == 0
    assert not_due["results"][0]["reason"] == "not_due"
    assert created["created_count"] == 1
    assert created["error_count"] == 0
    assert created["results"][0]["event_id"] == checkin_event_id
    assert created["results"][0]["due_at"] == "2026-07-18T17:00:00+07:00"
    assert repeated["candidate_count"] == 0

    calculation = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
        final=True,
    )
    day = calculation["days"][0]
    assert calculation["ready_for_ds1"] is True
    assert day["status"] == "present"
    assert day["actual_checkin"] == "07:45"
    assert day["actual_checkout"] == "17:00"
    assert day["early_checkin_minutes"] == 15

    timesheet = presensi._canonical_timesheet_generate(
        employee_id=50500,
        period_start="2026-07-18",
        period_end="2026-07-18",
    )
    assert timesheet["ready_for_ds3"] is True
    assert timesheet["entries"][0]["early_checkin_minutes"] == 15
    assert timesheet["summary"]["early_checkin_days"] == 1
    assert timesheet["summary"]["early_checkin_minutes"] == 15

    conn = presensi._db_connect()
    try:
        event_rows = conn.execute(
            "SELECT event_type, event_source, event_time, source_request_id FROM attendance_events ORDER BY id"
        ).fetchall()
        attendance_rows = conn.execute(
            "SELECT action, method, date, time FROM attendance ORDER BY id"
        ).fetchall()
        calculation_row = conn.execute(
            "SELECT early_checkin_minutes, result_json FROM attendance_calculations WHERE is_active = 1"
        ).fetchone()
        timesheet_row = conn.execute(
            "SELECT early_checkin_minutes FROM timesheet_entries WHERE timesheet_id = ?",
            (timesheet["id"],),
        ).fetchone()
    finally:
        conn.close()

    assert [row["event_type"] for row in event_rows] == ["checkin", "checkout"]
    assert event_rows[1]["event_source"] == "system"
    assert event_rows[1]["source_request_id"] == f"attendance-auto-checkout:{checkin_event_id}:2026-07-18"
    assert [(row["action"], row["method"], row["date"], row["time"]) for row in attendance_rows] == [
        ("checkout", "system_auto_checkout", "2026-07-18", "17:00")
    ]
    assert calculation_row["early_checkin_minutes"] == 15
    assert json.loads(calculation_row["result_json"])["early_checkin_minutes"] == 15
    assert timesheet_row["early_checkin_minutes"] == 15


def test_auto_checkout_respects_disabled_policy_and_tenant_scope(tmp_path, monkeypatch):
    _prepare_auto_checkout_db(tmp_path, monkeypatch, enabled=False)

    other_tenant = presensi._attendance_auto_checkout_process(
        as_of="2026-07-18T12:00:00+00:00",
        tenant_id=59999,
    )
    disabled = presensi._attendance_auto_checkout_process(
        as_of="2026-07-18T12:00:00+00:00",
        tenant_id=50100,
    )

    assert other_tenant["candidate_count"] == 0
    assert disabled["created_count"] == 0
    assert disabled["results"][0]["reason"] == "auto_checkout_disabled"

    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) AS count FROM attendance WHERE action = 'checkout'").fetchone()["count"] == 0
    finally:
        conn.close()


def test_auto_checkout_uses_overnight_end_and_timezone(tmp_path, monkeypatch):
    _prepare_auto_checkout_db(tmp_path, monkeypatch, overnight=True)

    not_due = presensi._attendance_auto_checkout_process(
        as_of="2026-07-18T20:59:00+00:00",
        tenant_id=50100,
    )
    created = presensi._attendance_auto_checkout_process(
        as_of="2026-07-18T21:00:00+00:00",
        tenant_id=50100,
    )

    assert not_due["created_count"] == 0
    assert not_due["results"][0]["reason"] == "not_due"
    assert created["created_count"] == 1
    assert created["results"][0]["due_at"] == "2026-07-19T04:00:00+07:00"

    calculation = presensi._canonical_attendance_calculation_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )
    day = calculation["days"][0]
    assert day["is_overnight"] is True
    assert day["actual_checkin"] == "19:45"
    assert day["actual_checkout"] == "04:00"
    assert day["early_checkin_minutes"] == 15
    assert day["gross_work_minutes"] == 495


def test_auto_checkout_cli_outputs_processor_result(tmp_path, monkeypatch):
    _prepare_auto_checkout_db(tmp_path, monkeypatch)
    runner = presensi.create_app().test_cli_runner()

    result = runner.invoke(
        args=[
            "attendance-auto-checkout-process",
            "--as-of",
            "2026-07-18T10:00:00+00:00",
            "--tenant-id",
            "50100",
            "--json-output",
        ]
    )

    assert result.exit_code == 0
    payload = json.loads(result.output)
    assert payload["created_count"] == 1
    assert payload["error_count"] == 0
