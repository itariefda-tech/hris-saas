from __future__ import annotations

from datetime import datetime, timedelta

from services.work_time_exceptions import (
    ProjectionScope,
    WorkTimeExceptionProjection,
    WorkTimeSlaNotificationOutbox,
)
from tests.test_approval_routing_phase2_foundation import (
    MutableClock,
    _assignment,
    _instance,
    _policy,
    _service,
    routing_db,
)


def _overdue_without_backup(conn):
    clock = MutableClock(datetime(2026, 8, 17, 8, 0, 0))
    service = _service(conn, clock=clock)
    _assignment(service)
    _policy(service, sla_minutes=1)
    task = _instance(service, reference="leave:opaque-work-time-sla-0001")["task"]
    clock.value += timedelta(minutes=2)
    result = service.process_sla()
    conn.commit()
    return clock, service, task, result


def test_phase3_captures_source_events_deduplicates_and_never_auto_approves(routing_db):
    _, conn = routing_db
    clock, service, task, routing = _overdue_without_backup(conn)
    assert routing["auto_approved"] == 0
    assert service.repository.task(task["task_key"])["routing_status"] == "BLOCKED"

    outbox = WorkTimeSlaNotificationOutbox(conn, 1, now_provider=clock)
    first = outbox.capture_approval_events()
    repeated = outbox.capture_approval_events()
    assert first == {"checked": 3, "inserted": 3, "existing": 0}
    assert repeated == {"checked": 0, "inserted": 0, "existing": 0}
    conn.execute(
        "UPDATE approval_steps SET assigned_user_id = 1 WHERE instance_id = ?",
        (task["id"],),
    )
    conn.commit()
    assert outbox.capture_approval_events() == {
        "checked": 0,
        "inserted": 0,
        "existing": 0,
    }
    rows = conn.execute(
        "SELECT * FROM work_time_sla_notification_outbox ORDER BY id"
    ).fetchall()
    assert len(rows) == 3
    assert {row["recipient_user_id"] for row in rows} == {2}
    assert {row["tenant_id"] for row in rows} == {1}
    assert all("@" not in row["message"] for row in rows)
    assert conn.execute("SELECT COUNT(*) FROM domain_stub").fetchone()[0] == 0


def test_phase3_retry_backoff_lease_recovery_and_exhausted_observability(routing_db):
    _, conn = routing_db
    clock, _, _, _ = _overdue_without_backup(conn)
    outbox = WorkTimeSlaNotificationOutbox(conn, 1, now_provider=clock)
    outbox.capture_approval_events()

    failed = outbox.process_due(
        lambda *_args: (_ for _ in ()).throw(RuntimeError("in-app unavailable"))
    )
    assert failed == {
        "selected": 3,
        "delivered": 0,
        "failed": 3,
        "exhausted": 0,
        "stale_recovered": 0,
    }
    first_retry = conn.execute(
        "SELECT attempt_count, next_attempt_at, last_error_code FROM work_time_sla_notification_outbox LIMIT 1"
    ).fetchone()
    assert first_retry["attempt_count"] == 1
    assert first_retry["next_attempt_at"] == "2026-08-17 08:03:00"
    assert first_retry["last_error_code"] == "RuntimeError"

    conn.execute(
        """
        UPDATE work_time_sla_notification_outbox
        SET status = 'processing', attempt_count = 4, max_attempts = 5,
            next_attempt_at = '2026-08-17 07:00:00',
            updated_at = '2026-08-17 07:00:00'
        """
    )
    conn.commit()
    exhausted = outbox.process_due(
        lambda *_args: (_ for _ in ()).throw(ConnectionError("still unavailable"))
    )
    assert exhausted["stale_recovered"] == 3
    assert exhausted["exhausted"] == 3
    assert outbox.observability() == {
        "total": 3,
        "pending": 0,
        "retrying": 0,
        "exhausted": 3,
        "delivered": 0,
    }


def test_phase3_projection_exposes_source_sla_escalation_owner_and_delivery(routing_db):
    _, conn = routing_db
    clock, _, task, _ = _overdue_without_backup(conn)
    outbox = WorkTimeSlaNotificationOutbox(conn, 1, now_provider=clock)
    outbox.capture_approval_events()
    outbox.process_due(lambda *_args: None)

    result = WorkTimeExceptionProjection(
        conn,
        ProjectionScope(tenant_id=1, can_view_approvals=True),
    ).list_exceptions(period_start="2026-08-01", period_end="2026-08-31")
    item = next(
        row
        for row in result["items"]
        if row["owner_type"] == "approval_routing"
        and row["canonical_id"] == task["id"]
    )
    assert item["sla_state"] == "OVERDUE"
    assert item["due_at"]
    assert item["escalation_owner_type"] == "approval_takeover"
    assert item["notification_delivery_state"] == "DELIVERED"
    assert item["metadata"]["escalated"] is True
