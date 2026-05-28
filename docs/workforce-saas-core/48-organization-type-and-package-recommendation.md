# Organization Type and Package Recommendation

Status: Phase 16.1 additive orchestration foundation.

## Mapping

| Organization type | Recommendation | Upgrade path | Restriction |
| --- | --- | --- | --- |
| Single Branch Company | HRIS Pro | HRIS Pro Plus or HRIS Enterprise | Cannot downgrade below HRIS Pro in onboarding. |
| Multi Branch Company | HRIS Pro Plus | HRIS Enterprise | Cannot use HRIS Pro because branch hierarchy is required. |
| Outsourcing / Workforce Company | HRIS Enterprise | Already highest package | Mandatory Enterprise. |

## Single Branch Company

Business logic: a single branch company primarily needs employee management, attendance, payroll, and reporting.

Module implication: HRIS Pro enables the core operational modules without forcing advanced branch/client/project hierarchy.

Hierarchy implication: Tenant -> Admin -> Employee. Site can exist as default site.

Permission implication: Tenant Admin and HR Admin can operate tenant-level HR workflows without cross-client segregation.

## Multi Branch Company

Business logic: multiple branches require branch-aware administration, policy boundaries, and more granular role management.

Module implication: HRIS Pro Plus enables multi-branch, branch policy, project/site hierarchy, and advanced RBAC.

Hierarchy implication: Tenant -> Branch -> Branch Admin -> Employee.

Permission implication: Branch Admin can manage branch-scoped workflows without tenant-wide escalation.

## Outsourcing / Workforce Company

Business logic: outsourcing companies manage clients, projects, sites, contracts, API integration, audit, and strict tenant/client/site isolation.

Module implication: HRIS Enterprise is mandatory because client organization, project/site hierarchy, audit center, security center, API access, communication, and scheduling foundation are needed.

Hierarchy implication: Tenant -> Client -> Project -> Site -> Employee.

Permission implication: Client Admin, Site Supervisor, HR Admin, Payroll Admin, and Tenant Admin need separate module/scope governance. Selecting a non-Enterprise package blocks normal provisioning.
