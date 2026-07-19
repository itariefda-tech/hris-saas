import json

import pytest

import app as presensi
from tests.test_shift_employee_canonical_r1b import _actor, _payload, r1b_db


def _dry_run(batch_key, date_from, date_to):
    return presensi._run_shift_r1c_assignment_migration(
        tenant_id=91000,
        date_from=date_from,
        date_to=date_to,
        batch_key=batch_key,
        actor=_actor(),
    )


def _apply(dry_run):
    return presensi._run_shift_r1c_assignment_migration(
        tenant_id=dry_run["tenant_id"],
        date_from=dry_run["date_from"],
        date_to=dry_run["date_to"],
        batch_key=dry_run["batch_key"],
        apply_changes=True,
        expected_source_checksum=dry_run["source_checksum"],
        actor=_actor(),
    )


def test_r1c_dry_run_apply_existing_wins_checksum_and_idempotency(r1b_db):
    existing_id = presensi._upsert_employee_roster(
        _payload(date="2026-08-02", shift_id=91501),
        _actor(),
    )
    dry_run = _dry_run("r1c-basic", "2026-08-01", "2026-08-03")

    assert dry_run["status"] == "dry_run_completed"
    assert dry_run["summary"]["source_assignment_count"] == 1
    assert dry_run["summary"]["candidate_count"] == 3
    assert dry_run["summary"]["would_create"] == 2
    assert dry_run["summary"]["existing_roster_wins"] == 1
    assert dry_run["source_checksum"]
    assert dry_run["result_checksum"]

    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT COUNT(*) AS total FROM employee_rosters"
        ).fetchone()["total"] == 1
    finally:
        conn.close()

    with pytest.raises(ValueError, match="checksum"):
        presensi._run_shift_r1c_assignment_migration(
            tenant_id=91000,
            date_from="2026-08-01",
            date_to="2026-08-03",
            batch_key="r1c-basic",
            apply_changes=True,
            actor=_actor(),
        )

    applied = _apply(dry_run)
    replay = _apply(dry_run)
    assert applied["status"] == "applied"
    assert applied["summary"]["created"] == 2
    assert replay["batch_id"] == applied["batch_id"]
    assert replay["summary"] == applied["summary"]

    conn = presensi._db_connect()
    try:
        rows = conn.execute(
            """
            SELECT id, roster_date, shift_id, source, migration_batch_id,
                   source_reference
            FROM employee_rosters
            ORDER BY roster_date
            """
        ).fetchall()
        assignment_shift = conn.execute(
            "SELECT shift_id FROM assignments WHERE id = 91600"
        ).fetchone()["shift_id"]
    finally:
        conn.close()
    assert len(rows) == 3
    assert next(row for row in rows if row["roster_date"] == "2026-08-02")["id"] == existing_id
    migrated = [row for row in rows if row["id"] != existing_id]
    assert all(row["source"] == "migration" for row in migrated)
    assert all(row["migration_batch_id"] == applied["batch_id"] for row in migrated)
    assert assignment_shift == 91500


