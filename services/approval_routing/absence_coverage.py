from __future__ import annotations

from datetime import date, datetime, timezone
import json
from pathlib import Path
import re
import secrets
import sqlite3
from typing import Mapping

from services.duty_coverage import (
    DutyCoveragePlannedService,
    ensure_schema as ensure_duty_coverage_schema,
)

from .foundation import (
    ApprovalRoutingError,
    ApprovalRoutingService,
    ensure_schema as ensure_routing_schema,
    material_checksum,
)


_MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "20260817_approval_routing_phase3.sql"
)
_KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,199}$")
_COVERAGE_ABSENCE_KINDS = {
    "absence",
    "annual_leave",
    "sick_leave",
    "special_leave",
    "unpaid_leave",
    "permission",
    "izin",
    "sakit",
    "cuti",
}
def _now_ts() -> str:
    return datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0).isoformat(sep=" ")


def _new_key(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(18)}"


def _json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def _add_column(conn: sqlite3.Connection, table: str, name: str, declaration: str) -> None:
    columns = {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}
    if name not in columns:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {declaration}")


def ensure_phase3_schema(conn: sqlite3.Connection) -> None:
    """Apply Phase 3 additively without committing or creating active policy rows."""
    ensure_duty_coverage_schema(conn)
    ensure_routing_schema(conn)
    _add_column(conn, "leave_requests", "request_kind", "request_kind TEXT")
    _add_column(conn, "leave_requests", "approval_reference", "approval_reference TEXT")
    _add_column(
        conn,
        "leave_requests",
        "approval_revision",
        "approval_revision INTEGER NOT NULL DEFAULT 1",
    )
    conn.execute(
        """
        UPDATE leave_requests
        SET request_kind = CASE lower(COALESCE(leave_type, ''))
            WHEN 'izin_terlambat' THEN 'late_arrival'
            WHEN 'terlambat' THEN 'late_arrival'
            WHEN 'izin_pulang_cepat' THEN 'early_departure'
            WHEN 'pulang_cepat' THEN 'early_departure'
            ELSE lower(COALESCE(leave_type, 'permission'))
        END
        WHERE request_kind IS NULL OR trim(request_kind) = ''
        """
    )
    conn.execute(
        "UPDATE leave_requests SET approval_revision = 1 WHERE approval_revision IS NULL OR approval_revision < 1"
    )
    conn.executescript(_MIGRATION_PATH.read_text(encoding="utf-8"))
    conn.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_leave_approval_reference "
        "ON leave_requests(approval_reference) WHERE approval_reference IS NOT NULL"
    )


class LeaveAbsenceApprovalAdapter:
    """Leave owner adapter used by routing; it never writes Duty Coverage state."""

    def __init__(self, conn: sqlite3.Connection, tenant_id: int):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)

    def load(self, leave_request_id: int) -> dict:
        row = self.conn.execute(
            """
            SELECT lr.*, e.tenant_id AS employee_tenant_id
            FROM leave_requests lr
            JOIN employees e ON e.id = lr.employee_id
            WHERE lr.id = ? AND e.tenant_id = ?
            LIMIT 1
            """,
            (int(leave_request_id), self.tenant_id),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Pengajuan Leave tidak ditemukan.", 404
            )
        return dict(row)

    @staticmethod
    def material(leave: Mapping[str, object]) -> dict:
        return {
            "employee_id": int(leave.get("employee_id") or 0),
            "employee_user_id": int(leave.get("employee_user_id") or 0) or None,
            "assignment_id": int(leave.get("assignment_id") or 0) or None,
            "client_id": int(
                leave.get("client_id_snapshot") or leave.get("client_id") or 0
            )
            or None,
            "site_id": int(leave.get("site_id_snapshot") or leave.get("site_id") or 0)
            or None,
            "request_kind": str(
                leave.get("request_kind") or leave.get("leave_type") or ""
            ).lower(),
            "date_from": str(leave.get("date_from") or ""),
            "date_to": str(leave.get("date_to") or ""),
            "reason_checksum": material_checksum(str(leave.get("reason") or "")),
            "status": str(leave.get("status") or "").lower(),
        }

    def prepare_reference(self, leave_request_id: int) -> dict:
        leave = self.load(leave_request_id)
        if not leave.get("approval_reference"):
            reference = _new_key("leave")
            updated = self.conn.execute(
                """
                UPDATE leave_requests SET approval_reference = ?, updated_at = ?
                WHERE id = ? AND approval_reference IS NULL
                """,
                (reference, _now_ts(), int(leave_request_id)),
            )
            if updated.rowcount != 1:
                leave = self.load(leave_request_id)
            else:
                leave["approval_reference"] = reference
        return self.load(leave_request_id)

    def decision_command(
        self,
        leave_request_id: int,
        *,
        expected_revision: int,
        actor: Mapping[str, object] | object,
        note: str | None = None,
    ):
        actor_get = actor.get if isinstance(actor, Mapping) else lambda key, default=None: getattr(actor, key, default)
        actor_id = int(actor_get("user_id", None) or actor_get("id", None) or 0)
        actor_role = str(actor_get("role", "") or "").strip().lower()
        user = self.conn.execute(
            "SELECT email, tenant_id, is_active, role FROM users WHERE id = ?", (actor_id,)
        ).fetchone()
        if (
            not user
            or int(user["tenant_id"] or 0) != self.tenant_id
            or int(user["is_active"] or 0) != 1
            or str(user["role"] or "").lower() != actor_role
        ):
            raise ApprovalRoutingError(
                "approval_tenant_scope_denied", "Actor Leave tidak tersedia.", 403
            )

        def command(_conn: sqlite3.Connection, decision: str) -> dict:
            target = "approved" if decision == "APPROVE" else "rejected"
            now = _now_ts()
            cursor = self.conn.execute(
                """
                UPDATE leave_requests
                SET status = ?, approver_email = ?, approved_by_id = ?,
                    approved_by_role = ?, approved_at = ?, note = ?,
                    approval_revision = approval_revision + 1, updated_at = ?
                WHERE id = ? AND status = 'pending' AND approval_revision = ?
                  AND employee_id IN (SELECT id FROM employees WHERE tenant_id = ?)
                """,
                (
                    target,
                    user["email"],
                    actor_id,
                    actor_role,
                    now,
                    str(note or "").strip()[:500] or None,
                    now,
                    int(leave_request_id),
                    int(expected_revision),
                    self.tenant_id,
                ),
            )
            if cursor.rowcount != 1:
                raise ApprovalRoutingError(
                    "approval_stale_revision",
                    "Pengajuan Leave telah berubah. Muat ulang sebelum memutuskan.",
                    409,
                )
            updated = self.load(leave_request_id)
            return {
                "committed": True,
                "domain_status": target,
                "domain_revision": int(updated["approval_revision"]),
                "material_checksum": material_checksum(self.material(updated)),
            }

        return command


