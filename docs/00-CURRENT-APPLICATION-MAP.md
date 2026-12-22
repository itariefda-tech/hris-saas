---
title: HRIS SaaS Current Canonical Application Map
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
excluded:
  - Project Workforce / Project Workspace WIP
code_references:
  - app.py
  - payroll_engine.py
  - organization/
  - services/
  - migrations/
  - templates/
  - static/js/
  - tests/
---

# HRIS SaaS — Current Canonical Application Map

Status: **CURRENT BASELINE**
Basis: Existing repository implementation at `dev@5e3724f`
Excluded: **Project Workforce / Project Workspace WIP**
Purpose: Application understanding, architecture mapping, workflow mapping, documentation-consolidation evidence, and current achievement baseline.

## 1. Authority, scope, and audit method

This is the map of record for the current application, not a roadmap. Runtime behavior,
code, disposable schema initialization, migrations, tests, and active UI outrank prose.
Documentation was used only after comparison with those sources.

Audit boundaries:

- No application code, schema, migration, database, deployment, or business rule was changed.
- No existing Markdown file was deleted, renamed, merged, archived, or rewritten.
- Route registration was inspected by importing `create_app()` against a new disposable
  SQLite file with seed/demo and default-off feature switches disabled. The operational
  `presensi.db` was not used.
- The runtime registered **651 URL rules**: **640 baseline rules** and **11 explicitly
  excluded Project Workspace rules**. Baseline method registrations are 292 GET, 348
  POST, 11 PATCH, 5 DELETE, and 4 PUT; a rule can expose more than one method.
- The same disposable initialization produced **185 non-internal tables**. This is the
  physical schema inventory, not a claim that every table is an independent domain owner.
- Static UI inventory found 71 baseline URL rules with direct template rendering, 64
  distinct directly referenced templates, 101 HTML files overall, and 66 dialog markup
  occurrences across 27 non-Project template files. Repeated/dynamic dialog rows are
  grouped into logical components below.
- Of the 640 baseline rules, 215 use an explicit `/api/...` path. JSON/file/action
  handlers also exist outside that prefix for legacy compatibility and are mapped by
  route family rather than mislabelled as page screens.
- No large pytest or browser suite was rerun for this documentation audit. Existing tests
  are evidence of earlier behavior; focused import, schema, route, template, link, and
  documentation validation are the verification boundary for this change.

Primary evidence: [`app.py`](../app.py), [`services/`](../services/),
[`organization/`](../organization/), [`migrations/`](../migrations/),
[`templates/`](../templates/), [`static/js/`](../static/js/), ADR-001 through ADR-005,
and canonical module documents under [`docs/05-MODULES/`](05-MODULES/README.md).

## 2. Baseline firewall

| Classification | Treatment in this map |
|---|---|
| Current implementation | Included and mapped to current owners. |
| Current but partial | Included with unresolved rollout, external proof, or workflow gaps stated. |
| Compatibility/legacy | Included only as a non-authoritative path or retained persistence surface. |
| Documentation only/future | Not represented as an implemented feature. |
| Project Workforce / Project Workspace | Excluded even though code and routes exist, per audit scope. |

### Excluded / Work In Progress — not part of current canonical baseline

The following are present in the checkout but are not baseline authority:

- `project_workspace/` and `templates/dashboard/projects/`;
- sidebar `Projects` entry and `project_workspace_available` condition;
- `/dashboard/admin/projects` plus ten `/dashboard/admin/projects/<site_id>/...` rules;
- Project Overview, Workforce/Position, Scheduling, Attendance, Work Time, Payroll,
  Reports/CSV, and Setup projections;
- its active execution roadmap, tests, and evidence records.

These WIP surfaces add no schema or writer of their own. Their use of existing canonical
tables does not make the Project Workspace a current domain owner. The legacy `projects`
table is a separate compatibility master and is not evidence that the excluded workspace
is canonical.

## 3. Current application architecture

```text
Flask composition root: app.py:create_app()
│
├── App routes (legacy-compatible monolith)
├── admin Blueprint                         /dashboard/admin
├── organization Blueprint                  /admin/organization
├── supervisor + supervisor_api Blueprints  /dashboard/supervisor, /api/supervisor
├── approval adapter Blueprints              admin/supervisor APIs
├── shift_swap Blueprint                     /api/shift-swap, /dashboard/employee/shift-swap
├── mobile_api Blueprint [default-off]       /api/v1/mobile
├── extracted domain services               services/**
├── direct SQLite repositories/queries       app.py + services/**
├── Jinja UI                                 templates/**
└── browser behavior                         static/js/** + template-local scripts
```

`app.py` remains both composition root and the largest compatibility/runtime owner.
Employee, Assignment, Organization, PKWT, account provisioning/onboarding, Duty Coverage,
Approval Routing, roster setup, and Work Time exception behavior have extracted service
boundaries. `models/__init__.py` contains no ORM model layer; the runtime primarily uses
SQLite SQL directly. Additive initialization remains in `app.py`, while explicit migration
files cover newer domains.

## 4. Business domain map

| Domain | Purpose | Canonical entity/owner | Related domains | Main workflow/UI | Status |
|---|---|---|---|---|---|
| Authentication & Account | Login, session, password reset/change, first-login gate | `users`, `user_sessions`; Auth/Platform functions and account services | Employee, Tenant | Login → role redirect; assisted setup | ACTIVE |
| SaaS Platform | Tenant, package, subscription, module, role, permission, API/access governance | `tenants`, platform/access tables; Platform owner | All tenant domains | Owner, Platform, Tenant consoles | ACTIVE-PARTIAL |
| Organization | Company profile, Client, Site, units, levels, grades, Position, certificate master, chart | `clients`, `sites`, `departments`, `job_levels`, `grades`, `positions`, `certificate_types`; `services/organization.py` | Employee, Assignment | Organization binder and structure CRUD | ACTIVE-PARTIAL |
| Recruitment | Public Security Officer application and HR review | `recruitment_applications`, `recruitment_documents`; `services/recruitment.py` | Employee | Login hero → public form → Data Pelamar → accept to Draft | FUNCTIONAL |
| Employee | Person identity, profile, employment/lifecycle, child records, import, bounded uniform-size bulk edit | `employees` + Employee aggregate/history; `services/employee/` | Organization, Assignment, Auth | List/Add/Detail/Update/Movement & Status; profile consumer in standalone Bulk Operations | FUNCTIONAL |
| Assignment | Dated operational deployment | `assignments`; `services/assignment.py` | Employee, Client/Site, Roster, PKWT | Create bulk/single, list, replace/history | FUNCTIONAL |
| PKWT | Fixed-term employment contract lifecycle and documents | `employee_contracts`; `services/pkwt.py` | Employee, Assignment | Assignment binder → PKWT | ACTIVE-PARTIAL |
| Work Rules | Attendance, Leave, Break, Holiday, Shift, Work Mode policy masters | Policy/master tables; respective route/domain helpers | Site, Employee, Roster | Work Rules binder | ACTIVE-PARTIAL |
| Roster / Work Schedule | Per-day schedule authoring, lock, publication | `employee_rosters`; roster runtime, ADR-004 | Assignment, Shift, Attendance | Daily, Group, List, Publication | FUNCTIONAL — MANUAL OPERATOR UAT PENDING |
| Rotation & Crew | Deterministic roster authoring and future crew change | rotation/crew workflow tables → writes `employee_rosters` | Roster, Assignment | Roster Group, Generate, Scheduled Change | ACTIVE-PARTIAL |
| Duty Coverage / Penggantian | Planned/emergency replacement schedule | workflow/evidence tables; `services/duty_coverage.py`; final write to roster | Leave, Roster, Overtime | Work Schedule → Penggantian | ACTIVE-PARTIAL, feature-gated |
| Attendance | Proof/readiness, check-in/out, break, correction, calculation | `attendance_events` → `attendance_calculations`; Attendance owner | Roster, Leave, Timesheet | Employee capture; Admin live/review | FUNCTIONAL — MANUAL DEVICE UAT PENDING |
| Leave | Policy, request, submit/cancel, approval/rejection | `leave_requests`, `employee_capability_leave_rules` | Employee, Attendance, Duty Coverage | Employee request; Admin/Supervisor approval | FUNCTIONAL |
| Timesheet | Period generation, review, approval, lock/reopen | `timesheets`, `timesheet_entries`, histories | Attendance, Overtime, Payroll | Work Time → Timesheet | FUNCTIONAL |
| Overtime | Policy, request, calculation, approval, period lock | `overtime_*`; Overtime owner | Timesheet, Duty Coverage, Payroll | Work Time → Overtime | FUNCTIONAL |
| Payroll | Profile inputs, official calculation, approval, exports | `payroll`, `payroll_employee_profiles`, `payroll_engine.py` | Timesheet, Overtime | Payroll workspace and employee payslip | FUNCTIONAL — OPERATOR/POLICY ACCEPTANCE PENDING |
| Reporting & Analytics | Tenant-scoped read projections and exports | Source-domain tables; reporting never owns facts | All operational domains | Reports, AI Analysis, Calendar | ACTIVE-PARTIAL/add-on gated |
| Communication | Chat, thread, announcement, notification, incident | communication tables and route helpers | User, Site, Patrol | Communication page and APIs | ACTIVE-PARTIAL/add-on gated |
| Patrol & Guard Tour | Route/checkpoint/tour/scan/log/incident operations | `patrol_*`; Patrol owner | Employee, Assignment, Site | Admin, Client, Employee V2 | ACTIVE-PARTIAL/add-on gated |
| Approval Routing & Supervisor | Optional routing, delegation, SLA, takeover and adapters | `approval_*`; `services/approval_routing/` | Leave, Attendance, Movement, Timesheet, Overtime | Supervisor workspace/Admin routing | ACTIVE-PARTIAL, default-off routing |
| Client Portal | Client-scoped Site, Employee, attendance, policy, user, Work Time approval, payroll links | v2 project-centric shell over shared/canonical APIs; legacy lifecycle writers remain contained and fail closed | Organization, Employee, Attendance, Timesheet/Overtime, Payroll | `/dashboard/client` | ACTIVE-PARTIAL; UI v2, create/profile parity and rollout gates remain P2 |
| Android Mobile Adapter | Token/session/bootstrap/receipt API only | `mobile_*`; `services/mobile_api.py` | Auth, Employee | `/api/v1/mobile` | BACKEND-ONLY, default-off |

## 5. Canonical dependency and ownership chain

```text
[CANONICAL] Tenant / Akun Bisnis
       │
       ├── [CANONICAL] Organization Structure ── departments/job_levels/grades/positions
       ├── [CANONICAL] Client ── [CANONICAL] Site
       │                              │
       └── [CANONICAL] Employee ── Employment/Periods/History
                                      │
                                      └── [CANONICAL] dated Assignment ── Client + Site
                                                                    │
Shift master + Work Mode policy ── authoring input                   │
                                                                    ▼
                                                [CANONICAL] employee_rosters
                                                [DERIVED EVIDENCE] publication items
                                                                    │
                                          Leave approval ───────────┤
                                                                    ▼
                                                [CANONICAL] attendance_events
                                                [DERIVED] attendance_calculations
                                                                    │
                                                                    ▼
                                             [CANONICAL] approved/locked Timesheet
                                                                    │
                                             [CANONICAL] approved Overtime + period lock
                                                                    │
                                                                    ▼
                                                   [CANONICAL] Payroll calculation

[OPTIONAL] User account links to Employee through employee_account_provisionings.
[COMPATIBILITY] assignments.employee_user_id and email snapshots are not identity owners.
[LEGACY] attendance and employee_schedules are not official Payroll/schedule authority.
```

## 6. Module and feature inventory

