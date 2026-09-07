---
title: Project Workspace Existing-State Audit
document_type: evidence
status: HISTORICAL
module: cross-domain
owner: architecture-audit
last_verified: 2026-09-05
verified_against_commit: worktree
code_references:
  - app.py
  - services/assignment.py
  - services/pkwt.py
  - services/duty_coverage.py
  - organization/
  - templates/dashboard/
  - templates/organization/
  - payroll_engine.py
  - migrations/
  - tests/
---

# Project Workspace Existing-State Audit

## 1. Executive Summary

Current application is module-centric. User enters Organization, Employee, Assignment, Work Rules, Work Schedule, Attendance, Work Time, Payroll, and Reports separately, then repeatedly selects Client/Site/date/Employee scope. No Project Workspace, project-context session, or project-first navigation exists.

For outsourcing operational placement, canonical runtime identity is `sites.id`. `Site`, `Branch`, `Project`, and `Penempatan` are labels for that same location; `Client` remains separate commercial owner. Assignment owns dated Employee deployment to `site_id`; `employee_rosters` owns daily schedule; Attendance owns events/calculations; approved/locked Timesheet and Overtime feed Payroll. Legacy `projects` and `branches` tables exist but do not own current operational placement.

Most domains can support another UI entry point by passing validated tenant/site context into existing routes/services. Main risks are large route/domain concentration in `app.py`, repeated Site selectors, legacy `branch_id` compatibility columns, mixed Employee/User identity compatibility, and direct UI-specific write handlers.

Evidence:
- `docs/04-DECISIONS/ADR-003-assignment-separate-dated-domain.md`
- `docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md`
- `docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md`
- `templates/dashboard/base.html:52`
- `app.py:48751`
- `app.py:48870`

## 2. Audit Scope

Audit covers current navigation, master/configuration/transaction workflows, Site/Project persistence, Client-Site-Assignment-Employee relationships, authorization and tenant scope, route/API/write paths, effective dates, downstream payroll chain, test evidence, reuse readiness, and user friction. Audit is static repository discovery only: no live database mutation, browser run, architecture design, roadmap, migration, endpoint, or UI change was performed.

Authority followed: runtime/code, schema/migration, tests, ADR, canonical module documentation, current-state documentation. Historical/archive documents were not used as current specifications.

## 3. Current Navigation Map

Admin shell constructs permission-aware navigation in Jinja. Actual visible tree relevant to outsourcing operations:

```text
Dashboard
Organization
├── Company Profile              (hr_superadmin)
├── Clients                      (manage_clients_view/add + menu visibility)
├── Site/Branch                  (manage_sites + menu visibility)
└── Structure                    (manage_employees_view)
HR Management
├── Employee                     (employee permissions/menu gate)
├── Assignment                   (manage_assignments or pkwt_view)
│   ├── Assignment
│   └── PKWT
├── Work Rules                   (manage_policies)
│   ├── Policies & Rules
│   ├── Shift
│   ├── Work Mode
│   ├── Holiday Calendar
│   ├── Leave Policy
│   └── Break Time
├── Work Schedule                (manage_assignments)
│   ├── Roster Harian
│   ├── Rotasi & Regu
│   ├── Bulk Shift
│   ├── Lock/Publication
│   └── Penggantian (feature-gated)
└── Work Time                    (manage_policies or manage_assignments)
    ├── Timesheet
    ├── Overtime
    ├── Review/Exception
    └── Reconciliation
Attendance
Payroll
Reports
Settings / tenant controls
```

Representative route/template mapping:

