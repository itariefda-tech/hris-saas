from __future__ import annotations

import sqlite3
from datetime import date, datetime, timedelta
from typing import Any

from services.employee.errors import EmployeeServiceNotFound, EmployeeValidationError


ASSIGNMENT_STATUSES = {"ACTIVE", "ENDED"}
ASSIGNMENT_SHIFT_DEPRECATION_WARNING = (
    "Field shift_id pada Assignment sudah deprecated dan diabaikan. "
    "Kelola jadwal Shift per Employee melalui Employee Roster."
)
ASSIGNMENT_WORK_MODE_DEPRECATION_WARNING = (
    "Field Work Mode pada Assignment sudah retired dan diabaikan. "
    "Kelola Work Mode per Employee/date melalui Employee Roster."
)


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_key() -> str:
    return date.today().isoformat()


def _row_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row else None


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {str(row[1]) for row in rows}


def _table_exists(conn: sqlite3.Connection, table: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table,),
    ).fetchone() is not None


class AssignmentRepository:
    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def columns(self) -> set[str]:
        return _table_columns(self.conn, "assignments")

    def get(self, assignment_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM assignments WHERE id = ?", (assignment_id,)).fetchone()
        return _row_dict(row)

    def get_required(self, assignment_id: int) -> dict:
        row = self.get(assignment_id)
        if not row:
            raise EmployeeServiceNotFound("Assignment tidak ditemukan.", details={"assignment_id": assignment_id})
        return row

    def site(self, site_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM sites WHERE id = ?", (site_id,)).fetchone()
        return _row_dict(row)

    def user(self, user_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_dict(row)

    def employee(self, employee_id: int) -> dict | None:
        row = self.conn.execute("SELECT * FROM employees WHERE id = ?", (employee_id,)).fetchone()
        return _row_dict(row)

    def client(self, client_id: int | None) -> dict | None:
        if not client_id or not _table_exists(self.conn, "clients"):
            return None
        row = self.conn.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
        return _row_dict(row)

    def users_by_email(self, email: str) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT *
            FROM users
            WHERE lower(email) = lower(?)
            ORDER BY id
            """,
            (email,),
        ).fetchall()
        return [dict(row) for row in rows]

    def employees_by_email(self, email: str) -> list[dict]:
        rows = self.conn.execute(
            """
            SELECT *
            FROM employees
            WHERE lower(email) = lower(?)
            ORDER BY id
            """,
            (email,),
        ).fetchall()
        return [dict(row) for row in rows]

    def employment_employee_ids_by_work_email(self, email: str) -> list[int]:
        if not self.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='employee_employments'").fetchone():
            return []
        deleted_filter = "AND deleted_at IS NULL" if "deleted_at" in _table_columns(self.conn, "employee_employments") else ""
        rows = self.conn.execute(
            f"""
            SELECT DISTINCT employee_id
            FROM employee_employments
            WHERE lower(work_email) = lower(?)
              {deleted_filter}
            ORDER BY employee_id
            """,
            (email,),
        ).fetchall()
        return [int(row["employee_id"]) for row in rows]

    def employment_work_emails(self, employee_id: int) -> list[str]:
        if not _table_exists(self.conn, "employee_employments"):
            return []
        deleted_filter = (
            "AND deleted_at IS NULL"
            if "deleted_at" in _table_columns(self.conn, "employee_employments")
            else ""
        )
        rows = self.conn.execute(
            f"""
            SELECT DISTINCT lower(trim(work_email)) AS work_email
            FROM employee_employments
            WHERE employee_id = ?
              AND work_email IS NOT NULL
              AND trim(work_email) <> ''
              {deleted_filter}
            ORDER BY work_email
            """,
            (employee_id,),
        ).fetchall()
        return [str(row["work_email"]) for row in rows]

    def employee_user_id_is_nullable(self) -> bool:
        rows = self.conn.execute("PRAGMA table_info(assignments)").fetchall()
        for row in rows:
            if str(row[1]) == "employee_user_id":
                return int(row[3] or 0) == 0
        return False

    def end_other_active_assignments(
        self,
        *,
        assignment_id: int | None,
        employee_user_id: int | None,
        employee_id: int,
        end_date: str,
    ) -> None:
        next_start = date.fromisoformat(end_date)
        previous_end = (next_start - timedelta(days=1)).isoformat()
        clauses = ["upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'"]
        params: list[Any] = [previous_end, _now_ts()]
        identity_clauses: list[str] = []
        identity_params: list[Any] = []
        if "employee_id" in self.columns():
            identity_clauses.append("employee_id = ?")
            identity_params.append(employee_id)
        if employee_user_id is not None:
            identity_clauses.append("(employee_id IS NULL AND employee_user_id = ?)")
            identity_params.append(employee_user_id)
        clauses.append(f"({' OR '.join(identity_clauses)})")
        params.extend(identity_params)
        clauses.append("start_date < ?")
        params.append(end_date)
        if assignment_id:
            clauses.append("id != ?")
            params.append(assignment_id)
        self.conn.execute(
            f"""
            UPDATE assignments
            SET status = 'ENDED', end_date = ?, updated_at = ?
            WHERE {' AND '.join(clauses)}
            """,
            tuple(params),
        )

    def active_assignment_on_start(
        self,
        *,
        assignment_id: int | None,
        employee_user_id: int | None,
        employee_id: int,
        start_date: str,
    ) -> dict | None:
        columns = self.columns()
        identity_clauses: list[str] = []
        params: list[Any] = []
        if "employee_id" in columns:
            identity_clauses.append("employee_id = ?")
            params.append(employee_id)
        if employee_user_id is not None:
            identity_clauses.append("(employee_id IS NULL AND employee_user_id = ?)")
            params.append(employee_user_id)
        clauses = [
            "upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'",
            f"({' OR '.join(identity_clauses)})",
            "start_date = ?",
        ]
        params.append(start_date)
        if assignment_id:
            clauses.append("id != ?")
            params.append(assignment_id)
        row = self.conn.execute(
            f"""
            SELECT *
            FROM assignments
            WHERE {' AND '.join(clauses)}
            ORDER BY id
            LIMIT 1
            """,
            tuple(params),
        ).fetchone()
        return _row_dict(row)

    def next_active_assignment_start(
        self,
        *,
        assignment_id: int | None,
        employee_user_id: int | None,
        employee_id: int,
        start_date: str,
    ) -> str | None:
        columns = self.columns()
        identity_clauses: list[str] = []
        params: list[Any] = []
        if "employee_id" in columns:
            identity_clauses.append("employee_id = ?")
            params.append(employee_id)
        if employee_user_id is not None:
            identity_clauses.append("(employee_id IS NULL AND employee_user_id = ?)")
            params.append(employee_user_id)
        clauses = [
            "upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'",
            f"({' OR '.join(identity_clauses)})",
            "start_date > ?",
        ]
        params.append(start_date)
        if assignment_id:
            clauses.append("id != ?")
            params.append(assignment_id)
        row = self.conn.execute(
            f"""
            SELECT MIN(start_date) AS next_start
            FROM assignments
            WHERE {' AND '.join(clauses)}
            """,
            tuple(params),
        ).fetchone()
        return str(row["next_start"]) if row and row["next_start"] else None

    def insert(self, payload: dict) -> int:
        columns = self.columns()
        insert_columns = [
            "employee_user_id",
            "client_id",
            "site_id",
            "branch_id",
            "job_title",
            "start_date",
            "end_date",
            "status",
            "created_at",
            "updated_at",
        ]
        values: list[Any] = [
            payload.get("employee_user_id"),
            payload.get("client_id"),
            payload["site_id"],
            payload.get("branch_id"),
            payload.get("job_title"),
            payload["start_date"],
            payload.get("end_date"),
            payload["status"],
            _now_ts(),
            _now_ts(),
        ]
        for optional in ("tenant_id", "employee_id"):
            if optional in columns:
                insert_columns.insert(0, optional)
                values.insert(0, payload.get(optional))
        if "position_id" in columns:
            insert_columns.insert(0, "position_id")
            values.insert(0, payload.get("position_id"))
        placeholders = ", ".join("?" for _ in insert_columns)
        cur = self.conn.execute(
            f"""
            INSERT INTO assignments ({', '.join(insert_columns)})
            VALUES ({placeholders})
            """,
            tuple(values),
        )
        return int(cur.lastrowid)

    def update(self, assignment_id: int, payload: dict) -> None:
        columns = self.columns()
        assignments = [
            "employee_user_id = ?",
            "client_id = ?",
            "site_id = ?",
            "branch_id = ?",
            "job_title = ?",
            "start_date = ?",
            "end_date = ?",
            "status = ?",
            "updated_at = ?",
        ]
        values: list[Any] = [
            payload.get("employee_user_id"),
            payload.get("client_id"),
            payload["site_id"],
            payload.get("branch_id"),
            payload.get("job_title"),
            payload["start_date"],
            payload.get("end_date"),
            payload["status"],
            _now_ts(),
        ]
        for optional in ("tenant_id", "employee_id"):
            if optional in columns:
                assignments.insert(0, f"{optional} = ?")
                values.insert(0, payload.get(optional))
        if "position_id" in columns:
            assignments.insert(0, "position_id = ?")
            values.insert(0, payload.get("position_id"))
        values.append(assignment_id)
        self.conn.execute(
            f"""
            UPDATE assignments
            SET {', '.join(assignments)}
            WHERE id = ?
            """,
            tuple(values),
        )

    def end(self, assignment_id: int, end_date: str | None = None) -> None:
        self.conn.execute(
            """
            UPDATE assignments
            SET status = 'ENDED',
                end_date = CASE
                    WHEN ? IS NOT NULL THEN ?
                    WHEN end_date IS NULL OR end_date = '' THEN ?
                    ELSE end_date
                END,
                updated_at = ?
            WHERE id = ?
            """,
            (end_date, end_date, _today_key(), _now_ts(), assignment_id),
        )

    def archive(self, assignment_id: int, *, actor_user_id: int | None = None, reason: str | None = None) -> None:
        columns = self.columns()
        assignments = [
            "status = ?",
            "end_date = CASE WHEN end_date IS NULL OR end_date = '' THEN ? ELSE end_date END",
            "updated_at = ?",
        ]
        values: list[Any] = ["ARCHIVED", _today_key(), _now_ts()]
        if "archived_at" in columns:
            assignments.append("archived_at = ?")
            values.append(_now_ts())
        if "archived_by_user_id" in columns:
            assignments.append("archived_by_user_id = ?")
            values.append(actor_user_id)
        if "archive_reason" in columns:
            assignments.append("archive_reason = ?")
            values.append(reason)
        values.append(assignment_id)
        self.conn.execute(
            f"""
            UPDATE assignments
            SET {', '.join(assignments)}
            WHERE id = ?
            """,
            tuple(values),
        )


class AssignmentService:
    def __init__(self, conn: sqlite3.Connection, *, audit_hook=None):
        self.conn = conn
        self.repo = AssignmentRepository(conn)
        self.audit_hook = audit_hook or (lambda _: None)
        self.compatibility_warnings: list[str] = []

    def get_assignment(self, assignment_id: int) -> dict:
        return self.repo.get_required(assignment_id)

    def preview_assignment(self, payload: dict) -> dict:
        """Validate and normalize an Assignment command without writing domain data."""
        from services.position_sync import ensure_assignment_position_schema

        ensure_assignment_position_schema(self.conn)
        self.compatibility_warnings = []
        return self._normalize_payload(payload)

    def create_assignment(self, payload: dict, *, actor: Any = None) -> dict:
        from services.position_sync import ensure_assignment_position_schema, sync_employee_position

        ensure_assignment_position_schema(self.conn)
        self.compatibility_warnings = []
        normalized = self._normalize_payload(payload)
        if normalized["status"] == "ACTIVE":
            normalized = self._prepare_active_period(normalized, assignment_id=None)
            self.repo.end_other_active_assignments(
                assignment_id=None,
                employee_user_id=normalized["employee_user_id"],
                employee_id=normalized.get("employee_id"),
                end_date=normalized["start_date"],
            )
        assignment_id = self.repo.insert(normalized)
        if normalized.get("position_id") is not None:
            sync_employee_position(
                self.conn,
                employee_id=int(normalized["employee_id"]),
                position_id=int(normalized["position_id"]),
                tenant_id=normalized.get("tenant_id"),
                source="assignment",
            )
        row = self.repo.get_required(assignment_id)
        self._emit("assignment.create", actor, None, row)
        return row

    def update_assignment(self, assignment_id: int, payload: dict, *, actor: Any = None, expected_updated_at: str | None = None) -> dict:
        from services.position_sync import ensure_assignment_position_schema, sync_employee_position

        ensure_assignment_position_schema(self.conn)
        self.compatibility_warnings = []
        before = self.repo.get_required(assignment_id)
        self._assert_not_stale(before, expected_updated_at)
        normalized = self._normalize_payload(payload, existing=before)
        if normalized["status"] == "ACTIVE":
            normalized = self._prepare_active_period(normalized, assignment_id=assignment_id)
            self.repo.end_other_active_assignments(
                assignment_id=assignment_id,
                employee_user_id=normalized["employee_user_id"],
                employee_id=normalized.get("employee_id"),
                end_date=normalized["start_date"],
            )
        self.repo.update(assignment_id, normalized)
        if normalized.get("position_id") is not None:
            sync_employee_position(
                self.conn,
                employee_id=int(normalized["employee_id"]),
                position_id=int(normalized["position_id"]),
                tenant_id=normalized.get("tenant_id"),
                source="assignment",
            )
        after = self.repo.get_required(assignment_id)
        self._emit("assignment.update", actor, before, after)
        return after

    def end_assignment(self, assignment_id: int, *, end_date: str | None = None, actor: Any = None, expected_updated_at: str | None = None) -> dict:
        before = self.repo.get_required(assignment_id)
        self._assert_not_stale(before, expected_updated_at)
        self.repo.end(assignment_id, end_date=end_date)
        after = self.repo.get_required(assignment_id)
        self._emit("assignment.end", actor, before, after)
        return after

    def archive_assignment(self, assignment_id: int, *, actor: Any = None, reason: str | None = None, expected_updated_at: str | None = None) -> dict:
        before = self.repo.get_required(assignment_id)
        self._assert_not_stale(before, expected_updated_at)
        self.repo.archive(assignment_id, actor_user_id=self._actor_id(actor), reason=reason)
        after = self.repo.get_required(assignment_id)
        self._emit("assignment.archive", actor, before, after)
        return after

    def _normalize_payload(self, payload: dict, *, existing: dict | None = None) -> dict:
        site_id = self._required_int(payload.get("site_id"), "site_id")
        site = self.repo.site(site_id)
        if not site:
            raise EmployeeValidationError("Site assignment tidak ditemukan.", details={"field": "site_id", "site_id": site_id})
        if "is_active" in site and site.get("is_active") is not None and int(site.get("is_active")) != 1:
            raise EmployeeValidationError("Site assignment sedang tidak aktif.", details={"field": "site_id", "site_id": site_id})
        if str(site.get("deleted_at") or "").strip():
            raise EmployeeValidationError("Site assignment sudah diarsipkan.", details={"field": "site_id", "site_id": site_id})

        # Deprecation warnings are ordered before identity compatibility warnings
        # so callers can reliably surface the retired scheduling-owner contract.
        if "shift_id" in payload:
            self.compatibility_warnings.append(ASSIGNMENT_SHIFT_DEPRECATION_WARNING)
        if payload.get("work_mode_policy_id") not in (None, "") or str(
            payload.get("default_work_mode") or ""
        ).strip():
            self.compatibility_warnings.append(ASSIGNMENT_WORK_MODE_DEPRECATION_WARNING)

        employee_id, employee_user_id = self._resolve_identity(payload)
        user = self.repo.user(employee_user_id) if employee_user_id else None
        employee = self.repo.employee(employee_id)
        status = str(payload.get("status") or "ACTIVE").strip().upper()
        if status not in ASSIGNMENT_STATUSES:
            raise EmployeeValidationError("Status assignment tidak valid.", details={"status": status})
        start_date = self._date_value(payload.get("start_date"), "start_date", required=True)
        end_date = self._date_value(payload.get("end_date"), "end_date")
        if status == "ENDED" and not end_date:
            end_date = start_date
        if end_date and end_date < start_date:
            raise EmployeeValidationError(
                "Tanggal selesai assignment tidak boleh sebelum tanggal mulai.",
                details={"field": "end_date", "start_date": start_date, "end_date": end_date},
            )

        site_columns = set(site.keys())
        site_tenant_id = self._optional_int(
            site.get("tenant_id") if "tenant_id" in site_columns else payload.get("tenant_id"),
            "tenant_id",
        )
        client = self.repo.client(site.get("client_id"))
        client_tenant_id = self._optional_int((client or {}).get("tenant_id"), "client.tenant_id")
        if site_tenant_id and client_tenant_id and site_tenant_id != client_tenant_id:
            raise EmployeeValidationError(
                "Tenant Site tidak cocok dengan tenant Client.",
                details={"site_id": site_id, "site_tenant_id": site_tenant_id, "client_tenant_id": client_tenant_id},
            )
        resolved_tenant_id = site_tenant_id or client_tenant_id
        for source, row in (("user", user), ("employee", employee)):
            row_tenant_id = self._optional_int((row or {}).get("tenant_id"), f"{source}.tenant_id")
            if resolved_tenant_id and row_tenant_id and row_tenant_id != resolved_tenant_id:
                raise EmployeeValidationError(
                    f"{source.title()} assignment tidak berada dalam tenant Site.",
                    details={
                        "field": f"{source}_id",
                        "site_id": site_id,
                        "site_tenant_id": resolved_tenant_id,
                        f"{source}_tenant_id": row_tenant_id,
                    },
                )

        position_id = self._optional_int(payload.get("position_id"), "position_id")
        job_title = str(payload.get("job_title") or "").strip() or None
        if position_id is not None:
            from services.position_sync import canonical_position

            position = canonical_position(
                self.conn,
                position_id=position_id,
                tenant_id=resolved_tenant_id,
            )
            job_title = str(position["name"])

        return {
            "tenant_id": resolved_tenant_id,
            "employee_id": employee_id,
            "employee_user_id": employee_user_id,
            "client_id": site.get("client_id"),
            "site_id": site_id,
            "branch_id": site_id,
            "position_id": position_id,
            "job_title": job_title,
            "start_date": start_date,
            "end_date": end_date,
            "status": status,
        }

    def _prepare_active_period(self, payload: dict, *, assignment_id: int | None) -> dict:
        normalized = dict(payload)
        same_start = self.repo.active_assignment_on_start(
            assignment_id=assignment_id,
            employee_user_id=normalized["employee_user_id"],
            employee_id=normalized.get("employee_id"),
            start_date=normalized["start_date"],
        )
        if same_start:
            raise EmployeeValidationError(
                "Assignment aktif lain sudah dimulai pada tanggal yang sama.",
                details={
                    "assignment_id": assignment_id,
                    "conflicting_assignment_id": same_start.get("id"),
                    "start_date": normalized["start_date"],
                },
            )
        next_start = self.repo.next_active_assignment_start(
            assignment_id=assignment_id,
            employee_user_id=normalized["employee_user_id"],
            employee_id=normalized.get("employee_id"),
            start_date=normalized["start_date"],
        )
        if next_start:
            capped_end = (date.fromisoformat(next_start) - timedelta(days=1)).isoformat()
            if not normalized.get("end_date") or normalized["end_date"] >= next_start:
                normalized["end_date"] = capped_end
        return normalized

    def _resolve_identity(self, payload: dict) -> tuple[int, int | None]:
        employee_user_id = self._optional_int(payload.get("employee_user_id"), "employee_user_id")
        employee_id = self._optional_int(payload.get("employee_id"), "employee_id")
        user = self.repo.user(employee_user_id) if employee_user_id else None
        employee = self.repo.employee(employee_id) if employee_id else None

        if employee_id and not employee:
            raise EmployeeValidationError("Employee assignment tidak ditemukan.", details={"field": "employee_id", "employee_id": employee_id})
        if employee_user_id and not user:
            raise EmployeeValidationError("User assignment tidak ditemukan.", details={"field": "employee_user_id", "employee_user_id": employee_user_id})

        if user and not employee:
            email = str(user.get("email") or "").strip()
            employees = self.repo.employees_by_email(email)
            if len(employees) == 1:
                employee = employees[0]
                employee_id = int(employee["id"])
            else:
                employment_employee_ids = self.repo.employment_employee_ids_by_work_email(email)
                if len(employment_employee_ids) == 1:
                    employee_id = int(employment_employee_ids[0])
                    employee = self.repo.employee(employee_id)

            if employee:
                self.compatibility_warnings.append(
                    "employee_user_id diterima melalui compatibility adapter; kirim employee_id sebagai identity canonical."
                )

        if not employee_id or not employee:
            raise EmployeeValidationError(
                "employee_id canonical wajib diisi atau harus dapat dipetakan secara tunggal dari employee_user_id.",
                details={"fields": ["employee_id", "employee_user_id"]},
            )

        if employee and not user:
            employee_emails = {
                str(employee.get("email") or "").strip().lower(),
                *self.repo.employment_work_emails(int(employee_id)),
            }
            employee_emails.discard("")
            users_by_id: dict[int, dict] = {}
            for email in employee_emails:
                for candidate in self.repo.users_by_email(email):
                    users_by_id[int(candidate["id"])] = candidate
            employee_tenant_id = self._optional_int(employee.get("tenant_id"), "employee.tenant_id")
            candidates = []
            for candidate in users_by_id.values():
                user_tenant_id = self._optional_int(candidate.get("tenant_id"), "user.tenant_id")
                if employee_tenant_id and user_tenant_id and employee_tenant_id != user_tenant_id:
                    continue
                candidates.append(candidate)
            if len(candidates) == 1:
                user = candidates[0]
                employee_user_id = int(user["id"])
            elif len(candidates) > 1:
                self.compatibility_warnings.append(
                    "Lebih dari satu User cocok dengan Employee; employee_user_id dibiarkan kosong dan tidak ditebak."
                )

        if employee_user_id is None and not self.repo.employee_user_id_is_nullable():
            raise EmployeeValidationError(
                "Schema Assignment belum menerima Employee tanpa User. Jalankan dan verifikasi migration Phase C terlebih dahulu.",
                details={"field": "employee_user_id", "migration_required": True},
            )

        if employee and user:
            user_email = str(user.get("email") or "").strip().lower()
            employee_emails = {
                str(employee.get("email") or "").strip().lower(),
                *self.repo.employment_work_emails(int(employee_id)),
            }
            employee_emails.discard("")
            if employee_emails and user_email and user_email not in employee_emails:
                raise EmployeeValidationError(
                    "employee_id tidak cocok dengan employee_user_id.",
                    details={"employee_id": employee_id, "employee_user_id": employee_user_id},
                )

        return int(employee_id), int(employee_user_id) if employee_user_id else None

    def _assert_not_stale(self, current: dict, expected_updated_at: str | None) -> None:
        if expected_updated_at is None:
            return
        current_updated_at = str(current.get("updated_at") or "")
        if current_updated_at != str(expected_updated_at):
            raise EmployeeValidationError(
                "Assignment sudah berubah. Muat ulang data sebelum menyimpan.",
                details={"field": "updated_at", "expected": expected_updated_at, "actual": current_updated_at},
            )

    def _emit(self, action: str, actor: Any, before: dict | None, after: dict | None) -> None:
        self.audit_hook(
            {
                "action": action,
                "entity_type": "assignment",
                "entity_id": (after or before or {}).get("id"),
                "actor": self._audit_safe(actor),
                "before": self._audit_safe(before),
                "after": self._audit_safe(after),
                "compatibility_warnings": list(self.compatibility_warnings),
            }
        )

    def _audit_safe(self, value: Any) -> Any:
        if isinstance(value, dict):
            return {str(key): self._audit_safe(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self._audit_safe(item) for item in value[:50]]
        if isinstance(value, (set, frozenset, tuple)):
            return [self._audit_safe(item) for item in list(value)[:50]]
        if isinstance(value, (date, datetime)):
            return value.isoformat()
        if hasattr(value, "user_id") or hasattr(value, "role") or hasattr(value, "tenant_id"):
            return {
                "user_id": getattr(value, "user_id", None),
                "role": getattr(value, "role", None),
                "tenant_id": getattr(value, "tenant_id", None),
                "permissions": sorted(getattr(value, "permissions", []) or []),
            }
        return value

    def _actor_id(self, actor: Any) -> int | None:
        if actor is None:
            return None
        if isinstance(actor, dict):
            raw = actor.get("id") or actor.get("user_id")
        else:
            raw = getattr(actor, "id", None) or getattr(actor, "user_id", None)
        try:
            return int(raw) if raw not in (None, "") else None
        except (TypeError, ValueError):
            return None

    def _required_int(self, value: Any, field: str) -> int:
        parsed = self._optional_int(value, field)
        if parsed is None:
            raise EmployeeValidationError(f"{field} wajib diisi.", details={"field": field})
        return parsed

    def _optional_int(self, value: Any, field: str) -> int | None:
        if value in (None, ""):
            return None
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise EmployeeValidationError(f"{field} tidak valid.", details={"field": field, "value": value}) from exc

    def _date_value(self, value: Any, field: str, *, required: bool = False) -> str | None:
        raw = str(value or "").strip()
        if not raw:
            if required:
                raise EmployeeValidationError(f"{field} wajib diisi.", details={"field": field})
            return None
        try:
            return date.fromisoformat(raw).isoformat()
        except ValueError as exc:
            raise EmployeeValidationError(
                f"{field} wajib format YYYY-MM-DD.",
                details={"field": field, "value": raw},
            ) from exc
