import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import app as presensi


@pytest.fixture()
def work_mode_r0_db(tmp_path, monkeypatch):
    db_path = tmp_path / "work-mode-r0.db"
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("PRESENSI_DB_PATH", str(db_path))
    monkeypatch.setenv("FLASK_SECRET", "test-secret-work-mode-r0")
    presensi._init_db()
    return db_path


def _database_counts(db_path: Path) -> tuple[int, int, int, int]:
    conn = sqlite3.connect(db_path)
    try:
        return (
            int(conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0]),
            int(conn.execute("SELECT COUNT(*) FROM work_mode_policies").fetchone()[0]),
            int(conn.execute("SELECT COUNT(*) FROM employee_rosters").fetchone()[0]),
            int(conn.execute("SELECT COUNT(*) FROM attendance").fetchone()[0]),
        )
    finally:
        conn.close()


def _seed_r3_roster_context(db_path: Path) -> dict:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        now = "2026-07-23 00:00:00"
        tenant_id = int(conn.execute(
            """
            INSERT INTO tenants (name, slug, status, created_at)
            VALUES ('Roster Snapshot Tenant', 'roster-snapshot-tenant', 'active', ?)
            """,
            (now,),
        ).lastrowid)
        user_id = int(conn.execute(
            """
            INSERT INTO users (
                email, name, role, password_hash, is_active, tenant_id, created_at
            ) VALUES ('r3.employee@test.local', 'R3 Employee', 'employee',
                      'test-only-hash', 1, ?, ?)
            """,
            (tenant_id, now),
        ).lastrowid)
        employee_id = int(conn.execute(
            """
            INSERT INTO employees (
                nik, name, email, no_hp, address, gender, status_nikah,
                tenant_id, created_at
            ) VALUES ('R3-001', 'R3 Employee', 'r3.employee@test.local',
                      '081200000003', 'Jakarta', 'L', 'single', ?, ?)
            """,
            (tenant_id, now),
        ).lastrowid)
        shift_id = int(conn.execute(
            """
            INSERT INTO shifts (
                tenant_id, code, name, start_time, end_time,
                is_active, created_at
            ) VALUES (?, 'R3-DAY', 'R3 Day', '08:00', '17:00', 1, ?)
            """,
            (tenant_id, now),
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()
    policy_id = presensi._create_work_mode_policy({
        "tenant_id": tenant_id,
        "key": "REMOTE",
        "name": "R3 Remote",
        "description": "Initial remote behavior",
        "requires_site_geofence": 0,
        "allows_mobile_gps": 1,
        "requires_selfie": 0,
        "requires_task_context": 0,
        "requires_client_context": 0,
        "requires_approval": 0,
        "is_active": 1,
    })
    return {
        "tenant_id": tenant_id,
        "user_id": user_id,
        "employee_id": employee_id,
        "shift_id": shift_id,
        "policy_id": policy_id,
    }


def test_r0_contract_freezes_authority_vocabulary_and_snapshot_fields(work_mode_r0_db):
    report = presensi._work_mode_r0_readiness_report()

    assert report["phase"] == "WORKMODE-R0"
    assert report["contract"]["daily_authority"] == "employee_roster"
    assert report["contract"]["operational_keys"] == [
        "ONSITE",
        "CLIENT_VISIT",
        "REMOTE",
    ]
    assert report["contract"]["legacy_read_only_keys"] == ["MOBILE", "HYBRID"]
    assert report["contract"]["silent_runtime_fallback_allowed"] is False
    assert report["contract"]["r0_changes_runtime_decision"] is False
    assert {
        "work_mode",
        "work_mode_policy_version_id",
        "work_mode_policy_snapshot",
        "resolution_provenance",
    } == set(report["contract"]["required_snapshot_fields"])


def test_r0_report_is_read_only_on_initialized_database(work_mode_r0_db):
    before = _database_counts(work_mode_r0_db)

    first = presensi._work_mode_r0_readiness_report()
    second = presensi._work_mode_r0_readiness_report()

    assert _database_counts(work_mode_r0_db) == before
    assert first["counters"] == second["counters"]
    assert first["contract"] == second["contract"]


def test_r0_report_on_empty_database_is_blocked_without_creating_schema(tmp_path, monkeypatch):
    db_path = tmp_path / "empty-work-mode.db"
    sqlite3.connect(db_path).close()
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setenv("PRESENSI_DB_PATH", str(db_path))

    report = presensi._work_mode_r0_readiness_report()

    conn = sqlite3.connect(db_path)
    try:
        object_count = int(conn.execute("SELECT COUNT(*) FROM sqlite_master").fetchone()[0])
    finally:
        conn.close()
    assert report["ready_for_r1"] is False
    assert report["checks"][0]["key"] == "missing_tables"
    assert object_count == 0


def test_r0_report_detects_duplicate_policy_and_cross_tenant_roster_reference(work_mode_r0_db):
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        now = "2026-07-23 00:00:00"
        tenant_a = int(conn.execute(
            """
            INSERT INTO tenants (name, slug, organization_type, status, created_at)
            VALUES ('Work Mode Tenant A', 'work-mode-tenant-a',
                    'outsourcing_workforce', 'active', ?)
            """,
            (now,),
        ).lastrowid)
        tenant_b = int(conn.execute(
            """
            INSERT INTO tenants (name, slug, organization_type, status, created_at)
            VALUES ('Work Mode Tenant B', 'work-mode-tenant-b',
                    'outsourcing_workforce', 'active', ?)
            """,
            (now,),
        ).lastrowid)
        conn.execute(
            """
            INSERT INTO work_mode_policies (
                tenant_id, key, name, is_active, created_at, updated_at
            ) VALUES (?, 'ONSITE', 'Office A', 1, ?, ?)
            """,
            (tenant_a, now, now),
        )
        conn.execute(
            """
            INSERT INTO work_mode_policies (
                tenant_id, key, name, is_active, created_at, updated_at
            ) VALUES (?, 'ONSITE', 'Office A Duplicate', 1, ?, ?)
            """,
            (tenant_a, now, now),
        )
        foreign_policy_id = int(
            conn.execute(
                """
                INSERT INTO work_mode_policies (
                    tenant_id, key, name, is_active, created_at, updated_at
                ) VALUES (?, 'REMOTE', 'Remote B', 1, ?, ?)
                """,
                (tenant_b, now, now),
            ).lastrowid
        )
        employee_id = int(conn.execute(
            """
            INSERT INTO employees (
                nik, name, email, no_hp, address, gender, status_nikah,
                tenant_id, created_at
            ) VALUES ('WM-R0-001', 'Work Mode Employee',
                      'work.mode.r0@test.local', '081200000000',
                      'Jakarta', 'L', 'single', ?, ?)
            """,
            (tenant_a, now),
        ).lastrowid)
        user_id = int(conn.execute(
            """
            INSERT INTO users (
                email, name, role, password_hash, is_active, tenant_id, created_at
            ) VALUES ('work.mode.r0@test.local', 'Work Mode Employee',
                      'employee', 'test-only-hash', 1, ?, ?)
            """,
            (tenant_a, now),
        ).lastrowid)
        shift = conn.execute(
            "SELECT id FROM shifts WHERE tenant_id = ? OR tenant_id IS NULL LIMIT 1",
            (tenant_a,),
        ).fetchone()
        if not shift:
            shift_id = int(conn.execute(
                """
                INSERT INTO shifts (
                    tenant_id, code, name, start_time, end_time,
                    is_active, created_at
                ) VALUES (?, 'WM-R0', 'Work Mode R0 Shift',
                          '08:00', '17:00', 1, ?)
                """,
                (tenant_a, now),
            ).lastrowid)
        else:
            shift_id = int(shift["id"])
        conn.execute(
            """
            INSERT INTO employee_rosters (
                tenant_id, employee_id, employee_user_id, shift_id,
                work_mode_policy_id, work_mode, roster_date, status,
                source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, 'REMOTE', '2026-07-23', 'scheduled',
                      'test', ?, ?)
            """,
            (
                tenant_a,
                employee_id,
                user_id,
                shift_id,
                foreign_policy_id,
                now,
                now,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    report = presensi._work_mode_r0_readiness_report(tenant_id=tenant_a)

    assert report["ready_for_r1"] is False
    assert report["counters"]["duplicate_policy_scope_key"] == 1
    assert report["counters"]["invalid_roster_policy_reference"] == 1


def test_work_mode_r0_cli_returns_machine_readable_report(work_mode_r0_db):
    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    runner = flask_app.test_cli_runner()

    result = runner.invoke(args=["work-mode-readiness-report", "--json-output"])

    assert result.exit_code in {0, 1}
    payload = json.loads(result.output)
    assert payload["phase"] == "WORKMODE-R0"
    assert "legacy_assignment_work_mode" in payload["counters"]
    assert "runtime_snapshot_contract_gap" in payload["counters"]


def test_r1_strict_resolver_rejects_missing_unknown_inactive_and_cross_tenant(
    work_mode_r0_db,
):
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        now = "2026-07-23 00:00:00"
        tenant_a = int(conn.execute(
            """
            INSERT INTO tenants (name, slug, status, created_at)
            VALUES ('Strict Tenant A', 'strict-tenant-a', 'active', ?)
            """,
            (now,),
        ).lastrowid)
        tenant_b = int(conn.execute(
            """
            INSERT INTO tenants (name, slug, status, created_at)
            VALUES ('Strict Tenant B', 'strict-tenant-b', 'active', ?)
            """,
            (now,),
        ).lastrowid)
        inactive_id = int(conn.execute(
            """
            INSERT INTO work_mode_policies (
                tenant_id, key, name, is_active, created_at, updated_at
            ) VALUES (?, 'REMOTE', 'Inactive Remote', 0, ?, ?)
            """,
            (tenant_a, now, now),
        ).lastrowid)
        foreign_id = int(conn.execute(
            """
            INSERT INTO work_mode_policies (
                tenant_id, key, name, is_active, created_at, updated_at
            ) VALUES (?, 'CLIENT_VISIT', 'Tenant B Visit', 1, ?, ?)
            """,
            (tenant_b, now, now),
        ).lastrowid)
        conn.commit()

        missing = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=tenant_a,
        )
        unknown = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=tenant_a,
            work_mode="SOMETHING_NEW",
        )
        inactive = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=tenant_a,
            policy_id=inactive_id,
            work_mode="REMOTE",
        )
        cross_tenant = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=tenant_a,
            policy_id=foreign_id,
            work_mode="CLIENT_VISIT",
        )
    finally:
        conn.close()

    assert missing["reason_code"] == "work_mode_missing"
    assert unknown["reason_code"] == "work_mode_policy_not_found"
    assert inactive["reason_code"] == "work_mode_policy_inactive"
    assert cross_tenant["reason_code"] == "work_mode_policy_tenant_mismatch"


