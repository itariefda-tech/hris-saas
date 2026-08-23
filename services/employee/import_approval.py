"""Bulk approval that promotes buffered candidates atomically per Employee."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import re
import secrets
import sqlite3
from types import SimpleNamespace
from typing import Any, Mapping, Sequence

from .create_service import EmployeeCreateCoordinator
from .errors import (
    EmployeeImportBufferConflict,
    EmployeeServiceError,
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .import_buffer import BUFFER_REVIEW_PERMISSIONS, ensure_employee_import_review_buffer_schema
from .import_commit import EmployeeImportCommitService, SUPPORTED_DATA_SHEETS
from .import_parser import NeutralSheetRow, ParsedSheet
from .permissions import EmployeeActor


APPROVAL_KEY_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{7,199}")


class _BufferedCandidateWorkbook:
    def __init__(self, sheets: Sequence[ParsedSheet], *, template_version: str):
        self.sheets = tuple(sheets)
        self.manifest = SimpleNamespace(template_version=str(template_version))

    def sheet(self, name: str) -> ParsedSheet:
        for sheet in self.sheets:
            if sheet.name == name:
                return sheet
        raise KeyError(name)


class EmployeeImportApprovalService:
    def __init__(
        self,
        conn: sqlite3.Connection,
        *,
        storage_root: str | Path,
        manifest_secret: bytes,
        clock=None,
    ):
        self.conn = conn
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.commit_helper = EmployeeImportCommitService(
            conn,
            storage_root=storage_root,
            manifest_secret=manifest_secret,
            clock=self.clock,
        )
        ensure_employee_import_review_buffer_schema(conn)

    def approve_candidates(
        self,
        actor: object,
        *,
        tenant_id: int,
        batch_id: str,
        candidate_ids: Sequence[str],
        idempotency_key: str,
    ) -> dict[str, Any]:
        user = self._authorize(actor, tenant_id)
        self._validate_id(batch_id, "Batch")
        key = str(idempotency_key or "").strip()
        if not APPROVAL_KEY_PATTERN.fullmatch(key):
            raise EmployeeValidationError(
                "Idempotency-Key wajib 8-200 karakter aman.", details={"field": "Idempotency-Key"},
            )
        unique_ids = list(dict.fromkeys(str(item) for item in candidate_ids))
        if not unique_ids or len(unique_ids) > 500:
            raise EmployeeValidationError("Pilih 1 sampai 500 kandidat.")
        for candidate_id in unique_ids:
            self._validate_id(candidate_id, "Kandidat")

        replay = self._approval_replay(tenant_id, key)
        if replay is not None:
            return replay
        placeholders = ",".join("?" for _ in unique_ids)
        rows = self.conn.execute(
            f"""SELECT * FROM employee_import_candidates
                  WHERE tenant_id=? AND batch_id=? AND candidate_id IN ({placeholders})""",
            (int(tenant_id), batch_id, *unique_ids),
        ).fetchall()
        if len(rows) != len(unique_ids):
            raise EmployeeServiceNotFound("Satu atau lebih kandidat tidak ditemukan.")
        now_text = self._iso(self._now())
        invalid = [
            row for row in rows
            if row["status"] != "NEEDS_REVIEW"
            or row["expires_at"] <= now_text
            or row["payload_purged_at"]
        ]
        if invalid:
            raise EmployeeImportBufferConflict(
                "Hanya kandidat NEEDS_REVIEW yang belum kedaluwarsa dapat disetujui.",
                details={"invalid_count": len(invalid)},
            )
        rows = self._dependency_order(rows)

        run_id = secrets.token_urlsafe(24)
        started_at = self._iso(self._now())
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            self.conn.execute(
                """INSERT INTO employee_import_approval_runs(
                       run_id,tenant_id,batch_id,idempotency_key,actor_user_id,status,
                       selected_count,created_at)
                   VALUES(?,?,?,?,?,'PROCESSING',?,?)""",
                (run_id, int(tenant_id), batch_id, key, int(user.user_id or 0), len(rows), started_at),
            )
            self.conn.execute(
                """UPDATE employee_import_batches SET review_status='REVIEWING',updated_at=?
                     WHERE tenant_id=? AND batch_id=?""",
                (started_at, int(tenant_id), batch_id),
            )
            self.conn.commit()
        except sqlite3.IntegrityError:
            self.conn.rollback()
            replay = self._approval_replay(tenant_id, key)
            if replay is not None:
                return replay
            raise EmployeeImportBufferConflict("Approval dengan idempotency key ini sedang diproses.")

        results: list[dict[str, Any]] = []
        for row in rows:
            try:
                results.append(self._promote_one(actor, user, tenant_id, row))
            except Exception as exc:
                results.append(self._record_candidate_failure(user, tenant_id, row, exc))

        completed_at = self._iso(self._now())
        result = {
            "run_id": run_id,
            "batch_id": batch_id,
            "status": "COMPLETED",
            "selected_count": len(results),
            "imported_count": sum(item["status"] == "IMPORTED" for item in results),
            "failed_count": sum(item["status"] == "FAILED" for item in results),
            "items": results,
            "completed_at": completed_at,
            "replay": False,
        }
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            self.conn.execute(
                """UPDATE employee_import_approval_runs
                      SET status='COMPLETED',result_json=?,completed_at=?
                    WHERE tenant_id=? AND run_id=? AND status='PROCESSING'""",
                (self._canonical_json(result), completed_at, int(tenant_id), run_id),
            )
            remaining = int(self.conn.execute(
                """SELECT COUNT(*) FROM employee_import_candidates
                     WHERE tenant_id=? AND batch_id=?
                       AND status IN ('NEEDS_REVIEW','BLOCKED','FAILED','APPROVING')""",
                (int(tenant_id), batch_id),
            ).fetchone()[0])
            self.conn.execute(
                """UPDATE employee_import_batches SET review_status=?,updated_at=?
                     WHERE tenant_id=? AND batch_id=?""",
                ("COMPLETED" if remaining == 0 else "REVIEWING", completed_at, int(tenant_id), batch_id),
            )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return result

    def _promote_one(
        self, actor: object, user: EmployeeActor, tenant_id: int, candidate: sqlite3.Row,
    ) -> dict[str, Any]:
        now = self._now()
        timestamp = self._iso(now)
        candidate_id = str(candidate["candidate_id"])
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            updated = self.conn.execute(
                """UPDATE employee_import_candidates
                      SET status='APPROVING',reviewed_by_user_id=?,reviewed_at=?,
                          review_version=review_version+1,failure_code=NULL,failure_message=NULL,updated_at=?
                    WHERE tenant_id=? AND candidate_id=? AND status='NEEDS_REVIEW'""",
                (int(user.user_id or 0), timestamp, timestamp, int(tenant_id), candidate_id),
            ).rowcount
            if updated != 1:
                raise EmployeeImportBufferConflict("Status kandidat berubah; muat ulang buffer.")
            parsed = self._candidate_workbook(candidate)
            commands = self.commit_helper._commands(parsed, tenant_id)
            if len(commands) != 1:
                raise EmployeeValidationError("Kandidat buffer tidak memiliki tepat satu Employee.")
            hierarchy = self._candidate_hierarchy(candidate, parsed, tenant_id)
            row_number, employee_number, command = commands[0]
            actions: list[str] = []
            draft = EmployeeCreateCoordinator(self.conn).create_draft(
                actor, tenant_id=tenant_id, payload=command,
            )
            created_by_number = {employee_number.casefold(): draft.employee_id}
            self.commit_helper._apply_hierarchy(
                actor, user, tenant_id, hierarchy,
                {employee_number.casefold(): command}, created_by_number, actions,
            )
            counts = self.commit_helper._create_repeatable_children(
                actor, user, tenant_id, parsed, created_by_number, actions,
            ).get(employee_number.casefold(), {})
            self.conn.execute(
                """INSERT INTO employee_import_created_records(
                       tenant_id,batch_id,employee_id,employee_number,row_number,created_at)
                   VALUES(?,?,?,?,?,?)""",
                (tenant_id, candidate["batch_id"], draft.employee_id, employee_number, row_number, timestamp),
            )
            self.conn.execute(
                """UPDATE employee_import_candidates
                      SET status='IMPORTED',employee_id=?,updated_at=?
                    WHERE tenant_id=? AND candidate_id=? AND status='APPROVING'""",
                (draft.employee_id, timestamp, tenant_id, candidate_id),
            )
            self._event(
                candidate_id=candidate_id, tenant_id=tenant_id, batch_id=candidate["batch_id"],
                action="CANDIDATE_IMPORTED", from_status="NEEDS_REVIEW", to_status="IMPORTED",
                actor_user_id=int(user.user_id or 0), now=now,
                safe_details={"employee_id": draft.employee_id, "source_row_number": row_number},
            )
            self._audit_candidate_import(
                actor, tenant_id, candidate["batch_id"], candidate_id, draft.employee_id,
                employee_number, timestamp, actions,
            )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return {
            "candidate_id": candidate_id,
            "status": "IMPORTED",
            "employee_id": draft.employee_id,
            "employee_number": employee_number,
            "child_counts": {key: value for key, value in counts.items() if value},
        }

    @staticmethod
    def _dependency_order(rows: Sequence[sqlite3.Row]) -> list[sqlite3.Row]:
        """Place selected supervisor/manager candidates before their dependants."""

        by_number = {
            str(row["employee_number"]).strip().casefold(): row for row in rows
        }
        ordered: list[sqlite3.Row] = []
        visiting: set[str] = set()
        visited: set[str] = set()

        def visit(number: str) -> None:
            if number in visited:
                return
            if number in visiting:
                raise EmployeeImportBufferConflict("Hierarchy kandidat terpilih membentuk cycle.")
            visiting.add(number)
            payload = json.loads(by_number[number]["payload_json"])
            for field in ("supervisor_employee_number", "manager_employee_number"):
                target = str(payload.get(field) or "").strip().casefold()
                if target in by_number:
                    visit(target)
            visiting.remove(number)
            visited.add(number)
            ordered.append(by_number[number])

        for number in by_number:
            visit(number)
        return ordered

    def _candidate_hierarchy(
        self, candidate: sqlite3.Row, parsed: _BufferedCandidateWorkbook, tenant_id: int,
    ) -> dict[str, Any]:
        values = parsed.sheet("Employees").rows[0].to_dict()
        source = str(values["employee_number"]).casefold()
        supervisor = str(values.get("supervisor_employee_number") or "").strip().casefold() or None
        manager = str(values.get("manager_employee_number") or "").strip().casefold() or None
        rows = self.conn.execute(
            """SELECT e.id,e.employee_number
                 FROM employees e
                WHERE e.tenant_id=? AND e.deleted_at IS NULL AND COALESCE(e.is_active,0)=1
                UNION
               SELECT e.id,e.employee_number
                 FROM employee_import_candidates c
                 JOIN employees e ON e.id=c.employee_id AND e.tenant_id=c.tenant_id
                WHERE c.tenant_id=? AND c.batch_id=? AND c.status='IMPORTED'""",
            (int(tenant_id), int(tenant_id), candidate["batch_id"]),
        ).fetchall()
        existing = {str(row["employee_number"]).casefold(): int(row["id"]) for row in rows}
        for field, target in (("supervisor_employee_number", supervisor), ("manager_employee_number", manager)):
            if target and target not in existing:
                raise EmployeeValidationError(
                    "Atasan dalam review buffer harus disetujui terlebih dahulu.",
                    details={"field": field, "source_employee_number": source},
                )
            if target == source:
                raise EmployeeValidationError("Employee tidak boleh menjadi atasan dirinya sendiri.")
        return {"plan": {source: {"supervisor": supervisor, "manager": manager}}, "existing": existing}

    def _record_candidate_failure(
        self, user: EmployeeActor, tenant_id: int, candidate: sqlite3.Row, exc: Exception,
    ) -> dict[str, Any]:
        now = self._now()
        code = str(getattr(exc, "code", "candidate_approval_failed"))[:100]
        if isinstance(exc, EmployeeServiceError):
            message = exc.message
        elif isinstance(exc, sqlite3.DatabaseError):
            message = "Kandidat gagal disimpan karena konflik database."
        else:
            message = "Kandidat gagal diproses."
        safe_message = " ".join(message.split())[:300]
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            self.conn.execute(
                """UPDATE employee_import_candidates
                      SET status='FAILED',failure_code=?,failure_message=?,reviewed_by_user_id=?,
                          reviewed_at=?,review_version=review_version+1,updated_at=?
                    WHERE tenant_id=? AND candidate_id=? AND status IN ('NEEDS_REVIEW','APPROVING')""",
                (
                    code, safe_message, int(user.user_id or 0), self._iso(now), self._iso(now),
                    int(tenant_id), candidate["candidate_id"],
                ),
            )
            self._event(
                candidate_id=candidate["candidate_id"], tenant_id=tenant_id,
                batch_id=candidate["batch_id"], action="CANDIDATE_IMPORT_FAILED",
                from_status="NEEDS_REVIEW", to_status="FAILED",
                actor_user_id=int(user.user_id or 0), now=now,
                safe_details={"code": code},
            )
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        return {
            "candidate_id": candidate["candidate_id"],
            "status": "FAILED",
            "code": code,
            "message": safe_message,
        }

    def _candidate_workbook(self, candidate: sqlite3.Row) -> _BufferedCandidateWorkbook:
        employee_payload = json.loads(candidate["payload_json"])
        rows: dict[str, list[NeutralSheetRow]] = {name: [] for name in SUPPORTED_DATA_SHEETS}
        rows["Employees"].append(self._neutral_row(candidate["source_row_number"], employee_payload))
        child_rows = self.conn.execute(
            """SELECT sheet_name,source_row_number,payload_json
                 FROM employee_import_candidate_children
                WHERE tenant_id=? AND batch_id=? AND candidate_id=?
                ORDER BY sheet_name,source_row_number,id""",
            (candidate["tenant_id"], candidate["batch_id"], candidate["candidate_id"]),
        ).fetchall()
        for child in child_rows:
            if child["sheet_name"] not in rows:
                raise EmployeeValidationError("Jenis data anak kandidat tidak didukung.")
            rows[child["sheet_name"]].append(
                self._neutral_row(child["source_row_number"], json.loads(child["payload_json"])),
            )
        sheets = [
            ParsedSheet(name=name, headers=(), rows=tuple(rows[name]))
            for name in sorted(rows)
        ]
        batch = self.conn.execute(
            """SELECT template_version FROM employee_import_batches
                 WHERE tenant_id=? AND batch_id=?""",
            (candidate["tenant_id"], candidate["batch_id"]),
        ).fetchone()
        if batch is None:
            raise EmployeeServiceNotFound("Batch kandidat tidak ditemukan.")
        return _BufferedCandidateWorkbook(
            sheets, template_version=str(batch["template_version"]),
        )

    @staticmethod
    def _neutral_row(row_number: int, payload: Mapping[str, Any]) -> NeutralSheetRow:
        return NeutralSheetRow(int(row_number), tuple((str(key), value) for key, value in payload.items()))

    def _approval_replay(self, tenant_id: int, key: str) -> dict[str, Any] | None:
        row = self.conn.execute(
            """SELECT status,result_json FROM employee_import_approval_runs
                 WHERE tenant_id=? AND idempotency_key=?""", (int(tenant_id), key),
        ).fetchone()
        if row is None:
            return None
        if row["status"] != "COMPLETED" or not row["result_json"]:
            raise EmployeeImportBufferConflict("Approval dengan idempotency key ini sedang diproses.")
        result = json.loads(row["result_json"])
        result["replay"] = True
        return result

    def _audit_candidate_import(
        self, actor: object, tenant_id: int, batch_id: str, candidate_id: str,
        employee_id: int, employee_number: str, timestamp: str, actions: Sequence[str],
    ) -> None:
        normalized = EmployeeActor.from_obj(actor)
        getter = actor.get if isinstance(actor, dict) else lambda key, default=None: getattr(actor, key, default)
        actor_email = str(getter("email", None) or f"user:{normalized.user_id}")
        details = self._canonical_json({
            "source": "employee_import_review_buffer",
            "batch_id": batch_id,
            "candidate_id": candidate_id,
            "employee_id": employee_id,
            "employee_number": employee_number,
            "service_actions": sorted(set(action for action in actions if action)),
        })
        self.conn.execute(
            """INSERT INTO audit_logs(
                   entity_type,entity_id,action,actor_email,actor_user_id,tenant_id,actor_role,
                   summary,details_json,created_at)
               VALUES('employee_import_candidate',?,'EMPLOYEE_IMPORT_CANDIDATE_APPROVED',?,?,?,?,?,?,?)""",
            (
                employee_id, actor_email, normalized.user_id, tenant_id, normalized.role,
                "Kandidat import Employee disetujui dan dibuat sebagai draft.", details, timestamp,
            ),
        )

    def _event(
        self, *, candidate_id: str, tenant_id: int, batch_id: str, action: str,
        from_status: str | None, to_status: str, actor_user_id: int,
        now: datetime, safe_details: Mapping[str, Any],
    ) -> None:
        self.conn.execute(
            """INSERT INTO employee_import_candidate_events(
                   event_id,candidate_id,tenant_id,batch_id,action,from_status,to_status,
                   actor_user_id,safe_details_json,created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (
                secrets.token_urlsafe(24), candidate_id, int(tenant_id), batch_id,
                action, from_status, to_status, actor_user_id,
                self._canonical_json(safe_details), self._iso(now),
            ),
        )

    def _authorize(self, actor: object, tenant_id: int) -> EmployeeActor:
        user = EmployeeActor.from_obj(actor)
        if not user.user_id or not user.has_any(BUFFER_REVIEW_PERMISSIONS):
            raise EmployeeServiceForbidden("Permission approval import Employee diperlukan.")
        if user.role not in {"owner", "hr_superadmin"} and user.tenant_id != int(tenant_id):
            raise EmployeeServiceForbidden("Buffer import berada di tenant berbeda.")
        return user

    def _now(self) -> datetime:
        value = self.clock()
        if value.tzinfo is None:
            raise ValueError("Import approval clock must be timezone-aware")
        return value.astimezone(timezone.utc).replace(microsecond=0)

    @staticmethod
    def _canonical_json(value: Mapping[str, Any]) -> str:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

    @staticmethod
    def _validate_id(value: str, label: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{24,128}", str(value or "")):
            raise EmployeeServiceNotFound(f"{label} import tidak ditemukan.")

    @staticmethod
    def _iso(value: datetime) -> str:
        return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
