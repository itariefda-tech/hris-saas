from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
import json
import sqlite3
from threading import Lock

import app as presensi
from services.work_time_exceptions import (
    ProjectionScope,
    WorkTimeReconciliationProjection,
    WorkTimeSlaNotificationOutbox,
    ensure_sla_notification_schema,
)
from tests.test_approval_routing_phase2_foundation import (
    MutableClock,
    _assignment,
    _instance,
    _policy,
    _service,
    routing_db,
)
from tests.test_duty_coverage_phase1_foundation import duty_coverage_app
from tests.test_overtime_coverage_compensation_phase4 import (
    _closed_cycle,
    _prepare_reconciliation,
)


def _overdue_events(conn):
    clock = MutableClock(datetime(2026, 8, 17, 8, 0, 0))
    service = _service(conn, clock=clock)
    _assignment(service)
    _policy(service, sla_minutes=1)
    task = _instance(service, reference="leave:opaque-phase5-concurrency-0001")["task"]
    clock.value += timedelta(minutes=2)
    result = service.process_sla()
    ensure_sla_notification_schema(conn)
    conn.commit()
    return clock, service, task, result


def test_phase5_concurrent_capture_and_delivery_are_exactly_once(routing_db):
    db_path, source = routing_db
    clock, service, task, routing = _overdue_events(source)
    assert routing["auto_approved"] == 0
    current = service.repository.task(task["task_key"])
    reminder_duplicate = service.repository.append_event(
        instance_id=task["id"],
        step_id=current["steps"][0]["id"],
        event_type="approval.sla.reminder_due",
        details={"sequence": 1},
        dedupe_key=f"reminder:{current['steps'][0]['id']}",
        created_at="2026-08-17 08:02:00",
    )
    source.commit()
    assert reminder_duplicate is None

    def capture():
        conn = sqlite3.connect(db_path, timeout=15)
        conn.execute("PRAGMA busy_timeout = 15000")
        try:
            return WorkTimeSlaNotificationOutbox(
                conn, 1, now_provider=clock
            ).capture_approval_events()
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        captures = list(pool.map(lambda _index: capture(), range(2)))
    assert sum(result["inserted"] for result in captures) == 3
    assert source.execute(
        "SELECT COUNT(*) FROM work_time_sla_notification_outbox WHERE tenant_id = 1"
    ).fetchone()[0] == 3

    delivered = []
    delivered_lock = Lock()

    def process():
        conn = sqlite3.connect(db_path, timeout=15)
        conn.execute("PRAGMA busy_timeout = 15000")
        try:
            outbox = WorkTimeSlaNotificationOutbox(conn, 1, now_provider=clock)
            def deliver(user_id, title, message, kind):
                with delivered_lock:
                    delivered.append((user_id, title, message, kind))
            return outbox.process_due(deliver)
        finally:
            conn.close()

    with ThreadPoolExecutor(max_workers=2) as pool:
        processed = list(pool.map(lambda _index: process(), range(2)))
    assert sum(result["delivered"] for result in processed) == 3
    assert len(delivered) == 3
    assert len({title for _, title, _, _ in delivered}) == 3
    assert source.execute(
        "SELECT COUNT(*) FROM work_time_sla_notification_outbox WHERE status = 'delivered'"
    ).fetchone()[0] == 3
    assert source.execute("SELECT COUNT(*) FROM domain_stub").fetchone()[0] == 0


def test_phase5_migration_backup_restore_recovers_pending_delivery(routing_db, tmp_path):
    _db_path, source = routing_db
    clock, _service_value, _task, _routing = _overdue_events(source)
    outbox = WorkTimeSlaNotificationOutbox(source, 1, now_provider=clock)
    assert outbox.capture_approval_events()["inserted"] == 3
    ensure_sla_notification_schema(source)
    ensure_sla_notification_schema(source)
    source.commit()

    backup_path = tmp_path / "work-time-phase5-backup.db"
    restored_path = tmp_path / "work-time-phase5-restored.db"
    backup = sqlite3.connect(backup_path)
    source.backup(backup)
    backup.close()
    backup = sqlite3.connect(backup_path)
    restored = sqlite3.connect(restored_path)
    backup.backup(restored)
    backup.close()
    restored.close()

    restored = sqlite3.connect(restored_path)
    restored.row_factory = sqlite3.Row
    restored.execute("PRAGMA foreign_keys = ON")
    ensure_sla_notification_schema(restored)
    assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
    assert restored.execute(
        "SELECT COUNT(*) FROM work_time_sla_notification_outbox WHERE status = 'pending'"
    ).fetchone()[0] == 3
    delivered = []
    recovery = WorkTimeSlaNotificationOutbox(
        restored, 1, now_provider=clock
    ).process_due(lambda user_id, title, message, kind: delivered.append(title))
    assert recovery["delivered"] == 3
    assert len(delivered) == 3
    assert restored.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert restored.execute("PRAGMA foreign_key_check").fetchall() == []
    restored.close()


