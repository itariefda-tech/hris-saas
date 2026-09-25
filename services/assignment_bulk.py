from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
import hashlib
import json
import secrets
import sqlite3
from typing import Any

from services.assignment import AssignmentService
from services.employee.errors import (
    EmployeeBulkConflict,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from services.employee.permissions import EmployeeActor, EmployeePermissionChecker
from services.employee.readiness import EmployeeReadinessService


ASSIGNMENT_BULK_LIMIT = 100
ASSIGNMENT_PREVIEW_TTL_MINUTES = 30
ASSIGNMENT_BULK_SOURCE = "bulk_workspace"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)


def _hash(value: Any) -> str:
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _secret_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def ensure_assignment_bulk_workspace_schema(conn: sqlite3.Connection) -> None:
    """Additive control/evidence persistence; Assignment remains the domain owner."""
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS assignment_bulk_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            actor_user_id INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('PREVIEWED','EXECUTING','COMPLETED','FAILED','STALE','EXPIRED')),
            selected_count INTEGER NOT NULL,
            eligible_count INTEGER NOT NULL DEFAULT 0,
            blocked_count INTEGER NOT NULL DEFAULT 0,
            command_json TEXT NOT NULL,
            selection_digest TEXT NOT NULL,
            preview_digest TEXT NOT NULL,
            preview_token_hash TEXT NOT NULL UNIQUE,
            preview_expires_at TEXT NOT NULL,
            idempotency_key_hash TEXT,
            result_json TEXT,
            failure_code TEXT,
            failure_message TEXT,
            source TEXT NOT NULL DEFAULT 'bulk_workspace',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            executed_at TEXT,
            UNIQUE(tenant_id, actor_user_id, idempotency_key_hash)
        );
        CREATE INDEX IF NOT EXISTS idx_assignment_bulk_batches_scope
            ON assignment_bulk_batches(tenant_id, actor_user_id, created_at DESC);

        CREATE TABLE IF NOT EXISTS assignment_bulk_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            row_order INTEGER NOT NULL,
            expected_version TEXT,
            outcome TEXT NOT NULL CHECK(outcome IN ('VALID','WARNING','INVALID','CONFLICT')),
            payload_json TEXT NOT NULL,
            diff_json TEXT NOT NULL,
            result_status TEXT,
            assignment_id INTEGER,
            error_code TEXT,
            error_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(batch_id, employee_id),
            FOREIGN KEY(batch_id) REFERENCES assignment_bulk_batches(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_assignment_bulk_items_batch
            ON assignment_bulk_items(batch_id, row_order);

        CREATE TABLE IF NOT EXISTS assignment_bulk_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            employee_id INTEGER,
            actor_user_id INTEGER NOT NULL,
            event_type TEXT NOT NULL,
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(batch_id) REFERENCES assignment_bulk_batches(id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_assignment_bulk_events_batch
            ON assignment_bulk_events(batch_id, id);
        """
    )


class AssignmentBulkOperationsCoordinator:
    """Preview and atomically create/replace canonical Assignment rows."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.permission_checker = EmployeePermissionChecker()

    def _actor(self, actor: Any, tenant_id: int) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.user_id is None or normalized.tenant_id is None:
            raise EmployeeServiceForbidden("Konteks actor dan tenant wajib tersedia.")
        if int(normalized.tenant_id) != int(tenant_id):
            raise EmployeeServiceForbidden("Tenant actor tidak sesuai dengan batch Assignment.")
        return self.permission_checker.assert_can_manage(normalized, employee_tenant_id=tenant_id)

    @staticmethod
    def _ids(values: Any) -> list[int]:
        if not isinstance(values, list):
            raise EmployeeValidationError("employee_ids wajib berupa daftar.")
        result: list[int] = []
        for raw in values:
            try:
                value = int(raw)
            except (TypeError, ValueError) as exc:
                raise EmployeeValidationError("Employee ID tidak valid.") from exc
            if value <= 0:
                raise EmployeeValidationError("Employee ID tidak valid.")
            if value not in result:
                result.append(value)
        if not result:
            raise EmployeeValidationError("Pilih minimal satu Employee.")
        if len(result) > ASSIGNMENT_BULK_LIMIT:
            raise EmployeeValidationError(
                f"Maksimum {ASSIGNMENT_BULK_LIMIT} Employee untuk satu command Assignment.",
                details={"limit": ASSIGNMENT_BULK_LIMIT, "selected_count": len(result)},
            )
        return result

    @staticmethod
    def _date(value: Any, field: str, *, required: bool = False) -> str | None:
        raw = str(value or "").strip()
        if not raw:
            if required:
                raise EmployeeValidationError(f"{field} wajib diisi.", details={"field": field})
            return None
        try:
            return date.fromisoformat(raw).isoformat()
        except ValueError as exc:
            raise EmployeeValidationError(f"{field} wajib format YYYY-MM-DD.", details={"field": field}) from exc

    def _command(self, raw: Any) -> dict:
        if not isinstance(raw, dict):
            raise EmployeeValidationError("Command Assignment wajib diisi.")
        try:
            site_id = int(raw.get("site_id"))
        except (TypeError, ValueError) as exc:
            raise EmployeeValidationError("Site wajib dipilih.", details={"field": "site_id"}) from exc
        position_raw = raw.get("position_id")
        try:
            position_id = int(position_raw) if position_raw not in (None, "") else None
            client_id = int(raw.get("client_id")) if raw.get("client_id") not in (None, "") else None
        except (TypeError, ValueError) as exc:
            raise EmployeeValidationError("Referensi Assignment tidak valid.") from exc
        start_date = self._date(raw.get("start_date"), "start_date")
        end_date = self._date(raw.get("end_date"), "end_date")
        if start_date and end_date and end_date < start_date:
            raise EmployeeValidationError("Tanggal selesai tidak boleh sebelum tanggal mulai.")
        return {
            "client_id": client_id,
            "site_id": site_id,
            "position_id": position_id,
            "start_date": start_date,
            "end_date": end_date,
            "status": "ACTIVE",
            "replace_existing": bool(raw.get("replace_existing")),
        }

    def _employee(self, employee_id: int, tenant_id: int) -> dict | None:
        row = self.conn.execute(
            """
            SELECT e.id, e.tenant_id, e.employee_number, e.nik,
                   COALESCE(NULLIF(e.full_name,''), NULLIF(e.name,'')) AS full_name,
                   e.is_active, e.updated_at,
                   ee.join_date, ee.position_id, ee.position_name, ee.updated_at AS employment_updated_at
            FROM employees e
            LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
            WHERE e.id=? AND e.tenant_id=? AND e.deleted_at IS NULL
            ORDER BY ee.id DESC LIMIT 1
            """,
            (employee_id, tenant_id),
        ).fetchone()
        return dict(row) if row else None

    def _assignments(self, employee_id: int) -> list[dict]:
        columns = {str(row[1]) for row in self.conn.execute("PRAGMA table_info(assignments)")}
        archived = "AND archived_at IS NULL" if "archived_at" in columns else ""
        return [
            dict(row)
            for row in self.conn.execute(
                f"""
                SELECT id, employee_id, client_id, site_id, position_id, job_title,
                       start_date, end_date, status, updated_at
                FROM assignments
                WHERE employee_id=? {archived}
                ORDER BY start_date, id
                """,
                (employee_id,),
            ).fetchall()
        ]

    def _resolved_payload(self, employee: dict, command: dict, tenant_id: int) -> dict:
        start_date = command["start_date"] or str(employee.get("join_date") or "").strip()
        if not start_date:
            raise EmployeeValidationError(
                "Tanggal mulai kosong dan tanggal gabung Employee belum tersedia.",
                details={"field": "join_date", "employee_id": employee["id"]},
            )
        position_id = command["position_id"] if command["position_id"] is not None else employee.get("position_id")
        payload = {
            "employee_id": int(employee["id"]),
            "site_id": command["site_id"],
            "position_id": position_id,
            "job_title": employee.get("position_name") if position_id is not None else None,
            "start_date": start_date,
            "end_date": command["end_date"],
            "status": "ACTIVE",
            "tenant_id": tenant_id,
        }
        service = AssignmentService(self.conn)
        normalized = service.preview_assignment(payload)
        if command["client_id"] is not None and int(normalized.get("client_id") or 0) != command["client_id"]:
            raise EmployeeValidationError(
                "Site tidak dimiliki Client yang dipilih.",
                details={"field": "site_id", "site_id": command["site_id"], "client_id": command["client_id"]},
            )
        return normalized

    def _version(self, employee: dict, assignments: list[dict], normalized: dict) -> str:
        site = self.conn.execute(
            "SELECT id,tenant_id,client_id,is_active,deleted_at FROM sites WHERE id=?",
            (normalized["site_id"],),
        ).fetchone()
        position = None
        if normalized.get("position_id") is not None:
            position = self.conn.execute(
                "SELECT id,tenant_id,status,is_active,deleted_at,updated_at FROM positions WHERE id=?",
                (normalized["position_id"],),
            ).fetchone()
        return _hash({
            "employee": employee,
            "assignments": assignments,
            "site": dict(site) if site else None,
            "position": dict(position) if position else None,
            "payload": normalized,
        })

    def _prepare_item(self, actor: Any, tenant_id: int, employee_id: int, command: dict) -> dict:
        employee = self._employee(employee_id, tenant_id)
        if not employee:
            raise EmployeeServiceNotFound("Employee tidak ditemukan pada tenant ini.", details={"employee_id": employee_id})
        readiness = EmployeeReadinessService(self.conn).assert_assignment_eligible(actor, employee_id)
        normalized = self._resolved_payload(employee, command, tenant_id)
        assignments = self._assignments(employee_id)
        active = [row for row in assignments if str(row.get("status") or "").upper() == "ACTIVE"]
        if active and not command["replace_existing"]:
            raise EmployeeValidationError(
                "Employee sudah memiliki Assignment aktif atau terjadwal.",
                details={"employee_id": employee_id, "required_action": "enable_replace_existing"},
            )
        current = active[-1] if active else None
        outcome = "WARNING" if active else "VALID"
        return {
            "employee_id": employee_id,
            "employee_number": employee.get("employee_number") or employee.get("nik") or "-",
            "full_name": employee.get("full_name") or "-",
            "expected_version": self._version(employee, assignments, normalized),
            "outcome": outcome,
            "payload": normalized,
            "diff": {
                "before": {
                    "assignment_id": current.get("id") if current else None,
                    "client_id": current.get("client_id") if current else None,
                    "site_id": current.get("site_id") if current else None,
                    "position_id": current.get("position_id") if current else None,
                    "start_date": current.get("start_date") if current else None,
                    "end_date": current.get("end_date") if current else None,
                },
                "after": {
                    key: normalized.get(key)
                    for key in ("client_id", "site_id", "position_id", "start_date", "end_date", "status")
                },
            },
            "message": "Assignment aktif akan ditutup sesuai effective date dan history dipertahankan." if active else None,
            "readiness_version": readiness.get("readiness_version"),
        }

    def preview(self, actor: Any, *, tenant_id: int, employee_ids: Any, command: Any, selection_digest: str) -> dict:
        actor_user = self._actor(actor, tenant_id)
        ids = self._ids(employee_ids)
        normalized_command = self._command(command)
        items: list[dict] = []
        for employee_id in ids:
            try:
                items.append(self._prepare_item(actor, tenant_id, employee_id, normalized_command))
            except (EmployeeValidationError, EmployeeServiceNotFound) as exc:
                employee = self._employee(employee_id, tenant_id) or {}
                items.append({
                    "employee_id": employee_id,
                    "employee_number": employee.get("employee_number") or employee.get("nik") or "-",
                    "full_name": employee.get("full_name") or "-",
                    "expected_version": None,
                    "outcome": "INVALID",
                    "payload": {},
                    "diff": {},
                    "message": exc.message,
                    "error_code": exc.code,
                })
        eligible = sum(item["outcome"] in {"VALID", "WARNING"} for item in items)
        blocked = len(items) - eligible
        preview_token = secrets.token_urlsafe(32)
        now = _utc_now()
        digest_payload = {
            "tenant_id": tenant_id,
            "actor_user_id": actor_user.user_id,
            "selection_digest": str(selection_digest or ""),
            "command": normalized_command,
            "items": [{k: item.get(k) for k in ("employee_id", "expected_version", "outcome", "payload")} for item in items],
        }
        preview_digest = _hash(digest_payload)
        cursor = self.conn.execute(
            """
            INSERT INTO assignment_bulk_batches (
                tenant_id,actor_user_id,status,selected_count,eligible_count,blocked_count,
                command_json,selection_digest,preview_digest,preview_token_hash,
                preview_expires_at,source,created_at,updated_at
            ) VALUES (?,?, 'PREVIEWED',?,?,?,?,?,?,?,?,?,?,?)
            """,
            (
                tenant_id, actor_user.user_id, len(items), eligible, blocked,
                _json(normalized_command), str(selection_digest or ""), preview_digest,
                _secret_hash(preview_token), (now + timedelta(minutes=ASSIGNMENT_PREVIEW_TTL_MINUTES)).isoformat(),
                ASSIGNMENT_BULK_SOURCE, now.isoformat(), now.isoformat(),
            ),
        )
        batch_id = int(cursor.lastrowid)
        for order, item in enumerate(items, start=1):
            self.conn.execute(
                """
                INSERT INTO assignment_bulk_items (
                    batch_id,employee_id,row_order,expected_version,outcome,payload_json,diff_json,
                    error_code,error_message,created_at,updated_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    batch_id,item["employee_id"],order,item.get("expected_version"),item["outcome"],
                    _json(item.get("payload") or {}),_json(item.get("diff") or {}),item.get("error_code"),
                    item.get("message"),now.isoformat(),now.isoformat(),
                ),
            )
        self._event(batch_id, actor_user, "PREVIEW_CREATED", {"eligible_count": eligible, "blocked_count": blocked})
        return {
            "batch_id": batch_id,
            "preview_token": preview_token,
            "preview_digest": preview_digest,
            "preview_expires_at": (now + timedelta(minutes=ASSIGNMENT_PREVIEW_TTL_MINUTES)).isoformat(),
            "selected_count": len(items),
            "eligible_count": eligible,
            "blocked_count": blocked,
            "execute_available": eligible > 0 and blocked == 0,
            "items": [{k: item.get(k) for k in ("employee_id","employee_number","full_name","outcome","diff","message")} for item in items],
        }

    def apply(self, actor: Any, *, tenant_id: int, preview_token: str, preview_digest: str, idempotency_key: str) -> tuple[dict, int]:
        actor_user = self._actor(actor, tenant_id)
        token = str(preview_token or "").strip()
        key = str(idempotency_key or "").strip()
        if len(key) < 8 or len(key) > 200:
            raise EmployeeValidationError("Idempotency-Key wajib 8-200 karakter.")
        row = self.conn.execute(
            "SELECT * FROM assignment_bulk_batches WHERE tenant_id=? AND preview_token_hash=? LIMIT 1",
            (tenant_id, _secret_hash(token)),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Preview Assignment tidak ditemukan.")
        batch = dict(row)
        if int(batch["actor_user_id"]) != int(actor_user.user_id or 0):
            raise EmployeeServiceForbidden("Preview hanya dapat diterapkan oleh pembuatnya.")
        key_hash = _secret_hash(key)
        if batch["status"] == "COMPLETED":
            if batch.get("idempotency_key_hash") == key_hash:
                result = json.loads(batch.get("result_json") or "{}")
                result["idempotent_replay"] = True
                return result, 200
            raise EmployeeBulkConflict("Batch sudah diterapkan dengan idempotency key berbeda.")
        if str(preview_digest or "") != str(batch["preview_digest"]):
            raise EmployeeBulkConflict("Preview digest tidak cocok.")
        if batch["status"] != "PREVIEWED" or int(batch["blocked_count"] or 0):
            raise EmployeeBulkConflict("Batch Assignment tidak dapat diterapkan.")
        expires = datetime.fromisoformat(str(batch["preview_expires_at"]))
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        if _utc_now() >= expires:
            self.conn.execute("UPDATE assignment_bulk_batches SET status='EXPIRED',updated_at=? WHERE id=?", (_utc_now().isoformat(), batch["id"]))
            return {"ok": False, "code": "preview_expired", "message": "Preview Assignment sudah kedaluwarsa.", "batch_id": batch["id"]}, 409
        collision = self.conn.execute(
            "SELECT id FROM assignment_bulk_batches WHERE tenant_id=? AND actor_user_id=? AND idempotency_key_hash=? AND id!=? LIMIT 1",
            (tenant_id, actor_user.user_id, key_hash, batch["id"]),
        ).fetchone()
        if collision:
            raise EmployeeBulkConflict("Idempotency key sudah dipakai batch Assignment lain.")

        command = json.loads(batch["command_json"])
        stored_items = [dict(item) for item in self.conn.execute("SELECT * FROM assignment_bulk_items WHERE batch_id=? ORDER BY row_order", (batch["id"],)).fetchall()]
        fresh_items: dict[int, dict] = {}
        revalidation_error: str | None = None
        revalidation_employee_id: int | None = None
        for stored in stored_items:
            employee_id = int(stored["employee_id"])
            try:
                fresh_items[employee_id] = self._prepare_item(actor, tenant_id, employee_id, command)
            except (EmployeeValidationError, EmployeeServiceNotFound) as exc:
                revalidation_error = exc.message
                revalidation_employee_id = employee_id
                break
        if revalidation_error:
            self.conn.execute(
                "UPDATE assignment_bulk_batches SET status='STALE',failure_code='preview_stale',failure_message=?,idempotency_key_hash=?,updated_at=? WHERE id=?",
                (revalidation_error, key_hash, _utc_now().isoformat(), batch["id"]),
            )
            return {
                "ok": False,
                "code": "preview_stale",
                "message": "Assignment atau referensi berubah setelah preview.",
                "batch_id": batch["id"],
                "employee_ids": [revalidation_employee_id],
            }, 409
        stale = [int(stored["employee_id"]) for stored in stored_items if fresh_items[int(stored["employee_id"])]["expected_version"] != stored["expected_version"]]
        if stale:
            self.conn.execute(
                "UPDATE assignment_bulk_batches SET status='STALE',failure_code='preview_stale',failure_message=?,idempotency_key_hash=?,updated_at=? WHERE id=?",
                ("Assignment atau referensi berubah setelah preview.", key_hash, _utc_now().isoformat(), batch["id"]),
            )
            return {"ok": False, "code": "preview_stale", "message": "Assignment atau referensi berubah setelah preview.", "batch_id": batch["id"], "employee_ids": stale}, 409

        self.conn.execute("UPDATE assignment_bulk_batches SET status='EXECUTING',idempotency_key_hash=?,updated_at=? WHERE id=?", (key_hash, _utc_now().isoformat(), batch["id"]))
        created: list[dict] = []
        audit_events: list[dict] = []
        service = AssignmentService(self.conn, audit_hook=audit_events.append)
        for stored in stored_items:
            item = fresh_items[int(stored["employee_id"])]
            payload = item["payload"]
            if command["replace_existing"]:
                for existing in self._assignments(int(stored["employee_id"])):
                    if str(existing.get("status") or "").upper() == "ACTIVE" and str(existing.get("start_date")) == str(payload["start_date"]):
                        service.end_assignment(int(existing["id"]), end_date=payload["start_date"], actor=actor_user)
            row = service.create_assignment(payload, actor=actor_user)
            created.append({"employee_id": int(stored["employee_id"]), "assignment_id": int(row["id"])})
            self.conn.execute(
                "UPDATE assignment_bulk_items SET result_status='APPLIED',assignment_id=?,updated_at=? WHERE id=?",
                (row["id"], _utc_now().isoformat(), stored["id"]),
            )
        result = {
            "ok": True,
            "batch_id": int(batch["id"]),
            "batch_status": "COMPLETED",
            "created_count": len(created),
            "assignments": created,
            "idempotent_replay": False,
            "workflow": "assignment_create_or_replace",
        }
        now = _utc_now().isoformat()
        self.conn.execute(
            "UPDATE assignment_bulk_batches SET status='COMPLETED',result_json=?,executed_at=?,updated_at=? WHERE id=?",
            (_json(result), now, now, batch["id"]),
        )
        self._event(int(batch["id"]), actor_user, "APPLY_COMPLETED", {"created_count": len(created), "domain_events": audit_events})
        return result, 201

    def detail(self, actor: Any, *, tenant_id: int, batch_id: int) -> dict:
        actor_user = self._actor(actor, tenant_id)
        row = self.conn.execute("SELECT * FROM assignment_bulk_batches WHERE id=? AND tenant_id=?", (batch_id, tenant_id)).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Batch Assignment tidak ditemukan.")
        batch = dict(row)
        if int(batch["actor_user_id"]) != int(actor_user.user_id or 0):
            raise EmployeeServiceForbidden("Batch Assignment dibuat actor berbeda.")
        items = []
        for row in self.conn.execute("SELECT * FROM assignment_bulk_items WHERE batch_id=? ORDER BY row_order", (batch_id,)).fetchall():
            item = dict(row)
            item["diff"] = json.loads(item.pop("diff_json") or "{}")
            item.pop("payload_json", None)
            item.pop("expected_version", None)
            items.append(item)
        return {
            "batch_id": batch_id,
            "status": batch["status"],
            "selected_count": batch["selected_count"],
            "eligible_count": batch["eligible_count"],
            "blocked_count": batch["blocked_count"],
            "created_at": batch["created_at"],
            "executed_at": batch["executed_at"],
            "result": json.loads(batch.get("result_json") or "{}"),
            "items": items,
        }

    def _event(self, batch_id: int, actor: EmployeeActor, event_type: str, details: dict) -> None:
        self.conn.execute(
            "INSERT INTO assignment_bulk_events(batch_id,actor_user_id,event_type,details_json,created_at) VALUES(?,?,?,?,?)",
            (batch_id, actor.user_id, event_type, _json(details), _utc_now().isoformat()),
        )
