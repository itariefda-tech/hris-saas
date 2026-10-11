from __future__ import annotations

import sqlite3
from typing import Mapping

from .foundation import ApprovalRoutingError, ApprovalRoutingService
from .registry import APPROVAL_TYPE_REGISTRY


class SupervisorApprovalInbox:
    """Read-only, sanitized Supervisor task projection for approved inbox types."""

    _ALLOWED_TYPES = frozenset({"leave_absence", "duty_coverage_planned", "shift_swap"})
    _ALLOWED_ROUTING_STATUSES = frozenset({"ACTIVE", "BLOCKED"})
    _MAX_LIMIT = 100
    _MAX_OFFSET = 1_000

    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.routing = ApprovalRoutingService(
            conn, self.tenant_id, feature_enabled=feature_enabled
        )

    def list_for_supervisor(
        self,
        *,
        actor: Mapping[str, object] | object,
        approval_type: str | None = None,
        routing_status: str | None = None,
        client_id: int | None = None,
        site_id: int | None = None,
        sla_state: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict:
        actor_value = self._require_supervisor(actor)
        types = self._allowed_types(actor_value, approval_type=approval_type)
        status = self._routing_status(routing_status)
        client = self._scope_value(client_id, field="Client")
        site = self._scope_value(site_id, field="Site")
        normalized_sla_state = self._sla_state(sla_state)
        bounded_limit = self._limit(limit)
        bounded_offset = self._offset(offset)
        if not types:
            return {
                "tasks": [],
                "filters": {
                    "approval_type": None,
                    "routing_status": status,
                    "client_id": client,
                    "site_id": site,
                    "sla_state": normalized_sla_state,
                    "limit": bounded_limit,
                    "offset": bounded_offset,
                },
                "next_offset": None,
            }
        placeholders = ", ".join("?" for _ in types)
        clauses = [
            "i.tenant_id = ?",
            f"i.approval_type IN ({placeholders})",
            "i.routing_status = ?",
            "s.sequence = i.current_step_sequence",
            "s.status = 'PENDING'",
            "s.step_type = 'SUPERVISOR'",
            "s.assigned_user_id = ?",
        ]
        params: list[object] = [
            self.tenant_id,
            *sorted(types),
            status,
            actor_value.user_id,
        ]
        if client is not None:
            clauses.append("i.client_id = ?")
            params.append(client)
        if site is not None:
            clauses.append("i.site_id = ?")
            params.append(site)
        if normalized_sla_state == "OVERDUE":
            clauses.append("i.sla_due_at < ?")
            params.append(self.routing._now().replace(microsecond=0).isoformat(sep=" "))
        rows = self.conn.execute(
            f"""
            SELECT i.task_key
            FROM approval_instances i
            JOIN approval_steps s
              ON s.instance_id = i.id AND s.tenant_id = i.tenant_id
            WHERE {' AND '.join(clauses)}
            ORDER BY i.sla_due_at, i.created_at, i.id
            LIMIT ? OFFSET ?
            """,
            (*params, bounded_limit, bounded_offset),
        ).fetchall()
        tasks = [
            self.detail_for_supervisor(str(row["task_key"]), actor=actor_value)
            for row in rows
        ]
        return {
            "tasks": tasks,
            "filters": {
                "approval_type": approval_type or None,
                "routing_status": status,
                "client_id": client,
                "site_id": site,
                "sla_state": normalized_sla_state,
                "limit": bounded_limit,
                "offset": bounded_offset,
            },
            "next_offset": bounded_offset + len(tasks) if len(tasks) == bounded_limit else None,
        }

    def detail_for_supervisor(
        self,
        task_key: str,
        *,
        actor: Mapping[str, object] | object,
    ) -> dict:
        actor_value = self._require_supervisor(actor)
        task = self.routing.repository.task(str(task_key or ""))
        if not task or task["approval_type"] not in self._ALLOWED_TYPES:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Supervisor tidak ditemukan.", 404
            )
        spec = APPROVAL_TYPE_REGISTRY[task["approval_type"]]
        self.routing._require_permission(actor_value, spec.decision_permission)
        current_step = next(
            (
                step
                for step in task["steps"]
                if int(step["sequence"]) == int(task["current_step_sequence"])
            ),
            None,
        )
        if (
            not current_step
            or task["routing_status"] not in self._ALLOWED_ROUTING_STATUSES
            or current_step["status"] != "PENDING"
            or current_step["step_type"] != "SUPERVISOR"
            or int(current_step["assigned_user_id"] or 0) != actor_value.user_id
        ):
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Supervisor tidak ditemukan.", 404
            )
        if task["approval_type"] == "leave_absence":
            return self._leave_projection(task)
        if task["approval_type"] == "duty_coverage_planned":
            return self._coverage_projection(task)
        raise ApprovalRoutingError(
            "approval_task_not_found", "Task Supervisor tidak ditemukan.", 404
        )

    def summary_for_supervisor(self, *, actor: Mapping[str, object] | object) -> dict:
        actor_value = self._require_supervisor(actor)
        types = self._allowed_types(actor_value, approval_type=None)
        if not types:
            return {"need_action": 0, "overdue": 0, "blocked": 0, "delegated": 0, "taken_over": 0}
        placeholders = ", ".join("?" for _ in types)
        now = self.routing._now().replace(microsecond=0).isoformat(sep=" ")
        rows = self.conn.execute(
            f"""
            SELECT i.id, i.routing_status, i.sla_due_at
            FROM approval_instances i
            JOIN approval_steps s ON s.instance_id = i.id AND s.tenant_id = i.tenant_id
            WHERE i.tenant_id = ? AND i.approval_type IN ({placeholders})
              AND i.routing_status IN ('ACTIVE', 'BLOCKED')
              AND s.sequence = i.current_step_sequence AND s.status = 'PENDING'
              AND s.step_type = 'SUPERVISOR' AND s.assigned_user_id = ?
            """,
            (self.tenant_id, *sorted(types), actor_value.user_id),
        ).fetchall()
        instance_ids = [int(row["id"]) for row in rows]
        event_types: dict[int, set[str]] = {instance_id: set() for instance_id in instance_ids}
        if instance_ids:
            event_rows = self.conn.execute(
                f"""
                SELECT instance_id, event_type FROM approval_events
                WHERE tenant_id = ? AND instance_id IN ({', '.join('?' for _ in instance_ids)})
                """,
                (self.tenant_id, *instance_ids),
            ).fetchall()
            for event in event_rows:
                event_types[int(event["instance_id"])].add(str(event["event_type"]))
        return {
            "need_action": len(rows),
            "overdue": sum(1 for row in rows if str(row["sla_due_at"]) < now),
            "blocked": sum(1 for row in rows if row["routing_status"] == "BLOCKED"),
            "delegated": sum("approval.delegation.started" in event_types[int(row["id"])] for row in rows),
            "taken_over": sum("approval.takeover.completed" in event_types[int(row["id"])] for row in rows),
        }

    def history_for_supervisor(
        self,
        *,
        actor: Mapping[str, object] | object,
        limit: int = 25,
        offset: int = 0,
    ) -> dict:
        actor_value = self._require_supervisor(actor)
        types = self._allowed_types(actor_value, approval_type=None)
        bounded_limit = min(self._limit(limit), 50)
        bounded_offset = self._offset(offset)
        if not types:
            return {"tasks": [], "next_offset": None}
        placeholders = ", ".join("?" for _ in types)
        rows = self.conn.execute(
            f"""
            SELECT i.task_key, i.approval_type, i.routing_status, i.client_id, i.site_id,
                   i.sla_due_at, s.decision, s.decided_at
            FROM approval_instances i
            JOIN approval_steps s ON s.instance_id = i.id AND s.tenant_id = i.tenant_id
            WHERE i.tenant_id = ? AND i.approval_type IN ({placeholders})
              AND s.decided_by_user_id = ? AND s.status IN ('APPROVED', 'REJECTED')
            ORDER BY s.decided_at DESC, s.id DESC LIMIT ? OFFSET ?
            """,
            (self.tenant_id, *sorted(types), actor_value.user_id, bounded_limit, bounded_offset),
        ).fetchall()
        tasks = [
            {
                "task_key": str(row["task_key"]),
                "approval_type": str(row["approval_type"]),
                "label": APPROVAL_TYPE_REGISTRY[str(row["approval_type"])].ui_label,
                "routing_status": str(row["routing_status"]),
                "decision": str(row["decision"]),
                "decided_at": str(row["decided_at"]),
                "scope": {"client_id": int(row["client_id"] or 0) or None, "site_id": int(row["site_id"] or 0) or None},
                "due_at": str(row["sla_due_at"]),
            }
            for row in rows
        ]
        return {"tasks": tasks, "next_offset": bounded_offset + len(tasks) if len(tasks) == bounded_limit else None}

    def _leave_projection(self, task: Mapping[str, object]) -> dict:
        leave = self.conn.execute(
            """
            SELECT lr.*, e.tenant_id AS employee_tenant_id
            FROM leave_requests lr
            JOIN employees e ON e.id = lr.employee_id
            WHERE e.tenant_id = ? AND lr.approval_reference = ?
            LIMIT 1
            """,
            (self.tenant_id, str(task["domain_reference"])),
        ).fetchone()
        if not leave:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Izin Tidak Masuk tidak ditemukan.", 404
            )
        row = dict(leave)
        domain_revision = int(row.get("approval_revision") or 0)
        if domain_revision < 1:
            raise ApprovalRoutingError(
                "approval_domain_unavailable", "Revision Izin Tidak Masuk tidak tersedia.", 503
            )
        projection = self._base_projection(
            task,
            owner="leave",
            label="Izin Tidak Masuk",
            domain_status=str(row.get("status") or "").lower(),
            domain_revision=domain_revision,
            client_id=int(row.get("client_id_snapshot") or row.get("client_id") or 0)
            or None,
            site_id=int(row.get("site_id_snapshot") or row.get("site_id") or 0) or None,
            date_from=str(row.get("date_from") or ""),
            date_to=str(row.get("date_to") or ""),
            summary={
                "request_kind": str(row.get("request_kind") or row.get("leave_type") or "").lower(),
                "coverage_linked": self._leave_has_coverage_link(int(row["id"])),
            },
        )
        if projection["route_context"] == "after_coordinator":
            projection["coordinator_bundle"] = self._coordinator_bundle(
                leave_request_id=int(row["id"]),
                task=task,
            )
        return projection

    def _coordinator_bundle(
        self,
        *,
        leave_request_id: int,
        task: Mapping[str, object],
    ) -> dict:
        link = self.conn.execute(
            """
            SELECT l.status, l.revision, l.duty_date, l.candidate_checksum,
                   l.consent_method, l.consent_recorded_at, l.route_key_snapshot,
                   c.status AS coverage_status, c.revision AS coverage_revision,
                   c.case_key
            FROM leave_duty_coverage_links l
            LEFT JOIN duty_coverage_cases c
              ON c.id = l.duty_coverage_case_id AND c.tenant_id = l.tenant_id
            WHERE l.tenant_id = ? AND l.leave_request_id = ?
              AND l.approval_instance_id = ?
            LIMIT 1
            """,
            (self.tenant_id, leave_request_id, int(task["id"])),
        ).fetchone()
        if not link:
            raise ApprovalRoutingError(
                "approval_domain_unavailable",
                "Bundle Kepala Regu tidak tersedia untuk task ini.",
                503,
            )
        row = dict(link)
        reason = self.conn.execute(
            """
            SELECT reason_code
            FROM leave_duty_coverage_link_events
            WHERE tenant_id = ?
              AND link_id = (
                SELECT id FROM leave_duty_coverage_links
                WHERE tenant_id = ? AND leave_request_id = ? AND approval_instance_id = ?
                LIMIT 1
              )
              AND event_type = 'COORDINATOR_ESCALATED_NO_REPLACEMENT'
            ORDER BY id DESC LIMIT 1
            """,
            (self.tenant_id, self.tenant_id, leave_request_id, int(task["id"])),
        ).fetchone()
        status = str(row["status"])
        return {
            "status": status,
            "revision": int(row["revision"]),
            "duty_date": str(row["duty_date"]),
            "route_key": str(row["route_key_snapshot"]),
            "replacement_selected": bool(row["candidate_checksum"]),
            "consent": {
                "recorded": bool(row["consent_method"] and row["consent_recorded_at"]),
                "method": str(row["consent_method"]) if row["consent_method"] else None,
                "recorded_at": str(row["consent_recorded_at"]) if row["consent_recorded_at"] else None,
            },
            "coverage": {
                "case_present": bool(row["case_key"]),
                "status": str(row["coverage_status"]) if row["coverage_status"] else None,
                "revision": int(row["coverage_revision"]) if row["coverage_revision"] is not None else None,
            },
            "escalation": {
                "active": status == "ESCALATED_NO_REPLACEMENT",
                "reason_code": str(reason["reason_code"]) if reason and reason["reason_code"] else None,
            },
            "guidance": self._coordinator_guidance(status),
        }

    @staticmethod
    def _coordinator_guidance(status: str) -> str:
        if status == "COORDINATED":
            return "Kepala Regu telah menyelesaikan koordinasi; tinjau Leave dan Penggantian sesuai owner masing-masing."
        if status == "ESCALATED_NO_REPLACEMENT":
            return "Kepala Regu mengeskalasi tanpa pengganti; follow-up operasional/Admin diperlukan. Leave tidak ditolak otomatis."
        if status == "INVALIDATED":
            return "Material request berubah; muat ulang dan gunakan alur baru bila task tersedia."
        return "Koordinasi Kepala Regu belum dapat digunakan untuk keputusan Supervisor."

    def _coverage_projection(self, task: Mapping[str, object]) -> dict:
        case = self.conn.execute(
            """
            SELECT case_key, mode, status, revision, client_id, site_id, duty_date,
                   replacement_employee_id
            FROM duty_coverage_cases
            WHERE tenant_id = ? AND case_key = ?
            LIMIT 1
            """,
            (self.tenant_id, str(task["domain_reference"])),
        ).fetchone()
        if not case:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Penggantian tidak ditemukan.", 404
            )
        row = dict(case)
        projection = self._base_projection(
            task,
            owner="duty_coverage",
            label="Penggantian",
            domain_status=str(row["status"]),
            domain_revision=int(row["revision"]),
            client_id=int(row["client_id"] or 0) or None,
            site_id=int(row["site_id"] or 0) or None,
            date_from=str(row["duty_date"]),
            date_to=str(row["duty_date"]),
            summary={
                "mode": str(row["mode"]),
                "replacement_selected": bool(row["replacement_employee_id"]),
            },
        )
        projection.update(
            {
                "case_key": str(row["case_key"]),
                "case_status": str(row["status"]),
                "duty_date": str(row["duty_date"]),
            }
        )
        return projection

    @staticmethod
    def _route_context(task: Mapping[str, object]) -> str:
        return (
            "after_coordinator"
            if any(step["step_type"] == "COORDINATOR" for step in task["steps"])
            else "direct"
        )

    def _base_projection(
        self,
        task: Mapping[str, object],
        *,
        owner: str,
        label: str,
        domain_status: str,
        domain_revision: int,
        client_id: int | None,
        site_id: int | None,
        date_from: str,
        date_to: str,
        summary: dict,
    ) -> dict:
        return {
            "task_key": task["task_key"],
            "approval_type": task["approval_type"],
            "owner": owner,
            "label": label,
            "routing_status": task["routing_status"],
            "routing_revision": int(task["revision"]),
            "domain_revision": domain_revision,
            "domain_status": domain_status,
            "scope": {"client_id": client_id, "site_id": site_id},
            "date_from": date_from,
            "date_to": date_to,
            "due_at": task["sla_due_at"],
            "route_context": self._route_context(task),
            "workflow": self._workflow_projection(task),
            "timeline": self._timeline(int(task["id"])),
            "action_available": task["routing_status"] == "ACTIVE",
            "summary": summary,
            "reload_safe": True,
        }

    def _workflow_projection(self, task: Mapping[str, object]) -> dict:
        event_types = {
            str(row["event_type"])
            for row in self.conn.execute(
                """
                SELECT event_type FROM approval_events
                WHERE tenant_id = ? AND instance_id = ?
                """,
                (self.tenant_id, int(task["id"])),
            ).fetchall()
        }
        return {
            "blocked": task["routing_status"] == "BLOCKED",
            "delegated": "approval.delegation.started" in event_types,
            "taken_over": "approval.takeover.completed" in event_types,
        }

    def _timeline(self, instance_id: int) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT e.event_type, e.created_at, s.sequence, s.step_type
            FROM approval_events e
            LEFT JOIN approval_steps s
              ON s.id = e.step_id AND s.tenant_id = e.tenant_id
            WHERE e.tenant_id = ? AND e.instance_id = ?
            ORDER BY e.id DESC
            LIMIT 25
            """,
            (self.tenant_id, instance_id),
        ).fetchall()
        return [
            {
                "event_type": str(row["event_type"]),
                "occurred_at": str(row["created_at"]),
                "step": {
                    "sequence": int(row["sequence"]) if row["sequence"] is not None else None,
                    "type": str(row["step_type"]) if row["step_type"] else None,
                },
            }
            for row in rows
        ]

    def _leave_has_coverage_link(self, leave_request_id: int) -> bool:
        row = self.conn.execute(
            """
            SELECT 1 FROM leave_duty_coverage_links
            WHERE tenant_id = ? AND leave_request_id = ?
              AND status NOT IN ('CANCELLED', 'INVALIDATED')
            LIMIT 1
            """,
            (self.tenant_id, leave_request_id),
        ).fetchone()
        return row is not None

    def _require_supervisor(self, actor: Mapping[str, object] | object):
        self.routing._require_enabled()
        actor_value = self.routing._actor(actor)
        if actor_value.role != "supervisor":
            raise ApprovalRoutingError(
                "approval_permission_denied",
                "Hanya Supervisor yang dapat mengakses inbox approval.",
                403,
            )
        self.routing._require_permission(actor_value, "approval.workspace.view")
        self.routing._require_permission(actor_value, "approval.routine.decide")
        return actor_value

    def _allowed_types(self, actor, *, approval_type: str | None) -> frozenset[str]:
        if approval_type is not None:
            requested = str(approval_type).strip()
            if requested not in self._ALLOWED_TYPES:
                raise ApprovalRoutingError(
                    "approval_task_not_found", "Filter approval tidak tersedia.", 404
                )
            candidates = frozenset({requested})
        else:
            candidates = self._ALLOWED_TYPES
        allowed = frozenset(
            item
            for item in candidates
            if APPROVAL_TYPE_REGISTRY[item].decision_permission in actor.permissions
        )
        if approval_type is not None and not allowed:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Filter approval tidak tersedia.", 404
            )
        return allowed

    def _routing_status(self, value: str | None) -> str:
        status = str(value or "ACTIVE").strip().upper()
        if status not in self._ALLOWED_ROUTING_STATUSES:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Status inbox Supervisor tidak valid.", 422
            )
        return status

    @staticmethod
    def _scope_value(value: int | None, *, field: str) -> int | None:
        if value is None or value == "":
            return None
        try:
            identifier = int(value)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", f"Filter {field} tidak valid.", 422
            ) from exc
        if identifier <= 0:
            raise ApprovalRoutingError(
                "approval_invalid_payload", f"Filter {field} tidak valid.", 422
            )
        return identifier

    @staticmethod
    def _sla_state(value: str | None) -> str:
        state = str(value or "ALL").strip().upper()
        if state not in {"ALL", "OVERDUE"}:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Filter SLA Supervisor tidak valid.", 422
            )
        return state

    def _limit(self, value: int) -> int:
        try:
            limit = int(value)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Limit inbox Supervisor tidak valid.", 422
            ) from exc
        if not 1 <= limit <= self._MAX_LIMIT:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Limit inbox Supervisor harus 1 sampai 100.", 422
            )
        return limit

    def _offset(self, value: int) -> int:
        try:
            offset = int(value)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Offset inbox Supervisor tidak valid.", 422
            ) from exc
        if not 0 <= offset <= self._MAX_OFFSET:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Offset inbox Supervisor tidak valid.", 422
            )
        return offset
