---
title: Bulk Operations Workspace Blueprint and Active Roadmap
document_type: execution
status: ACTIVE
module: cross-domain-operations
concern: bulk-operations-workspace
owner: platform-operations
last_verified: 2026-09-27
verified_against_commit: worktree
supersedes: []
code_references:
  - templates/dashboard/base.html
  - templates/dashboard/_hr_management_sidebar_children.html
  - tests/test_sidebar_browser.py
  - tests/test_project_workspace.py
  - app.py
  - services/employee/
  - services/employee/bulk_operations_workspace.py
  - services/assignment.py
  - services/assignment_bulk.py
  - services/organization.py
  - templates/dashboard/admin_employees.html
  - templates/dashboard/admin_bulk_operations.html
  - static/js/bulk_operations_workspace.js
  - static/js/bulk_operations_workspace_batch2.js
  - static/js/bulk_operations_workspace_batch3.js
  - static/js/employee_bulk_phase_h.js
  - migrations/
  - tests/
  - tests/test_bulk_operations_workspace_batch3.py
  - docs/07-EVIDENCE/bulk-operations/20260926-batch3-scheduling-control.md
---

# Bulk Operations Workspace — Blueprint and Active Roadmap

Status: **ACTIVE — Batches 1–3 locally implemented and verified; operator UAT and release remain separate gates.**
The guarded workspace now provides the Employee uniform-size slice plus contextual
Assignment, Position, Employment/Status, and Roster commands.

This document translates the approved product direction into a repository-aware design.
It is an orchestration workspace, not a new business-domain owner. Runtime code, schema,
migrations, tests, accepted ADRs, and canonical module documents remain higher authority
than this proposal.

## 1. Product decision

Bulk Operations is the third independent HRIS working method, alongside **Global**
module pages and **Project Workspace**. Operators choose a working method suited to
their task; each method uses the same canonical domain services, business validation,
permissions, and persisted records. Employee is one supported Bulk domain, not the
workspace's navigation parent. This decision does not promote Project WIP to a
completed or production-certified capability.

Project Workspace must not contain a Bulk Operations menu, tab, embedded matrix,
contextual shortcut, or Project-specific Bulk route/writer. The shared application
sidebar remains available when viewing a Project; that is navigation between working
methods, not a Project-owned Bulk feature. Existing native Assignment and Scheduling
commands remain owned by their domains. A Site filter in Bulk only bounds the cohort
using canonical `sites.id` and dated Assignment; it does not embed Bulk in Project.

Keep the existing **List Employee** as the directory and command center for search,
filtering, review, export, individual actions, and existing selection actions. Keep its
`Ringkas` and `Satu Baris` modes as display modes. Do not turn `Satu Baris` into a
spreadsheet editor.

Add **Bulk Operations / Operasi Massal** as a separate workspace. The workspace may
show an `Employee Index` or `Employee Grid` context, but that term does not create a new
Employee source of truth and must not be confused with a database index.

Entry points:

```text
List Employee
  -> Buka Operasi Massal
  -> Bulk Operations, domain=Employee, current filter/scope preserved

Application sidebar → Features (Bulk Operations, Calendar, Reports)
  -> Bulk Operations
  -> Employee | Assignment | Position | Employment | Roster
```

The workspace has its own `bulk_operations` active navigation state and one Features
sidebar child link. It must not also appear in Employee or HR Management submenus. Calendar
visibility must not control Bulk visibility. Existing Employee entitlement, role/view
guards, and per-command permissions still apply; relocating navigation grants no new
access. A contextual link from List Employee preserves its filter/scope. The existing
`/dashboard/admin/employees` route, bookmarks, filters, row menus, import entry, and individual edit flows remain
available.

The independent sidebar and Project separation are locally implemented. Scope and
verification are recorded in the [2026-09-27 entrypoint evidence](../../07-EVIDENCE/bulk-operations/20260927-independent-entrypoint.md).
This checkpoint does not expand the existing editable-field whitelist.

## 2. Goals

- Reduce repetitive work for 500–1,000+ employee cohorts.
- Offer two coordinated operation styles: contextual spreadsheet editing and explicit
  bulk commands such as “set Site for selected employees”.
- Preserve one canonical domain service, one business rule, and one persistence owner
  per field/domain.
- Stage changes before persistence and provide validation, diff review, conflict
  detection, audit, and deterministic reload behavior.
- Reuse existing List Employee filtering, tenant scope, permissions, master lookups,
  batch coordination, and audit patterns where they are compatible.
- Keep Excel Import as the existing create-only/import-review path.

## 3. Non-goals and hard boundaries

This workspace must not:

- create a duplicate Employee, Assignment, Position, Roster, Attendance, Payroll, or
  reference-master table;
- write directly to domain tables from browser JavaScript or a generic SQL helper;
- replace Employee Edit, Assignment, Movement, Roster, or Excel Import;
- make active Employee Position changes bypass Movement/Employment/Position coordination;
- treat `employees.site_id`, legacy branch/project IDs, or Work Information project text
  as operational Assignment authority;
