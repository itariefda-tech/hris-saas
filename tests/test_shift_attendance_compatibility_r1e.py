import json

import pytest

import app as presensi
from tests.test_shift_attendance_snapshot_shift4 import (
    _assignment_site,
    _employee,
    shift4_db,
)


def _actor():
    return presensi.User(
        id=50400,
        email="stage5@test.local",
        role="hr_superadmin",
        name="R1E Approver",
        tier="enterprise",
        tenant_id=50100,
    )


def _write_attendance(action, *, request_key, time_value):
    assignment, site = _assignment_site()
    return presensi._create_attendance_record(
        employee=_employee(),
        employee_email="stage5@test.local",
        action=action,
        method="gps",
        device_time=None,
        source="app",
        assignment=assignment,
        site=site,
        employee_user_id=50400,
        work_date="2026-07-18",
        time_value_override=time_value,
        event_timestamp_override=f"2026-07-18T{time_value}:00",
        source_request_id=request_key,
        created_by_user_id=50400,
    )


def test_r1e_readiness_blocks_assignment_only_schedule(shift4_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            "DELETE FROM employee_rosters WHERE employee_user_id = 50400 AND roster_date = '2026-07-18'"
        )
        conn.commit()
    finally:
        conn.close()
    user = presensi.User(
        id=50400,
        email="stage5@test.local",
        role="employee",
        name="Stage5 Worker",
        tenant_id=50100,
        client_id=50200,
        site_id=50300,
        tier="enterprise",
    )

    readiness = presensi._attendance_readiness_for_user(
        user,
        action="checkin",
        method="gps",
        date_key="2026-07-18",
    )

    codes = {item["code"] for item in readiness["blockers"]}
    assert readiness["ready"] is False
    assert {"schedule_unresolved", "employee_roster_missing"} <= codes
    assert readiness["work_plan"]["source"] == "missing"
    assert not any(
        "penempatan aktif sebagai fallback" in item["message"].lower()
        for item in readiness["warnings"]
    )


def test_r1e_canonical_writer_rejects_missing_roster_without_side_effect(shift4_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            "DELETE FROM employee_rosters WHERE employee_user_id = 50400 AND roster_date = '2026-07-18'"
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="[Rr]oster|jadwal|Shift"):
        _write_attendance(
            "checkin",
            request_key="r1e:missing-roster",
            time_value="08:00",
        )

    conn = presensi._db_connect()
    try:
        attendance_count = conn.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]
        event_count = conn.execute("SELECT COUNT(*) FROM attendance_events").fetchone()[0]
    finally:
        conn.close()
    assert attendance_count == 0
    assert event_count == 0


def test_r1e_manual_checkout_reuses_immutable_checkin_snapshot(shift4_db):
    checkin = _write_attendance(
        "checkin",
        request_key="r1e:manual-snapshot:checkin",
        time_value="08:00",
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            "DELETE FROM employee_rosters WHERE employee_user_id = 50400 AND roster_date = '2026-07-18'"
        )
        conn.execute(
            "UPDATE shifts SET start_time = '10:00', end_time = '19:00' WHERE id = 50600"
        )
        conn.commit()
    finally:
        conn.close()

    presensi._create_manual_request(
        employee=_employee(),
        date="2026-07-18",
        time="17:00",
        action="checkout",
        reason="Device unavailable.",
        created_by=_actor(),
    )
    conn = presensi._db_connect()
    try:
        request_id = conn.execute(
            "SELECT id FROM manual_attendance_requests ORDER BY id DESC LIMIT 1"
        ).fetchone()[0]
    finally:
        conn.close()

    ok, message = presensi._approve_manual_request_atomic(
        request_id,
        _actor(),
        "Verified",
    )

    conn = presensi._db_connect()
    try:
        checkout = conn.execute(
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
    assert checkin["scheduled_shift_id"] == 50600
    assert checkout["scheduled_start"] == "08:00"
    assert checkout["scheduled_end"] == "17:00"
    contract = json.loads(event["context_snapshot_json"])["work_plan_contract"]
    assert contract["resolution_provenance"]["strategy"] == "immutable_attendance_snapshot"


def test_r1e_manual_approval_without_roster_or_snapshot_stays_pending(shift4_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            "DELETE FROM employee_rosters WHERE employee_user_id = 50400 AND roster_date = '2026-07-18'"
        )
        conn.commit()
    finally:
        conn.close()
    presensi._create_manual_request(
        employee=_employee(),
        date="2026-07-18",
        time="08:00",
        action="checkin",
        reason="No device.",
        created_by=_actor(),
    )
    conn = presensi._db_connect()
    try:
        request_id = conn.execute(
            "SELECT id FROM manual_attendance_requests ORDER BY id DESC LIMIT 1"
        ).fetchone()[0]
    finally:
        conn.close()

    ok, message = presensi._approve_manual_request_atomic(
        request_id,
        _actor(),
        "Reviewed",
    )

    conn = presensi._db_connect()
    try:
        request_status = conn.execute(
            "SELECT status FROM manual_attendance_requests WHERE id = ?",
            (request_id,),
        ).fetchone()[0]
        attendance_count = conn.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]
    finally:
        conn.close()
    assert ok is False
    assert "Roster" in message
    assert request_status == "PENDING"
    assert attendance_count == 0


