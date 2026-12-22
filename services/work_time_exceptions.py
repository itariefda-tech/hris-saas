from __future__ import annotations

import base64
import hashlib
import json
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable
from services.work_time_scope import contained_timesheet_sql


CONTRACT_VERSION = "work_time_exception.v1"
OWNER_RANKS = {
    "duty_coverage": 10,
    "attendance": 20,
    "timesheet": 30,
    "overtime_authorization": 35,
    "overtime_evidence": 40,
    "overtime_request": 50,
    "overtime_period": 60,
    "payroll": 70,
    "approval_routing": 80,
}
ALLOWED_SEVERITIES = frozenset({"BLOCKER", "ACTION_REQUIRED", "WARNING"})
ALLOWED_OWNERS = frozenset(OWNER_RANKS)
_SLA_OUTBOX_MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "20260831_work_time_exception_phase3_sla_outbox.sql"
)
_APPROVAL_SLA_EVENTS = frozenset(
    {
        "approval.sla.reminder_due",
        "approval.assignment.reassigned",
        "approval.instance.blocked",
        "approval.sla.escalated",
    }
)


class WorkTimeProjectionError(ValueError):
    pass


def ensure_sla_notification_schema(conn: sqlite3.Connection) -> None:
    """Install only the durable delivery state; canonical SLA remains source-owned."""
    conn.executescript(_SLA_OUTBOX_MIGRATION.read_text(encoding="utf-8"))


class WorkTimeSlaNotificationOutbox:
    """Capture Approval Routing SLA events and deliver tenant-scoped in-app notices."""

    RETRY_MINUTES = (1, 5, 15, 60, 240)

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        now_provider: Callable[[], datetime] | None = None,
    ):
        if int(tenant_id or 0) < 1:
            raise WorkTimeProjectionError("work_time_tenant_required")
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self._now_provider = now_provider or datetime.now
        ensure_sla_notification_schema(conn)

    def capture_approval_events(self, *, limit: int = 500) -> dict:
        """Create delivery intents from immutable owner events without routing mutation."""
        bounded_limit = min(max(int(limit or 500), 1), 1000)
        event_placeholders = ",".join("?" for _ in _APPROVAL_SLA_EVENTS)
        rows = self.conn.execute(
            f"""
            SELECT e.id AS event_id, e.event_type, e.instance_id, e.step_id,
                   e.created_at, i.approval_type, i.routing_status,
                   i.domain_revision, i.revision, s.assigned_user_id
            FROM approval_events e
            JOIN approval_instances i
              ON i.id = e.instance_id AND i.tenant_id = e.tenant_id
            LEFT JOIN approval_steps s
              ON s.id = e.step_id AND s.tenant_id = e.tenant_id
            LEFT JOIN work_time_sla_notification_outbox o
              ON o.tenant_id = e.tenant_id
             AND o.source_owner = 'approval_routing'
             AND o.source_event_id = e.id
            JOIN users u
              ON u.id = s.assigned_user_id AND u.tenant_id = e.tenant_id
             AND u.is_active = 1
            WHERE e.tenant_id = ? AND e.event_type IN ({event_placeholders})
              AND o.id IS NULL
            ORDER BY e.id LIMIT ?
            """,
            (self.tenant_id, *sorted(_APPROVAL_SLA_EVENTS), bounded_limit),
        ).fetchall()
        now = self._timestamp(self._now_provider())
        inserted = 0
        existing = 0
        for row in rows:
            title, message, kind = self._payload(row)
            cursor = self.conn.execute(
                """
                INSERT OR IGNORE INTO work_time_sla_notification_outbox(
                    tenant_id, source_owner, source_event_id, source_event_type,
                    canonical_type, canonical_id, source_revision,
                    recipient_user_id, title, message, notification_type,
                    status, attempt_count, max_attempts, next_attempt_at,
                    created_at, updated_at
                ) VALUES (?, 'approval_routing', ?, ?, 'approval_instance', ?, ?,
                          ?, ?, ?, ?, 'pending', 0, 5, ?, ?, ?)
                """,
                (
                    self.tenant_id,
                    int(row["event_id"]),
                    str(row["event_type"]),
                    int(row["instance_id"]),
                    f"{row['domain_revision']}:{row['revision']}",
                    int(row["assigned_user_id"]),
                    title,
                    message,
                    kind,
                    now,
                    now,
                    now,
                ),
            )
            if cursor.rowcount == 1:
                inserted += 1
            else:
                existing += 1
        self.conn.commit()
        return {"checked": len(rows), "inserted": inserted, "existing": existing}

    def process_due(
        self,
        deliver: Callable[[int, str, str, str], None],
        *,
        limit: int = 100,
    ) -> dict:
        """Deliver due intents with a recoverable lease and bounded backoff."""
        now_dt = self._now_provider()
        now = self._timestamp(now_dt)
        stale_before = self._timestamp(now_dt - timedelta(minutes=15))
        recovered = self.conn.execute(
            """
            UPDATE work_time_sla_notification_outbox
            SET status = 'failed', next_attempt_at = ?,
                last_error_code = 'worker_lease_expired', updated_at = ?
            WHERE tenant_id = ? AND status = 'processing' AND updated_at <= ?
              AND attempt_count < max_attempts
            """,
            (now, now, self.tenant_id, stale_before),
        ).rowcount
        self.conn.commit()
        rows = self.conn.execute(
            """
            SELECT * FROM work_time_sla_notification_outbox
            WHERE tenant_id = ? AND status IN ('pending', 'failed')
              AND next_attempt_at <= ? AND attempt_count < max_attempts
            ORDER BY id LIMIT ?
            """,
            (self.tenant_id, now, min(max(int(limit or 100), 1), 500)),
        ).fetchall()
        delivered = failed = exhausted = 0
        for raw in rows:
            row = dict(raw)
            claimed = self.conn.execute(
                """
                UPDATE work_time_sla_notification_outbox
                SET status = 'processing', attempt_count = attempt_count + 1,
                    updated_at = ?
                WHERE id = ? AND tenant_id = ?
                  AND status IN ('pending', 'failed')
                  AND attempt_count = ? AND next_attempt_at <= ?
                """,
                (now, row["id"], self.tenant_id, row["attempt_count"], now),
            )
            self.conn.commit()
            if claimed.rowcount != 1:
                continue
            attempt = int(row["attempt_count"]) + 1
            try:
                deliver(
                    int(row["recipient_user_id"]),
                    str(row["title"]),
                    str(row["message"]),
                    str(row["notification_type"]),
                )
            except Exception as exc:
                failed += 1
                is_exhausted = attempt >= int(row["max_attempts"])
                exhausted += int(is_exhausted)
                delay = self.RETRY_MINUTES[min(attempt - 1, len(self.RETRY_MINUTES) - 1)]
                next_attempt = self._timestamp(now_dt + timedelta(minutes=delay))
                self.conn.execute(
                    """
                    UPDATE work_time_sla_notification_outbox
                    SET status = 'failed', next_attempt_at = ?,
                        last_error_code = ?, updated_at = ?
                    WHERE id = ? AND tenant_id = ? AND status = 'processing'
                    """,
                    (next_attempt, type(exc).__name__[:80], now, row["id"], self.tenant_id),
                )
            else:
                delivered += 1
                self.conn.execute(
                    """
                    UPDATE work_time_sla_notification_outbox
                    SET status = 'delivered', delivered_at = ?,
                        last_error_code = NULL, updated_at = ?
                    WHERE id = ? AND tenant_id = ? AND status = 'processing'
                    """,
                    (now, now, row["id"], self.tenant_id),
                )
            self.conn.commit()
        return {
            "selected": len(rows),
            "delivered": delivered,
            "failed": failed,
            "exhausted": exhausted,
            "stale_recovered": recovered,
        }

    def observability(self) -> dict:
        row = self.conn.execute(
            """
            SELECT COUNT(*) AS total,
                   SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending,
                   SUM(CASE WHEN status = 'failed' AND attempt_count < max_attempts THEN 1 ELSE 0 END) AS retrying,
                   SUM(CASE WHEN status = 'failed' AND attempt_count >= max_attempts THEN 1 ELSE 0 END) AS exhausted,
                   SUM(CASE WHEN status = 'delivered' THEN 1 ELSE 0 END) AS delivered
            FROM work_time_sla_notification_outbox WHERE tenant_id = ?
            """,
            (self.tenant_id,),
        ).fetchone()
        return {key: int(row[key] or 0) for key in ("total", "pending", "retrying", "exhausted", "delivered")}

    @staticmethod
    def _timestamp(value: datetime) -> str:
        return value.replace(microsecond=0).isoformat(sep=" ")

    @staticmethod
    def _payload(row: sqlite3.Row) -> tuple[str, str, str]:
        approval_type = str(row["approval_type"] or "workflow")
        event_type = str(row["event_type"])
        if event_type == "approval.sla.reminder_due":
            return ("Approval mendekati/melewati SLA", f"Approval {approval_type} membutuhkan tindak lanjut.", "warning")
        if event_type == "approval.assignment.reassigned":
            return ("Assignment approval dialihkan", f"Approval {approval_type} dialihkan secara tercatat kepada Anda.", "warning")
        if event_type == "approval.instance.blocked":
            return ("Approval terblokir", f"Approval {approval_type} membutuhkan takeover terotorisasi.", "danger")
        return ("SLA approval dieskalasi", f"Approval {approval_type} telah melewati SLA dan dieskalasi.", "danger")


