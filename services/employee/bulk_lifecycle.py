from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from .bulk_movement import ensure_employee_bulk_phase_i_schema
from .errors import (
    EmployeeBulkConflict,
    EmployeeServiceError,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .lifecycle_service import EmployeeArchiveService, ResignationService
from .permissions import EMPLOYEE_MANAGE_PERMISSIONS, EmployeeActor


LIFECYCLE_ACTIONS = {"resign": "RESIGN", "archive": "ARCHIVE"}
LIFECYCLE_BATCH_LIMIT = 20
LIFECYCLE_PREVIEW_TTL_MINUTES = 30
AuditHook = Callable[[dict], None]


def ensure_employee_bulk_phase_j_schema(conn: sqlite3.Connection) -> None:
    ensure_employee_bulk_phase_i_schema(conn)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_lifecycle_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            event_type TEXT NOT NULL CHECK(event_type IN ('ARCHIVED')),
            actor_user_id INTEGER NOT NULL,
            batch_id INTEGER,
            reason TEXT NOT NULL,
            before_json TEXT NOT NULL,
            after_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT,
            FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
            FOREIGN KEY(actor_user_id) REFERENCES users(id) ON DELETE RESTRICT,
            FOREIGN KEY(batch_id) REFERENCES employee_bulk_batches(id) ON DELETE SET NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employee_bulk_lifecycle_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_item_id INTEGER NOT NULL UNIQUE,
            resignation_id INTEGER,
            lifecycle_event_id INTEGER,
            result_payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(batch_item_id) REFERENCES employee_bulk_batch_items(id) ON DELETE CASCADE,
            FOREIGN KEY(resignation_id) REFERENCES employee_resignations(id) ON DELETE RESTRICT,
            FOREIGN KEY(lifecycle_event_id) REFERENCES employee_lifecycle_events(id) ON DELETE RESTRICT
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_lifecycle_events_employee ON employee_lifecycle_events(employee_id,created_at DESC)"
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_employee_lifecycle_events_batch ON employee_lifecycle_events(batch_id,id)"
    )


