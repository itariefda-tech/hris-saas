from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import json
import secrets
import sqlite3
from typing import Any

from repositories.employee import EmployeeCore7Repository

from .core_service import AdditionalInfoService
from .errors import (
    EmployeeBulkConflict,
    EmployeeBulkLimitError,
    EmployeeBulkRequestError,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .permissions import EmployeeActor, EmployeePermissionChecker


BULK_OPERATION = "employee.uniform.update"
BULK_DOMAIN = "EMPLOYEE"
BULK_SOURCE = "bulk_workspace"
BULK_SCHEMA_VERSION = 1
BULK_SELECTION_LIMIT = 1000
BULK_CELL_LIMIT = 5000
BULK_PREVIEW_TTL_SECONDS = 30 * 60

UNIFORM_FIELDS = (
    "shirt_size",
    "pants_size",
    "jacket_size",
    "shoe_size",
    "helmet_size",
)
PROFILE_FIELDS = (
    *UNIFORM_FIELDS,
    "height_cm",
    "weight_kg",
    "general_notes",
    "internal_hr_notes",
    "special_requirements",
    "hobbies",
)
ALLOWED_FILTERS = (
    "q",
    "status",
    "department_id",
    "position_id",
    "job_level_id",
    "site_id",
    "certificate_type_id",
    "assignment_id",
    "join_from",
    "join_to",
    "profile_completeness",
    "account_registration",
    "contract_expiry_days",
    "compliance_expiry_days",
    "sort",
    "direction",
)
INTEGER_FILTERS = {
    "department_id",
    "position_id",
    "job_level_id",
    "site_id",
    "certificate_type_id",
    "assignment_id",
    "contract_expiry_days",
    "compliance_expiry_days",
}
WORKSPACE_ROLES = {"hr_superadmin", "manager_operational", "admin_asistent"}


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _digest(value: Any) -> str:
    return hashlib.sha256(_json(value).encode("utf-8")).hexdigest()


def _token_hash(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def _utc_now() -> datetime:
    return datetime.now(timezone.utc).replace(microsecond=0)


def _iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_iso(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def ensure_bulk_operations_workspace_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS bulk_operation_batches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tenant_id INTEGER NOT NULL,
            actor_user_id INTEGER NOT NULL,
            domain TEXT NOT NULL CHECK(domain IN ('EMPLOYEE')),
            operation TEXT NOT NULL CHECK(operation IN ('employee.uniform.update')),
            status TEXT NOT NULL CHECK(status IN ('PREVIEWED','EXECUTING','COMPLETED','FAILED','STALE','EXPIRED')),
            schema_version INTEGER NOT NULL DEFAULT 1,
            selected_count INTEGER NOT NULL DEFAULT 0,
            changed_employee_count INTEGER NOT NULL DEFAULT 0,
            changed_cell_count INTEGER NOT NULL DEFAULT 0,
            blocked_count INTEGER NOT NULL DEFAULT 0,
            filters_json TEXT NOT NULL,
            selection_json TEXT NOT NULL,
            selection_digest TEXT NOT NULL,
            request_digest TEXT NOT NULL,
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
            UNIQUE(tenant_id, actor_user_id, operation, idempotency_key_hash)
        );

        CREATE INDEX IF NOT EXISTS idx_bulk_operation_batches_scope
            ON bulk_operation_batches(tenant_id, actor_user_id, created_at DESC);
        CREATE INDEX IF NOT EXISTS idx_bulk_operation_batches_status
            ON bulk_operation_batches(status, preview_expires_at);

        CREATE TABLE IF NOT EXISTS bulk_operation_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            employee_id INTEGER NOT NULL,
            row_order INTEGER NOT NULL,
            expected_version TEXT NOT NULL,
            outcome TEXT NOT NULL CHECK(outcome IN ('VALID','WARNING','INVALID','CONFLICT','UNCHANGED')),
            patch_json TEXT NOT NULL,
            diff_json TEXT NOT NULL,
            result_status TEXT,
            error_code TEXT,
            error_message TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(batch_id, employee_id),
            FOREIGN KEY(batch_id) REFERENCES bulk_operation_batches(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_bulk_operation_items_batch_order
            ON bulk_operation_items(batch_id, row_order);
        CREATE INDEX IF NOT EXISTS idx_bulk_operation_items_employee
            ON bulk_operation_items(employee_id, batch_id);

        CREATE TABLE IF NOT EXISTS bulk_operation_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            batch_id INTEGER NOT NULL,
            employee_id INTEGER,
            event_type TEXT NOT NULL,
            actor_user_id INTEGER NOT NULL,
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY(batch_id) REFERENCES bulk_operation_batches(id) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_bulk_operation_events_batch
            ON bulk_operation_events(batch_id, id);
        """
    )


class EmployeeUniformBulkOperationsService:
    """Bounded Employee uniform updates with preview and atomic application."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.permission_checker = EmployeePermissionChecker()

    def assert_access(self, actor: Any, tenant_id: int, *, manage: bool = False) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.role not in WORKSPACE_ROLES:
            raise EmployeeServiceForbidden(
                "Role belum memiliki scope resolver yang aman untuk Bulk Operations.",
                details={"role": normalized.role},
            )
        if not normalized.user_id or not normalized.tenant_id:
            raise EmployeeServiceForbidden("Konteks actor dan tenant wajib tersedia.")
        if int(normalized.tenant_id) != int(tenant_id):
            raise EmployeeServiceForbidden("Tenant actor tidak sesuai dengan workspace.")
        if manage:
            return self.permission_checker.assert_can_manage(normalized, employee_tenant_id=tenant_id)
        return self.permission_checker.assert_can_view(normalized, employee_tenant_id=tenant_id)

    def normalize_filters(self, filters: dict | None) -> dict:
        source = filters if isinstance(filters, dict) else {}
        normalized: dict[str, Any] = {}
        for key in ALLOWED_FILTERS:
            raw = source.get(key)
            if raw is None:
                continue
            if key in INTEGER_FILTERS:
                if str(raw).strip() == "":
                    continue
                try:
                    value = int(raw)
                except (TypeError, ValueError) as exc:
                    raise EmployeeValidationError(
                        "Filter angka tidak valid.", details={"field": key}
                    ) from exc
                if value <= 0:
                    raise EmployeeValidationError(
                        "Filter angka harus lebih besar dari nol.", details={"field": key}
                    )
                normalized[key] = value
                continue
            value = str(raw).strip()
            if value:
                normalized[key] = value
        if normalized.get("sort") not in {None, "name", "employee_number", "status", "created_at"}:
            raise EmployeeValidationError("Kolom urut tidak valid.", details={"field": "sort"})
        if normalized.get("direction", "asc").lower() not in {"asc", "desc"}:
            raise EmployeeValidationError("Arah urut tidak valid.", details={"field": "direction"})
        normalized["sort"] = normalized.get("sort") or "name"
        normalized["direction"] = normalized.get("direction", "asc").lower()
        return normalized

    def list_rows(
        self,
        actor: Any,
        *,
        tenant_id: int,
        filters: dict | None,
        page: int = 1,
        per_page: int = 50,
    ) -> dict:
        self.assert_access(actor, tenant_id)
        normalized = self.normalize_filters(filters)
        page = max(1, int(page or 1))
        per_page = max(1, min(int(per_page or 50), 100))
        directory = EmployeeCore7Repository(self.conn).search_directory(
            tenant_id=int(tenant_id),
            filters=normalized,
            page=page,
            per_page=per_page,
        )
        # A cohort may shrink between pages; return the last available page rather
        # than an empty page beyond the current directory bounds.
        if directory["page"] > directory["pages"]:
            directory = EmployeeCore7Repository(self.conn).search_directory(
                tenant_id=int(tenant_id),
                filters=normalized,
                page=directory["pages"],
                per_page=per_page,
            )
        states = self._states_for_ids([int(row["id"]) for row in directory["items"]], tenant_id)
        items = []
        for row in directory["items"]:
            employee_id = int(row["id"])
            state = states.get(employee_id)
            if not state:
                continue
            items.append(
                {
                    "employee_id": employee_id,
                    "employee_number": row.get("directory_employee_number") or "-",
                    "full_name": row.get("directory_full_name") or "-",
                    "employment_status": row.get("directory_status") or "-",
                    "department_name": row.get("directory_department_name") or "-",
                    "position_name": row.get("directory_position_name") or "-",
                    "assignment_label": row.get("directory_assignment_label") or "-",
                    "uniform": {field: state["profile"].get(field) for field in UNIFORM_FIELDS},
                    "row_version": state["version"],
                }
            )
        return {
            "items": items,
            "pagination": {
                "page": directory["page"],
                "per_page": directory["per_page"],
                "pages": directory["pages"],
                "total": directory["total"],
            },
            "filters": normalized,
            "limits": {"selection": BULK_SELECTION_LIMIT, "cells": BULK_CELL_LIMIT},
        }

    def resolve_selection(
        self,
        actor: Any,
        *,
        tenant_id: int,
        filters: dict | None,
        mode: str,
        employee_ids: list[Any] | None = None,
    ) -> dict:
        self.assert_access(actor, tenant_id)
        normalized = self.normalize_filters(filters)
        mode = str(mode or "explicit").strip().lower()
        if mode not in {"explicit", "all_filtered"}:
            raise EmployeeValidationError("Mode selection tidak valid.", details={"field": "mode"})
        filtered_ids = self._filtered_ids(tenant_id, normalized)
        if mode == "all_filtered":
            selected_ids = filtered_ids
        else:
            selected_ids = self._normalize_ids(employee_ids)
            allowed = set(filtered_ids)
            outside = [employee_id for employee_id in selected_ids if employee_id not in allowed]
            if outside:
                raise EmployeeServiceForbidden(
                    "Selection memuat Employee di luar hasil filter atau tenant.",
                    details={"employee_ids": outside[:20]},
                )
        if not selected_ids:
            raise EmployeeValidationError("Pilih minimal satu Employee.", details={"field": "employee_ids"})
        if len(selected_ids) > BULK_SELECTION_LIMIT:
            raise EmployeeBulkLimitError(
                "Selection melewati batas maksimum.",
                details={"limit": BULK_SELECTION_LIMIT, "count": len(selected_ids)},
            )
        exact_states = self._states_for_ids(selected_ids, tenant_id)
        unresolved = [employee_id for employee_id in selected_ids if employee_id not in exact_states]
        if unresolved:
            raise EmployeeServiceForbidden(
                "Selection memuat Employee tanpa tenant identity yang konsisten.",
                details={"employee_ids": unresolved[:20]},
            )
        return {
            "schema_version": BULK_SCHEMA_VERSION,
            "domain": BULK_DOMAIN,
            "operation": BULK_OPERATION,
            "mode": mode,
            "filters": normalized,
            "employee_ids": selected_ids,
            "count": len(selected_ids),
            "selection_digest": _digest(
                {"tenant_id": tenant_id, "filters": normalized, "employee_ids": selected_ids}
            ),
        }

    def preview(
        self,
        actor: Any,
        *,
        tenant_id: int,
        selection: dict,
        patches: list[dict] | None = None,
        bulk_changes: dict | None = None,
    ) -> dict:
        actor_user = self.assert_access(actor, tenant_id, manage=True)
        selection = self._validate_selection_payload(selection, tenant_id)
        self._assert_selection_still_in_scope(tenant_id, selection)
        states = self._states_for_ids(selection["employee_ids"], tenant_id)
        patch_rows = self._normalize_patch_rows(selection, states, patches, bulk_changes)
        changed_cell_count = sum(len(row["changes"]) for row in patch_rows)
        if changed_cell_count > BULK_CELL_LIMIT:
            raise EmployeeBulkLimitError(
                "Perubahan melewati batas sel maksimum.",
                details={"limit": BULK_CELL_LIMIT, "count": changed_cell_count},
            )

        preview_rows: list[dict] = []
        blocked_count = 0
        changed_employee_count = 0
        for row_order, patch in enumerate(patch_rows, start=1):
            employee_id = patch["employee_id"]
            state = states.get(employee_id)
            if not state:
                outcome = "INVALID"
                diff = {}
                message = "Employee tidak tersedia pada tenant ini."
            elif patch["expected_version"] != state["version"]:
                outcome = "CONFLICT"
                diff = {}
                message = "Data Employee berubah setelah baris dimuat."
            else:
                diff = {
                    field: {"before": state["profile"].get(field), "after": value}
                    for field, value in patch["changes"].items()
                    if state["profile"].get(field) != value
                }
                outcome = "VALID" if diff else "UNCHANGED"
                message = None
            if outcome in {"INVALID", "CONFLICT"}:
                blocked_count += 1
            if outcome == "VALID":
                changed_employee_count += 1
            preview_rows.append(
                {
                    "employee_id": employee_id,
                    "employee_number": state["employee_number"] if state else "-",
                    "full_name": state["full_name"] if state else "-",
                    "expected_version": patch["expected_version"],
                    "outcome": outcome,
                    "changes": patch["changes"],
                    "diff": diff,
                    "message": message,
                    "row_order": row_order,
                }
            )

        now = _utc_now()
        expires_at = now + timedelta(seconds=BULK_PREVIEW_TTL_SECONDS)
        preview_token = secrets.token_urlsafe(32)
        request_payload = {
            "selection_digest": selection["selection_digest"],
            "patches": [
                {
                    "employee_id": row["employee_id"],
                    "expected_version": row["expected_version"],
                    "changes": row["changes"],
                }
                for row in preview_rows
            ],
        }
        cursor = self.conn.execute(
            """
            INSERT INTO bulk_operation_batches (
                tenant_id, actor_user_id, domain, operation, status, schema_version,
                selected_count, changed_employee_count, changed_cell_count, blocked_count,
                filters_json, selection_json, selection_digest, request_digest,
                preview_token_hash, preview_expires_at, source, created_at, updated_at
            ) VALUES (?, ?, ?, ?, 'PREVIEWED', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                int(tenant_id),
                int(actor_user.user_id),
                BULK_DOMAIN,
                BULK_OPERATION,
                BULK_SCHEMA_VERSION,
                len(selection["employee_ids"]),
                changed_employee_count,
                changed_cell_count,
                blocked_count,
                _json(selection["filters"]),
                _json({"mode": selection["mode"], "employee_ids": selection["employee_ids"]}),
                selection["selection_digest"],
                _digest(request_payload),
                _token_hash(preview_token),
                _iso(expires_at),
                BULK_SOURCE,
                _iso(now),
                _iso(now),
            ),
        )
        batch_id = int(cursor.lastrowid)
        for row in preview_rows:
            self.conn.execute(
                """
                INSERT INTO bulk_operation_items (
                    batch_id, employee_id, row_order, expected_version, outcome,
                    patch_json, diff_json, error_code, error_message, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    batch_id,
                    row["employee_id"],
                    row["row_order"],
                    row["expected_version"],
                    row["outcome"],
                    _json(row["changes"]),
                    _json(row["diff"]),
                    "row_conflict" if row["outcome"] == "CONFLICT" else None,
                    row["message"],
                    _iso(now),
                    _iso(now),
                ),
            )
        self._insert_event(
            batch_id,
            actor_user,
            "PREVIEW_CREATED",
            {
                "selected_count": len(selection["employee_ids"]),
                "changed_employee_count": changed_employee_count,
                "changed_cell_count": changed_cell_count,
                "blocked_count": blocked_count,
            },
        )
        return {
            "batch_id": batch_id,
            "preview_token": preview_token,
            "expires_at": _iso(expires_at),
            "can_apply": blocked_count == 0,
            "summary": {
                "selected_count": len(selection["employee_ids"]),
                "reviewed_count": len(preview_rows),
                "changed_employee_count": changed_employee_count,
                "changed_cell_count": changed_cell_count,
                "blocked_count": blocked_count,
            },
            "items": [
                {
                    key: row[key]
                    for key in (
                        "employee_id",
                        "employee_number",
                        "full_name",
                        "outcome",
                        "diff",
                        "message",
                    )
                }
                for row in preview_rows
            ],
        }

    def apply(
        self,
        actor: Any,
        *,
        tenant_id: int,
        preview_token: str,
        idempotency_key: str,
    ) -> tuple[dict, int]:
        actor_user = self.assert_access(actor, tenant_id, manage=True)
        token = str(preview_token or "").strip()
        key = str(idempotency_key or "").strip()
        if len(token) < 20:
            raise EmployeeValidationError("Preview token tidak valid.", details={"field": "preview_token"})
        if not (8 <= len(key) <= 200):
            raise EmployeeValidationError(
                "Idempotency key wajib 8-200 karakter.", details={"field": "idempotency_key"}
            )
        batch_row = self.conn.execute(
            """
            SELECT * FROM bulk_operation_batches
            WHERE preview_token_hash = ? AND tenant_id = ? AND actor_user_id = ?
            LIMIT 1
            """,
            (_token_hash(token), int(tenant_id), int(actor_user.user_id)),
        ).fetchone()
        if not batch_row:
            raise EmployeeServiceNotFound("Preview batch tidak ditemukan.")
        batch = dict(batch_row)
        key_hash = _token_hash(key)
        if batch["status"] == "COMPLETED":
            if batch.get("idempotency_key_hash") == key_hash:
                return {**json.loads(batch.get("result_json") or "{}"), "replayed": True}, 200
            raise EmployeeBulkConflict("Preview batch sudah diterapkan dengan idempotency key berbeda.")
        collision = self.conn.execute(
            """
            SELECT id, result_json, status FROM bulk_operation_batches
            WHERE tenant_id = ? AND actor_user_id = ? AND operation = ?
              AND idempotency_key_hash = ? AND id != ? LIMIT 1
            """,
            (int(tenant_id), int(actor_user.user_id), BULK_OPERATION, key_hash, int(batch["id"])),
        ).fetchone()
        if collision:
            raise EmployeeBulkConflict(
                "Idempotency key sudah digunakan untuk batch lain.",
                details={"batch_id": int(collision["id"])},
            )
        expires_at = _parse_iso(batch.get("preview_expires_at"))
        if not expires_at or expires_at <= _utc_now():
            self.conn.execute(
                "UPDATE bulk_operation_batches SET status='EXPIRED', updated_at=? WHERE id=?",
                (_iso(_utc_now()), int(batch["id"])),
            )
            return {
                "ok": False,
                "code": "preview_expired",
                "message": "Preview sudah kedaluwarsa. Muat dan review ulang data.",
                "batch_id": int(batch["id"]),
            }, 409
        if batch["status"] != "PREVIEWED":
            raise EmployeeBulkConflict(
                "Status batch tidak dapat diterapkan.", details={"status": batch["status"]}
            )
        if int(batch.get("blocked_count") or 0) > 0:
            raise EmployeeValidationError(
                "Preview masih memiliki baris yang terblokir.",
                details={"blocked_count": int(batch["blocked_count"])},
            )

        selection_data = json.loads(batch["selection_json"])
        selection = {
            "schema_version": int(batch["schema_version"]),
            "domain": batch["domain"],
            "operation": batch["operation"],
            "mode": selection_data["mode"],
            "filters": json.loads(batch["filters_json"]),
            "employee_ids": selection_data["employee_ids"],
            "selection_digest": batch["selection_digest"],
        }
        self._assert_selection_still_in_scope(tenant_id, selection)
        item_rows = [
            dict(row)
            for row in self.conn.execute(
                "SELECT * FROM bulk_operation_items WHERE batch_id=? ORDER BY row_order",
                (int(batch["id"]),),
            ).fetchall()
        ]
        states = self._states_for_ids([int(row["employee_id"]) for row in item_rows], tenant_id)
        stale_ids = [
            int(row["employee_id"])
            for row in item_rows
            if int(row["employee_id"]) not in states
            or states[int(row["employee_id"])]["version"] != row["expected_version"]
        ]
        if stale_ids:
            now = _iso(_utc_now())
            self.conn.execute(
                """
                UPDATE bulk_operation_batches
                SET status='STALE', failure_code='row_version_conflict',
                    failure_message=?, idempotency_key_hash=?, updated_at=?
                WHERE id=?
                """,
                ("Data Employee berubah setelah preview.", key_hash, now, int(batch["id"])),
            )
            placeholders = ",".join("?" for _ in stale_ids)
            self.conn.execute(
                f"""
                UPDATE bulk_operation_items
                SET outcome='CONFLICT', result_status='BLOCKED', error_code='row_version_conflict',
                    error_message='Data Employee berubah setelah preview.', updated_at=?
                WHERE batch_id=? AND employee_id IN ({placeholders})
                """,
                (now, int(batch["id"]), *stale_ids),
            )
            self._insert_event(
                int(batch["id"]), actor_user, "APPLY_STALE", {"employee_ids": stale_ids}
            )
            return {
                "ok": False,
                "code": "row_version_conflict",
                "message": "Data berubah setelah preview. Review ulang diperlukan.",
                "batch_id": int(batch["id"]),
                "employee_ids": stale_ids,
            }, 409

        now = _iso(_utc_now())
        self.conn.execute(
            """
            UPDATE bulk_operation_batches
            SET status='EXECUTING', idempotency_key_hash=?, updated_at=? WHERE id=?
            """,
            (key_hash, now, int(batch["id"])),
        )
        additional_service = AdditionalInfoService(self.conn, audit_hook=lambda _event: None)
        applied = 0
        applied_cells = 0
        for item in item_rows:
            employee_id = int(item["employee_id"])
            diff = json.loads(item["diff_json"] or "{}")
            if not diff:
                self.conn.execute(
                    "UPDATE bulk_operation_items SET result_status='UNCHANGED', updated_at=? WHERE id=?",
                    (now, int(item["id"])),
                )
                continue
            state = states[employee_id]
            merged = {field: state["profile"].get(field) for field in PROFILE_FIELDS}
            for field, change in diff.items():
                merged[field] = change["after"]
            additional_service.update_profile(actor_user, employee_id, merged)
            safe_diff = {field: diff[field] for field in UNIFORM_FIELDS if field in diff}
            self.conn.execute(
                "UPDATE bulk_operation_items SET result_status='APPLIED', updated_at=? WHERE id=?",
                (now, int(item["id"])),
            )
            self._insert_event(
                int(batch["id"]),
                actor_user,
                "EMPLOYEE_APPLIED",
                {"source": BULK_SOURCE, "diff": safe_diff},
                employee_id=employee_id,
            )
            self._insert_audit_log(
                actor,
                actor_user,
                tenant_id=tenant_id,
                batch_id=int(batch["id"]),
                employee_id=employee_id,
                diff=safe_diff,
                request_digest=batch["request_digest"],
                changed_employee_count=int(batch["changed_employee_count"]),
                changed_cell_count=int(batch["changed_cell_count"]),
            )
            applied += 1
            applied_cells += len(safe_diff)

        result = {
            "ok": True,
            "batch_id": int(batch["id"]),
            "status": "COMPLETED",
            "applied_employee_count": applied,
            "applied_cell_count": applied_cells,
            "unchanged_count": len(item_rows) - applied,
            "replayed": False,
        }
        self.conn.execute(
            """
            UPDATE bulk_operation_batches
            SET status='COMPLETED', result_json=?, updated_at=?, executed_at=?
            WHERE id=?
            """,
            (_json(result), now, now, int(batch["id"])),
        )
        self._insert_event(
            int(batch["id"]),
            actor_user,
            "APPLY_COMPLETED",
            {
                "applied_employee_count": applied,
                "applied_cell_count": applied_cells,
                "unchanged_count": len(item_rows) - applied,
            },
        )
        return result, 200

    def batch_detail(self, actor: Any, *, tenant_id: int, batch_id: int) -> dict:
        actor_user = self.assert_access(actor, tenant_id)
        ensure_bulk_operations_workspace_schema(self.conn)
        row = self.conn.execute(
            """
            SELECT * FROM bulk_operation_batches
            WHERE id=? AND tenant_id=? AND actor_user_id=? LIMIT 1
            """,
            (int(batch_id), int(tenant_id), int(actor_user.user_id)),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Batch tidak ditemukan.")
        batch = dict(row)
        items = [
            {
                "employee_id": int(item["employee_id"]),
                "outcome": item["outcome"],
                "result_status": item["result_status"],
                "diff": json.loads(item["diff_json"] or "{}"),
                "error_code": item["error_code"],
                "error_message": item["error_message"],
            }
            for item in self.conn.execute(
                "SELECT * FROM bulk_operation_items WHERE batch_id=? ORDER BY row_order",
                (int(batch_id),),
            ).fetchall()
        ]
        return {
            "batch_id": int(batch["id"]),
            "domain": batch["domain"],
            "operation": batch["operation"],
            "status": batch["status"],
            "selected_count": int(batch["selected_count"]),
            "changed_employee_count": int(batch["changed_employee_count"]),
            "changed_cell_count": int(batch["changed_cell_count"]),
            "blocked_count": int(batch["blocked_count"]),
            "created_at": batch["created_at"],
            "executed_at": batch["executed_at"],
            "result": json.loads(batch.get("result_json") or "null"),
            "items": items,
        }

    def _filtered_ids(self, tenant_id: int, filters: dict) -> list[int]:
        result = EmployeeCore7Repository(self.conn).search_directory(
            tenant_id=int(tenant_id), filters=filters, page=1, per_page=100, export_all=True
        )
        return [int(row["id"]) for row in result["items"]]

    def _assert_selection_still_in_scope(self, tenant_id: int, selection: dict) -> None:
        current_ids = set(self._filtered_ids(tenant_id, selection["filters"]))
        outside = [employee_id for employee_id in selection["employee_ids"] if employee_id not in current_ids]
        if outside:
            raise EmployeeBulkConflict(
                "Selection berubah atau keluar dari scope. Buat selection baru.",
                details={"employee_ids": outside[:20]},
            )

    def _validate_selection_payload(self, selection: dict, tenant_id: int) -> dict:
        if not isinstance(selection, dict):
            raise EmployeeValidationError("Selection token tidak valid.")
        if int(selection.get("schema_version") or 0) != BULK_SCHEMA_VERSION:
            raise EmployeeValidationError("Versi selection tidak didukung.")
        if selection.get("domain") != BULK_DOMAIN or selection.get("operation") != BULK_OPERATION:
            raise EmployeeValidationError("Selection bukan untuk operasi ini.")
        if int(selection.get("tenant_id") or 0) != int(tenant_id):
            raise EmployeeServiceForbidden("Selection berasal dari tenant berbeda.")
        employee_ids = self._normalize_ids(selection.get("employee_ids"))
        if not employee_ids or len(employee_ids) > BULK_SELECTION_LIMIT:
            raise EmployeeValidationError("Jumlah Employee pada selection tidak valid.")
        filters = self.normalize_filters(selection.get("filters"))
        expected_digest = _digest(
            {"tenant_id": int(tenant_id), "filters": filters, "employee_ids": employee_ids}
        )
        if selection.get("selection_digest") != expected_digest:
            raise EmployeeValidationError("Selection digest tidak valid.")
        return {
            "schema_version": BULK_SCHEMA_VERSION,
            "domain": BULK_DOMAIN,
            "operation": BULK_OPERATION,
            "mode": selection.get("mode") or "explicit",
            "filters": filters,
            "employee_ids": employee_ids,
            "selection_digest": expected_digest,
        }

    def _normalize_patch_rows(
        self,
        selection: dict,
        states: dict[int, dict],
        patches: list[dict] | None,
        bulk_changes: dict | None,
    ) -> list[dict]:
        if bulk_changes is not None and patches:
            raise EmployeeValidationError("Gunakan patches atau bulk_changes, bukan keduanya.")
        selected = set(selection["employee_ids"])
        if bulk_changes is not None:
            changes = self._normalize_changes(bulk_changes)
            return [
                {
                    "employee_id": employee_id,
                    "expected_version": states[employee_id]["version"] if employee_id in states else "missing",
                    "changes": changes,
                }
                for employee_id in selection["employee_ids"]
            ]
        if not isinstance(patches, list) or not patches:
            raise EmployeeValidationError("Minimal satu perubahan wajib direview.", details={"field": "patches"})
        normalized: list[dict] = []
        seen: set[int] = set()
        for item in patches:
            if not isinstance(item, dict):
                raise EmployeeValidationError("Format patch tidak valid.")
            try:
                employee_id = int(item.get("employee_id"))
            except (TypeError, ValueError) as exc:
                raise EmployeeValidationError("Employee ID pada patch tidak valid.") from exc
            if employee_id in seen:
                raise EmployeeValidationError(
                    "Employee muncul lebih dari sekali pada patch.", details={"employee_id": employee_id}
                )
            if employee_id not in selected:
                raise EmployeeServiceForbidden(
                    "Patch memuat Employee di luar selection.", details={"employee_id": employee_id}
                )
            expected_version = str(item.get("expected_version") or "").strip()
            if not expected_version:
                raise EmployeeValidationError(
                    "Row version wajib dikirim untuk patch eksplisit.",
                    details={"employee_id": employee_id},
                )
            normalized.append(
                {
                    "employee_id": employee_id,
                    "expected_version": expected_version,
                    "changes": self._normalize_changes(item.get("changes")),
                }
            )
            seen.add(employee_id)
        return normalized

    def _normalize_changes(self, changes: Any) -> dict:
        if not isinstance(changes, dict) or not changes:
            raise EmployeeValidationError("Perubahan ukuran perlengkapan wajib diisi.")
        unknown = sorted(set(changes) - set(UNIFORM_FIELDS))
        if unknown:
            raise EmployeeBulkRequestError(
                "Field di luar kontrak ukuran perlengkapan.", details={"fields": unknown}
            )
        normalized: dict[str, str | None] = {}
        for field, raw in changes.items():
            if raw is None:
                normalized[field] = None
                continue
            if not isinstance(raw, (str, int, float)):
                raise EmployeeValidationError("Nilai ukuran tidak valid.", details={"field": field})
            value = str(raw).strip()
            if len(value) > 50:
                raise EmployeeValidationError(
                    "Nilai ukuran maksimal 50 karakter.", details={"field": field}
                )
            normalized[field] = value or None
        return normalized

    def _normalize_ids(self, values: Any) -> list[int]:
        if not isinstance(values, list):
            raise EmployeeValidationError("Employee IDs harus berupa list.")
        result: list[int] = []
        seen: set[int] = set()
        for raw in values:
            try:
                value = int(raw)
            except (TypeError, ValueError) as exc:
                raise EmployeeValidationError("Employee ID tidak valid.") from exc
            if value <= 0 or value in seen:
                continue
            result.append(value)
            seen.add(value)
        return result

    def _states_for_ids(self, employee_ids: list[int], tenant_id: int) -> dict[int, dict]:
        if not employee_ids:
            return {}
        states: dict[int, dict] = {}
        for start in range(0, len(employee_ids), 250):
            chunk = employee_ids[start : start + 250]
            placeholders = ",".join("?" for _ in chunk)
            rows = self.conn.execute(
                f"""
                SELECT
                    e.id, COALESCE(ee.tenant_id, e.tenant_id) AS effective_tenant_id,
                    e.deleted_at AS employee_deleted_at, e.updated_at AS employee_updated_at,
                    COALESCE(NULLIF(ee.employee_number,''), NULLIF(e.employee_number,''), e.nik) AS employee_number,
                    COALESCE(NULLIF(e.full_name,''), e.name) AS full_name,
                    p.id AS profile_id, p.deleted_at AS profile_deleted_at,
                    p.updated_at AS profile_updated_at,
                    {", ".join(f"p.{field} AS {field}" for field in PROFILE_FIELDS)}
                FROM employees e
                LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL
                LEFT JOIN employee_additional_profiles p ON p.employee_id=e.id AND p.deleted_at IS NULL
                WHERE e.id IN ({placeholders})
                  AND e.deleted_at IS NULL
                  AND e.tenant_id=?
                  AND COALESCE(ee.tenant_id, e.tenant_id)=?
                """,
                (*chunk, int(tenant_id), int(tenant_id)),
            ).fetchall()
            for raw_row in rows:
                row = dict(raw_row)
                profile = {field: row.get(field) for field in PROFILE_FIELDS}
                fingerprint = {
                    "employee_id": int(row["id"]),
                    "tenant_id": int(row["effective_tenant_id"]),
                    "employee_deleted_at": row.get("employee_deleted_at"),
                    "employee_updated_at": row.get("employee_updated_at"),
                    "profile_id": row.get("profile_id"),
                    "profile_deleted_at": row.get("profile_deleted_at"),
                    "profile_updated_at": row.get("profile_updated_at"),
                    "profile": profile,
                }
                states[int(row["id"])] = {
                    "employee_number": row.get("employee_number") or "-",
                    "full_name": row.get("full_name") or "-",
                    "profile": profile,
                    "version": _digest(fingerprint),
                }
        return states

    def _insert_event(
        self,
        batch_id: int,
        actor: EmployeeActor,
        event_type: str,
        details: dict,
        *,
        employee_id: int | None = None,
    ) -> None:
        self.conn.execute(
            """
            INSERT INTO bulk_operation_events (
                batch_id, employee_id, event_type, actor_user_id, details_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                int(batch_id),
                employee_id,
                event_type,
                int(actor.user_id),
                _json(details),
                _iso(_utc_now()),
            ),
        )

    def _insert_audit_log(
        self,
        raw_actor: Any,
        actor: EmployeeActor,
        *,
        tenant_id: int,
        batch_id: int,
        employee_id: int,
        diff: dict,
        request_digest: str,
        changed_employee_count: int,
        changed_cell_count: int,
    ) -> None:
        exists = self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='audit_logs'"
        ).fetchone()
        if not exists:
            return
        getter = raw_actor.get if isinstance(raw_actor, dict) else lambda key, default=None: getattr(raw_actor, key, default)
        actor_email = str(getter("email", None) or f"user:{actor.user_id}")
        self.conn.execute(
            """
            INSERT INTO audit_logs (
                entity_type, entity_id, action, actor_email, actor_user_id,
                client_id, branch_id, actor_role, summary, details_json, created_at
            ) VALUES ('employee', ?, 'employee_uniform_bulk_update', ?, ?, NULL, NULL, ?, ?, ?, ?)
            """,
            (
                int(employee_id),
                actor_email,
                int(actor.user_id),
                actor.role,
                "Ukuran perlengkapan Employee diperbarui melalui Bulk Operations.",
                _json(
                    {
                        "tenant_id": int(tenant_id),
                        "batch_id": int(batch_id),
                        "operation": BULK_OPERATION,
                        "request_digest": request_digest,
                        "changed_employee_count": int(changed_employee_count),
                        "changed_cell_count": int(changed_cell_count),
                        "source": BULK_SOURCE,
                        "diff": diff,
                    }
                ),
                _iso(_utc_now()),
            ),
        )
