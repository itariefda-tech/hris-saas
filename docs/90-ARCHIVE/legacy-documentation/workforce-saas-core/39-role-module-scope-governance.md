---
title: "Role Module Scope Governance"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Role Module Scope Governance

Status: Phase 14 final additive foundation.

## Governance Model

Access is evaluated in this order:

1. Authentication.
2. Role validity.
3. Tenant context.
4. Subscription status.
5. Package/add-on module availability.
6. Permission key.
7. Scope boundary.
8. Audit requirement for sensitive action.

Role grants a permission candidate. Module grants feature availability. Scope grants data boundary. A true permission never expands scope.

## Package and Add-On Relationship

| Source | Grants |
| --- | --- |
| Basic package | Attendance, employee management, reporting foundation, audit logging foundation. |
| HRIS Pro | Basic plus leave, payroll, operational monitoring. |
| Pro Plus Bundle | Extension above HRIS Pro for multi-branch, branch policy, branch reporting, operational monitoring, advanced RBAC lite. |
| HRIS Enterprise | HRIS Pro + Pro Plus Bundle plus client organization, subscription management, security center, audit center, communication, scheduling foundation. |
| Add-on API Access | API key module and API scopes. |
| Add-on Advanced Reporting | Advanced reporting module and export routes when `export_reports` exists. |
| Add-on AI | AI analysis module when `view_ai_analysis` exists. |
| Add-on Guard Tour | Guard Tour module when `manage_guard_tour` or view patrol permission exists. |

## Inheritance

| Type | Rule |
| --- | --- |
| Permission inheritance | Base role permission can be narrowed by tenant role policy overlay. |
| Scope inheritance | Tenant can contain client, branch, project, and site. Narrow scope inherits only downward. |
| Package inheritance | Higher packages include lower package modules only where defined in package matrix. |
| Add-on inheritance | Add-on activates module only for the tenant subscription where it is enabled. |

## Escalation Restrictions

- Branch Admin cannot become tenant-wide because `manage_branch` is true.
- Client Admin cannot manage another client because `manage_employees` is true.
- Site Supervisor cannot approve outside assigned site.
- Support Operator cannot bypass tenant isolation through impersonation.
- Tenant Admin cannot access Platform Owner routes.
- Platform Owner should not perform tenant business approvals unless explicitly entering audited support flow.

## Boundary Rules

| Boundary | Required validation |
| --- | --- |
| Branch | `tenant_id` and branch/site relationship. |
| Project | `tenant_id`, client/project/assignment relationship. |
| Site | `tenant_id`, `client_id`, and `site_id`. |
| Tenant | User tenant equals resource tenant. |
| API key | API key tenant equals requested tenant and scope includes endpoint capability. |

## Example: Single Branch Company

Tenant Admin has tenant-wide access. Branch and project can fallback to tenant/site because there is only one operational branch. Site Supervisor remains site-limited. Employee remains self-limited.

## Example: Multi Branch Company

Tenant Owner can view all branches. Branch Admin receives branch scope and cannot view branch payroll or employee data outside assigned branch. HR Admin may manage employee lifecycle across branches only when tenant policy and scope allow it.

## Example: Outsourcing Company

Client Admin is scoped to one client organization. Project/Site Supervisor is scoped to assigned project/site. Tenant Admin can see cross-client operational status, but client data exports still require module, permission, scope, and audit.

## Tenant Isolation Governance

Tenant isolation is mandatory for session routes and API key routes. API key, support access, export, AI detail, payroll, and employee mutation routes must reject tenant mismatch before returning data.