| Domain | Module/submodule | Feature | Status | Main entry point | Backend authority |
|---|---|---|---|---|---|
| Auth | Login | Email/password login and role redirect | ACTIVE | `/` → `POST /api/auth/login` | `users`, session helpers |
| Auth | Password | Change/forgot/reset | ACTIVE-PARTIAL | Global dialog, `/reset-password` | `users`, `password_reset_tokens` |
| Auth | Assisted onboarding | Photo → forced password → session renewal | ACTIVE | `/account/setup` | `services/account_onboarding.py` |
| Platform | Owner console | Global display/add-on controls | ACTIVE-PARTIAL | `/dashboard/owner` | app settings/platform owner guards |
| Platform | Tenant lifecycle | Register, review, convert, provision | ACTIVE-PARTIAL | `/tenant/register`, `/platform/*` | tenant/platform tables |
| Platform | Factory reset | Global SQLite reset with verified backup | IMPLEMENTED-NOT-EXPOSED externally | `/platform/setup` | factory-reset functions in `app.py` |
| Platform | Tenant wipe | Historical endpoints contained, non-mutating | DEPRECATED/CONTAINED | tenant detail; no destructive form | `_wipe_tenant_completely` fail-closed |
| Platform | RBAC | Roles, permissions, tenant role policies, scopes | ACTIVE-PARTIAL | Admin Settings/tenant consoles | role/permission tables |
| Platform | Subscription/API | Packages, modules, API keys, usage, webhook | ACTIVE-PARTIAL | Platform/Tenant/Admin Settings | subscription/access tables |
| Organization | Company | Company profile and Internal HO sync | ACTIVE | Organization → Company | `services/organization.py` dispatch |
| Organization | Clients | List/create/edit/profile/contact/contract/billing | ACTIVE | Organization → Clients | `clients`, client child tables |
| Organization | Sites | List/create/edit/toggle/delete | ACTIVE | Organization → Sites | `sites`; exact Client parent |
| Organization | Structure | Units, levels, grades, positions, chart | ACTIVE | Organization → Structure | `services/organization.py` |
| Employee | Directory | Filter/search/pagination/export/detail | ACTIVE | Employee → List Employee | Employee aggregate services |
| Recruitment | Applicant intake/review | Eight-section Security Officer form, private upload, tenant list/detail, one-way accepted toggle | ACTIVE | Login hero / Employee → Data Pelamar | Recruitment owner → `EmployeeCreateCoordinator` on acceptance only |
| Employee | Create/Edit | Multi-section canonical aggregate | ACTIVE | Employee → Add/Edit | `services/employee/create_service.py`, core services |
| Employee | Readiness | Completeness, blockers, explicit activation CAS | ACTIVE | List/Detail actions | `services/employee/readiness.py` |
| Employee | Import | Signed XLSX v5, validation, review buffer, Draft promotion | ACTIVE-PARTIAL, default-off entitlement | Add Employee → Import dialog | Employee import services/tables |
| Employee | Position inline | Draft-only Department/Position correction | ACTIVE | List row menu | Employee Employment + position coordinator |
| Employee | Movement | Request/submit/approve/apply/cancel/history | ACTIVE | Movement & Status | Employee movement services/tables |
| Employee | Reprimand | Draft/Issued reprimand record | ACTIVE | Movement & Status → Reprimand | `employee_reprimands` |
| Employee | Employee Exit | Single/bulk immediate lifecycle with exit classification | ACTIVE | Movement & Status/List bulk | compatibility-named `ResignationService` |
| Employee | Rehire | Request/approval/apply lifecycle | ACTIVE | Movement & Status → Rehire | Employee lifecycle owner |
| Employee | Archive | Dependency-safe soft archive | ACTIVE | List bulk | `EmployeeArchiveService` |
| Cross-domain working method | Bulk Operations | Memory-only uniform grid plus previewed Assignment, Position, Employment/Status, and Roster commands | ACTIVE — BATCH 3 LOCAL VERIFIED | Features → Matriks sheet (workspace header: Matriks Sheet), Calendar, Reports; contextual List Employee shortcut | Uniform → `AdditionalInfoService`; Assignment → `AssignmentService`; Position/Employment → Movement Draft coordinator; Roster → native Roster batch writer → `employee_rosters` |
| Employee/Auth | Account provisioning | Bulk/single issue/reset temporary credential | ACTIVE-PARTIAL | List Employee actions | `services/account_provisioning.py` |
| Assignment | Create | Single compatibility + atomic bulk Employee | ACTIVE | HR Management → Assignment | `AssignmentService` |
| Assignment | List/Edit | Scoped filtering and replacement-history edit | ACTIVE | Assignment → List | `assignments` |
| PKWT | Contract | List/create/edit/transition/document | ACTIVE-PARTIAL | Assignment → PKWT | `PkwtService`, `employee_contracts` |
| Work Rules | Attendance regulations | Client/Site/Employee scope, preserved on storage migration | ACTIVE | Employee Capability (halaman legacy Attendance Policy dieliminasi; seluruh fitur dicover oleh Employee Capability) | `employee_capability_attendance_rules` |
| Work Rules | Shift master | Explicit Client/Site/Employee owner | ACTIVE | Work Rules → Shift | `shifts` |
| Work Rules | Holiday | Tenant/Client/Site CRUD | ACTIVE | Work Rules → Holiday Calendar | `holidays` |
| Work Rules | Leave configuration history | Employee Capability owns availability after cutover | ACTIVE | Employee Capability (halaman legacy Leave Policy dieliminasi; seluruh jenis cuti/izin dicover oleh Employee Capability) | `employee_capability_leave_rules` |
| Work Rules | Break time | Scoped CRUD/archive | ACTIVE | Work Rules → Break Time | `break_schedules` |
| Work Rules | Employee Capability | Tenant/Site/Position/Employee facility availability | ACTIVE | Work Rules → Employee Capability | `employee_capability_settings`, `employee_capability_values` |
| Work Schedule | Roster Harian | Per-Employee/bulk preview and apply | ACTIVE | Work Schedule → Roster Harian | `employee_rosters` |
| Work Schedule | Roster Group | Site pattern, Shift setup, Crew/Membership | ACTIVE-PARTIAL | Work Schedule → Roster Group | roster/rotation services and tables |
| Work Schedule | Daftar Roster | List/edit/delete/copy/import/bulk | ACTIVE | Work Schedule → Daftar Roster | roster handlers → `employee_rosters` |
| Work Schedule | Publication | Completeness, lock, publication, drift evidence | ACTIVE-PARTIAL | Daftar Roster → Lock/status | roster publication tables; roster remains owner |
| Work Schedule | Scheduled crew change | Preview/approve/apply | ACTIVE-PARTIAL | Roster Group → Perubahan Terjadwal | workflow → crew membership + roster |
| Work Schedule | Penggantian | Planned/emergency coordination/apply/recovery | ACTIVE-PARTIAL, feature-gated | Work Schedule → Penggantian | `DutyCoverageService` → roster |
| Attendance | Employee capture | Readiness/proof/check-in/out/break | ACTIVE-PARTIAL | Employee dashboard | canonical Attendance writer |
| Attendance | Admin live | Tenant/Site live report and CSV | ACTIVE | Attendance page | events/calculations + legacy projection |
| Attendance | Manual/regularization | Create/submit/cancel/approve/reject | ACTIVE-PARTIAL | Employee/Admin/Supervisor | correction/manual request tables |
| Attendance | Bulk retrospective requests | Roster preview, multi-day submission/photo, grouped decision/cancel, revision and lock validation | ACTIVE — LOCAL VERIFIED | Employee Pengajuan beberapa hari / Manual Approval | `services/attendance_bulk.py` adapter → existing correction requests/events/calculations; no new domain owner |
| Attendance | Auto checkout | Background calculation action | BACKEND-ONLY operationally | CLI/job | Attendance owner |
| Leave | Requests | Create/list/submit/cancel | ACTIVE | Employee dashboard | `leave_requests` |
| Leave | Approval | Approve/reject and Attendance effect | ACTIVE-PARTIAL | Admin approvals/Supervisor adapter | Leave owner |
| Work Time | Timesheet | Generate/detail/submit/approve/reopen/export | ACTIVE-PARTIAL | Work Time → Timesheet | `timesheets`, entries/history |
| Work Time | Overtime | Policy/request/action/calculation/lock | ACTIVE-PARTIAL | Work Time → Overtime | Overtime tables |
| Work Time | Kontrol & Audit (Exception Radar) | Read-only blocker projection (`overtime_authorizations`, Attendance, Coverage, SLA) & deep links | ACTIVE-PARTIAL | Work Time → Kontrol & Audit → Exception Radar | `services/work_time_exceptions.py` |
| Work Time | Kontrol & Audit (Audit & Export) | Read-only post-cutoff authority chain, stale snapshot detection & CSV | ACTIVE-PARTIAL | Work Time → Kontrol & Audit → Audit & Export | canonical owner projections |
| Payroll | Payroll lifecycle | Generate/detail/update/approve, CSV and read-only history | ACTIVE-PARTIAL | Payroll → Mulai di sini / Records Existing / Pengaturan Existing | Payroll owner/engine |
| Payroll | Payroll profile | Employee calculation inputs; Save precedes Generate | ACTIVE | Payroll → Setup Payroll → Policy scope Employee / Employee detail | `payroll_employee_profiles` |
| Payroll | PMR Setup | Explicit 16–15 period, Project or selected Employee Policy DRAFT, and Review & Riwayat; Employee earnings editor temporarily hidden while its Compensation API/storage remain available | PROJECT_SETUP / DRAFT; additive Employee policy migration requires explicit installation | Payroll → Setup Payroll | `services/payroll_setup_configuration.py`, `services/payroll_scope.py`, `services/attendance_employee_summary.py`, `migrations/20261026_payroll_employee_policy_revisions.sql`; rates remain Compensation-owned |
| Payroll | Source diagnostic | Canonical readiness and scoped blocker links; no GMI calculation authorization | DIAGNOSTIC_ONLY | Payroll → Sumber Data | `services/payroll_matrix.py` / `services/payroll_readiness.py` |
| Reporting | Basic reports | Summary/attendance/late/absent/calendar | ACTIVE-PARTIAL | Reports | read-only source projections |
| Reporting | Advanced reports | Anomaly, geo, Client, templates, schedules, exports | ACTIVE-PARTIAL/add-on | Reports | reporting helpers/tables |
| Analytics | AI Analysis | Snapshot/ranking/cases/alerts/config/export | ACTIVE-PARTIAL/add-on | AI Analysis | `ai_analysis_*` |
| Calendar | Calendar | Event/task/schedule/note/monitoring/reminder | ACTIVE-PARTIAL/add-on | Calendar | calendar tables |
| Communication | Communication | Chat/thread/announcement/incident/notification | ACTIVE-PARTIAL/add-on | Communication | communication tables |
| Patrol | Guard Tour | Routes/checkpoints/tours/scans/logs | ACTIVE-PARTIAL/add-on | Guard Tour/Employee | `patrol_*` |
| Patrol | Patroli Ops | Operational events/timeline/report | ACTIVE-PARTIAL/add-on | Patroli Ops | patrol event/report tables |
| Approval | Routing | Policy, assignment, delegation, task, SLA, takeover | ACTIVE-PARTIAL/default-off | Admin Approval Routing | `approval_*` and routing services |
| Approval | Supervisor workspace | Inbox/detail/decision/history/summary | ACTIVE-PARTIAL/default-off | `/dashboard/supervisor/approvals` | routing adapters + source owner callbacks |
| Client | Legacy dashboard | Site/Employee/policy/user/attendance/payroll operations | LEGACY/ACTIVE-PARTIAL | `/dashboard/client` | adapters over current owners |
| Mobile | API V1 | Login/refresh/logout/sessions/me/bootstrap/receipt | BACKEND-ONLY/default-off | `/api/v1/mobile` | mobile token/session services |

## 7. Core workflow maps

### 7.1 Employee to Payroll

```text
Admin Add or Import Review approval
  → Employee Draft aggregate (`employees` + child tables)
  → readiness calculation + explicit activation
  → dated Assignment to canonical Client/Site
  → dated `employee_rosters` authoring and publication evidence
  → Employee Attendance event
  → active Attendance calculation
  → Timesheet generation, approval, lock
  → Overtime approval and period lock where applicable
  → Payroll generation with official source `approved_timesheet_and_overtime`
```

