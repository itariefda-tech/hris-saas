from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import re
import secrets
import sqlite3
from typing import Callable, Mapping

from .registry import (
    APPROVAL_EVENT_TYPES,
    APPROVAL_TYPE_REGISTRY,
    ROUTE_STEPS,
    SCOPE_TYPES,
)


_MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "20260817_approval_routing_phase2.sql"
)
_DANRU_PRIMARY_MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "20261003_approval_routing_danru_primary.sql"
)
_DANRU_FALLBACK_MIGRATION_PATH = (
    Path(__file__).resolve().parents[2]
    / "migrations"
    / "20261003_approval_routing_danru_fallback.sql"
)
_KEY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{7,199}$")
_REASON_PATTERN = re.compile(r"^[A-Z][A-Z0-9_]{2,63}$")
_CHECKSUM_PATTERN = re.compile(r"^[a-f0-9]{64}$")
_CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_HTML_TAG = re.compile(r"<[^>]*>")
_EMAIL = re.compile(r"(?i)\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b")
_PHONE = re.compile(r"(?<!\d)(?:\+?62|0)[\d\s().-]{7,}\d(?!\d)")


@dataclass(frozen=True)
class ApprovalRoutingError(ValueError):
    code: str
    message: str
    http_status: int = 400

    def __str__(self) -> str:
        return self.message


@dataclass(frozen=True)
class ApprovalActor:
    user_id: int
    tenant_id: int
    role: str
    permissions: frozenset[str]

    @classmethod
    def from_value(cls, value: Mapping[str, object] | object) -> "ApprovalActor":
        getter = value.get if isinstance(value, Mapping) else lambda key, default=None: getattr(value, key, default)
        user_id = getter("user_id", None) or getter("id", None)
        tenant_id = getter("tenant_id", None)
        raw_permissions = getter("permissions", None) or getter("permission_keys", None) or ()
        if isinstance(raw_permissions, Mapping):
            permissions = frozenset(str(key) for key, enabled in raw_permissions.items() if enabled)
        else:
            permissions = frozenset(str(key) for key in raw_permissions)
        try:
            normalized_user_id = int(user_id or 0)
            normalized_tenant_id = int(tenant_id or 0)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_authentication_required",
                "Actor Approval Routing tidak valid.",
                401,
            ) from exc
        if normalized_user_id <= 0 or normalized_tenant_id <= 0:
            raise ApprovalRoutingError(
                "approval_authentication_required",
                "Actor Approval Routing tidak valid.",
                401,
            )
        return cls(
            user_id=normalized_user_id,
            tenant_id=normalized_tenant_id,
            role=str(getter("role", "") or "").strip().lower(),
            permissions=permissions,
        )


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _timestamp(value: datetime) -> str:
    return value.replace(microsecond=0).isoformat(sep=" ")


def _date_key(value: object, *, field: str) -> str:
    raw = str(value or "").strip()
    try:
        return date.fromisoformat(raw).isoformat()
    except ValueError as exc:
        raise ApprovalRoutingError(
            "approval_invalid_payload", f"{field} wajib berupa tanggal ISO.", 422
        ) from exc


def _json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def material_checksum(value: object) -> str:
    return hashlib.sha256(_json_text(value).encode("utf-8")).hexdigest()


def _parse_json(raw: object, fallback: object) -> object:
    try:
        return json.loads(str(raw))
    except (TypeError, ValueError):
        return fallback


def _clean_note(value: object, *, required: bool = False, field: str = "Note") -> str | None:
    normalized = _CONTROL_CHARACTERS.sub("", str(value or ""))
    normalized = _HTML_TAG.sub("", normalized)
    normalized = " ".join(normalized.split()).strip()
    if required and not normalized:
        raise ApprovalRoutingError(
            "approval_reason_required", f"{field} wajib diisi.", 422
        )
    if len(normalized) > 500:
        raise ApprovalRoutingError(
            "approval_invalid_payload", f"{field} maksimal 500 karakter.", 422
        )
    return normalized or None


def _redact_text(value: object) -> str:
    text = _clean_note(value) or ""
    return _PHONE.sub("[REDACTED]", _EMAIL.sub("[REDACTED]", text))


def _new_key(prefix: str) -> str:
    return f"{prefix}_{secrets.token_urlsafe(18)}"


def ensure_schema(conn: sqlite3.Connection) -> None:
    """Apply the idempotent Phase 2 migration without seeding policies or tasks."""
    conn.executescript(_MIGRATION_PATH.read_text(encoding="utf-8"))
    policy_sql_row = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'approval_routing_policies'"
    ).fetchone()
    policy_sql = str(policy_sql_row[0] or "") if policy_sql_row else ""
    migration_paths: list[Path] = []
    if "'coordinator_primary'" not in policy_sql:
        migration_paths.append(_DANRU_PRIMARY_MIGRATION_PATH)
        migration_paths.append(_DANRU_FALLBACK_MIGRATION_PATH)
    elif "'coordinator_or_admin'" not in policy_sql:
        migration_paths.append(_DANRU_FALLBACK_MIGRATION_PATH)
    if not migration_paths:
        return

    foreign_keys_before = int(conn.execute("PRAGMA foreign_keys").fetchone()[0])
    baseline_violations = {
        tuple(row) for row in conn.execute("PRAGMA foreign_key_check").fetchall()
    }
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        for migration_path in migration_paths:
            conn.executescript(migration_path.read_text(encoding="utf-8"))
        introduced_violations = {
            tuple(row) for row in conn.execute("PRAGMA foreign_key_check").fetchall()
        } - baseline_violations
        if introduced_violations:
            raise RuntimeError(
                "Migrasi route DANRU menimbulkan pelanggaran foreign key baru."
            )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.execute(f"PRAGMA foreign_keys = {1 if foreign_keys_before else 0}")


def _table_exists(conn: sqlite3.Connection, table_name: str) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
            (table_name,),
        ).fetchone()
        is not None
    )


def rollback_schema(conn: sqlite3.Connection) -> None:
    """Drop only an empty routing foundation for disposable rollback rehearsal."""
    tables = (
        "approval_events",
        "approval_steps",
        "approval_delegations",
        "approval_instances",
        "approval_approver_assignments",
        "approval_routing_policies",
    )
    non_empty = []
    for table in tables:
        if _table_exists(conn, table):
            count = int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            if count:
                non_empty.append(table)
    if non_empty:
        raise ApprovalRoutingError(
            "approval_rollback_not_empty",
            "Rollback Approval Routing ditolak karena data routing masih tersedia.",
            409,
        )
    conn.executescript(
        """
        DROP TRIGGER IF EXISTS trg_approval_events_no_update;
        DROP TRIGGER IF EXISTS trg_approval_events_no_delete;
        DROP TRIGGER IF EXISTS trg_approval_policies_no_delete;
        DROP TRIGGER IF EXISTS trg_approval_assignments_no_delete;
        DROP TRIGGER IF EXISTS trg_approval_instances_no_delete;
        DROP TRIGGER IF EXISTS trg_approval_steps_no_delete;
        DROP TRIGGER IF EXISTS trg_approval_delegations_no_delete;
        DROP TABLE IF EXISTS approval_events;
        DROP TABLE IF EXISTS approval_steps;
        DROP TABLE IF EXISTS approval_delegations;
        DROP TABLE IF EXISTS approval_instances;
        DROP TABLE IF EXISTS approval_approver_assignments;
        DROP TABLE IF EXISTS approval_routing_policies;
        """
    )


