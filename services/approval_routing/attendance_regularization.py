from __future__ import annotations

import json
import sqlite3
from typing import Callable, Mapping

from .foundation import ApprovalRoutingError, ApprovalRoutingService, material_checksum


class AttendanceRegularizationApprovalAdapter:
    """Route Attendance correction decisions without owning Attendance events."""

    approval_type = "attendance_regularization"

    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=feature_enabled)

    def load(self, correction_key: str) -> dict:
        row = self.conn.execute(
            """
            SELECT * FROM attendance_correction_requests
            WHERE correction_key = ? AND tenant_id = ?
            LIMIT 1
            """,
            (str(correction_key), self.tenant_id),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Koreksi Kehadiran tidak ditemukan.", 404
            )
        return dict(row)

    @staticmethod
    def material(correction: Mapping[str, object]) -> dict:
        return {
            "correction_key": str(correction.get("correction_key") or ""),
            "employee_id": int(correction.get("employee_id") or 0) or None,
            "assignment_id": int(correction.get("assignment_id") or 0) or None,
            "client_id": int(correction.get("client_id") or 0) or None,
            "site_id": int(correction.get("site_id") or 0) or None,
            "work_date": str(correction.get("work_date") or ""),
            "correction_type": str(correction.get("correction_type") or ""),
            "status": str(correction.get("status") or ""),
            "before_checksum": material_checksum(str(correction.get("before_json") or "{}")),
            "after_checksum": material_checksum(str(correction.get("after_json") or "{}")),
            "reason_checksum": material_checksum(str(correction.get("reason") or "")),
        }

    def start(self, correction_key: str, *, actor: Mapping[str, object] | object) -> dict:
        correction = self.load(correction_key)
        if str(correction.get("status") or "").upper() != "PENDING":
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Hanya koreksi PENDING yang dapat dirutekan.", 409
            )
        return self.routing.create_instance(
            approval_type=self.approval_type,
            domain_reference=str(correction["correction_key"]),
            domain_status="PENDING",
            domain_revision=int(correction.get("approval_revision") or 1),
            material_payload=self.material(correction),
            on_date=str(correction["work_date"]),
            actor=actor,
            requester_user_id=int(correction.get("employee_user_id") or 0) or None,
            client_id=int(correction.get("client_id") or 0) or None,
            site_id=int(correction.get("site_id") or 0) or None,
        )

    def decide(
        self,
        task_key: str,
        *,
        decision: str,
        expected_routing_revision: int,
        expected_domain_revision: int,
        request_key: str,
        reason_code: str | None,
        note: str | None,
        actor: Mapping[str, object] | object,
        domain_command_factory: Callable[[dict], Callable[[sqlite3.Connection, str], Mapping[str, object]]],
    ) -> dict:
        task = self.routing.repository.task(task_key)
        if not task or task["approval_type"] != self.approval_type:
            raise ApprovalRoutingError("approval_task_not_found", "Task Koreksi Kehadiran tidak ditemukan.", 404)
        correction = self.load(str(task["domain_reference"]))
        return self.routing.decide(
            task_key,
            decision=decision,
            expected_routing_revision=expected_routing_revision,
            expected_domain_revision=expected_domain_revision,
            request_key=request_key,
            reason_code=reason_code,
            note=note,
            actor=actor,
            domain_command=domain_command_factory(correction),
        )
