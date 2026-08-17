from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
import sqlite3
from time import perf_counter

import app as presensi
from services.duty_coverage import (
    DutyCoverageCandidatePreviewService,
    DutyCoverageNotificationOutboxService,
    DutyCoverageOperationsService,
)
from tests.test_duty_coverage_phase1_foundation import _login, duty_coverage_app
from tests.test_duty_coverage_phase2_candidates import _add_candidate, _prepare_phase2
from tests.test_duty_coverage_phase3_planned import _enable_phase3
from tests.test_duty_coverage_phase4_apply import _setup_approved


def test_phase9_notification_outbox_retries_deduplicates_alerts_and_preserves_apply(
    duty_coverage_app,
    monkeypatch,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(application, db_path, context)

    monkeypatch.setattr(
        presensi,
        "_send_notification",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(RuntimeError("outage")),
    )
    with application.test_client() as client:
        _login(client, context)
        response = client.post(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/apply",
            json={
                "expected_revision": approved["case"]["revision"],
                "candidate_freshness_token": approved["candidate"]["freshness_token"],
                "request_key": "phase9-outbox-apply-0001",
            },
            headers={
                "X-CSRF-Token": "duty-coverage-csrf",
                "X-Duty-Coverage-UI": "phase6",
            },
        )
        assert response.status_code == 200
        result = response.get_json()["data"]
        assert result["case"]["status"] == "APPLIED"
        assert result["notification_delivery"]["status"] == "partial_failure"
        assert result["notification_delivery"]["queued"] >= 1

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT * FROM duty_coverage_notification_outbox WHERE tenant_id = ?",
        (tenant_a,),
    ).fetchall()
    assert rows
    assert {row["status"] for row in rows} == {"failed"}
    assert {row["attempt_count"] for row in rows} == {1}
    assert conn.execute(
        "SELECT status FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()[0] == "APPLIED"

    conn.execute(
        """
        UPDATE duty_coverage_notification_outbox
        SET attempt_count = 3, next_attempt_at = '2026-08-16 08:00:00'
        WHERE tenant_id = ?
        """,
        (tenant_a,),
    )
    conn.commit()
    snapshot = DutyCoverageOperationsService(
        conn,
        tenant_a,
        now_provider=lambda: datetime(2026, 8, 16, 12, 0, 0),
    ).snapshot()
    assert "coverage_notification_delivery_repeated_failure" in {
        alert["code"] for alert in snapshot["alerts"]
    }

    delivered = []
    outbox = DutyCoverageNotificationOutboxService(
        conn,
        tenant_a,
        now_provider=lambda: datetime(2026, 8, 16, 12, 0, 0),
    )
    retried = outbox.process_due(
        lambda user_id, title, message, kind: delivered.append(
            (user_id, title, message, kind)
        )
    )
    assert retried["delivered"] == len(rows)
    assert retried["failed"] == 0
    assert len(delivered) == len(rows)
    assert conn.execute(
        "SELECT COUNT(*) FROM duty_coverage_notification_outbox WHERE status = 'delivered'"
    ).fetchone()[0] == len(rows)

    case = conn.execute(
        "SELECT id, revision FROM duty_coverage_cases WHERE case_key = ?", (case_key,)
    ).fetchone()
    queued_again = outbox.enqueue(
        case_id=int(case["id"]),
        event_key=f"planned_apply:r{int(case['revision'])}",
        recipients=[int(row["recipient_user_id"]) for row in rows],
        title="Penggantian diterapkan",
        message="Duplicate retry must not duplicate delivery intent.",
    )
    conn.commit()
    assert queued_again["inserted"] == 0
    assert queued_again["existing"] == len(rows)
    exhausted_id = int(rows[0]["id"])
    conn.execute(
        """
        UPDATE duty_coverage_notification_outbox
        SET status = 'processing', attempt_count = 4, max_attempts = 5,
            next_attempt_at = '2026-08-16 07:00:00',
            updated_at = '2026-08-16 07:00:00', delivered_at = NULL
        WHERE id = ?
        """,
        (exhausted_id,),
    )
    conn.commit()
    exhausted = outbox.process_due(
        lambda *_args: (_ for _ in ()).throw(RuntimeError("still unavailable"))
    )
    assert exhausted["stale_recovered"] == 1
    assert exhausted["failed"] == 1
    assert exhausted["exhausted"] == 1
    exhausted_row = conn.execute(
        "SELECT status, attempt_count, last_error_code FROM duty_coverage_notification_outbox WHERE id = ?",
        (exhausted_id,),
    ).fetchone()
    assert tuple(exhausted_row) == ("failed", 5, "RuntimeError")
    exhausted_snapshot = DutyCoverageOperationsService(
        conn,
        tenant_a,
        now_provider=lambda: datetime(2026, 8, 16, 12, 0, 0),
    ).snapshot()
    assert exhausted_snapshot["metrics"]["notification_retry_exhausted"] == 1
    conn.close()


def test_phase9_candidate_scale_latency_and_query_budget(duty_coverage_app):
    _, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case, _ = _prepare_phase2(db_path, context)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    for index in range(1000):
        _add_candidate(conn, context, f"Load-{index:04d}")
    conn.commit()
    service = DutyCoverageCandidatePreviewService(
        conn, tenant_a, identity_secret="phase9-load-secret"
    )
    statements = []
    conn.set_trace_callback(
        lambda sql: statements.append(sql)
        if sql.lstrip().upper().startswith("SELECT")
        else None
    )
    started = perf_counter()
    preview = service.preview(case["case_key"], query="Load", page_size=100)
    candidate_elapsed = perf_counter() - started
    conn.set_trace_callback(None)
    assert preview["pagination"]["total"] == 1000
    assert len(preview["candidates"]) == 100
    assert len(statements) <= 9
    assert candidate_elapsed < 2.0
    print(
        f"PHASE9_CANDIDATE_BENCHMARK total=1000 page=100 "
        f"selects={len(statements)} elapsed_seconds={candidate_elapsed:.4f} target_seconds=2.0"
    )
    conn.close()


def test_phase9_apply_transaction_latency_budget(duty_coverage_app):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    case_key, approved, _, _ = _setup_approved(
        application, db_path, context, candidate_query="Available"
    )
    with application.test_client() as client:
        _login(client, context)
        started = perf_counter()
        applied = client.post(
            f"/dashboard/admin/rosters/duty-coverage/cases/{case_key}/planned/apply",
            json={
                "expected_revision": approved["case"]["revision"],
                "candidate_freshness_token": approved["candidate"]["freshness_token"],
                "request_key": "phase9-latency-apply-0001",
            },
            headers={"X-CSRF-Token": "duty-coverage-csrf"},
        )
        apply_elapsed = perf_counter() - started
    assert applied.status_code == 200
    assert apply_elapsed < 2.0
    print(
        f"PHASE9_APPLY_BENCHMARK elapsed_seconds={apply_elapsed:.4f} "
        "target_seconds=2.0 transaction=BEGIN_IMMEDIATE"
    )


def test_phase9_disposable_migration_backup_restore_and_cli_rehearsal(
    duty_coverage_app,
):
    application, db_path, contexts, tenant_a, _ = duty_coverage_app
    context = contexts[tenant_a]
    _prepare_phase2(db_path, context)
    _enable_phase3(application, tenant_a)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    result = DutyCoverageOperationsService(
        conn, tenant_a
    ).migration_backup_restore_rehearsal(
        migration_path=Path(presensi.__file__).resolve().parent
        / "migrations"
        / "20260816_duty_coverage_phase1.sql"
    )
    conn.close()
    assert result["ok"] is True
    assert result["migration_applied_twice"] is True
    assert result["migration_integrity_check"] == "ok"
    assert result["restore_integrity_check"] == "ok"
    assert result["counts_match"] is True
    assert result["disposable_rehearsal"] is True
    assert result["production_environment_proven"] is False

    runner = application.test_cli_runner()
    cli = runner.invoke(
        args=["duty-coverage-operational-rehearsal", "--tenant-id", str(tenant_a)]
    )
    assert cli.exit_code == 0, cli.output
    assert '"ok": true' in cli.output
    retry = runner.invoke(
        args=[
            "duty-coverage-notifications-process",
            "--tenant-id",
            str(tenant_a),
            "--limit",
            "10",
        ]
    )
    assert retry.exit_code == 0, retry.output
    assert '"exhausted": 0' in retry.output


def test_phase9_operator_runbook_contains_recovery_kill_switch_and_handover_contract():
    runbook = (
        Path(presensi.__file__).resolve().parent
        / "docs"
        / "08-REFERENCE"
        / "shift"
        / "DUTY_COVERAGE_PHASE9_OPERATOR_RUNBOOK.md"
    ).read_text(encoding="utf-8")
    for required in (
        "duty-coverage-operational-rehearsal",
        "duty-coverage-notifications-process",
        "coverage_notification_delivery_repeated_failure",
        "STALE_APPLY_CLAIM_RECOVERED",
        "DUTY_COVERAGE_ENABLED=1",
        "independent_feature_duty_coverage",
        "Attendance, Timesheet, Overtime, or Payroll",
        "Phase 10",
    ):
        assert required in runbook
