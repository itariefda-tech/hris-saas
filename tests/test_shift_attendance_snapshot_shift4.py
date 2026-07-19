import json

import pytest

import app as presensi
from tests.test_attendance_calculation_stage5 import _seed_stage5_base


@pytest.fixture()
def shift4_db(tmp_path, monkeypatch):
    db_path = tmp_path / "shift4.db"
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


def _employee():
    return {
        "id": 50500,
        "tenant_id": 50100,
        "name": "Stage5 Worker",
        "email": "stage5@test.local",
    }


def _assignment_site():
    conn = presensi._db_connect()
    try:
        assignment = dict(conn.execute("SELECT * FROM assignments WHERE id = 50700").fetchone())
        site = dict(conn.execute("SELECT * FROM sites WHERE id = 50300").fetchone())
        return assignment, site
    finally:
        conn.close()


def test_shift4_canonical_writer_defaults_on_and_replays_idempotently(shift4_db):
    assignment, site = _assignment_site()
    request_key = "attendance:50400:checkin:shift4-retry"

    first = presensi._create_attendance_record(
        employee=_employee(),
        employee_email="stage5@test.local",
        action="checkin",
        method="gps",
        device_time=None,
        source="app",
        assignment=assignment,
        site=site,
        employee_user_id=50400,
        source_request_id=request_key,
        created_by_user_id=50400,
    )
    replay = presensi._create_attendance_record(
        employee=_employee(),
        employee_email="stage5@test.local",
        action="checkin",
        method="gps",
        device_time=None,
        source="app",
        assignment=assignment,
        site=site,
        employee_user_id=50400,
        source_request_id=request_key,
        created_by_user_id=50400,
    )

    conn = presensi._db_connect()
    try:
        attendance_count = conn.execute("SELECT COUNT(*) AS total FROM attendance").fetchone()["total"]
        event_count = conn.execute("SELECT COUNT(*) AS total FROM attendance_events").fetchone()["total"]
    finally:
        conn.close()

    assert first["canonical_writer_enabled"] is True
    assert replay["id"] == first["id"]
    assert replay["idempotent_replay"] is True
    assert attendance_count == 1
    assert event_count == 1


def test_shift4_overnight_checkout_reuses_open_business_date(shift4_db):
    contract = {
        "ready": True,
        "source": "assignment",
        "assignment_id": 50700,
        "shift_id": 50600,
        "scheduled_start": "20:00",
        "scheduled_end": "04:00",
        "is_overnight": True,
        "is_off_day": False,
        "blockers": [],
    }
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, branch_id, employee_name,
                employee_email, date, time, action, method, source, created_at,
                assignment_id, site_id, work_plan_source, work_plan_snapshot,
                scheduled_shift_id, scheduled_start, scheduled_end,
                scheduled_is_overnight
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                50100, 50500, 50200, 50300, "Stage5 Worker",
                "stage5@test.local", "2026-07-18", "20:00", "checkin", "gps",
                "app", "2026-07-18 20:00:00", 50700, 50300, "assignment",
                json.dumps(contract), 50600, "20:00", "04:00", 1,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    work_date, snapshot = presensi._attendance_open_business_date(
        "stage5@test.local",
        calendar_date="2026-07-19",
        event_time="04:00",
    )
    expired_date, _ = presensi._attendance_open_business_date(
        "stage5@test.local",
        calendar_date="2026-07-19",
        event_time="15:00",
    )

    assert work_date == "2026-07-18"
    assert snapshot["is_overnight"] is True
    assert expired_date == "2026-07-19"

    assignment, site = _assignment_site()
    work_plan = presensi._work_plan_from_attendance_snapshot(snapshot)
    presensi._create_attendance_record(
        employee=_employee(),
        employee_email="stage5@test.local",
        action="checkout",
        method="gps",
        device_time=None,
        source="app",
        assignment=assignment,
        site=site,
        employee_user_id=50400,
        work_plan=work_plan,
        policy=work_plan["attendance_policy"],
        work_date=work_date,
        time_value_override="04:00",
        event_timestamp_override="2026-07-19T04:00:00",
        source_request_id="attendance:50400:checkout:overnight",
    )
    day = presensi._attendance_calculation_dry_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )["days"][0]

    assert day["actual_checkin"] == "20:00"
    assert day["actual_checkout"] == "04:00"
    assert day["gross_work_minutes"] == 480


