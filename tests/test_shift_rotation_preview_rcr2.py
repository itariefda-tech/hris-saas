import pytest

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db


def _actor_a():
    return presensi.User(
        id=91400,
        email="r1b.alice@test.local",
        role="hr_superadmin",
        name="RCR2 HR A",
        tenant_id=91000,
        tier="enterprise",
    )


def _actor_b():
    return presensi.User(
        id=92400,
        email="r1b.tenant-b@test.local",
        role="hr_superadmin",
        name="RCR2 HR B",
        tenant_id=92000,
        tier="enterprise",
    )


def _apply_schema():
    conn = presensi._db_connect()
    try:
        preflight = presensi._shift_rotation_migration_preflight_with_conn(conn)
        presensi._shift_rotation_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=preflight["source_checksum"],
        )
    finally:
        conn.close()


def _setup_rotation(date_to="2026-09-08"):
    _apply_schema()
    template_id = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        name="RCR2 3 Shift 4 Regu",
        code="RCR2-3S4R",
        cycle_length_days=8,
        default_work_mode_policy_id=1,
        effective_from="2026-07-01",
        actor=_actor_a(),
    )
    pattern = [91500, 91500, 91501, 91501, 90500, 90500, 91500, 91500]
    presensi._set_shift_rotation_template_days(template_id, pattern, _actor_a())
    presensi._activate_shift_rotation_template(template_id, _actor_a())
    crew_id = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="Regu I",
        code="RCR2-REGU-I",
        phase_offset_days=0,
        effective_from="2026-07-01",
        actor=_actor_a(),
    )
    membership_id = presensi._add_shift_crew_membership(
        crew_id=crew_id,
        employee_id=91300,
        assignment_id=91600,
        role="leader",
        effective_from="2026-09-01",
        effective_to=date_to,
        actor=_actor_a(),
    )
    return {
        "template_id": template_id,
        "crew_id": crew_id,
        "membership_id": membership_id,
        "pattern": pattern,
        "request": {
            "template_id": template_id,
            "crew_ids": [crew_id],
            "date_from": "2026-09-01",
            "date_to": date_to,
            "work_mode_policy_id": 1,
            "notes": "RCR2 deterministic rotation",
        },
    }


def test_rcr2_pure_planner_is_deterministic_for_four_crew_phases():
    request = {
        "tenant_id": 1,
        "template_id": 10,
        "crew_ids": [101, 102, 103, 104],
        "date_from": "2026-09-01",
        "date_to": "2026-09-01",
        "work_mode_policy_id": 1,
        "notes": None,
    }
    phases = {101: 5, 102: 3, 103: 1, 104: 7}
    source = {
        "template": {
            "id": 10,
            "tenant_id": 1,
            "cycle_length_days": 8,
            "effective_from": "2026-09-01",
            "effective_to": None,
        },
        "template_days": [
            {"day_index": idx, "shift_id": shift_id}
            for idx, shift_id in enumerate([1, 1, 2, 2, 3, 3, 4, 4])
        ],
        "shifts": [
            {"id": shift_id, "name": f"Shift {shift_id}"}
            for shift_id in (1, 2, 3, 4)
        ],
        "crews": [
            {
                "id": crew_id,
                "name": f"Regu {idx + 1}",
                "client_id": 20,
                "site_id": 30,
                "phase_offset_days": phases[crew_id],
                "effective_from": "2026-09-01",
                "effective_to": None,
            }
            for idx, crew_id in enumerate(phases)
        ],
        "memberships": [
            {
                "id": 200 + idx,
                "crew_id": crew_id,
                "employee_id": 300 + idx,
                "assignment_id": 400 + idx,
                "effective_from": "2026-09-01",
                "effective_to": None,
            }
            for idx, crew_id in enumerate(phases)
        ],
        "employees": [
            {"id": 300 + idx, "name": f"Employee {idx + 1}"}
            for idx in range(4)
        ],
        "identities": [
            {"employee_id": 300 + idx, "employee_user_id": 500 + idx, "error": None}
            for idx in range(4)
        ],
        "assignments": [
            {
                "id": 400 + idx,
                "employee_id": 300 + idx,
                "effective_employee_id": 300 + idx,
                "tenant_id": 1,
                "site_tenant_id": 1,
                "effective_client_id": 20,
                "site_id": 30,
                "status": "ACTIVE",
                "start_date": "2026-01-01",
                "end_date": None,
            }
            for idx in range(4)
        ],
        "work_mode_policy": {
            "policy_id": 1,
            "version_id": 1,
            "key": "ONSITE",
            "snapshot": {},
        },
        "existing_rosters": [],
    }

    first = presensi._shift_rotation_plan(request, source)
    second = presensi._shift_rotation_plan(request, source)

    assert first == second
    assert first["status"] == "dry_run_completed"
    assert first["summary"]["would_create"] == 4
    assert {
        row["crew_id"]: row["shift_id"] for row in first["rows"]
    } == {101: 3, 102: 2, 103: 1, 104: 4}