def test_r1c_assignment_overlap_is_conflict_and_not_overwritten(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                shift_id, start_date, end_date, status, created_at
            ) VALUES (91601, 91000, 91300, 91400, 91100, 91200,
                      91501, '2026-08-05', '2026-08-05', 'ACTIVE', ?)
            """,
            (presensi._now_ts(),),
        )
        conn.commit()
    finally:
        conn.close()

    dry_run = _dry_run("r1c-overlap", "2026-08-05", "2026-08-05")
    assert dry_run["summary"]["candidate_count"] == 2
    assert dry_run["summary"]["conflict"] == 2
    assert dry_run["summary"]["would_create"] == 0
    applied = _apply(dry_run)
    assert applied["status"] == "applied_with_exceptions"
    assert applied["summary"]["created"] == 0

    conn = presensi._db_connect()
    try:
        total = conn.execute(
            "SELECT COUNT(*) AS total FROM employee_rosters WHERE roster_date = '2026-08-05'"
        ).fetchone()["total"]
    finally:
        conn.close()
    assert total == 0


def test_r1c_cross_tenant_finding_stops_entire_batch(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.execute("UPDATE assignments SET shift_id = 92500 WHERE id = 91600")
        conn.commit()
    finally:
        conn.close()

    dry_run = _dry_run("r1c-cross-tenant", "2026-08-06", "2026-08-07")
    assert dry_run["status"] == "blocked"
    assert dry_run["summary"]["cross_tenant_stop"] == 1
    with pytest.raises(ValueError, match="blocked"):
        _apply(dry_run)

    conn = presensi._db_connect()
    try:
        total = conn.execute(
            "SELECT COUNT(*) AS total FROM employee_rosters"
        ).fetchone()["total"]
    finally:
        conn.close()
    assert total == 0


def test_r1c_orphan_and_inactive_rules_are_reported(r1b_db):
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        conn.execute(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, client_id, site_id, created_at
            ) VALUES (91404, 'r1c.orphan@test.local', 'Orphan', 'employee',
                      'hash', 1, 91000, 91100, 91200, ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_user_id, client_id, site_id,
                shift_id, start_date, end_date, status, created_at
            ) VALUES (91604, 91000, 91404, 91100, 91200,
                      91500, '2020-01-01', '2020-01-01', 'ENDED', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                shift_id, start_date, end_date, status, created_at
            ) VALUES (91605, 91000, 91301, 91401, 91100, 91200,
                      91502, '2020-01-01', '2020-01-01', 'ENDED', ?)
            """,
            (now,),
        )
        conn.commit()
    finally:
        conn.close()

    historical = _dry_run("r1c-inactive-history", "2020-01-01", "2020-01-01")
    outcomes = {row["outcome"] for row in historical["rows"]}
    assert "orphan_identity" in outcomes
    assert "candidate_create_inactive_historical" in outcomes
    applied = _apply(historical)
    assert applied["summary"]["created"] == 1
    assert any(row["outcome"] == "created_inactive_historical" for row in applied["rows"])

    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                shift_id, start_date, end_date, status, created_at
            ) VALUES (91606, 91000, 91301, 91401, 91100, 91200,
                      91502, '2099-01-01', '2099-01-01', 'ACTIVE', ?)
            """,
            (presensi._now_ts(),),
        )
        conn.commit()
    finally:
        conn.close()
    future = _dry_run("r1c-inactive-future", "2099-01-01", "2099-01-01")
    assert any(row["outcome"] == "skipped_inactive_shift_future" for row in future["rows"])
    inactive_assignment = next(row for row in future["rows"] if row["assignment_id"] == 91606)
    assert inactive_assignment["outcome"] == "skipped_inactive_shift_future"
    assert inactive_assignment["roster_id"] is None


def test_r1c_source_change_after_dry_run_requires_new_batch(r1b_db):
    dry_run = _dry_run("r1c-source-change", "2026-08-08", "2026-08-08")
    conn = presensi._db_connect()
    try:
        conn.execute(
            "UPDATE assignments SET shift_id = 91501, updated_at = ? WHERE id = 91600",
            (presensi._now_ts(),),
        )
        conn.commit()
    finally:
        conn.close()
    with pytest.raises(ValueError, match="berubah setelah dry-run"):
        _apply(dry_run)


def test_r1c_site_shift_and_pending_shift_are_review_only(r1b_db):
    conn = presensi._db_connect()
    try:
        conn.execute(
            """
            INSERT INTO pending_employee_assignments (
                employee_email, site_id, shift_id, start_date, status,
                source, created_at
            ) VALUES ('pending.r1c@test.local', 91200, 91501,
                      '2026-08-09', 'ACTIVE', 'test', ?)
            """,
            (presensi._now_ts(),),
        )
        conn.commit()
    finally:
        conn.close()

    dry_run = _dry_run("r1c-site-review", "2026-08-09", "2026-08-09")
    assert dry_run["site_review"]["policy"] == "review_only_no_auto_assignment"
    assert dry_run["site_review"]["site_shift_mapping_count"] == 1
    assert dry_run["site_review"]["pending_assignment_shift_count"] == 1
    applied = _apply(dry_run)

    conn = presensi._db_connect()
    try:
        bob_rosters = conn.execute(
            "SELECT COUNT(*) AS total FROM employee_rosters WHERE employee_id = 91301"
        ).fetchone()["total"]
        pending_rosters = conn.execute(
            """
            SELECT COUNT(*) AS total
            FROM employee_rosters
            WHERE source_reference LIKE 'pending_assignment:%'
            """
        ).fetchone()["total"]
    finally:
        conn.close()
    assert applied["summary"]["created"] == 1
    assert bob_rosters == 0
    assert pending_rosters == 0


def test_r1c_rollback_deletes_only_untouched_rows(r1b_db):
    dry_run = _dry_run("r1c-rollback", "2026-08-10", "2026-08-12")
    applied = _apply(dry_run)
    created = {
        row["roster_date"]: row
        for row in applied["rows"]
        if row["outcome"] == "created"
    }
    assert len(created) == 3

    presensi._lock_employee_rosters(
        tenant_id=91000,
        employee_user_id=91400,
        date_from="2026-08-10",
        date_to="2026-08-10",
        actor=_actor(),
    )
    snapshot_roster = created["2026-08-11"]
    conn = presensi._db_connect()
    try:
        snapshot = {"resolution_provenance": {"roster_id": snapshot_roster["roster_id"]}}
        conn.execute(
            """
            INSERT INTO attendance (
                tenant_id, employee_id, employee_email, date, time, action,
                source, work_plan_snapshot, created_at
            ) VALUES (91000, 91300, 'r1b.alice@test.local', '2026-08-11',
                      '08:00', 'checkin', 'app', ?, ?)
            """,
            (json.dumps(snapshot), presensi._now_ts()),
        )
        conn.commit()
    finally:
        conn.close()

    rollback = presensi._rollback_shift_r1c_assignment_migration(
        tenant_id=91000,
        batch_key="r1c-rollback",
        actor=_actor(),
    )
    assert rollback["rollback_status"] == "partial"
    assert rollback["deleted_count"] == 1
    assert rollback["protected_count"] == 2

    conn = presensi._db_connect()
    try:
        remaining_dates = {
            row["roster_date"]
            for row in conn.execute(
                """
                SELECT roster_date FROM employee_rosters
                WHERE migration_batch_id = ?
                """,
                (applied["batch_id"],),
            ).fetchall()
        }
        row_statuses = {
            row["rollback_status"]
            for row in conn.execute(
                """
                SELECT rollback_status
                FROM shift_r1c_migration_rows
                WHERE batch_id = ?
                """,
                (applied["batch_id"],),
            ).fetchall()
        }
    finally:
        conn.close()
    assert remaining_dates == {"2026-08-10", "2026-08-11"}
    assert "deleted" in row_statuses
    assert "protected:locked" in row_statuses
    assert "protected:attendance_snapshot" in row_statuses