| Label | URL / endpoint | Handler | Template / JS | Gate |
|---|---|---|---|---|
| Dashboard | `admin.overview` | admin blueprint in `app.py` | `dashboard/admin_overview.html`, `admin_overview.js` | `view_overview` |
| Organization | `/organization/company|clients|locations|structure` | `organization/locations/routes.py` and sibling route modules dispatch admin handlers | `templates/organization/_tabs.html` and area templates | role plus granular permissions |
| Employee | `/dashboard/admin/employees` | `admin.employees` | `dashboard/admin_employees.html`, Employee JS modules | Employee view/manage gates |
| Assignment | `/dashboard/admin/assignments?tab=assignment` | `admin.assignments` | `dashboard/admin_assignments.html` | `manage_assignments` |
| PKWT | Assignment binder | `admin.pkwt` and `/api/employment-contracts*` | `_pkwt_assignment_workspace.html` | `pkwt_view/manage` |
| Work Rules | `admin.policies` | `admin.policies` | `dashboard/admin_policies.html`, `policy_scope.js` | `manage_policies` |
| Work Schedule | `admin.rosters` | `rosters()` | `dashboard/admin_rosters.html`, `roster_rotation.js` | HR/client admin plus assignment scope |
| Work Time | `admin.timesheets` | Timesheet/Overtime routes | `admin_timesheet_overtime.html` | policy/assignment permissions |
| Attendance | `admin.attendance` | `attendance()` | `dashboard/admin_attendance.html` | attendance/menu gates and scoped sites |
| Payroll | `admin.payroll` | `payroll()` | `dashboard/admin_payroll.html` | Payroll/module/permission gates |
| Reports | `admin.reports` | `reports()` | `dashboard/admin_reports.html` | report gates |

Evidence:
- `templates/dashboard/base.html:35`
- `templates/dashboard/base.html:52`
- `templates/dashboard/base.html:61`
- `templates/dashboard/_hr_management_sidebar_children.html:1`
- `templates/organization/_tabs.html:1`
- `static/js/sidebar.js:1`

## 4. Existing Operational Workflow

Current end-to-end operator path for one Site is:

1. Login to tenant admin dashboard; role, module, menu, permission, and resource scope determine visible routes.
2. Open Organization → Clients; create/select commercial Client.
3. Open Organization → Site/Branch; create Site under Client and optionally configure coordinator/account bindings.
4. Open Organization → Structure; prepare Position and organization masters independently from placement.
5. Open Employee; create/import Employee and Employment data.
6. Open Assignment; select Employee, Client, Site, Position, effective dates; service writes dated deployment.
7. Open PKWT binder when contract is needed; contract must reference same Employee and fit Assignment/employment periods.
8. Open Work Rules; configure policy, Shift ownership, Work Mode, Holiday, Leave Policy, and Break scope.
9. Open Work Schedule; select Site/month/Employee, author Roster, optionally rotation/bulk, then finalize/publish.
10. Employee uses attendance UI/API; server resolves active identity, Assignment, Site, policy, and published Roster context.
11. Admin processes correction/regularization and Attendance calculations.
12. Generate, review, submit, approve, and lock Timesheet; approve Overtime and lock period.
13. Generate/review Payroll from official Timesheet/Overtime authority.
14. Open Reports/export screens and select Site/date scope again.

No persistent “current Project/Site” context spans these steps. Context comes from route query, form field, authenticated account scope, active Assignment, or transaction snapshot depending on module.

Evidence:
- `organization/clients/routes.py:7`
- `organization/locations/routes.py:7`
- `services/assignment.py:397`
- `app.py:79056`
- `app.py:5412`
- `app.py:6268`
- `app.py:85475`

## 5. Current Site Model

`sites` is canonical operational location master. It is tenant-scoped, optionally parented by `clients.id`, named and status-controlled, and consumed by Assignment, Shift scope/bindings, Roster, Attendance, PKWT projection, supervisor scope, client portal, patrol, policy scope, reports, and payroll profile/report filters.

Site currently represents mixed operational concerns around one location: deployment location, Roster scope, Attendance location/policy context, Shift owner scope, supervisor/client-admin resource scope, reporting filter, and compatibility “Project/Branch/Penempatan” label. It does not own Employee identity, organization structure, dated Assignment, daily schedule, Attendance transaction, or Payroll calculation.

Site writes have two public entry families pointing to same admin handlers: canonical Organization routes and legacy `/settings/sites*` handlers. Client portal also exposes `/client/site/update` for its own scoped Site.

Evidence:
- table creation: `app.py:48751`
- Site admin handlers: `app.py:87105`, `app.py:87209`, `app.py:87316`, `app.py:87341`
- Organization dispatch aliases: `organization/locations/routes.py:7`
- Roster Site filter: `app.py:79072`
- Attendance CSV Site validation: `app.py:85592`
- canonical terminology: `docs/05-MODULES/organization.md`

## 6. Current Project Model

Project status is **partially present as legacy metadata and compatibility terminology, not an independent canonical operational domain**.