def test_rcr2_dry_run_is_zero_roster_write_and_apply_is_idempotent(r1b_db):
    setup = _setup_rotation()
    first = presensi._shift_rotation_create_dry_run(setup["request"], _actor_a())
    second = presensi._shift_rotation_create_dry_run(setup["request"], _actor_a())

    assert first["status"] == "dry_run_completed"
    assert first["summary"]["candidate_count"] == 8
    assert first["summary"]["would_create"] == 8
    assert first["source_checksum"] == second["source_checksum"]

    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == 0
    finally:
        conn.close()

    applied = presensi._shift_rotation_apply_batch(
        first["batch_key"],
        first["source_checksum"],
        _actor_a(),
    )
    replay = presensi._shift_rotation_apply_batch(
        first["batch_key"],
        first["source_checksum"],
        _actor_a(),
    )

    assert applied["processed"] == 8
    assert applied["idempotent_replay"] is False
    assert replay["processed"] == 8
    assert replay["idempotent_replay"] is True

    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            """
            SELECT employee_id, assignment_id, roster_date, shift_id, source,
                   source_reference, work_mode
            FROM employee_rosters
            ORDER BY roster_date
            """
        ).fetchall()
        batch = conn.execute(
            """
            SELECT operation_type, status, source_checksum
            FROM shift_r1g_bulk_batches
            WHERE batch_key = ?
            """,
            (first["batch_key"],),
        ).fetchone()
    finally:
        conn.close()

    assert len(rows) == 8
    assert all(row["employee_id"] == 91300 for row in rows)
    assert all(row["assignment_id"] == 91600 for row in rows)
    assert all(row["source"] == "rotation_template" for row in rows)
    assert all(row["source_reference"] == first["batch_key"] for row in rows)
    assert all(row["work_mode"] == "ONSITE" for row in rows)
    assert batch["operation_type"] == "rotation_generate"
    assert batch["status"] == "applied"
    assert batch["source_checksum"] == first["source_checksum"]


def test_rcr2_assignment_source_drift_blocks_apply(r1b_db):
    setup = _setup_rotation()
    preview = presensi._shift_rotation_create_dry_run(setup["request"], _actor_a())
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE assignments SET end_date = '2026-09-04', updated_at = ? WHERE id = 91600",
            (presensi._now_ts(),),
        )
        conn.commit()
    finally:
        conn.close()

    with pytest.raises(ValueError, match="Source Rotation berubah"):
        presensi._shift_rotation_apply_batch(
            preview["batch_key"],
            preview["source_checksum"],
            _actor_a(),
        )

    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == 0
        status = conn.execute(
            "SELECT status FROM shift_r1g_bulk_batches WHERE batch_key = ?",
            (preview["batch_key"],),
        ).fetchone()[0]
    finally:
        conn.close()
    assert status == "dry_run_completed"


def test_rcr2_overlapping_assignment_blocks_preview(r1b_db):
    setup = _setup_rotation()
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                start_date, end_date, status, created_at, updated_at
            ) VALUES (91601, 91000, 91300, 91400, 91100, 91200,
                      '2026-09-01', '2026-09-08', 'ACTIVE', ?, ?)
            """,
            (presensi._now_ts(), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    preview = presensi._shift_rotation_create_dry_run(setup["request"], _actor_a())

    assert preview["status"] == "blocked"
    assert preview["summary"]["error"] == 8
    assert all("overlap/ambigu" in row["message"] for row in preview["rows"])


def test_rcr2_locked_existing_is_preserved_and_other_rows_are_created(r1b_db):
    setup = _setup_rotation()
    roster_id = presensi._upsert_employee_roster(
        {
            "tenant_id": 91000,
            "employee_id": 91300,
            "assignment_id": 91600,
            "client_id": 91100,
            "site_id": 91200,
            "roster_date": "2026-09-01",
            "shift_id": 91501,
            "work_mode_policy_id": 1,
            "work_mode": "ONSITE",
            "status": "scheduled",
            "source": "manual",
        },
        _actor_a(),
    )
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE employee_rosters SET locked_at = ? WHERE id = ?",
            (presensi._now_ts(), roster_id),
        )
        conn.commit()
    finally:
        conn.close()

    preview = presensi._shift_rotation_create_dry_run(setup["request"], _actor_a())
    assert preview["summary"]["locked_preserved"] == 1
    assert preview["summary"]["would_create"] == 7

    result = presensi._shift_rotation_apply_batch(
        preview["batch_key"], preview["source_checksum"], _actor_a()
    )
    assert result["processed"] == 7

    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            "SELECT id, shift_id, source FROM employee_rosters ORDER BY roster_date"
        ).fetchall()
    finally:
        conn.close()
    assert len(rows) == 8
    assert dict(rows[0]) == {"id": roster_id, "shift_id": 91501, "source": "manual"}


def test_rcr2_atomic_apply_rolls_back_every_roster_on_insert_failure(r1b_db, monkeypatch):
    setup = _setup_rotation()
    preview = presensi._shift_rotation_create_dry_run(setup["request"], _actor_a())
    original = presensi._insert_shift_rotation_roster_with_conn
    calls = {"count": 0}

    def fail_second(conn, payload, actor):
        calls["count"] += 1
        if calls["count"] == 2:
            raise ValueError("Injected atomic failure")
        return original(conn, payload, actor)

    monkeypatch.setattr(presensi, "_insert_shift_rotation_roster_with_conn", fail_second)
    with pytest.raises(ValueError, match="Injected atomic failure"):
        presensi._shift_rotation_apply_batch(
            preview["batch_key"], preview["source_checksum"], _actor_a()
        )

    conn = presensi._db_connect()
    try:
        assert conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0] == 0
        status = conn.execute(
            "SELECT status FROM shift_r1g_bulk_batches WHERE batch_key = ?",
            (preview["batch_key"],),
        ).fetchone()[0]
    finally:
        conn.close()
    assert status == "dry_run_completed"


def test_rcr2_batch_is_tenant_isolated(r1b_db):
    setup = _setup_rotation()
    preview = presensi._shift_rotation_create_dry_run(setup["request"], _actor_a())

    assert presensi._shift_rotation_get_batch(preview["batch_key"], _actor_b()) is None
    with pytest.raises(ValueError, match="tidak ditemukan"):
        presensi._shift_rotation_apply_batch(
            preview["batch_key"], preview["source_checksum"], _actor_b()
        )
