from __future__ import annotations

import re
import sqlite3
from typing import Any

from .errors import (
    EmployeeServiceForbidden,
    EmployeeServiceNotFound,
    EmployeeValidationError,
)
from .permissions import EmployeeActor


EMPLOYEE_BULK_PREVIEW_ACTIONS = {
    "movement": {
        "label": "Buat Movement",
        "limit": 50,
        "required_permissions": {"employee_movement.create"},
    },
    "resign": {
        "label": "Employee Exit",
        "limit": 20,
        "required_permissions": {"employee.resign.bulk", "manage_employees_actions"},
    },
    "archive": {
        "label": "Nonaktifkan / Arsipkan",
        "limit": 20,
        "required_permissions": {"employee.archive.bulk"},
    },
    "account_provision": {
        "label": "Daftarkan akun oleh Admin",
        "limit": 50,
        "required_permissions": {"employee_account.provision"},
    },
}

EMPLOYED_STATUSES = {"active", "probation", "contract", "permanent", "suspended"}
LOGIN_ELIGIBLE_STATUSES = {"active", "probation", "contract", "permanent"}
ARCHIVE_ELIGIBLE_STATUSES = {"draft", "inactive"}
OPEN_MOVEMENT_STATUSES = {
    "DRAFT",
    "PENDING_APPROVAL",
    "APPROVED",
    "SCHEDULED",
    "FAILED",
}
OPEN_RESIGN_STATUSES = {"submitted", "approved", "completed"}
ACTIVE_ASSIGNMENT_STATUSES = {"ACTIVE", "PENDING", "DRAFT"}
_EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class EmployeeBulkPreviewService:
    """Read-only Phase H eligibility preview for Employee collective actions."""

    def __init__(self, conn: sqlite3.Connection):
        self.conn = conn

    def _table_exists(self, table: str) -> bool:
        return self.conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (table,),
        ).fetchone() is not None

    def _table_columns(self, table: str) -> set[str]:
        if not self._table_exists(table):
            return set()
        return {str(row[1]) for row in self.conn.execute(f'PRAGMA table_info("{table}")')}

    @staticmethod
    def _normalize_employee_ids(raw_ids: Any) -> list[int]:
        if not isinstance(raw_ids, list):
            raise EmployeeValidationError(
                "employee_ids wajib berupa daftar Employee ID.",
                details={"field": "employee_ids"},
            )
        normalized: list[int] = []
        seen: set[int] = set()
        for value in raw_ids:
            if isinstance(value, bool):
                raise EmployeeValidationError(
                    "Employee ID wajib berupa angka positif.",
                    details={"field": "employee_ids"},
                )
            try:
                employee_id = int(value)
            except (TypeError, ValueError) as exc:
                raise EmployeeValidationError(
                    "Employee ID wajib berupa angka positif.",
                    details={"field": "employee_ids"},
                ) from exc
            if employee_id <= 0:
                raise EmployeeValidationError(
                    "Employee ID wajib berupa angka positif.",
                    details={"field": "employee_ids"},
                )
            if employee_id not in seen:
                seen.add(employee_id)
                normalized.append(employee_id)
        if not normalized:
            raise EmployeeValidationError(
                "Pilih minimal satu Employee.",
                details={"field": "employee_ids"},
            )
        return normalized

    @staticmethod
    def _assert_actor(actor: Any, tenant_id: int, action: str) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if normalized.role not in {"owner", "hr_superadmin"}:
            if normalized.tenant_id is None or int(normalized.tenant_id) != int(tenant_id):
                raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
            required = EMPLOYEE_BULK_PREVIEW_ACTIONS[action]["required_permissions"]
            if not required.issubset(normalized.permissions):
                raise EmployeeServiceForbidden(
                    "Role tidak memiliki permission untuk preview aksi Employee ini.",
                    details={"action": action},
                )
        return normalized

    def _employee_rows(self, employee_ids: list[int], tenant_id: int) -> list[dict]:
        placeholders = ",".join("?" for _ in employee_ids)
        employment_exists = self._table_exists("employee_employments")
        employment_join = (
            "LEFT JOIN employee_employments ee ON ee.employee_id=e.id AND ee.deleted_at IS NULL"
            if employment_exists
            else ""
        )
        tenant_expression = "COALESCE(ee.tenant_id,e.tenant_id)" if employment_exists else "e.tenant_id"
        status_expression = (
            "COALESCE(NULLIF(ee.employment_status,''), CASE WHEN e.is_active=1 THEN 'active' ELSE 'inactive' END)"
            if employment_exists
            else "CASE WHEN e.is_active=1 THEN 'active' ELSE 'inactive' END"
        )
        number_expression = (
            "COALESCE(NULLIF(ee.employee_number,''),NULLIF(e.employee_number,''),e.nik)"
            if employment_exists
            else "COALESCE(NULLIF(e.employee_number,''),e.nik)"
        )
        email_expression = (
            "COALESCE(NULLIF(ee.work_email,''),e.email)" if employment_exists else "e.email"
        )
        rows = self.conn.execute(
            f"""
            SELECT e.id,
                   {tenant_expression} AS tenant_id,
                   {number_expression} AS employee_number,
                   COALESCE(NULLIF(e.full_name,''),e.name) AS full_name,
                   {email_expression} AS work_email,
                   lower({status_expression}) AS employment_status,
                   COALESCE(e.is_active,0) AS root_is_active
            FROM employees e
            {employment_join}
            WHERE e.deleted_at IS NULL
              AND {tenant_expression} = ?
              AND e.id IN ({placeholders})
            """,
            (tenant_id, *employee_ids),
        ).fetchall()
        by_id = {int(row["id"]): dict(row) for row in rows}
        if len(by_id) != len(employee_ids):
            raise EmployeeServiceNotFound(
                "Satu atau lebih Employee tidak tersedia dalam tenant ini.",
                details={"selected_count": len(employee_ids)},
            )
        return [by_id[employee_id] for employee_id in employee_ids]

    def _users_by_email(self, rows: list[dict]) -> dict[str, dict]:
        if not self._table_exists("users"):
            return {}
        emails = sorted(
            {
                str(row.get("work_email") or "").strip().lower()
                for row in rows
                if str(row.get("work_email") or "").strip()
            }
        )
        if not emails:
            return {}
        placeholders = ",".join("?" for _ in emails)
        user_columns = self._table_columns("users")
        optional = {
            "tenant_id": "NULL AS tenant_id",
            "is_active": "1 AS is_active",
            "must_change_password": "0 AS must_change_password",
            "selfie_path": "NULL AS selfie_path",
        }
        select_parts = ["id", "email", "role"]
        for column, fallback in optional.items():
            select_parts.append(column if column in user_columns else fallback)
        records = self.conn.execute(
            f"SELECT {', '.join(select_parts)} FROM users WHERE lower(email) IN ({placeholders}) ORDER BY id",
            tuple(emails),
        ).fetchall()
        return {str(row["email"] or "").strip().lower(): dict(row) for row in records}

    def _employee_ids_for_statuses(
        self,
        table: str,
        employee_ids: list[int],
        statuses: set[str] | None = None,
    ) -> set[int]:
        columns = self._table_columns(table)
        if "employee_id" not in columns:
            return set()
        placeholders = ",".join("?" for _ in employee_ids)
        clauses = [f"employee_id IN ({placeholders})"]
        params: list[Any] = list(employee_ids)
        if "deleted_at" in columns:
            clauses.append("deleted_at IS NULL")
        status_column = next(
            (column for column in ("status", "request_status") if column in columns),
            None,
        )
        if statuses and status_column:
            status_placeholders = ",".join("?" for _ in statuses)
            clauses.append(f"upper({status_column}) IN ({status_placeholders})")
            params.extend(sorted(str(status).upper() for status in statuses))
        return {
            int(row[0])
            for row in self.conn.execute(
                f"SELECT DISTINCT employee_id FROM {table} WHERE {' AND '.join(clauses)}",
                tuple(params),
            ).fetchall()
            if row[0] is not None
        }

    def _employee_ids_for_email_dependency(self, table: str, rows: list[dict]) -> set[int]:
        columns = self._table_columns(table)
        email_column = next(
            (column for column in ("employee_email", "email") if column in columns),
            None,
        )
        if not email_column:
            return set()
        email_to_id = {
            str(row.get("work_email") or "").strip().lower(): int(row["id"])
            for row in rows
            if str(row.get("work_email") or "").strip()
        }
        if not email_to_id:
            return set()
        placeholders = ",".join("?" for _ in email_to_id)
        clauses = [f"lower({email_column}) IN ({placeholders})"]
        if "deleted_at" in columns:
            clauses.append("deleted_at IS NULL")
        found = self.conn.execute(
            f"SELECT DISTINCT lower({email_column}) FROM {table} WHERE {' AND '.join(clauses)}",
            tuple(email_to_id),
        ).fetchall()
        return {email_to_id[str(row[0]).lower()] for row in found if str(row[0]).lower() in email_to_id}

    @staticmethod
    def _account_state(user: dict | None, tenant_id: int) -> str:
        if not user:
            return "unregistered"
        if str(user.get("role") or "").strip().lower() != "employee":
            return "account_conflict"
        user_tenant = user.get("tenant_id")
        if user_tenant is None or int(user_tenant) != int(tenant_id):
            return "account_conflict"
        if int(user.get("is_active") or 0) != 1:
            return "registered_disabled"
        if int(user.get("must_change_password") or 0) == 0 and str(user.get("selfie_path") or "").strip():
            return "registered_ready"
        return "registered_setup_pending"

    @staticmethod
    def _issue(code: str, message: str) -> dict:
        return {"code": code, "message": message}

    def preview(
        self,
        actor: Any,
        *,
        tenant_id: int,
        action: str,
        employee_ids: Any,
    ) -> dict:
        action_key = str(action or "").strip().lower()
        if action_key not in EMPLOYEE_BULK_PREVIEW_ACTIONS:
            raise EmployeeValidationError(
                "Aksi preview Employee tidak valid.",
                details={"action": action_key},
            )
        if not tenant_id:
            raise EmployeeServiceForbidden("Tenant context wajib untuk preview Employee.")
        normalized_ids = self._normalize_employee_ids(employee_ids)
        action_contract = EMPLOYEE_BULK_PREVIEW_ACTIONS[action_key]
        if len(normalized_ids) > int(action_contract["limit"]):
            raise EmployeeValidationError(
                f"Maksimum {action_contract['limit']} Employee untuk aksi ini.",
                details={"limit": action_contract["limit"], "selected_count": len(normalized_ids)},
            )
        self._assert_actor(actor, int(tenant_id), action_key)
        rows = self._employee_rows(normalized_ids, int(tenant_id))
        users_by_email = self._users_by_email(rows)
        open_movements = self._employee_ids_for_statuses(
            "employee_movement_requests", normalized_ids, OPEN_MOVEMENT_STATUSES
        )
        open_resignations = self._employee_ids_for_statuses(
            "employee_resignations", normalized_ids, OPEN_RESIGN_STATUSES
        )
        active_assignments = self._employee_ids_for_statuses(
            "assignments", normalized_ids, ACTIVE_ASSIGNMENT_STATUSES
        )
        attendance_dependencies = self._employee_ids_for_statuses(
            "attendance", normalized_ids
        ) | self._employee_ids_for_email_dependency("attendance", rows)
        payroll_dependencies: set[int] = set()
        for table in ("payroll", "payrolls", "payroll_records"):
            payroll_dependencies |= self._employee_ids_for_statuses(table, normalized_ids)
            payroll_dependencies |= self._employee_ids_for_email_dependency(table, rows)

        items: list[dict] = []
        for row in rows:
            employee_id = int(row["id"])
            status = str(row.get("employment_status") or "").strip().lower()
            root_active = int(row.get("root_is_active") or 0) == 1
            email = str(row.get("work_email") or "").strip().lower()
            user = users_by_email.get(email)
            account_state = self._account_state(user, int(tenant_id))
            blockers: list[dict] = []
            warnings: list[dict] = []
            outcome = "eligible"

            if action_key == "movement":
                if status not in EMPLOYED_STATUSES or not root_active:
                    blockers.append(self._issue(
                        "movement_lifecycle_ineligible",
                        "Employee bukan lifecycle aktif untuk Movement; gunakan activation atau Rehire yang sesuai.",
                    ))
                if employee_id in open_movements:
                    warnings.append(self._issue(
                        "open_movement_requires_detail_check",
                        "Employee mempunyai Movement terbuka; detail field/effective date wajib diperiksa pada form Movement.",
                    ))
            elif action_key == "resign":
                if status not in EMPLOYED_STATUSES or not root_active:
                    blockers.append(self._issue(
                        "resign_lifecycle_ineligible",
                        "Employee bukan lifecycle aktif yang dapat diproses melalui Employee Exit.",
                    ))
                if employee_id in open_resignations:
                    blockers.append(self._issue(
                        "open_resignation_exists",
                        "Employee sudah mempunyai Employee Exit aktif.",
                    ))
                if employee_id in active_assignments:
                    warnings.append(self._issue(
                        "active_assignment_impact",
                        "Assignment aktif akan masuk impact review Employee Exit.",
                    ))
            elif action_key == "archive":
                if status not in ARCHIVE_ELIGIBLE_STATUSES or root_active:
                    blockers.append(self._issue(
                        "archive_lifecycle_ineligible",
                        "Hanya Employee Draft/inactive tanpa lifecycle aktif yang dapat diarsipkan.",
                    ))
                dependency_map = (
                    (open_movements, "open_movement_dependency", "Movement terbuka harus diselesaikan lebih dahulu."),
                    (open_resignations, "open_resignation_dependency", "Employee Exit terbuka harus diselesaikan lebih dahulu."),
                    (active_assignments, "active_assignment_dependency", "Assignment aktif harus diselesaikan lebih dahulu."),
                    (attendance_dependencies, "attendance_dependency", "Employee memiliki riwayat Attendance dan tidak dapat diarsipkan melalui bulk action."),
                    (payroll_dependencies, "payroll_dependency", "Employee memiliki riwayat Payroll dan tidak dapat diarsipkan melalui bulk action."),
                )
                for dependency_ids, code, message in dependency_map:
                    if employee_id in dependency_ids:
                        blockers.append(self._issue(code, message))
                if account_state in {"registered_ready", "registered_setup_pending"}:
                    blockers.append(self._issue(
                        "active_account_dependency",
                        "Account Employee masih aktif dan harus ditangani melalui lifecycle yang sesuai.",
                    ))
                elif account_state == "account_conflict":
                    blockers.append(self._issue(
                        "account_identity_conflict",
                        "Email terhubung ke User role atau tenant lain; konflik identity harus diselesaikan lebih dahulu.",
                    ))
                elif account_state == "registered_disabled":
                    warnings.append(self._issue(
                        "disabled_account_retained",
                        "Account nonaktif akan tetap dipertahankan sebagai history.",
                    ))
            elif action_key == "account_provision":
                if status not in LOGIN_ELIGIBLE_STATUSES or not root_active:
                    blockers.append(self._issue(
                        "account_lifecycle_ineligible",
                        "Akun hanya dapat dibuat untuk Employee lifecycle aktif dan login-eligible.",
                    ))
                if not _EMAIL_PATTERN.fullmatch(email):
                    blockers.append(self._issue(
                        "work_email_invalid",
                        "Canonical work email wajib valid sebelum akun dibuat.",
                    ))
                if account_state == "account_conflict":
                    blockers.append(self._issue(
                        "account_identity_conflict",
                        "Email sudah dipakai User role atau tenant lain dan tidak boleh diambil alih.",
                    ))
                elif account_state != "unregistered":
                    outcome = "unchanged"
                    warnings.append(self._issue(
                        "account_already_registered",
                        "Account sudah terdaftar; preview tidak mereset atau mengubah password.",
                    ))

            if blockers:
                outcome = "blocked"
            items.append(
                {
                    "employee_id": employee_id,
                    "employee_number": row.get("employee_number") or "-",
                    "full_name": row.get("full_name") or "-",
                    "work_email": email,
                    "employment_status": status or "unknown",
                    "account_state": account_state,
                    "outcome": outcome,
                    "blockers": blockers,
                    "warnings": warnings,
                }
            )

        eligible_count = sum(item["outcome"] == "eligible" for item in items)
        blocked_count = sum(item["outcome"] == "blocked" for item in items)
        unchanged_count = sum(item["outcome"] == "unchanged" for item in items)
        return {
            "phase": "H",
            "read_only": True,
            "execute_available": False,
            "action": action_key,
            "action_label": action_contract["label"],
            "limit": action_contract["limit"],
            "selected_count": len(items),
            "eligible_count": eligible_count,
            "blocked_count": blocked_count,
            "unchanged_count": unchanged_count,
            "items": items,
        }
