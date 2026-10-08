"""Validated URL-carried context for the Project Workspace."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Iterable, Mapping


PROJECT_WORKSPACE_PERMISSION_KEYS = (
    "manage_assignments",
    "pkwt_view",
    "manage_employees_view",
    "manage_policies",
    "manage_schedule",
    "view_attendance",
    "view_payroll",
    "view_reports",
)


class ProjectWorkspaceContextError(LookupError):
    """Fail-closed context resolution error safe for HTTP translation."""

    def __init__(self, code: str, status_code: int) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code


@dataclass(frozen=True)
class ProjectWorkspaceContext:
    tenant_id: int
    site_id: int
    site_name: str
    client_id: int | None
    client_name: str
    role: str
    permissions: Mapping[str, bool]
    allowed_modules: tuple[str, ...]
    allowed_features: tuple[str, ...]
    access_source: str
    site: Mapping[str, Any]


class ProjectWorkspaceContextResolver:
    """Resolve one canonical Site into an authorized workspace context.

    Callbacks deliberately bridge the existing application authorization helpers. The
    resolver does not own users, tenants, Sites, permissions, or resource mappings.
    """

    def __init__(
        self,
        *,
        resolve_tenant_id: Callable[[Any], int | None],
        get_site: Callable[[int], Mapping[str, Any] | None],
        site_tenant_id: Callable[[int], int | None],
        site_allowed: Callable[[Any, int], bool],
        effective_permissions: Callable[[Any], Mapping[str, bool]],
        client_scope_id: Callable[[Any], int | None],
        supervisor_site_ids: Callable[[int], Iterable[int]],
    ) -> None:
        self._resolve_tenant_id = resolve_tenant_id
        self._get_site = get_site
        self._site_tenant_id = site_tenant_id
        self._site_allowed = site_allowed
        self._effective_permissions = effective_permissions
        self._client_scope_id = client_scope_id
        self._supervisor_site_ids = supervisor_site_ids

    def resolve(self, user: Any, site_id: int) -> ProjectWorkspaceContext:
        if user is None:
            raise ProjectWorkspaceContextError("project_authentication_required", 401)
        tenant_id = self._resolve_tenant_id(user)
        if not tenant_id:
            raise ProjectWorkspaceContextError("project_tenant_scope_denied", 403)
        site = self._get_site(int(site_id))
        if not site:
            raise ProjectWorkspaceContextError("project_not_found", 404)
        resolved_site_tenant = self._site_tenant_id(int(site_id))
        if not resolved_site_tenant or int(resolved_site_tenant) != int(tenant_id):
            # Cross-tenant resources remain opaque.
            raise ProjectWorkspaceContextError("project_not_found", 404)
        if not self._site_allowed(user, int(site_id)):
            raise ProjectWorkspaceContextError("project_scope_denied", 403)

        role = str(getattr(user, "role", "") or "")
        client_id = int(site.get("client_id") or 0) or None
        client_scope = self._client_scope_id(user)
        if client_scope and client_id != int(client_scope):
            raise ProjectWorkspaceContextError("project_client_scope_denied", 403)
        access_source = "tenant"
        if client_scope:
            access_source = "client"
        if role == "supervisor":
            user_id = int(getattr(user, "id", 0) or 0)
            allowed_ids = {int(value) for value in self._supervisor_site_ids(user_id)}
            if int(site_id) not in allowed_ids:
                raise ProjectWorkspaceContextError("project_supervisor_scope_denied", 403)
            access_source = "supervisor_site"

        permissions = dict(self._effective_permissions(user))
        if not any(permissions.get(key) for key in PROJECT_WORKSPACE_PERMISSION_KEYS):
            raise ProjectWorkspaceContextError("project_permission_denied", 403)
        modules = tuple(
            name
            for name, keys in (
                ("workforce", ("manage_employees_view", "manage_assignments", "pkwt_view")),
                ("scheduling", ("manage_policies", "manage_schedule", "manage_assignments")),
                ("attendance", ("view_attendance",)),
                ("work_time", ("view_attendance",)),
                ("payroll", ("view_payroll",)),
                ("reports", ("view_reports",)),
                ("patrol", ("view_attendance", "manage_schedule", "manage_assignments", "manage_policies", "view_reports")),
            )
            if any(permissions.get(key) for key in keys)
        )
        features = tuple(key for key in PROJECT_WORKSPACE_PERMISSION_KEYS if permissions.get(key))
        return ProjectWorkspaceContext(
            tenant_id=int(tenant_id),
            site_id=int(site_id),
            site_name=str(site.get("name") or "Project"),
            client_id=client_id,
            client_name=str(site.get("client_name") or ""),
            role=role,
            permissions=permissions,
            allowed_modules=modules,
            allowed_features=features,
            access_source=access_source,
            site=dict(site),
        )
