from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from typing import Any


PHASE_C_SCHEMA_VERSION = "assignment-employee-identity-v1"


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    ).fetchone() is not None


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {str(row[1]) for row in conn.execute(f"PRAGMA table_info({table})")}


def _foreign_key_violations(conn: sqlite3.Connection) -> set[tuple[Any, ...]]:
    return {tuple(row) for row in conn.execute("PRAGMA foreign_key_check").fetchall()}


def _digest(payload: Any) -> str:
    return hashlib.sha256(
        json.dumps(payload, ensure_ascii=True, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()


class AssignmentIdentityMigration:
    """Tenant-safe, explicit Phase C migration for disposable rehearsal/cutover.

    The migration never guesses ambiguous email mappings. ``apply`` owns a single
    SQLite transaction and only commits after schema and foreign-key validation.
    Callers must take an external database backup before a non-disposable cutover.
    """

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn
        self.conn.row_factory = sqlite3.Row

    def inventory(self) -> dict:
        blockers: list[dict[str, Any]] = []
        assignment_counts = {
            "total": 0,
            "canonical": 0,
            "needs_backfill": 0,
            "ambiguous": 0,
            "unresolved": 0,
        }
        pending_counts = {
            "total": 0,
            "consumed": 0,
            "canonical": 0,
            "ambiguous": 0,
            "unresolved": 0,
        }

        if not _table_exists(self.conn, "assignments"):
            blockers.append({"scope": "schema", "reason": "assignments_table_missing"})
        else:
            assignment_columns = _columns(self.conn, "assignments")
            if "employee_id" not in assignment_columns:
                blockers.append({"scope": "schema", "reason": "employee_id_column_missing"})
            rows = self.conn.execute("SELECT * FROM assignments ORDER BY id").fetchall()
            assignment_counts["total"] = len(rows)
            for raw in rows:
                row = dict(raw)
                assignment_id = int(row["id"])
                resolution = self._resolve_assignment_employee(row)
                if resolution["ok"]:
                    if row.get("employee_id"):
                        assignment_counts["canonical"] += 1
                    else:
                        assignment_counts["needs_backfill"] += 1
                    tenant_reason = self._assignment_tenant_reason(
                        row, int(resolution["employee_id"])
                    )
                    if tenant_reason:
                        blockers.append(
                            {
                                "scope": "assignment",
                                "assignment_id": assignment_id,
                                "reason": tenant_reason,
                            }
                        )
                else:
                    reason = str(resolution["reason"])
                    bucket = "ambiguous" if "ambiguous" in reason else "unresolved"
                    assignment_counts[bucket] += 1
                    blockers.append(
                        {
                            "scope": "assignment",
                            "assignment_id": assignment_id,
                            "reason": reason,
                        }
                    )
                if str(row.get("status") or "").upper() not in {"ACTIVE", "ENDED", "ARCHIVED"}:
                    blockers.append(
                        {
                            "scope": "assignment",
                            "assignment_id": assignment_id,
                            "reason": "invalid_status",
                        }
                    )

        if _table_exists(self.conn, "pending_employee_assignments"):
            pending_columns = _columns(self.conn, "pending_employee_assignments")
            pending_rows = self.conn.execute(
                "SELECT * FROM pending_employee_assignments ORDER BY id"
            ).fetchall()
            pending_counts["total"] = len(pending_rows)
            for raw in pending_rows:
                row = dict(raw)
                pending_id = int(row["id"])
                if row.get("consumed_at") or row.get("assignment_id"):
                    pending_counts["consumed"] += 1
                    continue
                if "employee_id" in pending_columns and row.get("employee_id"):
                    employee_id = int(row["employee_id"])
                    tenant_reason = self._assignment_tenant_reason(row, employee_id)
                    if tenant_reason:
                        pending_counts["unresolved"] += 1
                        blockers.append(
                            {
                                "scope": "pending_assignment",
                                "pending_assignment_id": pending_id,
                                "reason": tenant_reason,
                            }
                        )
                    else:
                        pending_counts["canonical"] += 1
                    continue
                resolution = self._resolve_email_employee(
                    str(row.get("employee_email") or ""),
                    site_id=int(row.get("site_id") or 0) or None,
                )
                if resolution["ok"]:
                    pending_counts["canonical"] += 1
                else:
                    reason = str(resolution["reason"])
                    bucket = "ambiguous" if "ambiguous" in reason else "unresolved"
                    pending_counts[bucket] += 1
                    blockers.append(
                        {
                            "scope": "pending_assignment",
                            "pending_assignment_id": pending_id,
                            "reason": reason,
                        }
                    )

        deduplicated = []
        seen = set()
        for blocker in blockers:
            key = tuple(sorted(blocker.items()))
            if key not in seen:
                seen.add(key)
                deduplicated.append(blocker)
        return {
            "schema_version": PHASE_C_SCHEMA_VERSION,
            "generated_at": _now_ts(),
            "ready": not deduplicated,
            "blocker_count": len(deduplicated),
            "assignments": assignment_counts,
            "pending_assignments": pending_counts,
            "blockers": deduplicated,
        }

    def cutover_preview(self) -> dict:
        inventory = self.inventory()
        assignment_columns = (
            {
                str(row[1]): {
                    "type": str(row[2]),
                    "notnull": int(row[3]),
                    "pk": int(row[5]),
                }
                for row in self.conn.execute("PRAGMA table_info(assignments)")
            }
            if _table_exists(self.conn, "assignments")
            else {}
        )
        triggers = {
            str(row[0])
            for row in self.conn.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'trigger' AND tbl_name = 'assignments'
                """
            ).fetchall()
        }
        target_schema_ready = bool(
            assignment_columns.get("employee_id", {}).get("notnull") == 1
            and assignment_columns.get("employee_user_id", {}).get("notnull") == 0
            and assignment_columns.get("tenant_id", {}).get("notnull") == 1
            and {
                "assignments_phase_c_tenant_insert",
                "assignments_phase_c_tenant_update",
            }.issubset(triggers)
        )
        violations = _foreign_key_violations(self.conn)
        assignment_violations = {
            row
            for row in violations
            if str(row[0]) == "assignments" or str(row[2]) == "assignments"
        }
        grouped: dict[tuple[str, str, int], int] = {}
        for table, _row_id, parent, foreign_key_id in violations:
            key = (str(table), str(parent), int(foreign_key_id))
            grouped[key] = grouped.get(key, 0) + 1

        assignment_rows = []
        if _table_exists(self.conn, "assignments"):
            assignment_rows = [
                list(row)
                for row in self.conn.execute(
                    """
                    SELECT id, employee_user_id, employee_id, client_id, site_id,
                           branch_id, start_date, end_date, status, tenant_id,
                           archived_at, project_id, work_mode_policy_id,
                           default_work_mode, roster_required
                    FROM assignments
                    ORDER BY id
                    """
                ).fetchall()
            ]
        pending_rows = []
        if _table_exists(self.conn, "pending_employee_assignments"):
            pending_columns = _columns(self.conn, "pending_employee_assignments")
            employee_expression = "employee_id" if "employee_id" in pending_columns else "NULL"
            resolution_expression = (
                "identity_resolution_status"
                if "identity_resolution_status" in pending_columns
                else "NULL"
            )
            pending_rows = [
                list(row)
                for row in self.conn.execute(
                    f"""
                    SELECT id, employee_email, site_id, start_date, status, source,
                           consumed_at, assignment_id, {employee_expression},
                           {resolution_expression}
                    FROM pending_employee_assignments
                    ORDER BY id
                    """
                ).fetchall()
            ]
        schema_sql = {
            str(row[0]): str(row[1] or "")
            for row in self.conn.execute(
                """
                SELECT name, sql
                FROM sqlite_master
                WHERE name IN ('assignments', 'pending_employee_assignments')
                   OR (type = 'trigger' AND tbl_name = 'assignments')
                ORDER BY type, name
                """
            ).fetchall()
        }
        source_checksum = _digest(
            {
                "schema": schema_sql,
                "assignments": assignment_rows,
                "pending_assignments": pending_rows,
                "foreign_key_violations": sorted(violations, key=str),
            }
        )
        return {
            "schema_version": PHASE_C_SCHEMA_VERSION,
            "generated_at": _now_ts(),
            "ready": bool(inventory["ready"] and not assignment_violations),
            "already_applied": target_schema_ready,
            "source_checksum": source_checksum,
            "inventory": inventory,
            "assignment_columns": {
                key: assignment_columns.get(key)
                for key in ("tenant_id", "employee_id", "employee_user_id")
            },
            "foreign_key_violation_count": len(violations),
            "assignment_foreign_key_violation_count": len(assignment_violations),
            "foreign_key_baseline_fingerprint": _digest(
                sorted(violations, key=str)
            ),
            "foreign_key_groups": [
                {
                    "table": key[0],
                    "parent": key[1],
                    "foreign_key_id": key[2],
                    "count": count,
                }
                for key, count in sorted(
                    grouped.items(), key=lambda item: (-item[1], item[0])
                )
            ],
        }

    def apply(
        self,
        *,
        expected_source_checksum: str | None = None,
        preserve_existing_foreign_key_baseline: bool = False,
    ) -> dict:
        if self.conn.in_transaction:
            raise RuntimeError("Phase C migration harus dimulai di luar transaction aktif.")
        cutover_preview = self.cutover_preview()
        if expected_source_checksum is not None and (
            expected_source_checksum != cutover_preview["source_checksum"]
        ):
            raise ValueError(
                "Phase C source checksum berubah sejak preview; ulangi preview.",
                {
                    "expected_source_checksum": expected_source_checksum,
                    "actual_source_checksum": cutover_preview["source_checksum"],
                },
            )
        if not cutover_preview["ready"]:
            inventory = cutover_preview["inventory"]
            if inventory["blocker_count"]:
                raise ValueError(
                    f"Phase C migration diblokir oleh {inventory['blocker_count']} remediation item.",
                    inventory,
                )
            raise ValueError("Phase C cutover preview belum ready.", cutover_preview)
        if cutover_preview["already_applied"]:
            return {
                "schema_version": PHASE_C_SCHEMA_VERSION,
                "status": "ALREADY_APPLIED",
                "idempotent_replay": True,
                "postflight": cutover_preview["inventory"],
                "cutover_preview": cutover_preview,
                "recovery": "No mutation performed.",
            }
        baseline_violations = _foreign_key_violations(self.conn)
        foreign_keys_before = int(self.conn.execute("PRAGMA foreign_keys").fetchone()[0])
        self.conn.execute("PRAGMA foreign_keys = OFF")
        try:
            self.conn.execute("BEGIN IMMEDIATE")
            self._ensure_pending_columns()
            backfill = self._backfill_deterministic_rows()
            preflight = self.inventory()
            if not preflight["ready"]:
                raise ValueError(
                    f"Phase C migration diblokir oleh {preflight['blocker_count']} remediation item.",
                    preflight,
                )
            self._rebuild_assignments()
            self._create_guards()
            current_violations = _foreign_key_violations(self.conn)
            introduced_violations = current_violations - baseline_violations
            removed_violations = baseline_violations - current_violations
            if preserve_existing_foreign_key_baseline and (
                introduced_violations or removed_violations
            ):
                raise ValueError(
                    "Phase C mengubah baseline foreign-key violation existing.",
                    {
                        "before": len(baseline_violations),
                        "after": len(current_violations),
                        "introduced": len(introduced_violations),
                        "removed": len(removed_violations),
                    },
                )
            if not preserve_existing_foreign_key_baseline and current_violations:
                raise ValueError(
                    "Phase C foreign-key validation gagal.",
                    {"foreign_key_errors": sorted(current_violations, key=str)[:25]},
                )
            postflight = self.inventory()
            if not postflight["ready"]:
                raise ValueError("Phase C postflight gagal.", postflight)
            post_cutover_preview = self.cutover_preview()
            if not post_cutover_preview["already_applied"]:
                raise ValueError("Phase C target schema belum lengkap.", post_cutover_preview)
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            self.conn.execute(f"PRAGMA foreign_keys = {1 if foreign_keys_before else 0}")

        return {
            "schema_version": PHASE_C_SCHEMA_VERSION,
            "status": "APPLIED",
            "idempotent_replay": False,
            "backfill": backfill,
            "postflight": postflight,
            "source_checksum": cutover_preview["source_checksum"],
            "foreign_key_violation_count_before": len(baseline_violations),
            "foreign_key_violation_count_after": len(current_violations),
            "foreign_key_baseline_preserved": baseline_violations == current_violations,
            "recovery": "Restore verified pre-cutover backup; SQLite DDL is committed atomically.",
        }

    def _resolve_assignment_employee(self, assignment: dict) -> dict:
        employee_id = int(assignment.get("employee_id") or 0) or None
        if employee_id:
            employee = self.conn.execute(
                "SELECT * FROM employees WHERE id = ?", (employee_id,)
            ).fetchone()
            if not employee:
                return {"ok": False, "reason": "employee_id_unresolved"}
            user_id = int(assignment.get("employee_user_id") or 0) or None
            if user_id and not self._user_matches_employee(user_id, employee_id):
                return {"ok": False, "reason": "employee_user_identity_mismatch"}
            return {"ok": True, "employee_id": employee_id}

        user_id = int(assignment.get("employee_user_id") or 0) or None
        if not user_id:
            return {"ok": False, "reason": "employee_identity_unresolved"}
        user = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            return {"ok": False, "reason": "employee_user_unresolved"}
        resolution = self._resolve_email_employee(
            str(user["email"] or ""),
            site_id=int(assignment.get("site_id") or 0) or None,
        )
        if not resolution["ok"]:
            return resolution
        return {"ok": True, "employee_id": int(resolution["employee_id"])}

    def _resolve_email_employee(self, email: str, *, site_id: int | None) -> dict:
        normalized = email.strip().lower()
        if not normalized:
            return {"ok": False, "reason": "employee_email_unresolved"}
        candidates: dict[int, dict] = {}
        for row in self.conn.execute(
            "SELECT * FROM employees WHERE lower(trim(email)) = ? ORDER BY id",
            (normalized,),
        ).fetchall():
            candidates[int(row["id"])] = dict(row)
        if _table_exists(self.conn, "employee_employments"):
            deleted_filter = (
                "AND ee.deleted_at IS NULL"
                if "deleted_at" in _columns(self.conn, "employee_employments")
                else ""
            )
            for row in self.conn.execute(
                f"""
                SELECT e.*
                FROM employee_employments ee
                JOIN employees e ON e.id = ee.employee_id
                WHERE lower(trim(ee.work_email)) = ?
                  {deleted_filter}
                ORDER BY e.id
                """,
                (normalized,),
            ).fetchall():
                candidates[int(row["id"])] = dict(row)

        site_tenant_id = self._site_tenant_id(site_id)
        if site_tenant_id:
            candidates = {
                employee_id: employee
                for employee_id, employee in candidates.items()
                if not employee.get("tenant_id")
                or int(employee["tenant_id"]) == site_tenant_id
            }
        if len(candidates) > 1:
            return {"ok": False, "reason": "employee_identity_ambiguous"}
        if not candidates:
            return {"ok": False, "reason": "employee_identity_unresolved"}
        return {"ok": True, "employee_id": next(iter(candidates))}

    def _user_matches_employee(self, user_id: int, employee_id: int) -> bool:
        user = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        employee = self.conn.execute(
            "SELECT * FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        if not user or not employee:
            return False
        normalized = str(user["email"] or "").strip().lower()
        emails = {str(employee["email"] or "").strip().lower()}
        if _table_exists(self.conn, "employee_employments"):
            deleted_filter = (
                "AND deleted_at IS NULL"
                if "deleted_at" in _columns(self.conn, "employee_employments")
                else ""
            )
            rows = self.conn.execute(
                f"""
                SELECT lower(trim(work_email)) AS work_email
                FROM employee_employments
                WHERE employee_id = ?
                  AND work_email IS NOT NULL
                  {deleted_filter}
                """,
                (employee_id,),
            ).fetchall()
            emails.update(str(row["work_email"]) for row in rows)
        if normalized not in emails:
            return False
        user_tenant = int(user["tenant_id"] or 0) if "tenant_id" in user.keys() else 0
        employee_tenant = (
            int(employee["tenant_id"] or 0) if "tenant_id" in employee.keys() else 0
        )
        return not (user_tenant and employee_tenant and user_tenant != employee_tenant)

    def _site_tenant_id(self, site_id: int | None) -> int | None:
        if not site_id:
            return None
        site = self.conn.execute("SELECT * FROM sites WHERE id = ?", (site_id,)).fetchone()
        if not site:
            return None
        tenant_id = int(site["tenant_id"] or 0) if "tenant_id" in site.keys() else 0
        if tenant_id:
            return tenant_id
        client_id = int(site["client_id"] or 0) if "client_id" in site.keys() else 0
        if client_id and _table_exists(self.conn, "clients"):
            client = self.conn.execute(
                "SELECT tenant_id FROM clients WHERE id = ?", (client_id,)
            ).fetchone()
            if client and int(client["tenant_id"] or 0):
                return int(client["tenant_id"])
        return None

    def _assignment_tenant_reason(self, assignment: dict, employee_id: int) -> str | None:
        site_id = int(assignment.get("site_id") or 0) or None
        site_tenant_id = self._site_tenant_id(site_id)
        if not site_id or not self.conn.execute(
            "SELECT 1 FROM sites WHERE id = ?", (site_id,)
        ).fetchone():
            return "site_unresolved"
        employee = self.conn.execute(
            "SELECT tenant_id FROM employees WHERE id = ?", (employee_id,)
        ).fetchone()
        if not employee:
            return "employee_id_unresolved"
        employee_tenant_id = int(employee["tenant_id"] or 0) if employee else 0
        assignment_tenant_id = int(assignment.get("tenant_id") or 0)
        tenant_ids = {
            value for value in (site_tenant_id, employee_tenant_id, assignment_tenant_id) if value
        }
        if not tenant_ids:
            return "tenant_unresolved"
        if len(tenant_ids) != 1:
            return "tenant_mismatch"
        return None

    def _ensure_pending_columns(self) -> None:
        if not _table_exists(self.conn, "pending_employee_assignments"):
            return
        columns = _columns(self.conn, "pending_employee_assignments")
        if "employee_id" not in columns:
            self.conn.execute(
                "ALTER TABLE pending_employee_assignments ADD COLUMN employee_id INTEGER"
            )
        if "identity_resolution_status" not in columns:
            self.conn.execute(
                "ALTER TABLE pending_employee_assignments ADD COLUMN identity_resolution_status TEXT"
            )
        self.conn.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_pending_assignments_employee_status
            ON pending_employee_assignments(employee_id, consumed_at, status)
            """
        )

    def _backfill_deterministic_rows(self) -> dict:
        assignments_backfilled = 0
        pending_backfilled = 0
        assignment_rows = self.conn.execute(
            "SELECT * FROM assignments WHERE employee_id IS NULL ORDER BY id"
        ).fetchall()
        for raw in assignment_rows:
            row = dict(raw)
            resolution = self._resolve_assignment_employee(row)
            if not resolution["ok"]:
                continue
            employee_id = int(resolution["employee_id"])
            site_tenant_id = self._site_tenant_id(int(row.get("site_id") or 0) or None)
            self.conn.execute(
                """
                UPDATE assignments
                SET employee_id = ?, tenant_id = COALESCE(tenant_id, ?)
                WHERE id = ? AND employee_id IS NULL
                """,
                (employee_id, site_tenant_id, int(row["id"])),
            )
            assignments_backfilled += 1

        if _table_exists(self.conn, "pending_employee_assignments"):
            rows = self.conn.execute(
                """
                SELECT * FROM pending_employee_assignments
                WHERE consumed_at IS NULL AND assignment_id IS NULL AND employee_id IS NULL
                ORDER BY id
                """
            ).fetchall()
            for raw in rows:
                row = dict(raw)
                resolution = self._resolve_email_employee(
                    str(row.get("employee_email") or ""),
                    site_id=int(row.get("site_id") or 0) or None,
                )
                status = "RESOLVED" if resolution["ok"] else str(resolution["reason"]).upper()
                employee_id = int(resolution["employee_id"]) if resolution["ok"] else None
                self.conn.execute(
                    """
                    UPDATE pending_employee_assignments
                    SET employee_id = ?, identity_resolution_status = ?
                    WHERE id = ?
                    """,
                    (employee_id, status, int(row["id"])),
                )
                if employee_id:
                    pending_backfilled += 1
        return {
            "assignments": assignments_backfilled,
            "pending_assignments": pending_backfilled,
        }

    def _rebuild_assignments(self) -> None:
        self.conn.execute("DROP TABLE IF EXISTS assignments_phase_c_new")
        self.conn.execute(
            """
            CREATE TABLE assignments_phase_c_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                employee_user_id INTEGER,
                client_id INTEGER,
                site_id INTEGER NOT NULL,
                branch_id INTEGER,
                job_title TEXT,
                start_date TEXT NOT NULL,
                end_date TEXT,
                status TEXT NOT NULL DEFAULT 'ACTIVE'
                    CHECK (status IN ('ACTIVE', 'ENDED', 'ARCHIVED')),
                created_at TEXT,
                updated_at TEXT,
                tenant_id INTEGER NOT NULL,
                employee_id INTEGER NOT NULL,
                archived_at TEXT,
                archived_by_user_id INTEGER,
                archive_reason TEXT,
                project_id INTEGER,
                work_mode_policy_id INTEGER,
                default_work_mode TEXT,
                roster_required INTEGER DEFAULT 0,
                FOREIGN KEY (employee_id) REFERENCES employees(id) ON DELETE RESTRICT,
                FOREIGN KEY (employee_user_id) REFERENCES users(id) ON DELETE SET NULL,
                FOREIGN KEY (site_id) REFERENCES sites(id) ON DELETE RESTRICT,
                FOREIGN KEY (client_id) REFERENCES clients(id) ON DELETE RESTRICT,
                FOREIGN KEY (tenant_id) REFERENCES tenants(id) ON DELETE RESTRICT
            )
            """
        )
        ordered_columns = [
            "id", "employee_user_id", "client_id", "site_id", "branch_id",
            "job_title", "start_date", "end_date", "status", "created_at",
            "updated_at", "tenant_id", "employee_id", "archived_at",
            "archived_by_user_id", "archive_reason", "project_id",
            "work_mode_policy_id", "default_work_mode", "roster_required",
        ]
        existing = _columns(self.conn, "assignments")
        missing = [column for column in ordered_columns if column not in existing]
        if missing:
            raise ValueError("Kolom Assignment belum lengkap untuk Phase C.", {"missing": missing})
        columns_sql = ", ".join(ordered_columns)
        self.conn.execute(
            f"INSERT INTO assignments_phase_c_new ({columns_sql}) SELECT {columns_sql} FROM assignments"
        )
        self.conn.execute("DROP TABLE assignments")
        self.conn.execute("ALTER TABLE assignments_phase_c_new RENAME TO assignments")
        for statement in (
            "CREATE INDEX idx_assignments_employee_status ON assignments(employee_id, status, start_date, end_date)",
            "CREATE INDEX idx_assignments_employee_site ON assignments(employee_id, site_id, start_date)",
            "CREATE INDEX idx_assignments_site_status ON assignments(site_id, status, start_date)",
            "CREATE INDEX idx_assignments_tenant_employee ON assignments(tenant_id, employee_id, status, start_date)",
            "CREATE INDEX idx_assignments_user_status ON assignments(employee_user_id, status, start_date)",
            "CREATE INDEX idx_assignments_status_archived ON assignments(status, archived_at)",
        ):
            self.conn.execute(statement)

    def _create_guards(self) -> None:
        self.conn.execute(
            """
            CREATE TRIGGER assignments_phase_c_tenant_insert
            BEFORE INSERT ON assignments
            FOR EACH ROW
            BEGIN
                SELECT CASE WHEN COALESCE((SELECT tenant_id FROM employees WHERE id = NEW.employee_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment employee tenant mismatch') END;
                SELECT CASE WHEN COALESCE((SELECT tenant_id FROM sites WHERE id = NEW.site_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment site tenant mismatch') END;
                SELECT CASE WHEN NEW.client_id IS NOT NULL AND COALESCE((SELECT tenant_id FROM clients WHERE id = NEW.client_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment client tenant mismatch') END;
                SELECT CASE WHEN NEW.client_id IS NOT NULL AND COALESCE((SELECT client_id FROM sites WHERE id = NEW.site_id), NEW.client_id) <> NEW.client_id
                    THEN RAISE(ABORT, 'assignment site client mismatch') END;
                SELECT CASE WHEN NEW.employee_user_id IS NOT NULL AND COALESCE((SELECT tenant_id FROM users WHERE id = NEW.employee_user_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment user tenant mismatch') END;
                SELECT CASE WHEN EXISTS (
                    SELECT 1 FROM assignments a
                    WHERE a.employee_id = NEW.employee_id
                      AND a.status = 'ACTIVE' AND NEW.status = 'ACTIVE'
                      AND date(a.start_date) <= date(COALESCE(NEW.end_date, '9999-12-31'))
                      AND date(NEW.start_date) <= date(COALESCE(a.end_date, '9999-12-31'))
                ) THEN RAISE(ABORT, 'assignment active period overlap') END;
            END
            """
        )
        self.conn.execute(
            """
            CREATE TRIGGER assignments_phase_c_tenant_update
            BEFORE UPDATE OF employee_id, employee_user_id, tenant_id, client_id, site_id, start_date, end_date, status
            ON assignments
            FOR EACH ROW
            BEGIN
                SELECT CASE WHEN COALESCE((SELECT tenant_id FROM employees WHERE id = NEW.employee_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment employee tenant mismatch') END;
                SELECT CASE WHEN COALESCE((SELECT tenant_id FROM sites WHERE id = NEW.site_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment site tenant mismatch') END;
                SELECT CASE WHEN NEW.client_id IS NOT NULL AND COALESCE((SELECT tenant_id FROM clients WHERE id = NEW.client_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment client tenant mismatch') END;
                SELECT CASE WHEN NEW.client_id IS NOT NULL AND COALESCE((SELECT client_id FROM sites WHERE id = NEW.site_id), NEW.client_id) <> NEW.client_id
                    THEN RAISE(ABORT, 'assignment site client mismatch') END;
                SELECT CASE WHEN NEW.employee_user_id IS NOT NULL AND COALESCE((SELECT tenant_id FROM users WHERE id = NEW.employee_user_id), 0) NOT IN (0, NEW.tenant_id)
                    THEN RAISE(ABORT, 'assignment user tenant mismatch') END;
                SELECT CASE WHEN EXISTS (
                    SELECT 1 FROM assignments a
                    WHERE a.id <> NEW.id
                      AND a.employee_id = NEW.employee_id
                      AND a.status = 'ACTIVE' AND NEW.status = 'ACTIVE'
                      AND date(a.start_date) <= date(COALESCE(NEW.end_date, '9999-12-31'))
                      AND date(NEW.start_date) <= date(COALESCE(a.end_date, '9999-12-31'))
                ) THEN RAISE(ABORT, 'assignment active period overlap') END;
            END
            """
        )