- make Attendance, Timesheet, Overtime, or Payroll freely spreadsheet-editable;
- infer or create Client, Site, Position, Shift, or Employment Status masters from
  pasted text;
- silently overwrite a record changed after workspace load;
- promise a 1,000-row limit for every operation. Lifecycle, account, and other high
  blast-radius commands retain their own bounded limits.

The Employee historical child-FK debt remains a separate data-owner concern. Bulk
Operations must not use normal editing as an implicit repair path.

## 4. Canonical ownership matrix

| Workspace context | Display/read source | Write owner | Canonical rule |
|---|---|---|---|
| Employee profile | Employee Directory aggregate | `services/employee/` and shared Employee form/service | Internal identity is `employees.id`; sensitive fields remain permission-aware. |
| Employment/status | Employee employment/readiness/lifecycle services | Employee service, Movement, or lifecycle owner | Activation, exit, archive, and effective-date transitions are explicit workflows. |
| Assignment/Deployment | Effective Assignment projection | `services/assignment.py` | `assignments.employee_id` and `assignments.site_id` are canonical; Client remains separate. |
| Position/Organization | Organization Structure masters | `services/organization.py` plus Position coordinator | `positions.id` is the single Position identity across Employment and active Assignment. |
| Roster/Schedule | Roster matrix/list | Existing Roster writer/workflow | `employee_rosters` is the only dated schedule authority. |
| Attendance/Payroll | Read-only operational context if needed | Existing Attendance-to-Payroll chain | No generic spreadsheet writer is introduced. |
| Import | Existing Import workspace | Employee Import services | XLSX remains create-only, review-buffered, and Draft-oriented. |
| Batch coordination | Scope, staging, preview, conflict, audit evidence | Bulk orchestration layer | Coordination persistence is evidence/control state, never domain truth. |

For operational placement, `Site = Branch = Project = Penempatan` and `site_id` is the
only new canonical location identity. Legacy names are labels or compatibility aliases.

## 5. Workspace structure

The workspace uses one shell and contextual grids. It does not render one mega-grid with
all domains and all fields editable at once.

