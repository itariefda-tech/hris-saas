---
title: "Organization Type and Package Recommendation"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/organization.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Organization Type and Package Recommendation

Status: Package/tier refactor Phase 7 aligned.

Update 2026-06-03: vertical/use-case layer for Patrol Ops and Guard Tour is mapped to backend recommendation baseline. `needs_guard_tour` acts as the current security use-case signal until a dedicated `industry_vertical` field is introduced.

## Mapping

| Organization type | Recommended package | Recommended bundle | Experience profile | Restriction |
| --- | --- | --- | --- | --- |
| Single Branch Company | HRIS Pro | None | `single_company_pro` | Cannot downgrade below HRIS Pro in onboarding. |
| Multi Branch Company | `HRIS_PRO_PLUS` compatibility key | Pro Plus Bundle | `multi_branch_pro_bundle` | Product language is HRIS Pro + Pro Plus Bundle. |
| Outsourcing / Workforce Company | HRIS Enterprise | None | `enterprise_workforce_ops` | Mandatory Enterprise. |

## Vertical / Use-Case Layer

Organization type tidak boleh dipakai untuk menyimpulkan semua kebutuhan vertical. Khususnya, `outsourcing_workforce` tidak otomatis berarti security.

Layer tambahan yang dirancang:

| Organization type | Industry vertical / use-case | Package implication | Add-on implication |
| --- | --- | --- | --- |
| `single_branch` | `general` | HRIS Pro | Patrol Ops/Guard Tour not default. |
| `multi_branch` | `general` | HRIS Pro + Pro Plus Bundle | Patrol Ops/Guard Tour not default. |
| `outsourcing_workforce` | `general` / `manpower` | HRIS Enterprise | Patrol Ops/Guard Tour eligible only if custom activated. |
| `outsourcing_workforce` | `security` | HRIS Enterprise | Patrol Ops and Guard Tour recommended add-ons. |
| any eligible tenant | future custom vertical | Depends on package | Future custom add-on policy. |

## Single Branch Company

Business logic: a single branch company primarily needs employee management, attendance, payroll, and reporting.

Module implication: HRIS Pro enables the core operational modules without forcing advanced branch/client/project hierarchy.

Experience implication: dashboard uses `single_company_pro`, so Client, Sites, Assignments, Guard Tour, Billing, Contract, and AI enterprise surfaces are not shown as primary workflows.

Hierarchy implication: Tenant -> Admin -> Employee. Site can exist as default site.

Permission implication: Tenant Admin and HR Admin can operate tenant-level HR workflows without cross-client segregation.

## Multi Branch Company

Business logic: multiple branches require branch-aware administration, policy boundaries, and more granular role management.

Product implication: product language is HRIS Pro + Pro Plus Bundle. The existing `HRIS_PRO_PLUS` package key remains as compatibility storage.

Module implication: Pro Plus Bundle enables multi-branch, branch policy, branch reporting, operational monitoring, and advanced RBAC lite.

Experience implication: dashboard uses `multi_branch_pro_bundle`, so Work Locations are visible but Client Organization and Assignment outsourcing workflow remain hidden.

Hierarchy implication: Tenant -> Branch -> Branch Admin -> Employee.

Permission implication: Branch Admin can manage branch-scoped workflows without tenant-wide escalation.

## Outsourcing / Workforce Company

Business logic: outsourcing companies manage clients, projects, sites, contracts, API integration, audit, and strict tenant/client/site isolation.

Vertical clarification: outsourcing/workforce company is not always a security company. Security is an industry/use-case layer that can recommend Patrol Ops and Guard Tour, but it must not activate those features globally for all outsourcing tenants.

Module implication: HRIS Enterprise is mandatory because client organization, project/site hierarchy, audit center, security center, API access, communication, and scheduling foundation are needed.

Experience implication: dashboard uses `enterprise_workforce_ops`, so Client, Project/Site, Assignment, Billing, Contract, SLA, API, Audit/Security, Advanced Reporting, and AI can be available according to permission and add-on eligibility. Patrol Ops and Guard Tour appear only when the vertical add-on is active.

Hierarchy implication: Tenant -> Client -> Project -> Site -> Employee.

Permission implication: Client Admin, Site Supervisor, HR Admin, Payroll Admin, and Tenant Admin need separate module/scope governance. Selecting a non-Enterprise package blocks normal provisioning.

## Recommendation Output

The recommendation helper now returns:

- `organization_type`
- `recommended_package`
- `recommended_bundle`
- `eligible_addons`
- `recommended_addons`
- `industry_vertical` / `workforce_use_case`
- `experience_profile`
- `experience_label`
- `product_language`
- `allowed_packages`
- `mandatory_package`
- `reason`

Compatibility note:

- Tenant registration still stores `recommended_package`.
- `recommended_bundle` and `experience_profile` are derived from organization type during recommendation rendering.
- Patrol Ops and Guard Tour are derived from vertical/use-case and add-on activation, not from organization type alone.