Trigger/actor: authorized HR/Admin; capture is performed by Employee; review and approval
depend on permission/route scope. Each stage reads the prior authority and writes only its
own entity. Failure at a stage does not grant the next stage authority.

### 7.2 Employee creation and activation

| Item | Current behavior |
|---|---|
| Trigger | Add Employee form or feature-gated XLSX review approval. |
| Actor | Tenant-scoped admin with Employee add/manage permission. |
| Read | Organization masters, identity uniqueness, import manifest/reference values. |
| Write | Draft Employee aggregate; Import writes staging first, then selected Drafts. |
| Validation | Tenant identity uniqueness, required/critical fields, child contracts. |
| Side effects | No automatic Assignment, Attendance, PKWT, or Payroll; assisted account is separate. |
| End state | Draft until explicit readiness-version activation succeeds. |

### 7.3 Assignment

| Item | Current behavior |
|---|---|
| Trigger | HR Management → Assignment create/edit. |
| Actor | Admin with `manage_assignments`. |
| Read | Eligible Employee, active Site/Client, Position, employment join date. |
| Write | One `assignments` row per Employee; replacement edit ends old history when identity/context/date changes. |
| Validation | Exact tenant, readiness, no active/scheduled overlap, Site relation, optional Position, contained dates. |
| Transaction | Bulk create and replacement edit are atomic. |
| End state | Dated Assignment available to roster/Attendance/PKWT consumers. |

### 7.4 Position synchronization

```text
Employee Edit ─┐
Inline Draft ──┼─→ Position coordinator (`services/position_sync.py`)
Movement ──────┤      → `employee_employments.position_id`
Assignment ────┘      → current active `assignments.position_id`
                         → snapshot labels retained for compatibility/history
```

The last authorized successful write wins. Ended Assignment history is not rewritten.

### 7.5 Roster and publication

Trigger: Daily/Group/Import/Copy/Rotation/Duty Coverage authoring. The authoring path
validates Assignment, Shift ownership, Work Mode, tenant/Site, dates, conflicts, and
version/checksum as applicable. Accepted output writes `employee_rosters`. Finalization
atomically locks eligible rows and creates publication/item evidence; Attendance still
reads the roster row, not the publication as a second schedule.

### 7.6 Attendance to Payroll authority

Employee action → JS Attendance client → `/api/attendance/*` → Assignment/Work Plan
resolver → canonical event writer → `attendance_events` → calculation →
`attendance_calculations` → Timesheet → Overtime → Payroll. Approved Leave and approved
corrections affect their owned boundary. Legacy `attendance` can be preserved/rendered
but cannot authorize official Payroll.

### 7.7 Leave and approval

Employee creates a request, then submits it; cancel remains source-owned. Legacy current
approval or default-off Approval Routing may produce approve/reject decisions, but the
Leave domain remains the status authority. Only approved Leave changes Attendance
eligibility/calculation. When enabled and required, Duty Coverage is linked as a separate
roster workflow, not as a Leave status owner.

### 7.8 Employee lifecycle

Movement and Rehire use request → submit → approve/reject → apply/cancel. Immediate
Employee Exit uses shared compatibility-named `ResignationService`, ends eligible Assignment, writes employment
history, and disables the exact Employee User; Payroll is previewed, not mutated.
Archive is soft and only allowed when dependency checks pass. No Admin Employee hard
delete is exposed.

## 8. UI and navigation map

Action notifications use one shared document-level renderer:
`templates/components/floating_notifications.html`,
`static/css/floating_notifications.css`, and
`static/js/floating_notifications.js`. Flask flash messages are consumed once with
categories and deduplicated after redirects. The fixed stack sits above custom
modals and outside panel layout from the initial server render, including without
JavaScript. With JavaScript, a manual popover also uses the browser top layer;
while a native modal dialog is open, the stack is hosted inside it so the close
controls remain interactive, then returns to the document body when it closes.
Transient dashboard feedback explicitly marked `data-floating-feedback`
is forwarded to that stack while its existing handler, selector, response contract,
and DOM owner stay intact. Contextual help, readiness/publication notices, and field
validation remain owned by their page. Authentication's dedicated form feedback is
a separate existing UI surface.

Success/info cards auto-dismiss after eight seconds; hover, keyboard focus, and a
hidden document pause this timer. Error/warning cards have no stack auto-dismiss.
Existing handlers can still explicitly clear their source and its card. Close
controls, theme tokens, safe text rendering, responsive bounds, and live-region
semantics belong to the shared component. Notifications create no database owner
or cross-page persistence; a consumed Flask flash does not repeat on refresh.

```text
Public
├── Login
├── Tenant registration
├── Password reset
└── Assisted account setup

Platform Owner
├── Owner Console
└── Platform: Overview | Setup | Akun Bisnis | Requests | Onboarding | API Keys | Security

Tenant Console
├── Overview
├── Modules
├── API Keys
├── Security
└── Admin Dashboard

Admin sidebar [permission/module/add-on conditional]
├── Dashboard
├── Organization
│   └── Company | Clients | Sites | Structure
├── HR Management
│   ├── Assignment: Assignment | PKWT
│   ├── Work Rules: Shift | Break Time | Holiday | Employee Capability (halaman legacy Policies dieliminasi, digantikan Employee Capability)
│   ├── Work Schedule: Roster Harian | Roster Group | Daftar Roster | Penggantian*
│   └── Work Time: Timesheet | Overtime | Kontrol & Audit (Exception Radar / Audit & Export)
├── Employee
│   └── List Employee | Add Employee | Movement & Status
├── Bulk Operations: Employee | Assignment | Position | Employment/Status | Roster
├── Calendar*
├── Barcode / QR
├── Attendance: Live Report | Tabel Report | Matriks Periode Gaji | Manual Approval
├── Communication*
├── AI Analysis*
├── Reports*
├── Guard Tour*
├── Patroli Ops*
├── Billing*
├── Contract*
├── Payroll*
└── Settings

Supervisor
└── Approval workspace* (home/list/detail/decision/history/summary)

Employee
├── Dashboard Employee V1 (DSBEV1 mobile-first HRIS ESS frame: Home/Attendance, Requests/Regularization/Reports, Profile/Payslip/ESS, Communication*)
└── Employee V2/Enterprise groups: Home, Attendance, Patrol/Guard Tour, Personal, AI*

Client
└── Legacy single-page dashboard: Site, Employee, Attendance, Policy, Users, Payroll, Patrol
```

`*` means permission, module, add-on, package, or default-off feature gating applies.
The excluded Projects sidebar node is intentionally absent from this tree.

The shared dashboard sidebar uses an 84px desktop collapsed rail with centered
42px square navigation buttons and 25px icons. Collapsed buttons use theme-aware
surfaces, a blue active gradient, and a visible keyboard focus outline without
horizontal hover movement. Expanded navigation and the 72px mobile rail retain
their existing layout; collapse preference remains owned by `static/js/sidebar.js`.

## 9. Page and screen inventory

This table lists operator-visible screens and groups data-only GET endpoints separately.

| Screen/page | URL | Flask endpoint | Template/owner | Roles/scope | Status |
|---|---|---|---|---|---|
| Login | `/` | `index` | `index.html` | Public | ACTIVE |
| Tenant registration | `/tenant/register` | `tenant_register` | `tenant_register.html` | Public | ACTIVE-PARTIAL |
| Reset password | `/reset-password` | `reset_password_page` | `reset_password.html` | Public/token | ACTIVE |
| Account setup | `/account/setup` | `employee_account_onboarding` | `account_onboarding.html` | Setup-pending Employee | ACTIVE |
| Owner Console | `/dashboard/owner`, `/owner/console` | `dashboard_owner` | `dashboard/owner_console.html` | Platform Owner | ACTIVE |
| Platform Overview | `/platform/console`, `/owner/platform` | `platform_console` | `dashboard/platform_console.html` | Platform Owner | ACTIVE |
| Platform Setup | `/platform/setup` | `platform_setup` | `dashboard/platform_setup.html` | Bootstrap Platform Owner | ACTIVE-PARTIAL |
| Platform tenants | `/platform/tenants[/<id>]` | `platform_tenants/detail` | platform tenant templates | Platform Owner | ACTIVE |
| Business account approval center | `/platform/tenant-requests[/<id>]`, `/platform/tenant-requests/access/<id>/decision` | registration/access decision endpoints | request templates | Platform Owner | ACTIVE |
| Tenant access request | `/tenant/access-requests` | `tenant_access_request_create` | tenant onboarding status | Tenant `manage_subscription` | ACTIVE |
| Platform onboarding | `/platform/onboarding[/<id>]` | onboarding endpoints | onboarding templates | Platform Owner | ACTIVE |
| Platform security/API keys | `/platform/security`, `/platform/api-keys` | platform endpoints | platform templates | Platform Owner | ACTIVE-PARTIAL |
| Tenant console | `/tenant/console` | `tenant_console` | `dashboard/tenant_console.html` | Tenant admin permission | ACTIVE |
| Tenant modules/API/security | `/tenant/modules`, `/tenant/api-keys`, `/tenant/security` | tenant endpoints | tenant templates | Tenant admin permission | ACTIVE-PARTIAL |
| Admin Overview | `/dashboard/admin/` | `admin.overview` | `dashboard/admin_overview.html` | Admin `view_overview` | ACTIVE |
| Organization Company | `/admin/organization/company` | `organization.company` | organization dispatch | HR superadmin | ACTIVE |
| Organization Clients | `/admin/organization/clients` | `organization.clients` | `organization/clients/index.html` | Client permissions | ACTIVE |
| Client profile | `/admin/organization/clients/<id>` | `organization.client_profile` | `organization/clients/profile.html` | Exact tenant | ACTIVE |
| Organization Sites | `/admin/organization/locations` | `organization.locations` | `organization/locations/index.html` | Site permission | ACTIVE |
| Organization Structure | `/admin/organization/structure` | `organization.structure` | `organization/structure/index.html` | Employee/structure permissions | ACTIVE |
| Assignment workspace | `/dashboard/admin/assignments` | `admin.assignments` | `dashboard/admin_assignments.html` | `manage_assignments`/PKWT view | ACTIVE |
| PKWT compatibility page | `/dashboard/admin/pkwt` | `admin.pkwt` | `dashboard/admin_pkwt.html` | PKWT permissions | COMPATIBILITY |
| Employee List | `/dashboard/admin/employees` | `admin.employees` | `dashboard/admin_employees.html` | Employee view | ACTIVE |
| Add Employee | `/dashboard/admin/employees/create` | `admin.employees_create_form` | `dashboard/admin_employee_create.html` | Employee add | ACTIVE |
| Employee Detail | `/dashboard/admin/employees/<id>` | `admin.employees_detail` | `dashboard/employees/detail.html` | Exact tenant/view | ACTIVE |
| Update Employee | `/dashboard/admin/employees/<id>?tab=update` | `admin.employees_detail` + `admin.employees_update` | Employee Detail workspace tanpa parent binder tab | Employee action | ACTIVE |
| Edit Employee URL | `/dashboard/admin/employees/<id>/edit` | `admin.employees_edit` | redirect ke Detail tab Update | Employee action | HIDDEN-COMPATIBILITY |
| Movement & Status | `/dashboard/admin/employees/movement-status` | movement page | `dashboard/employees/movement_status.html` | Employee workflow permissions | ACTIVE |
| Employee Import URL | `/dashboard/admin/employees/import` | import workspace | compatibility redirect/template | Import entitlement | COMPATIBILITY |
| Work Rules | `/dashboard/admin/policies` | `admin.policies` | `dashboard/admin_policies.html` | `manage_policies` | ACTIVE; Shift Setup, Break Time, Holiday Calendar (tab Policies dieliminasi, redirect ke Employee Capability) |
| Employee Capability | `/dashboard/admin/employee-capabilities` | `admin.employee_capabilities` | `dashboard/admin_employee_capabilities.html` | `manage_policies` + HR Superadmin | ACTIVE; Work Rules binder tab 04 |
| Work Schedule | `/dashboard/admin/rosters` | `admin.rosters` | `dashboard/admin_rosters.html` | `manage_assignments` | ACTIVE |
| Publication Detail | `/dashboard/admin/rosters/publications/<key>` | publication detail | `dashboard/roster_publication_detail.html` | Scoped roster permission | ACTIVE |
| Attendance | `/dashboard/admin/attendance` | `admin.attendance` | `dashboard/admin_attendance.html` | `view_attendance` | ACTIVE |
| Approvals | `/dashboard/admin/approvals` | `admin.approvals` | `dashboard/admin_approvals.html` | `approve_requests` | ACTIVE |
| Manual attendance | `/dashboard/manual_attendance` | `manual_attendance` | `dashboard/manual_attendance.html` | module/role gated | ACTIVE-PARTIAL |
| Work Time | `/dashboard/admin/timesheets` | `admin.timesheets` | Work Time binder | policy/assignment permission | ACTIVE |
| Overtime alias | `/dashboard/admin/overtime` | `admin.overtime` | Work Time binder redirect/mode | same | ACTIVE |
| Work Time review/reconciliation | `/dashboard/admin/work-time-*` | review/reconciliation | Work Time binder modes | same | ACTIVE-PARTIAL |
| Payroll | `/dashboard/admin/payroll` | `admin.payroll` | `dashboard/admin_payroll.html` | Payroll/module/add-on | ACTIVE-PARTIAL |
| Reports | `/dashboard/admin/reports` | `admin.reports` | `dashboard/admin_reports.html` | Reports/add-on | ACTIVE-PARTIAL |
| Client performance | `/dashboard/admin/reports/client-performance` | client report | `dashboard/client_performance.html` | Reports/add-on | ACTIVE-PARTIAL |
| Calendar | `/dashboard/admin/calendar` | `admin.calendar_page` | `dashboard/admin_calendar.html` | Calendar add-on | ACTIVE-PARTIAL |
| AI Analysis | `/dashboard/admin/ai-analysis` | `admin.ai_analysis` | `dashboard/admin_ai_analysis.html` | AI add-on | ACTIVE-PARTIAL |
| Communication | `/dashboard/admin/communication` | `admin.communication` | `dashboard/communication.html` | listed admin roles/add-on | ACTIVE-PARTIAL |
| Guard Tour | `/dashboard/admin/guard-tour` | `admin.guard_tour` | `dashboard/admin_guard_tour.html` or upgrade | Patrol add-on | ACTIVE-PARTIAL |
| Patroli Ops | `/dashboard/admin/patroli-ops` | `admin.patroli_ops` | `dashboard/admin_patroli_ops.html` or upgrade | Patrol Ops add-on | ACTIVE-PARTIAL |
| Billing | `/dashboard/admin/billing` | `admin.billing` | `dashboard/admin_billing.html` or upgrade | Billing add-on | ACTIVE-PARTIAL |
| Contract | `/dashboard/admin/contract` | `admin.contract` | `dashboard/admin_contract.html` or upgrade | Contract add-on | ACTIVE-PARTIAL |
| Barcode | `/dashboard/admin/qr` | `admin.qr_page` | `dashboard/admin_qr.html` or upgrade | Admin/menu gate | ACTIVE-PARTIAL |
| Settings | `/dashboard/admin/settings` | `admin.settings` | `dashboard/admin_settings.html` | listed admin roles + permissions | ACTIVE |
| Supervisor approvals | `/dashboard/supervisor/approvals` | `supervisor.approval_list` | `dashboard/supervisor_workspace.html` | Supervisor routing permissions/flag | ACTIVE-PARTIAL |
| Danru Shift Swap Approvals | `/dashboard/employee/shift-swap/danru-approvals` | `shift_swap.danru_approvals_view` | `dashboard/employee_shift_swap_danru.html` | Employee with Danru mandate & Site delegation enabled | ACTIVE |
| Dashboard Employee V1 | `/dashboard/pegawai` | `dashboard_employee` | `dashboard/employee.html` + `dashboard/dsbev1/*.html` | Employee | ACTIVE |
| Employee Enterprise/V2 | `/dashboard/pegawai-enterprise...` | enterprise endpoints | V2 group templates/partials | Employee + feature/add-on | ACTIVE-PARTIAL |
| Client dashboard | `/dashboard/client` | `dashboard_client` | `dashboard/client.html` + `client_dashboard.css/js` | Client roles/scopes | ACTIVE-PARTIAL; v2 UI, backend/approval rollout remains gated |

