"""Tenant-scoped read model for DANRU fallback and duty coverage cases."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime


def _timestamp(value: object) -> datetime | None:
    text = str(value or "").strip().replace("T", " ")
    if not text:
        return None
    try:
        return datetime.fromisoformat(text)
    except ValueError:
        return None


class FieldSupervisorCaseReportService:
    """Reconstruct operational cases without becoming a new domain writer."""

    def __init__(self, conn: sqlite3.Connection, tenant_id: int):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)

    @staticmethod
    def _classification(row: dict) -> str:
        if not row.get("leave_request_id"):
            return "NO_PRIOR_REQUEST"
        submitted = _timestamp(row.get("leave_created_at"))
        duty_date = str(row.get("duty_date") or "")
        shift_start = None
        try:
            shift = json.loads(str(row.get("shift_snapshot_json") or "{}"))
            start_time = (
                shift.get("start_time")
                or shift.get("start")
                or row.get("shift_start_time")
            )
            if duty_date and start_time:
                shift_start = _timestamp(f"{duty_date} {str(start_time)[:8]}")
        except (TypeError, ValueError, json.JSONDecodeError):
            shift_start = None
        late = bool(submitted and shift_start and submitted > shift_start)
        if str(row.get("leave_status") or "").lower() == "pending":
            return "PENDING_LATE_REQUEST" if late else "PENDING_PRIOR_REQUEST"
        return "LATE_REQUEST" if late else "PRIOR_REQUEST"

    def list(self) -> dict:
        linked = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT l.link_key, l.duty_date, l.status AS link_status,
                       l.leave_request_id, lr.status AS leave_status,
                       lr.created_at AS leave_created_at,
                       i.task_key, i.route_key, i.routing_status,
                       c.id AS coverage_id, c.case_key, c.mode, c.status AS coverage_status,
                       c.site_id, c.absent_employee_id, c.replacement_employee_id,
                       c.reason_code, c.shift_snapshot_json, c.created_at AS case_created_at,
                       c.updated_at AS case_updated_at
                FROM leave_duty_coverage_links l
                JOIN approval_instances i ON i.id = l.approval_instance_id
                JOIN leave_requests lr ON lr.id = l.leave_request_id
                LEFT JOIN duty_coverage_cases c ON c.id = l.duty_coverage_case_id
                WHERE l.tenant_id = ?
                ORDER BY l.duty_date DESC, l.id DESC
                """,
                (self.tenant_id,),
            ).fetchall()
        ]
        linked_case_ids = {int(row["coverage_id"]) for row in linked if row.get("coverage_id")}
        routed_leave = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT NULL AS link_key, lr.date_from AS duty_date,
                       NULL AS link_status, lr.id AS leave_request_id,
                       lr.status AS leave_status, lr.created_at AS leave_created_at,
                       i.task_key, i.route_key, i.routing_status,
                       NULL AS coverage_id, NULL AS case_key, NULL AS mode,
                       NULL AS coverage_status,
                       COALESCE(lr.site_id_snapshot, lr.site_id) AS site_id,
                       lr.employee_id AS absent_employee_id,
                       NULL AS replacement_employee_id, NULL AS reason_code,
                       NULL AS shift_snapshot_json, s.start_time AS shift_start_time,
                       NULL AS case_created_at, NULL AS case_updated_at
                FROM approval_instances i
                JOIN leave_requests lr ON lr.approval_reference = i.domain_reference
                LEFT JOIN employee_rosters er
                  ON er.tenant_id = i.tenant_id
                 AND er.employee_id = lr.employee_id
                 AND er.roster_date = lr.date_from
                LEFT JOIN shifts s ON s.id = er.shift_id
                WHERE i.tenant_id = ? AND i.approval_type = 'leave_absence'
                  AND NOT EXISTS (
                    SELECT 1 FROM leave_duty_coverage_links l
                    WHERE l.tenant_id = i.tenant_id
                      AND l.approval_instance_id = i.id
                  )
                ORDER BY lr.date_from DESC, i.id DESC
                """,
                (self.tenant_id,),
            ).fetchall()
        ]
        standalone = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT NULL AS link_key, c.duty_date, NULL AS link_status,
                       c.leave_request_id, lr.status AS leave_status,
                       lr.created_at AS leave_created_at,
                       NULL AS task_key, NULL AS route_key, NULL AS routing_status,
                       c.id AS coverage_id, c.case_key, c.mode, c.status AS coverage_status,
                       c.site_id, c.absent_employee_id, c.replacement_employee_id,
                       c.reason_code, c.shift_snapshot_json, c.created_at AS case_created_at,
                       c.updated_at AS case_updated_at
                FROM duty_coverage_cases c
                LEFT JOIN leave_requests lr ON lr.id = c.leave_request_id
                WHERE c.tenant_id = ?
                ORDER BY c.duty_date DESC, c.id DESC
                """,
                (self.tenant_id,),
            ).fetchall()
            if int(row["coverage_id"]) not in linked_case_ids
        ]
        rows = []
        for row in linked + routed_leave + standalone:
            classification = self._classification(row)
            timeline_count = 0
            if row.get("coverage_id"):
                timeline_count += int(
                    self.conn.execute(
                        "SELECT COUNT(*) FROM duty_coverage_events WHERE tenant_id = ? AND case_id = ?",
                        (self.tenant_id, int(row["coverage_id"])),
                    ).fetchone()[0]
                )
            if row.get("link_key"):
                timeline_count += int(
                    self.conn.execute(
                        """SELECT COUNT(*) FROM leave_duty_coverage_link_events e
                           JOIN leave_duty_coverage_links l ON l.id = e.link_id
                           WHERE e.tenant_id = ? AND l.link_key = ?""",
                        (self.tenant_id, row["link_key"]),
                    ).fetchone()[0]
                )
            rows.append(
                {
                    key: row.get(key)
                    for key in (
                        "link_key", "case_key", "duty_date", "site_id",
                        "absent_employee_id", "replacement_employee_id",
                        "leave_request_id", "leave_status", "link_status",
                        "route_key", "routing_status", "mode", "coverage_status",
                        "reason_code", "leave_created_at", "case_created_at",
                        "case_updated_at",
                    )
                }
                | {
                    "classification": classification,
                    "timeline_event_count": timeline_count,
                    "state": "COMPLETED"
                    if str(row.get("coverage_status") or "") in {"APPLIED", "REVIEWED", "CLOSED"}
                    or str(row.get("link_status") or "") == "COMPLETED"
                    else "PENDING",
                }
            )
        counts: dict[str, int] = {}
        for row in rows:
            counts[row["classification"]] = counts.get(row["classification"], 0) + 1
        return {"rows": rows, "counts": counts, "total": len(rows)}

    def timeline(self, reference: str) -> dict:
        case = self.conn.execute(
            "SELECT id, case_key FROM duty_coverage_cases WHERE tenant_id = ? AND case_key = ?",
            (self.tenant_id, reference),
        ).fetchone()
        link = self.conn.execute(
            "SELECT id, link_key, approval_instance_id, duty_coverage_case_id FROM leave_duty_coverage_links WHERE tenant_id = ? AND link_key = ?",
            (self.tenant_id, reference),
        ).fetchone()
        if not case and not link:
            raise LookupError("Laporan kasus tidak ditemukan.")
        if not case and link and link["duty_coverage_case_id"]:
            case = self.conn.execute(
                "SELECT id, case_key FROM duty_coverage_cases WHERE tenant_id = ? AND id = ?",
                (self.tenant_id, int(link["duty_coverage_case_id"])),
            ).fetchone()
        events: list[dict] = []
        if case:
            events.extend(
                {
                    "source": "DUTY_COVERAGE",
                    "event_type": row["event_type"],
                    "from_status": row["from_status"],
                    "to_status": row["to_status"],
                    "actor_user_id": row["actor_user_id"],
                    "reason_code": row["reason_code"],
                    "created_at": row["created_at"],
                }
                for row in self.conn.execute(
                    "SELECT * FROM duty_coverage_events WHERE tenant_id = ? AND case_id = ? ORDER BY id",
                    (self.tenant_id, int(case["id"])),
                ).fetchall()
            )
        if link:
            events.extend(
                {
                    "source": "LEAVE_COVERAGE_LINK",
                    "event_type": row["event_type"],
                    "from_status": row["from_status"],
                    "to_status": row["to_status"],
                    "actor_user_id": row["actor_user_id"],
                    "reason_code": row["reason_code"],
                    "created_at": row["created_at"],
                }
                for row in self.conn.execute(
                    "SELECT * FROM leave_duty_coverage_link_events WHERE tenant_id = ? AND link_id = ? ORDER BY id",
                    (self.tenant_id, int(link["id"])),
                ).fetchall()
            )
            events.extend(
                {
                    "source": "APPROVAL_ROUTING",
                    "event_type": row["event_type"],
                    "from_status": None,
                    "to_status": None,
                    "actor_user_id": row["actor_user_id"],
                    "reason_code": row["reason_code"],
                    "created_at": row["created_at"],
                }
                for row in self.conn.execute(
                    "SELECT * FROM approval_events WHERE tenant_id = ? AND instance_id = ? ORDER BY id",
                    (self.tenant_id, int(link["approval_instance_id"])),
                ).fetchall()
            )
        events.sort(key=lambda item: (str(item["created_at"]), item["source"], item["event_type"]))
        return {"reference": reference, "events": events, "event_count": len(events)}
