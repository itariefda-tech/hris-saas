"""Tenant-scoped review buffer for validated Employee import candidates."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import sqlite3
from typing import Any, Mapping, Sequence

from .errors import (
    EmployeeImportBufferConflict,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .permissions import EmployeeActor


BUFFER_REVIEW_PERMISSIONS = {
    "manage_employees",
    "manage_employees_actions",
    "manage_employees_add",
    "employee.manage",
}
CANDIDATE_STATUSES = frozenset({
    "NEEDS_REVIEW", "BLOCKED", "SUPERSEDED", "REJECTED",
    "APPROVING", "IMPORTED", "FAILED",
})
INITIAL_CANDIDATE_STATUSES = frozenset({"NEEDS_REVIEW", "BLOCKED", "SUPERSEDED"})
REJECTABLE_CANDIDATE_STATUSES = frozenset({"NEEDS_REVIEW", "BLOCKED", "SUPERSEDED", "FAILED"})
DEFAULT_BUFFER_RETENTION_DAYS = 30


def ensure_employee_import_review_buffer_schema(conn: sqlite3.Connection) -> None:
    """Install the additive buffer schema without mutating Employee data."""

    batch_table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='employee_import_batches'"
    ).fetchone()
    if batch_table is None:
        raise RuntimeError("employee_import_batches schema must exist before review buffer schema")
    batch_columns = {row[1] for row in conn.execute("PRAGMA table_info(employee_import_batches)")}
    for name, definition in {
        "review_status": "review_status TEXT NOT NULL DEFAULT 'NOT_STAGED'",
        "buffered_at": "buffered_at TEXT",
        "buffer_expires_at": "buffer_expires_at TEXT",
    }.items():
        if name not in batch_columns:
            conn.execute(f"ALTER TABLE employee_import_batches ADD COLUMN {definition}")
    conn.executescript(
        """
        CREATE UNIQUE INDEX IF NOT EXISTS uq_employee_import_batches_tenant_batch
            ON employee_import_batches(tenant_id, batch_id);

        CREATE TABLE IF NOT EXISTS employee_import_candidates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_id TEXT NOT NULL UNIQUE,
            tenant_id INTEGER NOT NULL,
            batch_id TEXT NOT NULL,
            source_row_number INTEGER NOT NULL,
            employee_number TEXT NOT NULL,
            display_name TEXT NOT NULL,
            normalized_full_name TEXT NOT NULL,
            join_date TEXT,
            status TEXT NOT NULL CHECK(status IN (
                'NEEDS_REVIEW','BLOCKED','SUPERSEDED','REJECTED','APPROVING','IMPORTED','FAILED'
            )),
            payload_json TEXT NOT NULL,
            fingerprint TEXT NOT NULL,
            warning_count INTEGER NOT NULL DEFAULT 0 CHECK(warning_count >= 0),
            error_count INTEGER NOT NULL DEFAULT 0 CHECK(error_count >= 0),
            review_version INTEGER NOT NULL DEFAULT 1 CHECK(review_version >= 1),
            reviewed_by_user_id INTEGER,
            reviewed_at TEXT,
            rejection_reason TEXT,
            failure_code TEXT,
            failure_message TEXT,
            employee_id INTEGER,
            expires_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(tenant_id, batch_id, source_row_number),
            UNIQUE(candidate_id, tenant_id, batch_id),
            FOREIGN KEY(tenant_id, batch_id)
                REFERENCES employee_import_batches(tenant_id, batch_id) ON DELETE CASCADE,
            FOREIGN KEY(employee_id) REFERENCES employees(id) ON DELETE RESTRICT
        );
        CREATE INDEX IF NOT EXISTS idx_employee_import_candidates_review
            ON employee_import_candidates(tenant_id, status, batch_id, source_row_number);
        CREATE INDEX IF NOT EXISTS idx_employee_import_candidates_name
            ON employee_import_candidates(tenant_id, normalized_full_name, join_date DESC);
        CREATE INDEX IF NOT EXISTS idx_employee_import_candidates_expiry
            ON employee_import_candidates(status, expires_at);

        CREATE TABLE IF NOT EXISTS employee_import_candidate_children (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            candidate_child_id TEXT NOT NULL UNIQUE,
            candidate_id TEXT NOT NULL,
            tenant_id INTEGER NOT NULL,
            batch_id TEXT NOT NULL,
            sheet_name TEXT NOT NULL,
            source_row_number INTEGER NOT NULL,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(candidate_id, sheet_name, source_row_number),
            FOREIGN KEY(candidate_id, tenant_id, batch_id)
                REFERENCES employee_import_candidates(candidate_id, tenant_id, batch_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_employee_import_candidate_children_parent
            ON employee_import_candidate_children(tenant_id, batch_id, candidate_id, sheet_name);

        CREATE TABLE IF NOT EXISTS employee_import_candidate_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            candidate_id TEXT NOT NULL,
            tenant_id INTEGER NOT NULL,
            batch_id TEXT NOT NULL,
            action TEXT NOT NULL,
            from_status TEXT,
            to_status TEXT NOT NULL,
            actor_user_id INTEGER NOT NULL,
            safe_details_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY(candidate_id, tenant_id, batch_id)
                REFERENCES employee_import_candidates(candidate_id, tenant_id, batch_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_employee_import_candidate_events_parent
            ON employee_import_candidate_events(tenant_id, batch_id, candidate_id, created_at);

        CREATE TABLE IF NOT EXISTS employee_import_approval_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id TEXT NOT NULL UNIQUE,
            tenant_id INTEGER NOT NULL,
            batch_id TEXT NOT NULL,
            idempotency_key TEXT NOT NULL,
            actor_user_id INTEGER NOT NULL,
            status TEXT NOT NULL CHECK(status IN ('PROCESSING','COMPLETED')),
            selected_count INTEGER NOT NULL,
            result_json TEXT,
            created_at TEXT NOT NULL,
            completed_at TEXT,
            UNIQUE(tenant_id, idempotency_key),
            FOREIGN KEY(tenant_id, batch_id)
                REFERENCES employee_import_batches(tenant_id, batch_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_employee_import_approval_runs_batch
            ON employee_import_approval_runs(tenant_id, batch_id, created_at DESC);

        CREATE TABLE IF NOT EXISTS employee_import_batch_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            event_id TEXT NOT NULL UNIQUE,
            tenant_id INTEGER NOT NULL,
            batch_id TEXT NOT NULL,
            action TEXT NOT NULL,
            actor_user_id INTEGER NOT NULL,
            safe_details_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL,
            FOREIGN KEY(tenant_id, batch_id)
                REFERENCES employee_import_batches(tenant_id, batch_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_employee_import_batch_events_parent
            ON employee_import_batch_events(tenant_id, batch_id, created_at);
        """
    )
    candidate_columns = {row[1] for row in conn.execute("PRAGMA table_info(employee_import_candidates)")}
    for name, definition in {
        "display_name": "display_name TEXT NOT NULL DEFAULT ''",
        "failure_code": "failure_code TEXT",
        "failure_message": "failure_message TEXT",
        "payload_purged_at": "payload_purged_at TEXT",
    }.items():
        if name not in candidate_columns:
            conn.execute(f"ALTER TABLE employee_import_candidates ADD COLUMN {definition}")


@dataclass(frozen=True)
class CandidateChildDraft:
    sheet_name: str
    source_row_number: int
    payload: Mapping[str, Any]


@dataclass(frozen=True)
class EmployeeImportCandidateDraft:
    source_row_number: int
    employee_number: str
    full_name: str
    join_date: date | None
    payload: Mapping[str, Any]
    children: Sequence[CandidateChildDraft] = ()
    warning_count: int = 0
    error_count: int = 0
    status: str = "NEEDS_REVIEW"


class EmployeeImportBufferService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        clock=None,
        retention_days: int = DEFAULT_BUFFER_RETENTION_DAYS,
        storage_root: str | Path | None = None,
    ):
        if int(retention_days) < 1:
            raise ValueError("retention_days must be positive")
        self.conn = conn
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.retention_days = int(retention_days)
        self.root = Path(storage_root).resolve() if storage_root is not None else None
        ensure_employee_import_review_buffer_schema(conn)

    def stage_batch_candidates(
        self,
        actor: object,
        *,
        tenant_id: int,
        batch_id: str,
        candidates: Sequence[EmployeeImportCandidateDraft],
    ) -> dict[str, Any]:
        user = self._authorize(actor, tenant_id)
        batch = self._batch(batch_id, tenant_id)
        if batch["status"] not in {"READY", "INVALID"}:
            raise EmployeeImportBufferConflict("Hanya batch yang sudah divalidasi yang dapat masuk review buffer.")
        if self.conn.execute(
            "SELECT 1 FROM employee_import_candidates WHERE tenant_id=? AND batch_id=? LIMIT 1",
            (int(tenant_id), batch_id),
        ).fetchone():
            raise EmployeeImportBufferConflict("Kandidat batch sudah pernah dibuat.")

        now = self._now()
        expires_at = now.timestamp() + self.retention_days * 86400
        expires = datetime.fromtimestamp(expires_at, timezone.utc)
        inserted: list[dict[str, Any]] = []
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            for draft in candidates:
                candidate = self._validate_draft(draft)
                candidate_id = secrets.token_urlsafe(24)
                payload_json = self._canonical_json(candidate.payload)
                children_json = [
                    {
                        "sheet_name": child.sheet_name,
                        "source_row_number": child.source_row_number,
                        "payload": self._json_safe(child.payload),
                    }
                    for child in candidate.children
                ]
                fingerprint = sha256(self._canonical_json({
                    "payload": self._json_safe(candidate.payload),
                    "children": children_json,
                }).encode("utf-8")).hexdigest()
                self.conn.execute(
                    """INSERT INTO employee_import_candidates(
                           candidate_id,tenant_id,batch_id,source_row_number,employee_number,
                           display_name,normalized_full_name,join_date,status,payload_json,fingerprint,
                           warning_count,error_count,expires_at,created_at,updated_at)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        candidate_id, int(tenant_id), batch_id, candidate.source_row_number,
                        candidate.employee_number, " ".join(candidate.full_name.split()),
                        self._normalized_name(candidate.full_name),
                        candidate.join_date.isoformat() if candidate.join_date else None,
                        candidate.status, payload_json, fingerprint,
                        candidate.warning_count, candidate.error_count,
                        self._iso(expires), self._iso(now), self._iso(now),
                    ),
                )
                for child in candidate.children:
                    self.conn.execute(
                        """INSERT INTO employee_import_candidate_children(
                               candidate_child_id,candidate_id,tenant_id,batch_id,sheet_name,
                               source_row_number,payload_json,created_at)
                           VALUES(?,?,?,?,?,?,?,?)""",
                        (
                            secrets.token_urlsafe(24), candidate_id, int(tenant_id), batch_id,
                            child.sheet_name, int(child.source_row_number),
                            self._canonical_json(child.payload), self._iso(now),
                        ),
                    )
                self._event(
                    candidate_id=candidate_id, tenant_id=tenant_id, batch_id=batch_id,
                    action="CANDIDATE_STAGED", from_status=None, to_status=candidate.status,
                    actor_user_id=user.user_id, now=now,
                    safe_details={"source_row_number": candidate.source_row_number},
                )
                inserted.append({"candidate_id": candidate_id, "status": candidate.status})
            self.conn.execute(
                """UPDATE employee_import_batches
                      SET review_status='STAGED',buffered_at=?,buffer_expires_at=?,updated_at=?
                    WHERE tenant_id=? AND batch_id=?""",
                (self._iso(now), self._iso(expires), self._iso(now), int(tenant_id), batch_id),
            )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return {"batch_id": batch_id, "candidate_count": len(inserted), "candidates": inserted}

    def list_candidates(
        self,
        actor: object,
        *,
        tenant_id: int,
        batch_id: str | None = None,
        status: str | None = None,
        search: str | None = None,
        join_date_from: str | None = None,
        join_date_to: str | None = None,
        issue_filter: str | None = None,
        page: int = 1,
        per_page: int = 50,
    ) -> dict[str, Any]:
        self._authorize(actor, tenant_id)
        page = max(1, int(page))
        per_page = max(1, min(100, int(per_page)))
        where = ["tenant_id=?"]
        params: list[Any] = [int(tenant_id)]
        if batch_id is not None:
            self._validate_id(batch_id, "Batch")
            where.append("batch_id=?")
            params.append(batch_id)
        if status is not None:
            normalized_status = str(status).strip().upper()
            if normalized_status not in CANDIDATE_STATUSES:
                raise EmployeeValidationError("Status kandidat tidak valid.")
            where.append("status=?")
            params.append(normalized_status)
        search_text = " ".join(str(search or "").split()).casefold()
        if search_text:
            escaped = search_text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            where.append("(normalized_full_name LIKE ? ESCAPE '\\' OR lower(employee_number) LIKE ? ESCAPE '\\')")
            params.extend((f"%{escaped}%", f"%{escaped}%"))
        if join_date_from:
            where.append("join_date>=?")
            params.append(self._validated_date(join_date_from, "join_date_from"))
        if join_date_to:
            where.append("join_date<=?")
            params.append(self._validated_date(join_date_to, "join_date_to"))
        if issue_filter == "warning":
            where.append("warning_count>0")
        elif issue_filter == "error":
            where.append("(error_count>0 OR status='FAILED')")
        elif issue_filter not in {None, "", "all"}:
            raise EmployeeValidationError("Filter issue kandidat tidak valid.")
        clause = " AND ".join(where)
        total = int(self.conn.execute(
            f"SELECT COUNT(*) FROM employee_import_candidates WHERE {clause}", params,
        ).fetchone()[0])
        rows = self.conn.execute(
            f"""SELECT candidate_id,batch_id,source_row_number,employee_number,display_name,
                       normalized_full_name,join_date,status,warning_count,error_count,
                       review_version,reviewed_at,rejection_reason,failure_code,failure_message,
                       expires_at,payload_purged_at
                  FROM employee_import_candidates WHERE {clause}
                 ORDER BY batch_id DESC,source_row_number ASC LIMIT ? OFFSET ?""",
            (*params, per_page, (page - 1) * per_page),
        ).fetchall()
        summary_where = ["tenant_id=?"]
        summary_params: list[Any] = [int(tenant_id)]
        if batch_id is not None:
            summary_where.append("batch_id=?")
            summary_params.append(batch_id)
        now_text = self._iso(self._now())
        items = []
        for row in rows:
            item = dict(row)
            item["expired"] = bool(item["payload_purged_at"] or item["expires_at"] <= now_text)
            items.append(item)
        candidate_batch_ids = [
            str(row["batch_id"])
            for row in self.conn.execute(
                """SELECT batch_id FROM employee_import_candidates
                     WHERE tenant_id=? GROUP BY batch_id ORDER BY MAX(created_at) DESC""",
                (int(tenant_id),),
            ).fetchall()
        ]
        return {
            "items": items,
            "page": page,
            "per_page": per_page,
            "total": total,
            "batch_ids": candidate_batch_ids,
            "summary": {
                row["status"]: int(row["total"])
                for row in self.conn.execute(
                    f"""SELECT status,COUNT(*) AS total FROM employee_import_candidates
                         WHERE {' AND '.join(summary_where)} GROUP BY status""",
                    summary_params,
                ).fetchall()
            },
        }

    def cleanup_expired_payloads(self, *, now: datetime | None = None) -> int:
        """Purge private candidate payloads after retention while preserving audit metadata."""

        current = now or self._now()
        if current.tzinfo is None:
            raise ValueError("Import buffer cleanup clock must be timezone-aware")
        cutoff = self._iso(current.astimezone(timezone.utc))
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            rows = self.conn.execute(
                """SELECT candidate_id,tenant_id,batch_id,status FROM employee_import_candidates
                     WHERE expires_at<=? AND payload_purged_at IS NULL""",
                (cutoff,),
            ).fetchall()
            for row in rows:
                self.conn.execute(
                    "DELETE FROM employee_import_candidate_children WHERE candidate_id=?",
                    (row["candidate_id"],),
                )
                self.conn.execute(
                    """UPDATE employee_import_candidates
                          SET payload_json='{}',payload_purged_at=?,updated_at=?
                        WHERE candidate_id=? AND payload_purged_at IS NULL""",
                    (cutoff, cutoff, row["candidate_id"]),
                )
                self._event(
                    candidate_id=row["candidate_id"], tenant_id=int(row["tenant_id"]),
                    batch_id=row["batch_id"], action="CANDIDATE_PAYLOAD_PURGED",
                    from_status=row["status"], to_status=row["status"], actor_user_id=0,
                    now=current, safe_details={"retention_days": self.retention_days},
                )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return len(rows)

    def reject_candidates(
        self,
        actor: object,
        *,
        tenant_id: int,
        candidate_ids: Sequence[str],
        reason: str,
    ) -> dict[str, Any]:
        user = self._authorize(actor, tenant_id)
        unique_ids = list(dict.fromkeys(str(item) for item in candidate_ids))
        if not unique_ids or len(unique_ids) > 500:
            raise EmployeeValidationError("Pilih 1 sampai 500 kandidat.")
        for candidate_id in unique_ids:
            self._validate_id(candidate_id, "Kandidat")
        safe_reason = " ".join(str(reason or "").split())
        if not 3 <= len(safe_reason) <= 300:
            raise EmployeeValidationError("Alasan penolakan wajib 3 sampai 300 karakter.")
        placeholders = ",".join("?" for _ in unique_ids)
        now = self._now()
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            rows = self.conn.execute(
                f"""SELECT candidate_id,batch_id,status,expires_at,payload_purged_at
                      FROM employee_import_candidates
                      WHERE tenant_id=? AND candidate_id IN ({placeholders})""",
                (int(tenant_id), *unique_ids),
            ).fetchall()
            if len(rows) != len(unique_ids):
                raise EmployeeServiceNotFound("Satu atau lebih kandidat tidak ditemukan.")
            invalid = [row["candidate_id"] for row in rows if row["status"] not in REJECTABLE_CANDIDATE_STATUSES]
            invalid.extend(
                row["candidate_id"] for row in rows
                if row["expires_at"] <= self._iso(now) or row["payload_purged_at"]
            )
            invalid = list(dict.fromkeys(invalid))
            if invalid:
                raise EmployeeImportBufferConflict(
                    "Kandidat yang sedang diproses atau sudah diimport tidak dapat ditolak.",
                    details={"invalid_count": len(invalid)},
                )
            for row in rows:
                updated = self.conn.execute(
                    """UPDATE employee_import_candidates
                          SET status='REJECTED',reviewed_by_user_id=?,reviewed_at=?,
                              rejection_reason=?,review_version=review_version+1,updated_at=?
                        WHERE tenant_id=? AND candidate_id=? AND status=?""",
                    (
                        user.user_id, self._iso(now), safe_reason, self._iso(now),
                        int(tenant_id), row["candidate_id"], row["status"],
                    ),
                ).rowcount
                if updated != 1:
                    raise EmployeeImportBufferConflict("Status kandidat berubah; muat ulang buffer.")
                self._event(
                    candidate_id=row["candidate_id"], tenant_id=tenant_id,
                    batch_id=row["batch_id"], action="CANDIDATE_REJECTED",
                    from_status=row["status"], to_status="REJECTED",
                    actor_user_id=user.user_id, now=now,
                    safe_details={"reason": safe_reason},
                )
            for affected_batch_id in {str(row["batch_id"]) for row in rows}:
                remaining = int(self.conn.execute(
                    """SELECT COUNT(*) FROM employee_import_candidates
                         WHERE tenant_id=? AND batch_id=?
                           AND status IN ('NEEDS_REVIEW','BLOCKED','FAILED','APPROVING')""",
                    (int(tenant_id), affected_batch_id),
                ).fetchone()[0])
                self.conn.execute(
                    """UPDATE employee_import_batches SET review_status=?,updated_at=?
                         WHERE tenant_id=? AND batch_id=?""",
                    (
                        "COMPLETED" if remaining == 0 else "REVIEWING",
                        self._iso(now), int(tenant_id), affected_batch_id,
                    ),
                )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return {"rejected_count": len(rows), "candidate_ids": unique_ids}

    def discard_batch(
        self,
        actor: object,
        *,
        tenant_id: int,
        batch_id: str,
    ) -> dict[str, Any]:
        """Delete one unpromoted review buffer while retaining safe batch-level audit."""

        user = self._authorize(actor, tenant_id)
        now = self._now()
        self._validate_id(batch_id, "Batch")
        try:
            # The lock and all safety checks share one transaction so approval cannot
            # claim or import a candidate between validation and deletion.
            self.conn.execute("BEGIN IMMEDIATE")
            batch = self._discardable_batch(batch_id, tenant_id)
            rows = self.conn.execute(
                """SELECT status,COUNT(*) AS total FROM employee_import_candidates
                     WHERE tenant_id=? AND batch_id=? GROUP BY status""",
                (int(tenant_id), batch_id),
            ).fetchall()
            summary = {str(row["status"]): int(row["total"]) for row in rows}
            candidate_count = sum(summary.values())
            already_discarded = batch["review_status"] == "DISCARDED" and candidate_count == 0
            if not already_discarded:
                unsafe_count = sum(summary.get(status, 0) for status in ("APPROVING", "IMPORTED"))
                created_count = int(self.conn.execute(
                    """SELECT COUNT(*) FROM employee_import_created_records
                         WHERE tenant_id=? AND batch_id=?""",
                    (int(tenant_id), batch_id),
                ).fetchone()[0])
                processing_count = int(self.conn.execute(
                    """SELECT COUNT(*) FROM employee_import_approval_runs
                         WHERE tenant_id=? AND batch_id=? AND status='PROCESSING'""",
                    (int(tenant_id), batch_id),
                ).fetchone()[0])
                if unsafe_count or created_count or processing_count:
                    raise EmployeeImportBufferConflict(
                        "Buffer yang sedang diproses atau sudah menghasilkan Employee tidak dapat dihapus.",
                        details={
                            "unsafe_candidate_count": unsafe_count,
                            "created_employee_count": created_count,
                            "processing_run_count": processing_count,
                        },
                    )
                if candidate_count == 0:
                    raise EmployeeImportBufferConflict("Batch ini tidak memiliki kandidat review untuk dihapus.")
                # Explicit order keeps cleanup deterministic even if a connection has FK disabled.
                self.conn.execute(
                    """DELETE FROM employee_import_candidate_children
                         WHERE tenant_id=? AND batch_id=?""",
                    (int(tenant_id), batch_id),
                )
                self.conn.execute(
                    """DELETE FROM employee_import_candidate_events
                         WHERE tenant_id=? AND batch_id=?""",
                    (int(tenant_id), batch_id),
                )
                self.conn.execute(
                    """DELETE FROM employee_import_candidates
                         WHERE tenant_id=? AND batch_id=?""",
                    (int(tenant_id), batch_id),
                )
                self.conn.execute(
                    "DELETE FROM employee_import_issues WHERE tenant_id=? AND batch_id=?",
                    (int(tenant_id), batch_id),
                )
                self.conn.execute(
                    """INSERT INTO employee_import_batch_events(
                           event_id,tenant_id,batch_id,action,actor_user_id,safe_details_json,created_at)
                       VALUES(?,?,?,?,?,?,?)""",
                    (
                        secrets.token_urlsafe(24), int(tenant_id), batch_id,
                        "REVIEW_BUFFER_DISCARDED", int(user.user_id or 0),
                        self._canonical_json({
                            "candidate_count": candidate_count,
                            "status_counts": summary,
                        }),
                        self._iso(now),
                    ),
                )
                updated = self.conn.execute(
                    """UPDATE employee_import_batches
                          SET review_status='DISCARDED',preview_json='[]',employee_count=0,
                              child_count=0,issue_count=0,error_count=0,warning_count=0,
                              updated_at=?
                        WHERE tenant_id=? AND batch_id=? AND review_status!='DISCARDED'""",
                    (self._iso(now), int(tenant_id), batch_id),
                ).rowcount
                if updated != 1:
                    raise EmployeeImportBufferConflict("Status batch berubah; muat ulang Review Buffer.")
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

        file_deleted = self._cleanup_batch_file(batch_id, batch["storage_key"], now)
        return {
            "batch_id": batch_id,
            "discarded_count": candidate_count,
            "status_counts": summary,
            "review_status": "DISCARDED",
            "already_discarded": already_discarded,
            "file_deleted": file_deleted,
        }

    def _validate_draft(self, draft: EmployeeImportCandidateDraft) -> EmployeeImportCandidateDraft:
        if draft.status not in INITIAL_CANDIDATE_STATUSES:
            raise EmployeeValidationError("Status awal kandidat tidak valid.")
        if int(draft.source_row_number) < 2:
            raise EmployeeValidationError("Baris sumber kandidat tidak valid.")
        if not str(draft.employee_number or "").strip():
            raise EmployeeValidationError("employee_number kandidat wajib diisi.")
        if not self._normalized_name(draft.full_name):
            raise EmployeeValidationError("full_name kandidat wajib diisi.")
        if int(draft.warning_count) < 0 or int(draft.error_count) < 0:
            raise EmployeeValidationError("Jumlah issue kandidat tidak valid.")
        if draft.status == "BLOCKED" and int(draft.error_count) == 0:
            raise EmployeeValidationError("Kandidat BLOCKED wajib memiliki error.")
        if draft.status == "NEEDS_REVIEW" and int(draft.error_count) > 0:
            raise EmployeeValidationError("Kandidat dengan error tidak dapat NEEDS_REVIEW.")
        return draft

    def _batch(self, batch_id: str, tenant_id: int):
        self._validate_id(batch_id, "Batch")
        row = self.conn.execute(
            "SELECT batch_id,status FROM employee_import_batches WHERE tenant_id=? AND batch_id=?",
            (int(tenant_id), batch_id),
        ).fetchone()
        if row is None:
            raise EmployeeServiceNotFound("Batch import tidak ditemukan.")
        return row

    def _discardable_batch(self, batch_id: str, tenant_id: int):
        self._validate_id(batch_id, "Batch")
        row = self.conn.execute(
            """SELECT batch_id,status,review_status,storage_key
                 FROM employee_import_batches WHERE tenant_id=? AND batch_id=?""",
            (int(tenant_id), batch_id),
        ).fetchone()
        if row is None:
            raise EmployeeServiceNotFound("Batch import tidak ditemukan.")
        return row

    def _cleanup_batch_file(self, batch_id: str, storage_key: str, now: datetime) -> bool:
        if self.root is None:
            raise RuntimeError("storage_root wajib dikonfigurasi untuk menghapus Review Buffer.")
        target = (self.root / str(storage_key)).resolve()
        if self.root != target and self.root not in target.parents:
            raise EmployeeValidationError("Storage key import tidak valid.")
        try:
            target.unlink(missing_ok=True)
        except OSError:
            return False
        timestamp = self._iso(now)
        self.conn.execute(
            """UPDATE employee_import_batches SET file_cleaned_at=?,updated_at=?
                 WHERE batch_id=?""",
            (timestamp, timestamp, batch_id),
        )
        self.conn.commit()
        return True

    def _authorize(self, actor: object, tenant_id: int) -> EmployeeActor:
        user = EmployeeActor.from_obj(actor)
        if not user.user_id or not user.has_any(BUFFER_REVIEW_PERMISSIONS):
            raise EmployeeServiceForbidden("Permission review import Employee diperlukan.")
        if user.role not in {"owner", "hr_superadmin"} and user.tenant_id != int(tenant_id):
            raise EmployeeServiceForbidden("Buffer import berada di tenant berbeda.")
        return user

    def _event(
        self, *, candidate_id: str, tenant_id: int, batch_id: str, action: str,
        from_status: str | None, to_status: str, actor_user_id: int | None,
        now: datetime, safe_details: Mapping[str, Any],
    ) -> None:
        self.conn.execute(
            """INSERT INTO employee_import_candidate_events(
                   event_id,candidate_id,tenant_id,batch_id,action,from_status,to_status,
                   actor_user_id,safe_details_json,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                secrets.token_urlsafe(24), candidate_id, int(tenant_id), batch_id,
                action, from_status, to_status, int(actor_user_id or 0),
                self._canonical_json(safe_details), self._iso(now),
            ),
        )

    def _now(self) -> datetime:
        value = self.clock()
        if value.tzinfo is None:
            raise ValueError("Import buffer clock must be timezone-aware")
        return value.astimezone(timezone.utc).replace(microsecond=0)

    @staticmethod
    def _normalized_name(value: object) -> str:
        return " ".join(str(value or "").split()).casefold()

    @classmethod
    def _canonical_json(cls, value: object) -> str:
        return json.dumps(cls._json_safe(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    @classmethod
    def _json_safe(cls, value: object) -> object:
        if isinstance(value, Mapping):
            return {str(key): cls._json_safe(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [cls._json_safe(item) for item in value]
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if isinstance(value, Decimal):
            return str(value)
        return value

    @staticmethod
    def _validate_id(value: str, label: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", str(value or "")):
            raise EmployeeServiceNotFound(f"{label} import tidak ditemukan.")

    @staticmethod
    def _validated_date(value: object, field: str) -> str:
        try:
            return date.fromisoformat(str(value)).isoformat()
        except ValueError as exc:
            raise EmployeeValidationError(
                f"{field} wajib berformat YYYY-MM-DD.", details={"field": field},
            ) from exc

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