GET endpoints returning JSON, CSV/XLSX, files, partial HTML, or redirect are inventoried
under their route/API family below and are not counted as distinct full screens.

## 10. Modal, dialog, sheet, and inline interaction inventory

| Logical component family | Parent | Trigger/action | Route/API owner | Status |
|---|---|---|---|---|
| Change Password | Admin/Employee shells | account menu; change password | `/api/auth/change_password` | ACTIVE |
| Employee Import | Add Employee | Import button; lazy workspace | Employee import routes/services | ACTIVE-PARTIAL |
| Import approve/reject confirmations | Import Review Buffer | selection actions | candidates approve/reject | ACTIVE |
| Employee NIP generator | Add/Update Employee | generate NIP | `/api/employees/nip/generate` | ACTIVE |
| Employee incomplete detail | Employee List | KPI/details | readiness/detail GET | ACTIVE |
| Employee bulk preview | Employee List | collective action | bulk preview endpoint | ACTIVE |
| Bulk Movement | Employee List | selected Employees | bulk movement batch endpoints | ACTIVE |
| Bulk Employee Exit/Archive | Employee List | preview + typed confirm | bulk lifecycle endpoints | ACTIVE |
| Assisted account issue/reset | Employee List | provision/reset; one-time secret reveal | account batch/reset endpoints | ACTIVE-PARTIAL |
| Employee export picker | Employee List | Export | export CSV/XLSX route | ACTIVE |
| Single Employee Exit form/confirm | Movement & Status | Employee Exit tab | lifecycle service endpoints | ACTIVE |
| Movement/Rehire detail | Movement & Status | row action | workflow detail/action endpoints | ACTIVE |
| Rehire create | Movement & Status | Rehire action | rehire endpoints | ACTIVE |
| Workflow decision confirmation | Movement & Status | submit/approve/reject/apply/cancel | movement/rehire endpoints | ACTIVE |
| Assignment edit | Assignment list | row Edit | assignment update | ACTIVE |
| Client/Site edit | Organization lists | row Edit | organization update routes | ACTIVE |
| Roster import | Work Schedule | Import | roster import/template | ACTIVE |
| Roster edit | Roster lists | row Edit | roster edit | ACTIVE |
| Roster copy target/progress | Daftar Roster | bulk Salin | roster copy | ACTIVE |
| Roster readiness/lock/publication info | Daftar Roster | lock/status icons | lock/publication routes | ACTIVE-PARTIAL |
| Rotation Crew edit/end/generate/bulk | Roster Group | per-row/bulk actions | rotation endpoints | ACTIVE-PARTIAL |
| Scheduled Crew Change/history | Roster Group header | scheduled change/log | scheduled-change endpoints | ACTIVE-PARTIAL |
| Duty Coverage create/action | Penggantian | create/decision/apply/recovery | Duty Coverage routes/service | ACTIVE-PARTIAL |
| Timesheet/Overtime action dialog | Work Time | status action | Timesheet/Overtime APIs | ACTIVE-PARTIAL |
| Payroll detail | Payroll | row/detail action | `/api/payroll/<id>` and actions | ACTIVE-PARTIAL |
| Policy/Shift/Leave/Work Mode dialogs | Work Rules | row edit/info | policy/shift/leave routes | ACTIVE |
| Approval confirmation | Admin Approvals | approve/reject | Attendance/Leave APIs | ACTIVE |
| Supervisor decision | Supervisor workspace | task decision | supervisor decision API | ACTIVE-PARTIAL |
| Calendar event/task/schedule/note/detail | Calendar | add/bulk/click item | Calendar APIs/helpers | ACTIVE-PARTIAL |
| Client dashboard Site/Employee dialogs | Client dashboard | row actions | `/client/*` adapters | LEGACY/ACTIVE-PARTIAL |
| Dashboard Employee V1 help/leave/profile dialogs | Dashboard Employee V1 | contextual actions | Employee/Leave APIs | LEGACY/ACTIVE |
| Employee V2 panic sheet | V2 group shells | floating emergency action | UI projection; no independent domain owner | UI-ONLY/PARTIAL |
| AI Employee detail | AI Analysis | result action | AI analysis detail endpoint | ACTIVE-PARTIAL |
| Subscription expired alert | gated pages | automatic | subscription gate | ACTIVE |

Static count note: 66 dialog definitions include repeated V2 panic sheets and dynamic
per-row modals. The table intentionally reports logical families, not runtime row count.

## 11. Registered route map

### 11.1 Inventory totals

| Blueprint/registration owner | Registered rules | Baseline treatment |
|---|---:|---|
| app/no blueprint | 291 | Included except non-blueprint WIP helpers are not routes. |
| `admin` | 287 | 276 included; 11 Project Workspace rules excluded. |
| `organization` | 39 | Included. |
| `approval_routing_admin` | 8 | Included, default-off behavior. |
| `mobile_api` | 8 | Included as backend-only/default-off. |
| `supervisor_api` | 5 | Included, default-off behavior. |
| `employee_duty_coverage` | 5 | Included, feature-gated. |
| `supervisor` | 4 | Included, feature-gated. |
| attendance regularization approval | 2 | Included, adapter. |
| timesheet period approval | 2 | Included, adapter. |
| **Total** | **651** | **640 baseline + 11 excluded WIP**. |

### 11.2 Baseline route families

Every registered baseline rule belongs to one family below. `{...}` means multiple
concrete action/detail rules registered in `app.url_map`, not an invented wildcard API.