def test_shift4_calculation_uses_immutable_event_snapshot_after_master_change(shift4_db):
    conn = presensi._db_connect()
    try:
        context = presensi._resolve_attendance_context_with_conn(
            conn,
            employee_id=50500,
            work_date="2026-07-18",
        )
        for action, event_time in (
            ("checkin", "2026-07-18T08:00:00"),
            ("checkout", "2026-07-18T17:00:00"),
        ):
            event = presensi._attendance_event_contract_from_payload(
                {
                    "action": action,
                    "event_source": "self_service",
                    "event_time": event_time,
                    "work_date": "2026-07-18",
                },
                context=context,
            )
            presensi._insert_attendance_event_contract_with_conn(conn, event)
        conn.execute(
            "UPDATE shifts SET start_time = '10:00', end_time = '19:00' WHERE id = 50600"
        )
        conn.commit()
    finally:
        conn.close()

    day = presensi._attendance_calculation_dry_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )["days"][0]

    assert day["scheduled_start"] == "08:00"
    assert day["scheduled_end"] == "17:00"
    assert day["work_plan_snapshot"]["snapshot_source"] == "attendance_event"
    assert day["work_plan_snapshot"]["resolution_provenance"]["strategy"] == "immutable_attendance_snapshot"


def test_shift4_manual_approval_writes_snapshot_and_canonical_event(shift4_db):
    actor = presensi.User(
        id=50400,
        email="stage5@test.local",
        role="hr_superadmin",
        name="Stage5 Approver",
        tier="enterprise",
        tenant_id=50100,
    )
    presensi._create_manual_request(
        employee=_employee(),
        date="2026-07-18",
        time="08:05",
        action="checkin",
        reason="Device unavailable.",
        created_by=actor,
    )
    conn = presensi._db_connect()
    try:
        request_id = conn.execute(
            "SELECT id FROM manual_attendance_requests ORDER BY id DESC LIMIT 1"
        ).fetchone()["id"]
    finally:
        conn.close()

    ok, message = presensi._approve_manual_request_atomic(request_id, actor, "Verified")

    conn = presensi._db_connect()
    try:
        attendance = conn.execute(
            "SELECT * FROM attendance WHERE manual_request_id = ?",
            (request_id,),
        ).fetchone()
        event = conn.execute(
            "SELECT * FROM attendance_events WHERE source_request_id = ?",
            (f"manual_request:{request_id}",),
        ).fetchone()
    finally:
        conn.close()

    assert ok is True, message
    assert attendance["scheduled_shift_id"] == 50600
    assert json.loads(attendance["work_plan_snapshot"])["scheduled_start"] == "08:00"
    assert event["event_source"] == "manual"
    assert json.loads(event["context_snapshot_json"])["work_plan_contract"]["shift_id"] == 50600


def test_shift4_approved_correction_materializes_and_overrides_punch(shift4_db):
    actor = presensi.User(
        id=50400,
        email="stage5@test.local",
        role="hr_superadmin",
        name="Stage5 Approver",
        tier="enterprise",
        tenant_id=50100,
    )
    conn = presensi._db_connect()
    try:
        for action, time_value in (("checkin", "08:20"), ("checkout", "17:00")):
            conn.execute(
                """
                INSERT INTO attendance (
                    tenant_id, employee_id, client_id, branch_id, employee_name,
                    employee_email, date, time, action, method, source, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    50100, 50500, 50200, 50300, "Stage5 Worker",
                    "stage5@test.local", "2026-07-18", time_value, action,
                    "gps", "test", f"2026-07-18 {time_value}:00",
                ),
            )
        conn.commit()
    finally:
        conn.close()
    request_row = presensi._create_attendance_correction_request(
        {
            "employee_id": 50500,
            "work_date": "2026-07-18",
            "correction_type": "update_event",
            "before": {"checkin": "08:20"},
            "after": {"checkin": "08:05"},
            "reason": "Verified source timestamp.",
        },
        actor,
        submit=True,
    )

    approved = presensi._transition_attendance_correction_request(
        request_row["id"],
        action="APPROVE",
        actor=actor,
        note="Approved",
    )
    day = presensi._attendance_calculation_dry_run(
        employee_id=50500,
        start_date="2026-07-18",
        end_date="2026-07-18",
    )["days"][0]

    conn = presensi._db_connect()
    try:
        event = conn.execute(
            "SELECT * FROM attendance_events WHERE source_request_id LIKE ?",
            (f"correction:{request_row['id']}:%",),
        ).fetchone()
    finally:
        conn.close()

    assert approved["status"] == "APPROVED"
    assert event["event_source"] == "correction"
    assert day["actual_checkin"] == "08:05"