- A legacy `projects` table exists with its own ID and `branch_id`; presence alone does not establish current ownership.
- Runtime operational flows predominantly read/write `site_id`; Assignment intentionally sets compatibility `branch_id` from canonical Site.
- PKWT output fields `project` and `placement` carry canonical Site name.
- UI may say Site/Branch/Project/Penempatan in compatibility labels, while Shift selector intentionally displays Site.
- No Project Workspace route, Project service, project-context middleware/session, canonical `project_id` foreign key chain, or Project-first sidebar entry was found.

Legacy `projects.id` must not be assumed numerically equal to `sites.id`; no proven canonical mapping was found in active operational paths.

Evidence:
- legacy table: `app.py:46645`
- Assignment canonicalization: `services/assignment.py:469`
- PKWT terminology contract: `docs/05-MODULES/pkwt.md`
- ADR: `docs/04-DECISIONS/ADR-003-assignment-separate-dated-domain.md`
- Project symbol search across `app.py`, `services/`, `organization/`, `templates/`, `static/js/`, `tests/`, `migrations/`

## 7. Client/Site/Assignment/Employee Relationship

```text
Tenant
├── Client (commercial/customer master)
│   └── Site (operational location; canonical sites.id)
└── Employee (person/lifecycle identity; employees.id)
    └── Assignment (dated deployment)
        ├── client_id
        ├── site_id                 canonical location
        ├── employee_id             canonical person
        ├── employee_user_id        optional compatibility/account link
        ├── position_id             canonical Organization Position
        └── start_date/end_date/status
```

Assignment validates Employee, Site, Client, tenant equality, periods, readiness, and overlapping active deployment. User account is not Employee identity. `branch_id` remains compatibility projection, commonly equal to canonical `site_id`; this does not make legacy Branch owner.

Evidence:
- repository lookups: `services/assignment.py:45`
- create/update/end repository paths: `services/assignment.py:149`, `services/assignment.py:259`, `services/assignment.py:302`, `services/assignment.py:343`
- service commands: `services/assignment.py:387`
- canonical Employee requirement: `services/assignment.py:613`
- Assignment schema: `app.py:48870`

## 8. Module-by-Module Workflow Map

| Domain | Current user journey | Canonical owner / persistence | Site relationship |
|---|---|---|---|
| Company | Organization → Company Profile | tenant/company settings | none/direct tenant |
| Client | Organization → Clients → create/profile/edit | `clients` and client handlers | commercial parent |
| Site | Organization → Site/Branch → create/edit/status | `sites` | canonical operational location |
| Structure | Organization → Structure → units/levels/grades/positions | Organization service/tables | separate from placement |
| Employee | HR → Employee → create/import/list/detail/lifecycle | Employee services and `employees` child history | no placement ownership |
| Assignment | HR → Assignment → create/list/edit/end/archive | Assignment service and `assignments` | required canonical deployment scope |
| Movement/Rehire | Employee Movement & Status binder | Employee lifecycle services; may trigger Assignment effects | placement payload when relevant |
| PKWT | Assignment → PKWT binder → draft/activate/document | PKWT service, `employee_contracts` | derived from contained Assignment |
| Policies | Work Rules → Policies | policy tables/handlers | scope may be tenant/client/site/employee |
| Shift | Work Rules → Shift | Shift master with `CLIENT`/`SITE`/`EMPLOYEE` owner | Site owner option, not daily schedule |
| Work Mode | Work Rules → Work Mode | versioned policies/resolver | scoped configuration |
| Holiday | Work Rules → Holiday Calendar | holiday API/tables | policy/site applicability |
| Break | Work Rules → Break Time | break schedule API/tables | policy/site applicability |
| Leave | Employee request/admin policy/approval | leave request/policy owners | snapshots Assignment/Site context |
| Roster | Work Schedule → daily/rotation/bulk/finalization | `employee_rosters`; publication is evidence | direct Site/date scope |
| Attendance Capture | Employee dashboard → check-in/out/break | `attendance_events` canonical writer | validated Assignment/Site/Roster snapshot |
| Attendance Processing | admin Attendance/corrections/calculation | `attendance_calculations` plus correction history | stored/filterable Site context |
| Timesheet | Work Time → generate/review/submit/approve/lock | `timesheets`, entries, histories | Employee/period; Site context from source |
| Overtime | Work Time → request/calculate/approve/lock | overtime tables/history/period locks | source Assignment/Site context |
| Payroll | Payroll → profile/generate/review/approve/export | `payroll`, profiles, `payroll_engine.py` | filter/snapshot, not authority |
| Reports | Reports/Attendance CSV/client performance | read projections/exports | repeated Site/date filters |