| Methods | URL family | Endpoint/handler family | Domain | Access boundary | Caller/status |
|---|---|---|---|---|---|
| GET/POST | `/`, `/api/auth/{login,signup,forgot,reset_password,change_password}`, `/logout` | app auth handlers | Auth | public/token/authenticated as applicable | Login/account UI; ACTIVE |
| GET/POST | `/account/setup{,/status,/photo,/password}` | onboarding handlers | Auth/Employee | setup-pending session only | Account setup; ACTIVE |
| GET/POST | `/tenant/register`, `/api/tenant/register` | tenant registration | Platform | public + validation/rate controls | Registration; ACTIVE-PARTIAL |
| GET/POST | `/platform/{console,setup,security,tenants,tenant-requests,onboarding,api-keys}/...` | platform handlers | Platform | Platform Owner; factory reset stricter | Platform UI; ACTIVE-PARTIAL |
| GET/POST | `/tenant/{console,modules,api-keys,security,onboarding}/...` | tenant console handlers | Platform | tenant permission + exact scope | Tenant UI; ACTIVE-PARTIAL |
| GET/POST/PUT | `/api/tenant/{company-profile,operational/snapshot}/...` | tenant API handlers | Platform/Organization | tenant/admin permissions | Organization/overview; ACTIVE |
| GET/POST | `/api/{owner,platform,production-hardening}/...` | owner/platform API handlers | Platform | owner/admin permission | Platform/diagnostic UI; ACTIVE-PARTIAL |
| GET/POST/PATCH/DELETE | `/admin/organization/{company,clients,locations,structure}/...` | `organization.*` dispatch routes | Organization | admin, tenant, permission | Organization UI; ACTIVE |
| GET/POST/PATCH/DELETE | `/dashboard/admin/{clients,sites,organization-structure}/...` | admin compatibility routes | Organization | admin enterprise guards | Compatibility consumers; ACTIVE/COMPATIBILITY |
| GET/POST | `/dashboard/admin/employees...` | `admin.employees_*` | Employee | enterprise module + granular permissions | Employee UI; ACTIVE |
| GET/POST/PUT | `/dashboard/admin/employees/<id>/{personal,employment,position,education-experience,payroll-finance,legal-compliance,additional-info,documents,activation-readiness}/...` | Employee aggregate handlers | Employee | exact tenant + view/action permissions | Detail/Edit/inline; ACTIVE |
| GET/POST | `/dashboard/admin/employees/{movements,rehire-requests,reprimands}/...` | workflow handlers | Employee | movement permissions | Movement & Status; ACTIVE |
| GET/POST | `/dashboard/admin/employees/bulk/{preview,movement,lifecycle,account}/...` | bulk handlers | Employee/Auth | dedicated action permissions + idempotency | Employee List; ACTIVE |
| GET/POST | `/dashboard/admin/employees/import/...` | import handlers | Employee | module/add permission + independent entitlement | Import dialog; ACTIVE-PARTIAL |
| GET/POST | `/dashboard/admin/assignments...` | assignment handlers | Assignment | `manage_assignments`, tenant/site scope | Assignment binder; ACTIVE |
| GET/POST/PATCH | `/api/employment-contracts...`, `/api/employees/<id>/employment-contracts...` | PKWT handlers | PKWT | explicit PKWT permissions | PKWT binder; ACTIVE-PARTIAL |
| POST | `/dashboard/admin/employees/<id>/employment/contracts` | generic Employee `EmploymentService.create_contract` | Employee/Employment | Employee action permissions | ACTIVE for generic history; rejects `contract_type=PKWT` so PKWT remains service-owned |
| GET/POST | `/dashboard/admin/policies...` | shift/break/holiday handlers; legacy policy routes redirect to Employee Capability | Work Rules | `manage_policies` | Work Rules; ACTIVE |
| GET/POST | `/dashboard/admin/employee-capabilities`, `/api/admin/employee-capabilities/...` | capability builder/read/write | Work Rules / Employee Capability | HR Superadmin or API actor scope + tenant/resource guard | ACTIVE |
| GET/POST/PUT/PATCH/DELETE | `/api/{break-schedules,holidays}...` | master CRUD | Work Rules | admin role/permission/scope | Work Rules; ACTIVE |
| GET/POST | `/dashboard/admin/rosters...` | roster, group, rotation, coverage handlers | Work Schedule | assignment/coverage permissions + scope | Work Schedule; ACTIVE-PARTIAL |
| GET/POST | `/api/attendance...`, `/dashboard/{admin/,}manual_attendance...` | Attendance handlers | Attendance | Employee self or admin approval/scope | Employee/Admin UI; ACTIVE-PARTIAL |
| GET/POST | `/api/leave...` | Leave handlers | Leave | Employee self or approver | Employee/Admin UI; ACTIVE-PARTIAL |
| GET/POST | `/api/timesheets...`, `/api/overtime...`, `/api/work-time...` | work-time handlers | Timesheet/Overtime | role/permission/tenant scope | Work Time binder; ACTIVE-PARTIAL |
| GET/POST | `/api/payroll...`, `/dashboard/admin/payroll...` | payroll handlers | Payroll | module/add-on + payroll permissions | Payroll UI; ACTIVE-PARTIAL |
| GET/POST | `/api/report...`, `/api/reports...`, `/dashboard/admin/reports...` | reporting handlers | Reporting | report/export permission + scope/add-on | Reports; ACTIVE-PARTIAL |
| GET/POST | `/admin/ai-analysis...`, `/api/admin/ai-analysis...` | shared AI handlers and aliases | Analytics | AI module + audit/security permissions | AI page/API; ACTIVE-PARTIAL |
| GET/POST | `/dashboard/admin/calendar...`, `/api/admin/calendar...` | Calendar handlers | Calendar | Calendar feature + view permission | Calendar; ACTIVE-PARTIAL |
| GET/POST | `/api/{chat,announcement,incident}...`, `/api/admin/notifications...` | communication handlers | Communication | role/add-on/scope | Communication; ACTIVE-PARTIAL |
| GET/POST | `/api/{patrol,patrol_ops,admin/guard_tour,client/patrol,client/patrol_ops}...` | patrol handlers | Patrol | role, Client/Site scope, add-on | Multi-portal; ACTIVE-PARTIAL |
| GET/POST | `/dashboard/supervisor...`, `/api/supervisor...` | supervisor Blueprints | Approval | routing flag + approval permissions | Supervisor UI; ACTIVE-PARTIAL |
| GET/POST | `/dashboard/admin/approval-routing...` | routing admin Blueprint | Approval | `approval.routing.manage` | Admin routing UI; ACTIVE-PARTIAL |
| GET/POST | `/api/admin/{attendance-regularizations,timesheets}/approvals...` | callback adapters | Approval/source domain | approval permissions + source guards | Supervisor/Admin; ACTIVE-PARTIAL |
| GET/POST | `/dashboard/employee/duty-coverage/approvals`, `/api/employee/duty-coverage/approvals...` | employee coverage Blueprint | Duty Coverage | exact linked Employee/session | Employee decision UI; ACTIVE-PARTIAL |
| GET/POST | `/dashboard/client`, `/client/...`, `/api/client/...` | Client adapter handlers | Client Portal | Client role + Client/Site scope | v2 client UI; legacy adapter paths remain ACTIVE-PARTIAL |
| GET | `/dashboard/pegawai...`, `/api/employee/dashboard-v2...` | Employee dashboard handlers | Employee Portal | Employee identity/provisioning + feature gates | Employee UI; ACTIVE-PARTIAL |
| GET/POST | `/api/user/{profile_photo,theme}` | User settings | Auth/Employee | authenticated current user | Employee/global UI; ACTIVE |
| GET/POST | `/dashboard/admin/{settings,billing,contract,qr,communication}...` | admin support handlers | Platform/support domains | admin permission + add-on/module | Admin UI; ACTIVE-PARTIAL |
| GET | `/health`, `/uploads/<path>`, `/api/app/settings-revision`, `/api/v1/attendance` | utility/compatibility | Platform/Attendance | public health or guarded resource/API token | ACTIVE/COMPATIBILITY |
| GET/POST/DELETE | `/api/v1/mobile/...` | `mobile_api.*` | Mobile adapter | `MOBILE_API_ENABLED`, bearer/device/session controls | BACKEND-ONLY/default-off |

## 12. API contract map

| API family | Purpose/input | Output | Domain/service/write | UI caller | Auth scope | Canonical? |
|---|---|---|---|---|---|---|
| `/api/auth/*` | credential and password commands | `{ok,message,next_url}` or validation error | Auth/User/session | login/global dialogs | public/token/current user | YES for browser auth |
| `/api/tenant/*` | registration/profile/snapshot | JSON state | Platform/Organization | tenant onboarding/settings | exact tenant/permission | YES |
| `/admin/organization/*` | form/JSON organization CRUD | HTML redirect or JSON | Organization services/tables | Organization binder | tenant/admin permission | YES; admin duplicates are adapters |
| `/dashboard/admin/employees/*` | aggregate CRUD, workflow, bulk, import | JSON/redirect/files | Employee services/tables | Employee pages/JS | module + granular permission | YES |
| `/dashboard/admin/assignments/*` | candidates/create/update/list actions | JSON/redirect | `AssignmentService` | Assignment page | tenant/Client/Site | YES |
| `/api/employment-contracts*` | PKWT collection/detail/action/document/import preview | contract JSON/file | `PkwtService` | PKWT JS | explicit PKWT permission | YES |
| `/dashboard/admin/employees/<id>/employment/contracts` | generic employment-contract history create | contract JSON | `EmploymentService.create_contract` | Employee Employment tab | Employee action permission | YES for generic history; PKWT input fails closed before write |
| roster admin family | preview/apply/import/copy/lock/rotation/coverage | redirect/JSON/file | roster services; final `employee_rosters` | Work Schedule | tenant/Site + action permission | YES |
| `/api/attendance/*` | readiness/proof/capture/break/manual/correction | state/envelope | Attendance owner/events/calculations | Employee/Admin | self or scoped admin | YES |
| `/api/leave/*` | request/list/status actions | Leave state | Leave owner | Employee/Admin | self/approver | YES |
| `/api/timesheets/*` | generate/read/action/reopen/export | versioned period/entries | Timesheet owner | Work Time | permission/scope | YES |
| `/api/overtime/*` | policy/request/action/lock/coverage | request/calculation/evidence | Overtime owner | Work Time | permission/scope | YES |
| `/api/work-time/*` | read-only exception/reconciliation projection | bounded list/CSV | source-owner joins; no resolver write | Work Time | permission/scope | DERIVED |
| `/api/payroll/*` | profile/generate/list/detail/update/approve | Payroll rows/breakdown | Payroll owner/engine | Payroll/Employee | module + payroll scope | YES |
| `/api/reports*`, `/api/report*` | operational/advanced reports, export/schedule | JSON/CSV | source projections; report metadata | Reports | report permission/add-on | DERIVED |
| AI/Calendar APIs | analysis/config/cases and calendar widgets/actions | JSON/export | their support tables + source projections | AI/Calendar pages | feature + permission | PARTIAL/support domain |
| Communication APIs | chat/thread/announcement/incident/notification | JSON | communication tables | Communication/multi-portal | authenticated scope | YES within support domain |
| Patrol APIs | route/checkpoint/tour/scan/event/report | JSON | Patrol tables | Client/Admin/Employee | assignment/site/add-on | YES within add-on |
| Approval APIs | policies/tasks/inbox/decision/takeover | JSON | Approval Routing + source callbacks | Admin/Supervisor/Employee | default-off + permissions | Adapter; source status remains canonical |
| `/api/v1/mobile/*` | token/session/bootstrap/operation receipt | versioned envelopes | Mobile platform services/tables | external Android client | bearer/device/session; default-off | Auth adapter only |
| `/api/v1/attendance` | tokenized Attendance read integration | JSON | Attendance projection | external API client | API token/rate/scope | COMPATIBILITY integration |

Known duplication is mostly deliberate alias/adapter behavior: AI routes exist at both
`/admin/ai-analysis/*` and `/api/admin/ai-analysis/*`; Organization has extracted
`/admin/organization/*` plus admin compatibility routes; `/dashboard/owner` and
`/owner/console` share one handler; Employee enterprise has multiple redirect/group
routes. Do not remove an alias until consumers and target runtime data are proven.

## 13. Naming map

| Business domain | Module/UI label | Flask/URL | Table/entity | Python authority |
|---|---|---|---|---|
| Customer account boundary | Akun Bisnis | `/tenant`, `/platform/tenants` | `tenants` | platform helpers |
| Organization Structure | Organization | `organization.*`, `/admin/organization` | departments/levels/grades/positions | `services/organization.py` |
| Customer owner | Client | organization clients routes | `clients` | Organization service/legacy helpers |
| Operational location | Site; Project/Branch/Penempatan are aliases | sites/location routes; UI may say Project | `sites` | Site/Organization handlers |
| Person/worker identity | Employee | `admin.employees_*` | `employees` | `services/employee/` |
| Login identity | User/Akun | auth/settings | `users` | Auth/Platform services |
| Employment record | Employment | Employee detail/editor | `employee_employments`, periods/history | Employee services |
| Deployment | Assignment | `admin.assignments` | `assignments` | `AssignmentService` |
| Job identity | Position/Jabatan | structure/Employee/Assignment routes | `positions.id` | Organization + position coordinator |
| Per-day schedule | Roster/Work Schedule | `admin.rosters` | `employee_rosters` | roster functions/services |
| Replacement duty | Penggantian (UI), Duty Coverage (runtime) | roster coverage routes | `duty_coverage_*` | `DutyCoverageService` |
| Time capture | Attendance | `/api/attendance` | events/calculations; legacy `attendance` | Attendance runtime |
| Time review | Work Time | timesheet/overtime/reconciliation routes | `timesheet_*`, `overtime_*` | respective owners |
| Fixed-term contract | PKWT | `/api/employment-contracts` | `employee_contracts` | `PkwtService` |

## 14. Canonical HRIS terminology