def test_r1e_correction_preserves_original_schedule_after_roster_and_master_change(
    shift4_db,
):
    _write_attendance(
        "checkin",
        request_key="r1e:correction:checkin",
        time_value="08:20",
    )
    _write_attendance(
        "checkout",
        request_key="r1e:correction:checkout",
        time_value="17:00",
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            "DELETE FROM employee_rosters WHERE employee_user_id = 50400 AND roster_date = '2026-07-18'"
        )
        conn.execute(
            "UPDATE shifts SET start_time = '11:00', end_time = '20:00' WHERE id = 50600"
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
            "reason": "Verified timestamp.",
        },
        _actor(),
        submit=True,
    )

    approved = presensi._transition_attendance_correction_request(
        request_row["id"],
        action="APPROVE",
        actor=_actor(),
        note="Approved",
    )

    conn = presensi._db_connect()
    try:
        event = conn.execute(
            "SELECT * FROM attendance_events WHERE source_request_id LIKE ? ORDER BY id DESC LIMIT 1",
            (f"correction:{request_row['id']}:%",),
        ).fetchone()
    finally:
        conn.close()
    contract = json.loads(event["context_snapshot_json"])["work_plan_contract"]
    assert approved["status"] == "APPROVED"
    assert contract["scheduled_start"] == "08:00"
    assert contract["scheduled_end"] == "17:00"
    assert contract["resolution_provenance"]["strategy"] == "immutable_attendance_snapshot"


def test_r1e_report_uses_snapshot_not_changed_assignment_or_shift(shift4_db):
    _write_attendance(
        "checkin",
        request_key="r1e:report:checkin",
        time_value="08:20",
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE assignments SET shift_id = NULL WHERE id = 50700"
        )
        conn.execute(
            "UPDATE shifts SET start_time = '10:00', end_time = '19:00' WHERE id = 50600"
        )
        conn.commit()
    finally:
        conn.close()

    rows = presensi._generate_attendance_report(
        "2026-07-18",
        "2026-07-18",
    )

    assert len(rows) == 1
    assert rows[0]["status"] == "LATE"
    assert rows[0]["shift_id"] == 50600
    assert rows[0]["schedule_source"] == "immutable_snapshot"
    assert rows[0]["resolution_provenance"]["strategy"] == "immutable_attendance_snapshot"


def test_r1e_absence_and_payroll_work_plan_count_only_roster_dates(shift4_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, client_id, branch_id, employee_name,
                employee_email, date, time, action, method, source, created_at
            ) VALUES
                (50100, 50500, 50200, 50300, 'Stage5 Worker',
                 'stage5@test.local', '2026-07-17', '08:00', 'checkin',
                 'gps', 'legacy', '2026-07-17 08:00:00'),
                (50100, 50500, 50200, 50300, 'Stage5 Worker',
                 'stage5@test.local', '2026-07-18', '08:00', 'checkin',
                 'gps', 'legacy', '2026-07-18 08:00:00')
            """
        )
        conn.commit()
    finally:
        conn.close()

    absent = presensi._generate_absent_report("2026-07-17", "2026-07-18")
    summary = presensi._calculate_attendance_summary_by_work_plan_cycle(
        "stage5@test.local",
        "2026-07",
        "2026-07-17",
        "2026-07-18",
    )

    assert absent == []
    assert summary["scheduled_work_days"] == 1
    assert summary["attendance_days"] == 1
    assert summary["roster_source_days"] == 1
    assert summary["assignment_fallback_days"] == 0


def test_r1e_portal_summary_exposes_roster_or_unresolved_source(shift4_db):
    user = presensi.User(
        id=50400,
        email="stage5@test.local",
        role="employee",
        name="Stage5 Worker",
        tenant_id=50100,
        client_id=50200,
        site_id=50300,
        tier="enterprise",
    )
    roster_summary = presensi._employee_work_plan_summary(user, "2026-07-18")
    missing_summary = presensi._employee_work_plan_summary(user, "2026-07-17")

    assert roster_summary["source"] == "roster"
    assert roster_summary["source_label"] == "Roster"
    assert missing_summary["source"] == "missing"
    assert missing_summary["source_label"] == "Missing"
    assert missing_summary["shift_id"] is None
