from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .bulk_preview import EmployeeBulkPreviewService
from .core_service import MovementService
from .errors import (
    EmployeeBulkConflict,
    EmployeeServiceError,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .permissions import EmployeeActor


MOVEMENT_BATCH_ACTION = "MOVEMENT"
MOVEMENT_BATCH_LIMIT = 50
MOVEMENT_PREVIEW_TTL_MINUTES = 30
MOVEMENT_BATCH_STATUSES = {
    "PREVIEWED",
    "EXECUTING",
    "COMPLETED",
    "FAILED",
    "STALE",
    "EXPIRED",
}

AuditHook = Callable[[dict], None]


def ensure_employee_bulk_phase_i_schema(conn: sqlite3.Connection) -> None:
    """Create only additive Phase I batch coordination persistence."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_bulk_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            action TEXT NOT NULL CHECK (action IN ('MOVEMENT','RESIGN','ARCHIVE','ACCOUNT_PROVISION')),
            status TEXT NOT NULL CHECK (status IN ('PREVIEWED','EXECUTING','COMPLETED','FAILED','STALE','EXPIRED')),
            actor_user_id INTEGER NOT NULL,
            selected_count INTEGER NOT NULL,
            eligible_count INTEGER NOT NULL DEFAULT 0,
            blocked_count INTEGER NOT NULL DEFAULT 0,
            request_payload_json TEXT NOT NULL,
            selected_employee_ids_json TEXT NOT NULL,
            preview_digest TEXT NOT NULL,
            preview_token_hash TEXT NOT NULL UNIQUE,
            preview_expires_at TEXT NOT NULL,
            idempotency_key_hash TEXT,
            result_json TEXT,
            failure_code TEXT,
            failure_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            executed_at TEXT,
            UNIQUE(tenant_id, actor_user_id, action, idempotency_key_hash),
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_bulk_batch_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            row_order INTEGER NOT NULL,
            preview_outcome TEXT NOT NULL CHECK (preview_outcome IN ('ELIGIBLE','BLOCKED')),
            expected_version TEXT,
            preview_payload_json TEXT NOT NULL,
            result_status TEXT,
            movement_request_id INTEGER,
            error_code TEXT,
            error_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(batch_id, employee_id),
            UNIQUE(batch_id, row_order),
            FOREIGN KEY (batch_id) REFERENCES employee_bulk_batches(id) ON DELETE CASCADE,
            FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY (movement_request_id) REFERENCES employee_movement_requests(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_bulk_batch_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            tenant_id INTEGER NOT NULL,
            actor_user_id INTEGER NOT NULL,
            event_type TEXT NOT NULL,
            event_payload_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY (batch_id) REFERENCES employee_bulk_batches(id) ON DELETE CASCADE,
            FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_bulk_batches_tenant_status ON employee_bulk_batches(tenant_id, action, status, created_at DESC)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_bulk_batches_actor ON employee_bulk_batches(actor_user_id, created_at DESC)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_bulk_items_employee ON employee_bulk_batch_items(employee_id, batch_id)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_bulk_events_batch ON employee_bulk_batch_events(batch_id, id)"
    )


class EmployeeBulkMovementCoordinator:
    """Phase I coordinator; creates canonical individual Movement Drafts atomically."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        audit_hook: AuditHook | None = None,
        now_factory: Callable[[], datetime] | None = None,
        source: str = "employee_bulk_movement_phase_i",
    ):
        self.conn = conn
        self.audit_hook = audit_hook or (lambda _event: None)
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))
        self.source = str(source or "employee_bulk_movement_phase_i")[:100]

    @staticmethod
    def _json_dump(value: Any) -> str:
        return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), default=str)

    @staticmethod
    def _json_load(value: str | None, fallback: Any) -> Any:
        if not value:
            return fallback
        try:
            parsed = json.loads(value)
        except (TypeError, ValueError, json.JSONDecodeError):
            return fallback
        return parsed

    @classmethod
    def _hash_payload(cls, value: Any) -> str:
        return hashlib.sha256(cls._json_dump(value).encode("utf-8")).hexdigest()

    @staticmethod
    def _hash_secret(value: str) -> str:
        return hashlib.sha256(value.encode("utf-8")).hexdigest()

    def _now(self) -> datetime:
        value = self.now_factory()
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def _now_text(self) -> str:
        return self._now().isoformat(timespec="seconds")

    @staticmethod
    def _normalize_ids(raw_ids: Any) -> list[int]:
        if not isinstance(raw_ids, list):
            raise EmployeeValidationError(
                "employee_ids wajib berupa daftar Employee ID.",
                details={"field": "employee_ids"},
            )
        normalized: list[int] = []
        seen: set[int] = set()
        for value in raw_ids:
            if isinstance(value, bool):
                raise EmployeeValidationError("Employee ID wajib berupa angka positif.")
            try:
                employee_id = int(value)
            except (TypeError, ValueError) as exc:
                raise EmployeeValidationError("Employee ID wajib berupa angka positif.") from exc
            if employee_id <= 0:
                raise EmployeeValidationError("Employee ID wajib berupa angka positif.")
            if employee_id not in seen:
                seen.add(employee_id)
                normalized.append(employee_id)
        if not normalized:
            raise EmployeeValidationError("Pilih minimal satu Employee.")
        if len(normalized) > MOVEMENT_BATCH_LIMIT:
            raise EmployeeValidationError(
                f"Maksimum {MOVEMENT_BATCH_LIMIT} Employee untuk Movement.",
                details={"limit": MOVEMENT_BATCH_LIMIT, "selected_count": len(normalized)},
            )
        return normalized

    @staticmethod
    def _assert_actor(actor: Any, tenant_id: int) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.role not in {"owner", "hr_superadmin"}:
            if normalized.tenant_id is None or int(normalized.tenant_id) != int(tenant_id):
                raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
            if "employee_movement.create" not in normalized.permissions:
                raise EmployeeServiceForbidden(
                    "Role tidak memiliki permission untuk membuat Movement Draft."
                )
        if normalized.user_id is None:
            raise EmployeeServiceForbidden("Actor Movement tidak valid.")
        return normalized

    @staticmethod
    def _movement_payload(raw: Any) -> dict:
        if not isinstance(raw, dict):
            raise EmployeeValidationError(
                "Konfigurasi Movement wajib diisi.",
                details={"field": "movement"},
            )
        payload = {
            "movement_type": raw.get("movement_type"),
            "effective_date": raw.get("effective_date"),
            "reason": raw.get("reason"),
            "notes": raw.get("notes"),
            "items": raw.get("items"),
        }
        if not isinstance(payload["items"], list):
            raise EmployeeValidationError(
                "Target perubahan Movement wajib berupa daftar.",
                details={"field": "movement.items"},
            )
        return payload

    def _employee_versions(self, employee_ids: list[int]) -> dict[int, dict]:
        placeholders = ",".join("?" for _ in employee_ids)
        rows = self.conn.execute(
            f"""
            SELECT e.id, e.is_active, e.updated_at AS employee_updated_at,
                   ee.employment_status, ee.updated_at AS employment_updated_at
            FROM employees e
            LEFT JOIN employee_employments ee
              ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id IN ({placeholders}) AND e.deleted_at IS NULL
            """,
            tuple(employee_ids),
        ).fetchall()
        versions = {
            int(row["id"]): {
                "employee_id": int(row["id"]),
                "root_active": int(row["is_active"] or 0),
                "employee_updated_at": row["employee_updated_at"],
                "employment_status": row["employment_status"],
                "employment_updated_at": row["employment_updated_at"],
            }
            for row in rows
        }
        movement_rows = self.conn.execute(
            f"""
            SELECT employee_id, id, request_status, effective_date, updated_at
            FROM employee_movement_requests
            WHERE employee_id IN ({placeholders})
              AND deleted_at IS NULL
              AND request_status IN ('DRAFT','PENDING_APPROVAL','APPROVED','SCHEDULED','FAILED')
            ORDER BY employee_id, id
            """,
            tuple(employee_ids),
        ).fetchall()
        for row in movement_rows:
            versions.setdefault(int(row["employee_id"]), {})
            versions[int(row["employee_id"])].setdefault("open_movements", []).append(
                {
                    "id": int(row["id"]),
                    "status": row["request_status"],
                    "effective_date": row["effective_date"],
                    "updated_at": row["updated_at"],
                }
            )
        return versions

    def _version_hash(self, employee_id: int, prepared: dict, versions: dict[int, dict]) -> str:
        structure_refs = (prepared.get("conflict_check") or {}).get("structure_refs") or {}
        return self._hash_payload(
            {
                "row": versions.get(employee_id) or {},
                "movement_type": prepared.get("movement_type"),
                "effective_date": prepared.get("effective_date"),
                "items": prepared.get("items") or [],
                "structure_refs": structure_refs,
            }
        )

    @staticmethod
    def _safe_issue(exc: EmployeeServiceError) -> dict:
        return {
            "code": exc.code,
            "message": exc.message,
            "details": exc.details,
        }

    @staticmethod
    def _safe_prepared(prepared: dict) -> dict:
        return {
            "employee_id": prepared.get("employee_id"),
            "movement_type": prepared.get("movement_type"),
            "effective_date": prepared.get("effective_date"),
            "items": prepared.get("items") or [],
            "before_snapshot": prepared.get("before_snapshot") or {},
            "after_snapshot": prepared.get("after_snapshot") or {},
            "conflict_check": prepared.get("conflict_check") or {},
        }

    def _event(
        self,
        *,
        batch_id: int,
        tenant_id: int,
        actor_user_id: int,
        event_type: str,
        payload: dict | None = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO employee_bulk_batch_events (
                batch_id, tenant_id, actor_user_id, event_type,
                event_payload_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                batch_id,
                tenant_id,
                actor_user_id,
                event_type,
                self._json_dump(payload or {}),
                self._now_text(),
            ),
        )

    def preview(
        self,
        actor: Any,
        *,
        tenant_id: int,
        employee_ids: Any,
        movement: Any,
    ) -> dict:
        actor_user = self._assert_actor(actor, int(tenant_id))
        normalized_ids = self._normalize_ids(employee_ids)
        movement_payload = self._movement_payload(movement)
        base_preview = EmployeeBulkPreviewService(self.conn).preview(
            actor,
            tenant_id=int(tenant_id),
            action="movement",
            employee_ids=normalized_ids,
        )
        base_by_id = {int(item["employee_id"]): item for item in base_preview["items"]}
        versions = self._employee_versions(normalized_ids)
        movement_service = MovementService(self.conn)
        preview_items: list[dict] = []

        for employee_id in normalized_ids:
            base = base_by_id[employee_id]
            blockers = list(base.get("blockers") or [])
            warnings = list(base.get("warnings") or [])
            prepared: dict = {}
            expected_version: str | None = None
            if not blockers:
                try:
                    prepared = movement_service.preview_request(
                        actor,
                        {"employee_id": employee_id, **movement_payload},
                    )
                    expected_version = self._version_hash(
                        employee_id,
                        prepared,
                        versions,
                    )
                except EmployeeServiceNotFound:
                    raise
                except EmployeeServiceError as exc:
                    blockers.append(self._safe_issue(exc))
            outcome = "blocked" if blockers else "eligible"
            preview_items.append(
                {
                    "employee_id": employee_id,
                    "employee_number": base.get("employee_number") or "-",
                    "full_name": base.get("full_name") or "-",
                    "work_email": base.get("work_email") or "",
                    "employment_status": base.get("employment_status") or "unknown",
                    "account_state": base.get("account_state") or "unknown",
                    "outcome": outcome,
                    "blockers": blockers,
                    "warnings": warnings,
                    "expected_version": expected_version,
                    "movement_preview": self._safe_prepared(prepared) if prepared else {},
                }
            )

        eligible_count = sum(item["outcome"] == "eligible" for item in preview_items)
        blocked_count = len(preview_items) - eligible_count
        preview_token = secrets.token_urlsafe(32)
        token_hash = self._hash_secret(preview_token)
        created_at = self._now()
        expires_at = created_at + timedelta(minutes=MOVEMENT_PREVIEW_TTL_MINUTES)
        digest_payload = {
            "tenant_id": int(tenant_id),
            "actor_user_id": actor_user.user_id,
            "employee_ids": normalized_ids,
            "movement": movement_payload,
            "items": [
                {
                    "employee_id": item["employee_id"],
                    "outcome": item["outcome"],
                    "expected_version": item["expected_version"],
                    "movement_preview": item["movement_preview"],
                    "blockers": item["blockers"],
                }
                for item in preview_items
            ],
        }
        preview_digest = self._hash_payload(digest_payload)
        cursor = self.conn.execute(
            """
            INSERT INTO employee_bulk_batches (
                tenant_id, action, status, actor_user_id, selected_count,
                eligible_count, blocked_count, request_payload_json,
                selected_employee_ids_json, preview_digest, preview_token_hash,
                preview_expires_at, created_at, updated_at
            ) VALUES (?, 'MOVEMENT', 'PREVIEWED', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(tenant_id),
                actor_user.user_id,
                len(normalized_ids),
                eligible_count,
                blocked_count,
                self._json_dump(movement_payload),
                self._json_dump(normalized_ids),
                preview_digest,
                token_hash,
                expires_at.isoformat(timespec="seconds"),
                created_at.isoformat(timespec="seconds"),
                created_at.isoformat(timespec="seconds"),
            ),
        )
        batch_id = int(cursor.lastrowid)
        for row_order, item in enumerate(preview_items, start=1):
            persisted_preview = {
                "outcome": item["outcome"],
                "blockers": item["blockers"],
                "warnings": item["warnings"],
                "movement_preview": item["movement_preview"],
            }
            self.conn.execute(
                """
                INSERT INTO employee_bulk_batch_items (
                    batch_id, employee_id, row_order, preview_outcome,
                    expected_version, preview_payload_json, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    item["employee_id"],
                    row_order,
                    item["outcome"].upper(),
                    item["expected_version"],
                    self._json_dump(persisted_preview),
                    created_at.isoformat(timespec="seconds"),
                    created_at.isoformat(timespec="seconds"),
                ),
            )
        self._event(
            batch_id=batch_id,
            tenant_id=int(tenant_id),
            actor_user_id=int(actor_user.user_id),
            event_type="PREVIEW_CREATED",
            payload={
                "selected_count": len(normalized_ids),
                "eligible_count": eligible_count,
                "blocked_count": blocked_count,
                "preview_digest": preview_digest,
            },
        )
        return {
            "phase": "I",
            "action": "movement",
            "action_label": "Buat Movement Draft",
            "read_only": False,
            "batch_id": batch_id,
            "preview_token": preview_token,
            "preview_digest": preview_digest,
            "preview_expires_at": expires_at.isoformat(timespec="seconds"),
            "selected_count": len(normalized_ids),
            "eligible_count": eligible_count,
            "blocked_count": blocked_count,
            "unchanged_count": 0,
            "execute_available": blocked_count == 0 and eligible_count > 0,
            "items": preview_items,
        }

    def _batch_by_token(self, token: str, tenant_id: int) -> dict:
        token_text = str(token or "").strip()
        if not token_text:
            raise EmployeeValidationError(
                "Preview token wajib diisi.",
                details={"field": "preview_token"},
            )
        row = self.conn.execute(
            """
            SELECT * FROM employee_bulk_batches
            WHERE preview_token_hash=? AND tenant_id=? AND action='MOVEMENT'
            LIMIT 1
            """,
            (self._hash_secret(token_text), int(tenant_id)),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Preview Movement tidak ditemukan atau tidak berlaku.")
        return dict(row)

    def _batch_items(self, batch_id: int) -> list[dict]:
        return [
            dict(row)
            for row in self.conn.execute(
                "SELECT * FROM employee_bulk_batch_items WHERE batch_id=? ORDER BY row_order",
                (batch_id,),
            ).fetchall()
        ]

    @staticmethod
    def _assert_batch_actor(batch: dict, actor_user: EmployeeActor) -> None:
        if int(batch["actor_user_id"]) != int(actor_user.user_id or 0):
            raise EmployeeServiceForbidden(
                "Preview Movement hanya dapat dieksekusi oleh admin yang membuat preview."
            )

    @staticmethod
    def _validate_idempotency_key(value: str) -> str:
        key = str(value or "").strip()
        if len(key) < 8 or len(key) > 200:
            raise EmployeeValidationError(
                "Idempotency-Key wajib 8 sampai 200 karakter.",
                details={"field": "Idempotency-Key"},
            )
        return key

    def _fail_batch(
        self,
        batch: dict,
        actor_user: EmployeeActor,
        *,
        status: str,
        code: str,
        message: str,
        item_id: int | None = None,
    ) -> None:
        now = self._now_text()
        self.conn.execute(
            """
            UPDATE employee_bulk_batches
            SET status=?, failure_code=?, failure_message=?, updated_at=?
            WHERE id=?
            """,
            (status, code, message[:500], now, batch["id"]),
        )
        if item_id is not None:
            self.conn.execute(
                """
                UPDATE employee_bulk_batch_items
                SET result_status='FAILED', error_code=?, error_message=?, updated_at=?
                WHERE batch_id=? AND employee_id=?
                """,
                (code, message[:500], now, batch["id"], item_id),
            )
        self._event(
            batch_id=int(batch["id"]),
            tenant_id=int(batch["tenant_id"]),
            actor_user_id=int(actor_user.user_id or 0),
            event_type=f"EXECUTE_{status}",
            payload={"code": code, "message": message[:500], "employee_id": item_id},
        )

    def execute(
        self,
        actor: Any,
        *,
        tenant_id: int,
        preview_token: str,
        preview_digest: str,
        idempotency_key: str,
    ) -> dict:
        actor_user = self._assert_actor(actor, int(tenant_id))
        key = self._validate_idempotency_key(idempotency_key)
        key_hash = self._hash_secret(key)
        batch = self._batch_by_token(preview_token, int(tenant_id))
        self._assert_batch_actor(batch, actor_user)
        if str(preview_digest or "").strip() != str(batch["preview_digest"]):
            raise EmployeeBulkConflict(
                "Preview digest tidak cocok. Muat ulang preview sebelum membuat Draft.",
                details={"batch_id": batch["id"]},
            )
        if batch["status"] == "COMPLETED":
            if batch.get("idempotency_key_hash") == key_hash:
                result = self._json_load(batch.get("result_json"), {})
                result["idempotent_replay"] = True
                return result
            raise EmployeeBulkConflict(
                "Batch Movement sudah selesai dengan idempotency key berbeda.",
                details={"batch_id": batch["id"]},
            )
        if batch["status"] != "PREVIEWED":
            raise EmployeeBulkConflict(
                "Batch Movement tidak dapat dieksekusi pada status saat ini.",
                details={"batch_id": batch["id"], "batch_status": batch["status"]},
            )
        expires_at = datetime.fromisoformat(str(batch["preview_expires_at"]))
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if self._now() >= expires_at.astimezone(timezone.utc):
            self._fail_batch(
                batch,
                actor_user,
                status="EXPIRED",
                code="preview_expired",
                message="Preview Movement sudah kedaluwarsa.",
            )
            raise EmployeeBulkConflict(
                "Preview Movement sudah kedaluwarsa. Buat preview baru.",
                details={"batch_id": batch["id"], "persist_failure": True},
            )
        if int(batch["blocked_count"] or 0) > 0 or int(batch["eligible_count"] or 0) == 0:
            raise EmployeeBulkConflict(
                "Batch masih mempunyai blocker dan tidak dapat dieksekusi.",
                details={"batch_id": batch["id"], "blocked_count": batch["blocked_count"]},
            )
        collision = self.conn.execute(
            """
            SELECT id FROM employee_bulk_batches
            WHERE tenant_id=? AND actor_user_id=? AND action='MOVEMENT'
              AND idempotency_key_hash=? AND id!=?
            LIMIT 1
            """,
            (tenant_id, actor_user.user_id, key_hash, batch["id"]),
        ).fetchone()
        if collision:
            raise EmployeeBulkConflict(
                "Idempotency-Key sudah digunakan untuk batch Movement lain.",
                details={"batch_id": batch["id"]},
            )

        movement_payload = self._json_load(batch["request_payload_json"], {})
        batch_items = self._batch_items(int(batch["id"]))
        employee_ids = [int(item["employee_id"]) for item in batch_items]
        base_preview = EmployeeBulkPreviewService(self.conn).preview(
            actor,
            tenant_id=int(tenant_id),
            action="movement",
            employee_ids=employee_ids,
        )
        base_by_id = {int(item["employee_id"]): item for item in base_preview["items"]}
        versions = self._employee_versions(employee_ids)
        movement_service = MovementService(self.conn)
        for item in batch_items:
            employee_id = int(item["employee_id"])
            if base_by_id[employee_id]["outcome"] == "blocked":
                message = "Lifecycle Employee berubah setelah preview."
                self._fail_batch(
                    batch,
                    actor_user,
                    status="STALE",
                    code="employee_lifecycle_changed",
                    message=message,
                    item_id=employee_id,
                )
                raise EmployeeBulkConflict(
                    message,
                    details={"batch_id": batch["id"], "employee_id": employee_id, "persist_failure": True},
                )
            try:
                prepared = movement_service.preview_request(
                    actor,
                    {"employee_id": employee_id, **movement_payload},
                )
            except EmployeeServiceError as exc:
                self._fail_batch(
                    batch,
                    actor_user,
                    status="STALE",
                    code=exc.code,
                    message=exc.message,
                    item_id=employee_id,
                )
                raise EmployeeBulkConflict(
                    "Data atau conflict Movement berubah setelah preview.",
                    details={"batch_id": batch["id"], "employee_id": employee_id, "persist_failure": True},
                ) from exc
            current_version = self._version_hash(employee_id, prepared, versions)
            if current_version != item.get("expected_version"):
                self._fail_batch(
                    batch,
                    actor_user,
                    status="STALE",
                    code="preview_stale",
                    message="Employee berubah setelah preview.",
                    item_id=employee_id,
                )
                raise EmployeeBulkConflict(
                    "Preview stale karena data Employee berubah. Buat preview baru.",
                    details={"batch_id": batch["id"], "employee_id": employee_id, "persist_failure": True},
                )

        now = self._now_text()
        claimed = self.conn.execute(
            """
            UPDATE employee_bulk_batches
            SET status='EXECUTING', idempotency_key_hash=?, updated_at=?
            WHERE id=? AND status='PREVIEWED' AND idempotency_key_hash IS NULL
            """,
            (key_hash, now, batch["id"]),
        )
        if int(claimed.rowcount or 0) != 1:
            raise EmployeeBulkConflict(
                "Batch Movement sedang atau sudah diproses.",
                details={"batch_id": batch["id"]},
            )

        audit_events: list[dict] = []
        writer = MovementService(self.conn, audit_hook=audit_events.append)
        self.conn.execute("SAVEPOINT employee_bulk_movement_execute")
        created: list[dict] = []
        current_employee_id: int | None = None
        try:
            for item in batch_items:
                current_employee_id = int(item["employee_id"])
                request_row = writer.create_request(
                    actor,
                    {"employee_id": current_employee_id, **movement_payload},
                    source=self.source,
                )
                created.append(
                    {
                        "employee_id": current_employee_id,
                        "movement_request_id": int(request_row["id"]),
                        "movement_number": request_row["movement_number"],
                        "request_status": request_row["request_status"],
                    }
                )
                self.conn.execute(
                    """
                    UPDATE employee_bulk_batch_items
                    SET result_status='CREATED', movement_request_id=?,
                        error_code=NULL, error_message=NULL, updated_at=?
                    WHERE id=?
                    """,
                    (request_row["id"], now, item["id"]),
                )
            result = {
                "phase": "I",
                "action": "movement",
                "batch_id": int(batch["id"]),
                "batch_status": "COMPLETED",
                "created_count": len(created),
                "idempotent_replay": False,
                "requests": created,
                "approval_bypassed": False,
                "apply_bypassed": False,
            }
            self.conn.execute(
                """
                UPDATE employee_bulk_batches
                SET status='COMPLETED', result_json=?, failure_code=NULL,
                    failure_message=NULL, executed_at=?, updated_at=?
                WHERE id=? AND status='EXECUTING'
                """,
                (self._json_dump(result), now, now, batch["id"]),
            )
            self._event(
                batch_id=int(batch["id"]),
                tenant_id=int(tenant_id),
                actor_user_id=int(actor_user.user_id or 0),
                event_type="EXECUTE_COMPLETED",
                payload={
                    "created_count": len(created),
                    "movement_request_ids": [item["movement_request_id"] for item in created],
                },
            )
            self.conn.execute("RELEASE SAVEPOINT employee_bulk_movement_execute")
        except Exception as exc:
            self.conn.execute("ROLLBACK TO SAVEPOINT employee_bulk_movement_execute")
            self.conn.execute("RELEASE SAVEPOINT employee_bulk_movement_execute")
            audit_events.clear()
            message = exc.message if isinstance(exc, EmployeeServiceError) else "Pembuatan Movement Draft gagal secara atomic."
            code = exc.code if isinstance(exc, EmployeeServiceError) else "movement_batch_execute_failed"
            self._fail_batch(
                batch,
                actor_user,
                status="FAILED",
                code=code,
                message=message,
                item_id=current_employee_id,
            )
            raise EmployeeBulkConflict(
                "Pembuatan seluruh Movement Draft dibatalkan; tidak ada Draft parsial.",
                details={
                    "batch_id": batch["id"],
                    "employee_id": current_employee_id,
                    "persist_failure": True,
                },
            ) from exc

        for event in audit_events:
            self.audit_hook(event)
        return result

    def get_batch(self, actor: Any, *, tenant_id: int, batch_id: int) -> dict:
        actor_user = self._assert_actor(actor, int(tenant_id))
        row = self.conn.execute(
            """
            SELECT * FROM employee_bulk_batches
            WHERE id=? AND tenant_id=? AND action='MOVEMENT'
            LIMIT 1
            """,
            (int(batch_id), int(tenant_id)),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Batch Movement tidak ditemukan.")
        batch = dict(row)
        self._assert_batch_actor(batch, actor_user)
        items = []
        for item_row in self.conn.execute(
            """
            SELECT bi.*, e.employee_number, COALESCE(NULLIF(e.full_name,''),e.name) AS full_name,
                   mr.movement_number, mr.request_status
            FROM employee_bulk_batch_items bi
            JOIN employees e ON e.id=bi.employee_id
            LEFT JOIN employee_movement_requests mr ON mr.id=bi.movement_request_id
            WHERE bi.batch_id=?
            ORDER BY bi.row_order
            """,
            (batch_id,),
        ).fetchall():
            item = dict(item_row)
            item["preview"] = self._json_load(item.pop("preview_payload_json"), {})
            item.pop("expected_version", None)
            items.append(item)
        events = [
            {
                **dict(event),
                "payload": self._json_load(event["event_payload_json"], {}),
            }
            for event in self.conn.execute(
                "SELECT id,event_type,event_payload_json,created_at FROM employee_bulk_batch_events WHERE batch_id=? ORDER BY id",
                (batch_id,),
            ).fetchall()
        ]
        for event in events:
            event.pop("event_payload_json", None)
        return {
            "batch_id": int(batch["id"]),
            "action": str(batch["action"]).lower(),
            "batch_status": batch["status"],
            "selected_count": int(batch["selected_count"]),
            "eligible_count": int(batch["eligible_count"]),
            "blocked_count": int(batch["blocked_count"]),
            "preview_digest": batch["preview_digest"],
            "preview_expires_at": batch["preview_expires_at"],
            "created_at": batch["created_at"],
            "executed_at": batch["executed_at"],
            "failure_code": batch["failure_code"],
            "failure_message": batch["failure_message"],
            "result": self._json_load(batch.get("result_json"), {}),
            "items": items,
            "events": events,
        }
