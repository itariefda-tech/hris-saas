from __future__ import annotations

import json
import sqlite3
from typing import Callable, Mapping

from .foundation import ApprovalRoutingError, ApprovalRoutingService, material_checksum


class _EmployeeMovementApprovalAdapter:
    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool, approval_type: str):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.approval_type = approval_type
        self.routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=feature_enabled)

    def load(self, request_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM employee_movement_requests WHERE id = ? AND tenant_id = ? AND deleted_at IS NULL",
            (int(request_id), self.tenant_id),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError("approval_task_not_found", "Request karyawan tidak ditemukan.", 404)
        result = dict(row)
        is_rehire = str(result.get("movement_type") or "").upper() == "REHIRE"
        if is_rehire != (self.approval_type == "employee_rehire"):
            raise ApprovalRoutingError("approval_task_not_found", "Request karyawan tidak ditemukan.", 404)
        return result

    @staticmethod
    def material(request_row: Mapping[str, object]) -> dict:
        return {
            "request_id": int(request_row.get("id") or 0),
            "movement_number": str(request_row.get("movement_number") or ""),
            "movement_type": str(request_row.get("movement_type") or ""),
            "employee_id": int(request_row.get("employee_id") or 0),
            "effective_date": str(request_row.get("effective_date") or ""),
            "status": str(request_row.get("request_status") or ""),
            "before_checksum": material_checksum(str(request_row.get("before_snapshot_json") or "{}")),
            "after_checksum": material_checksum(str(request_row.get("after_snapshot_json") or "{}")),
            "conflict_checksum": material_checksum(str(request_row.get("conflict_check_json") or "{}")),
        }

    @staticmethod
    def _scope(request_row: Mapping[str, object]) -> tuple[int | None, int | None]:
        snapshot = request_row.get("after_snapshot_json") or "{}"
        try:
            after = json.loads(snapshot) if isinstance(snapshot, str) else dict(snapshot)
        except (TypeError, ValueError):
            after = {}
        assignment = after.get("assignment_payload") or {}
        return (
            int(assignment.get("client_id") or 0) or None,
            int(assignment.get("site_id") or 0) or None,
        )

    def start(self, request_id: int, *, actor: Mapping[str, object] | object) -> dict:
        request_row = self.load(request_id)
        if str(request_row.get("request_status") or "") != "PENDING_APPROVAL":
            raise ApprovalRoutingError("approval_domain_not_actionable", "Hanya request pending yang dapat dirutekan.", 409)
        client_id, site_id = self._scope(request_row)
        return self.routing.create_instance(
            approval_type=self.approval_type,
            domain_reference=str(request_row["movement_number"]),
            domain_status="PENDING_APPROVAL",
            domain_revision=int(request_row.get("approval_revision") or 1),
            material_payload=self.material(request_row),
            on_date=str(request_row["effective_date"]),
            actor=actor,
            requester_user_id=int(request_row.get("requested_by_user_id") or 0) or None,
            client_id=client_id,
            site_id=site_id,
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
            raise ApprovalRoutingError("approval_task_not_found", "Task karyawan tidak ditemukan.", 404)
        row = self.conn.execute(
            "SELECT id FROM employee_movement_requests WHERE movement_number = ? AND tenant_id = ? AND deleted_at IS NULL",
            (task["domain_reference"], self.tenant_id),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError("approval_task_not_found", "Request karyawan tidak ditemukan.", 404)
        return self.routing.decide(task_key, domain_command=domain_command_factory(self.load(int(row["id"]))), **kwargs)


class EmployeeMovementApprovalAdapter(_EmployeeMovementApprovalAdapter):
    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        super().__init__(conn, tenant_id, feature_enabled=feature_enabled, approval_type="employee_movement")


class EmployeeRehireApprovalAdapter(_EmployeeMovementApprovalAdapter):
    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        super().__init__(conn, tenant_id, feature_enabled=feature_enabled, approval_type="employee_rehire")
