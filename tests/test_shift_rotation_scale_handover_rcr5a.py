import json
import time

import pytest

import app as presensi
from tests.test_shift_employee_canonical_r1b import r1b_db
from tests.test_shift_rotation_crew_rcr1 import _actor_a
from tests.test_shift_rotation_preview_rcr2 import _apply_schema


LOAD_EMPLOYEE_COUNT = 100
LOAD_DAY_COUNT = 31
LOAD_CANDIDATE_COUNT = LOAD_EMPLOYEE_COUNT * LOAD_DAY_COUNT
LOAD_DATE_FROM = "2026-10-01"
LOAD_DATE_TO = "2026-10-31"


def _seed_scale_rotation():
    actor = _actor_a()
    conn = presensi._db_connect()
    now = presensi._now_ts()
    try:
        users = []
        employees = []
        assignments = []
        for offset in range(LOAD_EMPLOYEE_COUNT + 1):
            user_id = 93000 + offset
            employee_id = 94000 + offset
            assignment_id = 95000 + offset
            email = f"rcr5a.employee.{offset:03d}@test.local"
            users.append(
                (user_id, email, f"RCR5A Employee {offset:03d}", 91000, 91100, 91200, now)
            )
            employees.append(
                (
                    employee_id,
                    91000,
                    91100,
                    91200,
                    f"RCR5A-{offset:03d}",
                    f"RCR5A Employee {offset:03d}",
                    email,
                    f"0899{offset:06d}",
                    now,
                )
            )
            assignments.append(
                (assignment_id, 91000, employee_id, user_id, 91100, 91200, now)
            )
        conn.executemany(
            """
            INSERT INTO users (
                id, email, name, role, password_hash, is_active,
                tenant_id, client_id, site_id, created_at
            ) VALUES (?, ?, ?, 'employee', 'hash', 1, ?, ?, ?, ?)
            """,
            users,
        )
        conn.executemany(
            """
            INSERT INTO employees (
                id, tenant_id, client_id, site_id, nik, name, email, no_hp,
                address, gender, status_nikah, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, '-', 'L', 'single', 1, ?)
            """,
            employees,
        )
        conn.executemany(
            """
            INSERT INTO assignments (
                id, tenant_id, employee_id, employee_user_id, client_id, site_id,
                start_date, end_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, '2026-10-01', NULL, 'ACTIVE', ?)
            """,
            assignments,
        )
        conn.commit()
    finally:
        conn.close()

    template_id = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        name="RCR5A 3100 Candidate",
        code="RCR5A-3100",
        cycle_length_days=1,
        default_work_mode_policy_id=1,
        effective_from=LOAD_DATE_FROM,
        actor=actor,
    )
    presensi._set_shift_rotation_template_days(template_id, [91500], actor)
    presensi._activate_shift_rotation_template(template_id, actor)
    load_crew = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="RCR5A Load Crew",
        code="RCR5A-LOAD",
        phase_offset_days=0,
        effective_from=LOAD_DATE_FROM,
        actor=actor,
    )
    overflow_crew = presensi._create_shift_crew(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        template_id=template_id,
        name="RCR5A Overflow Crew",
        code="RCR5A-OVERFLOW",
        phase_offset_days=0,
        effective_from=LOAD_DATE_FROM,
        actor=actor,
    )
    for offset in range(LOAD_EMPLOYEE_COUNT):
        presensi._add_shift_crew_membership(
            crew_id=load_crew,
            employee_id=94000 + offset,
            assignment_id=95000 + offset,
            role="member",
            effective_from=LOAD_DATE_FROM,
            actor=actor,
        )
    presensi._add_shift_crew_membership(
        crew_id=overflow_crew,
        employee_id=94000 + LOAD_EMPLOYEE_COUNT,
        assignment_id=95000 + LOAD_EMPLOYEE_COUNT,
        role="member",
        effective_from=LOAD_DATE_FROM,
        actor=actor,
    )
    return actor, template_id, load_crew, overflow_crew


def _statement_counter(monkeypatch):
    counts = {"select": 0, "insert": 0, "update": 0, "delete": 0}
    original_connect = presensi._db_connect

    def tracked_connect():
        conn = original_connect()

        def trace(statement):
            operation = statement.lstrip().split(" ", 1)[0].lower()
            if operation in counts:
                counts[operation] += 1

        conn.set_trace_callback(trace)
        return conn

    monkeypatch.setattr(presensi, "_db_connect", tracked_connect)
    return counts, original_connect


