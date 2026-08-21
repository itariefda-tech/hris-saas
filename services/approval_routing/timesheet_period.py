from __future__ import annotations

import sqlite3
from typing import Callable, Mapping

from .foundation import ApprovalRoutingError, ApprovalRoutingService, material_checksum


class TimesheetPeriodApprovalAdapter:
    """Route submitted Timesheets without taking ownership of approval locks."""

    approval_type = "timesheet_period"

    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=feature_enabled)

    def load(self, timesheet_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM timesheets WHERE id = ? AND tenant_id = ? AND is_active = 1",
            (int(timesheet_id), self.tenant_id),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError("approval_task_not_found", "Timesheet tidak ditemukan.", 404)
        return dict(row)

    @staticmethod
    def material(timesheet: Mapping[str, object]) -> dict:
        return {
            "timesheet_id": int(timesheet.get("id") or 0),
            "timesheet_key": str(timesheet.get("timesheet_key") or ""),
            "timesheet_version": int(timesheet.get("timesheet_version") or 0),
            "employee_id": int(timesheet.get("employee_id") or 0),
            "assignment_id": int(timesheet.get("assignment_id") or 0) or None,
            "client_id": int(timesheet.get("client_id") or 0) or None,
            "site_id": int(timesheet.get("site_id") or 0) or None,
            "period_start": str(timesheet.get("period_start") or ""),
            "period_end": str(timesheet.get("period_end") or ""),
            "status": str(timesheet.get("status") or ""),
            "source_checksum": material_checksum(str(timesheet.get("source_calculation_ids_json") or "[]")),
        }

    def start(self, timesheet_id: int, *, actor: Mapping[str, object] | object) -> dict:
        sheet = self.load(timesheet_id)
        if str(sheet.get("status") or "").lower() != "submitted":
            raise ApprovalRoutingError("approval_domain_not_actionable", "Hanya Timesheet submitted yang dapat dirutekan.", 409)
        return self.routing.create_instance(
            approval_type=self.approval_type,
            domain_reference=str(sheet["timesheet_key"]),
            domain_status="submitted",
            domain_revision=int(sheet.get("approval_revision") or 1),
            material_payload=self.material(sheet),
            on_date=str(sheet["period_end"]),
            actor=actor,
            requester_user_id=int(sheet.get("employee_user_id") or 0) or None,
            client_id=int(sheet.get("client_id") or 0) or None,
            site_id=int(sheet.get("site_id") or 0) or None,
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
            raise ApprovalRoutingError("approval_task_not_found", "Task Timesheet tidak ditemukan.", 404)
        row = self.conn.execute(
            "SELECT id FROM timesheets WHERE timesheet_key = ? AND tenant_id = ? AND is_active = 1",
            (task["domain_reference"], self.tenant_id),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError("approval_task_not_found", "Timesheet tidak ditemukan.", 404)
        return self.routing.decide(
            task_key,
            domain_command=domain_command_factory(self.load(int(row["id"]))),
            **kwargs,
        )