Evidence:
- module docs: `docs/05-MODULES/`
- route inventory: `app.py:5977`, `app.py:6118`, `app.py:6194`, `app.py:6268`, `app.py:79056`, `app.py:85263`, `app.py:85392`, `app.py:85475`

## 9. Master Data vs Configuration vs Transaction

| Class | Data |
|---|---|
| Master | Tenant/company, Client, Site, Employee, Organization Unit, Position, Level/Grade |
| Effective configuration | Assignment, PKWT, Shift ownership, Work Mode/policy versions, Leave policy, Holiday, Break, roster templates/crew memberships, payroll profile |
| Transaction/evidence | `employee_rosters`, roster publications, leave requests, attendance events/calculations/corrections, Timesheets, Overtime requests/calculations/locks, Payroll records, audit histories |

Assignment is dated deployment, not Employee master. Shift is selectable master/configuration, not schedule transaction. Roster publication records prove finalization but do not replace `employee_rosters`. Payroll profiles are inputs; Payroll records are calculated transaction outputs.

## 10. API & Route Inventory

Key route families discovered:

| Area | Reads/pages | Writes/actions |
|---|---|---|
| Organization | `/organization/company`, `/clients`, `/locations`, `/structure` | Organization POST/PATCH dispatch routes |
| Site compatibility | admin settings Site routes | `/settings/sites/create`, `/<site_id>/update|toggle|delete` |
| Employee | `/dashboard/admin/employees*` | create/edit/status/resign/archive, child records/import/bulk APIs |
| Assignment | admin Assignment page/list | `/api/assignments` plus Assignment form actions |
| PKWT | Assignment binder/API reads | `/api/employment-contracts`, patch/action/document/import preview |
| Attendance employee | dashboard pages, `/api/attendance/readiness|today|summary|proof` | `/checkin`, `/checkout`, `/break-start`, `/break-end` |
| Holiday | `/api/holidays`, `/<id>` | POST, PUT/PATCH, archive/delete |
| Break | `/api/break-schedules`, `/<id>` | POST, PUT/PATCH, archive/delete |
| Timesheet | `/api/timesheets`, `/<id>`, export | generate, submit, approve/reject/reopen/lock actions |
| Overtime | Overtime APIs/pages | request/calculate/approve/reject/lock actions |
| Roster | `/dashboard/admin/rosters` and publication views | save/edit/delete/bulk/rotation/scheduled-change/finalization actions |
| Attendance admin | `/dashboard/admin/attendance`, CSV | correction/regularization/approval actions |
| Payroll | `/dashboard/admin/payroll` | profile/config/generation/review/approval actions |
| Reports | `/dashboard/admin/reports`, client performance, exports | mostly read/export |

Authorization pattern combines login role checks, tenant derivation, package/module feature checks, named permissions, menu visibility, client-admin Client/Site restriction, and supervisor Site mappings. Route presence does not imply visibility or authorization.

Evidence:
- `app.py:5340`
- `app.py:5977`
- `app.py:6118`
- `app.py:6194`
- `app.py:6268`
- `app.py:79056`
- `app.py:85414`
- `app.py:87054`
- `app.py:87960`
- `app.py:88004`

## 11. Canonical Data Ownership

| Concern | Canonical owner |
|---|---|
| Tenant/resource boundary | SaaS platform / authenticated tenant context |
| Person and employment lifecycle | Employee / `employees.id` |
| Commercial customer | Client / `clients.id` |
| Operational location | Site / `sites.id` |
| Structure and Position | Organization / `positions.id` |
| Dated deployment | Assignment / `assignments` |
| Legal fixed-term contract | PKWT / `employee_contracts` |
| Shift selectable master | Shift master and explicit owner scope |
| Daily schedule | `employee_rosters` |
| Finalization evidence | roster publication tables |
| Attendance transaction | `attendance_events` |
| Attendance result | `attendance_calculations` |
| Official worked-time approval | approved/locked Timesheet |
| Overtime authority | approved Overtime plus locked period |
| Pay calculation/output | Payroll |

Evidence: ADR-001 through ADR-005 under `docs/04-DECISIONS/`.

## 12. Write Path Analysis

