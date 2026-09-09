from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any

from services.employee.errors import EmployeeServiceForbidden, EmployeeServiceNotFound, EmployeeValidationError
from services.employee.permissions import EmployeeActor


ORG_VIEW_PERMISSIONS = {"organization.view", "organization.manage", "manage_employees", "manage_employees_view", "employee.manage"}
ORG_MANAGE_PERMISSIONS = {"organization.manage", "organization.structure.manage", "organization.position.manage", "manage_employees_actions", "employee.manage"}
ORG_GRADE_SALARY_PERMISSIONS = {"organization.salary_range.view", "organization.grade.manage", "employee.sensitive.view", "employee.manage"}

UNIT_TYPES = {"COMPANY", "BUSINESS_UNIT", "DIRECTORATE", "DIVISION", "DEPARTMENT", "SECTION", "TEAM", "BRANCH", "OTHER"}
STATUSES = {"ACTIVE", "INACTIVE", "ARCHIVED"}
CERTIFICATE_CATEGORIES = {"LANGUAGE", "SECURITY", "SAFETY", "TECHNICAL", "PROFESSIONAL", "OTHER"}
CERTIFICATE_VALIDITY_TYPES = {"LIFETIME", "PERIOD"}
ORGANIZATION_GLOBAL_ROLES = {"owner", "platform_owner"}


def _now_sql() -> str:
    return "CURRENT_TIMESTAMP"


def _raise_duplicate(exc: sqlite3.IntegrityError, entity: str) -> None:
    raise EmployeeValidationError(f"{entity} sudah ada untuk tenant yang sama.", details={"error": str(exc)}) from exc


class _BaseOrganizationService:
    def __init__(self, conn: sqlite3.Connection, *, audit_hook=None):
        self.conn = conn
        self.audit_hook = audit_hook or (lambda _: None)

    def _actor(self, actor: Any, required: set[str]) -> EmployeeActor:
        actor_user = EmployeeActor.from_obj(actor)
        if actor_user.role not in {"owner", "hr_superadmin"} and not actor_user.has_any(required):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk organization management.")
        return actor_user

    def _tenant_clause(self, actor_user: EmployeeActor, alias: str = "") -> tuple[str, list[object]]:
        if actor_user.role in ORGANIZATION_GLOBAL_ROLES and actor_user.tenant_id is None:
            return "", []
        if actor_user.tenant_id is None:
            raise EmployeeServiceForbidden("Tenant context wajib untuk organization management.")
        prefix = f"{alias}." if alias else ""
        return f" AND {prefix}tenant_id = ?", [actor_user.tenant_id]

    def _emit(self, actor_user: EmployeeActor, action: str, entity_type: str, entity_id: int | None, before: dict | None, after: dict | None) -> None:
        self.audit_hook(
            {
                "entity_type": entity_type,
                "entity_id": entity_id,
                "action": action,
                "actor_user_id": actor_user.user_id,
                "before": before,
                "after": after,
            }
        )

    def _normalize_status(self, value: object, *, default: str = "ACTIVE") -> str:
        status = str(value or default).strip().upper()
        if status not in STATUSES:
            raise EmployeeValidationError("Status organization tidak valid.", details={"status": status})
        return status

    def _normalize_tenant_id(self, actor_user: EmployeeActor, payload: dict) -> int | None:
        requested = payload.get("tenant_id")
        if actor_user.tenant_id is not None:
            if requested not in (None, "") and int(requested) != int(actor_user.tenant_id):
                raise EmployeeServiceForbidden("Organization tenant tidak sesuai tenant actor.")
            return int(actor_user.tenant_id)
        if actor_user.role not in ORGANIZATION_GLOBAL_ROLES:
            raise EmployeeServiceForbidden("Tenant context wajib untuk organization management.")
        if requested in (None, ""):
            raise EmployeeValidationError("Tenant wajib dipilih untuk organization management.", details={"field": "tenant_id"})
        return int(requested)

    def _assert_row_scope(self, actor_user: EmployeeActor, row: dict, *, entity: str, entity_id: int) -> None:
        if actor_user.role in ORGANIZATION_GLOBAL_ROLES and actor_user.tenant_id is None:
            return
        if actor_user.tenant_id is None or row.get("tenant_id") is None or int(row["tenant_id"]) != int(actor_user.tenant_id):
            raise EmployeeServiceNotFound(f"{entity} tidak ditemukan.", details={"id": entity_id})

    def _assert_reference_scope(self, table: str, reference_id: object, tenant_id: int, *, field: str) -> None:
        if reference_id in (None, ""):
            return
        row = self.conn.execute(
            f"SELECT tenant_id FROM {table} WHERE id = ? AND deleted_at IS NULL",
            (int(reference_id),),
        ).fetchone()
        if not row or row["tenant_id"] is None or int(row["tenant_id"]) != int(tenant_id):
            raise EmployeeValidationError(
                "Referensi organization tidak tersedia untuk tenant ini.",
                details={"field": field},
            )


