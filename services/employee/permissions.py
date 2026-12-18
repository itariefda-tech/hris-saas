from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .errors import EmployeeServiceForbidden


EMPLOYEE_VIEW_PERMISSIONS = {"manage_employees", "manage_employees_view", "employee.view", "employee.manage"}
EMPLOYEE_MANAGE_PERMISSIONS = {"manage_employees", "manage_employees_actions", "employee.manage"}
EMPLOYEE_RESTRICTED_PERMISSIONS = {"employee.sensitive.view", "employee.manage", "manage_employees_actions"}
EMPLOYEE_GLOBAL_ROLES = {"owner", "hr_superadmin", "admin_asistent", "manager_operational", "auditor"}


@dataclass(frozen=True)
class EmployeeActor:
    user_id: int | None
    role: str
    tenant_id: int | None = None
    permissions: frozenset[str] = frozenset()

    @classmethod
    def from_obj(cls, actor: Any) -> "EmployeeActor":
        if isinstance(actor, cls):
            return actor
        if actor is None:
            return cls(user_id=None, role="", tenant_id=None, permissions=frozenset())
        getter = actor.get if isinstance(actor, dict) else lambda key, default=None: getattr(actor, key, default)
        raw_permissions = getter("permissions", None) or getter("permission_keys", None) or []
        if isinstance(raw_permissions, dict):
            permissions = frozenset(str(key) for key, enabled in raw_permissions.items() if enabled)
        else:
            permissions = frozenset(str(item) for item in raw_permissions)
        user_id = getter("id", None) or getter("user_id", None)
        tenant_id = getter("tenant_id", None)
        return cls(
            user_id=int(user_id) if user_id is not None and str(user_id).isdigit() else None,
            role=str(getter("role", "") or ""),
            tenant_id=int(tenant_id) if tenant_id is not None and str(tenant_id).isdigit() else None,
            permissions=permissions,
        )

    def has_any(self, required: set[str]) -> bool:
        if self.role in {"owner", "hr_superadmin"}:
            return True
        return bool(self.permissions & required)


class EmployeePermissionChecker:
    def assert_can_view(self, actor: Any, *, employee_tenant_id: int | None = None) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if not normalized.has_any(EMPLOYEE_VIEW_PERMISSIONS):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk melihat employee.")
        self._assert_tenant_scope(normalized, employee_tenant_id)
        return normalized

    def assert_can_manage(self, actor: Any, *, employee_tenant_id: int | None = None) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if not normalized.has_any(EMPLOYEE_MANAGE_PERMISSIONS):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk mengubah employee.")
        self._assert_tenant_scope(normalized, employee_tenant_id)
        return normalized

    def assert_can_upload_own_document(self, actor: Any, *, employee_tenant_id: int | None = None) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if "employee.document.upload.self" not in normalized.permissions:
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk mengunggah dokumen milik sendiri.")
        self._assert_tenant_scope(normalized, employee_tenant_id)
        return normalized

    def assert_can_view_restricted(self, actor: Any, *, employee_tenant_id: int | None = None) -> EmployeeActor:
        normalized = EmployeeActor.from_obj(actor)
        if not normalized.has_any(EMPLOYEE_RESTRICTED_PERMISSIONS):
            raise EmployeeServiceForbidden("Role tidak memiliki permission untuk melihat data sensitif employee.")
        self._assert_tenant_scope(normalized, employee_tenant_id)
        return normalized

    def _assert_tenant_scope(self, actor: EmployeeActor, employee_tenant_id: int | None) -> None:
        if actor.role in EMPLOYEE_GLOBAL_ROLES:
            return
        if employee_tenant_id is None or actor.tenant_id is None:
            return
        if int(actor.tenant_id) != int(employee_tenant_id):
            raise EmployeeServiceForbidden("Employee berada di tenant berbeda.")
