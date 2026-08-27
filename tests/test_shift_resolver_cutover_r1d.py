import inspect

import app as presensi
from tests.test_shift_employee_canonical_r1b import _actor, _payload, r1b_db


def _blocker_codes(plan):
    return {item["code"] for item in plan.get("blockers") or []}


def test_r1d_assignment_shift_is_not_a_runtime_fallback(r1b_db):
    plan = presensi._resolve_employee_work_plan(91400, "2026-07-20")
    contract = presensi._work_plan_contract(plan)

    assert plan["source"] == "missing"
    assert plan["shift_id"] is None
    assert plan["assignment_id"] is None
    assert plan["site_id"] is None
    assert plan["resolution_reason"] == "employee_roster_missing"
    assert plan["resolution_provenance"] == {
        "strategy": "employee_roster_business_date",
        "authoritative_source": "employee_rosters",
        "business_date": "2026-07-20",
        "candidate_count": 0,
        "fallback_used": False,
        "legacy_sources_consulted": [],
    }
    assert "employee_roster_missing" in _blocker_codes(plan)
    assert contract["ready"] is False


def test_r1d_site_default_is_not_a_runtime_fallback(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE assignments SET shift_id = NULL WHERE id = 91600")
        conn.commit()
    finally:
        conn.close()

    plan = presensi._resolve_employee_work_plan(91400, "2026-07-21")

    assert plan["source"] == "missing"
    assert plan["shift_id"] is None
    assert plan["resolution_provenance"]["legacy_sources_consulted"] == []


def test_r1d_roster_is_authoritative_and_keeps_explicit_provenance(r1b_db):
    roster_id = presensi._upsert_employee_roster(
        _payload(
            date="2026-08-12",
            shift_id=91501,
            assignment_id=91600,
            client_id=91100,
            site_id=91200,
            source="manual",
        ),
        _actor(),
    )
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE assignments SET shift_id = 91500 WHERE id = 91600")
        conn.commit()
    finally:
        conn.close()

    plan = presensi._resolve_employee_work_plan(91400, "2026-08-12")

    assert plan["ready"] is True
    assert plan["source"] == "roster"
    assert plan["shift_id"] == 91501
    assert plan["assignment_id"] == 91600
    assert plan["resolution_provenance"] == {
        "strategy": "employee_roster_business_date",
        "authoritative_source": "employee_rosters",
        "roster_id": roster_id,
        "roster_source": "manual",
        "publication_gate_enabled": False,
        "publication_id": None,
        "publication_key": None,
        "publication_published_at": None,
        "publication_roster_checksum": None,
        "employee_id": 91300,
        "business_date": "2026-08-12",
        "assignment_id": 91600,
        "candidate_count": 1,
        "fallback_used": False,
        "legacy_sources_consulted": [],
    }


def test_r1d_invalid_or_cancelled_roster_never_falls_back(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO employee_rosters (
                tenant_id, employee_id, employee_user_id, assignment_id,
                shift_id, roster_date, status, source, created_at
            ) VALUES
                (91000, 91300, 91400, 91600, 91502,
                 '2026-08-13', 'scheduled', 'migration', ?),
                (91000, 91300, 91400, 91600, 91500,
                 '2026-08-14', 'cancelled', 'manual', ?)
            """,
            (presensi._now_ts(), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    invalid = presensi._resolve_employee_work_plan(91400, "2026-08-13")
    cancelled = presensi._resolve_employee_work_plan(91400, "2026-08-14")

    assert invalid["source"] == "roster"
    assert invalid["ready"] is False
    assert "shift_inactive" in _blocker_codes(invalid)
    assert invalid["shift_id"] == 91502
    assert cancelled["source"] == "missing"
    assert cancelled["shift_id"] is None
    assert cancelled["assignment_id"] is None


def test_r1d_canonical_resolver_contains_no_assignment_query_branch(r1b_db):
    source = inspect.getsource(presensi._resolve_employee_work_plan_with_conn)

    assert "FROM assignments" not in source
    assert "site_shift_availability" not in source
    assert '"source": "assignment"' not in source


def test_r1d_roster_rejects_cross_tenant_canonical_employee(r1b_db):
    presensi._upsert_employee_roster(
        _payload(date="2026-08-15"),
        _actor(),
    )
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE employees SET tenant_id = 92000 WHERE id = 91300")
        conn.commit()
    finally:
        conn.close()

    plan = presensi._resolve_employee_work_plan(91400, "2026-08-15")

    assert plan["source"] == "roster"
    assert plan["ready"] is False
    assert "tenant_mismatch" in _blocker_codes(plan)
    assert plan["resolution_provenance"]["fallback_used"] is False


def test_r1d_immutable_attendance_snapshot_remains_readable(r1b_db):
    snapshot = {
        "ready": True,
        "source": "assignment",
        "employee_id": 91300,
        "employee_user_id": 91400,
        "assignment_id": 91600,
        "tenant_id": 91000,
        "client_id": 91100,
        "site_id": 91200,
        "timezone": "Asia/Jakarta",
        "shift_id": 91500,
        "shift_name": "Historical Assignment Snapshot",
        "scheduled_start": "08:00",
        "scheduled_end": "17:00",
        "grace_minutes": 5,
        "minimum_work_minutes": 420,
        "is_overnight": False,
        "is_off_day": False,
        "work_mode": "ONSITE",
        "blockers": [],
    }

    plan = presensi._work_plan_from_attendance_snapshot(snapshot)

    assert plan["source"] == "assignment"
    assert plan["shift_id"] == 91500
    assert plan["start_time"] == "08:00"
    assert plan["resolution_reason"] == "immutable_attendance_snapshot"
    assert plan["resolution_provenance"]["strategy"] == "immutable_attendance_snapshot"