class ApprovalRoutingRepository:
    def __init__(self, conn: sqlite3.Connection, tenant_id: int):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row
        self.tenant_id = int(tenant_id)
        if self.tenant_id <= 0:
            raise ApprovalRoutingError(
                "approval_tenant_scope_denied", "Tenant Approval Routing tidak valid.", 403
            )

    @staticmethod
    def _row(row: sqlite3.Row | None) -> dict | None:
        return dict(row) if row is not None else None

    def policy(self, policy_key: str) -> dict | None:
        return self._row(
            self.conn.execute(
                "SELECT * FROM approval_routing_policies WHERE tenant_id = ? AND policy_key = ?",
                (self.tenant_id, policy_key),
            ).fetchone()
        )

    def assignment(self, assignment_key: str) -> dict | None:
        return self._row(
            self.conn.execute(
                "SELECT * FROM approval_approver_assignments WHERE tenant_id = ? AND assignment_key = ?",
                (self.tenant_id, assignment_key),
            ).fetchone()
        )

    def task(self, task_key: str) -> dict | None:
        row = self.conn.execute(
            "SELECT * FROM approval_instances WHERE tenant_id = ? AND task_key = ?",
            (self.tenant_id, task_key),
        ).fetchone()
        payload = self._row(row)
        if not payload:
            return None
        payload["steps"] = [
            dict(step)
            for step in self.conn.execute(
                "SELECT * FROM approval_steps WHERE tenant_id = ? AND instance_id = ? ORDER BY sequence",
                (self.tenant_id, payload["id"]),
            ).fetchall()
        ]
        return payload

    def events(self, task_key: str) -> list[dict]:
        task = self.task(task_key)
        if not task:
            return []
        events = []
        for row in self.conn.execute(
            "SELECT * FROM approval_events WHERE tenant_id = ? AND instance_id = ? ORDER BY id",
            (self.tenant_id, task["id"]),
        ).fetchall():
            event = dict(row)
            event["details"] = _parse_json(event.pop("details_json"), {})
            events.append(event)
        return events

    def append_event(
        self,
        *,
        instance_id: int,
        event_type: str,
        step_id: int | None = None,
        actor: ApprovalActor | None = None,
        reason_code: str | None = None,
        details: dict | None = None,
        dedupe_key: str | None = None,
        correlation_key: str | None = None,
        created_at: str,
    ) -> int | None:
        if event_type not in APPROVAL_EVENT_TYPES:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Event Approval Routing tidak terdaftar.", 422
            )
        safe_details = details or {}
        encoded = _json_text(safe_details)
        if len(encoded) > 8000:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Detail event Approval Routing terlalu besar.", 422
            )
        try:
            cur = self.conn.execute(
                """
                INSERT INTO approval_events (
                    tenant_id, instance_id, step_id, event_type, actor_user_id,
                    actor_role, reason_code, details_json, dedupe_key,
                    correlation_key, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    self.tenant_id,
                    instance_id,
                    step_id,
                    event_type,
                    actor.user_id if actor else None,
                    actor.role if actor else None,
                    reason_code,
                    encoded,
                    dedupe_key,
                    correlation_key,
                    created_at,
                ),
            )
            return int(cur.lastrowid)
        except sqlite3.IntegrityError:
            if dedupe_key:
                return None
            raise


class ApprovalRoutingService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        tenant_id: int,
        *,
        feature_enabled: bool = False,
        clock: Callable[[], datetime] | None = None,
    ):
        self.repository = ApprovalRoutingRepository(conn, tenant_id)
        self.conn = conn
        self.tenant_id = int(tenant_id)
        self.feature_enabled = bool(feature_enabled)
        self.clock = clock or _utc_now

    def _now(self) -> datetime:
        value = self.clock()
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def _actor(self, value: Mapping[str, object] | object) -> ApprovalActor:
        actor = ApprovalActor.from_value(value)
        if actor.tenant_id != self.tenant_id:
            raise ApprovalRoutingError(
                "approval_tenant_scope_denied", "Actor berada di tenant berbeda.", 403
            )
        row = self.conn.execute(
            "SELECT tenant_id, is_active, role FROM users WHERE id = ?",
            (actor.user_id,),
        ).fetchone()
        if (
            not row
            or int(row["is_active"] or 0) != 1
            or int(row["tenant_id"] or 0) != self.tenant_id
            or str(row["role"] or "").strip().lower() != actor.role
        ):
            raise ApprovalRoutingError(
                "approval_tenant_scope_denied", "Actor Approval Routing tidak tersedia.", 403
            )
        return actor

    @staticmethod
    def _require_permission(actor: ApprovalActor, permission: str) -> None:
        if permission not in actor.permissions:
            raise ApprovalRoutingError(
                "approval_permission_denied", "Permission Approval Routing tidak tersedia.", 403
            )

    @staticmethod
    def _require_admin_actor(actor: ApprovalActor) -> None:
        if actor.role not in {"hr_superadmin", "manager_operational", "admin_asistent"}:
            raise ApprovalRoutingError(
                "approval_permission_denied", "Admin Approval Routing tidak tersedia.", 403
            )

    def _require_enabled(self) -> None:
        if not self.feature_enabled:
            raise ApprovalRoutingError(
                "approval_feature_disabled", "Approval Routing belum diaktifkan.", 404
            )

    def _approval_spec(self, approval_type: str):
        key = str(approval_type or "").strip()
        spec = APPROVAL_TYPE_REGISTRY.get(key)
        if not spec:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Approval type tidak terdaftar.", 422
            )
        return spec

    def _scope(
        self, scope_type: str, scope_id: int | None
    ) -> tuple[str, int | None]:
        normalized_type = str(scope_type or "").strip().upper()
        if normalized_type not in SCOPE_TYPES:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Scope type Approval Routing tidak valid.", 422
            )
        normalized_id = int(scope_id or 0) or None
        if normalized_type == "TENANT":
            if normalized_id is not None:
                raise ApprovalRoutingError(
                    "approval_invalid_payload", "Tenant scope tidak memakai scope_id.", 422
                )
            return normalized_type, None
        if normalized_id is None:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Client/Site scope memerlukan scope_id.", 422
            )
        table = "sites" if normalized_type == "SITE" else "clients"
        row = self.conn.execute(
            f"SELECT tenant_id FROM {table} WHERE id = ?", (normalized_id,)
        ).fetchone()
        if not row or int(row["tenant_id"] or 0) != self.tenant_id:
            raise ApprovalRoutingError(
                "approval_tenant_scope_denied", "Scope Approval Routing tidak tersedia.", 403
            )
        return normalized_type, normalized_id

    @staticmethod
    def _period_overlap_clause() -> str:
        return "effective_from <= ? AND COALESCE(effective_to, '9999-12-31') >= ?"

    def create_policy(
        self,
        payload: Mapping[str, object],
        *,
        actor: Mapping[str, object] | object,
    ) -> dict:
        actor_user = self._actor(actor)
        self._require_admin_actor(actor_user)
        self._require_permission(actor_user, "approval.routing.manage")
        spec = self._approval_spec(str(payload.get("approval_type") or ""))
        if not spec.policy_eligible:
            raise ApprovalRoutingError(
                "approval_domain_not_actionable",
                "Approval type belum dapat diaktifkan pada routing policy.",
                409,
            )
        route_key = str(payload.get("route_key") or "").strip()
        if route_key == "legacy_current" or route_key not in spec.allowed_routes:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Route tidak valid untuk approval type.", 422
            )
        scope_type, scope_id = self._scope(
            str(payload.get("scope_type") or ""), payload.get("scope_id")
        )
        effective_from = _date_key(payload.get("effective_from"), field="Effective from")
        effective_to = (
            _date_key(payload.get("effective_to"), field="Effective to")
            if payload.get("effective_to")
            else None
        )
        if effective_to and effective_to < effective_from:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Effective period policy tidak valid.", 422
            )
        try:
            sla_minutes = int(payload.get("sla_minutes") or 0)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "SLA policy tidak valid.", 422
            ) from exc
        if not 1 <= sla_minutes <= 525600:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "SLA policy di luar batas.", 422
            )
        risk_rules = payload.get("risk_rules") or {}
        if not isinstance(risk_rules, Mapping) or len(_json_text(risk_rules)) > 4000:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Risk rules policy tidak valid.", 422
            )
        version = int(
            self.conn.execute(
                """
                SELECT COALESCE(MAX(version), 0) + 1
                FROM approval_routing_policies
                WHERE tenant_id = ? AND approval_type = ? AND scope_type = ?
                  AND COALESCE(scope_id, 0) = COALESCE(?, 0)
                """,
                (self.tenant_id, spec.approval_type, scope_type, scope_id),
            ).fetchone()[0]
        )
        now = _timestamp(self._now())
        policy_key = _new_key("arp")
        self.conn.execute(
            """
            INSERT INTO approval_routing_policies (
                policy_key, tenant_id, approval_type, scope_type, scope_id,
                route_key, sla_minutes, takeover_after_sla, risk_rules_json,
                version, effective_from, effective_to, status,
                created_by_user_id, created_at, updated_by_user_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?, ?, ?)
            """,
            (
                policy_key,
                self.tenant_id,
                spec.approval_type,
                scope_type,
                scope_id,
                route_key,
                sla_minutes,
                1 if payload.get("takeover_after_sla") else 0,
                _json_text(dict(risk_rules)),
                version,
                effective_from,
                effective_to,
                actor_user.user_id,
                now,
                actor_user.user_id,
                now,
            ),
        )
        return self.repository.policy(policy_key) or {}

    def create_assignment(
        self,
        payload: Mapping[str, object],
        *,
        actor: Mapping[str, object] | object,
    ) -> dict:
        actor_user = self._actor(actor)
        self._require_admin_actor(actor_user)
        self._require_permission(actor_user, "approval.routing.manage")
        spec = self._approval_spec(str(payload.get("approval_type") or ""))
        if not spec.policy_eligible:
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Approval type belum dapat diberi assignment.", 409
            )
        scope_type, scope_id = self._scope(
            str(payload.get("scope_type") or ""), payload.get("scope_id")
        )
        step_type = str(payload.get("step_type") or "").strip().upper()
        if step_type not in {"SUPERVISOR", "ADMIN"}:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Step assignment tidak valid.", 422
            )
        try:
            user_id = int(payload.get("user_id") or 0)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Approver user tidak valid.", 422
            ) from exc
        user = self.conn.execute(
            "SELECT id, tenant_id, role, is_active FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        if not user or int(user["tenant_id"] or 0) != self.tenant_id or int(user["is_active"] or 0) != 1:
            raise ApprovalRoutingError(
                "approval_tenant_scope_denied", "Approver tidak tersedia pada tenant ini.", 403
            )
        user_role = str(user["role"] or "").strip().lower()
        allowed_roles = {"supervisor"} if step_type == "SUPERVISOR" else {"hr_superadmin", "manager_operational"}
        if user_role not in allowed_roles:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Role approver tidak cocok dengan step assignment.", 422
            )
        assignment_role = str(payload.get("assignment_role") or "").strip().upper()
        if assignment_role not in {"PRIMARY", "BACKUP"}:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Assignment role tidak valid.", 422
            )
        try:
            priority = int(payload.get("priority") or 0)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Priority assignment tidak valid.", 422
            ) from exc
        if (assignment_role == "PRIMARY" and priority != 0) or (
            assignment_role == "BACKUP" and not 1 <= priority <= 100
        ):
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Priority assignment tidak sesuai role.", 422
            )
        effective_from = _date_key(payload.get("effective_from"), field="Effective from")
        effective_to = (
            _date_key(payload.get("effective_to"), field="Effective to")
            if payload.get("effective_to")
            else None
        )
        if effective_to and effective_to < effective_from:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Effective period assignment tidak valid.", 422
            )
        overlap_to = effective_to or "9999-12-31"
        overlap = self.conn.execute(
            f"""
            SELECT id FROM approval_approver_assignments
            WHERE tenant_id = ? AND approval_type = ? AND scope_type = ?
              AND COALESCE(scope_id, 0) = COALESCE(?, 0)
              AND step_type = ? AND assignment_role = ? AND priority = ?
              AND status = 'ACTIVE' AND {self._period_overlap_clause()}
            LIMIT 1
            """,
            (
                self.tenant_id,
                spec.approval_type,
                scope_type,
                scope_id,
                step_type,
                assignment_role,
                priority,
                overlap_to,
                effective_from,
            ),
        ).fetchone()
        if overlap:
            raise ApprovalRoutingError(
                "approval_assignment_ambiguous",
                "Assignment approver overlap pada priority yang sama.",
                409,
            )
        now = _timestamp(self._now())
        assignment_key = _new_key("ara")
        self.conn.execute(
            """
            INSERT INTO approval_approver_assignments (
                assignment_key, tenant_id, approval_type, scope_type, scope_id,
                step_type, user_id, assignment_role, priority, effective_from,
                effective_to, status, created_by_user_id, created_at,
                updated_by_user_id, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ACTIVE', ?, ?, ?, ?)
            """,
            (
                assignment_key,
                self.tenant_id,
                spec.approval_type,
                scope_type,
                scope_id,
                step_type,
                user_id,
                assignment_role,
                priority,
                effective_from,
                effective_to,
                actor_user.user_id,
                now,
                actor_user.user_id,
                now,
            ),
        )
        return self.repository.assignment(assignment_key) or {}

    def _resolved_assignments(
        self,
        *,
        approval_type: str,
        scope_type: str,
        scope_id: int | None,
        step_type: str,
        on_date: str,
    ) -> dict:
        rows = [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT aa.*
                FROM approval_approver_assignments aa
                JOIN users u ON u.id = aa.user_id
                WHERE aa.tenant_id = ? AND aa.approval_type = ?
                  AND aa.scope_type = ?
                  AND COALESCE(aa.scope_id, 0) = COALESCE(?, 0)
                  AND aa.step_type = ? AND aa.status = 'ACTIVE'
                  AND aa.effective_from <= ?
                  AND (aa.effective_to IS NULL OR aa.effective_to >= ?)
                  AND u.tenant_id = aa.tenant_id AND u.is_active = 1
                ORDER BY CASE aa.assignment_role WHEN 'PRIMARY' THEN 0 ELSE 1 END,
                         aa.priority, aa.user_id, aa.assignment_key
                """,
                (
                    self.tenant_id,
                    approval_type,
                    scope_type,
                    scope_id,
                    step_type,
                    on_date,
                    on_date,
                ),
            ).fetchall()
        ]
        primary = [row for row in rows if row["assignment_role"] == "PRIMARY"]
        if len(primary) != 1:
            raise ApprovalRoutingError(
                "approval_assignment_required" if not primary else "approval_assignment_ambiguous",
                "Primary approver assignment tidak tersedia secara deterministik.",
                409,
            )
        return {
            "primary": primary[0],
            "backups": [row for row in rows if row["assignment_role"] == "BACKUP"],
        }

    def _resolved_backups(
        self,
        *,
        approval_type: str,
        scope_type: str,
        scope_id: int | None,
        step_type: str,
        on_date: str,
    ) -> list[dict]:
        return [
            dict(row)
            for row in self.conn.execute(
                """
                SELECT aa.*
                FROM approval_approver_assignments aa
                JOIN users u ON u.id = aa.user_id
                WHERE aa.tenant_id = ? AND aa.approval_type = ?
                  AND aa.scope_type = ?
                  AND COALESCE(aa.scope_id, 0) = COALESCE(?, 0)
                  AND aa.step_type = ? AND aa.assignment_role = 'BACKUP'
                  AND aa.status = 'ACTIVE' AND aa.effective_from <= ?
                  AND (aa.effective_to IS NULL OR aa.effective_to >= ?)
                  AND u.tenant_id = aa.tenant_id AND u.is_active = 1
                ORDER BY aa.priority, aa.user_id, aa.assignment_key
                """,
                (
                    self.tenant_id,
                    approval_type,
                    scope_type,
                    scope_id,
                    step_type,
                    on_date,
                    on_date,
                ),
            ).fetchall()
        ]

    def activate_policy(
        self,
        policy_key: str,
        *,
        actor: Mapping[str, object] | object,
    ) -> dict:
        self._require_enabled()
        actor_user = self._actor(actor)
        self._require_admin_actor(actor_user)
        self._require_permission(actor_user, "approval.routing.manage")
        policy = self.repository.policy(policy_key)
        if not policy:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Policy Approval Routing tidak ditemukan.", 404
            )
        if policy["status"] != "DRAFT":
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Hanya draft policy yang dapat diaktifkan.", 409
            )
        configuration_steps = (
            ("COORDINATOR", "ADMIN")
            if policy["route_key"] == "coordinator_or_admin"
            else ROUTE_STEPS[policy["route_key"]]
        )
        for step_type in configuration_steps:
            if step_type != "COORDINATOR":
                self._resolved_assignments(
                    approval_type=policy["approval_type"],
                    scope_type=policy["scope_type"],
                    scope_id=policy["scope_id"],
                    step_type=step_type,
                    on_date=policy["effective_from"],
                )
        overlap_to = policy["effective_to"] or "9999-12-31"
        overlap = self.conn.execute(
            f"""
            SELECT id FROM approval_routing_policies
            WHERE tenant_id = ? AND approval_type = ? AND scope_type = ?
              AND COALESCE(scope_id, 0) = COALESCE(?, 0)
              AND status = 'ACTIVE' AND id <> ?
              AND {self._period_overlap_clause()}
            LIMIT 1
            """,
            (
                self.tenant_id,
                policy["approval_type"],
                policy["scope_type"],
                policy["scope_id"],
                policy["id"],
                overlap_to,
                policy["effective_from"],
            ),
        ).fetchone()
        if overlap:
            raise ApprovalRoutingError(
                "approval_policy_ambiguous", "Active policy overlap pada scope yang sama.", 409
            )
        now = _timestamp(self._now())
        self.conn.execute(
            """
            UPDATE approval_routing_policies
            SET status = 'ACTIVE', activated_by_user_id = ?, activated_at = ?,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'DRAFT'
            """,
            (actor_user.user_id, now, actor_user.user_id, now, self.tenant_id, policy["id"]),
        )
        return self.repository.policy(policy_key) or {}

    def preview_policy_readiness(
        self,
        policy_key: str,
        *,
        actor: Mapping[str, object] | object,
    ) -> dict:
        """Validate a draft policy's targets without activating it or creating tasks."""
        self._require_enabled()
        actor_user = self._actor(actor)
        self._require_admin_actor(actor_user)
        self._require_permission(actor_user, "approval.routing.manage")
        policy = self.repository.policy(policy_key)
        if not policy:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Policy Approval Routing tidak ditemukan.", 404
            )
        if policy["status"] != "DRAFT":
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Preview hanya tersedia untuk draft policy.", 409
            )
        target_steps = []
        issues = []
        configuration_steps = (
            ("COORDINATOR", "ADMIN")
            if policy["route_key"] == "coordinator_or_admin"
            else ROUTE_STEPS[policy["route_key"]]
        )
        for step_type in configuration_steps:
            if step_type == "COORDINATOR":
                target_steps.append(
                    {
                        "step_type": "COORDINATOR",
                        "assignment_key": None,
                        "user_id": None,
                        "status": "REQUIRES_EFFECTIVE_RESPONSIBILITY",
                    }
                )
                continue
            try:
                resolved = self._resolved_assignments(
                    approval_type=policy["approval_type"],
                    scope_type=policy["scope_type"],
                    scope_id=policy["scope_id"],
                    step_type=step_type,
                    on_date=policy["effective_from"],
                )
            except ApprovalRoutingError as error:
                issues.append(
                    {
                        "step_type": step_type,
                        "code": error.code,
                        "message": error.message,
                    }
                )
                continue
            primary = resolved["primary"]
            target_steps.append(
                {
                    "step_type": step_type,
                    "assignment_key": primary["assignment_key"],
                    "user_id": int(primary["user_id"]),
                    "status": "READY",
                    "backup_count": len(resolved["backups"]),
                }
            )
        return {
            "dry_run": True,
            "ready": not issues,
            "policy": {
                "policy_key": policy["policy_key"],
                "approval_type": policy["approval_type"],
                "scope_type": policy["scope_type"],
                "scope_id": policy["scope_id"],
                "route_key": policy["route_key"],
                "effective_from": policy["effective_from"],
                "status": policy["status"],
            },
            "route_context": (
                "after_coordinator"
                if "COORDINATOR" in ROUTE_STEPS[policy["route_key"]]
                else "direct"
            ),
            "target_steps": target_steps,
            "issues": issues,
            "activation_effect": "No policy, assignment, task, or domain record was changed.",
        }

    def deactivate_policy(
        self,
        policy_key: str,
        *,
        actor: Mapping[str, object] | object,
    ) -> dict:
        actor_user = self._actor(actor)
        self._require_admin_actor(actor_user)
        self._require_permission(actor_user, "approval.routing.manage")
        policy = self.repository.policy(policy_key)
        if not policy:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Policy Approval Routing tidak ditemukan.", 404
            )
        if policy["status"] != "ACTIVE":
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Hanya active policy yang dapat dinonaktifkan.", 409
            )
        now = _timestamp(self._now())
        self.conn.execute(
            """
            UPDATE approval_routing_policies
            SET status = 'INACTIVE', deactivated_by_user_id = ?, deactivated_at = ?,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'ACTIVE'
            """,
            (actor_user.user_id, now, actor_user.user_id, now, self.tenant_id, policy["id"]),
        )
        return self.repository.policy(policy_key) or {}

    def resolve_policy(
        self,
        approval_type: str,
        *,
        on_date: str,
        site_id: int | None = None,
        client_id: int | None = None,
        branch_id: int | None = None,
    ) -> dict:
        spec = self._approval_spec(approval_type)
        if not self.feature_enabled or not spec.policy_eligible:
            return {"resolved": False, "route_key": "legacy_current", "reason": "feature_or_type_disabled"}
        date_value = _date_key(on_date, field="Policy date")
        normalized_site = int(site_id or 0) or None
        normalized_branch = int(branch_id or 0) or None
        if normalized_site and normalized_branch and normalized_site != normalized_branch:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Legacy branch alias tidak cocok dengan site_id.", 422
            )
        normalized_site = normalized_site or normalized_branch
        normalized_client = int(client_id or 0) or None
        if normalized_site:
            site = self.conn.execute(
                "SELECT tenant_id, client_id FROM sites WHERE id = ?", (normalized_site,)
            ).fetchone()
            if not site or int(site["tenant_id"] or 0) != self.tenant_id:
                raise ApprovalRoutingError(
                    "approval_tenant_scope_denied", "Site policy tidak tersedia.", 403
                )
            derived_client = int(site["client_id"] or 0) or None
            if normalized_client and normalized_client != derived_client:
                raise ApprovalRoutingError(
                    "approval_tenant_scope_denied", "Client/Site policy tidak konsisten.", 403
                )
            normalized_client = derived_client
        elif normalized_client:
            self._scope("CLIENT", normalized_client)
        candidates = []
        if normalized_site:
            candidates.append(("SITE", normalized_site))
        if normalized_client:
            candidates.append(("CLIENT", normalized_client))
        candidates.append(("TENANT", None))
        for scope_type, scope_id in candidates:
            rows = self.conn.execute(
                """
                SELECT * FROM approval_routing_policies
                WHERE tenant_id = ? AND approval_type = ? AND scope_type = ?
                  AND COALESCE(scope_id, 0) = COALESCE(?, 0)
                  AND status = 'ACTIVE' AND effective_from <= ?
                  AND (effective_to IS NULL OR effective_to >= ?)
                ORDER BY version DESC, id DESC
                """,
                (
                    self.tenant_id,
                    spec.approval_type,
                    scope_type,
                    scope_id,
                    date_value,
                    date_value,
                ),
            ).fetchall()
            if len(rows) > 1:
                raise ApprovalRoutingError(
                    "approval_policy_ambiguous", "Lebih dari satu active policy ditemukan.", 409
                )
            if rows:
                return {"resolved": True, **dict(rows[0])}
        return {"resolved": False, "route_key": "legacy_current", "reason": "no_active_policy"}

    def create_instance(
        self,
        *,
        approval_type: str,
        domain_reference: str,
        domain_status: str,
        domain_revision: int,
        material_payload: Mapping[str, object],
        on_date: str,
        actor: Mapping[str, object] | object,
        requester_user_id: int | None = None,
        client_id: int | None = None,
        site_id: int | None = None,
        branch_id: int | None = None,
        coordinator_user_id: int | None = None,
    ) -> dict:
        actor_user = self._actor(actor)
        if not self.feature_enabled:
            return {"routed": False, "route_key": "legacy_current", "reason": "feature_disabled"}
        spec = self._approval_spec(approval_type)
        if not spec.policy_eligible:
            return {"routed": False, "route_key": "legacy_current", "reason": "type_not_eligible"}
        reference = str(domain_reference or "").strip()
        if not _KEY_PATTERN.fullmatch(reference):
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Opaque domain reference tidak valid.", 422
            )
        try:
            normalized_domain_revision = int(domain_revision)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Domain revision tidak valid.", 422
            ) from exc
        if normalized_domain_revision < 1 or not isinstance(material_payload, Mapping):
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Domain revision/material payload tidak valid.", 422
            )
        if domain_status not in spec.actionable_statuses:
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Status domain belum actionable.", 409
            )
        normalized_requester_user_id = int(requester_user_id or 0) or None
        if normalized_requester_user_id is not None:
            requester = self.conn.execute(
                "SELECT tenant_id, is_active FROM users WHERE id = ?",
                (normalized_requester_user_id,),
            ).fetchone()
            if (
                not requester
                or int(requester["tenant_id"] or 0) != self.tenant_id
                or int(requester["is_active"] or 0) != 1
            ):
                raise ApprovalRoutingError(
                    "approval_tenant_scope_denied",
                    "Requester Approval Routing tidak tersedia.",
                    403,
                )
        checksum = material_checksum(dict(material_payload))
        policy = self.resolve_policy(
            spec.approval_type,
            on_date=on_date,
            site_id=site_id,
            client_id=client_id,
            branch_id=branch_id,
        )
        if not policy.get("resolved"):
            return {"routed": False, "route_key": "legacy_current", "reason": policy.get("reason")}
        existing = self.conn.execute(
            """
            SELECT task_key, material_checksum, policy_id
            FROM approval_instances
            WHERE tenant_id = ? AND approval_type = ? AND domain_reference = ?
              AND domain_revision = ? AND routing_status IN ('ACTIVE', 'BLOCKED')
            LIMIT 1
            """,
            (self.tenant_id, spec.approval_type, reference, normalized_domain_revision),
        ).fetchone()
        if existing:
            if existing["material_checksum"] == checksum and int(existing["policy_id"]) == int(policy["id"]):
                return {"routed": True, "replayed": True, "task": self.repository.task(existing["task_key"])}
            raise ApprovalRoutingError(
                "approval_stale_revision", "Active routing instance memakai snapshot berbeda.", 409
            )
        route_steps = ROUTE_STEPS[policy["route_key"]]
        if policy["route_key"] == "coordinator_or_admin":
            coordinator_id = int(coordinator_user_id or 0)
            coordinator = self.conn.execute(
                "SELECT tenant_id, is_active FROM users WHERE id = ?", (coordinator_id,)
            ).fetchone()
            coordinator_ready = bool(
                coordinator
                and int(coordinator["tenant_id"] or 0) == self.tenant_id
                and int(coordinator["is_active"] or 0) == 1
                and coordinator_id != int(normalized_requester_user_id or 0)
            )
            route_steps = ("COORDINATOR",) if coordinator_ready else ("ADMIN",)
        if not route_steps:
            return {"routed": False, "route_key": "legacy_current", "reason": "legacy_policy"}
        target_steps: list[tuple[str, dict | None, int]] = []
        for step_type in route_steps:
            if step_type == "COORDINATOR":
                coordinator_id = int(coordinator_user_id or 0)
                coordinator = self.conn.execute(
                    "SELECT tenant_id, is_active FROM users WHERE id = ?", (coordinator_id,)
                ).fetchone()
                if not coordinator or int(coordinator["tenant_id"] or 0) != self.tenant_id or int(coordinator["is_active"] or 0) != 1:
                    raise ApprovalRoutingError(
                        "approval_assignment_required", "Coordinator snapshot belum tersedia.", 409
                    )
                target_steps.append((step_type, None, coordinator_id))
            else:
                resolved = self._resolved_assignments(
                    approval_type=spec.approval_type,
                    scope_type=policy["scope_type"],
                    scope_id=policy["scope_id"],
                    step_type=step_type,
                    on_date=on_date,
                )
                target_steps.append((step_type, resolved["primary"], int(resolved["primary"]["user_id"])))
        now_dt = self._now()
        now = _timestamp(now_dt)
        due_at = _timestamp(now_dt + timedelta(minutes=int(policy["sla_minutes"])))
        takeover_after = due_at if int(policy["takeover_after_sla"] or 0) == 1 else None
        task_key = _new_key("art")
        savepoint = f"approval_create_{secrets.token_hex(6)}"
        self.conn.execute(f"SAVEPOINT {savepoint}")
        try:
            cur = self.conn.execute(
                """
                INSERT INTO approval_instances (
                    task_key, tenant_id, approval_type, domain_reference,
                    domain_status, domain_revision, material_checksum, adapter_key,
                    adapter_version, policy_id, policy_key_snapshot, policy_version,
                    route_key, scope_type, scope_id, client_id, site_id,
                    requester_user_id, routing_status, current_step_sequence,
                    revision, sla_due_at, takeover_after_at, created_by_user_id,
                    created_at, updated_by_user_id, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                          'ACTIVE', 1, 1, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task_key,
                    self.tenant_id,
                    spec.approval_type,
                    reference,
                    domain_status,
                    normalized_domain_revision,
                    checksum,
                    spec.adapter_key,
                    policy["id"],
                    policy["policy_key"],
                    policy["version"],
                    policy["route_key"],
                    policy["scope_type"],
                    policy["scope_id"],
                    int(client_id or 0) or None,
                    int(site_id or branch_id or 0) or None,
                    normalized_requester_user_id,
                    due_at,
                    takeover_after,
                    actor_user.user_id,
                    now,
                    actor_user.user_id,
                    now,
                ),
            )
            instance_id = int(cur.lastrowid)
            self.repository.append_event(
                instance_id=instance_id,
                event_type="approval.policy.resolved",
                actor=actor_user,
                details={
                    "policy_key": policy["policy_key"],
                    "policy_version": policy["version"],
                    "route_key": policy["route_key"],
                    "scope_type": policy["scope_type"],
                    "scope_id": policy["scope_id"],
                },
                created_at=now,
            )
            for index, (step_type, assignment, user_id) in enumerate(target_steps, start=1):
                step = self.conn.execute(
                    """
                    INSERT INTO approval_steps (
                        step_key, tenant_id, instance_id, sequence, step_type,
                        status, assignment_id, original_assigned_user_id,
                        assigned_user_id, expected_domain_revision,
                        expected_material_checksum, due_at, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        _new_key("ars"),
                        self.tenant_id,
                        instance_id,
                        index,
                        step_type,
                        "PENDING" if index == 1 else "WAITING",
                        assignment["id"] if assignment else None,
                        user_id,
                        user_id,
                        normalized_domain_revision,
                        checksum,
                        due_at,
                        now,
                        now,
                    ),
                )
                self.repository.append_event(
                    instance_id=instance_id,
                    step_id=int(step.lastrowid),
                    event_type="approval.step.assigned",
                    actor=actor_user,
                    details={"sequence": index, "step_type": step_type, "assignment_role": "PRIMARY"},
                    created_at=now,
                )
            self.repository.append_event(
                instance_id=instance_id,
                event_type="approval.instance.created",
                actor=actor_user,
                details={"approval_type": spec.approval_type, "domain_revision": normalized_domain_revision},
                created_at=now,
            )
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        except Exception:
            self.conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            raise
        return {"routed": True, "replayed": False, "task": self.repository.task(task_key)}

    @staticmethod
    def _decision_payload_checksum(
        *,
        task_key: str,
        decision: str,
        reason_code: str | None,
        note: str | None,
        expected_routing_revision: int,
        expected_domain_revision: int,
    ) -> str:
        return material_checksum(
            {
                "task_key": task_key,
                "decision": decision,
                "reason_code": reason_code,
                "note": note,
                "expected_routing_revision": expected_routing_revision,
                "expected_domain_revision": expected_domain_revision,
            }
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
        domain_command: Callable[[sqlite3.Connection, str], Mapping[str, object]] | None = None,
    ) -> dict:
        self._require_enabled()
        actor_user = self._actor(actor)
        normalized_decision = str(decision or "").strip().upper()
        if normalized_decision not in {"APPROVE", "REJECT"}:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Decision hanya APPROVE atau REJECT.", 422
            )
        normalized_reason = str(reason_code or "").strip().upper() or None
        if normalized_reason and not _REASON_PATTERN.fullmatch(normalized_reason):
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Reason code tidak valid.", 422
            )
        if normalized_decision == "REJECT" and not normalized_reason:
            raise ApprovalRoutingError(
                "approval_reason_required", "Reason code wajib untuk reject.", 422
            )
        clean_note = _clean_note(note, field="Decision note")
        normalized_request_key = str(request_key or "").strip()
        if not _KEY_PATTERN.fullmatch(normalized_request_key):
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Request key tidak valid.", 422
            )
        try:
            expected_route_revision = int(expected_routing_revision)
            expected_domain = int(expected_domain_revision)
        except (TypeError, ValueError) as exc:
            raise ApprovalRoutingError(
                "approval_invalid_payload", "Expected revision tidak valid.", 422
            ) from exc
        payload_checksum = self._decision_payload_checksum(
            task_key=task_key,
            decision=normalized_decision,
            reason_code=normalized_reason,
            note=clean_note,
            expected_routing_revision=expected_route_revision,
            expected_domain_revision=expected_domain,
        )
        replay = self.conn.execute(
            """
            SELECT s.decision_payload_checksum, s.decision_result_json,
                   s.decided_by_user_id, i.approval_type
            FROM approval_steps s
            JOIN approval_instances i ON i.id = s.instance_id
              AND i.tenant_id = s.tenant_id
            WHERE s.tenant_id = ? AND s.decision_request_key = ?
            LIMIT 1
            """,
            (self.tenant_id, normalized_request_key),
        ).fetchone()
        if replay:
            if int(replay["decided_by_user_id"] or 0) != actor_user.user_id:
                raise ApprovalRoutingError(
                    "approval_task_not_found", "Task Approval Routing tidak ditemukan.", 404
                )
            replay_spec = self._approval_spec(replay["approval_type"])
            self._require_permission(actor_user, "approval.routine.decide")
            self._require_permission(actor_user, replay_spec.decision_permission)
            if replay["decision_payload_checksum"] != payload_checksum:
                raise ApprovalRoutingError(
                    "approval_duplicate_request_mismatch",
                    "Request key telah dipakai untuk command berbeda.",
                    409,
                )
            result = _parse_json(replay["decision_result_json"], {})
            if isinstance(result, dict):
                result["replayed"] = True
            return result if isinstance(result, dict) else {"replayed": True}
        task = self.repository.task(task_key)
        if not task:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Approval Routing tidak ditemukan.", 404
            )
        if task["routing_status"] not in {"ACTIVE", "BLOCKED"}:
            raise ApprovalRoutingError(
                "approval_domain_not_actionable", "Task tidak lagi actionable.", 409
            )
        if int(task["revision"]) != expected_route_revision or int(task["domain_revision"]) != expected_domain:
            raise ApprovalRoutingError(
                "approval_stale_revision", "Task telah berubah. Muat ulang sebelum melanjutkan.", 409
            )
        step = next(
            (row for row in task["steps"] if int(row["sequence"]) == int(task["current_step_sequence"])),
            None,
        )
        if not step or step["status"] != "PENDING":
            raise ApprovalRoutingError(
                "approval_decision_conflict", "Pending step tidak tersedia.", 409
            )
        if int(step["assigned_user_id"]) != actor_user.user_id:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Approval Routing tidak ditemukan.", 404
            )
        spec = self._approval_spec(task["approval_type"])
        self._require_permission(actor_user, "approval.routine.decide")
        self._require_permission(actor_user, spec.decision_permission)
        if task["requester_user_id"] and int(task["requester_user_id"]) == actor_user.user_id:
            raise ApprovalRoutingError(
                "approval_self_decision_denied", "Requester tidak boleh memutuskan request sendiri.", 403
            )
        prior_actor = self.conn.execute(
            """
            SELECT 1 FROM approval_steps
            WHERE tenant_id = ? AND instance_id = ? AND decided_by_user_id = ?
              AND status IN ('APPROVED', 'REJECTED') LIMIT 1
            """,
            (self.tenant_id, task["id"], actor_user.user_id),
        ).fetchone()
        if prior_actor:
            raise ApprovalRoutingError(
                "approval_separation_of_duties_denied",
                "Actor yang sama tidak boleh menyelesaikan dua layer.",
                409,
            )
        terminal = normalized_decision == "REJECT" or int(step["sequence"]) == len(task["steps"])
        if terminal and domain_command is None:
            raise ApprovalRoutingError(
                "approval_domain_unavailable", "Owner-domain command wajib untuk terminal decision.", 503
            )
        now = _timestamp(self._now())
        savepoint = f"approval_decision_{secrets.token_hex(6)}"
        self.conn.execute(f"SAVEPOINT {savepoint}")
        try:
            cas = self.conn.execute(
                """
                UPDATE approval_instances
                SET revision = revision + 1, updated_by_user_id = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND revision = ?
                  AND routing_status IN ('ACTIVE', 'BLOCKED')
                """,
                (
                    actor_user.user_id,
                    now,
                    self.tenant_id,
                    task["id"],
                    expected_route_revision,
                ),
            )
            if cas.rowcount != 1:
                raise ApprovalRoutingError(
                    "approval_stale_revision", "Task telah diproses actor lain.", 409
                )
            domain_result: dict = {}
            if terminal:
                returned = domain_command(self.conn, normalized_decision) if domain_command else None
                if not isinstance(returned, Mapping) or returned.get("committed") is not True:
                    raise ApprovalRoutingError(
                        "approval_domain_unavailable", "Owner-domain tidak mengonfirmasi commit.", 503
                    )
                domain_result = dict(returned)
                try:
                    result_revision = int(domain_result.get("domain_revision") or 0)
                except (TypeError, ValueError) as exc:
                    raise ApprovalRoutingError(
                        "approval_domain_unavailable", "Owner-domain revision tidak valid.", 503
                    ) from exc
                result_checksum = str(domain_result.get("material_checksum") or "")
                result_status = str(domain_result.get("domain_status") or "").strip()
                if result_revision <= expected_domain or not _CHECKSUM_PATTERN.fullmatch(result_checksum) or not result_status:
                    raise ApprovalRoutingError(
                        "approval_domain_unavailable", "Owner-domain result tidak lengkap.", 503
                    )
            step_status = "APPROVED" if normalized_decision == "APPROVE" else "REJECTED"
            event_type = "approval.step.approved" if normalized_decision == "APPROVE" else "approval.step.rejected"
            result = {
                "ok": True,
                "task_key": task_key,
                "decision": normalized_decision,
                "routing_revision": expected_route_revision + 1,
                "domain_revision": int(domain_result.get("domain_revision") or task["domain_revision"]),
                "replayed": False,
                "next_action": "COMPLETED" if terminal else "WAITING_NEXT_STEP",
            }
            updated_step = self.conn.execute(
                """
                UPDATE approval_steps
                SET status = ?, decision = ?, reason_code = ?, decision_note = ?,
                    decided_by_user_id = ?, decided_at = ?, decision_request_key = ?,
                    decision_payload_checksum = ?, decision_result_json = ?, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND status = 'PENDING'
                """,
                (
                    step_status,
                    normalized_decision,
                    normalized_reason,
                    clean_note,
                    actor_user.user_id,
                    now,
                    normalized_request_key,
                    payload_checksum,
                    _json_text(result),
                    now,
                    self.tenant_id,
                    step["id"],
                ),
            )
            if updated_step.rowcount != 1:
                raise ApprovalRoutingError(
                    "approval_decision_conflict", "Pending step telah diproses.", 409
                )
            self.repository.append_event(
                instance_id=task["id"],
                step_id=step["id"],
                event_type=event_type,
                actor=actor_user,
                reason_code=normalized_reason,
                details={"sequence": step["sequence"], "decision": normalized_decision},
                correlation_key=material_checksum(normalized_request_key)[:24],
                created_at=now,
            )
            if terminal:
                self.conn.execute(
                    """
                    UPDATE approval_instances
                    SET routing_status = 'COMPLETED', domain_status = ?,
                        domain_revision = ?, material_checksum = ?, completed_at = ?,
                        updated_by_user_id = ?, updated_at = ?
                    WHERE tenant_id = ? AND id = ?
                    """,
                    (
                        domain_result["domain_status"],
                        domain_result["domain_revision"],
                        domain_result["material_checksum"],
                        now,
                        actor_user.user_id,
                        now,
                        self.tenant_id,
                        task["id"],
                    ),
                )
                if normalized_decision == "REJECT":
                    waiting = self.conn.execute(
                        """
                        SELECT id, sequence FROM approval_steps
                        WHERE tenant_id = ? AND instance_id = ? AND status = 'WAITING'
                        """,
                        (self.tenant_id, task["id"]),
                    ).fetchall()
                    self.conn.execute(
                        """
                        UPDATE approval_steps SET status = 'INVALIDATED', updated_at = ?
                        WHERE tenant_id = ? AND instance_id = ? AND status = 'WAITING'
                        """,
                        (now, self.tenant_id, task["id"]),
                    )
                    for waiting_step in waiting:
                        self.repository.append_event(
                            instance_id=task["id"],
                            step_id=waiting_step["id"],
                            event_type="approval.step.invalidated",
                            actor=actor_user,
                            reason_code="PRIOR_STEP_REJECTED",
                            details={"sequence": waiting_step["sequence"]},
                            created_at=now,
                        )
                self.repository.append_event(
                    instance_id=task["id"],
                    event_type="approval.instance.completed",
                    actor=actor_user,
                    details={"decision": normalized_decision, "domain_status": domain_result["domain_status"]},
                    created_at=now,
                )
            else:
                next_sequence = int(step["sequence"]) + 1
                next_step = self.conn.execute(
                    """
                    SELECT id, step_type FROM approval_steps
                    WHERE tenant_id = ? AND instance_id = ? AND sequence = ? AND status = 'WAITING'
                    """,
                    (self.tenant_id, task["id"], next_sequence),
                ).fetchone()
                if not next_step:
                    raise ApprovalRoutingError(
                        "approval_internal_failure", "Next routing step tidak tersedia.", 500
                    )
                self.conn.execute(
                    "UPDATE approval_steps SET status = 'PENDING', updated_at = ? WHERE id = ?",
                    (now, next_step["id"]),
                )
                self.conn.execute(
                    """
                    UPDATE approval_instances
                    SET routing_status = 'ACTIVE', current_step_sequence = ?,
                        updated_by_user_id = ?, updated_at = ?
                    WHERE tenant_id = ? AND id = ?
                    """,
                    (next_sequence, actor_user.user_id, now, self.tenant_id, task["id"]),
                )
                self.repository.append_event(
                    instance_id=task["id"],
                    step_id=next_step["id"],
                    event_type="approval.step.assigned",
                    actor=actor_user,
                    details={"sequence": next_sequence, "step_type": next_step["step_type"]},
                    created_at=now,
                )
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
        except Exception:
            self.conn.execute(f"ROLLBACK TO SAVEPOINT {savepoint}")
            self.conn.execute(f"RELEASE SAVEPOINT {savepoint}")
            raise
        return result

    def takeover(
        self,
        task_key: str,
        *,
        expected_routing_revision: int,
        reason_code: str,
        note: str,
        actor: Mapping[str, object] | object,
    ) -> dict:
        self._require_enabled()
        actor_user = self._actor(actor)
        self._require_admin_actor(actor_user)
        self._require_permission(actor_user, "approval.takeover")
        normalized_reason = str(reason_code or "").strip().upper()
        if not _REASON_PATTERN.fullmatch(normalized_reason):
            raise ApprovalRoutingError(
                "approval_reason_required", "Reason code takeover wajib valid.", 422
            )
        clean_note = _clean_note(note, required=True, field="Takeover note")
        task = self.repository.task(task_key)
        if not task:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Approval Routing tidak ditemukan.", 404
            )
        if task["routing_status"] not in {"ACTIVE", "BLOCKED"} or int(task["revision"]) != int(expected_routing_revision):
            raise ApprovalRoutingError(
                "approval_stale_revision", "Task takeover telah berubah.", 409
            )
        if not task["takeover_after_at"] or self._now() < datetime.fromisoformat(task["takeover_after_at"]):
            raise ApprovalRoutingError(
                "approval_task_blocked", "Takeover belum tersedia sebelum SLA.", 409
            )
        if task["requester_user_id"] and int(task["requester_user_id"]) == actor_user.user_id:
            raise ApprovalRoutingError(
                "approval_self_decision_denied", "Requester tidak boleh takeover task sendiri.", 403
            )
        step = next(
            (row for row in task["steps"] if int(row["sequence"]) == int(task["current_step_sequence"])),
            None,
        )
        if not step or step["status"] != "PENDING":
            raise ApprovalRoutingError(
                "approval_decision_conflict", "Pending step takeover tidak tersedia.", 409
            )
        now = _timestamp(self._now())
        cas = self.conn.execute(
            """
            UPDATE approval_instances
            SET revision = revision + 1, routing_status = 'ACTIVE',
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ?
              AND routing_status IN ('ACTIVE', 'BLOCKED')
            """,
            (actor_user.user_id, now, self.tenant_id, task["id"], expected_routing_revision),
        )
        if cas.rowcount != 1:
            raise ApprovalRoutingError(
                "approval_stale_revision", "Task takeover telah diproses actor lain.", 409
            )
        self.conn.execute(
            """
            UPDATE approval_steps
            SET assigned_user_id = ?, assignment_id = NULL, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND status = 'PENDING'
            """,
            (actor_user.user_id, now, self.tenant_id, step["id"]),
        )
        self.repository.append_event(
            instance_id=task["id"],
            step_id=step["id"],
            event_type="approval.takeover.completed",
            actor=actor_user,
            reason_code=normalized_reason,
            details={
                "previous_assignee_digest": material_checksum(step["assigned_user_id"])[:16],
                "note": _redact_text(clean_note),
            },
            created_at=now,
        )
        return self.repository.task(task_key) or {}

    def process_sla(self, *, at: datetime | None = None) -> dict:
        self._require_enabled()
        now_dt = at or self._now()
        if now_dt.tzinfo is not None:
            now_dt = now_dt.astimezone(timezone.utc).replace(tzinfo=None)
        now = _timestamp(now_dt)
        rows = self.conn.execute(
            """
            SELECT i.*, s.id AS step_id, s.step_type, s.assigned_user_id,
                   s.assignment_id, s.reminder_sent_at, s.escalated_at
            FROM approval_instances i
            JOIN approval_steps s ON s.instance_id = i.id
              AND s.sequence = i.current_step_sequence
            WHERE i.tenant_id = ? AND i.routing_status IN ('ACTIVE', 'BLOCKED')
              AND s.status = 'PENDING' AND s.due_at <= ?
            ORDER BY s.due_at, i.id
            """,
            (self.tenant_id, now),
        ).fetchall()
        result = {"checked": len(rows), "reminders": 0, "escalations": 0, "reassignments": 0, "auto_approved": 0}
        on_date = now_dt.date().isoformat()
        for row in rows:
            if not row["reminder_sent_at"]:
                self.conn.execute(
                    "UPDATE approval_steps SET reminder_sent_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, row["step_id"]),
                )
                self.repository.append_event(
                    instance_id=row["id"],
                    step_id=row["step_id"],
                    event_type="approval.sla.reminder_due",
                    details={"sequence": row["current_step_sequence"]},
                    dedupe_key=f"reminder:{row['step_id']}",
                    created_at=now,
                )
                result["reminders"] += 1
            if row["escalated_at"]:
                continue
            backup = None
            if row["step_type"] in {"SUPERVISOR", "ADMIN"}:
                backups = self._resolved_backups(
                    approval_type=row["approval_type"],
                    scope_type=row["scope_type"],
                    scope_id=row["scope_id"],
                    step_type=row["step_type"],
                    on_date=on_date,
                )
                backup = next(
                    (item for item in backups if int(item["user_id"]) != int(row["assigned_user_id"])),
                    None,
                )
            if backup:
                self.conn.execute(
                    """
                    UPDATE approval_steps
                    SET assigned_user_id = ?, assignment_id = ?, escalated_at = ?, updated_at = ?
                    WHERE id = ? AND escalated_at IS NULL
                    """,
                    (backup["user_id"], backup["id"], now, now, row["step_id"]),
                )
                self.repository.append_event(
                    instance_id=row["id"],
                    step_id=row["step_id"],
                    event_type="approval.assignment.reassigned",
                    details={"assignment_role": "BACKUP", "priority": backup["priority"]},
                    created_at=now,
                )
                result["reassignments"] += 1
                new_status = "ACTIVE"
            else:
                self.conn.execute(
                    "UPDATE approval_steps SET escalated_at = ?, updated_at = ? WHERE id = ? AND escalated_at IS NULL",
                    (now, now, row["step_id"]),
                )
                new_status = "BLOCKED"
                self.repository.append_event(
                    instance_id=row["id"],
                    step_id=row["step_id"],
                    event_type="approval.instance.blocked",
                    reason_code="APPROVER_UNAVAILABLE",
                    details={"sequence": row["current_step_sequence"]},
                    dedupe_key=f"blocked:{row['step_id']}",
                    created_at=now,
                )
            self.conn.execute(
                """
                UPDATE approval_instances
                SET routing_status = ?, revision = revision + 1, updated_at = ?
                WHERE tenant_id = ? AND id = ? AND routing_status IN ('ACTIVE', 'BLOCKED')
                """,
                (new_status, now, self.tenant_id, row["id"]),
            )
            self.repository.append_event(
                instance_id=row["id"],
                step_id=row["step_id"],
                event_type="approval.sla.escalated",
                details={"reassigned_to_backup": bool(backup)},
                dedupe_key=f"escalation:{row['step_id']}",
                created_at=now,
            )
            result["escalations"] += 1
        return result

    def check_consistency(
        self,
        task_key: str,
        *,
        domain_status: str,
        domain_revision: int,
        material_checksum_value: str,
    ) -> dict:
        self._require_enabled()
        task = self.repository.task(task_key)
        if not task:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Approval Routing tidak ditemukan.", 404
            )
        issues = []
        if str(domain_status) != str(task["domain_status"]):
            issues.append("DOMAIN_STATUS_MISMATCH")
        if int(domain_revision) != int(task["domain_revision"]):
            issues.append("DOMAIN_REVISION_MISMATCH")
        if str(material_checksum_value) != str(task["material_checksum"]):
            issues.append("MATERIAL_CHECKSUM_MISMATCH")
        now = _timestamp(self._now())
        state = "MISMATCH" if issues else "CONSISTENT"
        self.conn.execute(
            """
            UPDATE approval_instances
            SET consistency_checked_at = ?, consistency_state = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ?
            """,
            (now, state, now, self.tenant_id, task["id"]),
        )
        if issues:
            dedupe = material_checksum(
                {
                    "issues": issues,
                    "domain_status": domain_status,
                    "domain_revision": domain_revision,
                    "material_checksum": material_checksum_value,
                }
            )[:32]
            self.repository.append_event(
                instance_id=task["id"],
                event_type="approval.consistency.mismatch_detected",
                details={"issues": issues},
                dedupe_key=dedupe,
                created_at=now,
            )
        return {"consistent": not issues, "issues": issues, "routing_mutation": "consistency_metadata_only"}

    def invalidate(
        self,
        task_key: str,
        *,
        expected_routing_revision: int,
        reason_code: str,
        actor: Mapping[str, object] | object,
    ) -> dict:
        self._require_enabled()
        actor_user = self._actor(actor)
        normalized_reason = str(reason_code or "").strip().upper()
        if not _REASON_PATTERN.fullmatch(normalized_reason):
            raise ApprovalRoutingError(
                "approval_reason_required", "Reason invalidation wajib valid.", 422
            )
        task = self.repository.task(task_key)
        if not task:
            raise ApprovalRoutingError(
                "approval_task_not_found", "Task Approval Routing tidak ditemukan.", 404
            )
        now = _timestamp(self._now())
        cas = self.conn.execute(
            """
            UPDATE approval_instances
            SET routing_status = 'INVALIDATED', invalidated_at = ?, revision = revision + 1,
                updated_by_user_id = ?, updated_at = ?
            WHERE tenant_id = ? AND id = ? AND revision = ?
              AND routing_status IN ('ACTIVE', 'BLOCKED')
            """,
            (
                now,
                actor_user.user_id,
                now,
                self.tenant_id,
                task["id"],
                expected_routing_revision,
            ),
        )
        if cas.rowcount != 1:
            raise ApprovalRoutingError(
                "approval_stale_revision", "Task invalidation telah berubah.", 409
            )
        open_steps = self.conn.execute(
            "SELECT id FROM approval_steps WHERE tenant_id = ? AND instance_id = ? AND status IN ('WAITING', 'PENDING')",
            (self.tenant_id, task["id"]),
        ).fetchall()
        self.conn.execute(
            """
            UPDATE approval_steps SET status = 'INVALIDATED', updated_at = ?
            WHERE tenant_id = ? AND instance_id = ? AND status IN ('WAITING', 'PENDING')
            """,
            (now, self.tenant_id, task["id"]),
        )
        for step in open_steps:
            self.repository.append_event(
                instance_id=task["id"],
                step_id=step["id"],
                event_type="approval.step.invalidated",
                actor=actor_user,
                reason_code=normalized_reason,
                created_at=now,
            )
        self.repository.append_event(
            instance_id=task["id"],
            event_type="approval.instance.invalidated",
            actor=actor_user,
            reason_code=normalized_reason,
            created_at=now,
        )
        return self.repository.task(task_key) or {}