| Canonical term | Meaning/owner | Used in | Alias/old term | Avoid using as authority | Status |
|---|---|---|---|---|---|
| Tenant | Internal isolation/customer account identity | schema, services, APIs | Akun Bisnis (UI) | Organization as tenant synonym | ACTIVE |
| Akun Bisnis | Product-facing Tenant label | Indonesian UI | subscription/customer account | renaming `tenant_id` | ACTIVE UI term |
| Organization | Internal company structure domain | Company/Structure UI | Organisasi | Client/Tenant | ACTIVE |
| Employee | Canonical person/worker | HR and downstream IDs | Pegawai (UI language) | User/email as identity | ACTIVE |
| User | Authentication account | login/session/permissions | Akun | Employee legal identity | ACTIVE, optional relation |
| Employment | Employee employment lifecycle/profile | Employee aggregate | work information | Assignment/deployment | ACTIVE |
| Assignment | Dated operational deployment | Client/Site placement | penempatan | mutable Employee placement fields | ACTIVE |
| Client | Commercial/customer owner | Organization/Assignment | customer | Site/Project | ACTIVE |
| Site | Canonical operational location | Assignment, policy, roster, Attendance, PKWT | Branch, Project, Penempatan | legacy branch/project ID as `sites.id` | ACTIVE |
| Position | Canonical job identity `positions.id` | Structure/Employment/Assignment | Jabatan, job title label | free-text label as identity | ACTIVE |
| Department/Organization Unit | Structure node | Organization/Employment | division/department label | Client/Site | ACTIVE |
| Shift | Reusable time/off-day master | Work Rules/Roster | shift pattern entry | dated schedule | ACTIVE |
| Work Mode | Versioned policy selection/snapshot | Work Rules/Roster | ONSITE/MOBILE/HYBRID legacy values | Assignment/Site fallback | ACTIVE-PARTIAL |
| Roster | Dated Employee schedule | Work Schedule | schedule | `employee_schedules` | ACTIVE authority |
| Rotation/Crew | Deterministic roster authoring | Roster Group | Regu/Pola | parallel schedule owner | ACTIVE-PARTIAL |
| Duty Coverage | Replacement duty workflow runtime term | services/schema | Penggantian (UI) | Attendance/Overtime owner | ACTIVE-PARTIAL |
| Attendance Event | Immutable capture fact | Attendance | attendance record | legacy `attendance` as Payroll source | ACTIVE |
| Attendance Calculation | Derived active daily result | downstream time review | processed attendance | raw event as final Payroll input | ACTIVE |
| Regularization | Attendance correction request workflow | Attendance/Supervisor | manual correction | direct event rewrite | ACTIVE-PARTIAL |
| Leave | Absence policy/request authority | Employee/Admin | izin/cuti types | request creation as approved effect | ACTIVE-PARTIAL |
| Timesheet | Reviewed/approved/locked period | Work Time | time review | raw legacy attendance | ACTIVE-PARTIAL |
| Overtime | Policy/request/calculation/locked period | Work Time | lembur | Duty Coverage itself as payment | ACTIVE-PARTIAL |
| Payroll | Final calculation/approval | Payroll | payslip | payroll profile as authority | ACTIVE-PARTIAL |
| Supervisor | Role and optional approval workspace actor | RBAC/Supervisor | Site Supervisor | automatic universal approver | ACTIVE-PARTIAL |
| Manager Operational | Admin role | RBAC | Koordinator (legacy alias) | Project owner | ACTIVE |
| HR Superadmin | Tenant HR administrator | Admin/RBAC | superadmin (legacy alias) | Platform Owner | ACTIVE |
| Client Admin | Client-scoped actor | Client/limited Rotation | PIC Client | tenant-global admin | LEGACY/SCOPED |

## 15. Data/entity authority map

| Business concept | Canonical table/entity | PK/business key | Main relationships | Authority | Legacy/derived/supporting |
|---|---|---|---|---|---|
| Tenant | `tenants` | `id`; slug/company code | users, subscriptions, all tenant data | Platform | client package compatibility tables |
| User/session | `users`, `user_sessions` | `id`; email within scope | tenant, optional Employee provisioning | Auth/Platform | email bridges |
| Employee identity | `employees` | `id`; `employee_number` | tenant, aggregate children | Employee | root compatibility columns |
| Employment | `employee_employments`, periods/history | `id`, `employee_id` | Employee, Position/Unit, manager/supervisor | Employee | display-name snapshots |
| Employee account link | `employee_account_provisionings` | Employee/User relation | Employee + User | Platform/Auth | Assignment user/email bridge |
| Organization Unit | `departments` | `id` | parent Unit, head Employee | Organization | Employment label fallback |
| Job level/grade | `job_levels`, `grades` | `id` | grade → level | Organization | none canonical |
| Position | `positions` | `id` | Unit, level; Employment/Assignment refs | Organization | job-title/name snapshots |
| Client | `clients` | `id` | tenant, Sites | Organization | none |
| Site | `sites` | `id` | tenant, Client | Organization/placement master | `branches`, `projects` compatibility metadata |
| Assignment | `assignments` | `id`, dated Employee context | Employee, Client, Site, optional User | Assignment | `pending_employee_assignments`, profile placement columns |
| PKWT | `employee_contracts` | `id`, contract number | Employee, Employment, contained Assignment | PKWT | email/user must not own identity |
| Shift master | `shifts` | `id`, owner-scoped code | Client/Site/Employee | Shift/Work Rules | legacy ownerless Shift rejected |
| Work Mode policy | `work_mode_policies`, versions | `id`/version | tenant/scope | Work Rules | legacy archive/snapshot adapters |
| Daily schedule | `employee_rosters` | `id`; tenant+Employee+date | Assignment, Site, Shift, policy | Roster | `employee_schedules`, Assignment shift/work-mode fields |
| Publication evidence | `roster_publications`, items | publication key | roster item/checksum | Roster lifecycle evidence | not schedule owner |
| Duty Coverage | `duty_coverage_cases`, events/outbox/security | case key | Leave, Employee, Assignment, roster | Duty Coverage workflow | final schedule remains roster |
| Leave | `leave_requests`, `employee_capability_leave_rules` | `id` | Employee, Assignment, Client/Site | Leave | legacy type labels |
| Attendance proof | `attendance_events` | `id` | Employee, Assignment, Site, publication key | Attendance | `attendance` compatibility |
| Attendance result | `attendance_calculations` | active version | event/Employee/Assignment | Attendance | dry runs |
| Timesheet | `timesheets`, entries, histories | period/version | calculation, Employee, Assignment | Timesheet | none canonical |
| Overtime | policies, requests, calculations, locks | request/period version | Timesheet, coverage evidence | Overtime | none canonical |
| Payroll | `payroll` | `id` | Employee, Client/Site | Payroll | legacy-source rows read-only |
| Payroll input profile | `payroll_employee_profiles` | Employee | Employee/Site | Payroll input only | Employee finance profile is separate HR data |
| Approval routing | `approval_*` | policy/instance/task keys | tenant, actor, source entity | Approval orchestration | source domain status remains owner |
| Reports/analytics | report/AI snapshot tables | row/schedule/template key | canonical source domains | Reporting projection | never fact owner |
| Patrol | `patrol_routes/checkpoints/tours/scans/logs/...` | IDs | Employee, Assignment, Site, Client | Patrol | legacy session/table quirks require care |

Physical schema families not individually shown above include billing/subscription,
API access, security/retention/recovery, communication, Calendar, import staging,
workflow idempotency, migration evidence, and operational snapshots. They support the
mapped owners and do not override this authority table.

## 16. Role and access map

Legend: `G` global owner only, `P` permission/module/scope dependent, `S` self only,
`C` Client/Site scoped, `—` not a normal entry point.

| Feature | Platform Owner | HR Superadmin | Manager Ops | Supervisor | HR Assistant | Client Admin | Other Client | Employee |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Platform tenant lifecycle/setup | G | — | — | — | — | — | — | — |
| Tenant console/settings | P | P | P | P | P | limited | limited | — |
| Organization masters | — | P | P | P | P | C/limited | — | — |
| Employee view/create/actions | — | P | P | P | P | C via legacy portal | — | S/read |
| Assignment/PKWT | — | P | P | P | P | limited Rotation only | — | read projection |
| Work Rules/Roster | — | P | P | P | P | C Rotation allowlist | — | read projection |
| Duty Coverage | — | P | P | P | P | — | — | linked decision |
| Attendance capture | — | — | — | — | — | — | — | S |
| Attendance review/approval | — | P | P | P | P | C/read | C/read | S/read |
| Leave request | — | — | — | — | — | — | — | S |
| Leave/approval routing | — | P | P | P | P | — | — | linked/self |
| Timesheet/Overtime | — | P | P | P | P | C/read where enabled | — | S/read |
| Payroll | — | P | P | P | P | C if enabled | — | S/read |
| Reporting/AI/Calendar | global overview only | P | P | P | P | C/limited | C/limited | own projections |
| Patrol/Communication | — | P | P | P | P | C | C | S |

Actual access is the intersection of role, `role_permissions`, tenant role policy,
tenant module/package/add-on, resource scope (`user_scopes`, Client/Site bindings),
onboarding gate, active identity, and route-specific guards. Sidebar visibility alone
does not grant access. `hr_superadmin` bypasses the admin Blueprint permission lookup
but remains subject to tenant/module/onboarding and explicit route guards. Platform
Owner is not a tenant-admin shortcut.

## 17. Existing multi-entrypoint map

The product defines three peer working methods: **Global** module pages, **Project
Workspace** for a Site context, and **Matriks Sheet** (Bulk Operations) for matrix/cohort editing.
Bulk has its own Features submenu entry and is an orchestration surface with no new
business-data owner. It must not be nested in Employee, HR Management or Project
Workspace; Project content must not embed it or add contextual Bulk shortcuts. The
common application sidebar remains shared. A Bulk Site filter bounds canonical
Assignment-derived scope only. Each method converges on the existing domain writer,
validation, permission and persisted projection. Project implementation coverage
retains the WIP exclusion stated above; this is not a claim of feature parity.

