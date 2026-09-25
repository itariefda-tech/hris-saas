---
title: Bulk Operations Workspace Blueprint and Active Roadmap
document_type: execution
status: DRAFT
module: cross-domain-operations
concern: bulk-operations-workspace
owner: platform-operations
last_verified: 2026-09-25
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/employee/
  - services/assignment.py
  - services/organization.py
  - templates/dashboard/admin_employees.html
  - static/js/employee_bulk_phase_h.js
  - migrations/
  - tests/
---

# Bulk Operations Workspace — Blueprint and Active Roadmap

Status: **DRAFT — planning authority only**. No route, schema, permission, or runtime
feature is available until the relevant phase is implemented and verified.

This document translates the approved product direction into a repository-aware design.
It is an orchestration workspace, not a new business-domain owner. Runtime code, schema,
migrations, tests, accepted ADRs, and canonical module documents remain higher authority
than this proposal.

## 1. Product decision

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

HR Management / Operations
  -> Bulk Operations
  -> Employee | Assignment | Position | Employment | Roster
```

The cross-domain workspace is positioned under HR Management/Operations because
Assignment, Organization Structure, and Roster are not owned by Employee. A prominent
link from List Employee is still required. The existing `/dashboard/admin/employees`
route, bookmarks, filters, row menus, import entry, and individual edit flows remain
available.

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
| Safe candidate | Low-risk Employee profile fields confirmed by Employee service audit | May become staged editable cells after whitelist approval. |
| Domain command | Site, Client, Assignment dates/status, Position, Employment status | Locked cells plus contextual bulk command; canonical service preview/apply required. |
| Workflow-only | Activation, Employee Exit, Archive, Rehire, Movement approval, account provisioning | Existing dedicated workflow/action only; no generic cell edit. |
| Schedule-only | Shift/day/work mode/roster dates | Roster workspace and writer only; existing roster precedence/publication guards remain. |
| Forbidden generic edit | Attendance facts, Timesheet, Overtime, Payroll results, audit history | Not offered as spreadsheet fields. |

Position is especially constrained: Draft Employee correction may use the existing
Employee Position flow, while an operational Employee change must use the canonical
Position/Movement coordination and preserve ended Assignment history.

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

**Status: PLANNED.** Read-only audit before runtime work.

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
owner; field and permission matrix approved; disposable test strategy identified.

## Batch 1 — Core Bulk Engine

### Phase 1 — Workspace foundation

**Status: PLANNED.**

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

**Status: PLANNED.**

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

**Status: PLANNED.**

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

### Phase 4 — Assignment / Deployment bulk command

**Status: PLANNED.**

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

**Status: PLANNED.**

- Resolve Position by canonical tenant-scoped `positions.id`.
- Provide Department/Position dependency validation using active Organization masters.
- Route operational changes through Position coordinator/Movement rules, not direct
  `position_name`, `job_title`, or `employee_employments` updates.
- Keep Draft-only inline correction behavior distinct from active Employee changes.

**Exit gate:** Position identity is synchronized where the canonical coordinator requires
it, ended Assignment labels remain historical, cross-tenant/inactive Position is blocked,
and active Employee changes cannot bypass required workflow.

### Phase 6 — Employment / status bulk command

**Status: PLANNED.**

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

**Status: PLANNED.**

- Add contextual Roster grid for Employee/date/Shift/work mode within Site scope.
- Use existing roster preview/apply writers and `employee_rosters` as the final target.
- Respect existing roster precedence, publication/lock, idempotency, overnight, and
  consumed-Attendance guards.
- Do not let Assignment, Shift master, Rotation/Crew, or workspace staging become a
  second dated schedule authority.

**Exit gate:** accepted result is visible in the existing Roster UI and Attendance
  resolver, existing/final/publication protections hold, and no silent overwrite occurs.

### Phase 8 — Conflict, permission, and audit hardening

**Status: PLANNED.**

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

**Status: PLANNED.**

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

## 13. Current risks and decisions still required during Phase 0

- The existing List Employee bulk engine has action-specific limits and persistence;
  reuse versus extension must be decided without weakening those contracts.
- Generic Employee cell-edit fields are not yet approved. The first slice must be
  chosen from runtime service validation, not from column names alone.
- Existing app composition remains large and route naming is compatibility-sensitive;
  route inventory is mandatory before adding navigation or APIs.
- Large-scope selection may require additive coordination persistence, but no new
  persistence should be introduced until the existing batch model is audited.
- Production migration, deployment, external notification, and real customer/employee
  data testing are outside this roadmap's authority.

The next authorized implementation step is **Phase 0 audit and contract freeze**. Until
that phase exits, the workspace remains a design proposal and the existing List Employee
remains the only available directory/bulk entry surface.