class OrganizationUnitService(_BaseOrganizationService):
    def _row(self, unit_id: int, actor_user: EmployeeActor | None = None) -> dict:
        row = self.conn.execute("SELECT * FROM departments WHERE id = ? AND deleted_at IS NULL", (unit_id,)).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Organization unit tidak ditemukan.", details={"unit_id": unit_id})
        result = dict(row)
        if actor_user is not None:
            self._assert_row_scope(actor_user, result, entity="Organization unit", entity_id=unit_id)
        return result

    def _assert_parent_valid(self, actor_user: EmployeeActor, unit_id: int | None, parent_unit_id: int | None, tenant_id: int | None) -> None:
        if not parent_unit_id:
            return
        if unit_id and int(unit_id) == int(parent_unit_id):
            raise EmployeeValidationError("Organization unit tidak boleh menjadi parent dirinya sendiri.", details={"field": "parent_unit_id"})
        parent = self._row(parent_unit_id)
        if (
            tenant_id is not None
            and (parent.get("tenant_id") is None or int(parent["tenant_id"]) != int(tenant_id))
        ):
            raise EmployeeValidationError("Parent organization unit berbeda tenant.", details={"field": "parent_unit_id"})
        if str(parent.get("status") or "ACTIVE").upper() != "ACTIVE":
            raise EmployeeValidationError("Parent organization unit tidak aktif.", details={"field": "parent_unit_id"})
        seen = {int(unit_id)} if unit_id else set()
        current = parent
        while current.get("parent_department_id"):
            current_id = int(current["parent_department_id"])
            if current_id in seen:
                raise EmployeeValidationError("Circular organization hierarchy terdeteksi.", details={"field": "parent_unit_id"})
            seen.add(current_id)
            current = self._row(current_id)
            if tenant_id is not None and (
                current.get("tenant_id") is None or int(current["tenant_id"]) != int(tenant_id)
            ):
                raise EmployeeValidationError("Parent organization unit berbeda tenant.", details={"field": "parent_unit_id"})

    def list_units(self, actor: Any, filters: dict | None = None) -> list[dict]:
        actor_user = self._actor(actor, ORG_VIEW_PERMISSIONS)
        filters = filters or {}
        clauses = ["deleted_at IS NULL"]
        params: list[object] = []
        tenant_clause, tenant_params = self._tenant_clause(actor_user)
        if tenant_clause:
            clauses.append(tenant_clause[5:])
            params.extend(tenant_params)
        if filters.get("status"):
            clauses.append("status = ?")
            params.append(self._normalize_status(filters["status"]))
        if filters.get("unit_type"):
            clauses.append("unit_type = ?")
            params.append(str(filters["unit_type"]).strip().upper())
        rows = self.conn.execute(
            f"""
            SELECT * FROM departments
            WHERE {' AND '.join(clauses)}
            ORDER BY sort_order ASC, name ASC, id ASC
            """,
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def create_unit(self, actor: Any, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS)
        tenant_id = self._normalize_tenant_id(actor_user, payload)
        unit_code = str(payload.get("unit_code") or "").strip()
        unit_name = str(payload.get("unit_name") or payload.get("name") or "").strip()
        unit_type = str(payload.get("unit_type") or "DEPARTMENT").strip().upper()
        parent_unit_id = int(payload["parent_unit_id"]) if payload.get("parent_unit_id") else None
        status = self._normalize_status(payload.get("status"))
        if not unit_code or not unit_name:
            raise EmployeeValidationError("Kode dan nama organization unit wajib diisi.", details={"fields": ["unit_code", "unit_name"]})
        if unit_type not in UNIT_TYPES:
            raise EmployeeValidationError("Unit type tidak valid.", details={"unit_type": unit_type})
        self._assert_parent_valid(actor_user, None, parent_unit_id, tenant_id)
        try:
            cur = self.conn.execute(
                """
                INSERT INTO departments (
                    tenant_id, unit_code, name, unit_type, parent_department_id,
                    head_employee_id, description, effective_start_date,
                    effective_end_date, status, sort_order, legacy_source,
                    is_active, created_at, created_by_user_id, updated_at,
                    updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'organization_service', ?, CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (
                    tenant_id,
                    unit_code,
                    unit_name,
                    unit_type,
                    parent_unit_id,
                    payload.get("head_employee_id"),
                    payload.get("description"),
                    payload.get("effective_start_date"),
                    payload.get("effective_end_date"),
                    status,
                    int(payload.get("sort_order") or 0),
                    1 if status == "ACTIVE" else 0,
                    actor_user.user_id,
                    actor_user.user_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Organization unit")
        row = self._row(int(cur.lastrowid), actor_user)
        self._emit(actor_user, "organization_unit_create", "organization_unit", row["id"], None, row)
        return row

    def update_unit(self, actor: Any, unit_id: int, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS)
        before = self._row(unit_id, actor_user)
        tenant_id = int(before["tenant_id"]) if before.get("tenant_id") is not None else self._normalize_tenant_id(actor_user, payload)
        parent_unit_id = int(payload["parent_unit_id"]) if payload.get("parent_unit_id") not in (None, "") else before.get("parent_department_id")
        self._assert_parent_valid(actor_user, unit_id, parent_unit_id, tenant_id)
        status = self._normalize_status(payload.get("status", before.get("status")))
        try:
            self.conn.execute(
                """
                UPDATE departments
                SET tenant_id = ?,
                    unit_code = COALESCE(NULLIF(?, ''), unit_code),
                    name = COALESCE(NULLIF(?, ''), name),
                    unit_type = COALESCE(NULLIF(?, ''), unit_type),
                    parent_department_id = ?,
                    head_employee_id = ?,
                    description = ?,
                    effective_start_date = ?,
                    effective_end_date = ?,
                    status = ?,
                    is_active = ?,
                    sort_order = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (
                    tenant_id,
                    payload.get("unit_code"),
                    payload.get("unit_name") or payload.get("name"),
                    str(payload.get("unit_type") or before.get("unit_type") or "DEPARTMENT").upper(),
                    parent_unit_id,
                    payload.get("head_employee_id", before.get("head_employee_id")),
                    payload.get("description", before.get("description")),
                    payload.get("effective_start_date", before.get("effective_start_date")),
                    payload.get("effective_end_date", before.get("effective_end_date")),
                    status,
                    1 if status == "ACTIVE" else 0,
                    int(payload.get("sort_order", before.get("sort_order") or 0)),
                    actor_user.user_id,
                    unit_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Organization unit")
        after = self._row(unit_id, actor_user)
        self._emit(actor_user, "organization_unit_update", "organization_unit", unit_id, before, after)
        return after

    def set_status(self, actor: Any, unit_id: int, status: str) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS)
        row = self._row(unit_id, actor_user)
        if self._normalize_status(status) in {"INACTIVE", "ARCHIVED"}:
            child = self.conn.execute(
                "SELECT id FROM departments WHERE parent_department_id = ? AND tenant_id = ? AND deleted_at IS NULL LIMIT 1",
                (unit_id, row["tenant_id"]),
            ).fetchone()
            if child:
                raise EmployeeValidationError("Organization unit masih memiliki child aktif.", details={"child_unit_id": int(child["id"])})
        return self.update_unit(actor, unit_id, {"status": status})

    def tree(self, actor: Any) -> list[dict]:
        rows = self.list_units(actor)
        by_id = {int(row["id"]): {**row, "children": []} for row in rows}
        roots = []
        for row in by_id.values():
            parent_id = row.get("parent_department_id")
            if parent_id and int(parent_id) in by_id:
                by_id[int(parent_id)]["children"].append(row)
            else:
                roots.append(row)
        return roots


class JobLevelService(_BaseOrganizationService):
    def _row(self, level_id: int, actor_user: EmployeeActor | None = None) -> dict:
        row = self.conn.execute("SELECT * FROM job_levels WHERE id = ? AND deleted_at IS NULL", (level_id,)).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Job level tidak ditemukan.", details={"level_id": level_id})
        result = dict(row)
        if actor_user is not None:
            self._assert_row_scope(actor_user, result, entity="Job level", entity_id=level_id)
        return result

    def create_level(self, actor: Any, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS | {"organization.level.manage"})
        tenant_id = self._normalize_tenant_id(actor_user, payload)
        code = str(payload.get("level_code") or "").strip()
        name = str(payload.get("level_name") or payload.get("name") or "").strip()
        rank = int(payload.get("hierarchy_rank") or payload.get("level_number") or 0)
        status = self._normalize_status(payload.get("status"))
        if not code or not name or rank <= 0:
            raise EmployeeValidationError("Kode, nama, dan hierarchy rank job level wajib valid.")
        try:
            cur = self.conn.execute(
                """
                INSERT INTO job_levels (
                    tenant_id, level_code, name, hierarchy_rank, level_number,
                    description, status, is_active, sort_order, legacy_source,
                    created_at, created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'organization_service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (tenant_id, code, name, rank, rank, payload.get("description"), status, 1 if status == "ACTIVE" else 0, int(payload.get("sort_order") or rank), actor_user.user_id, actor_user.user_id),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Job level")
        row = self._row(int(cur.lastrowid), actor_user)
        self._emit(actor_user, "job_level_create", "job_level", row["id"], None, row)
        return row

    def update_level(self, actor: Any, level_id: int, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS | {"organization.level.manage"})
        before = self._row(level_id, actor_user)
        tenant_id = int(before["tenant_id"]) if before.get("tenant_id") is not None else self._normalize_tenant_id(actor_user, payload)
        status = self._normalize_status(payload.get("status", before.get("status")))
        rank = int(payload.get("hierarchy_rank") or payload.get("level_number") or before.get("hierarchy_rank") or before.get("level_number") or 0)
        if rank <= 0:
            raise EmployeeValidationError("Hierarchy rank job level wajib valid.")
        try:
            self.conn.execute(
                """
                UPDATE job_levels
                SET tenant_id = ?,
                    level_code = COALESCE(NULLIF(?, ''), level_code),
                    name = COALESCE(NULLIF(?, ''), name),
                    hierarchy_rank = ?,
                    level_number = ?,
                    description = ?,
                    status = ?,
                    is_active = ?,
                    sort_order = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (
                    tenant_id,
                    payload.get("level_code"),
                    payload.get("level_name") or payload.get("name"),
                    rank,
                    rank,
                    payload.get("description", before.get("description")),
                    status,
                    1 if status == "ACTIVE" else 0,
                    int(payload.get("sort_order", before.get("sort_order") or rank)),
                    actor_user.user_id,
                    level_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Job level")
        after = self._row(level_id, actor_user)
        self._emit(actor_user, "job_level_update", "job_level", level_id, before, after)
        return after

    def set_status(self, actor: Any, level_id: int, status: str) -> dict:
        return self.update_level(actor, level_id, {"status": status})

    def list_levels(self, actor: Any) -> list[dict]:
        actor_user = self._actor(actor, ORG_VIEW_PERMISSIONS)
        clause, params = self._tenant_clause(actor_user)
        rows = self.conn.execute(
            f"SELECT * FROM job_levels WHERE deleted_at IS NULL{clause} ORDER BY hierarchy_rank ASC, name ASC",
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]


class GradeService(_BaseOrganizationService):
    def _row(self, grade_id: int, actor_user: EmployeeActor | None = None) -> dict:
        row = self.conn.execute("SELECT * FROM grades WHERE id = ? AND deleted_at IS NULL", (grade_id,)).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Grade tidak ditemukan.", details={"grade_id": grade_id})
        result = dict(row)
        if actor_user is not None:
            self._assert_row_scope(actor_user, result, entity="Grade", entity_id=grade_id)
        return result

    def create_grade(self, actor: Any, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS | {"organization.grade.manage"})
        tenant_id = self._normalize_tenant_id(actor_user, payload)
        code = str(payload.get("grade_code") or "").strip()
        name = str(payload.get("grade_name") or "").strip()
        rank = int(payload.get("grade_rank") or 0)
        minimum = payload.get("minimum_salary")
        maximum = payload.get("maximum_salary")
        status = self._normalize_status(payload.get("status"))
        if minimum not in (None, "") and maximum not in (None, "") and float(minimum) > float(maximum):
            raise EmployeeValidationError("Minimum salary tidak boleh lebih besar dari maximum salary.", details={"field": "minimum_salary"})
        if not code or not name or rank <= 0:
            raise EmployeeValidationError("Kode, nama, dan rank grade wajib valid.")
        self._assert_reference_scope("job_levels", payload.get("job_level_id"), tenant_id, field="job_level_id")
        try:
            cur = self.conn.execute(
                """
                INSERT INTO grades (
                    tenant_id, grade_code, grade_name, grade_rank, job_level_id,
                    minimum_salary, maximum_salary, currency, description,
                    status, sort_order, created_at, created_by_user_id,
                    updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (
                    tenant_id,
                    code,
                    name,
                    rank,
                    payload.get("job_level_id"),
                    minimum,
                    maximum,
                    payload.get("currency") or "IDR",
                    payload.get("description"),
                    status,
                    int(payload.get("sort_order") or rank),
                    actor_user.user_id,
                    actor_user.user_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Grade")
        row = self._row(int(cur.lastrowid), actor_user)
        self._emit(actor_user, "grade_create", "grade", row["id"], None, row)
        return row

    def update_grade(self, actor: Any, grade_id: int, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS | {"organization.grade.manage"})
        before = self._row(grade_id, actor_user)
        tenant_id = int(before["tenant_id"]) if before.get("tenant_id") is not None else self._normalize_tenant_id(actor_user, payload)
        rank = int(payload.get("grade_rank") or before.get("grade_rank") or 0)
        status = self._normalize_status(payload.get("status", before.get("status")))
        minimum = payload.get("minimum_salary", before.get("minimum_salary"))
        maximum = payload.get("maximum_salary", before.get("maximum_salary"))
        if minimum not in (None, "") and maximum not in (None, "") and float(minimum) > float(maximum):
            raise EmployeeValidationError("Minimum salary tidak boleh lebih besar dari maximum salary.", details={"field": "minimum_salary"})
        if rank <= 0:
            raise EmployeeValidationError("Rank grade wajib valid.")
        job_level_id = payload.get("job_level_id", before.get("job_level_id"))
        self._assert_reference_scope("job_levels", job_level_id, tenant_id, field="job_level_id")
        try:
            self.conn.execute(
                """
                UPDATE grades
                SET tenant_id = ?,
                    grade_code = COALESCE(NULLIF(?, ''), grade_code),
                    grade_name = COALESCE(NULLIF(?, ''), grade_name),
                    grade_rank = ?,
                    job_level_id = ?,
                    minimum_salary = ?,
                    maximum_salary = ?,
                    currency = COALESCE(NULLIF(?, ''), currency),
                    description = ?,
                    status = ?,
                    sort_order = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (
                    tenant_id,
                    payload.get("grade_code"),
                    payload.get("grade_name"),
                    rank,
                    job_level_id,
                    minimum,
                    maximum,
                    payload.get("currency"),
                    payload.get("description", before.get("description")),
                    status,
                    int(payload.get("sort_order", before.get("sort_order") or rank)),
                    actor_user.user_id,
                    grade_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Grade")
        after = self._row(grade_id, actor_user)
        self._emit(actor_user, "grade_update", "grade", grade_id, before, after)
        return after

    def set_status(self, actor: Any, grade_id: int, status: str) -> dict:
        return self.update_grade(actor, grade_id, {"status": status})

    def list_grades(self, actor: Any, *, reveal_salary: bool = False) -> list[dict]:
        actor_user = self._actor(actor, ORG_VIEW_PERMISSIONS)
        clause, params = self._tenant_clause(actor_user)
        rows = [dict(row) for row in self.conn.execute(f"SELECT * FROM grades WHERE deleted_at IS NULL{clause} ORDER BY grade_rank ASC, grade_name ASC", tuple(params)).fetchall()]
        if reveal_salary and not actor_user.has_any(ORG_GRADE_SALARY_PERMISSIONS):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk melihat salary range grade.")
        if not reveal_salary:
            for row in rows:
                row["minimum_salary"] = None
                row["maximum_salary"] = None
        return rows


class CertificateTypeService(_BaseOrganizationService):
    """Tenant-scoped certificate catalogue used by Employee certifications."""

    def _row(self, certificate_type_id: int, actor_user: EmployeeActor | None = None) -> dict:
        row = self.conn.execute(
            "SELECT * FROM certificate_types WHERE id = ? AND deleted_at IS NULL",
            (certificate_type_id,),
        ).fetchone()
        if not row:
            raise EmployeeServiceNotFound(
                "Master sertifikat tidak ditemukan.",
                details={"certificate_type_id": certificate_type_id},
            )
        result = dict(row)
        if actor_user is not None:
            self._assert_row_scope(
                actor_user,
                result,
                entity="Master sertifikat",
                entity_id=certificate_type_id,
            )
        return result

    @staticmethod
    def _normalized_payload(payload: dict, before: dict | None = None) -> dict:
        before = before or {}
        code = str(payload.get("certificate_code", before.get("certificate_code")) or "").strip().upper()
        name = str(payload.get("certificate_name", before.get("certificate_name")) or "").strip()
        category = str(payload.get("category", before.get("category") or "OTHER") or "OTHER").strip().upper()
        validity_type = str(payload.get("validity_type", before.get("validity_type") or "LIFETIME") or "LIFETIME").strip().upper()
        execution_date = str(payload.get("execution_date", before.get("execution_date")) or "").strip() or None
        months_raw = payload.get("validity_months", before.get("validity_months"))
        try:
            validity_months = int(months_raw) if months_raw not in (None, "") else None
        except (TypeError, ValueError) as exc:
            raise EmployeeValidationError("Masa berlaku harus berupa jumlah bulan.", details={"field": "validity_months"}) from exc
        if not code or not name:
            raise EmployeeValidationError("Kode dan nama sertifikat wajib diisi.")
        if category not in CERTIFICATE_CATEGORIES:
            raise EmployeeValidationError("Kategori sertifikat tidak valid.", details={"field": "category"})
        if validity_type not in CERTIFICATE_VALIDITY_TYPES:
            raise EmployeeValidationError("Tipe masa berlaku tidak valid.", details={"field": "validity_type"})
        if execution_date:
            try:
                date.fromisoformat(execution_date)
            except ValueError as exc:
                raise EmployeeValidationError("Tanggal pelaksanaan tidak valid.", details={"field": "execution_date"}) from exc
        if validity_type == "PERIOD" and (validity_months is None or validity_months <= 0):
            raise EmployeeValidationError("Jumlah bulan wajib diisi untuk masa berlaku periodik.", details={"field": "validity_months"})
        if validity_type == "LIFETIME":
            validity_months = None
        return {
            "certificate_code": code,
            "certificate_name": name,
            "category": category,
            "issuing_organization": str(payload.get("issuing_organization", before.get("issuing_organization")) or "").strip() or None,
            "execution_date": execution_date,
            "validity_type": validity_type,
            "validity_months": validity_months,
            "notes": str(payload.get("notes", before.get("notes")) or "").strip() or None,
            "status": str(payload.get("status", before.get("status") or "ACTIVE") or "ACTIVE").strip().upper(),
            "sort_order": int(payload.get("sort_order", before.get("sort_order") or 0) or 0),
        }

    def list_certificate_types(self, actor: Any, *, active_only: bool = False) -> list[dict]:
        actor_user = self._actor(actor, ORG_VIEW_PERMISSIONS)
        clause, params = self._tenant_clause(actor_user)
        status_clause = " AND status = 'ACTIVE'" if active_only else ""
        rows = self.conn.execute(
            f"SELECT * FROM certificate_types WHERE deleted_at IS NULL{clause}{status_clause} ORDER BY sort_order, certificate_name",
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]

    def create_certificate_type(self, actor: Any, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS)
        tenant_id = self._normalize_tenant_id(actor_user, payload)
        values = self._normalized_payload(payload)
        values["status"] = self._normalize_status(values["status"])
        try:
            cursor = self.conn.execute(
                """
                INSERT INTO certificate_types (
                    tenant_id, certificate_code, certificate_name, category,
                    issuing_organization, execution_date, validity_type,
                    validity_months, notes, status, sort_order, created_at,
                    created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (tenant_id, values["certificate_code"], values["certificate_name"], values["category"],
                 values["issuing_organization"], values["execution_date"], values["validity_type"],
                 values["validity_months"], values["notes"], values["status"], values["sort_order"],
                 actor_user.user_id, actor_user.user_id),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Master sertifikat")
        row = self._row(int(cursor.lastrowid), actor_user)
        self._emit(actor_user, "certificate_type_create", "certificate_type", row["id"], None, row)
        return row

    def update_certificate_type(self, actor: Any, certificate_type_id: int, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS)
        before = self._row(certificate_type_id, actor_user)
        values = self._normalized_payload(payload, before)
        values["status"] = self._normalize_status(values["status"])
        try:
            self.conn.execute(
                """
                UPDATE certificate_types SET
                    certificate_code=?, certificate_name=?, category=?, issuing_organization=?,
                    execution_date=?, validity_type=?, validity_months=?, notes=?, status=?,
                    sort_order=?, updated_at=CURRENT_TIMESTAMP, updated_by_user_id=?
                WHERE id=?
                """,
                (values["certificate_code"], values["certificate_name"], values["category"],
                 values["issuing_organization"], values["execution_date"], values["validity_type"],
                 values["validity_months"], values["notes"], values["status"], values["sort_order"],
                 actor_user.user_id, certificate_type_id),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Master sertifikat")
        after = self._row(certificate_type_id, actor_user)
        self._emit(actor_user, "certificate_type_update", "certificate_type", certificate_type_id, before, after)
        return after

    def set_status(self, actor: Any, certificate_type_id: int, status: str) -> dict:
        return self.update_certificate_type(actor, certificate_type_id, {"status": status})


class PositionService(_BaseOrganizationService):
    def _row(self, position_id: int, actor_user: EmployeeActor | None = None) -> dict:
        row = self.conn.execute("SELECT * FROM positions WHERE id = ? AND deleted_at IS NULL", (position_id,)).fetchone()
        if not row:
            raise EmployeeServiceNotFound("Position tidak ditemukan.", details={"position_id": position_id})
        result = dict(row)
        if actor_user is not None:
            self._assert_row_scope(actor_user, result, entity="Position", entity_id=position_id)
        return result

    def create_position(self, actor: Any, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS | {"organization.position.manage"})
        tenant_id = self._normalize_tenant_id(actor_user, payload)
        unit_id = int(payload.get("organization_unit_id") or payload.get("department_id") or 0)
        unit = OrganizationUnitService(self.conn, audit_hook=self.audit_hook)._row(unit_id, actor_user)
        if int(unit["tenant_id"]) != int(tenant_id):
            raise EmployeeValidationError("Position dan organization unit berbeda tenant.", details={"field": "organization_unit_id"})
        if str(unit.get("status") or "ACTIVE").upper() != "ACTIVE":
            raise EmployeeValidationError("Organization unit tidak aktif.", details={"field": "organization_unit_id"})
        code = str(payload.get("position_code") or "").strip()
        name = str(payload.get("position_name") or payload.get("name") or "").strip()
        if not code or not name:
            raise EmployeeValidationError("Kode dan nama position wajib diisi.")
        reports_to = int(payload["reports_to_position_id"]) if payload.get("reports_to_position_id") else None
        parent_position_id = int(payload["parent_position_id"]) if payload.get("parent_position_id") else None
        status = self._normalize_status(payload.get("status"))
        self._assert_reference_scope("job_levels", payload.get("job_level_id"), tenant_id, field="job_level_id")
        self._assert_reference_scope("grades", payload.get("grade_id"), tenant_id, field="grade_id")
        self._assert_reporting_valid(actor_user, tenant_id, None, reports_to)
        self._assert_reference_scope("positions", parent_position_id, tenant_id, field="parent_position_id")
        try:
            cur = self.conn.execute(
                """
                INSERT INTO positions (
                    tenant_id, position_code, name, organization_unit_id,
                    department_id, job_level_id, grade_id, reports_to_position_id,
                    parent_position_id, position_type, headcount_limit,
                    description, effective_start_date, effective_end_date,
                    status, is_active, sort_order, legacy_source, created_at,
                    created_by_user_id, updated_at, updated_by_user_id
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'organization_service', CURRENT_TIMESTAMP, ?, CURRENT_TIMESTAMP, ?)
                """,
                (
                    tenant_id,
                    code,
                    name,
                    unit_id,
                    unit_id,
                    payload.get("job_level_id"),
                    payload.get("grade_id"),
                    reports_to,
                    parent_position_id,
                    payload.get("position_type") or "STANDARD",
                    payload.get("headcount_limit"),
                    payload.get("description"),
                    payload.get("effective_start_date"),
                    payload.get("effective_end_date"),
                    status,
                    1 if status == "ACTIVE" else 0,
                    int(payload.get("sort_order") or 0),
                    actor_user.user_id,
                    actor_user.user_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Position")
        row = self._row(int(cur.lastrowid), actor_user)
        self._emit(actor_user, "position_create", "position", row["id"], None, row)
        return row

    def update_position(self, actor: Any, position_id: int, payload: dict) -> dict:
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS | {"organization.position.manage"})
        before = self._row(position_id, actor_user)
        tenant_id = int(before["tenant_id"]) if before.get("tenant_id") is not None else self._normalize_tenant_id(actor_user, payload)
        unit_id = int(payload.get("organization_unit_id") or payload.get("department_id") or before.get("organization_unit_id") or before.get("department_id") or 0)
        unit = OrganizationUnitService(self.conn, audit_hook=self.audit_hook)._row(unit_id, actor_user)
        if int(unit["tenant_id"]) != int(tenant_id):
            raise EmployeeValidationError("Position dan organization unit berbeda tenant.", details={"field": "organization_unit_id"})
        reports_to = int(payload["reports_to_position_id"]) if payload.get("reports_to_position_id") not in (None, "") else before.get("reports_to_position_id")
        reports_to = int(reports_to) if reports_to not in (None, "") else None
        parent_position_id = payload.get("parent_position_id", before.get("parent_position_id"))
        parent_position_id = int(parent_position_id) if parent_position_id not in (None, "") else None
        job_level_id = payload.get("job_level_id", before.get("job_level_id"))
        grade_id = payload.get("grade_id", before.get("grade_id"))
        status = self._normalize_status(payload.get("status", before.get("status")))
        self._assert_reference_scope("job_levels", job_level_id, tenant_id, field="job_level_id")
        self._assert_reference_scope("grades", grade_id, tenant_id, field="grade_id")
        self._assert_reporting_valid(actor_user, tenant_id, position_id, reports_to)
        self._assert_reference_scope("positions", parent_position_id, tenant_id, field="parent_position_id")
        try:
            self.conn.execute(
                """
                UPDATE positions
                SET tenant_id = ?,
                    position_code = COALESCE(NULLIF(?, ''), position_code),
                    name = COALESCE(NULLIF(?, ''), name),
                    organization_unit_id = ?,
                    department_id = ?,
                    job_level_id = ?,
                    grade_id = ?,
                    reports_to_position_id = ?,
                    parent_position_id = ?,
                    position_type = COALESCE(NULLIF(?, ''), position_type),
                    headcount_limit = ?,
                    description = ?,
                    effective_start_date = ?,
                    effective_end_date = ?,
                    status = ?,
                    is_active = ?,
                    sort_order = ?,
                    updated_at = CURRENT_TIMESTAMP,
                    updated_by_user_id = ?
                WHERE id = ?
                """,
                (
                    tenant_id,
                    payload.get("position_code"),
                    payload.get("position_name") or payload.get("name"),
                    unit_id,
                    unit_id,
                    job_level_id,
                    grade_id,
                    reports_to,
                    parent_position_id,
                    payload.get("position_type"),
                    payload.get("headcount_limit", before.get("headcount_limit")),
                    payload.get("description", before.get("description")),
                    payload.get("effective_start_date", before.get("effective_start_date")),
                    payload.get("effective_end_date", before.get("effective_end_date")),
                    status,
                    1 if status == "ACTIVE" else 0,
                    int(payload.get("sort_order", before.get("sort_order") or 0)),
                    actor_user.user_id,
                    position_id,
                ),
            )
        except sqlite3.IntegrityError as exc:
            _raise_duplicate(exc, "Position")
        after = self._row(position_id, actor_user)
        self._emit(actor_user, "position_update", "position", position_id, before, after)
        return after

    def set_status(self, actor: Any, position_id: int, status: str) -> dict:
        return self.update_position(actor, position_id, {"status": status})

    def delete_position(self, actor: Any, position_id: int) -> dict:
        """Soft-delete an unused position without breaking employee or chart history."""
        actor_user = self._actor(actor, ORG_MANAGE_PERMISSIONS | {"organization.position.manage"})
        before = self._row(position_id, actor_user)

        employee_reference = self.conn.execute(
            """
            SELECT employee_id
            FROM employee_employments
            WHERE position_id = ? AND deleted_at IS NULL
            LIMIT 1
            """,
            (position_id,),
        ).fetchone()
        if employee_reference:
            raise EmployeeValidationError(
                "Position tidak dapat dihapus karena masih terhubung ke employee.",
                details={"employee_id": int(employee_reference["employee_id"]), "field": "position_id"},
            )

        child_reference = self.conn.execute(
            """
            SELECT id
            FROM positions
            WHERE deleted_at IS NULL
              AND (reports_to_position_id = ? OR parent_position_id = ?)
            LIMIT 1
            """,
            (position_id, position_id),
        ).fetchone()
        if child_reference:
            raise EmployeeValidationError(
                "Position tidak dapat dihapus karena masih menjadi atasan position lain.",
                details={"child_position_id": int(child_reference["id"]), "field": "reports_to_position_id"},
            )

        self.conn.execute(
            """
            UPDATE positions
            SET deleted_at = CURRENT_TIMESTAMP,
                status = 'ARCHIVED',
                is_active = 0,
                updated_at = CURRENT_TIMESTAMP,
                updated_by_user_id = ?
            WHERE id = ? AND deleted_at IS NULL
            """,
            (actor_user.user_id, position_id),
        )
        self._emit(actor_user, "position_delete", "position", position_id, before, None)
        return {"id": position_id, "deleted": True}

    def _assert_reporting_valid(self, actor_user: EmployeeActor, tenant_id: int, position_id: int | None, reports_to_position_id: int | None) -> None:
        if not reports_to_position_id:
            return
        if position_id and int(position_id) == int(reports_to_position_id):
            raise EmployeeValidationError("Position tidak boleh reports-to dirinya sendiri.", details={"field": "reports_to_position_id"})
        seen = {int(position_id)} if position_id else set()
        current = self.conn.execute(
            "SELECT id, tenant_id, reports_to_position_id FROM positions WHERE id = ? AND deleted_at IS NULL",
            (reports_to_position_id,),
        ).fetchone()
        if not current:
            raise EmployeeValidationError("Reports-to position tidak ditemukan.", details={"field": "reports_to_position_id"})
        self._assert_row_scope(actor_user, dict(current), entity="Reports-to position", entity_id=int(reports_to_position_id))
        if int(current["tenant_id"]) != int(tenant_id):
            raise EmployeeValidationError("Reports-to position berbeda tenant.", details={"field": "reports_to_position_id"})
        while current and current["reports_to_position_id"]:
            next_id = int(current["reports_to_position_id"])
            if next_id in seen:
                raise EmployeeValidationError("Circular reporting position terdeteksi.", details={"field": "reports_to_position_id"})
            seen.add(next_id)
            current = self.conn.execute(
                "SELECT id, tenant_id, reports_to_position_id FROM positions WHERE id = ? AND deleted_at IS NULL",
                (next_id,),
            ).fetchone()
            if current:
                self._assert_row_scope(actor_user, dict(current), entity="Reports-to position", entity_id=next_id)

    def list_positions(self, actor: Any, filters: dict | None = None) -> list[dict]:
        actor_user = self._actor(actor, ORG_VIEW_PERMISSIONS)
        filters = filters or {}
        clauses = ["p.deleted_at IS NULL"]
        params: list[object] = []
        tenant_clause, tenant_params = self._tenant_clause(actor_user, "p")
        if tenant_clause:
            clauses.append(tenant_clause[5:])
            params.extend(tenant_params)
        if filters.get("organization_unit_id"):
            clauses.append("p.organization_unit_id = ?")
            params.append(int(filters["organization_unit_id"]))
        rows = self.conn.execute(
            f"""
            SELECT p.*, d.name AS organization_unit_name, jl.name AS job_level_name, g.grade_name
            FROM positions p
            LEFT JOIN departments d ON d.id = p.organization_unit_id
            LEFT JOIN job_levels jl ON jl.id = p.job_level_id
            LEFT JOIN grades g ON g.id = p.grade_id
            WHERE {' AND '.join(clauses)}
            ORDER BY p.sort_order ASC, p.name ASC, p.id ASC
            """,
            tuple(params),
        ).fetchall()
        return [dict(row) for row in rows]


class OrganizationChartService(_BaseOrganizationService):
    def _assignment_context_by_employee(self, actor_user: EmployeeActor) -> dict[int, dict]:
        if not self.conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='assignments'").fetchone():
            return {}
        assignment_columns = {
            str(row[1])
            for row in self.conn.execute("PRAGMA table_info(assignments)").fetchall()
        }
        if "employee_id" not in assignment_columns:
            return {}
        tenant_filter = ""
        params: list[object] = []
        if actor_user.tenant_id is not None and "tenant_id" in assignment_columns:
            tenant_filter = " AND COALESCE(a.tenant_id, ?) = ?"
            params.extend([actor_user.tenant_id, actor_user.tenant_id])
        rows = self.conn.execute(
            f"""
            SELECT
                a.id AS assignment_id,
                a.employee_id,
                a.employee_user_id,
                a.site_id,
                a.client_id,
                a.branch_id,
                a.job_title,
                a.start_date,
                a.end_date,
                a.status,
                a.updated_at,
                s.name AS site_name,
                c.name AS client_name,
                NULL AS shift_name
            FROM assignments a
            LEFT JOIN sites s ON s.id = a.site_id
            LEFT JOIN clients c ON c.id = a.client_id
            WHERE upper(COALESCE(a.status, 'ACTIVE')) = 'ACTIVE'
              AND a.site_id IS NOT NULL
              {tenant_filter}
            ORDER BY date(COALESCE(a.start_date, '1900-01-01')) DESC, a.id DESC
            """,
            tuple(params),
        ).fetchall()
        contexts: dict[int, dict] = {}
        for row in rows:
            employee_id = row["employee_id"]
            if not employee_id:
                continue
            employee_id_int = int(employee_id)
            if employee_id_int in contexts:
                continue
            contexts[employee_id_int] = {
                "assignment_id": int(row["assignment_id"]),
                "site_id": row["site_id"],
                "site_name": row["site_name"],
                "client_id": row["client_id"],
                "client_name": row["client_name"],
                "branch_id": row["branch_id"],
                "shift_id": None,
                "shift_name": None,
                "job_title": row["job_title"],
                "start_date": row["start_date"],
                "end_date": row["end_date"],
                "status": row["status"],
                "updated_at": row["updated_at"],
                "source": "assignment_operational_context",
            }
        return contexts

    def chart(self, actor: Any) -> list[dict]:
        actor_user = self._actor(actor, ORG_VIEW_PERMISSIONS)
        units = OrganizationUnitService(self.conn, audit_hook=self.audit_hook).tree(actor)
        positions = [
            position
            for position in PositionService(self.conn, audit_hook=self.audit_hook).list_positions(actor)
            if str(position.get("status") or "ACTIVE").upper() == "ACTIVE"
            and int(position.get("is_active") if position.get("is_active") is not None else 1) == 1
        ]
        positions_by_id = {int(position["id"]): position for position in positions}
        assignment_contexts = self._assignment_context_by_employee(actor_user)
        tenant_clause, tenant_params = self._tenant_clause(actor_user, "e")
        employee_rows = self.conn.execute(
            f"""
            SELECT
                ee.employee_id,
                e.employee_number,
                e.name AS employee_name,
                ee.position_id,
                ee.organization_unit_id,
                ee.department_id,
                ee.employment_status,
                ee.employee_number AS employment_number
            FROM employee_employments ee
            JOIN employees e ON e.id = ee.employee_id AND e.deleted_at IS NULL
            WHERE e.is_active = 1 AND ee.deleted_at IS NULL{tenant_clause}
            """,
            tuple(tenant_params),
        ).fetchall()
        holders_by_position: dict[int, list[dict]] = {}
        for row in employee_rows:
            if row["position_id"]:
                holder = dict(row)
                context = assignment_contexts.get(int(row["employee_id"]))
                if context:
                    holder["operational_assignment"] = context
                holders_by_position.setdefault(int(row["position_id"]), []).append(holder)
        positions_by_unit: dict[int, list[dict]] = {}
        for position in positions:
            position_id = int(position["id"])
            position["holders"] = holders_by_position.get(position_id, [])
            position["is_vacant"] = not position["holders"]
            reports_to_id = position.get("reports_to_position_id")
            reports_to = positions_by_id.get(int(reports_to_id)) if reports_to_id else None
            position["reports_to_label"] = (
                f"{reports_to.get('position_code') or '-'} - {reports_to.get('name') or '-'}"
                if reports_to
                else None
            )
            unit_id = position.get("organization_unit_id") or position.get("department_id")
            if unit_id:
                positions_by_unit.setdefault(int(unit_id), []).append(position)

        def attach(unit: dict) -> dict:
            unit["positions"] = positions_by_unit.get(int(unit["id"]), [])
            unit["children"] = [attach(child) for child in unit.get("children", [])]
            direct_positions = unit["positions"]
            child_summary = {
                "unit_count": sum(child.get("summary", {}).get("unit_count", 1) for child in unit["children"]),
                "position_count": sum(child.get("summary", {}).get("position_count", 0) for child in unit["children"]),
                "filled_position_count": sum(child.get("summary", {}).get("filled_position_count", 0) for child in unit["children"]),
                "vacant_position_count": sum(child.get("summary", {}).get("vacant_position_count", 0) for child in unit["children"]),
                "holder_count": sum(child.get("summary", {}).get("holder_count", 0) for child in unit["children"]),
            }
            filled_direct = sum(1 for position in direct_positions if not position["is_vacant"])
            holder_direct = sum(len(position.get("holders") or []) for position in direct_positions)
            direct_count = len(direct_positions)
            unit["summary"] = {
                "unit_count": 1 + child_summary["unit_count"],
                "direct_unit_count": len(unit["children"]),
                "position_count": direct_count + child_summary["position_count"],
                "direct_position_count": direct_count,
                "filled_position_count": filled_direct + child_summary["filled_position_count"],
                "direct_filled_position_count": filled_direct,
                "vacant_position_count": (direct_count - filled_direct) + child_summary["vacant_position_count"],
                "direct_vacant_position_count": direct_count - filled_direct,
                "holder_count": holder_direct + child_summary["holder_count"],
                "direct_holder_count": holder_direct,
            }
            return unit

        return [attach(unit) for unit in units]