def test_r1_strict_resolver_prefers_tenant_policy_and_accepts_global_fallback(
    work_mode_r0_db,
):
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        now = "2026-07-23 00:00:00"
        tenant_id = int(conn.execute(
            """
            INSERT INTO tenants (name, slug, status, created_at)
            VALUES ('Strict Preference', 'strict-preference', 'active', ?)
            """,
            (now,),
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()
    tenant_policy_id = presensi._create_work_mode_policy({
        "tenant_id": tenant_id,
        "key": "REMOTE",
        "name": "Tenant Remote",
        "description": None,
        "requires_site_geofence": 0,
        "allows_mobile_gps": 1,
        "requires_selfie": 1,
        "requires_task_context": 0,
        "requires_client_context": 0,
        "requires_approval": 0,
        "is_active": 1,
    })
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        tenant_result = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=tenant_id,
            work_mode="REMOTE",
        )
        global_result = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=tenant_id,
            work_mode="ONSITE",
        )
    finally:
        conn.close()

    assert tenant_result["ok"] is True
    assert tenant_result["policy"]["id"] == tenant_policy_id
    assert tenant_result["resolution"] == "tenant_key"
    assert global_result["ok"] is True
    assert global_result["policy"]["tenant_id"] is None
    assert global_result["resolution"] == "global_key"


def test_r10_strict_resolution_is_default_and_legacy_shadow_is_retired(
    work_mode_r0_db,
    monkeypatch,
):
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        presensi._reset_work_mode_shadow_observability()
        monkeypatch.delenv(presensi.WORK_MODE_STRICT_RESOLUTION_FLAG, raising=False)
        without_flag = presensi._resolve_work_mode_policy_with_conn(
            conn,
            tenant_id=None,
            work_mode="UNKNOWN_MODE",
        )
        without_flag_shadow = presensi._work_mode_shadow_observability()

        monkeypatch.setenv(presensi.WORK_MODE_STRICT_RESOLUTION_FLAG, "1")
        strict = presensi._resolve_work_mode_policy_with_conn(
            conn,
            tenant_id=None,
            work_mode="UNKNOWN_MODE",
        )
        strict_shadow = presensi._work_mode_shadow_observability()
    finally:
        conn.close()

    assert without_flag["valid"] is False
    assert without_flag["reason_code"] == "work_mode_policy_not_found"
    assert without_flag_shadow == {
        "comparisons": 0,
        "matches": 0,
        "mismatches": 0,
        "strict_resolution_enabled": True,
    }
    assert strict["valid"] is False
    assert strict["reason_code"] == "work_mode_policy_not_found"
    assert strict_shadow["comparisons"] == 0
    assert strict_shadow["mismatches"] == 0
    assert strict_shadow["strict_resolution_enabled"] is True


