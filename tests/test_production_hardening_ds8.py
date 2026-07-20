from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import app as presensi
from tests.test_overtime_engine_ds4 import _prepare_ds4


def test_ds8_sqlite_and_verified_backup_readiness(tmp_path, monkeypatch):
    _timesheet, _actor = _prepare_ds4(tmp_path, monkeypatch)
    backup_dir = tmp_path / "verified-backups"

    report = presensi._production_hardening_report(
        tenant_id=50100,
        run_backup=True,
        backup_dir=str(backup_dir),
    )
    checks = {item["key"]: item for item in report["checks"]}

    assert report["contract_version"] == presensi.HARDENING_CONTRACT_VERSION
    assert report["ready_for_ds8"] is True
    assert checks["sqlite_wal"]["ok"] is True
    assert checks["sqlite_foreign_keys"]["ok"] is True
    assert checks["sqlite_busy_timeout"]["value"] >= 30_000
    assert checks["database_integrity"]["value"] == "ok"
    verification = checks["backup_restore_verification"]["value"]["verification"]
    assert verification["restore_open_verified"] is True
    assert verification["integrity_check"] == "ok"
    assert len(verification["sha256"]) == 64
    assert report["warning_count"] > 0
    assert all(item["code"] == "representative_volume_not_met" for item in report["warnings"])
    assert report["synthetic_benchmark"]["event_rows"] == 1000
    assert report["synthetic_benchmark"]["export_rows"] == presensi.REPORT_EXPORT_MAX_ROWS
    assert report["synthetic_benchmark"]["passed"] is True


def test_ds8_expired_worker_lease_is_recovered_for_retry(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)
    conn = presensi._db_connect()
    try:
        presensi._ensure_canonical_workflow_schema(conn)
        expired = (datetime.now() - timedelta(minutes=10)).strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO canonical_workflow_batches (
                batch_key, contract_version, tenant_id, stage, period_start,
                period_end, payroll_period, status, requested_count,
                actor_user_id, actor_email, created_at, started_at, updated_at,
                run_token, lease_expires_at, heartbeat_at
            ) VALUES (?, ?, ?, 'prepare', ?, ?, ?, 'running', 1, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "ds8-crash-recovery", presensi.WORKFLOW_CONTRACT_VERSION, 50100,
                "2026-07-18", "2026-07-18", "2026-07", actor.id, actor.email,
                expired, expired, expired, "dead-worker", expired, expired,
            ),
        )
        batch_id = conn.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        conn.execute(
            """
            INSERT INTO canonical_workflow_items (
                batch_id, employee_id, employee_email, status, attempt_count,
                started_at, updated_at
            ) VALUES (?, 50500, 'stage5@test.local', 'running', 1, ?, ?)
            """,
            (batch_id, expired, expired),
        )
        conn.commit()
    finally:
        conn.close()

    recovered = presensi._recover_stale_canonical_workflows()
    payload = presensi._canonical_workflow_batch_payload(batch_id, actor)

    assert recovered["recovered_batches"] == 1
    assert recovered["recovered_items"] == 1
    assert payload["status"] == "failed"
    assert payload["recovery_count"] == 1
    assert payload["items"][0]["status"] == "failed"
    assert payload["items"][0]["last_error_code"] == "workflow_lease_expired"


def test_ds8_concurrent_same_key_has_single_execution(tmp_path, monkeypatch):
    _timesheet, actor = _prepare_ds4(tmp_path, monkeypatch)

    def run():
        return presensi._run_canonical_workflow_batch(
            batch_key="ds8-concurrent-idempotency",
            stage="prepare",
            employee_ids=[50500],
            period_start="2026-07-18",
            period_end="2026-07-18",
            actor=actor,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _value: run(), range(2)))

    assert sorted(result["idempotent_replay"] for result in results) == [False, True]
    assert {result["id"] for result in results} == {results[0]["id"]}
    final = presensi._canonical_workflow_batch_payload(results[0]["id"], actor)
    assert final["items"][0]["attempt_count"] == 1
    assert final["status"] == "completed"