| Domain | UI action → route → logic → table | Assessment |
|---|---|---|
| Client | Organization form → dispatch route → admin handler → `clients` | shared handler, tenant validation expected |
| Site | Organization form → dispatch → legacy settings handler → `sites` | same owner, duplicate route entry names |
| Assignment | Assignment form/API → `AssignmentService` → repository transaction → `assignments` | extracted canonical service; strongest reuse boundary |
| PKWT | binder/API → `PkwtService` → `employee_contracts`/history | extracted service; validates Employee/Assignment periods |
| Shift/Work Mode | Work Rules form → admin route helpers → Shift/policy tables | substantial logic remains in `app.py` |
| Roster | Work Schedule forms/API → roster/rotation helpers → `employee_rosters` + publication/audit | canonical table, many UI-coupled handlers |
| Attendance | employee API/manual/admin action → canonical writer/context resolver → `attendance_events` → calculation | guarded canonical chain; legacy read compatibility remains |
| Timesheet | Work Time API → Timesheet helpers → tables/history | canonical staged lifecycle in `app.py` |
| Overtime | Work Time API → Overtime helpers/services → request/calculation/history/lock tables | canonical lifecycle, some extracted approval adapters |
| Payroll | Payroll page action → authority resolver/engine → `payroll` | must consume approved Timesheet/Overtime authority |

Transactions are explicit around high-risk Assignment, Duty Coverage, Attendance, approval, and payroll operations. Exact transaction behavior varies by handler; another entry point must call owner command/service, not duplicate SQL.

Evidence:
- `services/assignment.py:397`
- `services/duty_coverage.py:436`
- `app.py:72265`
- `payroll_engine.py:220`
- `docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md`

## 13. Multi-Entrypoint Inventory

Existing same-domain entry points:

- Site: Organization routes dispatch to admin settings Site handlers; Client portal can update its scoped Site.
- Employee: Admin Employee workspace, inline placement/create helpers, import/bulk flows, limited Client portal Employee writes.
- Assignment: Admin form and API command; Movement/Rehire may request deployment effects.
- Attendance: Employee web/mobile-compatible API, manual attendance, admin correction/regularization, Client attendance reads/exports.
- Policy: Admin Work Rules and limited Client policy endpoints.
- Approval: Admin, Supervisor workspace, Employee duty coverage approval inbox, direct adapters.
- Reports: Admin Reports, Attendance page/CSV, Client attendance and client-performance views.

These prove multi-entry UI is already possible when shared owner logic exists, but also expose duplication risk where routes contain direct SQL or separate validation.

Evidence:
- `organization/_dispatch.py`
- `app.py:3664`
- `app.py:3770`
- `app.py:5049`
- `app.py:5266`
- `app.py:85734`
- `app.py:87386`

## 14. Scope / Toggle Inventory

Scope mechanisms found:

- tenant context derived from authenticated user;
- package/module/feature flags;
- role and named permissions;
- menu visibility settings;
- Client-admin fixed `client_id` and allowed Site set;
- supervisor-to-Site mapping in `supervisor_sites`;
- form/query selectors for `client_id`, `site_id`, Employee, month/date range;
- policy/Shift owner type `CLIENT`, `SITE`, or `EMPLOYEE`;
- feature-gated Duty Coverage, roster publication, payroll versions, mobile API, and optional modules;
- effective dates/status and lock/publication state.

No global UI toggle setting a durable current Project/Site context was found.

Evidence:
- `templates/dashboard/base.html:36`
- `templates/dashboard/base.html:61`
- `app.py:48846`
- `app.py:79069`
- `docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md`

## 15. Site Dependency Map

```text
Client
└── Site
    ├── coordinator/client-admin/supervisor resource scope
    ├── Assignment dated deployment
    │   ├── Employee eligibility
    │   ├── PKWT containment/projection
    │   └── authoring candidate scope
    ├── Shift SITE ownership / Site-Shift bindings
    ├── policy and Work Mode scope
    ├── Roster authoring + publication scope
    │   ├── Attendance work-plan snapshot
    │   ├── Leave/Duty Coverage context
    │   └── Timesheet/Overtime source context
    ├── Attendance capture/report filters
    ├── Patrol routes/checkpoints
    ├── Payroll profile/report filters
    └── operational reports/exports
```

Site is high fan-out context, but downstream authority remains separate at each stage.

Evidence:
- `services/duty_coverage.py:436`
- `services/duty_coverage.py:1148`
- `app.py:73051`
- `app.py:79089`
- `app.py:49741`

## 16. Project Dependency Map