def test_rcr5a_exact_3100_atomic_idempotent_history_and_audit_evidence(
    r1b_db,
    monkeypatch,
):
    _apply_schema()
    actor, template_id, load_crew, overflow_crew = _seed_scale_rotation()
    counts, _original_connect = _statement_counter(monkeypatch)
    request = {
        "template_id": template_id,
        "crew_ids": [load_crew],
        "date_from": LOAD_DATE_FROM,
        "date_to": LOAD_DATE_TO,
        "work_mode_policy_id": 1,
        "notes": "RCR5A exact bounded load",
    }

    started = time.perf_counter()
    preview = presensi._shift_rotation_create_dry_run(request, actor)
    preview_seconds = time.perf_counter() - started
    preview_counts = dict(counts)
    assert preview["status"] == "dry_run_completed"
    assert preview["summary"]["candidate_count"] == LOAD_CANDIDATE_COUNT
    assert preview["summary"]["would_create"] == LOAD_CANDIDATE_COUNT

    original_insert = presensi._insert_shift_rotation_roster_with_conn
    calls = {"count": 0}

    def fail_mid_batch(conn, payload, apply_actor):
        calls["count"] += 1
        if calls["count"] == LOAD_CANDIDATE_COUNT // 2:
            raise ValueError("RCR5A injected mid-batch failure")
        return original_insert(conn, payload, apply_actor)

    monkeypatch.setattr(presensi, "_insert_shift_rotation_roster_with_conn", fail_mid_batch)
    started = time.perf_counter()
    with pytest.raises(ValueError, match="injected mid-batch failure"):
        presensi._shift_rotation_apply_batch(
            preview["batch_key"],
            preview["source_checksum"],
            actor,
        )
    failed_apply_seconds = time.perf_counter() - started
    monkeypatch.setattr(
        presensi,
        "_insert_shift_rotation_roster_with_conn",
        original_insert,
    )

    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM employee_rosters WHERE source_reference = ?",
            (preview["batch_key"],),
        ).fetchone()[0] == 0
        assert conn.execute(
            "SELECT status FROM shift_r1g_bulk_batches WHERE batch_key = ?",
            (preview["batch_key"],),
        ).fetchone()[0] == "dry_run_completed"
    finally:
        conn.close()

    before_success = dict(counts)
    started = time.perf_counter()
    applied = presensi._shift_rotation_apply_batch(
        preview["batch_key"],
        preview["source_checksum"],
        actor,
    )
    apply_seconds = time.perf_counter() - started
    success_counts = {
        key: counts[key] - before_success[key]
        for key in counts
    }
    assert applied["processed"] == LOAD_CANDIDATE_COUNT
    assert applied["idempotent_replay"] is False

    before_replay = dict(counts)
    started = time.perf_counter()
    replay = presensi._shift_rotation_apply_batch(
        preview["batch_key"],
        preview["source_checksum"],
        actor,
    )
    replay_seconds = time.perf_counter() - started
    replay_counts = {
        key: counts[key] - before_replay[key]
        for key in counts
    }
    assert replay["processed"] == LOAD_CANDIDATE_COUNT
    assert replay["idempotent_replay"] is True
    assert replay_counts["insert"] == 0
    assert replay_counts["update"] == 0
    assert replay_counts["delete"] == 0

    context = presensi._shift_rotation_ui_context(
        actor,
        batch_key=preview["batch_key"],
    )
    selected = context["selected_batch"]
    assert selected["status"] == "applied"
    assert selected["preview"]["summary"]["candidate_count"] == LOAD_CANDIDATE_COUNT
    assert context["batches"][0]["batch_key"] == preview["batch_key"]

    conn = presensi._db_connect()
    try:
        roster_count = conn.execute(
            "SELECT COUNT(*) FROM employee_rosters WHERE source_reference = ?",
            (preview["batch_key"],),
        ).fetchone()[0]
        audit_counts = {
            (row["entity_type"], row["action"]): row["total"]
            for row in conn.execute(
                """
                SELECT entity_type, action, COUNT(*) AS total
                FROM audit_logs
                WHERE tenant_id = 91000
                  AND (
                    (entity_type = 'employee_roster' AND action = 'CREATE')
                    OR (entity_type = 'shift_rotation_batch' AND action IN ('DRY_RUN', 'APPLY'))
                  )
                GROUP BY entity_type, action
                """
            ).fetchall()
        }
        apply_audit = conn.execute(
            """
            SELECT actor_user_id, actor_role, details_json
            FROM audit_logs
            WHERE entity_type = 'shift_rotation_batch' AND action = 'APPLY'
            ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
        batch_count_before_overflow = conn.execute(
            "SELECT COUNT(*) FROM shift_r1g_bulk_batches WHERE operation_type = 'rotation_generate'"
        ).fetchone()[0]
    finally:
        conn.close()

    assert roster_count == LOAD_CANDIDATE_COUNT
    assert audit_counts[("employee_roster", "CREATE")] == LOAD_CANDIDATE_COUNT
    assert audit_counts[("shift_rotation_batch", "DRY_RUN")] == 1
    assert audit_counts[("shift_rotation_batch", "APPLY")] == 1
    assert apply_audit["actor_user_id"] == actor.id
    assert apply_audit["actor_role"] == actor.role
    assert json.loads(apply_audit["details_json"])["batch_key"] == preview["batch_key"]

    with pytest.raises(ValueError, match="melebihi 3.100"):
        presensi._shift_rotation_create_dry_run(
            {**request, "crew_ids": [load_crew, overflow_crew]},
            actor,
        )
    conn = presensi._db_connect()
    try:
        assert conn.execute(
            "SELECT COUNT(*) FROM shift_r1g_bulk_batches WHERE operation_type = 'rotation_generate'"
        ).fetchone()[0] == batch_count_before_overflow
    finally:
        conn.close()

    metrics = {
        "candidate_count": LOAD_CANDIDATE_COUNT,
        "preview_seconds": round(preview_seconds, 4),
        "failed_apply_seconds": round(failed_apply_seconds, 4),
        "apply_seconds": round(apply_seconds, 4),
        "replay_seconds": round(replay_seconds, 4),
        "preview_sql": preview_counts,
        "successful_apply_sql": success_counts,
        "replay_sql": replay_counts,
        "roster_count": roster_count,
        "roster_audit_count": audit_counts[("employee_roster", "CREATE")],
    }
    print("RCR5A_LOAD_METRICS=" + json.dumps(metrics, sort_keys=True))


def test_rcr5a_migration_handover_zero_use_and_operational_rollback_guards(r1b_db):
    conn = presensi._db_connect()
    try:
        preflight = presensi._shift_rotation_migration_preflight_with_conn(conn)
        rehearsal = presensi._shift_rotation_apply_migration_with_conn(conn)
        applied = presensi._shift_rotation_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=preflight["source_checksum"],
        )
        assert rehearsal["rehearsed"] is True and rehearsal["applied"] is False
        assert applied["applied"] is True
        zero_use = presensi._shift_rotation_rollback_with_conn(conn)
        assert zero_use["rolled_back"] is True
        assert zero_use["operation_type_preserved"] is True
        assert zero_use["foreign_key_violations"] == []

        reapplied_preflight = presensi._shift_rotation_migration_preflight_with_conn(conn)
        presensi._shift_rotation_apply_migration_with_conn(
            conn,
            apply_changes=True,
            expected_source_checksum=reapplied_preflight["source_checksum"],
        )
    finally:
        conn.close()

    template_id = presensi._create_shift_rotation_template(
        tenant_id=91000,
        client_id=91100,
        site_id=91200,
        name="RCR5A Operational Rollback Guard",
        code="RCR5A-ROLLBACK",
        cycle_length_days=1,
        effective_from="2026-10-01",
        actor=_actor_a(),
    )
    conn = presensi._db_connect()
    try:
        with pytest.raises(ValueError, match="Gunakan operational rollback"):
            presensi._shift_rotation_rollback_with_conn(conn)
        assert conn.execute(
            "SELECT COUNT(*) FROM shift_rotation_templates WHERE id = ?",
            (template_id,),
        ).fetchone()[0] == 1
        assert all(
            presensi._table_exists(conn, table_name)
            for table_name in presensi.SHIFT_ROTATION_DOMAIN_TABLES
        )
        assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    finally:
        conn.close()