class DutyCoveragePlannedApprovalAdapter:
    """Routes planned Coverage decisions without owning case or Roster state."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        feature_enabled: bool,
        identity_secret: str,
    ):
        from services.duty_coverage import DutyCoveragePlannedService

        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=feature_enabled)
        self.planned = DutyCoveragePlannedService(
            conn, tenant_id, identity_secret=identity_secret
        )

    @staticmethod
    def material(case: Mapping[str, object]) -> dict:
        return {
            "case_key": str(case.get("case_key") or ""),
            "mode": str(case.get("mode") or ""),
            "status": str(case.get("status") or ""),
            "duty_date": str(case.get("duty_date") or ""),
            "site_id": int(case.get("site_id") or 0),
            "client_id": int(case.get("client_id") or 0),
            "absent_employee_id": int(case.get("absent_employee_id") or 0),
            "replacement_employee_id": int(case.get("replacement_employee_id") or 0),
            "original_roster_id": int(case.get("original_roster_id") or 0),
        }

    def start(self, case_key: str, *, actor: Mapping[str, object] | object) -> dict:
        case = self.planned._planned_case(case_key)
        result = self.routing.create_instance(
            approval_type="duty_coverage_planned",
            domain_reference=str(case["case_key"]),
            domain_status=str(case["status"]),
            domain_revision=int(case["revision"]),
            material_payload=self.material(case),
            on_date=str(case["duty_date"]),
            actor=actor,
            requester_user_id=int(case.get("absent_employee_user_id") or 0) or None,
            client_id=int(case.get("client_id") or 0) or None,
            site_id=int(case.get("site_id") or 0) or None,
        )
        if result.get("routed") and not result.get("replayed"):
            task = result["task"]
            self._enqueue(
                case,
                event_key=f"approval-routing:{task['task_key']}:assigned",
                recipients=[int(task["steps"][0]["assigned_user_id"])],
                title="Penggantian menunggu keputusan",
                message="Task Penggantian terjadwal menunggu keputusan Anda.",
            )
        return result

    def list_for_supervisor(self, *, actor: Mapping[str, object] | object) -> list[dict]:
        actor_value = self._require_supervisor(actor)
        rows = self.conn.execute(
            """
            SELECT i.task_key
            FROM approval_instances i
            JOIN approval_steps s ON s.instance_id = i.id AND s.tenant_id = i.tenant_id
            WHERE i.tenant_id = ? AND i.approval_type = 'duty_coverage_planned'
              AND i.routing_status IN ('ACTIVE', 'BLOCKED')
              AND s.sequence = i.current_step_sequence AND s.status = 'PENDING'
              AND s.assigned_user_id = ?
            ORDER BY i.sla_due_at, i.created_at, i.id
            """,
            (self.tenant_id, actor_value.user_id),
        ).fetchall()
        return [self.detail_for_supervisor(str(row["task_key"]), actor=actor_value) for row in rows]

    def detail_for_supervisor(
        self, task_key: str, *, actor: Mapping[str, object] | object
    ) -> dict:
        actor_value = self._require_supervisor(actor)
        task = self.routing.repository.task(task_key)
        if (
            not task
            or task["approval_type"] != "duty_coverage_planned"
            or not any(
                step["status"] == "PENDING"
                and int(step["assigned_user_id"] or 0) == actor_value.user_id
                for step in task["steps"]
            )
        ):
            raise ApprovalRoutingError("approval_task_not_found", "Task Penggantian tidak ditemukan.", 404)
        case = self.planned._planned_case(str(task["domain_reference"]))
        return {
            "task_key": task["task_key"],
            "approval_type": "duty_coverage_planned",
            "label": "Penggantian",
            "routing_status": task["routing_status"],
            "routing_revision": task["revision"],
            "domain_revision": case["revision"],
            "scope": {"client_id": case["client_id"], "site_id": case["site_id"]},
            "duty_date": case["duty_date"],
            "case_key": case["case_key"],
            "case_status": case["status"],
            "due_at": task["sla_due_at"],
            "action_available": str(case["status"]) == "PENDING_APPROVAL",
            "reload_safe": True,
        }

    def decide(
        self,
        task_key: str,
        *,
        decision: str,
        expected_routing_revision: int,
        expected_domain_revision: int,
        request_key: str,
        actor: Mapping[str, object] | object,
        reason_code: str | None = None,
        note: str | None = None,
    ) -> dict:
        task = self.routing.repository.task(task_key)
        if not task or task["approval_type"] != "duty_coverage_planned":
            raise ApprovalRoutingError("approval_task_not_found", "Task Penggantian tidak ditemukan.", 404)
        self._require_decision_actor(task, actor)
        case_key = str(task["domain_reference"])

        def command(_conn: sqlite3.Connection, routing_decision: str) -> dict:
            payload = {
                "command": "approve" if routing_decision == "APPROVE" else "reject",
                "expected_revision": expected_domain_revision,
                "request_key": request_key,
            }
            if routing_decision == "REJECT":
                payload["reason_note"] = note or reason_code or "Rejected by approval routing."
            try:
                result = self.planned.decide(
                    case_key,
                    payload,
                    actor_user_id=self.routing._actor(actor).user_id,
                    actor_role=self.routing._actor(actor).role,
                )
            except Exception as exc:
                if hasattr(exc, "code"):
                    raise ApprovalRoutingError(exc.code, str(exc), getattr(exc, "http_status", 409)) from exc
                raise
            case = result["case"]
            return {
                "committed": True,
                "domain_status": str(case["status"]),
                "domain_revision": int(case["revision"]),
                "material_checksum": material_checksum(self.material(case)),
            }

        result = self.routing.decide(
            task_key,
            decision=decision,
            expected_routing_revision=expected_routing_revision,
            expected_domain_revision=expected_domain_revision,
            request_key=request_key,
            actor=actor,
            reason_code=reason_code,
            note=note,
            domain_command=command,
        )
        if not result.get("replayed"):
            case = self.planned._planned_case(case_key)
            self.routing.check_consistency(
                task_key,
                domain_status=str(case["status"]),
                domain_revision=int(case["revision"]),
                material_checksum_value=material_checksum(self.material(case)),
            )
            self._enqueue(
                case,
                event_key=f"approval-routing:{task_key}:completed",
                recipients=[int(case.get("created_by_user_id") or 0)],
                title="Keputusan Penggantian telah dicatat",
                message="Keputusan planned Penggantian telah diproses.",
            )
        return result

    def _require_supervisor(self, actor: Mapping[str, object] | object):
        actor_value = self.routing._actor(actor)
        if actor_value.role != "supervisor":
            raise ApprovalRoutingError(
                "approval_permission_denied",
                "Hanya Supervisor yang dapat mengakses task Penggantian.",
                403,
            )
        self.routing._require_permission(actor_value, "approval.workspace.view")
        self.routing._require_permission(actor_value, "approval.routine.decide")
        self.routing._require_permission(actor_value, "duty_coverage.approve")
        return actor_value

    def _require_decision_actor(
        self, task: Mapping[str, object], actor: Mapping[str, object] | object
    ):
        actor_value = self.routing._actor(actor)
        self.routing._require_permission(actor_value, "approval.routine.decide")
        self.routing._require_permission(actor_value, "duty_coverage.approve")
        current_step = next(
            (
                step
                for step in task["steps"]
                if int(step["sequence"]) == int(task["current_step_sequence"])
            ),
            None,
        )
        expected_roles = {
            "SUPERVISOR": {"supervisor"},
            "ADMIN": {"hr_superadmin", "manager_operational", "admin_asistent"},
        }
        if (
            not current_step
            or actor_value.role not in expected_roles.get(current_step["step_type"], set())
        ):
            raise ApprovalRoutingError(
                "approval_permission_denied",
                "Persona actor tidak cocok dengan step Penggantian saat ini.",
                403,
            )
        return actor_value

    def _enqueue(
        self,
        case: Mapping[str, object],
        *,
        event_key: str,
        recipients: list[int],
        title: str,
        message: str,
    ) -> None:
        from services.duty_coverage import DutyCoverageNotificationOutboxService

        DutyCoverageNotificationOutboxService(self.conn, self.tenant_id).enqueue(
            case_id=int(case["id"]),
            event_key=event_key,
            recipients=recipients,
            title=title,
            message=message,
        )


class CoordinatorResponsibilityService:
    """Contextual responsibility: the coordinator remains an Employee user."""

    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.routing = ApprovalRoutingService(
            conn, tenant_id, feature_enabled=feature_enabled
        )

    def create(self, payload: Mapping[str, object], *, actor: Mapping[str, object] | object) -> dict:
        if not self.routing.feature_enabled:
            raise ApprovalRoutingError(
                "approval_feature_disabled", "Approval Routing belum diaktifkan.", 404
            )
        actor_value = self.routing._actor(actor)
        self.routing._require_admin_actor(actor_value)
        self.routing._require_permission(actor_value, "approval.routing.manage")
        scope_type = str(payload.get("scope_type") or "").strip().upper()
        if scope_type not in {"SITE", "CLIENT"}:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Scope Kepala Regu harus SITE atau CLIENT.", 422
            )
        try:
            scope_id = int(payload.get("scope_id") or 0)
            employee_id = int(payload.get("employee_id") or 0)
            user_id = int(payload.get("user_id") or 0)
            assignment_id = int(payload.get("assignment_id") or 0)
            effective_from = date.fromisoformat(str(payload.get("effective_from") or "")).isoformat()
            effective_to = (
                date.fromisoformat(str(payload.get("effective_to"))).isoformat()
                if payload.get("effective_to")
                else None
            )
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Data responsibility Kepala Regu tidak valid.", 422
            ) from exc
        if effective_to and effective_to < effective_from:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Periode responsibility tidak valid.", 422
            )
        scope_table = "sites" if scope_type == "SITE" else "clients"
        scope = self.conn.execute(
            f"SELECT tenant_id FROM {scope_table} WHERE id = ?", (scope_id,)
        ).fetchone()
        identity = self.conn.execute(
            """
            SELECT e.id AS employee_id, e.tenant_id AS employee_tenant_id,
                   lower(e.email) AS employee_email, u.id AS user_id,
                   u.tenant_id AS user_tenant_id, u.role, u.is_active,
                   lower(u.email) AS user_email, a.id AS assignment_id,
                   a.client_id, a.site_id, a.start_date, a.end_date, a.status
            FROM employees e
            JOIN users u ON u.id = ?
            JOIN assignments a ON a.id = ?
                AND a.employee_id = e.id
                AND a.employee_user_id = u.id
            WHERE e.id = ?
            """,
            (user_id, assignment_id, employee_id),
        ).fetchone()
        scope_matches = bool(
            identity
            and (
                (scope_type == "SITE" and int(identity["site_id"] or 0) == scope_id)
                or (scope_type == "CLIENT" and int(identity["client_id"] or 0) == scope_id)
            )
        )
        if (
            not scope
            or int(scope["tenant_id"] or 0) != self.tenant_id
            or not identity
            or int(identity["employee_tenant_id"] or 0) != self.tenant_id
            or int(identity["user_tenant_id"] or 0) != self.tenant_id
            or str(identity["role"] or "").lower() != "employee"
            or int(identity["is_active"] or 0) != 1
            or str(identity["status"] or "").upper() != "ACTIVE"
            or str(identity["start_date"] or "") > effective_from
            or (identity["end_date"] and str(identity["end_date"]) < effective_from)
            or not scope_matches
        ):
            raise ApprovalRoutingError(
                "approval_assignment_required",
                "Employee, user, Assignment, scope, atau periode Kepala Regu tidak cocok.",
                409,
            )
        overlap_to = effective_to or "9999-12-31"
        overlap = self.conn.execute(
            """
            SELECT id FROM duty_coverage_coordinator_assignments
            WHERE tenant_id = ? AND scope_type = ? AND scope_id = ?
              AND status = 'ACTIVE' AND effective_from <= ?
              AND COALESCE(effective_to, '9999-12-31') >= ?
            LIMIT 1
            """,
            (self.tenant_id, scope_type, scope_id, overlap_to, effective_from),
        ).fetchone()
        if overlap:
            raise ApprovalRoutingError(
                "approval_assignment_ambiguous",
                "Responsibility Kepala Regu aktif overlap pada scope yang sama.",
                409,
            )
        now = _now_ts()
        key = _new_key("dcr")
        self.conn.execute(
            """
            INSERT INTO duty_coverage_coordinator_assignments(
              responsibility_key, tenant_id, scope_type, scope_id, employee_id,
              user_id, assignment_id, effective_from, effective_to, status,
              created_by_user_id, created_at, updated_by_user_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?)
            """,
            (
                key,
                self.tenant_id,
                scope_type,
                scope_id,
                employee_id,
                user_id,
                assignment_id,
                effective_from,
                effective_to,
                actor_value.user_id,
                now,
                actor_value.user_id,
                now,
            ),
        )
        return self.get(key)

    def get(self, responsibility_key: str) -> dict:
        row = self.conn.execute(
            "SELECT * FROM duty_coverage_coordinator_assignments WHERE tenant_id = ? AND responsibility_key = ?",
            (self.tenant_id, responsibility_key),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Responsibility Kepala Regu tidak ditemukan.", 404
            )
        return dict(row)

    def revoke(
        self,
        responsibility_key: str,
        *,
        reason: object,
        actor: Mapping[str, object] | object,
    ) -> dict:
        actor_value = self.routing._actor(actor)
        self.routing._require_admin_actor(actor_value)
        self.routing._require_permission(actor_value, "approval.routing.manage")
        clean_reason = str(reason or "").strip()
        if not clean_reason:
            raise ApprovalRoutingError(
                "approval_reason_required", "Alasan revoke wajib diisi.", 422
            )
        if len(clean_reason) > 500:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Alasan revoke maksimal 500 karakter.", 422
            )
        current = self.get(responsibility_key)
        if str(current["status"]) != "ACTIVE":
            raise ApprovalRoutingError(
                "approval_stale_revision",
                "Responsibility Kepala Regu sudah tidak aktif.",
                409,
            )
        now = _now_ts()
        updated = self.conn.execute(
            """
            UPDATE duty_coverage_coordinator_assignments
            SET status = 'REVOKED', ended_by_user_id = ?, ended_at = ?,
                end_reason = ?, updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND responsibility_key = ? AND status = 'ACTIVE'
            """,
            (
                actor_value.user_id,
                now,
                clean_reason,
                actor_value.user_id,
                now,
                self.tenant_id,
                responsibility_key,
            ),
        )
        if updated.rowcount != 1:
            raise ApprovalRoutingError(
                "approval_stale_revision",
                "Responsibility Kepala Regu telah berubah.",
                409,
            )
        return self.get(responsibility_key)

    def resolve(self, *, site_id: int, client_id: int, on_date: str) -> dict:
        for scope_type, scope_id in (("SITE", int(site_id)), ("CLIENT", int(client_id))):
            rows = self.conn.execute(
                """
                SELECT r.* FROM duty_coverage_coordinator_assignments r
                JOIN users u ON u.id = r.user_id AND u.tenant_id = r.tenant_id AND u.is_active = 1
                JOIN assignments a ON a.id = r.assignment_id
                    AND a.employee_id = r.employee_id
                    AND a.employee_user_id = r.user_id
                WHERE r.tenant_id = ? AND r.scope_type = ? AND r.scope_id = ?
                  AND r.status = 'ACTIVE' AND r.effective_from <= ?
                  AND (r.effective_to IS NULL OR r.effective_to >= ?)
                  AND upper(a.status) = 'ACTIVE' AND a.start_date <= ?
                  AND (a.end_date IS NULL OR a.end_date >= ?)
                ORDER BY r.id
                """,
                (self.tenant_id, scope_type, scope_id, on_date, on_date, on_date, on_date),
            ).fetchall()
            if len(rows) > 1:
                raise ApprovalRoutingError(
                    "approval_assignment_ambiguous", "Responsibility Kepala Regu ambigu.", 409
                )
            if rows:
                return dict(rows[0])
        raise ApprovalRoutingError(
            "approval_assignment_required",
            "Responsibility Kepala Regu aktif belum tersedia untuk scope dan tanggal ini.",
            409,
        )


class AbsenceCoverageRoutingService:
    """Atomic coordinator orchestration over separate Leave and Coverage owners."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        feature_enabled: bool,
        identity_secret: str,
    ):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.feature_enabled = bool(feature_enabled)
        self.identity_secret = str(identity_secret or "")
        self.leave = LeaveAbsenceApprovalAdapter(conn, tenant_id)
        self.routing = ApprovalRoutingService(
            conn, tenant_id, feature_enabled=feature_enabled
        )
        self.responsibilities = CoordinatorResponsibilityService(
            conn, tenant_id, feature_enabled=feature_enabled
        )
        self.coverage = DutyCoveragePlannedService(
            conn, tenant_id, identity_secret=self.identity_secret
        )

    @staticmethod
    def _request_key(value: object) -> str:
        key = str(value or "").strip()
        if not _KEY_PATTERN.fullmatch(key):
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Request key Phase 3 tidak valid.", 422
            )
        return key

    def _coverage_context(self, leave: Mapping[str, object]) -> dict:
        kind = str(leave.get("request_kind") or leave.get("leave_type") or "").lower()
        site_id = int(leave.get("site_id_snapshot") or leave.get("site_id") or 0)
        client_id = int(leave.get("client_id_snapshot") or leave.get("client_id") or 0)
        duty_date = str(leave.get("date_from") or "")
        if not site_id or not client_id:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Snapshot client/site Leave belum lengkap.", 422
            )
        scheduled = self.conn.execute(
            """
            SELECT id FROM employee_rosters
            WHERE tenant_id = ? AND employee_id = ? AND site_id = ?
              AND roster_date = ? AND status = 'scheduled'
            ORDER BY id LIMIT 2
            """,
            (self.tenant_id, int(leave["employee_id"]), site_id, duty_date),
        ).fetchall()
        if len(scheduled) > 1:
            raise ApprovalRoutingError(
                "approval_domain_unavailable", "Roster scheduled Leave ambigu; routing dihentikan.", 409
            )
        return {
            "coverage_required": kind in _COVERAGE_ABSENCE_KINDS and len(scheduled) == 1,
            "request_kind": kind,
            "site_id": site_id,
            "client_id": client_id,
            "duty_date": duty_date,
            "roster_id": int(scheduled[0]["id"]) if scheduled else None,
        }

    def start(
        self,
        leave_request_id: int,
        *,
        request_key: str,
        actor: Mapping[str, object] | object,
    ) -> dict:
        key = self._request_key(request_key)
        if not self.feature_enabled:
            return {"routed": False, "route_key": "legacy_current", "reason": "feature_disabled"}
        actor_value = self.routing._actor(actor)
        leave = self.leave.load(leave_request_id)
        if str(leave.get("status") or "").lower() != "pending":
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Hanya Leave pending yang dapat dirutekan.", 409
            )
        context = self._coverage_context(leave)
        policy = self.routing.resolve_policy(
            "leave_absence",
            on_date=context["duty_date"],
            site_id=context["site_id"],
            client_id=context["client_id"],
        )
        if not policy.get("resolved"):
            return {"routed": False, "route_key": "legacy_current", "reason": policy.get("reason")}
        if str(policy["route_key"]) not in {
            "coordinator_primary",
            "coordinator_or_admin",
            "coordinator_then_supervisor",
            "coordinator_then_admin",
            "coordinator_then_supervisor_then_admin",
        }:
            return {
                "routed": False,
                "route_key": policy["route_key"],
                "reason": "route_without_coordinator",
            }
        try:
            coordinator = self.responsibilities.resolve(
                site_id=context["site_id"],
                client_id=context["client_id"],
                on_date=context["duty_date"],
            )
        except ApprovalRoutingError as error:
            if (
                str(policy["route_key"]) != "coordinator_or_admin"
                or error.code != "approval_assignment_required"
            ):
                raise
            return DirectLeaveSupervisorApprovalAdapter(
                self.conn, self.tenant_id, feature_enabled=True
            ).start(leave_request_id, actor=actor)
        if (
            str(policy["route_key"]) == "coordinator_or_admin"
            and int(coordinator["user_id"])
            == int(leave.get("employee_user_id") or 0)
        ):
            return DirectLeaveSupervisorApprovalAdapter(
                self.conn, self.tenant_id, feature_enabled=True
            ).start(leave_request_id, actor=actor)
        existing = self.conn.execute(
            """
            SELECT l.*, i.task_key FROM leave_duty_coverage_links l
            JOIN approval_instances i ON i.id = l.approval_instance_id
            WHERE l.tenant_id = ? AND l.leave_request_id = ? AND l.duty_date = ?
              AND l.status IN ('PENDING_COORDINATOR', 'COORDINATED', 'ESCALATED_NO_REPLACEMENT')
            LIMIT 1
            """,
            (self.tenant_id, int(leave_request_id), context["duty_date"]),
        ).fetchone()
        if existing:
            return {"routed": True, "replayed": True, **self.detail(existing["link_key"])}
        savepoint = f"absence_coverage_start_{secrets.token_hex(6)}"
        self.conn.execute(f"SAVEPOINT {savepoint}")
        try:
            leave = self.leave.prepare_reference(leave_request_id)
            leave_material = self.leave.material(leave)
            leave_checksum = material_checksum(leave_material)
            case_id = None
            if context["coverage_required"]:
                coverage_result = self.coverage.create_from_leave(
                    {
                        "leave_request_id": int(leave_request_id),
                        "duty_date": context["duty_date"],
                        "request_key": f"{key}.coverage",
                        "reason_note": "Dibuat atomik dari approval izin tidak masuk.",
                    },
                    actor_user_id=actor_value.user_id,
                    actor_role=actor_value.role,
                )
                case_id = int(coverage_result["case"]["id"])
            routed = self.routing.create_instance(
                approval_type="leave_absence",
                domain_reference=str(leave["approval_reference"]),
                domain_status="pending",
                domain_revision=int(leave["approval_revision"]),
                material_payload=leave_material,
                on_date=context["duty_date"],
                actor=actor,
                requester_user_id=int(leave.get("employee_user_id") or 0) or None,
                client_id=context["client_id"],
                site_id=context["site_id"],
                coordinator_user_id=int(coordinator["user_id"]),
            )
            if not routed.get("routed") or not routed.get("task"):
                raise ApprovalRoutingError(
                    "approval_domain_unavailable", "Routing instance gagal dibuat.", 503
                )
            task = routed["task"]
            link_key = _new_key("ldc")
            now = _now_ts()
            cursor = self.conn.execute(
                """
                INSERT INTO leave_duty_coverage_links(
                  link_key, tenant_id, leave_request_id, duty_date,
                  duty_coverage_case_id, approval_instance_id,
                  approval_reference_snapshot, leave_revision_snapshot,
                  leave_material_checksum, policy_key_snapshot,
                  policy_version_snapshot, route_key_snapshot,
                  coordinator_responsibility_id, coordinator_user_id,
                  status, created_by_user_id, created_at, updated_by_user_id, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                          'PENDING_COORDINATOR', ?, ?, ?, ?)
                """,
                (
                    link_key,
                    self.tenant_id,
                    int(leave_request_id),
                    context["duty_date"],
                    case_id,
                    int(task["id"]),
                    leave["approval_reference"],
                    int(leave["approval_revision"]),
                    leave_checksum,
                    task["policy_key_snapshot"],
                    int(task["policy_version"]),
                    task["route_key"],
                    int(coordinator["id"]),
                    int(coordinator["user_id"]),
                    actor_value.user_id,
                    now,
                    actor_value.user_id,
                    now,
                ),
            )
            link_id = int(cursor.lastrowid)
            result = {
                "routed": True,
                "replayed": False,
                "link_key": link_key,
                "task_key": task["task_key"],
                "coverage_required": context["coverage_required"],
                "case_key": coverage_result["case"]["case_key"] if case_id else None,
            }
            self._append_event(
                link_id,
                event_type="LINK_CREATED",
                from_status=None,
                to_status="PENDING_COORDINATOR",
                actor=actor_value,
                request_key=key,
                payload_checksum=material_checksum(
                    {"leave_request_id": int(leave_request_id), "duty_date": context["duty_date"]}
                ),
                result=result,
                details={
                    "coverage_required": context["coverage_required"],
                    "owner_commands": ["leave.snapshot", "duty_coverage.create"] if case_id else ["leave.snapshot"],
                },
            )
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            return result
        except Exception:
            self.conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            raise

    def candidates(self, link_key: str, *, actor: Mapping[str, object] | object, query: str = "") -> dict:
        link, _task, actor_value = self._authorized(link_key, actor)
        if not link.get("duty_coverage_case_id"):
            return {"coverage_required": False, "candidates": [], "read_only": True}
        case = self.conn.execute(
            "SELECT case_key FROM duty_coverage_cases WHERE tenant_id = ? AND id = ?",
            (self.tenant_id, int(link["duty_coverage_case_id"])),
        ).fetchone()
        if not case:
            raise ApprovalRoutingError(
                "approval_domain_unavailable", "Linked Duty Coverage tidak tersedia.", 503
            )
        result = self.coverage.preview_service.preview(case["case_key"], query=query)
        result["coordinator_user_id"] = actor_value.user_id
        result["coverage_required"] = True
        return result

    def list_for_coordinator(self, *, actor: Mapping[str, object] | object) -> list[dict]:
        actor_value = self.routing._actor(actor)
        rows = self.conn.execute(
            """
            SELECT link_key FROM leave_duty_coverage_links
            WHERE tenant_id = ? AND coordinator_user_id = ?
              AND status = 'PENDING_COORDINATOR'
            ORDER BY duty_date, id
            """,
            (self.tenant_id, actor_value.user_id),
        ).fetchall()
        results = []
        for row in rows:
            link, task, _actor = self._authorized(str(row["link_key"]), actor)
            results.append(
                {
                    "link_key": link["link_key"],
                    "task_key": task["task_key"],
                    "status": link["status"],
                    "duty_date": link["duty_date"],
                    "case_key": self._case_for_link(link)["case_key"] if link.get("duty_coverage_case_id") else None,
                    "routing_revision": task["revision"],
                    "link_revision": link["revision"],
                    "action_available": link["status"] == "PENDING_COORDINATOR",
                    "reload_safe": True,
                }
            )
        return results

    def decide(
        self,
        link_key: str,
        payload: Mapping[str, object],
        *,
        actor: Mapping[str, object] | object,
    ) -> dict:
        key = self._request_key(payload.get("request_key"))
        action = str(payload.get("action") or "").strip().upper()
        if action not in {
            "APPROVE_WITH_REPLACEMENT",
            "APPROVE_NO_COVERAGE",
            "REJECT",
            "ESCALATE_WITHOUT_REPLACEMENT",
        }:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Keputusan Kepala Regu tidak valid.", 422
            )
        payload_digest = material_checksum(
            {
                "link_key": link_key,
                "action": action,
                "candidate_key": payload.get("candidate_key"),
                "freshness_token": payload.get("freshness_token"),
                "consent_method": payload.get("consent_method"),
                "consent_note": payload.get("consent_note"),
                "reason_code": payload.get("reason_code"),
                "reason_note": payload.get("reason_note"),
                "expected_link_revision": payload.get("expected_link_revision"),
                "expected_routing_revision": payload.get("expected_routing_revision"),
            }
        )
        replay = self.conn.execute(
            """
            SELECT payload_checksum, result_json, actor_user_id
            FROM leave_duty_coverage_link_events
            WHERE tenant_id = ? AND request_key = ? LIMIT 1
            """,
            (self.tenant_id, key),
        ).fetchone()
        if replay:
            actor_value = self.routing._actor(actor)
            if int(replay["actor_user_id"]) != actor_value.user_id:
                raise ApprovalRoutingError(
                    "approval_task_not_found", "Linked approval tidak ditemukan.", 404
                )
            if replay["payload_checksum"] != payload_digest:
                raise ApprovalRoutingError(
                    "approval_duplicate_request_mismatch",
                    "Request key sudah dipakai untuk keputusan berbeda.",
                    409,
                )
            result = json.loads(replay["result_json"])
            result["replayed"] = True
            return result
        link, task, actor_value = self._authorized(link_key, actor)
        try:
            expected_link_revision = int(payload.get("expected_link_revision") or 0)
            expected_routing_revision = int(payload.get("expected_routing_revision") or 0)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Expected revision tidak valid.", 422
            ) from exc
        if expected_link_revision != int(link["revision"]):
            raise ApprovalRoutingError(
                "approval_stale_revision", "Linked approval telah berubah.", 409
            )
        if int(task["revision"]) != expected_routing_revision:
            raise ApprovalRoutingError(
                "approval_stale_revision", "Routing task telah berubah.", 409
            )
        savepoint = f"absence_coverage_decide_{secrets.token_hex(6)}"
        self.conn.execute(f"SAVEPOINT {savepoint}")
        try:
            case = None
            candidate_checksum = None
            consent_method = None
            target_status = "COORDINATED"
            reason_code = str(payload.get("reason_code") or "").strip().upper() or None
            reason_note = str(payload.get("reason_note") or "").strip()[:500] or None
            if action == "APPROVE_WITH_REPLACEMENT":
                if not link.get("duty_coverage_case_id"):
                    raise ApprovalRoutingError(
                        "approval_invalid_payload", "Pengganti tidak diperlukan untuk Leave ini.", 422
                    )
                case = self._case_for_link(link)
                selected = self.coverage.select_candidate(
                    case["case_key"],
                    {
                        "request_key": f"{key}.candidate",
                        "expected_revision": int(case["revision"]),
                        "candidate_key": payload.get("candidate_key"),
                        "freshness_token": payload.get("freshness_token"),
                    },
                    actor_user_id=actor_value.user_id,
                    actor_role=actor_value.role,
                )
                selected_case = selected["case"]
                if int(selected_case.get("replacement_employee_user_id") or 0) == actor_value.user_id:
                    raise ApprovalRoutingError(
                        "approval_separation_of_duties_denied",
                        "Kepala Regu tidak boleh memilih dirinya sendiri sebagai pengganti.",
                        409,
                    )
                consent_method = str(payload.get("consent_method") or "").strip().lower()
                confirmed = self.coverage.record_confirmation(
                    case["case_key"],
                    {
                        "request_key": f"{key}.consent",
                        "expected_revision": int(selected_case["revision"]),
                        "confirmation_method": consent_method,
                        "confirmation_note": payload.get("consent_note"),
                    },
                    actor_user_id=actor_value.user_id,
                    actor_role=actor_value.role,
                )
                ready = self.coverage.coordinate(
                    case["case_key"],
                    {
                        "request_key": f"{key}.ready",
                        "expected_revision": int(confirmed["case"]["revision"]),
                        "command": "mark_ready",
                    },
                    actor_user_id=actor_value.user_id,
                    actor_role=actor_value.role,
                )
                submitted = self.coverage.coordinate(
                    case["case_key"],
                    {
                        "request_key": f"{key}.submit",
                        "expected_revision": int(ready["case"]["revision"]),
                        "command": "submit_for_approval",
                    },
                    actor_user_id=actor_value.user_id,
                    actor_role=actor_value.role,
                )
                case = submitted["case"]
                candidate_checksum = material_checksum(
                    {
                        "employee_id": int(case["replacement_employee_id"]),
                        "employee_user_id": int(case["replacement_employee_user_id"]),
                        "assignment_id": int(case["replacement_assignment_id"]),
                        "freshness_token": payload.get("freshness_token"),
                    }
                )
            elif action == "APPROVE_NO_COVERAGE":
                if link.get("duty_coverage_case_id"):
                    raise ApprovalRoutingError(
                        "approval_invalid_payload", "Roster aktif mewajibkan pemilihan pengganti.", 422
                    )
            elif action == "ESCALATE_WITHOUT_REPLACEMENT":
                if not reason_code or not reason_note:
                    raise ApprovalRoutingError(
                        "approval_reason_required", "Alasan eskalasi tanpa pengganti wajib diisi.", 422
                    )
                target_status = "ESCALATED_NO_REPLACEMENT"
                if link.get("duty_coverage_case_id"):
                    case = self._case_for_link(link)
            elif action == "REJECT":
                if not reason_code or not reason_note:
                    raise ApprovalRoutingError(
                        "approval_reason_required", "Alasan penolakan wajib diisi.", 422
                    )
                target_status = "REJECTED"
                if link.get("duty_coverage_case_id"):
                    case = self._case_for_link(link)
                    if str(case["status"]) in {"DRAFT", "READY", "PENDING_APPROVAL", "APPROVED"}:
                        cancelled = self.coverage.cancel(
                            case["case_key"],
                            {
                                "request_key": f"{key}.cancel",
                                "expected_revision": int(case["revision"]),
                                "reason_note": reason_note,
                            },
                            actor_user_id=actor_value.user_id,
                            actor_role=actor_value.role,
                        )
                        case = cancelled["case"]
            routing_decision = "REJECT" if action == "REJECT" else "APPROVE"
            domain_command = self.leave.decision_command(
                int(link["leave_request_id"]),
                expected_revision=int(link["leave_revision_snapshot"]),
                actor=actor,
                note=reason_note,
            ) if task["route_key"] in {"coordinator_primary", "coordinator_or_admin"} or routing_decision == "REJECT" else None
            route_result = self.routing.decide(
                task["task_key"],
                decision=routing_decision,
                expected_routing_revision=expected_routing_revision,
                expected_domain_revision=int(link["leave_revision_snapshot"]),
                request_key=f"{key}.routing",
                actor=actor,
                reason_code=reason_code if routing_decision == "REJECT" else None,
                note=reason_note,
                domain_command=domain_command,
            )
            if (
                task["route_key"] in {"coordinator_primary", "coordinator_or_admin"}
                and action == "APPROVE_WITH_REPLACEMENT"
                and case
            ):
                approved = self.coverage.decide(
                    case["case_key"],
                    {
                        "command": "approve",
                        "expected_revision": int(case["revision"]),
                        "request_key": f"{key}.coverage-approve",
                    },
                    actor_user_id=actor_value.user_id,
                    actor_role=actor_value.role,
                )
                candidate = approved.get("candidate") or {}
                freshness_token = str(candidate.get("freshness_token") or "")
                if not freshness_token:
                    raise ApprovalRoutingError(
                        "approval_domain_unavailable",
                        "Freshness kandidat pengganti tidak tersedia setelah approval.",
                        503,
                    )
                from services.duty_coverage import DutyCoverageApplyService

                applied = DutyCoverageApplyService(
                    self.conn,
                    self.tenant_id,
                    identity_secret=self.identity_secret,
                ).apply_planned(
                    case["case_key"],
                    {
                        "expected_revision": int(approved["case"]["revision"]),
                        "candidate_freshness_token": freshness_token,
                        "request_key": f"{key}.coverage-apply",
                    },
                    actor_user_id=actor_value.user_id,
                    actor_role=actor_value.role,
                )
                case = applied["case"]
                target_status = "COMPLETED"
            now = _now_ts()
            updated = self.conn.execute(
                """
                UPDATE leave_duty_coverage_links
                SET status = ?, candidate_employee_id = ?, candidate_assignment_id = ?,
                    candidate_checksum = ?, consent_method = ?, consent_recorded_at = ?,
                    revision = revision + 1, updated_by_user_id = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND revision = ?
                  AND status = 'PENDING_COORDINATOR'
                """,
                (
                    target_status,
                    int(case.get("replacement_employee_id") or 0) or None if case else None,
                    int(case.get("replacement_assignment_id") or 0) or None if case else None,
                    candidate_checksum,
                    consent_method,
                    now if consent_method else None,
                    actor_value.user_id,
                    now,
                    self.tenant_id,
                    int(link["id"]),
                    expected_link_revision,
                ),
            )
            if updated.rowcount != 1:
                raise ApprovalRoutingError(
                    "approval_stale_revision", "Linked approval diproses actor lain.", 409
                )
            result = {
                "ok": True,
                "replayed": False,
                "link_key": link_key,
                "link_status": target_status,
                "link_revision": expected_link_revision + 1,
                "routing": route_result,
                "duty_coverage_status": str(case["status"]) if case else None,
                "leave_status": self.leave.load(int(link["leave_request_id"]))["status"],
            }
            self._append_event(
                int(link["id"]),
                event_type={
                    "APPROVE_WITH_REPLACEMENT": "COORDINATOR_APPROVED_WITH_REPLACEMENT",
                    "APPROVE_NO_COVERAGE": "COORDINATOR_APPROVED_NO_COVERAGE",
                    "REJECT": "COORDINATOR_REJECTED",
                    "ESCALATE_WITHOUT_REPLACEMENT": "COORDINATOR_ESCALATED_NO_REPLACEMENT",
                }[action],
                from_status="PENDING_COORDINATOR",
                to_status=target_status,
                actor=actor_value,
                reason_code=reason_code,
                request_key=key,
                payload_checksum=payload_digest,
                result=result,
                details={
                    "candidate_checksum": candidate_checksum,
                    "partial_success": False,
                    "notification_intent": ["next_approver", "requester"],
                },
            )
            if case:
                refreshed_task = self.routing.repository.task(task["task_key"])
                recipients = {
                    int(link.get("coordinator_user_id") or 0),
                    int(refreshed_task.get("requester_user_id") or 0)
                    if refreshed_task
                    else 0,
                }
                if refreshed_task:
                    recipients.update(
                        int(step.get("assigned_user_id") or 0)
                        for step in refreshed_task["steps"]
                        if step["status"] == "PENDING"
                    )
                from services.duty_coverage import DutyCoverageNotificationOutboxService

                outbox = DutyCoverageNotificationOutboxService(self.conn, self.tenant_id).enqueue(
                    case_id=int(case["id"]),
                    event_key=f"absence-coverage:{link_key}:{target_status}",
                    recipients=recipients,
                    title="Status Penggantian diperbarui",
                    message="Keputusan Kepala Regu untuk Penggantian telah dicatat.",
                )
                result["notification_outbox"] = outbox
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            return result
        except Exception as error:
            self.conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            if not isinstance(error, ApprovalRoutingError) and hasattr(error, "code"):
                raise ApprovalRoutingError(
                    str(error.code), str(error), int(getattr(error, "http_status", 409))
                ) from error
            raise

    def invalidate_if_material_changed(
        self, link_key: str, *, actor: Mapping[str, object] | object, reason_code: str = "LEAVE_MATERIAL_CHANGED"
    ) -> dict:
        link, task, actor_value = self._authorized(link_key, actor, require_coordinator=False)
        leave = self.leave.load(int(link["leave_request_id"]))
        current_checksum = material_checksum(self.leave.material(leave))
        unchanged = (
            int(leave["approval_revision"]) == int(link["leave_revision_snapshot"])
            and current_checksum == str(link["leave_material_checksum"])
            and str(leave["status"]).lower() == "pending"
        )
        if unchanged:
            return {"invalidated": False, "reason": "material_unchanged", **self.detail(link_key)}
        savepoint = f"absence_coverage_invalidate_{secrets.token_hex(6)}"
        self.conn.execute(f"SAVEPOINT {savepoint}")
        try:
            if link.get("duty_coverage_case_id"):
                case = self._case_for_link(link)
                if str(case["status"]) in {"DRAFT", "READY", "PENDING_APPROVAL", "APPROVED"}:
                    self.coverage.cancel(
                        case["case_key"],
                        {
                            "request_key": f"invalidate-{link['id']}-{task['revision']}",
                            "expected_revision": int(case["revision"]),
                            "reason_note": "Snapshot Leave material berubah.",
                        },
                        actor_user_id=actor_value.user_id,
                        actor_role=actor_value.role,
                    )
            self.routing.invalidate(
                task["task_key"],
                expected_routing_revision=int(task["revision"]),
                reason_code=reason_code,
                actor=actor,
            )
            now = _now_ts()
            self.conn.execute(
                """
                UPDATE leave_duty_coverage_links
                SET status = 'INVALIDATED', revision = revision + 1,
                    updated_by_user_id = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND status IN (
                  'PENDING_COORDINATOR', 'COORDINATED', 'ESCALATED_NO_REPLACEMENT'
                )
                """,
                (actor_value.user_id, now, self.tenant_id, int(link["id"])),
            )
            self._append_event(
                int(link["id"]),
                event_type="LINK_INVALIDATED",
                from_status=link["status"],
                to_status="INVALIDATED",
                actor=actor_value,
                reason_code=reason_code,
                details={"old_checksum": link["leave_material_checksum"], "new_checksum": current_checksum},
            )
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            return {"invalidated": True, **self.detail(link_key)}
        except Exception:
            self.conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            raise

    def detail(self, link_key: str) -> dict:
        row = self.conn.execute(
            """
            SELECT l.*, i.task_key, i.routing_status, i.revision AS routing_revision,
                   c.case_key, c.status AS duty_coverage_status, c.revision AS duty_coverage_revision
            FROM leave_duty_coverage_links l
            JOIN approval_instances i ON i.id = l.approval_instance_id
            LEFT JOIN duty_coverage_cases c ON c.id = l.duty_coverage_case_id
            WHERE l.tenant_id = ? AND l.link_key = ? LIMIT 1
            """,
            (self.tenant_id, link_key),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Linked approval tidak ditemukan.", 404
            )
        result = dict(row)
        result["events"] = [
            {**dict(event), "details": json.loads(event["details_json"]), "result": json.loads(event["result_json"])}
            for event in self.conn.execute(
                "SELECT * FROM leave_duty_coverage_link_events WHERE tenant_id = ? AND link_id = ? ORDER BY id",
                (self.tenant_id, int(result["id"])),
            ).fetchall()
        ]
        return {"link": result, "reload_safe": True}

    def _authorized(
        self,
        link_key: str,
        actor: Mapping[str, object] | object,
        *,
        require_coordinator: bool = True,
    ) -> tuple[dict, dict, object]:
        actor_value = self.routing._actor(actor)
        row = self.conn.execute(
            """
            SELECT l.*, i.task_key FROM leave_duty_coverage_links l
            JOIN approval_instances i ON i.id = l.approval_instance_id
            WHERE l.tenant_id = ? AND l.link_key = ? LIMIT 1
            """,
            (self.tenant_id, link_key),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Linked approval tidak ditemukan.", 404
            )
        link = dict(row)
        task = self.routing.repository.task(link["task_key"])
        if not task:
            raise ApprovalRoutingError(
                "approval_domain_unavailable", "Routing task linked tidak tersedia.", 503
            )
        if require_coordinator:
            step = next(
                (item for item in task["steps"] if int(item["sequence"]) == int(task["current_step_sequence"])),
                None,
            )
            is_takeover = bool(
                step
                and int(step.get("assigned_user_id") or 0) == actor_value.user_id
                and int(step.get("original_assigned_user_id") or 0) != actor_value.user_id
                and actor_value.role in {"hr_superadmin", "manager_operational", "admin_asistent"}
                and "approval.takeover" in actor_value.permissions
                and "approval.routine.decide" in actor_value.permissions
                and "leave.approve" in actor_value.permissions
            )
            if (
                link["status"] != "PENDING_COORDINATOR"
                or not step
                or step["status"] != "PENDING"
                or step["step_type"] != "COORDINATOR"
                or int(step["assigned_user_id"]) != actor_value.user_id
                or (
                    int(link["coordinator_user_id"]) != actor_value.user_id
                    and not is_takeover
                )
            ):
                raise ApprovalRoutingError(
                    "approval_task_not_found", "Linked approval Kepala Regu tidak ditemukan.", 404
                )
            if not is_takeover:
                responsibility = self.responsibilities.resolve(
                    site_id=int(task["site_id"]),
                    client_id=int(task["client_id"]),
                    on_date=str(link["duty_date"]),
                )
                if int(responsibility["id"]) != int(link["coordinator_responsibility_id"]):
                    raise ApprovalRoutingError(
                        "approval_assignment_required", "Responsibility Kepala Regu tidak lagi valid.", 409
                    )
            if task.get("requester_user_id") and int(task["requester_user_id"]) == actor_value.user_id:
                raise ApprovalRoutingError(
                    "approval_self_decision_denied", "Requester tidak boleh memutuskan izin sendiri.", 403
                )
        return link, task, actor_value

    def _case_for_link(self, link: Mapping[str, object]) -> dict:
        row = self.conn.execute(
            "SELECT * FROM duty_coverage_cases WHERE tenant_id = ? AND id = ?",
            (self.tenant_id, int(link.get("duty_coverage_case_id") or 0)),
        ).fetchone()
        if not row:
            raise ApprovalRoutingError(
                "approval_domain_unavailable", "Linked Duty Coverage tidak tersedia.", 503
            )
        return dict(row)

    def _append_event(
        self,
        link_id: int,
        *,
        event_type: str,
        from_status: str | None,
        to_status: str | None,
        actor: object,
        reason_code: str | None = None,
        request_key: str | None = None,
        payload_checksum: str | None = None,
        result: Mapping[str, object] | None = None,
        details: Mapping[str, object] | None = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO leave_duty_coverage_link_events(
              tenant_id, link_id, event_type, from_status, to_status,
              actor_user_id, actor_role, reason_code, request_key,
              payload_checksum, result_json, details_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                self.tenant_id,
                int(link_id),
                event_type,
                from_status,
                to_status,
                int(getattr(actor, "user_id")),
                str(getattr(actor, "role")),
                reason_code,
                request_key,
                payload_checksum,
                _json_text(dict(result or {})),
                _json_text(dict(details or {})),
                _now_ts(),
            ),
        )