@dataclass(frozen=True)
class ProjectionScope:
    tenant_id: int
    client_id: int | None = None
    site_id: int | None = None
    can_view_attendance: bool = False
    can_view_payroll: bool = False
    can_view_coverage: bool = False
    can_view_approvals: bool = False
    strict_project: bool = False


class WorkTimeReconciliationProjection:
    """Bounded read model for the canonical Attendance-to-Payroll authority chain."""

    DEFAULT_LIMIT = 50
    MAX_LIMIT = 200
    ALLOWED_STATES = frozenset(
        {
            "BLOCKED",
            "READY_FOR_PAYROLL",
            "PAYROLL_DRAFT",
            "PAYROLL_APPROVED_IMMUTABLE",
            "PAYROLL_APPROVED_STALE_IMMUTABLE",
        }
    )

    def __init__(self, conn: sqlite3.Connection, scope: ProjectionScope):
        if not scope.can_view_attendance or not scope.can_view_payroll:
            raise PermissionError("work_time_reconciliation_permission_denied")
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.scope = scope
        self._scope_helper = WorkTimeExceptionProjection(conn, scope)

    def list_chains(
        self,
        *,
        period_start: str,
        period_end: str,
        client_id: int | None = None,
        site_id: int | None = None,
        authority_state: str | None = None,
        limit: int = DEFAULT_LIMIT,
        cursor: str | None = None,
    ) -> dict:
        start, end = self._scope_helper._period(period_start, period_end)
        client, site = self._scope_helper._resolved_scope(client_id, site_id)
        state_filter = str(authority_state or "").strip().upper() or None
        if state_filter and state_filter not in self.ALLOWED_STATES:
            raise WorkTimeProjectionError("invalid_work_time_authority_state")
        try:
            bounded_limit = min(max(int(limit or self.DEFAULT_LIMIT), 1), self.MAX_LIMIT)
            after_id = self._decode_cursor(cursor)
        except (TypeError, ValueError) as exc:
            raise WorkTimeProjectionError("invalid_work_time_reconciliation_cursor") from exc
        required = {
            "timesheets",
            "timesheet_entries",
            "overtime_period_locks",
            "overtime_requests",
            "overtime_calculations",
            "payroll",
        }
        if not all(self._scope_helper._table(name) for name in required):
            return self._result([], start, end, client, site, state_filter, bounded_limit, None)

        clauses = [
            "t.tenant_id = ?",
            "t.is_active = 1",
            "t.id > ?",
            "t.period_end >= ?",
            "t.period_start <= ?",
        ]
        params: list[object] = [self.scope.tenant_id, after_id, start, end]
        if client is not None:
            clauses.append("t.client_id = ?")
            params.append(client)
        if site is not None:
            clauses.append("t.site_id = ?")
            params.append(site)
        if self.scope.strict_project:
            clauses.append(contained_timesheet_sql("t"))
        payroll_scope = "AND pi.site_id=t.site_id" if self.scope.strict_project else ""
        foreign_payroll = """EXISTS (SELECT 1 FROM payroll scope_payroll
            WHERE scope_payroll.employee_id=t.employee_id
              AND scope_payroll.period_start=t.period_start AND scope_payroll.period_end=t.period_end
              AND COALESCE(scope_payroll.site_id,0)<>COALESCE(t.site_id,0))""" if self.scope.strict_project else "0"
        has_emp = self._scope_helper._table("employees")
        has_site = self._scope_helper._table("sites")
        has_oa = self._scope_helper._table("overtime_authorizations")
        emp_select = "emp.name AS employee_name, emp.nik AS employee_nik" if has_emp else "NULL AS employee_name, NULL AS employee_nik"
        emp_join = "LEFT JOIN employees emp ON emp.id = t.employee_id AND emp.tenant_id = t.tenant_id" if has_emp else ""
        site_select = "site_ref.name AS site_name" if has_site else "NULL AS site_name"
        site_join = "LEFT JOIN sites site_ref ON site_ref.id = t.site_id AND site_ref.tenant_id = t.tenant_id" if has_site else ""
        oa_select = (
            """(SELECT COUNT(*) FROM overtime_authorizations oa
                WHERE oa.tenant_id = t.tenant_id AND oa.employee_id = t.employee_id
                  AND oa.work_date BETWEEN t.period_start AND t.period_end
                  AND lower(oa.status) = 'submitted') AS oa_submitted_count,
               (SELECT COUNT(*) FROM overtime_authorizations oa
                WHERE oa.tenant_id = t.tenant_id AND oa.employee_id = t.employee_id
                  AND oa.work_date BETWEEN t.period_start AND t.period_end
                  AND oa.lifecycle_stage IN ('claim_conflict', 'policy_blocked')) AS oa_conflict_count,
               (SELECT COUNT(*) FROM overtime_authorizations oa
                WHERE oa.tenant_id = t.tenant_id AND oa.employee_id = t.employee_id
                  AND oa.work_date BETWEEN t.period_start AND t.period_end
                  AND lower(oa.status) = 'approved' AND oa.claim_request_id IS NULL
                  AND oa.lifecycle_stage IN ('checkout_recorded', 'over_cap', 'awaiting_checkout')) AS oa_unmaterialized_count"""
            if has_oa
            else "0 AS oa_submitted_count, 0 AS oa_conflict_count, 0 AS oa_unmaterialized_count"
        )
        params.append(bounded_limit + 1)
        rows = self.conn.execute(
            f"""
            SELECT t.id, t.tenant_id, t.employee_id, t.client_id, t.site_id,
                   t.period_start, t.period_end, t.status AS timesheet_status,
                   t.timesheet_version, t.approval_revision, t.locked_at AS timesheet_locked_at,
                   t.attendance_calculation_version, t.summary_json,
                   t.source_calculation_ids_json,
                   {emp_select}, {site_select}, {oa_select},
                   {foreign_payroll} AS foreign_payroll_exists,
                   l.id AS overtime_lock_id, l.lock_version AS overtime_lock_version,
                   l.status AS overtime_lock_status, l.locked_at AS overtime_locked_at,
                   p.id AS payroll_id, p.status AS payroll_status,
                   p.official_calculation_source, p.payroll_authority_json,
                   p.updated_at AS payroll_updated_at,
                   (SELECT COUNT(*) FROM timesheet_entries te WHERE te.timesheet_id = t.id) AS attendance_count,
                   (SELECT COUNT(*) FROM overtime_requests r WHERE r.timesheet_id = t.id) AS overtime_request_count,
                   (SELECT COUNT(*) FROM overtime_requests r WHERE r.timesheet_id = t.id AND lower(r.status) = 'approved') AS approved_overtime_count,
                   (SELECT COALESCE(SUM(c.estimated_amount), 0)
                      FROM overtime_requests r
                      JOIN overtime_calculations c ON c.overtime_request_id = r.id
                       AND c.is_active = 1 AND c.lifecycle_status = 'approved'
                     WHERE r.timesheet_id = t.id AND lower(r.status) = 'approved') AS approved_overtime_amount
            FROM timesheets t
            {emp_join}
            {site_join}
            LEFT JOIN overtime_period_locks l
              ON l.id = (
                SELECT li.id FROM overtime_period_locks li
                WHERE li.timesheet_id = t.id AND li.is_active = 1
                ORDER BY li.lock_version DESC, li.id DESC LIMIT 1
              )
            LEFT JOIN payroll p
              ON p.id = (
                SELECT pi.id FROM payroll pi
                WHERE pi.employee_id = t.employee_id
                  AND pi.period_start = t.period_start AND pi.period_end = t.period_end
                  {payroll_scope}
                ORDER BY pi.id DESC LIMIT 1
              )
            WHERE {' AND '.join(clauses)}
            ORDER BY t.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        has_more = len(rows) > bounded_limit
        consumed_rows = rows[:bounded_limit]
        chains = [self._chain(dict(row)) for row in consumed_rows]
        self._attach_coverage(chains)
        self._attach_history(chains)
        if state_filter:
            chains = [row for row in chains if row["authority_state"] == state_filter]
        page = chains
        next_cursor = (
            self._encode_cursor(int(consumed_rows[-1]["id"]))
            if has_more and consumed_rows else None
        )
        return self._result(page, start, end, client, site, state_filter, bounded_limit, next_cursor)

    def export_rows(self, **filters) -> list[dict]:
        filters["limit"] = min(int(filters.get("limit") or self.MAX_LIMIT), self.MAX_LIMIT)
        result = self.list_chains(**filters)
        rows = []
        for chain in result["items"]:
            coverage = chain.get("duty_coverage_reconciliation") or {}
            rows.append(
                {
                    "contract_version": chain["contract_version"],
                    "authority_state": chain["authority_state"],
                    "employee_id": chain["employee_id"],
                    "client_id": chain["client_id"],
                    "site_id": chain["site_id"],
                    "period_start": chain["period_start"],
                    "period_end": chain["period_end"],
                    "attendance_source_ids": ";".join(map(str, chain["attendance"]["source_ids"])),
                    "attendance_contract_version": chain["attendance"]["contract_version"],
                    "timesheet_id": chain["timesheet"]["id"],
                    "timesheet_version": chain["timesheet"]["version"],
                    "timesheet_status": chain["timesheet"]["status"],
                    "overtime_lock_id": chain["overtime"]["period_lock_id"],
                    "overtime_lock_version": chain["overtime"]["period_lock_version"],
                    "approved_overtime_count": chain["overtime"]["approved_request_count"],
                    "approved_overtime_amount": chain["overtime"]["approved_amount"],
                    "payroll_id": chain["payroll"]["id"],
                    "payroll_status": chain["payroll"]["status"],
                    "payroll_source": chain["payroll"]["official_source"],
                    "payroll_immutable": int(bool(chain["payroll"]["immutable"])),
                    "coverage_case_id": coverage.get("case_id"),
                    "origin_employee_id": coverage.get("origin_employee_id"),
                    "origin_present_days": coverage.get("origin_present_days"),
                    "origin_scheduled_days": coverage.get("origin_scheduled_days"),
                    "replacement_employee_id": coverage.get("replacement_employee_id"),
                    "replacement_present_days": coverage.get("replacement_present_days"),
                    "replacement_scheduled_days": coverage.get("replacement_scheduled_days"),
                    "coverage_amount": coverage.get("approved_overtime_amount"),
                    "salary_transfer": "false",
                }
            )
        return rows

    def _chain(self, row: dict) -> dict:
        summary = self._json_dict(row.get("summary_json"))
        source_ids = self._json_list(row.get("source_calculation_ids_json"))
        timesheet_ready = (
            str(row.get("timesheet_status") or "").lower() == "approved"
            and bool(row.get("timesheet_locked_at"))
        )
        overtime_ready = (
            str(row.get("overtime_lock_status") or "").lower() == "locked"
            and bool(row.get("overtime_locked_at"))
        )
        payroll_status = str(row.get("payroll_status") or "").lower() or None
        payroll_source = str(row.get("official_calculation_source") or "") or None
        authority = self._json_dict(row.get("payroll_authority_json"))
        authority_matches = bool(
            authority
            and int(authority.get("timesheet_id") or 0) == int(row["id"])
            and int(authority.get("timesheet_version") or 0) == int(row["timesheet_version"])
            and int(authority.get("overtime_period_lock_id") or 0) == int(row.get("overtime_lock_id") or 0)
            and int(authority.get("overtime_period_lock_version") or 0) == int(row.get("overtime_lock_version") or 0)
        )
        canonical_payroll = payroll_source == "approved_timesheet_and_overtime"
        if row.get("foreign_payroll_exists"):
            state = "BLOCKED"
        elif not timesheet_ready or not overtime_ready:
            state = "PAYROLL_APPROVED_STALE_IMMUTABLE" if payroll_status == "approved" else "BLOCKED"
        elif payroll_status == "approved":
            state = "PAYROLL_APPROVED_IMMUTABLE" if canonical_payroll and authority_matches else "PAYROLL_APPROVED_STALE_IMMUTABLE"
        elif row.get("payroll_id"):
            state = "PAYROLL_DRAFT" if canonical_payroll and authority_matches else "BLOCKED"
        else:
            state = "READY_FOR_PAYROLL"
        return {
            "contract_version": "work_time_reconciliation.v1",
            "chain_key": "wtrc_" + hashlib.sha256(
                f"{self.scope.tenant_id}|timesheet|{row['id']}".encode("utf-8")
            ).hexdigest()[:32],
            "authority_state": state,
            "project_scope_blocker": "PAYROLL_OUTSIDE_PROJECT_SCOPE" if row.get("foreign_payroll_exists") else None,
            "employee_id": int(row["employee_id"]),
            "employee_name": row.get("employee_name") or None,
            "employee_nik": row.get("employee_nik") or None,
            "client_id": row.get("client_id"),
            "site_id": row.get("site_id"),
            "site_name": row.get("site_name") or None,
            "period_start": row["period_start"],
            "period_end": row["period_end"],
            "attendance": {
                "source_ids": [int(value) for value in source_ids if str(value).isdigit()],
                "source_count": int(row.get("attendance_count") or 0),
                "contract_version": str(row.get("attendance_calculation_version") or "attendance_calculations"),
                "state": "LOCKED_IN_TIMESHEET" if timesheet_ready else "NOT_FINAL",
            },
            "timesheet": {
                "id": int(row["id"]),
                "version": int(row["timesheet_version"]),
                "approval_revision": int(row["approval_revision"]),
                "status": row["timesheet_status"],
                "locked_at": row.get("timesheet_locked_at"),
                "summary": {
                    "scheduled_work_days": int(summary.get("scheduled_work_days") or 0),
                    "present_days": int(summary.get("present_days") or 0),
                    "absent_days": int(summary.get("absent_days") or 0),
                    "net_work_minutes": int(summary.get("net_work_minutes") or 0),
                },
            },
            "overtime": {
                "period_lock_id": row.get("overtime_lock_id"),
                "period_lock_version": row.get("overtime_lock_version"),
                "period_status": row.get("overtime_lock_status"),
                "locked_at": row.get("overtime_locked_at"),
                "request_count": int(row.get("overtime_request_count") or 0),
                "approved_request_count": int(row.get("approved_overtime_count") or 0),
                "approved_amount": float(row.get("approved_overtime_amount") or 0),
                "authorization_submitted_count": int(row.get("oa_submitted_count") or 0),
                "authorization_conflict_count": int(row.get("oa_conflict_count") or 0),
                "authorization_unmaterialized_count": int(row.get("oa_unmaterialized_count") or 0),
            },
            "payroll": {
                "id": row.get("payroll_id"),
                "status": payroll_status,
                "official_source": payroll_source,
                "authority_snapshot_matches": authority_matches,
                "immutable": payroll_status == "approved",
                "next_action": "CORRECTION_CYCLE" if payroll_status == "approved" and state.endswith("STALE_IMMUTABLE") else "NONE",
            },
            "duty_coverage_reconciliation": None,
            "canonical_history": [],
        }

    def _attach_coverage(self, chains: list[dict]) -> None:
        ids = [int(row["timesheet"]["id"]) for row in chains]
        if not ids or not self._scope_helper._table("overtime_coverage_extra_duty_evidence"):
            return
        placeholders = ",".join("?" for _ in ids)
        origin_scope = ("AND ot.site_id=c.site_id AND " + contained_timesheet_sql("ot")) if self.scope.strict_project else ""
        coverage_scope = "AND c.site_id=r.site_id AND e.tenant_id=r.tenant_id" if self.scope.strict_project else ""
        rows = self.conn.execute(
            f"""
            SELECT r.timesheet_id, r.id AS overtime_request_id, r.status AS overtime_status,
                   e.id AS evidence_id, e.policy_version, e.work_date,
                   c.id AS case_id, c.absent_employee_id AS origin_employee_id,
                   c.replacement_employee_id, c.revision AS coverage_revision,
                   oc.calculation_version, oc.estimated_amount,
                   ot.id AS origin_timesheet_id, ot.timesheet_version AS origin_timesheet_version,
                   ot.summary_json AS origin_summary_json
            FROM overtime_requests r
            JOIN overtime_coverage_extra_duty_evidence e ON e.id = r.coverage_evidence_id
            JOIN duty_coverage_cases c ON c.id = e.coverage_case_id AND c.tenant_id = e.tenant_id
            LEFT JOIN overtime_calculations oc
              ON oc.overtime_request_id = r.id AND oc.is_active = 1
            LEFT JOIN timesheets ot
              ON ot.tenant_id = r.tenant_id AND ot.employee_id = c.absent_employee_id
             AND ot.is_active = 1 AND ot.period_start <= e.work_date AND ot.period_end >= e.work_date
             {origin_scope}
            WHERE r.tenant_id = ? AND r.timesheet_id IN ({placeholders})
              {coverage_scope}
            ORDER BY r.id
            """,
            (self.scope.tenant_id, *ids),
        ).fetchall()
        by_timesheet = {int(row["timesheet"]["id"]): row for row in chains}
        for raw in rows:
            item = dict(raw)
            target = by_timesheet.get(int(item["timesheet_id"]))
            if not target:
                continue
            origin_summary = self._json_dict(item.get("origin_summary_json"))
            replacement_summary = target["timesheet"]["summary"]
            target["duty_coverage_reconciliation"] = {
                "case_id": int(item["case_id"]),
                "case_revision": int(item["coverage_revision"]),
                "evidence_id": int(item["evidence_id"]),
                "policy_version": item["policy_version"],
                "work_date": item["work_date"],
                "origin_employee_id": int(item["origin_employee_id"]),
                "origin_timesheet_id": item.get("origin_timesheet_id"),
                "origin_timesheet_version": item.get("origin_timesheet_version"),
                "origin_present_days": int(origin_summary.get("present_days") or 0),
                "origin_scheduled_days": int(origin_summary.get("scheduled_work_days") or 0),
                "origin_absent_days": int(origin_summary.get("absent_days") or 0),
                "replacement_employee_id": int(item["replacement_employee_id"]),
                "replacement_present_days": replacement_summary["present_days"],
                "replacement_scheduled_days": replacement_summary["scheduled_work_days"],
                "overtime_request_id": int(item["overtime_request_id"]),
                "overtime_status": item["overtime_status"],
                "calculation_version": item.get("calculation_version"),
                "approved_overtime_amount": float(item.get("estimated_amount") or 0),
                "salary_transfer": False,
                "compensation_owner": "overtime",
            }

    def _attach_history(self, chains: list[dict]) -> None:
        ids = [int(row["timesheet"]["id"]) for row in chains]
        if not ids:
            return
        placeholders = ",".join("?" for _ in ids)
        parts = []
        params: list[object] = []
        if self._scope_helper._table("timesheet_histories"):
            parts.append(
                f"""SELECT timesheet_id, 'timesheet' AS owner_type, action,
                           from_status, to_status, created_at
                    FROM timesheet_histories WHERE timesheet_id IN ({placeholders})"""
            )
            params.extend(ids)
        if self._scope_helper._table("overtime_histories"):
            parts.append(
                f"""SELECT timesheet_id, 'overtime' AS owner_type, action,
                           from_status, to_status, created_at
                    FROM overtime_histories WHERE timesheet_id IN ({placeholders})"""
            )
            params.extend(ids)
        if not parts:
            return
        rows = self.conn.execute(
            " UNION ALL ".join(parts) + " ORDER BY created_at DESC LIMIT 1000",
            tuple(params),
        ).fetchall()
        by_timesheet = {int(row["timesheet"]["id"]): row for row in chains}
        for raw in rows:
            target = by_timesheet.get(int(raw["timesheet_id"]))
            if not target or len(target["canonical_history"]) >= 20:
                continue
            target["canonical_history"].append(
                {
                    "owner_type": raw["owner_type"],
                    "action": raw["action"],
                    "from_status": raw["from_status"],
                    "to_status": raw["to_status"],
                    "created_at": raw["created_at"],
                }
            )

    @staticmethod
    def _json_dict(value) -> dict:
        try:
            payload = json.loads(value or "{}")
        except (TypeError, json.JSONDecodeError):
            return {}
        return payload if isinstance(payload, dict) else {}

    @staticmethod
    def _json_list(value) -> list:
        try:
            payload = json.loads(value or "[]")
        except (TypeError, json.JSONDecodeError):
            return []
        return payload if isinstance(payload, list) else []

    @staticmethod
    def _encode_cursor(value: int) -> str:
        return base64.urlsafe_b64encode(str(value).encode("ascii")).decode("ascii").rstrip("=")

    @staticmethod
    def _decode_cursor(value: str | None) -> int:
        if not value:
            return 0
        padded = str(value) + "=" * (-len(str(value)) % 4)
        parsed = int(base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii"))
        if parsed < 1:
            raise ValueError("invalid cursor")
        return parsed

    @staticmethod
    def _result(items, start, end, client, site, state, limit, cursor) -> dict:
        return {
            "contract_version": "work_time_reconciliation.v1",
            "items": items,
            "total_returned": len(items),
            "next_cursor": cursor,
            "filters": {
                "period_start": start,
                "period_end": end,
                "client_id": client,
                "site_id": site,
                "authority_state": state,
                "limit": limit,
            },
        }


class WorkTimeExceptionProjection:
    """Bounded, read-only projection over canonical Work Time owners."""

    DEFAULT_LIMIT = 50
    MAX_LIMIT = 200

    def __init__(self, conn: sqlite3.Connection, scope: ProjectionScope):
        if int(scope.tenant_id or 0) < 1:
            raise WorkTimeProjectionError("work_time_tenant_required")
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.scope = scope
        self._tables = {
            str(row["name"])
            for row in self.conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }

    def list_exceptions(
        self,
        *,
        period_start: str,
        period_end: str,
        client_id: int | None = None,
        site_id: int | None = None,
        owner_type: str | None = None,
        severity: str | None = None,
        limit: int = DEFAULT_LIMIT,
        cursor: str | None = None,
    ) -> dict:
        start_key, end_key = self._period(period_start, period_end)
        resolved_client, resolved_site = self._resolved_scope(client_id, site_id)
        owner_key = str(owner_type or "").strip().lower() or None
        if owner_key and owner_key not in ALLOWED_OWNERS:
            raise WorkTimeProjectionError("invalid_work_time_exception_owner")
        severity_key = str(severity or "").strip().upper() or None
        if severity_key and severity_key not in ALLOWED_SEVERITIES:
            raise WorkTimeProjectionError("invalid_work_time_exception_severity")
        try:
            bounded_limit = max(1, min(int(limit or self.DEFAULT_LIMIT), self.MAX_LIMIT))
        except (TypeError, ValueError) as exc:
            raise WorkTimeProjectionError("invalid_work_time_exception_limit") from exc
        cursor_rank, cursor_id = self._decode_cursor(cursor)

        source_specs: list[tuple[str, Callable[..., list[dict]]]] = [
            ("duty_coverage", self._duty_coverage),
            ("attendance", self._attendance),
            ("timesheet", self._timesheets),
            ("overtime_authorization", self._overtime_authorizations),
            ("overtime_evidence", self._overtime_evidence),
            ("overtime_request", self._overtime_requests),
            ("overtime_period", self._overtime_periods),
            ("payroll", self._payroll),
            ("approval_routing", self._approval_routing),
        ]
        items: list[dict] = []
        for source_owner, loader in source_specs:
            rank = OWNER_RANKS[source_owner]
            if owner_key and source_owner != owner_key:
                continue
            if rank < cursor_rank:
                continue
            after_id = cursor_id if rank == cursor_rank else 0
            remaining = bounded_limit + 1 - len(items)
            if remaining <= 0:
                break
            items.extend(
                loader(
                    start_key,
                    end_key,
                    resolved_client,
                    resolved_site,
                    after_id,
                    remaining,
                    severity_key,
                )
            )
            if len(items) > bounded_limit:
                break

        has_more = len(items) > bounded_limit
        page = items[:bounded_limit]
        next_cursor = None
        if has_more and page:
            last = page[-1]
            next_cursor = self._encode_cursor(
                OWNER_RANKS[str(last["owner_type"])], int(last["canonical_id"])
            )
        return {
            "contract_version": CONTRACT_VERSION,
            "items": page,
            "total_returned": len(page),
            "next_cursor": next_cursor,
            "filters": {
                "period_start": start_key,
                "period_end": end_key,
                "client_id": resolved_client,
                "site_id": resolved_site,
                "owner_type": owner_key,
                "severity": severity_key,
                "limit": bounded_limit,
            },
        }

    def _duty_coverage(self, start, end, client, site, after_id, limit, severity):
        if not self.scope.can_view_coverage or not self._table("duty_coverage_cases"):
            return []
        if severity == "WARNING":
            return []
        clauses, params = self._clauses("c", client, site)
        statuses = (
            ("RECOVERY_REQUIRED", "APPLY_FAILED")
            if severity == "BLOCKER"
            else ("DRAFT", "READY", "PENDING_APPROVAL", "REVIEW_PENDING", "REVIEW_OVERDUE", "REVIEW_REJECTED")
            if severity == "ACTION_REQUIRED"
            else ("DRAFT", "READY", "PENDING_APPROVAL", "REVIEW_PENDING", "REVIEW_OVERDUE", "RECOVERY_REQUIRED", "REVIEW_REJECTED", "APPLY_FAILED")
        )
        placeholders = ",".join("?" for _ in statuses)
        clauses.extend([
            "c.id > ?",
            "c.duty_date BETWEEN ? AND ?",
            f"c.status IN ({placeholders})",
        ])
        params.extend([after_id, start, end, *statuses, limit])
        delivery_select = "'NOT_QUEUED' AS delivery_state"
        delivery_join = ""
        if self._table("duty_coverage_notification_outbox"):
            delivery_select = """
                CASE
                  WHEN SUM(CASE WHEN n.status = 'failed' AND n.attempt_count >= n.max_attempts THEN 1 ELSE 0 END) > 0 THEN 'EXHAUSTED'
                  WHEN SUM(CASE WHEN n.status IN ('pending','processing') OR (n.status = 'failed' AND n.attempt_count < n.max_attempts) THEN 1 ELSE 0 END) > 0 THEN 'RETRYING'
                  WHEN SUM(CASE WHEN n.status = 'delivered' THEN 1 ELSE 0 END) > 0 THEN 'DELIVERED'
                  ELSE 'NOT_QUEUED'
                END AS delivery_state
            """
            delivery_join = "LEFT JOIN duty_coverage_notification_outbox n ON n.case_id = c.id AND n.tenant_id = c.tenant_id"
        emp_select, emp_join, site_select, site_join = self._label_joins(
            emp_expr="c.absent_employee_id", tenant_expr="c.tenant_id", site_expr="c.site_id", aggregate=True
        )
        rows = self.conn.execute(
            f"""
            SELECT c.id, c.status, c.revision, c.client_id, c.site_id,
                   c.absent_employee_id AS employee_id, c.duty_date,
                   c.review_due_at, c.updated_at, {delivery_select}, {emp_select}, {site_select}
            FROM duty_coverage_cases c
            {delivery_join}
            {emp_join}
            {site_join}
            WHERE {' AND '.join(clauses)}
            GROUP BY c.id ORDER BY c.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        items = []
        now = datetime.now().replace(microsecond=0)
        for row in rows:
            status = str(row["status"])
            blocker = status in {"RECOVERY_REQUIRED", "APPLY_FAILED"}
            code = f"duty_coverage_{status.lower()}"
            items.append(self._item(
                owner="duty_coverage", code=code,
                severity="BLOCKER" if blocker else "ACTION_REQUIRED",
                canonical_type="duty_coverage_case", row=row,
                source_revision=str(row["revision"]), work_date=row["duty_date"],
                title="Penggantian membutuhkan tindak lanjut",
                message=f"Status Penggantian {status} belum menutup kebutuhan duty.",
                next_owner="duty_coverage", deep_link=f"/dashboard/admin/rosters?tab=duty-coverage&case_id={row['id']}",
                due_at=row["review_due_at"], source_updated_at=row["updated_at"],
                sla_state=("OVERDUE" if self._is_overdue(row["review_due_at"], now) else "ON_TRACK") if row["review_due_at"] else "NOT_APPLICABLE",
                escalation_owner="duty_coverage_reviewer" if row["review_due_at"] else None,
                notification_delivery_state=row["delivery_state"],
            ))
        return items

    def _attendance(self, start, end, client, site, after_id, limit, severity):
        if not self.scope.can_view_attendance or not self._table("attendance_calculations"):
            return []
        if severity and severity != "BLOCKER":
            return []
        clauses, params = self._clauses("a", client, site)
        clauses.extend([
            "a.id > ?", "a.work_date BETWEEN ? AND ?", "a.is_active = 1",
            "(lower(COALESCE(a.lifecycle_status, 'draft')) NOT IN ('final','locked') OR COALESCE(a.blockers_json, '[]') NOT IN ('[]',''))",
        ])
        params.extend([after_id, start, end, limit])
        emp_select, emp_join, site_select, site_join = self._label_joins(
            emp_expr="a.employee_id", tenant_expr="a.tenant_id", site_expr="a.site_id"
        )
        rows = self.conn.execute(
            f"""
            SELECT a.id, a.employee_id, a.client_id, a.site_id, a.work_date,
                   a.result_version, a.lifecycle_status, a.blockers_json,
                   COALESCE(a.finalized_at, a.created_at) AS source_updated_at,
                   {emp_select}, {site_select}
            FROM attendance_calculations a
            {emp_join}
            {site_join}
            WHERE {' AND '.join(clauses)}
            ORDER BY a.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        items = []
        for row in rows:
            blockers = self._json_list(row["blockers_json"])
            underlying = str((blockers[0] if blockers else {}).get("code") or "attendance_not_final")
            items.append(self._item(
                owner="attendance", code="attendance_calculation_blocked",
                severity="BLOCKER", canonical_type="attendance_calculation", row=row,
                source_revision=str(row["result_version"]), work_date=row["work_date"],
                title="Attendance belum final",
                message=f"Attendance Calculation belum siap: {underlying}.",
                next_owner="attendance", deep_link=f"/dashboard/admin/attendance?calculation_id={row['id']}",
                source_updated_at=row["source_updated_at"], metadata={"source_blocker_code": underlying},
            ))
        return items

    def _timesheets(self, start, end, client, site, after_id, limit, severity):
        if not self._table("timesheets"):
            return []
        if severity and severity != "ACTION_REQUIRED":
            return []
        clauses, params = self._clauses("t", client, site)
        clauses.extend([
            "t.id > ?", "t.period_end >= ?", "t.period_start <= ?", "t.is_active = 1",
            "(lower(t.status) <> 'approved' OR t.locked_at IS NULL)",
        ])
        params.extend([after_id, start, end, limit])
        emp_select, emp_join, site_select, site_join = self._label_joins(
            emp_expr="t.employee_id", tenant_expr="t.tenant_id", site_expr="t.site_id"
        )
        rows = self.conn.execute(
            f"""
            SELECT t.id, t.employee_id, t.client_id, t.site_id, t.period_start,
                   t.period_end, t.status, t.timesheet_version, t.approval_revision,
                   COALESCE(t.updated_at, t.created_at) AS source_updated_at,
                   {emp_select}, {site_select}
            FROM timesheets t
            {emp_join}
            {site_join}
            WHERE {' AND '.join(clauses)}
            ORDER BY t.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        return [self._item(
            owner="timesheet", code=f"timesheet_{str(row['status']).lower()}",
            severity="ACTION_REQUIRED", canonical_type="timesheet", row=row,
            source_revision=f"{row['timesheet_version']}:{row['approval_revision']}",
            period_start=row["period_start"], period_end=row["period_end"],
            title="Timesheet membutuhkan tindak lanjut",
            message=f"Timesheet masih berstatus {row['status']} atau belum locked.",
            next_owner="timesheet", deep_link=f"/dashboard/admin/timesheets?timesheet_id={row['id']}",
            source_updated_at=row["source_updated_at"],
        ) for row in rows]

    def _overtime_authorizations(self, start, end, client, site, after_id, limit, severity):
        if not self._table("overtime_authorizations"):
            return []
        if severity == "WARNING":
            return []
        clauses, params = self._clauses("oa", client, site)
        if severity == "BLOCKER":
            stage_filter = "oa.lifecycle_stage IN ('claim_conflict', 'policy_blocked')"
        elif severity == "ACTION_REQUIRED":
            stage_filter = (
                "(lower(COALESCE(oa.status, '')) = 'submitted' "
                "OR (lower(COALESCE(oa.status, '')) = 'approved' AND oa.claim_request_id IS NULL "
                "AND oa.lifecycle_stage IN ('awaiting_checkout', 'checkout_recorded', 'over_cap')))"
            )
        else:
            stage_filter = (
                "(oa.lifecycle_stage IN ('claim_conflict', 'policy_blocked') "
                "OR lower(COALESCE(oa.status, '')) = 'submitted' "
                "OR (lower(COALESCE(oa.status, '')) = 'approved' AND oa.claim_request_id IS NULL "
                "AND oa.lifecycle_stage IN ('awaiting_checkout', 'checkout_recorded', 'over_cap')))"
            )
        clauses.extend([
            "oa.id > ?",
            "oa.work_date BETWEEN ? AND ?",
            stage_filter,
        ])
        params.extend([after_id, start, end, limit])
        emp_select, emp_join, site_select, site_join = self._label_joins(
            emp_expr="oa.employee_id", tenant_expr="oa.tenant_id", site_expr="oa.site_id"
        )
        rows = self.conn.execute(
            f"""
            SELECT oa.id, oa.employee_id, oa.client_id, oa.site_id, oa.work_date,
                   oa.status, oa.authorization_type, oa.approval_timing, oa.lifecycle_stage,
                   oa.duty_mode, oa.approval_revision,
                   COALESCE(oa.updated_at, oa.created_at) AS source_updated_at,
                   {emp_select}, {site_select}
            FROM overtime_authorizations oa
            {emp_join}
            {site_join}
            WHERE {' AND '.join(clauses)}
            ORDER BY oa.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        items = []
        for row in rows:
            stage = str(row["lifecycle_stage"] or "").lower()
            is_blocker = stage in {"claim_conflict", "policy_blocked"}
            auth_type = str(row["authorization_type"] or "hours").lower()
            timing = str(row["approval_timing"] or "pre_checkout").lower()
            kind_label = (
                "Duty Darurat/Susulan"
                if auth_type == "duty" and timing == "post_checkout"
                else "Duty Terjadwal"
                if auth_type == "duty"
                else "Post-Checkout Lembur"
                if timing == "post_checkout"
                else "Pre-Checkout Lembur"
            )
            if stage == "claim_conflict":
                code = "overtime_authorization_claim_conflict"
                title = "Konflik materialisasi otorisasi Overtime"
                message = f"{kind_label} disetujui Client PIC namun gagal masuk klaim Timesheet (konflik/periode terkunci). Tinjau atau gunakan Fallback Manual jika disetujui HR."
            elif stage == "policy_blocked":
                code = "overtime_authorization_policy_blocked"
                title = "Otorisasi Overtime terblokir aturan Policy"
                message = f"{kind_label} terblokir saat evaluasi policy lembur. Periksa aturan Overtime Policy atau catatan bukti."
            elif str(row["status"] or "").lower() == "submitted":
                code = "overtime_authorization_pending_client"
                title = "Otorisasi Overtime menunggu persetujuan Client PIC"
                message = f"{kind_label} masih menunggu keputusan Client PIC sebelum periode Overtime dikunci."
            else:
                code = f"overtime_authorization_{stage or 'pending'}"
                title = "Otorisasi Overtime belum termaterialisasi"
                message = f"{kind_label} berstatus approved ({stage}) dan menunggu check-out / sinkronisasi Timesheet."
            items.append(self._item(
                owner="overtime_authorization",
                code=code,
                severity="BLOCKER" if is_blocker else "ACTION_REQUIRED",
                canonical_type="overtime_authorization",
                row=row,
                source_revision=str(row["approval_revision"] or 1),
                work_date=row["work_date"],
                title=title,
                message=message,
                next_owner="overtime" if is_blocker else "client_pic",
                deep_link=f"/dashboard/admin/overtime?authorization_id={row['id']}",
                source_updated_at=row["source_updated_at"],
                metadata={
                    "authorization_type": auth_type,
                    "approval_timing": timing,
                    "lifecycle_stage": stage,
                    "duty_mode": row["duty_mode"],
                    "allow_manual_fallback": is_blocker,
                },
            ))
        return items

    def _overtime_evidence(self, start, end, client, site, after_id, limit, severity):
        if not self._table("overtime_coverage_extra_duty_evidence"):
            return []
        if severity and severity != "BLOCKER":
            return []
        clauses = ["e.tenant_id = ?"]
        params: list[object] = [self.scope.tenant_id]
        if client is not None:
            clauses.append("c.client_id = ?")
            params.append(client)
        if site is not None:
            clauses.append("c.site_id = ?")
            params.append(site)
        clauses.extend(["e.id > ?", "e.work_date BETWEEN ? AND ?", "e.classification_status = 'blocked'"])
        params.extend([after_id, start, end, limit])
        emp_select, emp_join, site_select, site_join = self._label_joins(
            emp_expr="c.replacement_employee_id", tenant_expr="e.tenant_id", site_expr="c.site_id"
        )
        rows = self.conn.execute(
            f"""
            SELECT e.id, e.tenant_id, c.client_id, c.site_id, e.work_date,
                   e.blocker_code, e.policy_version, e.created_at AS source_updated_at,
                   c.replacement_employee_id AS employee_id,
                   {emp_select}, {site_select}
            FROM overtime_coverage_extra_duty_evidence e
            JOIN duty_coverage_cases c ON c.id = e.coverage_case_id AND c.tenant_id = e.tenant_id
            {emp_join}
            {site_join}
            WHERE {' AND '.join(clauses)}
            ORDER BY e.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        return [self._item(
            owner="overtime_evidence", code="coverage_evidence_blocked", severity="BLOCKER",
            canonical_type="overtime_coverage_evidence", row=row,
            source_revision=str(row["policy_version"]), work_date=row["work_date"],
            title="Evidence kompensasi terblokir",
            message=f"Evidence tidak eligible: {row['blocker_code'] or 'unknown_blocker'}.",
            next_owner="attendance_timesheet_overtime",
            deep_link=f"/dashboard/admin/overtime?evidence_id={row['id']}",
            source_updated_at=row["source_updated_at"],
            metadata={"source_blocker_code": row["blocker_code"]},
        ) for row in rows]

    def _overtime_requests(self, start, end, client, site, after_id, limit, severity):
        if not self._table("overtime_requests"):
            return []
        if severity and severity != "ACTION_REQUIRED":
            return []
        clauses, params = self._clauses("o", client, site)
        clauses.extend([
            "o.id > ?", "o.work_date BETWEEN ? AND ?",
            "lower(o.status) IN ('draft','submitted','rejected')",
        ])
        params.extend([after_id, start, end, limit])
        emp_select, emp_join, site_select, site_join = self._label_joins(
            emp_expr="o.employee_id", tenant_expr="o.tenant_id", site_expr="o.site_id"
        )
        rows = self.conn.execute(
            f"""
            SELECT o.id, o.employee_id, o.client_id, o.site_id, o.work_date,
                   o.status, o.approval_revision, COALESCE(o.updated_at, o.created_at) AS source_updated_at,
                   {emp_select}, {site_select}
            FROM overtime_requests o
            {emp_join}
            {site_join}
            WHERE {' AND '.join(clauses)}
            ORDER BY o.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        return [self._item(
            owner="overtime_request", code=f"overtime_{str(row['status']).lower()}",
            severity="ACTION_REQUIRED", canonical_type="overtime_request", row=row,
            source_revision=str(row["approval_revision"]), work_date=row["work_date"],
            title="Overtime membutuhkan tindak lanjut",
            message=f"Request Overtime masih berstatus {row['status']}.",
            next_owner="overtime", deep_link=f"/dashboard/admin/overtime?request_id={row['id']}",
            source_updated_at=row["source_updated_at"],
        ) for row in rows]

    def _overtime_periods(self, start, end, client, site, after_id, limit, severity):
        if not self._table("timesheets") or not self._table("overtime_period_locks"):
            return []
        if severity and severity != "BLOCKER":
            return []
        clauses, params = self._clauses("t", client, site)
        clauses.extend([
            "t.id > ?", "t.period_end >= ?", "t.period_start <= ?", "t.is_active = 1",
            "lower(t.status) = 'approved'", "t.locked_at IS NOT NULL", "l.id IS NULL",
        ])
        params.extend([after_id, start, end, limit])
        emp_select, emp_join, site_select, site_join = self._label_joins(
            emp_expr="t.employee_id", tenant_expr="t.tenant_id", site_expr="t.site_id"
        )
        rows = self.conn.execute(
            f"""
            SELECT t.id, t.employee_id, t.client_id, t.site_id, t.period_start,
                   t.period_end, t.timesheet_version, t.updated_at, t.created_at,
                   (SELECT COUNT(*) FROM overtime_requests r
                    WHERE r.timesheet_id = t.id AND lower(r.status) IN ('draft','submitted')) AS unsettled,
                   {emp_select}, {site_select}
            FROM timesheets t
            {emp_join}
            {site_join}
            LEFT JOIN overtime_period_locks l
              ON l.timesheet_id = t.id AND l.is_active = 1 AND lower(l.status) = 'locked'
            WHERE {' AND '.join(clauses)}
            ORDER BY t.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        return [self._item(
            owner="overtime_period",
            code="overtime_period_unsettled" if int(row["unsettled"] or 0) else "overtime_period_not_locked",
            severity="BLOCKER", canonical_type="timesheet", row=row,
            source_revision=str(row["timesheet_version"]),
            period_start=row["period_start"], period_end=row["period_end"],
            title="Periode Overtime belum locked",
            message="Selesaikan request Overtime lalu lock period sebelum Payroll.",
            next_owner="overtime", deep_link=f"/dashboard/admin/overtime?timesheet_id={row['id']}",
            source_updated_at=row["updated_at"] or row["created_at"],
            metadata={"unsettled_request_count": int(row["unsettled"] or 0)},
        ) for row in rows]

    def _payroll(self, start, end, client, site, after_id, limit, severity):
        if not self.scope.can_view_payroll or not self._table("payroll"):
            return []
        if severity == "WARNING":
            return []
        clauses = ["e.tenant_id = ?"]
        params: list[object] = [self.scope.tenant_id]
        if client is not None:
            clauses.append("p.client_id = ?")
            params.append(client)
        if site is not None:
            clauses.append("p.site_id = ?")
            params.append(site)
        clauses.extend([
            "p.id > ?",
            "COALESCE(p.period_end, p.period || '-31') >= ?",
            "COALESCE(p.period_start, p.period || '-01') <= ?",
        ])
        if severity == "BLOCKER":
            clauses.append("COALESCE(p.official_calculation_source, '') <> 'approved_timesheet_and_overtime'")
        elif severity == "ACTION_REQUIRED":
            clauses.extend([
                "COALESCE(p.official_calculation_source, '') = 'approved_timesheet_and_overtime'",
                "lower(COALESCE(p.status, 'draft')) = 'draft'",
            ])
        else:
            clauses.append("(COALESCE(p.official_calculation_source, '') <> 'approved_timesheet_and_overtime' OR lower(COALESCE(p.status, 'draft')) = 'draft')")
        params.extend([after_id, start, end, limit])
        _, _, site_select, site_join = self._label_joins(
            emp_expr=None, tenant_expr="e.tenant_id", site_expr="p.site_id"
        )
        rows = self.conn.execute(
            f"""
            SELECT p.id, p.employee_id, p.client_id, p.site_id, p.period,
                   p.period_start, p.period_end, p.status, p.official_calculation_source,
                   COALESCE(p.updated_at, p.created_at) AS source_updated_at,
                   e.name AS employee_name, e.nik AS employee_nik, {site_select}
            FROM payroll p
            JOIN employees e ON e.id = p.employee_id
            {site_join}
            WHERE {' AND '.join(clauses)}
            ORDER BY p.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        items = []
        for row in rows:
            wrong_source = str(row["official_calculation_source"] or "") != "approved_timesheet_and_overtime"
            items.append(self._item(
                owner="payroll", code="payroll_authority_missing" if wrong_source else "payroll_pending_approval",
                severity="BLOCKER" if wrong_source else "ACTION_REQUIRED",
                canonical_type="payroll", row=row,
                source_revision=str(row["source_updated_at"] or row["id"]),
                period_start=row["period_start"] or f"{row['period']}-01",
                period_end=row["period_end"] or f"{row['period']}-31",
                title="Payroll belum siap/final",
                message="Authority canonical belum lengkap." if wrong_source else "Payroll masih draft dan menunggu review.",
                next_owner="payroll", deep_link=f"/dashboard/admin/payroll?payroll_id={row['id']}",
                source_updated_at=row["source_updated_at"],
            ))
        return items

    def _approval_routing(self, start, end, client, site, after_id, limit, severity):
        if not self.scope.can_view_approvals or not self._table("approval_instances"):
            return []
        if severity == "WARNING":
            return []
        clauses, params = self._clauses("i", client, site)
        clauses.extend(["i.id > ?", "date(i.created_at) BETWEEN ? AND ?"])
        if severity == "BLOCKER":
            clauses.append("i.routing_status = 'BLOCKED'")
        elif severity == "ACTION_REQUIRED":
            clauses.append("i.routing_status = 'ACTIVE'")
        else:
            clauses.append("i.routing_status IN ('ACTIVE','BLOCKED')")
        params.extend([after_id, start, end, limit])
        delivery_select = "'NOT_QUEUED' AS delivery_state"
        delivery_join = ""
        if self._table("work_time_sla_notification_outbox"):
            delivery_select = """
                CASE
                  WHEN SUM(CASE WHEN n.status = 'failed' AND n.attempt_count >= n.max_attempts THEN 1 ELSE 0 END) > 0 THEN 'EXHAUSTED'
                  WHEN SUM(CASE WHEN n.status IN ('pending','processing') OR (n.status = 'failed' AND n.attempt_count < n.max_attempts) THEN 1 ELSE 0 END) > 0 THEN 'RETRYING'
                  WHEN SUM(CASE WHEN n.status = 'delivered' THEN 1 ELSE 0 END) > 0 THEN 'DELIVERED'
                  ELSE 'NOT_QUEUED'
                END AS delivery_state
            """
            delivery_join = "LEFT JOIN work_time_sla_notification_outbox n ON n.tenant_id = i.tenant_id AND n.canonical_type = 'approval_instance' AND n.canonical_id = i.id"
        rows = self.conn.execute(
            f"""
            SELECT i.id, i.client_id, i.site_id, i.approval_type,
                   i.routing_status, i.domain_revision, i.revision,
                   i.sla_due_at, i.updated_at, s.escalated_at,
                   {delivery_select}
            FROM approval_instances i
            LEFT JOIN approval_steps s
              ON s.instance_id = i.id AND s.sequence = i.current_step_sequence
            {delivery_join}
            WHERE {' AND '.join(clauses)}
            GROUP BY i.id ORDER BY i.id LIMIT ?
            """,
            tuple(params),
        ).fetchall()
        items = []
        now = datetime.now().replace(microsecond=0)
        for row in rows:
            due_at = row["sla_due_at"]
            overdue = self._is_overdue(due_at, now)
            items.append(self._item(
                owner="approval_routing", code="approval_routing_blocked" if row["routing_status"] == "BLOCKED" else "approval_pending",
                severity="BLOCKER" if row["routing_status"] == "BLOCKED" else "ACTION_REQUIRED",
                canonical_type="approval_instance", row=row,
                source_revision=f"{row['domain_revision']}:{row['revision']}",
                period_start=start, period_end=end,
                title="Approval membutuhkan tindak lanjut",
                message=f"Approval {row['approval_type']} berstatus {row['routing_status']}.",
                next_owner="approval_routing", deep_link=f"/dashboard/admin/approvals?task_id={row['id']}",
                due_at=due_at, source_updated_at=row["updated_at"],
                sla_state="OVERDUE" if overdue else "ON_TRACK",
                escalation_owner="approval_takeover" if row["routing_status"] == "BLOCKED" else "assigned_approver",
                notification_delivery_state=row["delivery_state"],
                metadata={
                    "approval_type": row["approval_type"],
                    "escalated": bool(row["escalated_at"]),
                },
            ))
        return items

    def _item(
        self, *, owner, code, severity, canonical_type, row, source_revision,
        title, message, next_owner, deep_link, work_date=None,
        period_start=None, period_end=None, due_at=None, source_updated_at=None,
        sla_state=None, escalation_owner=None,
        notification_delivery_state="NOT_APPLICABLE", metadata=None,
    ):
        canonical_id = int(row["id"])
        date_key = str(work_date or period_start or "")
        key_basis = "|".join([
            CONTRACT_VERSION, str(self.scope.tenant_id), owner, code,
            canonical_type, str(canonical_id), date_key,
        ])
        return {
            "contract_version": CONTRACT_VERSION,
            "exception_key": "wtex_" + hashlib.sha256(key_basis.encode("utf-8")).hexdigest()[:32],
            "exception_code": code,
            "severity": severity,
            "lifecycle": "OPEN",
            "owner_type": owner,
            "canonical_type": canonical_type,
            "canonical_id": canonical_id,
            "source_revision": str(source_revision),
            "source_updated_at": source_updated_at,
            "tenant_id": self.scope.tenant_id,
            "client_id": row["client_id"] if "client_id" in row.keys() else None,
            "site_id": row["site_id"] if "site_id" in row.keys() else None,
            "site_name": row["site_name"] if "site_name" in row.keys() else None,
            "employee_id": row["employee_id"] if "employee_id" in row.keys() else None,
            "employee_name": row["employee_name"] if "employee_name" in row.keys() else None,
            "employee_nik": row["employee_nik"] if "employee_nik" in row.keys() else None,
            "period_start": period_start,
            "period_end": period_end,
            "work_date": work_date,
            "title": title,
            "message": message,
            "next_owner_type": next_owner,
            "deep_link": deep_link,
            "sla_state": sla_state or ("ON_TRACK" if due_at else "NOT_APPLICABLE"),
            "due_at": due_at,
            "escalation_owner_type": escalation_owner,
            "notification_delivery_state": notification_delivery_state,
            "metadata": metadata or {},
        }

    def _clauses(self, alias, client, site):
        clauses = [f"{alias}.tenant_id = ?"]
        if self.scope.strict_project and alias == "t":
            clauses.append(contained_timesheet_sql(alias))
        if self.scope.strict_project and alias == "o":
            clauses.append("EXISTS (SELECT 1 FROM timesheets scope_ts WHERE scope_ts.id=o.timesheet_id AND scope_ts.tenant_id=o.tenant_id AND scope_ts.site_id=o.site_id AND " + contained_timesheet_sql("scope_ts") + ")")
        params: list[object] = [self.scope.tenant_id]
        if client is not None:
            clauses.append(f"{alias}.client_id = ?")
            params.append(client)
        if site is not None:
            clauses.append(f"{alias}.site_id = ?")
            params.append(site)
        return clauses, params

    def _label_joins(self, *, emp_expr: str | None, tenant_expr: str, site_expr: str | None, aggregate: bool = False):
        has_emp = bool(emp_expr and self._table("employees"))
        has_site = bool(site_expr and self._table("sites"))
        if has_emp:
            emp_select = "MAX(emp.name) AS employee_name, MAX(emp.nik) AS employee_nik" if aggregate else "emp.name AS employee_name, emp.nik AS employee_nik"
            emp_join = f"LEFT JOIN employees emp ON emp.id = {emp_expr} AND emp.tenant_id = {tenant_expr}"
        else:
            emp_select = "NULL AS employee_name, NULL AS employee_nik"
            emp_join = ""
        if has_site:
            site_select = "MAX(site_ref.name) AS site_name" if aggregate else "site_ref.name AS site_name"
            site_join = f"LEFT JOIN sites site_ref ON site_ref.id = {site_expr} AND site_ref.tenant_id = {tenant_expr}"
        else:
            site_select = "NULL AS site_name"
            site_join = ""
        return emp_select, emp_join, site_select, site_join

    def _resolved_scope(self, client_id, site_id):
        requested_client = self._positive_optional(client_id, "invalid_work_time_client")
        requested_site = self._positive_optional(site_id, "invalid_work_time_site")
        if self.scope.client_id and requested_client and requested_client != self.scope.client_id:
            raise PermissionError("work_time_scope_denied")
        if self.scope.site_id and requested_site and requested_site != self.scope.site_id:
            raise PermissionError("work_time_scope_denied")
        resolved_client = self.scope.client_id or requested_client
        resolved_site = self.scope.site_id or requested_site
        if resolved_client is not None and self._table("clients"):
            if not self.conn.execute(
                "SELECT 1 FROM clients WHERE id = ? AND tenant_id = ?",
                (resolved_client, self.scope.tenant_id),
            ).fetchone():
                raise PermissionError("work_time_scope_denied")
        if resolved_site is not None and self._table("sites"):
            site_row = self.conn.execute(
                "SELECT client_id FROM sites WHERE id = ? AND tenant_id = ?",
                (resolved_site, self.scope.tenant_id),
            ).fetchone()
            if not site_row or (
                resolved_client is not None
                and int(site_row["client_id"] or 0) != int(resolved_client)
            ):
                raise PermissionError("work_time_scope_denied")
        return resolved_client, resolved_site

    @staticmethod
    def _positive_optional(value, code):
        if value in (None, ""):
            return None
        try:
            parsed = int(value)
        except (TypeError, ValueError) as exc:
            raise WorkTimeProjectionError(code) from exc
        if parsed < 1:
            raise WorkTimeProjectionError(code)
        return parsed

    @staticmethod
    def _period(start, end):
        try:
            start_date = date.fromisoformat(str(start or ""))
            end_date = date.fromisoformat(str(end or ""))
        except ValueError as exc:
            raise WorkTimeProjectionError("invalid_work_time_period") from exc
        if end_date < start_date or (end_date - start_date).days > 62:
            raise WorkTimeProjectionError("invalid_work_time_period")
        return start_date.isoformat(), end_date.isoformat()

    def _table(self, name):
        return name in self._tables

    @staticmethod
    def _json_list(value):
        try:
            payload = json.loads(value or "[]")
        except (TypeError, json.JSONDecodeError):
            return []
        return payload if isinstance(payload, list) else []

    @staticmethod
    def _is_overdue(value, now):
        if not value:
            return False
        try:
            return datetime.fromisoformat(str(value)) < now
        except ValueError:
            return False

    @staticmethod
    def _encode_cursor(rank, canonical_id):
        raw = f"{int(rank)}:{int(canonical_id)}".encode("ascii")
        return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")

    @staticmethod
    def _decode_cursor(value):
        if not value:
            return 0, 0
        try:
            padded = str(value) + "=" * (-len(str(value)) % 4)
            raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("ascii")
            rank, canonical_id = (int(part) for part in raw.split(":", 1))
        except (ValueError, UnicodeError) as exc:
            raise WorkTimeProjectionError("invalid_work_time_exception_cursor") from exc
        if rank not in OWNER_RANKS.values() or canonical_id < 1:
            raise WorkTimeProjectionError("invalid_work_time_exception_cursor")
        return rank, canonical_id