No independent operational Project dependency graph is proven. Current graph is:

```text
Project label (outsourcing context)
└── canonical Site identity (`sites.id`)
    └── all Site dependencies from section 15

Legacy projects table
└── legacy branch_id metadata
    └── no proven canonical operational write/read chain
```

Uses of “project” outside placement must remain separate: Work Information free-text/project/division concepts, package labels, documentation terminology, and legacy metadata.

Evidence:
- `app.py:46645`
- `docs/05-MODULES/organization.md`
- `docs/04-DECISIONS/ADR-003-assignment-separate-dated-domain.md`

## 17. Effective-Dated Data

Effective date/period concerns include Assignment start/end and status, Employee employment periods, PKWT dates/status, policy and Work Mode versions, Shift scheduled changes, Roster date/status/lock/publication, crew membership periods, Leave dates, Attendance business/work date and snapshots, Timesheet periods/versions/locks, Overtime request dates and period locks, Payroll period/cutoff/pay date, and Client contracts.

Current active Assignment resolver rejects future/expired rows. PKWT full dates must fit one Assignment and one employment period. Roster is date-specific and finalization evidence immutable. Attendance snapshots preserve resolved work plan. Reopening upstream time authority can stale a Payroll draft but must not rewrite approved Payroll.

Evidence:
- `services/assignment.py:149`
- `docs/05-MODULES/assignment.md`
- `docs/05-MODULES/pkwt.md`
- `docs/05-MODULES/shift-work-mode.md`
- `docs/05-MODULES/payroll.md`

## 18. Role & Access Scope

Relevant roles include platform/global owner concerns, `hr_superadmin`, HR/admin roles, `client_admin`, `manager_operational`/coordinator, supervisor, and Employee. Actual access is not role-only: tenant, module, permission, menu, feature, Client, Site, and effective resource scope all participate.

Client admin is restricted to own Client and allowed Sites; Roster handler validates selected Site against generated allowed Site IDs. Supervisor access uses `supervisor_sites` and approval-specific permission adapters. Cross-tenant data must fail closed. Employee Attendance derives context server-side and must not trust submitted Site/tenant IDs.

Evidence:
- `app.py:48520`
- `app.py:79079`
- `app.py:35542`
- `app.py:87424`
- `docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md`

## 19. Payroll Dependencies

Official authority chain is:

```text
employee_rosters
→ attendance_events
→ attendance_calculations
→ approved/locked Timesheet
→ approved Overtime + locked period
→ Payroll (`official_calculation_source=approved_timesheet_and_overtime`)
```

Assignment supplies exact Employee and contextual Site eligibility; it is not pay authority. Site and Client appear in payroll records/profiles for scope/filter/snapshot. Employee payroll finance/profile data, salary scheme, allowance/deduction/tax/BPJS/THR configuration feed engine calculations. Legacy attendance rows and raw events alone cannot authorize final Payroll.

Evidence:
- `docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md`
- `app.py:49666`
- `app.py:49741`
- `payroll_engine.py:220`
- `docs/05-MODULES/payroll.md`

## 20. Test Coverage

Repository has focused unit/domain/API/integration/database/browser tests for Organization tenant routing, Assignment readiness/identity/UI/regression, PKWT UI/domain, Shift ownership/policy/scheduled change, Work Mode, Roster rotation/publication, Attendance context/event/writer/calculation/correction/downstream/parity, canonical Timesheet, Overtime, Attendance-Payroll integration/E2E, Employee lifecycle/import/movement, and cross-domain operational continuity.

Representative tests:

- `tests/test_organization_domain_routing.py`
- `tests/test_assignment_phase_f_regression.py`
- `tests/test_assignment_phase_f_browser_e2e.py`
- `tests/test_admin_pkwt_ui.py`
- `tests/test_shift_owner_scope.py`
- `tests/test_roster_publication_p0.py`
- `tests/test_attendance_local_release_verification.py`
- `tests/test_canonical_timesheet_ds3.py`
- `tests/test_overtime_engine_ds4.py`
- `tests/test_attendance_payroll_integration.py`
- `tests/test_attendance_payroll_playwright_e2e.py`
- `tests/test_operational_workflow_continuity.py`

This audit did not run behavioral suites because no runtime code changed. Static verification covers artifact structure, references, and repository state only. Existing canonical docs report prior green gates, but those are evidence rather than a fresh audit run.

