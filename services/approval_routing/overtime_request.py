from __future__ import annotations

import sqlite3
from typing import Callable, Mapping

from .foundation import ApprovalRoutingError, ApprovalRoutingService, material_checksum


class OvertimeRequestApprovalAdapter:
    """Route submitted Overtime requests without owning calculations or period locks."""

    approval_type = "overtime_request"

    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=feature_enabled)

    def load(self, request_key: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM overtime_requests WHERE request_key = ? AND tenant_id = ?",
            (str(request_key), self.tenant_id),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError("approval_task_not_found", "Request Lembur tidak ditemukan.", 404)
        return dict(row)

    @staticmethod
    def material(request_row: Mapping[str, object]) -> dict:
        return {
            "request_key": str(request_row.get("request_key") or ""),
            "timesheet_id": int(request_row.get("timesheet_id") or 0),
            "timesheet_entry_id": int(request_row.get("timesheet_entry_id") or 0),
            "employee_id": int(request_row.get("employee_id") or 0) or None,
            "assignment_id": int(request_row.get("assignment_id") or 0) or None,
            "client_id": int(request_row.get("client_id") or 0) or None,
            "site_id": int(request_row.get("site_id") or 0) or None,
            "work_date": str(request_row.get("work_date") or ""),
            "requested_minutes": int(request_row.get("requested_minutes") or 0),
            "status": str(request_row.get("status") or ""),
            "reason_checksum": material_checksum(str(request_row.get("reason") or "")),
            "source_checksum": material_checksum(
                str(request_row.get("source_snapshot_json") or request_row.get("source_snapshot") or "{}")
            ),
        }

    def start(self, request_key: str, *, actor: Mapping[str, object] | object) -> dict:
        request_row = self.load(request_key)
        if str(request_row.get("status") or "").lower() != "submitted":
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Hanya Lembur submitted yang dapat dirutekan.", 409
            )
        policy = self.routing.resolve_policy(
            self.approval_type,
            on_date=str(request_row["work_date"]),
            client_id=int(request_row.get("client_id") or 0) or None,
            site_id=int(request_row.get("site_id") or 0) or None,
        )
        if not policy.get("resolved"):
            return {"routed": False, "route_key": "legacy_current", "reason": policy["reason"]}
        route_key = str(policy["route_key"])
        risk_rules = policy.get("risk_rules") or policy.get("risk_rules_json") or {}
        if isinstance(risk_rules, str):
            import json

            risk_rules = json.loads(risk_rules or "{}")
        threshold = int(risk_rules.get("high_risk_min_minutes") or 0)
        requested_minutes = int(request_row.get("requested_minutes") or 0)
        if route_key == "supervisor_then_admin" and (threshold < 1 or requested_minutes < threshold):
            raise ApprovalRoutingError(
                "approval_domain_not_actionable",
                "Policy high-risk Lembur tidak cocok dengan nilai request.",
                409,
            )
        if route_key == "supervisor_primary" and threshold and requested_minutes >= threshold:
            raise ApprovalRoutingError(
                "approval_domain_not_actionable",
                "Lembur high-risk wajib memakai route Supervisor lalu Admin.",
                409,
            )
        return self.routing.create_instance(
            approval_type=self.approval_type,
            domain_reference=str(request_row["request_key"]),
            domain_status="submitted",
            domain_revision=int(request_row.get("approval_revision") or 1),
            material_payload=self.material(request_row),
            on_date=str(request_row["work_date"]),
            actor=actor,
            requester_user_id=int(request_row.get("employee_user_id") or 0) or None,
            client_id=int(request_row.get("client_id") or 0) or None,
            site_id=int(request_row.get("site_id") or 0) or None,
        )

    def decide(
        self,
        task_key: str,
        *,
        domain_command_factory: Callable[[dict], Callable[[sqlite3.Connection, str], Mapping[str, object]]],
        **kwargs,
    ) -> dict:
        task = self.routing.repository.task(task_key)
        if not task or task["approval_type"] != self.approval_type:
            raise ApprovalRoutingError("approval_task_not_found", "Task Lembur tidak ditemukan.", 404)
        request_row = self.load(str(task["domain_reference"]))
        return self.routing.decide(
            task_key,
            domain_command=domain_command_factory(request_row),
            **kwargs,
        )