class EmployeeBulkLifecycleCoordinator:
    """Persisted preview/execute coordinator for Employee Exit and soft Archive."""

    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        audit_hook: AuditHook | None = None,
        now_factory: Callable[[], datetime] | None = None,
    ):
        self.conn = conn
        self.audit_hook = audit_hook or (lambda _event: None)
        self.now_factory = now_factory or (lambda: datetime.now(timezone.utc))

    @staticmethod
    def _json_dump(value: Any) -> str:
        return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), default=str)

    @staticmethod
    def _json_load(value: str | None, fallback: Any) -> Any:
        try:
            return json.loads(value) if value else fallback
        except (TypeError, ValueError, json.JSONDecodeError):
            return fallback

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
    def _normalize_action(value: object) -> str:
        action = str(value or "").strip().lower()
        if action not in LIFECYCLE_ACTIONS:
            raise EmployeeValidationError(
                "Aksi lifecycle batch tidak valid.",
                details={"action": action, "allowed": sorted(LIFECYCLE_ACTIONS)},
            )
        return action

    @staticmethod
    def _normalize_ids(raw_ids: Any) -> list[int]:
        if not isinstance(raw_ids, list):
            raise EmployeeValidationError("employee_ids wajib berupa daftar.", details={"field": "employee_ids"})
        result: list[int] = []
        seen: set[int] = set()
        for raw in raw_ids:
            if isinstance(raw, bool):
                raise EmployeeValidationError("Employee ID wajib angka positif.")
            try:
                employee_id = int(raw)
            except (TypeError, ValueError) as exc:
                raise EmployeeValidationError("Employee ID wajib angka positif.") from exc
            if employee_id <= 0:
                raise EmployeeValidationError("Employee ID wajib angka positif.")
            if employee_id not in seen:
                seen.add(employee_id)
                result.append(employee_id)
        if not result:
            raise EmployeeValidationError("Pilih minimal satu Employee.")
        if len(result) > LIFECYCLE_BATCH_LIMIT:
            raise EmployeeValidationError(
                f"Maksimum {LIFECYCLE_BATCH_LIMIT} Employee.",
                details={"limit": LIFECYCLE_BATCH_LIMIT, "selected_count": len(result)},
            )
        return result

    @staticmethod
    def _assert_actor(actor: Any, tenant_id: int, action: str) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.user_id is None:
            raise EmployeeServiceForbidden("Actor lifecycle tidak valid.")
        if normalized.role not in {"owner", "hr_superadmin"}:
            if normalized.tenant_id is None or int(normalized.tenant_id) != int(tenant_id):
                raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
            if action == "resign":
                if "employee.resign.bulk" not in normalized.permissions or not (normalized.permissions & EMPLOYEE_MANAGE_PERMISSIONS):
                    raise EmployeeServiceForbidden(
                        "Bulk Employee Exit memerlukan permission exit dan Employee action."
                    )
            elif "employee.archive.bulk" not in normalized.permissions:
                raise EmployeeServiceForbidden("Role tidak memiliki permission Archive Employee.")
        return normalized

    @staticmethod
    def _request_payload(action: str, raw: Any, employee_ids: list[int]) -> dict:
        if not isinstance(raw, dict):
            raise EmployeeValidationError("Konfigurasi aksi wajib diisi.", details={"field": "request"})
        if action == "archive":
            reason = str(raw.get("reason") or "").strip()
            if len(reason) < 5:
                raise EmployeeValidationError("Alasan archive minimal 5 karakter.", details={"field": "reason"})
            if len(reason) > 500:
                raise EmployeeValidationError("Alasan archive maksimum 500 karakter.", details={"field": "reason"})
            return {"reason": reason}
        financial_raw = raw.get("financial_by_employee")
        if not isinstance(financial_raw, dict):
            raise EmployeeValidationError(
                "Grid finansial per Employee wajib diisi.",
                details={"field": "financial_by_employee"},
            )
        financial: dict[str, dict] = {}
        for employee_id in employee_ids:
            row = financial_raw.get(str(employee_id), financial_raw.get(employee_id))
            if not isinstance(row, dict):
                raise EmployeeValidationError(
                    "Nilai finansial setiap Employee wajib dikonfirmasi.",
                    details={"employee_id": employee_id},
                )
            financial[str(employee_id)] = {
                key: row.get(key, 0)
                for key in (
                    "merit_pay",
                    "severance",
                    "compensation_pay",
                    "time_off_compensation",
                    "amount_per_day",
                )
            }
        return {
            "exit_date": raw.get("exit_date") or raw.get("resign_date"),
            "exit_type": raw.get("exit_type") or "legacy_resignation",
            "reason": raw.get("reason"),
            "notes": raw.get("notes"),
            "financial_by_employee": financial,
        }

    def _table_exists(self, table: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone() is not None

    def _snapshot(self, employee_id: int, prepared: dict) -> str:
        root = self.conn.execute(
            """
            SELECT e.id,e.is_active,e.updated_at,e.deleted_at,
                   ee.employment_status,ee.updated_at AS employment_updated_at,
                   COALESCE(NULLIF(ee.work_email,''),e.email) AS work_email,
                   COALESCE(ee.tenant_id,e.tenant_id) AS tenant_id
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id=? LIMIT 1
            """,
            (employee_id,),
        ).fetchone()
        if not root:
            raise EmployeeServiceNotFound("Employee tidak ditemukan.")
        account = self.conn.execute(
            """
            SELECT id,is_active,updated_at FROM users
            WHERE lower(email)=lower(?) AND role='employee' AND tenant_id=? ORDER BY id
            """,
            (root["work_email"] or "", root["tenant_id"]),
        ).fetchall()
        assignments = self.conn.execute(
            """
            SELECT id,status,start_date,end_date,updated_at FROM assignments
            WHERE employee_id=? ORDER BY id
            """,
            (employee_id,),
        ).fetchall()
        movements = self.conn.execute(
            """
            SELECT id,request_status,effective_date,updated_at
            FROM employee_movement_requests
            WHERE employee_id=? AND deleted_at IS NULL
              AND request_status IN ('DRAFT','PENDING_APPROVAL','APPROVED','SCHEDULED','FAILED')
            ORDER BY id
            """,
            (employee_id,),
        ).fetchall()
        resignations = self.conn.execute(
            """
            SELECT id,status,updated_at FROM employee_resignations
            WHERE employee_id=? AND deleted_at IS NULL ORDER BY id
            """,
            (employee_id,),
        ).fetchall()
        dependency_counts = {}
        for table in ("attendance", "payroll", "payrolls", "payroll_records"):
            if not self._table_exists(table):
                continue
            columns = {str(row[1]) for row in self.conn.execute(f"PRAGMA table_info({table})")}
            if "employee_id" in columns:
                dependency_counts[table] = int(
                    self.conn.execute(f"SELECT COUNT(*) FROM {table} WHERE employee_id=?", (employee_id,)).fetchone()[0]
                    or 0
                )
        return self._hash_payload(
            {
                "root": {key: root[key] for key in root.keys() if key != "work_email"},
                "account": [dict(row) for row in account],
                "assignments": [dict(row) for row in assignments],
                "movements": [dict(row) for row in movements],
                "resignations": [dict(row) for row in resignations],
                "dependencies": dependency_counts,
                "prepared": prepared,
            }
        )

    @staticmethod
    def _safe_issue(exc: EmployeeServiceError) -> dict:
        return {"code": exc.code, "message": exc.message, "details": exc.details}

    @staticmethod
    def _safe_resign(prepared: dict) -> dict:
        return {
            "resign_date": prepared["resign_date"],
            "exit_date": prepared["exit_date"],
            "exit_type": prepared["exit_type"],
            "exit_status": prepared["exit_status"],
            "reason": prepared["reason"],
            "length_of_service": prepared["length_of_service"],
            "financial": prepared["financial"],
            "total_amount": prepared["total_amount"],
            "impact": prepared["impact"],
        }

    @staticmethod
    def _safe_archive(prepared: dict) -> dict:
        return {
            "outcome": prepared.get("outcome"),
            "blockers": prepared.get("blockers") or [],
            "warnings": prepared.get("warnings") or [],
            "employment_status": prepared.get("employment_status"),
            "account_state": prepared.get("account_state"),
        }

    def _event(self, batch: dict | int, actor_user: EmployeeActor, event_type: str, payload: dict | None = None, *, tenant_id: int | None = None) -> None:
        batch_id = int(batch["id"] if isinstance(batch, dict) else batch)
        scope = int(batch["tenant_id"] if isinstance(batch, dict) else tenant_id)
        self.conn.execute(
            """
            INSERT INTO employee_bulk_batch_events (
                batch_id,tenant_id,actor_user_id,event_type,event_payload_json,created_at
            ) VALUES (?,?,?,?,?,?)
            """,
            (batch_id, scope, actor_user.user_id, event_type, self._json_dump(payload or {}), self._now_text()),
        )

    def preview(self, actor: Any, *, tenant_id: int, action: str, employee_ids: Any, request_payload: Any) -> dict:
        action_key = self._normalize_action(action)
        actor_user = self._assert_actor(actor, int(tenant_id), action_key)
        ids = self._normalize_ids(employee_ids)
        placeholders = ",".join("?" for _ in ids)
        scoped_count = int(
            self.conn.execute(
                f"SELECT COUNT(*) FROM employees WHERE tenant_id=? AND deleted_at IS NULL AND id IN ({placeholders})",
                (tenant_id, *ids),
            ).fetchone()[0]
            or 0
        )
        if scoped_count != len(ids):
            raise EmployeeServiceNotFound("Satu atau lebih Employee tidak tersedia dalam tenant ini.")
        payload = self._request_payload(action_key, request_payload, ids)
        items: list[dict] = []
        resign_service = ResignationService(self.conn)
        archive_service = EmployeeArchiveService(self.conn)
        for employee_id in ids:
            blockers: list[dict] = []
            prepared_safe: dict = {}
            identity: dict = {}
            expected_version: str | None = None
            try:
                if action_key == "resign":
                    row_payload = {**payload, **payload["financial_by_employee"][str(employee_id)]}
                    prepared = resign_service.prepare(actor, employee_id, row_payload)
                    identity = prepared["employee"]
                    prepared_safe = self._safe_resign(prepared)
                else:
                    prepared_archive = archive_service.prepare(actor, employee_id)
                    identity = prepared_archive
                    prepared_safe = self._safe_archive(prepared_archive)
                expected_version = self._snapshot(employee_id, prepared_safe)
            except EmployeeServiceError as exc:
                blockers.append(self._safe_issue(exc))
                row = self.conn.execute(
                    """
                    SELECT COALESCE(NULLIF(employee_number,''),nik) AS employee_number,
                           COALESCE(NULLIF(full_name,''),name) AS full_name
                    FROM employees WHERE id=? AND tenant_id=? AND deleted_at IS NULL
                    """,
                    (employee_id, tenant_id),
                ).fetchone()
                if row:
                    identity = dict(row)
            items.append(
                {
                    "employee_id": employee_id,
                    "employee_number": identity.get("employee_number") or "-",
                    "full_name": identity.get("employee_name") or identity.get("full_name") or "-",
                    "outcome": "blocked" if blockers else "eligible",
                    "blockers": blockers,
                    "warnings": [],
                    "expected_version": expected_version,
                    "preview": prepared_safe,
                }
            )
        eligible = sum(item["outcome"] == "eligible" for item in items)
        blocked = len(items) - eligible
        created_at = self._now()
        expires_at = created_at + timedelta(minutes=LIFECYCLE_PREVIEW_TTL_MINUTES)
        token = secrets.token_urlsafe(32)
        digest = self._hash_payload(
            {
                "tenant_id": tenant_id,
                "actor_user_id": actor_user.user_id,
                "action": action_key,
                "employee_ids": ids,
                "request": payload,
                "items": [
                    {
                        "employee_id": item["employee_id"],
                        "outcome": item["outcome"],
                        "expected_version": item["expected_version"],
                        "preview": item["preview"],
                        "blockers": item["blockers"],
                    }
                    for item in items
                ],
            }
        )
        cursor = self.conn.execute(
            """
            INSERT INTO employee_bulk_batches (
                tenant_id,action,status,actor_user_id,selected_count,eligible_count,
                blocked_count,request_payload_json,selected_employee_ids_json,
                preview_digest,preview_token_hash,preview_expires_at,created_at,updated_at
            ) VALUES (?,?,'PREVIEWED',?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                tenant_id,
                LIFECYCLE_ACTIONS[action_key],
                actor_user.user_id,
                len(ids),
                eligible,
                blocked,
                self._json_dump(payload),
                self._json_dump(ids),
                digest,
                self._hash_secret(token),
                expires_at.isoformat(timespec="seconds"),
                created_at.isoformat(timespec="seconds"),
                created_at.isoformat(timespec="seconds"),
            ),
        )
        batch_id = int(cursor.lastrowid)
        for order, item in enumerate(items, 1):
            persisted = {
                "outcome": item["outcome"],
                "blockers": item["blockers"],
                "warnings": item["warnings"],
                "preview": item["preview"],
            }
            self.conn.execute(
                """
                INSERT INTO employee_bulk_batch_items (
                    batch_id,employee_id,row_order,preview_outcome,expected_version,
                    preview_payload_json,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,?)
                """,
                (
                    batch_id,
                    item["employee_id"],
                    order,
                    item["outcome"].upper(),
                    item["expected_version"],
                    self._json_dump(persisted),
                    created_at.isoformat(timespec="seconds"),
                    created_at.isoformat(timespec="seconds"),
                ),
            )
        self._event(
            batch_id,
            actor_user,
            "PREVIEW_CREATED",
            {"action": action_key, "selected_count": len(ids), "eligible_count": eligible, "blocked_count": blocked, "preview_digest": digest},
            tenant_id=tenant_id,
        )
        typed_confirmation = f"{'EXIT' if action_key == 'resign' else 'ARSIPKAN'} {len(ids)} EMPLOYEE"
        return {
            "phase": "J",
            "action": action_key,
            "action_label": "Employee Exit" if action_key == "resign" else "Nonaktifkan / Arsipkan",
            "batch_id": batch_id,
            "preview_token": token,
            "preview_digest": digest,
            "preview_expires_at": expires_at.isoformat(timespec="seconds"),
            "selected_count": len(ids),
            "eligible_count": eligible,
            "blocked_count": blocked,
            "unchanged_count": 0,
            "execute_available": blocked == 0 and eligible > 0,
            "typed_confirmation": typed_confirmation,
            "items": items,
        }

    def _batch(self, token: str, tenant_id: int) -> dict:
        text = str(token or "").strip()
        if not text:
            raise EmployeeValidationError("Preview token wajib diisi.")
        row = self.conn.execute(
            """
            SELECT * FROM employee_bulk_batches
            WHERE preview_token_hash=? AND tenant_id=? AND action IN ('RESIGN','ARCHIVE')
            LIMIT 1
            """,
            (self._hash_secret(text), tenant_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Preview lifecycle tidak ditemukan.")
        return dict(row)

    def _items(self, batch_id: int) -> list[dict]:
        return [
            dict(row)
            for row in self.conn.execute(
                "SELECT * FROM employee_bulk_batch_items WHERE batch_id=? ORDER BY row_order",
                (batch_id,),
            ).fetchall()
        ]

    def _fail(self, batch: dict, actor: EmployeeActor, status: str, code: str, message: str, employee_id: int | None = None) -> None:
        now = self._now_text()
        self.conn.execute(
            "UPDATE employee_bulk_batches SET status=?,failure_code=?,failure_message=?,updated_at=? WHERE id=?",
            (status, code, message[:500], now, batch["id"]),
        )
        if employee_id:
            self.conn.execute(
                "UPDATE employee_bulk_batch_items SET result_status='FAILED',error_code=?,error_message=?,updated_at=? WHERE batch_id=? AND employee_id=?",
                (code, message[:500], now, batch["id"], employee_id),
            )
        self._event(batch, actor, f"EXECUTE_{status}", {"code": code, "message": message[:500], "employee_id": employee_id})

    def execute(
        self,
        actor: Any,
        *,
        tenant_id: int,
        preview_token: str,
        preview_digest: str,
        idempotency_key: str,
        typed_confirmation: str,
    ) -> dict:
        batch = self._batch(preview_token, tenant_id)
        action = str(batch["action"]).lower()
        actor_user = self._assert_actor(actor, tenant_id, action)
        if int(batch["actor_user_id"]) != int(actor_user.user_id or 0):
            raise EmployeeServiceForbidden("Preview hanya dapat dieksekusi oleh pembuatnya.")
        key = str(idempotency_key or "").strip()
        if len(key) < 8 or len(key) > 200:
            raise EmployeeValidationError("Idempotency-Key wajib 8 sampai 200 karakter.")
        key_hash = self._hash_secret(key)
        if str(preview_digest or "").strip() != batch["preview_digest"]:
            raise EmployeeBulkConflict("Preview digest tidak cocok.", details={"batch_id": batch["id"]})
        required_confirmation = f"{'EXIT' if action == 'resign' else 'ARSIPKAN'} {batch['selected_count']} EMPLOYEE"
        legacy_confirmation = f"RESIGN {batch['selected_count']} EMPLOYEE" if action == "resign" else required_confirmation
        if str(typed_confirmation or "").strip() not in {required_confirmation, legacy_confirmation}:
            raise EmployeeValidationError(
                f"Ketik persis: {required_confirmation}",
                details={"field": "typed_confirmation", "required": required_confirmation},
            )
        if batch["status"] == "COMPLETED":
            if batch.get("idempotency_key_hash") == key_hash:
                result = self._json_load(batch.get("result_json"), {})
                result["idempotent_replay"] = True
                return result
            raise EmployeeBulkConflict("Batch sudah selesai dengan idempotency key berbeda.")
        if batch["status"] != "PREVIEWED":
            raise EmployeeBulkConflict(
                "Batch tidak dapat dieksekusi pada status saat ini.",
                details={"batch_status": batch["status"]},
            )
        expires_at = datetime.fromisoformat(batch["preview_expires_at"])
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        if self._now() >= expires_at.astimezone(timezone.utc):
            self._fail(batch, actor_user, "EXPIRED", "preview_expired", "Preview sudah kedaluwarsa.")
            raise EmployeeBulkConflict("Preview sudah kedaluwarsa.", details={"persist_failure": True, "batch_id": batch["id"]})
        if int(batch["blocked_count"] or 0) or int(batch["eligible_count"] or 0) == 0:
            raise EmployeeBulkConflict("Batch masih mempunyai blocker.")
        collision = self.conn.execute(
            """
            SELECT id FROM employee_bulk_batches
            WHERE tenant_id=? AND actor_user_id=? AND action=? AND idempotency_key_hash=? AND id!=?
            LIMIT 1
            """,
            (tenant_id, actor_user.user_id, batch["action"], key_hash, batch["id"]),
        ).fetchone()
        if collision:
            raise EmployeeBulkConflict("Idempotency-Key sudah digunakan batch lain.")
        payload = self._json_load(batch["request_payload_json"], {})
        items = self._items(int(batch["id"]))
        resign_service = ResignationService(self.conn)
        archive_service = EmployeeArchiveService(self.conn)
        for item in items:
            employee_id = int(item["employee_id"])
            try:
                if action == "resign":
                    row_payload = {**payload, **payload["financial_by_employee"][str(employee_id)]}
                    current = self._safe_resign(resign_service.prepare(actor, employee_id, row_payload))
                else:
                    current = self._safe_archive(archive_service.prepare(actor, employee_id))
                version = self._snapshot(employee_id, current)
            except EmployeeServiceError as exc:
                self._fail(batch, actor_user, "STALE", exc.code, exc.message, employee_id)
                raise EmployeeBulkConflict(
                    "Eligibility berubah setelah preview.",
                    details={"persist_failure": True, "batch_id": batch["id"], "employee_id": employee_id},
                ) from exc
            if version != item["expected_version"]:
                self._fail(batch, actor_user, "STALE", "preview_stale", "Data Employee berubah setelah preview.", employee_id)
                raise EmployeeBulkConflict(
                    "Preview stale. Buat preview baru.",
                    details={"persist_failure": True, "batch_id": batch["id"], "employee_id": employee_id},
                )
        now = self._now_text()
        claimed = self.conn.execute(
            """
            UPDATE employee_bulk_batches SET status='EXECUTING',idempotency_key_hash=?,updated_at=?
            WHERE id=? AND status='PREVIEWED' AND idempotency_key_hash IS NULL
            """,
            (key_hash, now, batch["id"]),
        )
        if int(claimed.rowcount or 0) != 1:
            raise EmployeeBulkConflict("Batch sedang atau sudah diproses.")
        audits: list[dict] = []
        resign_writer = ResignationService(self.conn, audit_hook=audits.append)
        archive_writer = EmployeeArchiveService(self.conn, audit_hook=audits.append)
        self.conn.execute("SAVEPOINT employee_bulk_lifecycle_execute")
        results: list[dict] = []
        current_employee: int | None = None
        try:
            for item in items:
                current_employee = int(item["employee_id"])
                if action == "resign":
                    row_payload = {**payload, **payload["financial_by_employee"][str(current_employee)]}
                    created = resign_writer.execute(
                        actor,
                        current_employee,
                        row_payload,
                        source="employee_bulk_resign_phase_j",
                    )
                    safe_result = {
                        key: created[key]
                        for key in ("employee_id", "employee_number", "resignation_id", "resign_date", "exit_date", "exit_type", "exit_status", "total_amount", "status")
                    }
                    resignation_id = created["resignation_id"]
                    lifecycle_event_id = None
                else:
                    created = archive_writer.execute(
                        actor,
                        current_employee,
                        reason=payload["reason"],
                        batch_id=int(batch["id"]),
                    )
                    safe_result = {
                        key: created[key]
                        for key in ("employee_id", "employee_number", "archived_at", "lifecycle_event_id")
                    }
                    resignation_id = None
                    lifecycle_event_id = created["lifecycle_event_id"]
                self.conn.execute(
                    "UPDATE employee_bulk_batch_items SET result_status='COMPLETED',updated_at=? WHERE id=?",
                    (now, item["id"]),
                )
                self.conn.execute(
                    """
                    INSERT INTO employee_bulk_lifecycle_results (
                        batch_item_id,resignation_id,lifecycle_event_id,result_payload_json,created_at
                    ) VALUES (?,?,?,?,?)
                    """,
                    (item["id"], resignation_id, lifecycle_event_id, self._json_dump(safe_result), now),
                )
                results.append(safe_result)
            result = {
                "phase": "J",
                "action": action,
                "batch_id": int(batch["id"]),
                "batch_status": "COMPLETED",
                "completed_count": len(results),
                "idempotent_replay": False,
                "results": results,
                "atomic": True,
                "hard_delete_used": False,
            }
            self.conn.execute(
                """
                UPDATE employee_bulk_batches
                SET status='COMPLETED',result_json=?,failure_code=NULL,failure_message=NULL,
                    executed_at=?,updated_at=? WHERE id=? AND status='EXECUTING'
                """,
                (self._json_dump(result), now, now, batch["id"]),
            )
            self._event(batch, actor_user, "EXECUTE_COMPLETED", {"action": action, "completed_count": len(results)})
            self.conn.execute("RELEASE SAVEPOINT employee_bulk_lifecycle_execute")
        except Exception as exc:
            self.conn.execute("ROLLBACK TO SAVEPOINT employee_bulk_lifecycle_execute")
            self.conn.execute("RELEASE SAVEPOINT employee_bulk_lifecycle_execute")
            audits.clear()
            code = exc.code if isinstance(exc, EmployeeServiceError) else "lifecycle_batch_execute_failed"
            message = exc.message if isinstance(exc, EmployeeServiceError) else "Eksekusi lifecycle batch gagal secara atomic."
            self._fail(batch, actor_user, "FAILED", code, message, current_employee)
            raise EmployeeBulkConflict(
                "Seluruh perubahan dibatalkan; tidak ada hasil parsial.",
                details={"persist_failure": True, "batch_id": batch["id"], "employee_id": current_employee},
            ) from exc
        for event in audits:
            self.audit_hook(event)
        return result

    def get_batch(self, actor: Any, *, tenant_id: int, batch_id: int) -> dict:
        row = self.conn.execute(
            "SELECT * FROM employee_bulk_batches WHERE id=? AND tenant_id=? AND action IN ('RESIGN','ARCHIVE')",
            (batch_id, tenant_id),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Batch lifecycle tidak ditemukan.")
        batch = dict(row)
        action = str(batch["action"]).lower()
        actor_user = self._assert_actor(actor, tenant_id, action)
        if int(batch["actor_user_id"]) != int(actor_user.user_id or 0):
            raise EmployeeServiceForbidden("Batch hanya dapat dilihat oleh pembuatnya.")
        items = []
        for row_item in self.conn.execute(
            """
            SELECT bi.id,bi.employee_id,bi.row_order,bi.preview_outcome,bi.result_status,
                   bi.error_code,bi.error_message,bi.created_at,bi.updated_at,
                   e.employee_number,COALESCE(NULLIF(e.full_name,''),e.name) AS full_name,
                   lr.resignation_id,lr.lifecycle_event_id,lr.result_payload_json
            FROM employee_bulk_batch_items bi
            JOIN employees e ON e.id=bi.employee_id
            LEFT JOIN employee_bulk_lifecycle_results lr ON lr.batch_item_id=bi.id
            WHERE bi.batch_id=? ORDER BY bi.row_order
            """,
            (batch_id,),
        ).fetchall():
            item = dict(row_item)
            item["result"] = self._json_load(item.pop("result_payload_json"), {})
            items.append(item)
        events = []
        for event_row in self.conn.execute(
            "SELECT id,event_type,event_payload_json,created_at FROM employee_bulk_batch_events WHERE batch_id=? ORDER BY id",
            (batch_id,),
        ).fetchall():
            event = dict(event_row)
            event["payload"] = self._json_load(event.pop("event_payload_json"), {})
            events.append(event)
        return {
            "batch_id": int(batch["id"]),
            "action": action,
            "batch_status": batch["status"],
            "selected_count": int(batch["selected_count"]),
            "eligible_count": int(batch["eligible_count"]),
            "blocked_count": int(batch["blocked_count"]),
            "preview_digest": batch["preview_digest"],
            "preview_expires_at": batch["preview_expires_at"],
            "failure_code": batch["failure_code"],
            "failure_message": batch["failure_message"],
            "result": self._json_load(batch.get("result_json"), {}),
            "items": items,
            "events": events,
        }