## 21. Legacy / Duplication / Coupling Risks

| Risk | Evidence / impact | Severity |
|---|---|---|
| `app.py` concentrates routes, schema initialization, policy, roster, Attendance, Timesheet, Overtime, Payroll logic | alternate UI may duplicate handlers instead of owner commands | High |
| `branch_id` persists beside `site_id` in Assignment/Attendance/Payroll compatibility paths | accidental second location identity or mismatched values | High |
| legacy `projects`/`branches` tables remain | name-based reuse could revive noncanonical IDs | High |
| Site CRUD exposed through Organization dispatch and settings endpoints | route duplication; currently same handler mitigates write split | Medium |
| Employee/User/email compatibility | incorrect identity joining if new consumer bypasses Employee ID | High |
| repeated Client/Site/date selectors | friction and inconsistent scope defaults | Medium |
| Client portal has separate Employee/policy/Site actions | validation drift risk from admin owner paths | Medium |
| UI-coupled roster/work-time logic | adapter needed before safe second entry point | Medium/High |
| permission + feature + resource gates spread across helpers/templates | visibility may differ from backend authorization | High |
| stale docs could suggest Assignment fallback schedule | runtime/canonical docs now require Roster authority | High |

Most dangerous coupling: treating `Project` label as legacy `projects.id` rather than canonical `sites.id`, then creating parallel Assignment/Roster/Attendance scope.

## 22. Current “Project A” End-to-End Scenario

Assume business says “Project A”; current system must resolve that label to Site A:

1. Admin opens Organization → Clients and confirms Client owner.
2. Admin opens Organization → Site/Branch and creates/edits Site A under Client.
3. Admin opens Structure separately to prepare Position.
4. Admin opens Employee to create/import personnel.
5. Admin opens Assignment, selects each Employee or bulk Employees, Client, Site A, Position, and dates.
6. Admin opens Assignment → PKWT for contracts and repeats Employee/Assignment lookup.
7. Admin opens Work Rules repeatedly to configure Shift/policy/Work Mode/Holiday/Leave/Break scope for Site A.
8. Admin opens Work Schedule, selects Site A and month, authors/bulk-generates Roster, reviews and publishes it.
9. Employees check in/out; server derives Site A from active Assignment and canonical Roster/work-plan evidence.
10. Admin opens Attendance to filter Site A/date and handle exceptions.
11. Admin opens Work Time to generate/approve/lock Timesheet and Overtime.
12. Admin opens Payroll and Reports, selecting period/Client/Site scope as offered.

The user needs knowledge of module ownership and must re-establish Site A context at multiple screens. No single workspace shows readiness across all stages.

## 23. User Friction Map

| Current Step | User Action | Repetition / Friction | Technical Cause |
|---|---|---|---|
| Client/Site setup | move between Organization tabs | parent and location split | separate masters and routes |
| Employee deployment | open Employee then Assignment | same Employee/Site context repeated | separate canonical owners |
| PKWT | lookup Assignment again | repeated placement context | PKWT is separate legal owner |
| Work Rules | revisit several binder tabs | same scope selector repeated | independent configuration owners |
| Shift Site scope | choose Client then Site | hierarchical selection every form | tenant-safe dependent selectors |
| Roster | choose month, Site, Employee/bulk Site | repeated query/form scope | page-local scope only |
| Attendance | choose Site/date/status | no inherited Roster context | transaction owner has own filters |
| Timesheet/Overtime | choose Employee/period/scope | chain split by lifecycle stage | separate approval/lock owners |
| Payroll/Reports | reselect period/Site/Client | no cross-module context | module-centric navigation |
| Permissions | missing menu may differ by account | operator must know role/module/access | layered menu and backend gates |

## 24. Reuse Readiness Matrix