def test_r10_retired_flags_cannot_disable_strict_resolution(monkeypatch):
    monkeypatch.delenv(presensi.WORK_MODE_STRICT_RESOLUTION_FLAG, raising=False)
    monkeypatch.setenv(presensi.WORK_MODE_STRICT_TENANT_IDS_FLAG, "12, 44")

    assert presensi._work_mode_strict_resolution_enabled(12) is True
    assert presensi._work_mode_strict_resolution_enabled(44) is True
    assert presensi._work_mode_strict_resolution_enabled(13) is True
    assert presensi._work_mode_strict_resolution_enabled(None) is True


def test_r1_readiness_probe_and_cli_are_read_only(work_mode_r0_db):
    before = _database_counts(work_mode_r0_db)
    report = presensi._work_mode_r1_readiness_report()
    assert _database_counts(work_mode_r0_db) == before
    assert report["phase"] == "WORKMODE-R1"
    assert report["ready_for_cutover"] is True
    assert report["feature_flag"] == "WORK_MODE_STRICT_RESOLUTION_ENABLED"

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    runner = flask_app.test_cli_runner()
    result = runner.invoke(args=["work-mode-strict-readiness-report", "--json-output"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["ready_for_cutover"] is True


def test_r2_bootstrap_backfills_global_policies_to_version_one(work_mode_r0_db):
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            """
            SELECT p.id, p.key, p.current_version_id,
                   v.id AS version_id, v.version, v.status
            FROM work_mode_policies p
            JOIN work_mode_policy_versions v ON v.policy_id = p.id
            WHERE p.tenant_id IS NULL
            ORDER BY p.key
            """
        ).fetchall()
    finally:
        conn.close()

    assert len(rows) == 5
    assert all(row["version"] == 1 for row in rows)
    assert all(row["status"] == "active" for row in rows)
    assert all(row["current_version_id"] == row["version_id"] for row in rows)


def test_r2_create_and_update_append_immutable_policy_versions(work_mode_r0_db):
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        tenant_id = int(conn.execute(
            """
            INSERT INTO tenants (name, slug, status, created_at)
            VALUES ('Version Tenant', 'version-tenant', 'active', '2026-07-23 00:00:00')
            """
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()
    initial = {
        "tenant_id": tenant_id,
        "key": "REMOTE",
        "name": "Remote",
        "description": "Initial behavior",
        "requires_site_geofence": 0,
        "allows_mobile_gps": 1,
        "requires_selfie": 0,
        "requires_task_context": 0,
        "requires_client_context": 0,
        "requires_approval": 0,
        "is_active": 1,
    }
    policy_id = presensi._create_work_mode_policy(initial)
    first_versions = presensi._list_work_mode_policy_versions(policy_id)

    changed = {
        **initial,
        "description": "Requires live work context",
        "requires_selfie": 1,
        "requires_task_context": 1,
    }
    presensi._update_work_mode_policy(policy_id, changed, tenant_id=tenant_id)
    versions = presensi._list_work_mode_policy_versions(policy_id)

    assert len(first_versions) == 1
    assert first_versions[0]["version"] == 1
    assert len(versions) == 2
    assert versions[0]["version"] == 2
    assert versions[0]["status"] == "active"
    assert versions[0]["requires_selfie"] == 1
    assert versions[0]["requires_task_context"] == 1
    assert versions[1]["version"] == 1
    assert versions[1]["status"] == "retired"
    assert versions[1]["effective_to"]

    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        projection = conn.execute(
            "SELECT current_version_id, requires_selfie FROM work_mode_policies WHERE id = ?",
            (policy_id,),
        ).fetchone()
    finally:
        conn.close()
    assert projection["current_version_id"] == versions[0]["id"]
    assert projection["requires_selfie"] == 1


def test_r2_database_rejects_duplicate_scope_key_version(work_mode_r0_db):
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        version = conn.execute(
            "SELECT * FROM work_mode_policy_versions ORDER BY id LIMIT 1"
        ).fetchone()
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO work_mode_policy_versions (
                    policy_id, tenant_id, key, version, name,
                    status, effective_from, created_at
                ) VALUES (?, ?, ?, ?, ?, 'retired', ?, ?)
                """,
                (
                    version["policy_id"],
                    version["tenant_id"],
                    version["key"],
                    version["version"],
                    version["name"],
                    version["effective_from"],
                    version["created_at"],
                ),
            )
    finally:
        conn.rollback()
        conn.close()


def test_r2_strict_resolver_rejects_policy_without_effective_version(work_mode_r0_db):
    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        policy = conn.execute(
            "SELECT id, key FROM work_mode_policies WHERE key = 'REMOTE' AND tenant_id IS NULL"
        ).fetchone()
        conn.execute(
            """
            UPDATE work_mode_policy_versions
            SET effective_from = '2999-01-01 00:00:00'
            WHERE policy_id = ? AND status = 'active'
            """,
            (policy["id"],),
        )
        conn.commit()
        result = presensi._resolve_work_mode_policy_strict_with_conn(
            conn,
            tenant_id=None,
            policy_id=int(policy["id"]),
            work_mode=policy["key"],
        )
    finally:
        conn.close()

    assert result["ok"] is False
    assert result["reason_code"] == "work_mode_policy_not_effective"


def test_r2_readiness_report_and_cli_are_ready(work_mode_r0_db):
    report = presensi._work_mode_r2_readiness_report()

    assert report["ready_for_r3"] is True
    assert report["policy_count"] == 5
    assert report["version_count"] == 5
    assert report["blocker_count"] == 0
    assert report["contract"]["unique_scope_key_version"] is True

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    runner = flask_app.test_cli_runner()
    result = runner.invoke(args=["work-mode-version-readiness-report", "--json-output"])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["ready_for_r3"] is True


def test_r3_manual_roster_requires_explicit_work_mode(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)

    payload, error = presensi._roster_payload_from_form({
        "tenant_id": str(context["tenant_id"]),
        "employee_id": str(context["employee_id"]),
        "employee_user_id": str(context["user_id"]),
        "roster_date": "2026-07-24",
        "shift_id": str(context["shift_id"]),
        "work_mode_policy_id": "",
        "status": "scheduled",
    })

    assert payload is None
    assert error == "Work Mode roster wajib dipilih secara eksplisit."


def test_r3_roster_persists_version_snapshot_and_ignores_later_policy_change(
    work_mode_r0_db,
):
    context = _seed_r3_roster_context(work_mode_r0_db)
    payload, error = presensi._roster_payload_from_form({
        "tenant_id": str(context["tenant_id"]),
        "employee_id": str(context["employee_id"]),
        "employee_user_id": str(context["user_id"]),
        "roster_date": "2026-07-24",
        "shift_id": str(context["shift_id"]),
        "work_mode_policy_id": str(context["policy_id"]),
        "status": "scheduled",
    })
    assert error is None
    roster_id = presensi._upsert_employee_roster(payload or {})

    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        roster_before = conn.execute(
            "SELECT * FROM employee_rosters WHERE id = ?",
            (roster_id,),
        ).fetchone()
        snapshot_before = json.loads(roster_before["work_mode_policy_snapshot"])
        provenance = json.loads(roster_before["work_mode_resolution_provenance"])
    finally:
        conn.close()
    assert roster_before["work_mode_policy_version_id"] == snapshot_before["policy_version_id"]
    assert snapshot_before["requires_selfie"] is False
    assert provenance["fallback_used"] is False
    assert provenance["legacy_sources_consulted"] == []
    assert roster_before["published_at"]

    presensi._update_work_mode_policy(
        context["policy_id"],
        {
            "tenant_id": context["tenant_id"],
            "key": "REMOTE",
            "name": "R3 Remote",
            "description": "Changed after roster publish",
            "requires_site_geofence": 0,
            "allows_mobile_gps": 1,
            "requires_selfie": 1,
            "requires_task_context": 1,
            "requires_client_context": 0,
            "requires_approval": 0,
            "is_active": 1,
        },
        tenant_id=context["tenant_id"],
    )
    plan = presensi._resolve_employee_work_plan(
        context["user_id"],
        "2026-07-24",
    )

    assert plan["ready"] is True
    assert plan["work_mode_policy"]["resolution"] == "immutable_roster_snapshot"
    assert plan["work_mode_policy"]["version_id"] == snapshot_before["policy_version_id"]
    assert plan["work_mode_policy"]["requires_selfie"] is False
    assert plan["work_mode_policy"]["requires_task_context"] is False


def test_r3_lock_preserves_snapshot_and_rejects_invalid_snapshot(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    payload, error = presensi._roster_payload_from_form({
        "tenant_id": str(context["tenant_id"]),
        "employee_id": str(context["employee_id"]),
        "employee_user_id": str(context["user_id"]),
        "roster_date": "2026-07-25",
        "shift_id": str(context["shift_id"]),
        "work_mode_policy_id": str(context["policy_id"]),
        "status": "scheduled",
    })
    assert error is None
    roster_id = presensi._upsert_employee_roster(payload or {})
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        before = conn.execute(
            "SELECT work_mode_policy_snapshot FROM employee_rosters WHERE id = ?",
            (roster_id,),
        ).fetchone()[0]
    finally:
        conn.close()

    locked = presensi._lock_employee_rosters(
        tenant_id=context["tenant_id"],
        date_from="2026-07-25",
        date_to="2026-07-25",
    )
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        after = conn.execute(
            "SELECT work_mode_policy_snapshot, locked_at FROM employee_rosters WHERE id = ?",
            (roster_id,),
        ).fetchone()
        conn.execute(
            "UPDATE employee_rosters SET work_mode_policy_snapshot = '{}' WHERE id = ?",
            (roster_id,),
        )
        conn.execute("UPDATE employee_rosters SET locked_at = NULL WHERE id = ?", (roster_id,))
        conn.commit()
    finally:
        conn.close()

    assert locked == 1
    assert after[0] == before
    assert after[1]
    with pytest.raises(ValueError, match="snapshot Work Mode valid"):
        presensi._lock_employee_rosters(
            tenant_id=context["tenant_id"],
            date_from="2026-07-25",
            date_to="2026-07-25",
        )


def test_r3_import_contract_requires_shift_and_work_mode_columns(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    actor = presensi.User(
        id=context["user_id"],
        email="r3.employee@test.local",
        role="hr_superadmin",
        name="R3 HR",
        tenant_id=context["tenant_id"],
    )

    class Upload:
        filename = "roster.csv"

        @staticmethod
        def read():
            return b"employee_id,roster_date\\n1,2026-07-24\\n"

    with pytest.raises(ValueError, match="shift_id, dan work_mode_policy_id"):
        presensi._roster_import_csv_from_file(Upload(), actor)

    template = (
        Path(presensi.__file__).resolve().parent
        / "templates"
        / "dashboard"
        / "admin_rosters.html"
    ).read_text(encoding="utf-8")
    assert 'id="roster-work-mode" name="work_mode_policy_id" required' in template
    assert 'id="bulk-work-mode" name="work_mode_policy_id" required' in template
    assert '<option value="">Pilih Work Mode</option>' in template


def test_r3_readiness_report_and_cli_are_ready(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    payload, error = presensi._roster_payload_from_form({
        "tenant_id": str(context["tenant_id"]),
        "employee_id": str(context["employee_id"]),
        "employee_user_id": str(context["user_id"]),
        "roster_date": "2026-07-26",
        "shift_id": str(context["shift_id"]),
        "work_mode_policy_id": str(context["policy_id"]),
        "status": "scheduled",
    })
    assert error is None
    presensi._upsert_employee_roster(payload or {})

    report = presensi._work_mode_r3_readiness_report(tenant_id=context["tenant_id"])
    assert report["ready_for_r4"] is True
    assert report["roster_count"] == 1
    assert report["blocker_count"] == 0
    assert report["contract"]["assignment_fallback_allowed"] is False

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    runner = flask_app.test_cli_runner()
    result = runner.invoke(args=[
        "work-mode-roster-readiness-report",
        "--tenant-id",
        str(context["tenant_id"]),
        "--json-output",
    ])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["ready_for_r4"] is True


def test_r9_publish_readiness_exposes_actionable_empty_state(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)

    readiness = presensi._work_mode_roster_publish_readiness(
        tenant_id=context["tenant_id"],
        site_id=None,
        employee_user_id=context["user_id"],
        date_from="2026-07-01",
        date_to="2026-07-31",
    )

    assert readiness["ready"] is False
    assert readiness["blockers"][0]["code"] == "roster_publish_target_empty"
    assert readiness["blockers"][0]["action"]
    assert readiness["authority"] == "employee_rosters"


def test_r9_ui_contract_has_provenance_reason_codes_and_no_assignment_owner():
    root = Path(presensi.__file__).resolve().parent
    roster = (root / "templates/dashboard/admin_rosters.html").read_text(encoding="utf-8")
    policy = (root / "templates/dashboard/admin_policies.html").read_text(encoding="utf-8")
    attendance = (root / "templates/dashboard/admin_attendance.html").read_text(encoding="utf-8")
    employee_js = (root / "static/js/employee_v2_pages.js").read_text(encoding="utf-8")

    assert "data-roster-publication-banner" in roster
    assert "work_mode_policy_version_id" in roster
    assert "hal perlu diselesaikan sebelum roster dapat dikunci dan dipublikasikan" in roster
    assert "Source {{ 'Global master' if is_global else 'Master Akun Bisnis' }} · Version" in policy
    assert "Default work mode dipilih di assignment atau roster." not in policy
    assert "Work Mode mengikuti Roster Employee" in attendance
    assert "site.work_mode" not in attendance
    assert "`[${code}] ${resolved}`" in employee_js


def test_r9_operational_readiness_contract(work_mode_r0_db):
    report = presensi._work_mode_r9_readiness_report()

    assert report["phase"] == "WORKMODE-R9"
    assert report["ui_contract"]["authority_label"] == "Roster Employee"
    assert report["ui_contract"]["assignment_work_mode_owner"] is False
    assert report["ui_contract"]["provenance_visible"] is True


def test_r10_final_constraint_rejects_published_roster_without_work_mode(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="work_mode_publish_contract_invalid"):
            conn.execute(
                """
                INSERT INTO employee_rosters (
                    tenant_id, employee_id, employee_user_id, shift_id,
                    roster_date, status, source, published_at, created_at, updated_at
                ) VALUES (?, ?, ?, ?, '2026-10-01', 'scheduled', 'test', ?, ?, ?)
                """,
                (
                    context["tenant_id"],
                    context["employee_id"],
                    context["user_id"],
                    context["shift_id"],
                    presensi._now_ts(),
                    presensi._now_ts(),
                    presensi._now_ts(),
                ),
            )
    finally:
        conn.rollback()
        conn.close()


def test_r10_cycle_evidence_never_marks_empty_cycle_clean(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)

    evidence = presensi._record_work_mode_cutover_cycle(
        tenant_id=context["tenant_id"],
        cycle_key="2026-10",
    )
    report = presensi._work_mode_r10_readiness_report(tenant_id=context["tenant_id"])

    assert evidence["status"] == "blocked"
    assert evidence["attendance_calculation_count"] == 0
    assert evidence["payroll_count"] == 0
    assert report["cutover_complete"] is False
    assert any(item["code"] == "two_clean_cycles_required" for item in report["blockers"])
    assert report["legacy_runtime"]["legacy_resolver_called"] is False
    assert report["column_cleanup"]["performed"] is False


def test_work_mode_admin_overview_dependencies_do_not_use_invalid_sql_aliases(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)

    shifts = presensi._list_shifts(context["tenant_id"], include_global=True)
    scan = presensi._scan_operational_orphans(context["tenant_id"])

    assert any(int(row["id"]) == context["shift_id"] for row in shifts)
    assert scan["tenant_id"] == context["tenant_id"]
    assert "counts" in scan


def _create_r4_roster_and_plan(db_path: Path, roster_date: str = "2026-07-27") -> tuple[dict, dict]:
    context = _seed_r3_roster_context(db_path)
    payload, error = presensi._roster_payload_from_form({
        "tenant_id": str(context["tenant_id"]),
        "employee_id": str(context["employee_id"]),
        "employee_user_id": str(context["user_id"]),
        "roster_date": roster_date,
        "shift_id": str(context["shift_id"]),
        "work_mode_policy_id": str(context["policy_id"]),
        "status": "scheduled",
    })
    assert error is None
    presensi._upsert_employee_roster(payload or {})
    plan = presensi._resolve_employee_work_plan(context["user_id"], roster_date)
    assert plan["ready"] is True
    return context, plan


def _write_r4_attendance(context: dict, plan: dict, action: str, work_date: str) -> dict:
    return presensi._create_attendance_record(
        employee={
            "id": context["employee_id"],
            "name": "R3 Employee",
            "tenant_id": context["tenant_id"],
        },
        employee_email="r3.employee@test.local",
        action=action,
        method="manual",
        device_time=None,
        source="workmode_r4_test",
        employee_user_id=context["user_id"],
        work_plan=plan,
        work_date=work_date,
        source_request_id=f"r4:{work_date}:{action}",
    )


def test_r4_attendance_persists_policy_version_and_behavior_snapshot(work_mode_r0_db):
    context, plan = _create_r4_roster_and_plan(work_mode_r0_db)
    _write_r4_attendance(context, plan, "checkin", "2026-07-27")

    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        row = conn.execute("SELECT * FROM attendance ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    contract = json.loads(row["work_plan_snapshot"])
    snapshot = json.loads(row["work_mode_policy_snapshot"])

    assert row["work_mode"] == "REMOTE"
    assert row["work_mode_policy_id"] == context["policy_id"]
    assert row["work_mode_policy_version_id"] == snapshot["policy_version_id"]
    assert contract["work_mode_policy_snapshot"] == snapshot
    assert snapshot["requires_site_geofence"] is False
    assert snapshot["requires_selfie"] is False


def test_r4_checkout_reuses_checkin_snapshot_after_master_change(work_mode_r0_db):
    context, plan = _create_r4_roster_and_plan(work_mode_r0_db)
    _write_r4_attendance(context, plan, "checkin", "2026-07-27")
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        original_contract = json.loads(
            conn.execute(
                "SELECT work_plan_snapshot FROM attendance WHERE action = 'checkin'"
            ).fetchone()[0]
        )
    finally:
        conn.close()

    presensi._update_work_mode_policy(
        context["policy_id"],
        {
            "tenant_id": context["tenant_id"],
            "key": "REMOTE",
            "name": "R4 Remote Changed",
            "requires_site_geofence": 0,
            "allows_mobile_gps": 1,
            "requires_selfie": 1,
            "requires_task_context": 1,
            "requires_client_context": 0,
            "requires_approval": 0,
            "is_active": 1,
        },
        tenant_id=context["tenant_id"],
    )
    checkout_plan = presensi._work_plan_from_attendance_snapshot(original_contract)
    assert checkout_plan and checkout_plan["ready"] is True
    assert checkout_plan["work_mode_policy"]["requires_selfie"] is False
    _write_r4_attendance(context, checkout_plan, "checkout", "2026-07-27")

    conn = sqlite3.connect(work_mode_r0_db)
    try:
        snapshots = conn.execute(
            """
            SELECT work_mode_policy_version_id, work_mode_policy_snapshot
            FROM attendance
            ORDER BY id
            """
        ).fetchall()
    finally:
        conn.close()
    assert len(snapshots) == 2
    assert snapshots[0] == snapshots[1]


def test_r4_invalid_legacy_snapshot_is_readable_but_not_ready(work_mode_r0_db):
    historical = {
        "ready": True,
        "source": "roster",
        "shift_id": 1,
        "scheduled_start": "08:00",
        "scheduled_end": "17:00",
        "work_mode": "ONSITE",
    }
    plan = presensi._work_plan_from_attendance_snapshot(historical)

    assert plan is not None
    assert plan["shift_id"] == 1
    assert plan["ready"] is False
    assert any(item["code"] == "work_mode_snapshot_invalid" for item in plan["blockers"])


def test_r4_overnight_checkout_keeps_open_work_date_snapshot(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        conn.execute(
            """
            UPDATE shifts
            SET start_time = '22:00', end_time = '06:00', is_overnight = 1
            WHERE id = ?
            """,
            (context["shift_id"],),
        )
        conn.commit()
    finally:
        conn.close()
    payload, error = presensi._roster_payload_from_form({
        "tenant_id": str(context["tenant_id"]),
        "employee_id": str(context["employee_id"]),
        "employee_user_id": str(context["user_id"]),
        "roster_date": "2026-07-27",
        "shift_id": str(context["shift_id"]),
        "work_mode_policy_id": str(context["policy_id"]),
        "status": "scheduled",
    })
    assert error is None
    presensi._upsert_employee_roster(payload or {})
    plan = presensi._resolve_employee_work_plan(context["user_id"], "2026-07-27")
    _write_r4_attendance(context, plan, "checkin", "2026-07-27")

    conn = sqlite3.connect(work_mode_r0_db)
    try:
        checkin_contract = json.loads(
            conn.execute(
                "SELECT work_plan_snapshot FROM attendance WHERE action = 'checkin'"
            ).fetchone()[0]
        )
    finally:
        conn.close()
    checkout_plan = presensi._work_plan_from_attendance_snapshot(checkin_contract)
    assert checkout_plan and checkout_plan["is_overnight"] is True
    _write_r4_attendance(context, checkout_plan, "checkout", "2026-07-27")

    report = presensi._work_mode_r4_readiness_report(tenant_id=context["tenant_id"])
    assert report["ready_for_r5"] is True


def test_r4_manual_approval_and_correction_preserve_snapshot(work_mode_r0_db):
    context, plan = _create_r4_roster_and_plan(work_mode_r0_db)
    reviewer = presensi.User(
        id=context["user_id"],
        email="r3.employee@test.local",
        role="hr_superadmin",
        name="R4 Reviewer",
        tenant_id=context["tenant_id"],
    )
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        request_id = int(conn.execute(
            """
            INSERT INTO manual_attendance_requests (
                employee_id, employee_name, employee_email, date, time, action,
                reason, created_by_user_id, created_by_email, created_by_role,
                created_at, status
            ) VALUES (?, 'R3 Employee', 'r3.employee@test.local', '2026-07-27',
                      '08:00', 'checkin', 'R4 manual test', ?,
                      'r3.employee@test.local', 'hr_superadmin', ?, 'PENDING')
            """,
            (context["employee_id"], context["user_id"], "2026-07-23 00:00:00"),
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()
    approved, message = presensi._approve_manual_request_atomic(request_id, reviewer, "approved")
    assert approved is True, message

    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        attendance = conn.execute(
            "SELECT * FROM attendance WHERE manual_request_id = ?",
            (request_id,),
        ).fetchone()
        original_contract = json.loads(attendance["work_plan_snapshot"])
        correction = {
            "id": 9901,
            "correction_key": "r4-correction",
            "correction_type": "time",
            "employee_id": context["employee_id"],
            "employee_user_id": context["user_id"],
            "employee_email": "r3.employee@test.local",
            "work_date": "2026-07-27",
            "before_json": "{}",
            "after_json": json.dumps({"action": "checkout", "time": "17:00"}),
            "reason": "R4 correction test",
        }
        event_ids = presensi._materialize_attendance_correction_with_conn(
            conn,
            correction,
            reviewer,
        )
        conn.commit()
        event = conn.execute(
            "SELECT context_snapshot_json FROM attendance_events WHERE id = ?",
            (event_ids[-1],),
        ).fetchone()
    finally:
        conn.close()
    event_context = json.loads(event["context_snapshot_json"])

    assert attendance["work_mode_policy_version_id"] == original_contract["work_mode_policy_version_id"]
    assert json.loads(attendance["work_mode_policy_snapshot"]) == original_contract["work_mode_policy_snapshot"]
    assert (
        event_context["work_plan_contract"]["work_mode_policy_snapshot"]
        == original_contract["work_mode_policy_snapshot"]
    )


def test_r4_readiness_report_and_cli_are_ready(work_mode_r0_db):
    context, plan = _create_r4_roster_and_plan(work_mode_r0_db)
    _write_r4_attendance(context, plan, "checkin", "2026-07-27")
    contract = presensi._work_mode_r4_readiness_report(tenant_id=context["tenant_id"])

    assert contract["ready_for_r5"] is True
    assert contract["attendance_count"] == 1
    assert contract["blocker_count"] == 0
    assert contract["contract"]["checkin_checkout_same_snapshot_required"] is True

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    result = flask_app.test_cli_runner().invoke(args=[
        "work-mode-attendance-readiness-report",
        "--tenant-id",
        str(context["tenant_id"]),
        "--json-output",
    ])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["ready_for_r5"] is True


@pytest.mark.parametrize(
    ("policy", "attendance_policy", "method", "expected_methods"),
    [
        (
            {"key": "ONSITE", "requires_site_geofence": True, "allows_mobile_gps": False},
            {"allow_gps": 1, "allow_qr": 1, "require_selfie": 0},
            "gps",
            {"gps", "gps_selfie", "qr"},
        ),
        (
            {"key": "REMOTE", "requires_site_geofence": False, "allows_mobile_gps": True},
            {"allow_gps": 1, "allow_qr": 0, "require_selfie": 0},
            "gps",
            {"gps", "gps_selfie"},
        ),
        (
            {
                "key": "CLIENT_VISIT",
                "requires_site_geofence": False,
                "allows_mobile_gps": True,
                "requires_selfie": True,
                "requires_task_context": True,
                "requires_client_context": True,
            },
            {"allow_gps": 1, "allow_qr": 1, "require_selfie": 0},
            "gps_selfie",
            {"gps_selfie"},
        ),
    ],
)
def test_r5_decision_table_positive_matrix(
    work_mode_r0_db,
    policy,
    attendance_policy,
    method,
    expected_methods,
):
    decision = presensi._work_mode_attendance_decision(
        work_mode_policy=policy,
        attendance_policy=attendance_policy,
        method=method,
        site={"latitude": -6.2, "longitude": 106.8, "radius_meters": 100},
        lat=-6.2,
        lng=106.8,
        selfie_present=True,
        task_context="Patrol inspection",
        client_context="Client A",
    )

    assert decision["ready"] is True
    assert set(decision["allowed_methods"]) == expected_methods
    assert decision["qr_geofence_rule"] in {
        "site_scoped_qr_substitutes_gps",
        "site_scoped_qr",
    }


@pytest.mark.parametrize(
    ("policy", "attendance_policy", "method", "payload", "reason_code"),
    [
        (
            {"requires_site_geofence": False, "allows_mobile_gps": False},
            {"allow_gps": 1, "allow_qr": 0},
            "gps",
            {"lat": -6.2, "lng": 106.8},
            "mobile_gps_not_allowed",
        ),
        (
            {"requires_site_geofence": True, "allows_mobile_gps": False},
            {"allow_gps": 1, "allow_qr": 1},
            "gps",
            {"lat": -7.0, "lng": 107.0},
            "outside_site_geofence",
        ),
        (
            {"allows_mobile_gps": True, "requires_selfie": True},
            {"allow_gps": 1, "allow_qr": 1},
            "qr",
            {},
            "qr_selfie_unsupported",
        ),
        (
            {"allows_mobile_gps": True, "requires_task_context": True},
            {"allow_gps": 1},
            "gps",
            {"lat": -6.2, "lng": 106.8},
            "task_context_required",
        ),
        (
            {"allows_mobile_gps": True, "requires_client_context": True},
            {"allow_gps": 1},
            "gps",
            {"lat": -6.2, "lng": 106.8},
            "client_context_required",
        ),
    ],
)
def test_r5_decision_table_negative_matrix(
    work_mode_r0_db,
    policy,
    attendance_policy,
    method,
    payload,
    reason_code,
):
    decision = presensi._work_mode_attendance_decision(
        work_mode_policy=policy,
        attendance_policy=attendance_policy,
        method=method,
        site={"latitude": -6.2, "longitude": 106.8, "radius_meters": 100},
        **payload,
    )

    assert decision["ready"] is False
    assert reason_code in {item["code"] for item in decision["blockers"]}


def test_r5_rejection_response_has_reason_code_and_audit_event(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    actor = presensi.User(
        id=context["user_id"],
        email="r3.employee@test.local",
        role="employee",
        name="R5 Employee",
        tenant_id=context["tenant_id"],
    )
    decision = {
        "ready": False,
        "blockers": [{"code": "task_context_required", "message": "Konteks tugas wajib diisi."}],
    }
    flask_app = presensi.create_app()
    with flask_app.test_request_context("/api/attendance/checkin", method="POST"):
        response, status = presensi._attendance_work_mode_rejection_response(
            user=actor,
            action="checkin",
            decision=decision,
            work_plan={
                "work_mode": "REMOTE",
                "work_mode_policy_id": context["policy_id"],
                "work_mode_policy_version_id": 1,
            },
            method="gps",
        )
        body = response.get_json()

    conn = sqlite3.connect(work_mode_r0_db)
    try:
        audit = conn.execute(
            """
            SELECT action, details_json
            FROM audit_logs
            WHERE action = 'WORK_MODE_REJECTED'
            ORDER BY id DESC LIMIT 1
            """
        ).fetchone()
    finally:
        conn.close()
    assert status == 400
    assert body["data"]["code"] == "task_context_required"
    assert audit[0] == "WORK_MODE_REJECTED"
    assert json.loads(audit[1])["reason_code"] == "task_context_required"


def test_r5_readiness_report_and_cli_are_ready(work_mode_r0_db):
    report = presensi._work_mode_r5_readiness_report()

    assert report["ready_for_r6"] is True
    assert report["blocker_count"] == 0
    assert report["contract"]["single_backend_decision_table"] is True
    assert report["contract"]["qr_geofence_rule"] == "site_scoped_qr_substitutes_gps"

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    result = flask_app.test_cli_runner().invoke(args=[
        "work-mode-enforcement-readiness-report",
        "--json-output",
    ])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["ready_for_r6"] is True


def test_r6_form_and_direct_writers_reject_approval_flag(work_mode_r0_db):
    flask_app = presensi.create_app()
    with flask_app.test_request_context(
        "/",
        method="POST",
        data={
            "key": "REMOTE",
            "name": "Remote",
            "requires_approval": "1",
            "is_active": "1",
        },
    ):
        payload, error = presensi._work_mode_policy_payload_from_form(
            presensi.request.form,
            tenant_id=10,
        )
    assert payload is None
    assert error == "Approval Work Mode belum didukung dan tidak dapat diaktifkan."

    with pytest.raises(ValueError, match="Approval Work Mode belum didukung"):
        presensi._create_work_mode_policy({
            "tenant_id": 10,
            "key": "REMOTE",
            "name": "Remote",
            "requires_approval": 1,
            "is_active": 1,
        })


def test_r6_policy_ui_does_not_expose_approval_checkbox(work_mode_r0_db):
    template = (
        Path(presensi.__file__).resolve().parent
        / "templates"
        / "dashboard"
        / "admin_policies.html"
    ).read_text(encoding="utf-8")

    assert 'name="requires_approval"' not in template
    assert "Approval {{ 'yes'" not in template


def test_r6_retirement_creates_new_version_and_preserves_history(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        active_version_id = int(conn.execute(
            """
            SELECT id FROM work_mode_policy_versions
            WHERE policy_id = ? AND status = 'active'
            """,
            (context["policy_id"],),
        ).fetchone()[0])
        conn.execute(
            "UPDATE work_mode_policies SET requires_approval = 1 WHERE id = ?",
            (context["policy_id"],),
        )
        conn.execute(
            "UPDATE work_mode_policy_versions SET requires_approval = 1 WHERE id = ?",
            (active_version_id,),
        )
        conn.commit()
    finally:
        conn.close()

    before = presensi._work_mode_r6_readiness_report(tenant_id=context["tenant_id"])
    applied = presensi._work_mode_r6_readiness_report(
        tenant_id=context["tenant_id"],
        apply_retirement=True,
    )

    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        old_version = conn.execute(
            "SELECT * FROM work_mode_policy_versions WHERE id = ?",
            (active_version_id,),
        ).fetchone()
        current = conn.execute(
            """
            SELECT p.requires_approval AS base_approval,
                   v.id AS version_id, v.requires_approval AS version_approval,
                   v.status
            FROM work_mode_policies p
            JOIN work_mode_policy_versions v ON v.id = p.current_version_id
            WHERE p.id = ?
            """,
            (context["policy_id"],),
        ).fetchone()
    finally:
        conn.close()

    assert before["ready_for_r7"] is False
    assert applied["ready_for_r7"] is True
    assert applied["retired_policy_ids"] == [context["policy_id"]]
    assert old_version["requires_approval"] == 1
    assert old_version["status"] == "retired"
    assert current["version_id"] != active_version_id
    assert current["base_approval"] == 0
    assert current["version_approval"] == 0
    assert current["status"] == "active"


def test_r6_readiness_report_and_cli_are_ready(work_mode_r0_db):
    report = presensi._work_mode_r6_readiness_report()

    assert report["ready_for_r7"] is True
    assert report["decision"] == "retire"
    assert report["capability_enabled"] is False
    assert report["contract"]["ui_field_visible"] is False
    assert report["contract"]["backend_write_allowed"] is False

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    result = flask_app.test_cli_runner().invoke(args=[
        "work-mode-approval-readiness-report",
        "--json-output",
    ])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["ready_for_r7"] is True


def test_r7_assignment_and_site_writers_ignore_legacy_work_mode(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        client_id = int(conn.execute(
            """
            INSERT INTO clients (
                tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, is_active, created_at
            ) VALUES (?, 'R7 Client', 'Jakarta', 'r7-client@test.local',
                      '0210001', 'R7 PIC', 'PIC', '081200000071', 1,
                      '2026-07-23 00:00:00')
            """,
            (context["tenant_id"],),
        ).lastrowid)
        site_id = int(conn.execute(
            """
            INSERT INTO sites (
                tenant_id, client_id, client_name, name, timezone, work_mode,
                latitude, longitude, radius_meters, is_active, created_at
            ) VALUES (?, ?, 'R7 Client', 'R7 Site', 'Asia/Jakarta', NULL,
                      -6.2, 106.8, 100, 1, '2026-07-23 00:00:00')
            """,
            (context["tenant_id"], client_id),
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()

    assignment_id = presensi._create_assignment(
        employee_user_id=context["user_id"],
        site_id=site_id,
        shift_id=None,
        job_title="R7",
        start_date="2026-07-23",
        end_date=None,
        status="ACTIVE",
        work_mode_policy_id=context["policy_id"],
        default_work_mode="REMOTE",
    )
    presensi._update_site(
        site_id,
        client_id,
        "R7 Site",
        -6.2,
        106.8,
        100,
        None,
        "Asia/Jakarta",
        "REMOTE",
    )

    conn = sqlite3.connect(work_mode_r0_db)
    try:
        assignment = conn.execute(
            "SELECT work_mode_policy_id, default_work_mode FROM assignments WHERE id = ?",
            (assignment_id,),
        ).fetchone()
        site_mode = conn.execute(
            "SELECT work_mode FROM sites WHERE id = ?",
            (site_id,),
        ).fetchone()[0]
    finally:
        conn.close()
    assert assignment == (None, None)
    assert site_mode is None


def test_r7_retirement_archives_all_legacy_sources_with_provenance(work_mode_r0_db):
    context = _seed_r3_roster_context(work_mode_r0_db)
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        client_id = int(conn.execute(
            """
            INSERT INTO clients (
                tenant_id, name, address, office_email, office_phone,
                pic_name, pic_title, pic_phone, is_active, created_at
            ) VALUES (?, 'R7 Archive Client', 'Jakarta',
                      'r7-archive@test.local', '0210002', 'R7 PIC', 'PIC',
                      '081200000072', 1, '2026-07-23 00:00:00')
            """,
            (context["tenant_id"],),
        ).lastrowid)
        site_id = int(conn.execute(
            """
            INSERT INTO sites (
                tenant_id, client_id, client_name, name, work_mode,
                is_active, created_at
            ) VALUES (?, ?, 'R7 Archive Client', 'R7 Archive Site', 'ONSITE',
                      1, '2026-07-23 00:00:00')
            """,
            (context["tenant_id"], client_id),
        ).lastrowid)
        assignment_id = int(conn.execute(
            """
            INSERT INTO assignments (
                employee_user_id, tenant_id, client_id, site_id, branch_id,
                start_date, status, work_mode_policy_id, default_work_mode,
                created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, '2026-07-23', 'ACTIVE', ?, 'REMOTE',
                      '2026-07-23 00:00:00', '2026-07-23 00:00:00')
            """,
            (
                context["user_id"],
                context["tenant_id"],
                client_id,
                site_id,
                site_id,
                context["policy_id"],
            ),
        ).lastrowid)
        pending_id = int(conn.execute(
            """
            INSERT INTO pending_employee_assignments (
                employee_email, site_id, start_date, status, created_at,
                work_mode_policy_id, default_work_mode
            ) VALUES ('pending-r7@test.local', ?, '2026-07-23', 'ACTIVE',
                      '2026-07-23 00:00:00', ?, 'CLIENT_VISIT')
            """,
            (site_id, context["policy_id"]),
        ).lastrowid)
        conn.commit()
    finally:
        conn.close()

    before = presensi._work_mode_r7_readiness_report(tenant_id=context["tenant_id"])
    after = presensi._work_mode_r7_readiness_report(
        tenant_id=context["tenant_id"],
        apply_retirement=True,
    )
    archives = presensi._work_mode_legacy_archive_rows()

    conn = sqlite3.connect(work_mode_r0_db)
    try:
        assignment = conn.execute(
            "SELECT work_mode_policy_id, default_work_mode FROM assignments WHERE id = ?",
            (assignment_id,),
        ).fetchone()
        pending = conn.execute(
            """
            SELECT work_mode_policy_id, default_work_mode
            FROM pending_employee_assignments WHERE id = ?
            """,
            (pending_id,),
        ).fetchone()
        site_mode = conn.execute("SELECT work_mode FROM sites WHERE id = ?", (site_id,)).fetchone()[0]
    finally:
        conn.close()

    assert before["ready_for_r8"] is False
    assert before["legacy_row_count"] == 3
    assert after["ready_for_r8"] is True
    assert after["archived_this_run"] == 3
    assert assignment == (None, None)
    assert pending == (None, None)
    assert site_mode is None
    assert {(row["source_table"], row["source_id"]) for row in archives} == {
        ("assignments", assignment_id),
        ("pending_employee_assignments", pending_id),
        ("sites", site_id),
    }
    assert all(row["provenance"] == "WORKMODE-R7" for row in archives)

    conn = sqlite3.connect(work_mode_r0_db)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("BEGIN")
        assert presensi._restore_work_mode_legacy_archive_with_conn(
            conn,
            source_table="assignments",
            source_id=assignment_id,
        ) is True
        restored = conn.execute(
            "SELECT work_mode_policy_id, default_work_mode FROM assignments WHERE id = ?",
            (assignment_id,),
        ).fetchone()
        conn.rollback()
    finally:
        conn.close()
    assert restored["work_mode_policy_id"] == context["policy_id"]
    assert restored["default_work_mode"] == "REMOTE"


def test_r7_assignment_and_site_mutation_cannot_change_roster_resolution(work_mode_r0_db):
    context, plan_before = _create_r4_roster_and_plan(work_mode_r0_db)
    conn = sqlite3.connect(work_mode_r0_db)
    try:
        conn.execute(
            """
            UPDATE assignments
            SET work_mode_policy_id = NULL, default_work_mode = 'ONSITE'
            WHERE employee_user_id = ?
            """,
            (context["user_id"],),
        )
        conn.execute(
            "UPDATE sites SET work_mode = 'ONSITE' WHERE tenant_id = ?",
            (context["tenant_id"],),
        )
        conn.commit()
    finally:
        conn.close()
    plan_after = presensi._resolve_employee_work_plan(context["user_id"], "2026-07-27")

    assert plan_after["ready"] is True
    assert plan_after["source"] == "roster"
    assert plan_after["work_mode"] == plan_before["work_mode"] == "REMOTE"
    assert plan_after["work_mode_policy"]["version_id"] == plan_before["work_mode_policy"]["version_id"]
    assert plan_after["resolution_provenance"]["legacy_sources_consulted"] == []


def test_r7_readiness_report_and_cli_are_ready(work_mode_r0_db):
    report = presensi._work_mode_r7_readiness_report()

    assert report["ready_for_r8"] is True
    assert report["legacy_row_count"] == 0
    assert report["contract"]["runtime_authority"] == "employee_rosters"
    assert report["contract"]["assignment_site_fallback_enabled"] is False

    flask_app = presensi.create_app()
    flask_app.config.update(TESTING=True)
    result = flask_app.test_cli_runner().invoke(args=[
        "work-mode-legacy-readiness-report",
        "--json-output",
    ])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["ready_for_r8"] is True
