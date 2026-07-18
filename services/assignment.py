from __future__ import annotations

import sqlite3
from datetime import date, datetime
from typing import Any

from services.employee.errors import EmployeeServiceNotFound, EmployeeValidationError


ASSIGNMENT_STATUSES = {"ACTIVE", "ENDED"}


def _now_ts() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _today_key() -> str:
    return date.today().isoformat()


def _row_dict(row: sqlite3.Row | None) -> dict | None:
    return dict(row) if row else None


def _table_columns(conn: sqlite3.Connection, table: str) -> set[str]:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return {str(row[1]) for row in rows}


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

    def end_other_active_assignments(
        self,
        *,
        assignment_id: int | None,
        employee_user_id: int,
        employee_id: int | None,
        end_date: str,
    ) -> None:
        clauses = ["upper(COALESCE(status, 'ACTIVE')) = 'ACTIVE'"]
        params: list[Any] = [end_date, _now_ts()]
        identity_clauses = ["employee_user_id = ?"]
        identity_params: list[Any] = [employee_user_id]
        if employee_id is not None and "employee_id" in self.columns():
            identity_clauses.append("employee_id = ?")
            identity_params.append(employee_id)
        clauses.append(f"({' OR '.join(identity_clauses)})")
        params.extend(identity_params)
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

    def insert(self, payload: dict) -> int:
        columns = self.columns()
        insert_columns = [
            "employee_user_id",
            "client_id",
            "site_id",
            "branch_id",
            "shift_id",
            "job_title",
            "start_date",
            "end_date",
            "status",
            "created_at",
            "updated_at",
        ]
        values: list[Any] = [
            payload["employee_user_id"],
            payload.get("client_id"),
            payload["site_id"],
            payload.get("branch_id"),
            payload.get("shift_id"),
            payload.get("job_title"),
            payload["start_date"],
            payload.get("end_date"),
            payload["status"],
            _now_ts(),
            _now_ts(),
        ]
        for optional in ("tenant_id", "employee_id", "work_mode_policy_id", "default_work_mode"):
            if optional in columns:
                insert_columns.insert(0, optional)
                values.insert(0, payload.get(optional))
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
            "shift_id = ?",
            "job_title = ?",
            "start_date = ?",
            "end_date = ?",
            "status = ?",
            "updated_at = ?",
        ]
        values: list[Any] = [
            payload["employee_user_id"],
            payload.get("client_id"),
            payload["site_id"],
            payload.get("branch_id"),
            payload.get("shift_id"),
            payload.get("job_title"),
            payload["start_date"],
            payload.get("end_date"),
            payload["status"],
            _now_ts(),
        ]
        for optional in ("tenant_id", "employee_id", "work_mode_policy_id", "default_work_mode"):
            if optional in columns:
                assignments.insert(0, f"{optional} = ?")
                values.insert(0, payload.get(optional))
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

    def get_assignment(self, assignment_id: int) -> dict:
        return self.repo.get_required(assignment_id)

    def create_assignment(self, payload: dict, *, actor: Any = None) -> dict:
        normalized = self._normalize_payload(payload)
        if normalized["status"] == "ACTIVE":
            self.repo.end_other_active_assignments(
                assignment_id=None,
                employee_user_id=normalized["employee_user_id"],
                employee_id=normalized.get("employee_id"),
                end_date=normalized["start_date"],
            )
        assignment_id = self.repo.insert(normalized)
        row = self.repo.get_required(assignment_id)
        self._emit("assignment.create", actor, None, row)
        return row

    def update_assignment(self, assignment_id: int, payload: dict, *, actor: Any = None, expected_updated_at: str | None = None) -> dict:
        before = self.repo.get_required(assignment_id)
        self._assert_not_stale(before, expected_updated_at)
        normalized = self._normalize_payload(payload)
        if normalized["status"] == "ACTIVE":
            self.repo.end_other_active_assignments(
                assignment_id=assignment_id,
                employee_user_id=normalized["employee_user_id"],
                employee_id=normalized.get("employee_id"),
                end_date=normalized["start_date"],
            )
        self.repo.update(assignment_id, normalized)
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

    def _normalize_payload(self, payload: dict) -> dict:
        site_id = self._required_int(payload.get("site_id"), "site_id")
        site = self.repo.site(site_id)
        if not site:
            raise EmployeeValidationError("Site assignment tidak ditemukan.", details={"field": "site_id", "site_id": site_id})

        employee_user_id, employee_id = self._resolve_identity(payload)
        status = str(payload.get("status") or "ACTIVE").strip().upper()
        if status not in ASSIGNMENT_STATUSES:
            raise EmployeeValidationError("Status assignment tidak valid.", details={"status": status})
        start_date = str(payload.get("start_date") or "").strip()
        if not start_date:
            raise EmployeeValidationError("Tanggal mulai assignment wajib diisi.", details={"field": "start_date"})
        end_date = str(payload.get("end_date") or "").strip() or None
        if status == "ENDED" and not end_date:
            end_date = start_date

        site_columns = set(site.keys())
        return {
            "tenant_id": site.get("tenant_id") if "tenant_id" in site_columns else payload.get("tenant_id"),
            "employee_id": employee_id,
            "employee_user_id": employee_user_id,
            "client_id": site.get("client_id"),
            "site_id": site_id,
            "branch_id": payload.get("branch_id") if payload.get("branch_id") is not None else site_id,
            "shift_id": self._optional_int(payload.get("shift_id"), "shift_id"),
            "job_title": (str(payload.get("job_title") or "").strip() or None),
            "start_date": start_date,
            "end_date": end_date,
            "status": status,
            "work_mode_policy_id": self._optional_int(payload.get("work_mode_policy_id"), "work_mode_policy_id"),
            "default_work_mode": (str(payload.get("default_work_mode") or "").strip() or None),
        }

    def _resolve_identity(self, payload: dict) -> tuple[int, int | None]:
        employee_user_id = self._optional_int(payload.get("employee_user_id"), "employee_user_id")
        employee_id = self._optional_int(payload.get("employee_id"), "employee_id")
        user = self.repo.user(employee_user_id) if employee_user_id else None
        employee = self.repo.employee(employee_id) if employee_id else None

        if employee_id and not employee:
            raise EmployeeValidationError("Employee assignment tidak ditemukan.", details={"field": "employee_id", "employee_id": employee_id})
        if employee_user_id and not user:
            raise EmployeeValidationError("User assignment tidak ditemukan.", details={"field": "employee_user_id", "employee_user_id": employee_user_id})

        if employee and not user:
            email = str(employee.get("email") or "").strip()
            users = self.repo.users_by_email(email)
            if len(users) != 1:
                raise EmployeeValidationError("Employee tidak punya user compatibility yang unambiguous.", details={"field": "employee_id", "employee_id": employee_id})
            user = users[0]
            employee_user_id = int(user["id"])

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

        if not employee_user_id:
            raise EmployeeValidationError("employee_user_id atau employee_id wajib diisi.", details={"fields": ["employee_user_id", "employee_id"]})

        if employee and user:
            employee_email = str(employee.get("email") or "").strip().lower()
            user_email = str(user.get("email") or "").strip().lower()
            if employee_email and user_email and employee_email != user_email:
                raise EmployeeValidationError(
                    "employee_id tidak cocok dengan employee_user_id.",
                    details={"employee_id": employee_id, "employee_user_id": employee_user_id},
                )

        return int(employee_user_id), int(employee_id) if employee_id else None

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