| Domain | Existing Canonical Logic | Reuse Status | Reason |
|---|---|---|---|
| Client | admin handlers behind Organization dispatch | REUSE WITH ADAPTER | same handler exists; page/form coupled |
| Site | canonical `sites` handlers and scoped list helpers | REUSE WITH ADAPTER | validate Site context; avoid legacy Project IDs |
| Organization/Position | extracted Organization service | READY TO REUSE | tenant-scoped service boundary |
| Employee | extracted Employee services | READY TO REUSE | stable Employee identity and command paths |
| Assignment | `AssignmentService` | READY TO REUSE | explicit validation/transaction owner |
| PKWT | `PkwtService` | READY TO REUSE | explicit Employee/Assignment containment |
| Policy | policy APIs/helpers | REUSE WITH ADAPTER | scope and feature gates required |
| Shift/Work Mode | owner-scope helpers/routes | REUSE WITH ADAPTER | much logic in `app.py` and form contracts |
| Roster | canonical helpers and `employee_rosters` | REUSE WITH ADAPTER | authoring handlers are UI-heavy; never create parallel table |
| Attendance capture | canonical writer/context resolver | READY TO REUSE | existing multiple clients already converge |
| Attendance admin | correction/calculation routes | REUSE WITH ADAPTER | permission and page-state coupling |
| Leave | canonical request/approval boundary | REUSE WITH ADAPTER | preserve Employee and Attendance boundaries |
| Timesheet | canonical APIs/lifecycle | REUSE WITH ADAPTER | period/approval context required |
| Overtime | canonical APIs/services/lifecycle | REUSE WITH ADAPTER | normal/high-risk gates and locks required |
| Payroll | authority resolver + engine | REUSE WITH ADAPTER | high-risk period/approval/immutability gates |
| Reports | existing queries/exports | REFACTOR FIRST | duplicated projections/filters likely; parity must be proven |

## 25. Facts vs Assumptions vs Unknowns

### Facts

- `sites.id` is canonical outsourcing operational location.
- Client is separate commercial owner.
- Assignment is dated Employee deployment owner.
- `employee_rosters` is daily schedule authority.
- Attendance-to-Payroll chain is fixed by ADR-005.
- Legacy `projects` and `branches` tables exist.
- No Project Workspace navigation/route/service was found.
- Scope is repeatedly selected per module or derived from account/Assignment.

### Assumptions

- “Project A” in proposed business language refers to existing operational Site A. This matches current terminology contract but requires product confirmation before any future UX naming decision.
- Existing admin helpers intended as canonical where extracted service does not exist. This is based on current consumers, not a formal service boundary.

### Unknowns

- Real production row counts and data quality of `projects`, `branches`, `sites`, and compatibility IDs.
- Whether external integrations consume legacy Project/Branch tables or endpoint labels.
- Exact role/menu combinations deployed per tenant.
- Runtime feature-flag state in target environments.
- Browser-visible navigation for every package/role combination.
- Performance of cross-module Site-filtered queries at production scale.
- Whether all report exports maintain exact tenant/Site parity.
- Any out-of-repository mobile/client consumer contracts beyond documented backend APIs.

## 26. Questions Requiring Architecture Decision

These questions are intentionally unresolved:

1. Should future UI label canonical `sites.id` as Project, Site, or “Project / Site” per tenant/business vertical?
2. Is workspace context temporary navigation state, URL state, or persisted user preference?
3. Which roles may enter a Site/Project workspace, and how does it intersect with Client/Site resource scope?
4. Which modules belong inside workspace versus remain global masters?
5. How should users switch Client/Site without creating hidden stale context?
6. Must legacy `projects`/`branches` metadata remain visible, mapped, or retired after consumer audit?
7. Which page owns cross-domain readiness and exception summaries without becoming a new transaction owner?
8. Which `app.py` write paths require service extraction before a second UI consumer?
9. What report/payroll period semantics apply when Employee changes Site mid-period?
10. What rollout, compatibility, telemetry, and rollback gates are required?

## 27. Final Existing-State Conclusions

Current HRIS already has canonical domain separation needed to avoid duplicate data: Employee, Client, Site, Assignment, Position, Roster, Attendance, Timesheet, Overtime, and Payroll each have identifiable owners. Proposed “Project” concept does not need—and current evidence does not justify—another operational location table or identity. Today, outsourcing Project is canonical Site.

Current weakness is entry-point orchestration, not missing transaction domains. Operators traverse module-centric pages and repeatedly establish Site/date/Employee context. Safest reuse candidates are extracted Employee, Organization, Assignment, PKWT, and canonical Attendance writer paths. Roster, policies, Work Time, reports, and Payroll need validated context adapters or narrower service boundaries before another UI entry point can safely consume them.

Any future architecture must preserve `sites.id`, `assignments.employee_id/site_id`, `employee_rosters`, and ADR-005 chain; must not use legacy `projects.id` as parallel scope; and must keep UI context separate from data ownership.

NO PROJECT WORKSPACE DESIGN OR IMPLEMENTATION WAS PERFORMED.