def test_phase5_controlled_synthetic_operator_pilot_explains_payroll_state(
    duty_coverage_app, monkeypatch
):
    actor, origin, replacement, origin_sheet, replacement_sheet, draft = (
        _prepare_reconciliation(duty_coverage_app, scheme="FULL_MONTHLY_DEDUCTION")
    )
    monkeypatch.setattr(presensi, "_resolve_pay_cycle", _closed_cycle)
    origin_payroll_id = presensi._create_payroll_record(
        origin["employee_email"], "2026-08", 5_000_000,
        require_canonical=True, actor=actor,
    )
    replacement_payroll_id = presensi._create_payroll_record(
        replacement["employee_email"], "2026-08", 5_000_000,
        require_canonical=True, actor=actor,
    )
    _, db_path, contexts, tenant_id, _ = duty_coverage_app
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    projection = WorkTimeReconciliationProjection(
        conn,
        ProjectionScope(
            tenant_id=tenant_id,
            can_view_attendance=True,
            can_view_payroll=True,
        ),
    )
    result = projection.list_chains(
        period_start="2026-08-01", period_end="2026-08-21"
    )
    by_sheet = {row["timesheet"]["id"]: row for row in result["items"]}
    origin_chain = by_sheet[origin_sheet["id"]]
    replacement_chain = by_sheet[replacement_sheet["id"]]
    checklist = {
        "origin_explained": (
            origin_chain["timesheet"]["summary"]["present_days"],
            origin_chain["timesheet"]["summary"]["scheduled_work_days"],
        ) == (19, 20),
        "replacement_explained": (
            replacement_chain["timesheet"]["summary"]["present_days"],
            replacement_chain["timesheet"]["summary"]["scheduled_work_days"],
        ) == (21, 21),
        "coverage_owner_explained": (
            replacement_chain["duty_coverage_reconciliation"]["compensation_owner"]
            == "overtime"
        ),
        "no_salary_transfer": (
            replacement_chain["duty_coverage_reconciliation"]["salary_transfer"]
            is False
        ),
        "single_coverage_amount": (
            replacement_chain["overtime"]["approved_request_count"] == 1
            and replacement_chain["overtime"]["approved_amount"] == 800_000
            and replacement_chain["duty_coverage_reconciliation"]["overtime_request_id"]
            == draft["id"]
        ),
        "payroll_drafts_traceable": (
            origin_chain["payroll"]["id"] == origin_payroll_id
            and replacement_chain["payroll"]["id"] == replacement_payroll_id
            and origin_chain["authority_state"] == "PAYROLL_DRAFT"
            and replacement_chain["authority_state"] == "PAYROLL_DRAFT"
        ),
        "source_versions_visible": bool(
            replacement_chain["attendance"]["source_ids"]
            and replacement_chain["timesheet"]["version"]
            and replacement_chain["overtime"]["period_lock_version"]
        ),
    }
    assert all(checklist.values()), json.dumps(checklist, sort_keys=True)
    conn.close()


def test_phase5_tenant_scoped_sla_cli_processes_owner_and_delivery(
    routing_db, monkeypatch
):
    db_path, conn = routing_db
    clock = MutableClock(datetime(2026, 8, 17, 8, 0, 0))
    service = _service(conn, clock=clock)
    _assignment(service)
    _policy(service, sla_minutes=1)
    _instance(service, reference="leave:opaque-phase5-cli-0001")
    conn.commit()
    monkeypatch.setattr(presensi, "DB_PATH", str(db_path))
    monkeypatch.setattr(presensi, "_init_db", lambda: None)
    application = presensi.create_app()
    application.config.update(TESTING=True, APPROVAL_ROUTING_ENABLED=True)
    result = application.test_cli_runner().invoke(
        args=["work-time-sla-process", "--tenant-id", "1", "--limit", "20"]
    )
    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["routing"]["auto_approved"] == 0
    assert payload["captured"]["inserted"] == 3
    assert payload["delivery"]["delivered"] == 3
    assert payload["observability"]["exhausted"] == 0
    assert payload["auto_approved"] == 0
    assert conn.execute(
        "SELECT COUNT(*) FROM work_time_sla_notification_outbox WHERE status = 'delivered'"
    ).fetchone()[0] == 3