The current implementation keeps the Employee selection matrix visible across domain
tabs, with compact non-wrapping rows and frozen identity columns. Uniform columns are
editable only on Employee; other tabs expose read-only context plus their own command
form. The current behavior is documented in the
[canonical Employee module](../../05-MODULES/employee.md#bulk-operations-workspace--employee-batch-1).
The compact matrix and workflow regression results are recorded in the
[2026-09-27 evidence](../../07-EVIDENCE/bulk-operations/20260927-compact-matrix.md).

```text
Bulk Operations
├── Scope toolbar
│   ├── tenant/actor scope (server-enforced)
│   ├── search and saved filter/view (later, if feasible)
│   ├── selected count / selected filtered result count
│   └── Load / Refresh / Discard changes
├── Domain binder
│   ├── Employee
│   ├── Assignment / Deployment
│   ├── Position / Organization
│   ├── Employment / Status
│   └── Roster / Schedule
├── Contextual grid
│   ├── server-side rows or virtualization
│   ├── reference labels with canonical IDs in payloads
│   ├── locked/read-only cells where a workflow is required
│   └── dirty, invalid, warning, conflict, and unchanged states
└── Staging and review panel
    ├── validation summary
    ├── before/after diff
    ├── conflict list
    ├── Apply Changes
    └── batch result and audit link
```

The proposed page shape is:

```text
GET /dashboard/admin/bulk-operations?domain=employee
```

The exact Flask endpoint and API naming must follow the existing admin blueprint
convention during Phase 0. Logical API actions are `load`, `preview`, `apply`, and
`batch detail`; none may become a direct table-update shortcut.

When opened from List Employee, the workspace receives the current filter/scope and
shows a clear scope summary, for example `Project A · Active · 137 Employee`. A large
selection must be represented by a server-validated scope token or equivalent digest,
not by keeping hundreds of DOM checkbox values as the authority.

## 6. Operation contract

Every operation follows this lifecycle:

```text
LOAD SCOPE
  -> EDIT CELLS / CONFIGURE BULK COMMAND
  -> STAGING CHANGES
  -> VALIDATE REFERENCES, PERMISSION, BUSINESS RULES
  -> REVIEW DIFF AND WARNINGS
  -> RECHECK VERSION/CONFLICT
  -> APPLY THROUGH CANONICAL SERVICE
  -> AUDIT BATCH AND RESULT
  -> RELOAD CANONICAL PROJECTION
```

### 6.1 Spreadsheet editing

Spreadsheet editing is allowed only for a field whitelist frozen per domain. The first
slice must begin with low-risk Employee fields that already have a safe canonical
service contract. Identity, login, lifecycle, placement, Position, schedule, and
transactional fields are not generic cells.

Cells submit canonical IDs for reference fields and display labels only for humans.
Pasting a name that does not resolve to an active tenant-scoped master is `INVALID`; it
never creates a master implicitly.

Required interaction targets are Tab/Shift+Tab, Enter, copy/paste, multi-cell paste,
fill-down, discard, and dirty-state indication. The implementation may ship these in
small compatible increments, but each increment must preserve staging and review.

### 6.2 Bulk commands

Bulk commands are the preferred path for high-volume domain changes:

```text
selected employees
  -> choose operation
  -> provide one contextual command (for example Site + effective date)
  -> preview per-row result
  -> apply one logical batch
```

The backend may process internal chunks for memory and transaction limits, but the
operator sees one batch ID and a complete result. The operation contract must state
whether the canonical service supports all-or-none semantics. If it cannot, the result
must expose explicit per-row outcomes and must not claim atomicity.

## 7. Field safety classification

| Class | Examples | UI behavior |
|---|---|---|
| Safe candidate | Low-risk Employee profile fields confirmed by Employee service audit | May become staged editable cells after writer, patch/clear, permission, conflict and regression contracts are proven. No repeated product approval is needed within the agreed scope. |
| Domain command | Site, Client, Assignment dates/status, Position, Employment status | Locked cells plus contextual bulk command; canonical service preview/apply required. |
| Workflow-only | Activation, Employee Exit, Archive, Rehire, Movement approval, account provisioning | Existing dedicated workflow/action only; no generic cell edit. |
| Schedule-only | Shift/day/work mode/roster dates | Roster workspace and writer only; existing roster precedence/publication guards remain. |
| Forbidden generic edit | Attendance facts, Timesheet, Overtime, Payroll results, audit history | Not offered as spreadsheet fields. |

Position is especially constrained: Draft Employee correction may use the existing
Employee Position flow, while an operational Employee change uses the canonical Position coordinator for
immediate correction, or Movement for its dated/approval workflow. The draft-only
restriction belongs to the inline-placement endpoint, not every Position entry point.
Preserve ended Assignment history in both paths.

### Current field readiness and expansion boundary

| Fields / input | Read source and write owner | Current interaction and validation |
|---|---|---|
| `shirt_size`, `pants_size`, `jacket_size`, `shoe_size`, `helmet_size` | `employee_additional_profiles`; `AdditionalInfoService.update_profile` | Editable cells, multi-cell paste and fill across selection; optional trimmed text up to 50 characters, explicit null clears. Employee view/manage, tenant scope and full-profile fingerprint are rechecked. |
| Employee name, NIP | Employee directory identity projection | Read-only identifiers; changes require identity/login-aware Employee services. |
| Department/Position labels | Employment/Organization projection | Read-only matrix context; Position command uses tenant-scoped `positions.id`, validates Department relation and creates Movement Drafts for operational Employee. |
| Site/Client, Assignment dates and optional Position | Effective Assignment projection; `AssignmentService` | Reference selectors and dated command preview/apply; tenant, Client/Site relation, readiness, overlap and replacement history checks. |
| Employment/status and effective date | Employment/lifecycle owner; `EmployeeBulkMovementCoordinator` | Contextual command creates Drafts; submit/approval/apply remain explicit. |
| Roster date, Shift and schedule inputs | Native Roster preview/apply writer | Contextual command; preserve eligibility, precedence, existing locks/publications and downstream guards. |
| Personal/contact, physical measurements, notes | Personal/Additional profile services | Expansion candidates, not exposed as editable cells by this navigation change. Personal clear semantics and sensitive-field/read contracts must be resolved; the current batch operation/schema only permits `employee.uniform.update`. |
| Lifecycle, accounts, medical/financial, documents and repeatable collections | Their canonical domain owners | Dedicated workflow or restricted forms; no generic spreadsheet update. |
| Attendance facts, Timesheet, Overtime, Payroll results and audit history | ADR-005 and domain owners | No generic editable cells. |

Field expansion proceeds by a bounded service-backed slice. Add read projection,
explicit field/type/clear contract, server validation, staging/diff, canonical writer,
audit/conflict/retry handling, and disposable API/browser/reload tests together. A
service accepting a field in an individual form is not sufficient evidence that the
existing uniform-only batch operation can safely accept it. Keep readiness gaps in
this table instead of unlocking fields solely in JavaScript.

## 8. Scope, permission, and concurrency

- Tenant, Client Admin, Supervisor, Site, and Employee scope are enforced server-side
  on load, preview, and apply. UI filtering is never the only security boundary.
- Domain permission remains required. A future bulk-specific permission may add a
  blast-radius gate, but it cannot replace `manage_employees`, Assignment, Organization,
  Roster, or other domain authority.
- `Select all filtered` is a scope operation, not a browser shortcut. The server
  re-evaluates the filter, actor scope, row count, and eligibility at preview/apply.
- Each staged row carries an expected version or equivalent `updated_at` fingerprint.
  Apply fails closed for changed rows with a visible `CONFLICT` result.
- Preview tokens are short-lived, actor/tenant/scope/payload-bound, and one-time or
  idempotent according to the existing batch pattern.
- Repeated apply with the same request key returns the prior batch result and cannot
  duplicate Assignment, Position, Roster, or lifecycle records.
- Undo is not part of the first release. Audit data should retain enough before/after
  evidence for a separately approved future reversal workflow.

## 9. Performance contract

- Use server-side filtering, deterministic sort, bounded page size, and row virtualization
  or incremental loading for large scopes.
- Load reference masters in one tenant-scoped payload per context; do not issue one
  request per row or render hundreds of heavyweight dropdowns.
- Debounce search and keep filter changes independent from create/apply actions.
- Use a compact payload containing row identity, displayed values, version, and allowed
  fields. Do not send entire Employee aggregates for every grid cell.
- Keep high-risk command limits explicit. Safe master/operational edits may target a
  larger cohort after load/performance evidence, but 500–1,000 is a capacity target,
  not an unconditional business limit.

## 10. Audit contract

Each applied logical batch records, at minimum:

```text
batch_id
tenant_id
actor_user_id
domain
operation
scope/filter digest
selected and affected counts
created/previewed/applied timestamps
request/idempotency key
before and after values per changed field
effective date where relevant
warnings, conflicts, and failure outcomes
source = bulk_workspace
```

Existing Employee batch persistence and audit hooks should be reused where their
contract fits. A new generic coordination table is permitted only after Phase 0 proves
that extension/reuse would weaken existing invariants. It must remain additive control
state and must never become an alternative domain projection.

## 11. Delivery roadmap

Delivery is grouped into three work batches. A phase is complete only when its exit
criteria and critical data-integrity checks pass; a phase is not declared complete from
static selectors or a rendered mock alone.

### Phase 0 — Audit, contract freeze, and implementation slice selection

**Status: COMPLETE — 2026-09-25 (audit and design only).**

[Phase 0 evidence](../../07-EVIDENCE/bulk-operations/20260925-phase0-audit.md)
records source findings and verification. The frozen implementation contract is in
section 14 below. No new runtime is available.

- Trace List Employee filter/query/pagination/selection and preserve its route contract.
- Inventory reusable Employee batch coordinators, Assignment service, Position
  coordinator, Roster writer, permissions, audit hooks, and reference lookups.
- Define the first safe Employee field whitelist and classify every proposed field as
  cell-editable, command-only, workflow-only, schedule-only, or forbidden.
- Decide whether existing Employee batch tables can be reused or extended without
  cross-domain leakage; do not add schema during this audit.
- Freeze page/API naming, scope-token strategy, version fingerprint, batch limits,
  status vocabulary, and error/result contract.
- Map all navigation and `url_for` consumers before adding the workspace link.

**Exit gate:** blueprint reviewed against runtime code/schema/tests; no duplicate domain
owner; field and permission matrix documented within existing authority; disposable test strategy identified.

## Batch 1 — Core Bulk Engine

### Phase 1 — Workspace foundation

**Status: COMPLETE — 2026-09-26 (local).**

[Batch 1 evidence](../../07-EVIDENCE/bulk-operations/20260926-batch1-core-engine.md)
records route, scope, UI, and regression verification.

- Add the permission-aware workspace route and navigation/link from List Employee.
- Build the shell, domain binder, scope summary, filter handoff, load/refresh/discard
  states, empty/error states, and responsive desktop-first table container.
- Reuse Employee Directory query/filter/tenant scope; do not duplicate a directory
  query solely for the workspace.
- Add server-side pagination/virtualization foundation and selection scope semantics.
- Keep `List Employee`, `Ringkas`, `Satu Baris`, Import, and existing row actions intact.

**Exit gate:** hard reload preserves valid domain/scope, unauthorized tenant/site data is
not returned, List Employee has no regression, and the workspace has no write path yet.

### Phase 2 — Spreadsheet and staging engine

**Status: COMPLETE — 2026-09-26 (local).**

- Implement a client staging model separate from canonical row data.
- Add dirty-cell state, keyboard navigation, copy/paste parsing, multi-cell paste,
  fill-down, discard, and bounded row loading.
- Add reference lookup cache and invalid/unknown reference presentation.
- Add `LOAD -> EDIT -> STAGED` summary with changed-field count and unsaved navigation
  protection.
- Define payload digest and expected row version without persisting anything yet unless
  the selected staging design requires resumability.

**Exit gate:** edits do not write on cell blur; discard restores loaded values; paste
cannot bypass field whitelist; malformed/reference-invalid values are visible and do
not reach a domain writer.

### Phase 3 — Employee basic bulk vertical slice

**Status: COMPLETE — 2026-09-26 (local).**

- Implement one narrow Employee field set through the canonical Employee service.
- Add Employee preview with valid/warning/invalid outcomes and before/after diff.
- Add batch apply, actor/tenant checks, version recheck, idempotency, audit source
  `bulk_workspace`, and canonical reload.
- Reuse existing Employee batch coordination where compatible; do not loop hundreds of
  browser requests over single-row endpoints.
- Keep status, activation, exit, archive, account provisioning, Assignment, Position,
  Roster, Attendance, Timesheet, Overtime, and Payroll outside this generic slice.

**Exit gate:** disposable database proves no partial write on the supported atomic path,
stale row conflict is visible, replay is idempotent, tenant scope holds, and the
existing Employee Edit/List/Import paths still work.

## Batch 2 — Outsourcing Operations

[Batch 2 evidence](../../07-EVIDENCE/bulk-operations/20260926-batch2-outsourcing-operations.md)
records service, API, browser, atomicity, workflow-boundary, and regression verification.

### Phase 4 — Assignment / Deployment bulk command

**Status: COMPLETE — 2026-09-26 (local).**

- Add contextual Assignment grid/command with canonical `employee_id`, Client, Site,
  optional Position, effective start/end, and status rules.
- Treat Site/Branch/Project/Penempatan as the same `sites.id`; Client remains separate.
- Preview readiness, overlap, effective-date, Site ownership, and scope outcomes per
  Employee, then apply through `AssignmentService`.
- Preserve existing Assignment history and atomic replacement semantics.

**Exit gate:** bulk create/replacement has no duplicate active Assignment or overlap,
all target Site/Client relations are tenant-safe, Position synchronization remains
canonical, and Assignment list/Edit still reloads the result.

### Phase 5 — Position / Organization bulk command

**Status: COMPLETE — 2026-09-26 (local).**

- Resolve Position by canonical tenant-scoped `positions.id`.
- Provide Department/Position dependency validation using active Organization masters.
- Route operational changes through Position coordinator/Movement rules, not direct
  `position_name`, `job_title`, or `employee_employments` updates.
- Keep Draft-only inline correction behavior distinct from active Employee changes.

**Exit gate:** Position identity is synchronized where the canonical coordinator requires
it, ended Assignment labels remain historical, cross-tenant/inactive Position is blocked,
and each operation preserves its existing immediate-correction or Movement workflow contract.

### Phase 6 — Employment / status bulk command

**Status: COMPLETE — 2026-09-26 (local).**

- Support only employment attributes and effective-date transitions already supported
  by the Employee service contract.
- Keep activation, Employee Exit, Archive, Rehire, Movement approval, and account
  provisioning as dedicated existing workflows.
- Preview downstream impact and readiness blockers before apply.
- Ensure future/effective-dated operations do not silently rewrite current lifecycle
  state or Assignment history.

**Exit gate:** lifecycle/readiness invariants, concurrency guards, history, and explicit
  activation boundaries remain intact; no Assignment, Attendance, or Payroll side effect
  occurs unless the canonical workflow explicitly owns it.

## Batch 3 — Scheduling and Control

### Phase 7 — Roster bulk workspace

**Status: COMPLETE — 2026-09-26 (local).**

- Add contextual Roster grid for Employee/date/Shift/work mode within Site scope.
- Use existing roster preview/apply writers and `employee_rosters` as the final target.
- Respect existing roster precedence, publication/lock, idempotency, overnight, and
  consumed-Attendance guards.
- Do not let Assignment, Shift master, Rotation/Crew, or workspace staging become a
  second dated schedule authority.

**Exit gate:** accepted result is visible in the existing Roster UI and Attendance
  resolver, existing/final/publication protections hold, and no silent overwrite occurs.

### Phase 8 — Conflict, permission, and audit hardening

**Status: COMPLETE — 2026-09-26 (local).**

- Verify domain-specific permissions for HR Admin, Supervisor, Client Admin, and Site
  scope at load, preview, and apply.
- Exercise stale version, duplicate request, expired preview, changed reference master,
  partial canonical failure, and retry paths.
- Add batch detail/history and PII-safe audit presentation.
- Verify no endpoint, template, JavaScript module, or service is orphaned or a hidden
  direct-update path.

**Exit gate:** authorization, tenant isolation, conflict handling, idempotency, audit
completeness, and recovery behavior pass targeted tests on disposable resources.

### Phase 9 — UX, performance, and release gate

**Status: COMPLETE LOCAL — 2026-09-26. Manual HR operator UAT and release remain pending.**

- Tune server-side query, virtualization/incremental loading, reference caching, and
  batch chunking against representative 500–1,000 employee fixtures.
- Complete loading, empty, invalid, warning, conflict, success, retry, discard, and
  hard-reload states across desktop and usable mobile fallback.
- Add accessibility checks for keyboard grid navigation, focus restoration, labels,
  dialogs, and non-color status indicators.
- Run dependency-aware targeted verification and manual HR operator UAT.
- Update canonical Employee/Assignment/Organization/Shift documentation only after
  runtime behavior is proven; keep this execution document as evidence/history after
  completion.

**Exit gate:** critical data-integrity and domain tests pass, representative performance
is acceptable, manual UAT has an owner record, unresolved P0/P1 defects are absent, and
release/deployment gates remain separate from local implementation.

## 12. Verification policy

For each phase, run the smallest meaningful set that proves its risk boundary:

1. syntax/import and route/template checks;
2. targeted service/API tests for the changed domain;
3. disposable database integrity, tenant-isolation, version/conflict, and idempotency
   checks where applicable;
4. browser smoke for the changed user flow;
5. downstream smoke for Assignment → Roster → Attendance where those writers change.

The full legacy suite is not required after every phase. It remains required when shared
infrastructure or cross-domain contracts change, or at the final release gate when the
dependency surface justifies it. An unexplained integrity, permission, silent-overwrite,
or canonical-flow failure blocks completion regardless of deadline.

## 13. Phase 0 checkpoint and remaining implementation risks

Phase 0 is complete as an audit/design checkpoint; section 14 records the frozen initial
contract. Batches 1–3 are implemented locally, with their final runtime checkpoints in
sections 15–17. The selection path is measured against a 1,000-Employee disposable
fixture; the Roster command retains its native 100-Employee safety ceiling. Supervisor,
Client Admin, and other unresolved scoped roles remain fail closed. Production migration,
deployment, real-data validation, and manual HR operator UAT remain separate operations.

## 14. Phase 0 frozen implementation contract

These are design decisions for subsequent implementation, not new runtime behavior.

### First Employee slice

Operation `employee.uniform.update` edits only `shirt_size`, `pants_size`, `jacket_size`,
`shoe_size`, and `helmet_size` through `AdditionalInfoService.update_profile`.
These are useful for outsourcing equipment preparation and avoid identity/login and
lifecycle coupling. The validator currently accepts trimmed optional text; do not
invent a size master or impose an unapproved size enum.

- Missing patch key means unchanged; explicit null or cleared cell means clear that
  optional size. Blank pasted cells require an explicit skip/clear choice in review.
- Reject every unknown field, duplicate Employee patch, and non-text/non-null value.
- Server reads the raw current additional profile, merges only allowed patch keys,
  and submits the complete merged payload to the service in the same transaction.
  Its existing full-replacement semantics otherwise erase unrelated fields.
- Never round-trip masked values such as `[restricted]`. Uneditable fields remain
  server-side and are preserved, including internal notes and measurements.
- The grid returns identity labels plus these five values; it does not expose the full
  additional/medical profile. NIP/name are read-only row identity.
- Personal contact/demographic fields are deferred: PersonalProfileService uses
  COALESCE updates and defaults nationality; it is not a generic clear-capable patch.
- Work email/name/NIP/phone, employment dates/status, financial and medical fields,
  repeated collections, documents, and references remain excluded from this slice.
  Assignment/Position/Employment/Roster use their domain commands in later batches.

### Read and permission contract

Reuse `EmployeeDirectoryService.search` and `EmployeeCore7Repository.search_directory`.
Extend the shared query boundary with explicit authorized scope before COUNT, ORDER,
LIMIT, or selection materialization; do not copy the directory SQL into another owner.
The current List route post-filters Client Admin rows by email after pagination, so
calling the service alone does not reproduce a safe Client/Site access boundary.

Require an authenticated actor, explicit resolved tenant, domain entitlement and view
permission for every read; mutation additionally requires existing Employee manage
permission. Never accept tenant authority from JSON. Check physical Employee tenant,
non-archived state, and authorized Employee IDs even for roles that the legacy checker
calls global. No new role grant or broad permission is introduced.

Client/Supervisor access must intersect the actor's canonical allowed Site/Client scope
with dated Assignment Employee IDs before reading data. Where an existing role/route
has no authorized bulk access or reliable scope resolver, deny access; do not infer a
new grant from a role label. Phase 1 tests must prove scoped count, rows, selection,
preview, apply, and batch-detail isolation before exposing that role.

Preserve existing filters: q, status, department_id, position_id, job_level_id,
certificate_type_id, site_id, assignment_id, join_from/to, profile_completeness,
account_registration, contract_expiry_days, compliance_expiry_days. Sort allowlist:
name, employee_number, status, created_at; use Employee ID as deterministic tie-break.
Unknown domain/filter/sort input is rejected or explicitly normalized, never interpreted
as SQL. Page default 25/max 100; handoff does not inherit the directory page number.

### Implemented Batch 1 route/API names

All paths below are under `/dashboard/admin` and use admin blueprint guards, session
CSRF on POST, and JSON error responses for APIs:

| Method/path | Endpoint | Purpose |
|---|---|---|
| GET `/bulk-operations` | `admin.bulk_operations` | Shell, domain allowlist; Employee only in Batch 1 |
| GET `/bulk-operations/employee/rows` | `admin.bulk_operations_employee_rows` | Scoped filter/pagination and row versions |
| POST `/bulk-operations/employee/selection` | `admin.bulk_operations_employee_selection` | Freeze explicit IDs or all-filtered cohort |
| POST `/bulk-operations/employee/preview` | `admin.bulk_operations_employee_preview` | Validate patches; persist immutable batch review |
| POST `/bulk-operations/employee/apply` | `admin.bulk_operations_employee_apply` | Token + idempotency key; atomic service apply |
| GET `/bulk-operations/batches/<batch_id>` | `admin.bulk_operations_batch_detail` | Actor/tenant/domain-scoped receipt/history |

Navigation insertion points: `templates/dashboard/base.html` Features submenu alongside
Calendar and Reports, and `templates/dashboard/admin_employees.html` contextual toolbar.
No Bulk link belongs in Employee/HR Management submenu partials or Project content.
Preserve existing Employee links in the header/shared create form, pagination/export
and post-action redirects.
Register endpoint permission and module guards explicitly; shell visibility is not API
access. Use Project style tokens, binder, responsive table and focus patterns.

### Selection and clipboard contract

A selection token binds actor, tenant, domain, normalized filter/sort, ordered Employee
IDs, count, expiry and schema version. Maximum 1,000 selected IDs initially; above this
return a narrowing-filter error, never silently truncate. Token uses a separate signing
salt and 30-minute TTL; it carries no profile values. Recheck scope on every request.
New matches after selection are not silently added. Removed/ineligible selected rows
block preview/apply rather than shrinking the cohort without review.

Paste maps to a frozen ordered list of visible loaded Employee IDs and field keys.
Sorting/filter changes invalidate that paste context. Never paste blindly into unloaded
pages or hidden columns. Offer bulk fill for the full frozen selection independently.
Changes are memory-only before preview; refresh/navigation warns about discard. No PII
or unsaved data is persisted in browser localStorage.

### Persistence and transaction decision

Reuse existing coordinators for their existing Movement/lifecycle/account actions and
Roster batches. Do not repurpose `employee_bulk_batches`: its CHECK permits only
MOVEMENT/RESIGN/ARCHIVE/ACCOUNT_PROVISION, its items have a Movement FK, and account/
lifecycle tables reference them. Extending it requires rebuilding a shared SQLite
constraint and expanding unrelated consumer contracts.

For new workspace profile commands, plan additive `bulk_operation_batches`,
`bulk_operation_items`, and `bulk_operation_events` in Phase 3, with tenant/actor,
operation allowlist, scope/payload digest, token hash, expiry, idempotency-key hash,
expected row versions, permitted diffs, results and audit. These store control/evidence
only. No new Employee table. Phase 1–2 need no migration. Roster later links its native
receipt rather than cloning its execution lifecycle. Migration rehearsal remains required.

Initial apply is all-or-none for at most 1,000 selected Employee IDs and 5,000 edited
cells. Treat these as conservative implementation ceilings, not measured throughput.
Benchmark before enabling the ceiling; return an explicit limit error if it must be
lowered. No per-chunk commits or partial success in Batch 1. Query chunks may stay below
SQLite bind limits within one transaction. Existing Movement 50 and lifecycle 20 limits
remain unchanged.

Preview does not write domain data. Apply uses caller-owned `BEGIN IMMEDIATE`, rechecks
permission/scope/version/validation, calls the canonical service, writes batch result
and sanitized audit on the same connection, then commits. An error rolls back all domain
changes and completion evidence; failure metadata may be recorded separately afterwards.
Do not copy existing post-commit audit hooks as proof of atomic audit.

### Conflict, result and audit contract

Row version is a server-generated content fingerprint over Employee identity/tenant/
archive state, existence/id and raw full additional-profile values/updated_at. A signed
load token binds that version to actor/tenant/row. It must include preserved fields, so
concurrent changes to internal notes also invalidate the merge. Timestamp alone is
insufficient because existing timestamps have second resolution. Recompute under the
write transaction. Include relevant Assignment scope state for scoped actors.

Preview binds exact normalized patch + original row versions + selection. Changed row,
reference or scope requires a fresh review, never last-write-wins on a stale batch.
The same idempotency key and digest returns the prior receipt; a different payload
with that key is a conflict. On network uncertainty, fetch receipt before retry.

Batch states: PREVIEWED, EXECUTING, COMPLETED, FAILED, STALE, EXPIRED.
Row review: VALID, WARNING, INVALID, CONFLICT, UNCHANGED. Warnings must be acknowledged;
invalid/conflict blocks the whole apply. Counts distinguish employees from cells.
JSON envelope: `ok`, `data` or `error {code,message,details}`; errors carry row ID and
field only when authorized. HTTP 400 malformed/unknown field, 403 forbidden, 404 missing
or inaccessible resource, 409 stale/replay conflict, 422 domain validation, 413 payload
limit, 500 unexpected rollback. No partial-success response in Batch 1.

Audit includes permitted before/after size diffs, actor, tenant, batch, counts, operation,
request digest and `source=bulk_workspace`. Do not store full raw profile or restricted
notes in workspace audit. Legacy service hooks may emit a full profile: project/redact
these before persistence. Batch receipt access rechecks authority and never exposes tokens.

### Verification and phase ordering amendment

Tenant scope, permission, atomic audit, idempotency and conflict prevention are mandatory
in Phases 1–3; Phase 8 broadens adversarial coverage rather than adding first protection.
No new runtime test is claimed by Phase 0. Subsequent gates must cover missing profile,
merge preservation, explicit clear, same-second conflict, scope revocation, filter count,
unknown fields, retry, rollback including audit failure, hard reload and clipboard IDs.
Use tmp_path/in-memory SQLite fixtures with seed/demo/external jobs disabled; never use
operational DB credentials. Run focused domain/API/browser checks per batch, not repeated
full-suite runs. Position/Assignment/Roster dependency tests run when their adapters change.

## 15. Batch 1 implementation checkpoint

Phases 1–3 implement only `employee.uniform.update` for `shirt_size`, `pants_size`,
`jacket_size`, `shoe_size`, and `helmet_size`. The workspace uses the existing Employee
Directory repository for normalized filters and pagination, returns a server-generated
content fingerprint per row, and keeps edits only in browser memory until preview.

`bulk_operation_batches`, `bulk_operation_items`, and `bulk_operation_events` contain
control and evidence state. Apply runs under caller-owned `BEGIN IMMEDIATE`, rechecks
actor, tenant, selection scope, expiry, and every row fingerprint, merges the five-field
patch into the full raw additional profile on the server, then calls
`AdditionalInfoService.update_profile`. Batch completion and the sanitized
`source=bulk_workspace` audit are written in the same transaction. Any unexpected
writer failure rolls back every Employee and audit write.

Initial role scope is deliberately limited to `hr_superadmin`, `manager_operational`,
and `admin_asistent` with effective Employee permissions and explicit tenant context.
Supervisor and other scoped roles fail closed until their Employee/Site resolver is
proven against pre-pagination scope. Existing List Employee, Import, Movement,
Lifecycle, Assignment, Position, Roster, and downstream owners remain unchanged.

## 16. Batch 2 implementation checkpoint

Phases 4–6 add contextual commands to the existing shell while retaining the frozen
Employee selection and filter contract. Assignment commands are capped at 100 Employee,
carry Client plus canonical Site, optional Position, effective dates, and an explicit
replacement flag. Preview and apply validate readiness, tenant, Site/Client ownership,
Position state, current Assignment timeline, expiry, digest, actor, and row fingerprint.
Apply writes through `AssignmentService` in one transaction; `assignment_bulk_*` stores
only coordination and receipt evidence.

Position and Employment/Status reuse the existing 50-Employee Movement batch
coordinator and create `DRAFT` requests with `source=bulk_workspace`. Position validates
active exact-tenant Position and Department dependency. Employment/Status is limited to
the active status set accepted by the existing Movement semantic contract. Draft
Position correction, initial activation, Employee Exit, blacklist, Archive, Rehire,
Movement Submit/Approval/Apply, and account provisioning remain dedicated workflows.
No current Employment, Assignment, Attendance, Timesheet, Overtime, or Payroll value is
changed merely by creating those Movement Drafts.

Initial workspace role scope remains unchanged from Batch 1. Client Admin, Supervisor,
and other unresolved Site-scoped roles remain fail closed. Production migration,
deployment, real-data validation, and manual operator UAT remain separate gates.

## 17. Batch 3 implementation checkpoint

[Batch 3 evidence](../../07-EVIDENCE/bulk-operations/20260926-batch3-scheduling-control.md)
records the service, API, browser, atomicity, permission, conflict, performance, and
downstream verification.

Phase 7 adds a Roster command to the existing workspace shell. It consumes the signed,
actor-bound Employee selection, requires canonical Site, shared active Shift, explicit
Work Mode, and one roster date, then delegates to the existing Roster preview/apply
contract. `employee_rosters` remains the dated schedule authority; the workspace links
the native `shift_r1g_bulk_batches` receipt and creates no second schedule projection.

Apply is all-or-none under one `BEGIN IMMEDIATE` transaction. It rechecks actor, tenant,
30-minute expiry, preview checksum, Employee/Assignment scope, Shift and Work Mode
references, and existing Roster state. Domain rows and the native completion receipt
commit together; any canonical writer failure rolls both back. Replay returns the stored
result without duplicate Roster creation. Existing rows are preserved rather than
overwritten, so Final/publication/Attendance-consumed schedules remain untouched.

The receipt projection omits Employee email and tokens. Roster endpoints declare
`manage_schedule` and the `rosters` module/menu contract in addition to the existing
workspace guards. Supervisor and Client Admin remain fail closed because no new scoped
grant was introduced. The browser flow covers desktop preview/apply/reload and a usable
390-pixel fallback with focus restoration, labels, non-color outcomes, local table
scroll, and no page errors.

The shared selection path completes a 1,000-Employee disposable-fixture request within
the five-second test budget. Roster preview rejects cohorts above its canonical limit of
100 with an explicit 413 response; it does not silently truncate or claim 1,000-row
Roster execution. Manual HR operator UAT is handed to the **HR Operations product owner**
and remains pending. Deployment and real-data validation require separate authorization.