__all__ = [
    "AbsenceCoverageRoutingService",
    "CoordinatorResponsibilityService",
    "LeaveAbsenceApprovalAdapter",
    "ensure_phase3_schema",
]

class DirectLeaveSupervisorApprovalAdapter:
    """Routes Leave directly to its configured Supervisor or central Admin actor."""

    approval_type = "leave_absence"

    def __init__(self, conn: sqlite3.Connection, tenant_id: int, *, feature_enabled: bool):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        self.leave = LeaveAbsenceApprovalAdapter(conn, tenant_id)
        self.routing = ApprovalRoutingService(conn, tenant_id, feature_enabled=feature_enabled)

    def start(self, leave_request_id: int, *, actor: Mapping[str, object] | object) -> dict:
        leave = self.leave.prepare_reference(leave_request_id)
        if str(leave.get("status") or "").lower() != "pending":
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Hanya Leave pending yang dapat dirutekan.", 409
            )
        site_id = int(leave.get("site_id_snapshot") or leave.get("site_id") or 0) or None
        client_id = int(leave.get("client_id_snapshot") or leave.get("client_id") or 0) or None
        if not site_id or not client_id:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Snapshot Client/Site Leave belum lengkap.", 422
            )
        policy = self.routing.resolve_policy(
            self.approval_type,
            on_date=str(leave.get("date_from") or ""),
            client_id=client_id,
            site_id=site_id,
        )
        if not policy.get("resolved"):
            return {"routed": False, "route_key": "legacy_current", "reason": policy["reason"]}
        if str(policy["route_key"]) not in {
            "supervisor_primary", "admin_direct", "coordinator_or_admin"
        }:
            return {
                "routed": False,
                "route_key": str(policy["route_key"]),
                "reason": "route_not_direct_approver",
            }
        return self.routing.create_instance(
            approval_type=self.approval_type,
            domain_reference=str(leave["approval_reference"]),
            domain_status="pending",
            domain_revision=int(leave["approval_revision"]),
            material_payload=self.leave.material(leave),
            on_date=str(leave["date_from"]),
            actor=actor,
            requester_user_id=int(leave.get("employee_user_id") or 0) or None,
            client_id=client_id,
            site_id=site_id,
        )

    def decide(
        self,
        task_key: str,
        *,
        decision: str,
        expected_routing_revision: int,
        expected_domain_revision: int,
        request_key: str,
        actor: Mapping[str, object] | object,
        reason_code: str | None = None,
        note: str | None = None,
    ) -> dict:
        task = self.routing.repository.task(task_key)
        if not task or task["approval_type"] != self.approval_type:
            raise ApprovalRoutingError("approval_task_not_found", "Task Izin Tidak Masuk tidak ditemukan.", 404)
        leave = self.conn.execute(
            "SELECT id FROM leave_requests WHERE approval_reference = ?",
            (str(task["domain_reference"]),),
        ).fetchone()
        if not leave:
            raise ApprovalRoutingError("approval_task_not_found", "Pengajuan Leave tidak ditemukan.", 404)
        return self.routing.decide(
            task_key,
            decision=decision,
            expected_routing_revision=expected_routing_revision,
            expected_domain_revision=expected_domain_revision,
            request_key=request_key,
            actor=actor,
            reason_code=reason_code,
            note=note,
            domain_command=self.leave.decision_command(
                int(leave["id"]),
                expected_revision=expected_domain_revision,
                actor=actor,
                note=note,
            ),
        )
