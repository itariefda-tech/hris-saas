# Organization Type and Package Recommendation

Status: Package/tier refactor Phase 7 aligned.

## Mapping

| Organization type | Recommended package | Recommended bundle | Experience profile | Restriction |
| --- | --- | --- | --- | --- |
| Single Branch Company | HRIS Pro | None | `single_company_pro` | Cannot downgrade below HRIS Pro in onboarding. |
| Multi Branch Company | `HRIS_PRO_PLUS` compatibility key | Pro Plus Bundle | `multi_branch_pro_bundle` | Product language is HRIS Pro + Pro Plus Bundle. |
| Outsourcing / Workforce Company | HRIS Enterprise | None | `enterprise_workforce_ops` | Mandatory Enterprise. |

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

Module implication: HRIS Enterprise is mandatory because client organization, project/site hierarchy, audit center, security center, API access, communication, and scheduling foundation are needed.

Experience implication: dashboard uses `enterprise_workforce_ops`, so Client, Project/Site, Assignment, Guard Tour, Billing, Contract, SLA, API, Audit/Security, Advanced Reporting, and AI can be available according to permission and add-on eligibility.

Hierarchy implication: Tenant -> Client -> Project -> Site -> Employee.

Permission implication: Client Admin, Site Supervisor, HR Admin, Payroll Admin, and Tenant Admin need separate module/scope governance. Selecting a non-Enterprise package blocks normal provisioning.

## Recommendation Output

The recommendation helper now returns:

- `organization_type`
- `recommended_package`
- `recommended_bundle`
- `eligible_addons`
- `experience_profile`
- `experience_label`
- `product_language`
- `allowed_packages`
- `mandatory_package`
- `reason`

Compatibility note:

- Tenant registration still stores `recommended_package`.
- `recommended_bundle` and `experience_profile` are derived from organization type during recommendation rendering.