Current Bulk field and workflow boundaries are recorded in the
[Employee contract](05-MODULES/employee.md#bulk-operations-as-an-independent-working-method)
and [Bulk readiness matrix](06-EXECUTION/active-roadmaps/bulk-operations-workspace.md#current-field-readiness-and-expansion-boundary).

| Business command | Entry points | Endpoint/service convergence | DB write/authority | Classification |
|---|---|---|---|---|
| Position assignment | Employee Edit, Draft inline, Movement, Assignment Create/Edit | shared position coordinator | Employment + current Assignment; `positions.id` | SAFE MULTI-ENTRY; last write wins |
| Employee Exit | Movement & Status single, Employee List bulk | shared compatibility-named `ResignationService`; caller owns transaction | classified lifecycle/history + Assignment/account effects | SAFE MULTI-ENTRY |
| Employee Archive | single/bulk List actions | `EmployeeArchiveService` | soft archive, children retained | SAFE MULTI-ENTRY |
| Employee account provisioning/reset | List single/bulk actions, first-login setup | Platform/Auth services | User/provisioning/session tables | SAFE MULTI-ENTRY with one-time-secret boundary |
| Employee create | Add form, Import Review promotion, Client legacy create | Import uses `EmployeeCreateCoordinator`; Admin single create and Client create use the direct root helper followed by different post-write flows | Employee aggregate | MULTI-ENTRY; DUPLICATE LOGIC; Client parity risk |
| Assignment | Assignment workspace; Movement may trigger deployment effect | Assignment service remains owner | `assignments` | SAFE OWNER, adapter-dependent |
| Roster authoring | Daily, bulk, import, copy, Rotation, Duty Coverage | distinct validators converge on `employee_rosters` | same canonical roster | MULTI-ENTRY BUT DUPLICATE-LOGIC RISK |
| Leave decision | Legacy Admin approval, Supervisor routing adapter | callback returns to Leave owner | `leave_requests` | SAFE if default-off adapter contract preserved |
| Attendance regularization | Attendance UI/Admin, Supervisor routing adapter | Attendance callback owner | correction request/history | SAFE if source revision/CAS preserved |
| Timesheet/Overtime decisions | Work Time UI, Supervisor routing adapters | source-owner callbacks | source domain tables | SAFE if routing remains orchestration only |
| Organization CRUD | extracted `/admin/organization/*`, admin compatibility paths | dispatch/coordinator overlap | same masters | MULTI-ENTRY; compatibility duplication risk |
| AI Analysis | `/admin/ai-analysis/*`, `/api/admin/ai-analysis/*` | same handlers | same analysis tables | SAFE ALIAS, consumer audit needed before removal |
| Employee dashboard | Dashboard Employee V1 (`/dashboard/pegawai`), enterprise/V2 aliases/group routes | shared identity/projection helpers | mostly reads; self-service APIs own writes | AMBIGUOUS presentation, canonical data intact |
| Client dashboard | legacy Client adapters and modern Admin domain screens | Site/policy/user paths reuse shared helpers; Employee profile update preserves lifecycle status and legacy delete fails closed | canonical tables plus legacy code | CONTAINED LEGACY; create/profile validation parity remains a P2 concern |

Excluded Project Workspace entrypoints are not included here.

## 18. Frontend-to-backend traceability

| Flow | UI/JS | HTTP → endpoint | Service/query | Tables | Response/UI/reload | Status |
|---|---|---|---|---|---|---|
| Employee create | `admin_employee_create.html`, Employee form scripts | POST Employee create route | Employee create/core services | Employee aggregate | redirect/detail hydration from aggregate | CONNECTED by code/tests |
| Import promotion | import dialog + `employee_import_phase10.js` | import upload/validate/candidate approve | parser/buffer/approval/commit services | import staging → Employee aggregate | buffer status and Draft list after reload | CONNECTED, rollout partial |
| Draft activation | List row actions + Employee JS | readiness GET → activation POST with version | readiness/core service | Employee/Employment/history | actions disappear; active after reload | CONNECTED |
| Assignment create | `admin_assignments.html` local JS | POST `/dashboard/admin/assignments/create` | `_create_assignments_bulk_with_log` → `AssignmentService.create_assignment` per Employee in one transaction | `assignments` | alerts/list redirect/reload | CONNECTED |
| Position update | Edit/inline/Movement/Assignment | PUT Employee position or owning command | `services/position_sync.py` | Employment + active Assignment | Detail/V2 reads canonical IDs/labels | CONNECTED |
| Daily roster | `admin_rosters.html` + roster JS | preview/apply/save routes | daily/bulk roster helpers | `employee_rosters` | scoped list and reload | CONNECTED |
| Roster publication | lock modal/status button | POST lock; GET detail/export | publication helpers | roster + publication/items | lock icon/detail/checksum after reload | CONNECTED, physical Attendance proof partial |
| Duty Coverage | `_duty_coverage_workspace.html`, `duty_coverage_phase6.js` | case/candidate/decision/apply/recovery routes | `DutyCoverageService` | coverage tables + final roster | case state/list/reload | CONNECTED, feature/rollout partial |
| Attendance capture | Employee/V2 Attendance JS | proof/readiness/checkin/checkout/break APIs | Work Plan + Attendance writer | events + calculations + compatibility row | Employee state/Admin KPI reload | CONNECTED locally, device proof partial |
| Leave | Employee dashboard/V2 | create/submit/cancel; approve/reject | Leave helpers/routing adapter | `leave_requests` | self/admin status reload | CONNECTED |
| Timesheet | `admin_timesheet_overtime.html` + JS | generate/detail/action/reopen/export | Timesheet owner | timesheet tables | binder list/detail/status reload | CONNECTED locally |
| Overtime | same binder/JS | request/policy/action/period routes | Overtime owner | overtime tables | allowed actions/history reload | CONNECTED locally |
| Payroll | `admin_payroll.html` scripts | latest-input/generate/detail/update/approve | `payroll_engine.py` + owner helpers | Payroll/profile + upstream locks | detail modal/list/reload | CONNECTED locally; production policy/cutover partial |
| Organization Position | `organization_structure.js` | structure CRUD endpoints | Organization services | units/levels/grades/positions | refreshed table/chart | CONNECTED |
| Supervisor decision | `supervisor_workspace.js` | supervisor detail/decision API | approval adapter + source callback | approval + source table | inbox/history refresh | CONNECTED, default-off |

“Connected” here means the code path and existing focused evidence reach persistence;
it is not a new browser/UAT claim from this audit.

## 19. Maturity map

| Domain | UI | Backend | DB | Workflow | Role access | Integration | Overall |
|---|---|---|---|---|---|---|---|
| Auth/Account | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL |
| SaaS Platform | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL |
| Organization | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL-PARTIAL |
| Employee | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL with known historical FK debt | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL |
| Assignment | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL |
| PKWT | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL-PARTIAL |
| Shift/Roster | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL — MANUAL OPERATOR UAT PENDING |
| Duty Coverage | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL |
| Attendance | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL — MANUAL DEVICE UAT PENDING |
| Leave | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL |
| Timesheet/Overtime | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL |
| Payroll | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL — OPERATOR/POLICY ACCEPTANCE PENDING |
| Reporting/AI/Calendar | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL |
| Communication/Patrol | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL |
| Approval Routing | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL | FUNCTIONAL-PARTIAL | FUNCTIONAL-PARTIAL/default-off |
| Client Portal | LEGACY | FUNCTIONAL-PARTIAL | shared canonical DB | FUNCTIONAL-PARTIAL | scoped | lifecycle mutations fail closed | LEGACY/CONTAINED |
| Mobile API | no in-repo Android UI | FUNCTIONAL | FUNCTIONAL | EARLY | FUNCTIONAL | not enabled externally | BACKEND-ONLY/default-off |

No baseline domain is labelled production-ready solely from code. Repeated gaps are
physical-device proof, operator UAT/sign-off, hosted schedulers/workers, PostgreSQL
equivalence, external rollout, and unresolved historical Employee-child FK debt.

## 20. Feature completeness matrix

| Feature | Exists | Wired | Operational evidence | Production-ready conclusion |
|---|---:|---:|---:|---|
| Login/browser session | Yes | Yes | Local/runtime behavior | Not re-certified by this audit |
| Employee aggregate CRUD | Yes | Yes | Broad automated/browser evidence | UAT/data-debt caveats remain |
| Employee XLSX import v5 | Yes | Yes | Local synthetic/rehearsal | No; cross-editor/target sign-off pending |
| Assignment bulk + replacement edit | Yes | Yes | Local and deployed schema evidence | Operator UAT still noted |
| Position multi-entry sync | Yes | Yes | Regression evidence | Monitor duplicate entrypoints |
| PKWT lifecycle | Yes | Yes | Service/API regression | External operations partial |
| Daily/Group/Rotation roster | Yes | Yes | Local/deployment evidence | Two-actor/external pilot gaps |
| Roster publication | Yes | Yes | Target publication evidence | Physical check-in proof pending |
| Duty Coverage | Yes | Yes | Local controlled evidence | External rollout/sign-off pending |
| Attendance GPS/QR/Selfie | Yes | Yes in code | Local browser evidence | Physical-device/target proof pending |
| Leave | Yes | Yes | Automated lifecycle evidence | Operational rollout not globally proven |
| Timesheet/Overtime | Yes | Yes | Local chain/recovery evidence | External owner sign-off pending |
| Payroll official source | Yes | Yes | Local chain/reconciliation | Policy/cutover approval pending |
| Reporting/AI/Calendar | Yes | Mostly | Focused tests/routes | Add-on and parity dependent |
| Patrol/Communication | Yes | Mostly | Focused tests/routes | Device/add-on rollout dependent |
| Approval Routing | Yes | Yes | Local staged evidence | Default-off; no tenant rollout |
| Client Portal | Yes | Partly | Existing runtime/tests | Dangerous lifecycle/delete writers fenced; broader profile/create parity remains |
| Mobile API V1 | Yes | Backend only | Backend tests/device-client evidence elsewhere | Disabled; no live endpoint acceptance |

## 21. Legacy, compatibility, duplication, and dead-path evidence

| Path/entity | Classification | Evidence/current treatment |
|---|---|---|
| `attendance` table | COMPATIBILITY | Preserved/projected; not official Payroll authority. |
| `employee_schedules` | LEGACY/SUPPORTING | Not rendered as canonical personal schedule; roster is authority. |
| `branches`, `projects` IDs | COMPATIBILITY | Metadata only; not numerically interchangeable with `sites.id`. |
| Employee root placement/profile columns | COMPATIBILITY | Current operational placement resolves via Assignment. |
| `assignments.employee_user_id` and email lookup | COMPATIBILITY | Optional account bridge; Employee ID is canonical. |
| Assignment Shift/Work Mode fields | DEPRECATED | Must not resolve daily schedule; Roster-only runtime. |
| `pending_employee_assignments` | COMPATIBILITY | Bridge/history surface; not current Assignment owner. |
| `work_mode_legacy_archives` and old values | COMPATIBILITY/LEGACY | Audit/rollback evidence only; strict resolver does not revive owner. |
| PKWT `/dashboard/admin/pkwt` | COMPATIBILITY | Canonical navigation is Assignment binder; API/service remains separate. |
| Work Time `/timesheet-overtime` and mode aliases | COMPATIBILITY | Canonical binder uses Timesheet/Overtime modes. |
| Roster legacy tabs/request fields | COMPATIBILITY | Redirected/normalized; `assignment_ids` deprecated in favor of Employee IDs. |
| AI dual URL namespaces | COMPATIBILITY ALIAS | Same handlers exposed under old/new prefixes. |
| Admin Organization duplicate route surfaces | COMPATIBILITY | Extracted Blueprint plus admin adapter; removal requires caller audit. |
| Employee enterprise route aliases | COMPATIBILITY | Multiple group/deep-link routes feed shared V2 projections. |
| Client dashboard CRUD | LEGACY/CONTAINED | Still callable. Site/policy/user paths reuse shared helpers; Employee profile update cannot change lifecycle status and legacy Employee delete returns without domain mutation. |
| Generic Employee contract writer | CONTAINED | Generic history remains active, but `contract_type=PKWT` is rejected before write and must use `services/pkwt.py`. |
| Tenant wipe routes | DEPRECATED/CONTAINED | Routes remain guarded but mutation is disabled. |
| Legacy Payroll source rows/actions | LEGACY READ-ONLY | Canonical writer rejects legacy payroll generation/update paths. |
| Ownerless tenant Shift | DEPRECATED | Migration/runtime require explicit owner evidence. |
| Demo bootstrap/seed paths | INACTIVE BY DEFAULT | Environment-controlled; not baseline business data. |
| Placeholder/add-on upgrade views | PLACEHOLDER/GATE | A route can exist while UI returns upgrade prompt. |
The superseded Employee parent-binder template was removed after focused static
reference analysis confirmed it had no render/include/extends consumer. Other ambiguous
surfaces remain classified as compatibility or unknown.

## 22. Documentation drift evidence at audit snapshot

| Document | Statement | Actual code/current evidence | Drift |
|---|---|---|---|
| `docs/00-CURRENT_STATE.md` | Project Workspace is listed as an active current concern. | This baseline explicitly excludes it; 11 registered Project routes and related code are WIP. | Scope/authority conflict for the next documentation cleanup. |
| `docs/03-MODULE_STATUS.md` and module index | Project Workspace appears beside baseline modules. | User-directed baseline firewall excludes it. | Needs hierarchy/status treatment, not deletion in this task. |
| `docs/00-CURRENT_STATE.md` | Assignment Position is required. | `admin_assignments.html` has no `required`; Assignment service/doc allow fallback to each Employee Position or empty. | CONFIRMED stale statement. |
| `docs/03-MODULE_STATUS.md` | Assignment Position selection is required. | Same optional runtime contract as above. | CONFIRMED stale statement. |
| `docs/00-CURRENT_STATE.md` | Default Employee Import download is v4. | `EMPLOYEE_IMPORT_V5_CONTRACT` and canonical Employee doc define v5 default. | CONFIRMED stale statement. |
| `docs/05-MODULES/employee.md` | Temporary credential is 8 characters. | `TEMPORARY_CREDENTIAL_LENGTH = 8`. | CURRENT; conflicts with Current State below. |
| `docs/00-CURRENT_STATE.md` | Temporary credential is 16 characters. | `services/account_provisioning.py` generates exactly 8. | CONFIRMED stale statement. |
| `docs/05-MODULES/saas-platform.md` | “Belum ada Supervisor endpoint/UI/redirect” in Phase 3 paragraph. | Registered supervisor page/API Blueprints and Phase 6/7 text later in same document exist. | CONFIRMED internally stale sentence. |
| `docs/00-CURRENT_STATE.md` | Platform factory reset described as local/not deployed. | Code exists; checkout alone cannot prove current external deployment. | UNVERIFIED externally, not a code contradiction. |
| Canonical module docs | Most modules use `PARTIAL`. | Runtime is broad but external/UAT/rollout gaps recur. | CONSISTENT and appropriately conservative. |
| ADR-003/004/005 | Site, roster, and Attendance→Payroll ownership contracts. | Code/schema/tests preserve the mapped chains. | CONSISTENT. |
| Employee/Platform docs | Historical 878 Employee-child FK violations and recovery hold. | No mutation was performed; this audit used disposable schema only. | Historical evidence; external/current data count not reverified. |
| Five Roster evidence records under `docs/07-EVIDENCE/regression-reports/` dated 2026-09-06/08 | Frontmatter uses `EVIDENCE`, `COMPLETE`, or `COMPLETE_LOCAL` as `status`. | `scripts/validate_docs.py` accepts only ACTIVE/DRAFT/IN_REVIEW/SUPERSEDED/DEPRECATED/HISTORICAL/ARCHIVED. | CONFIRMED metadata-governance drift; exact files are listed in Verification below. |

The confirmed documentation findings above were the inputs to the 2026-09-09
Documentation Consolidation & Legacy MD Cleanup. Their resolution is recorded in the
documentation-audit evidence directory; the table is retained as pre-cleanup evidence.

## 23. Deployment and runtime map

| Concern | Current repository evidence |
|---|---|
| Flask entrypoint | `app:create_app()`; local `__main__` starts Flask dev server. |
| Local default | `0.0.0.0:5000`; `FLASK_DEV_HOST`/`FLASK_DEV_PORT` override. |
| Container runtime | `Dockerfile`: Python 3.11 slim, Gunicorn, `0.0.0.0:5010`, exposed 5010. |
| Deployment script | `deploy.sh`, pulls `origin/main`, builds immutable commit image, runs container `hris-saas`. |
| Host bind | `127.0.0.1:5010:5010`; reverse proxy is external to this repository. |
| Public health target | `https://app.feira.my.id/` in `deploy.sh`. |
| Persistent data | Host `/opt/hris-saas-data` mounted to `/data`; database `/data/presensi.db`, uploads `/data/uploads`, backups `/data/backups`. |
| Local database | `PRESENSI_DB_PATH` or repository `presensi.db`; SQLite is verified locally. |
| PostgreSQL | Configuration detection exists; production equivalence/cutover is not proven by this checkout. |
| Required secret | `FLASK_SECRET`; no value is recorded here. |
| Important gates | Tenant modules/packages/add-ons, `ENABLE_SEED_DATA`, `MOBILE_API_ENABLED`, Employee Import, Duty Coverage, Approval Routing, publication and payroll cutover settings. |
| Recovery | Deployment creates SQLite backup and checks integrity/FK delta; application rollback does not automatically restore DB. |
| Image boundary | `.dockerignore` excludes environment, DB, upload, backup, test, and docs from the image according to canonical Platform docs. |

No production host was contacted and no credential/environment value was read into this
document.

## 24. Source-of-truth summary

| Concern | Current source of truth |
|---|---|
| Tenant/account boundary | `tenants.id`; product UI label Akun Bisnis |
| Authentication | `users` + database-backed session/provisioning state |
| Employee | `employees.id`; `employee_number` business identity; Employee aggregate/history services |
| Employment | `employee_employments` + periods/history |
| Position | `positions.id`, synchronized to current Employment and active Assignment |
| Organization Unit | `departments.id` (UI/domain name Organization Unit) |
| Client | `clients.id` |
| Operational location | `sites.id`; Site = Branch = Project = Penempatan only as aliases |
| Assignment | dated `assignments` keyed to canonical Employee |
| PKWT | `employee_contracts.employee_id`, contained in Employment/Assignment period |
| Shift master | explicitly scoped `shifts` row |
| Work Mode | versioned `work_mode_policies`/versions, snapshotted into roster context |
| Daily schedule | `employee_rosters` |
| Publication proof | `roster_publications` + items; evidence, not schedule owner |
| Attendance fact | immutable `attendance_events` |
| Attendance result | active `attendance_calculations` |
| Leave | `leave_requests` and Leave policy state |
| Timesheet | approved/locked `timesheets` + entries/version history |
| Overtime | approved request/calculation plus active period lock |
| Payroll | `payroll` generated from approved Timesheet and Overtime authority |
| Permission | role permissions + tenant policy + module/package/add-on + resource scope + route guard |
| Approval | `approval_*` orchestrates; each source domain retains final status authority |
| Reports | read-only projection of each canonical source domain |
| Project Workspace | EXCLUDED WIP — not part of this baseline |

## 25. Current application master map

```text
HRIS-SAAS
│
├── AUTHENTICATION & ACCOUNT [ACTIVE]
│   ├── Login/session/password [ACTIVE]
│   └── Assisted first-login setup [ACTIVE]
│
├── SAAS PLATFORM [ACTIVE-PARTIAL]
│   ├── Tenant/Akun Bisnis, package, subscription, modules [ACTIVE-PARTIAL]
│   ├── Roles, permissions, scopes, API keys, audit/security [ACTIVE-PARTIAL]
│   ├── Tenant wipe [DEPRECATED/CONTAINED]
│   ├── Factory reset [IMPLEMENTED; external deployment unverified]
│   └── Mobile API V1 [BACKEND-ONLY/DEFAULT-OFF]
│
├── ORGANIZATION [ACTIVE-PARTIAL]
│   ├── Company Profile [ACTIVE]
│   ├── Client [ACTIVE]
│   ├── Site [ACTIVE/CANONICAL LOCATION]
│   └── Unit → Level/Grade → Position [ACTIVE]
│
├── EMPLOYEE [FUNCTIONAL]
│   ├── Directory/Add/Detail/Edit [ACTIVE]
│   ├── Readiness/Activation [ACTIVE]
│   ├── Import Review → Draft [ACTIVE-PARTIAL/FEATURE-GATED]
│   ├── Movement/Reprimand/Employee Exit/Rehire [ACTIVE]
│   ├── Soft Archive [ACTIVE]
│   └── Account Provisioning [ACTIVE-PARTIAL]
│
├── ASSIGNMENT [FUNCTIONAL] & PKWT [ACTIVE-PARTIAL]
│   ├── Dated Assignment → Client + Site [FUNCTIONAL/CANONICAL]
│   └── PKWT contract lifecycle/document [ACTIVE-PARTIAL]
│
├── WORK RULES [ACTIVE-PARTIAL] & WORK SCHEDULE [FUNCTIONAL; OPERATOR UAT PENDING]
│   ├── Attendance/Leave/Break/Holiday policies [ACTIVE]
│   ├── Shift master + Work Mode policy [ACTIVE-PARTIAL]
│   ├── Roster Harian/Group/List [ACTIVE]
│   ├── Rotation/Crew/Scheduled Change [ACTIVE-PARTIAL]
│   ├── Publication evidence [ACTIVE-PARTIAL]
│   └── Duty Coverage/Penggantian [ACTIVE-PARTIAL/FEATURE-GATED]
│
├── ATTENDANCE & LEAVE [FUNCTIONAL; DEVICE UAT PENDING]
│   ├── Proof/Readiness/Check-in/out/Break [FUNCTIONAL; DEVICE UAT PENDING]
│   ├── Event → Calculation [CANONICAL]
│   ├── Manual/Regularization/Forensic [FUNCTIONAL]
│   └── Leave Request/Approval [FUNCTIONAL]
│
├── WORK TIME & PAYROLL [FUNCTIONAL; PAYROLL ACCEPTANCE PENDING]
│   ├── Timesheet [FUNCTIONAL]
│   ├── Overtime [FUNCTIONAL]
│   ├── Exception/Reconciliation projections [ACTIVE-PARTIAL]
│   └── Payroll [FUNCTIONAL; OPERATOR/POLICY ACCEPTANCE PENDING]
│
├── REPORTING & OPERATIONS [ACTIVE-PARTIAL]
│   ├── Basic/Advanced Reports [ACTIVE-PARTIAL]
│   ├── AI Analysis [ACTIVE-PARTIAL/ADD-ON]
│   ├── Calendar [ACTIVE-PARTIAL/ADD-ON]
│   ├── Communication [ACTIVE-PARTIAL/ADD-ON]
│   └── Guard Tour/Patroli Ops [ACTIVE-PARTIAL/ADD-ON]
│
├── APPROVAL & SUPERVISOR [ACTIVE-PARTIAL/DEFAULT-OFF]
│   └── Routing/Delegation/SLA/Inbox/Adapters
│
├── CLIENT PORTAL [LEGACY/ACTIVE-PARTIAL]
│
└── PROJECT WORKFORCE / PROJECT WORKSPACE [EXCLUDED WIP]
```

## 26. Critical ambiguities and risks

1. **Historical Employee-child integrity:** canonical documentation records 878 FK
   violations/811 orphan rows, but this audit did not access or mutate the operational
   database. Recovery remains a separately authorized data-owner decision.
2. **Client Portal convergence:** dangerous Employee lifecycle and delete mutations now
   fail closed. Legacy create/profile writers still need parity checks during functional
   certification because they do not share every modern Admin validation boundary.
3. **Roster multi-writer complexity:** all writers converge on `employee_rosters`, but
   validation is distributed across a very large `app.py` plus extracted services.
4. **External readiness:** physical Attendance devices, hosted workers/schedulers,
   PostgreSQL behavior, add-on rollout, and several operator sign-offs are not repository-
   local facts.
5. **Documentation authority:** the 2026-09-09 consolidation corrected the confirmed
   current-state/module-index drift. Long phase records remain non-authoritative evidence
   and must still be read narrowly.
6. **Route scale:** 640 baseline URL rules and compatibility aliases make removal based on
   naming alone unsafe; consumer tests and real access logs are required before retirement.
7. **Employee template cleanup:** the superseded parent-binder template was removed
   after its zero-consumer status was reconfirmed by the template-integrity gate.

## 27. Verification record

| Check | Result | Interpretation |
|---|---|---|
| `create_app()` with disposable SQLite and all relevant default-off switches | PASS | 651 registered rules; no operational DB used. |
| Disposable schema inventory | PASS | 185 non-internal tables initialized and inspected. |
| New map metadata/link governance | PASS | Repository validator reports no violation attributed to this file after metadata correction. |
| `git diff --check` | PASS | No whitespace/patch-format errors. |
| `tests/test_jinja_template_integrity.py` | PASS | Superseded zero-consumer Employee binder removed; no orphan template remains. |
| `tests/test_validate_docs.py` / `scripts/validate_docs.py` | Pre-cleanup: 1 FAIL / 5 violations | The five invalid evidence statuses were cleanup inputs and were normalized to `HISTORICAL` on 2026-09-09. |

No unexplained audit-induced failure remained at the baseline checkpoint. Cleanup
verification is recorded separately so this map does not overwrite the original audit
boundary.

## 28. Baseline conclusion

The current HRIS is a broad, functionally certified Flask/SQLite application with strong
canonical ownership decisions around Employee, Assignment, Site, Roster, Attendance,
Timesheet/Overtime, and Payroll. Core software certification passed on 2026-09-09;
remaining manual/device/operator qualifiers and non-core `PARTIAL` statuses reflect
external acceptance gaps rather than absent core wiring. The largest consolidation risks are
the monolithic route surface, compatibility adapters, legacy Client portal, and documents
whose phase narrative has outlived current implementation.

This file was used as the evidence baseline for the separately authorized 2026-09-09
Documentation Consolidation & Legacy MD Cleanup. The map remains the current application
baseline; cleanup actions and their verification live in documentation-audit evidence.
