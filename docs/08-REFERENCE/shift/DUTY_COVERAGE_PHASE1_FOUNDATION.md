---
title: Duty Coverage Tukar Jaga Phase 1 Foundation
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage-tukar-jaga
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - services/duty_coverage.py
  - migrations/20260816_duty_coverage_phase1.sql
  - app.py
  - templates/dashboard/owner_console.html
  - static/js/owner_console.js
  - tests/test_duty_coverage_phase1_foundation.py
  - tests/test_employee_import_feature_builder.py
---

# Duty Coverage / Tukar Jaga — Phase 1 Foundation

Execution date: 2026-08-16  
Implementation actor: Codex  
Contract reviewer/authorization: user instruction `lanjutkan phase 1`  
Runtime apply to Roster: not implemented  
Target-environment rollout: not performed

## 1. Outcome

Phase 1 adds the tenant-safe persistence and authorization foundation for Tukar
Jaga without mutating canonical Roster or any downstream owner. Available runtime
surface is intentionally limited to:

```text
GET  /dashboard/admin/rosters/duty-coverage/cases
POST /dashboard/admin/rosters/duty-coverage/cases
GET  /dashboard/admin/rosters/duty-coverage/cases/<case_key>
```

There is no planned apply, emergency apply, candidate search, consent, approval,
recovery, or Tukar Jaga workspace UI in this phase.

## 2. Phase 0 Contract Freeze

The user's instruction to proceed to Phase 1 is recorded as approval of the Phase 0
recommended bundle. The implementation therefore freezes:

- one-way, same-tenant/same-site V1 replacement;
- dated Assignment as candidate eligibility owner;
- Roster as the only dated schedule authority;
- package-independent feature toggle, global plus tenant, default off;
- no `client_admin` access in V1;
- dedicated permissions with supervisor site scope;
- planned apply requiring approved Leave and emergency apply requiring review;
- locked off-day emergency override only in the later guarded Phase 5;
- no inferred rest/hour/certification safety before canonical policies exist.

## 3. Schema Diff

Migration: `migrations/20260816_duty_coverage_phase1.sql`

### 3.1 `duty_coverage_cases`

The additive table stores:

- opaque `case_key`, tenant, mode, state, and optimistic `revision`;
- original Roster and absent Employee identity;
- nullable Leave, replacement Employee/Assignment/Roster links for later phases;
- client/site/shift/date/time-zone and sanitized schedule snapshots;
- bounded reason, consent, approval, emergency, review, and recovery metadata;
- unique apply-claim token plus actor/time;
- created/updated actor and timestamps.

Database checks constrain mode, status, consent method, note length, revision, and
replacement-not-equal-to-absent Employee. Foreign keys use canonical IDs, never
names or emails.

### 3.2 `duty_coverage_events`

The additive event table is tenant/case scoped and stores event type, transition,
actor/role snapshot, reason code, sanitized details JSON, and immutable timestamp.
Update and delete triggers reject event tampering. Case deletion is also rejected so
history cannot silently disappear.

### 3.3 Indexes

- tenant/status/update time;
- tenant/site/duty date;
- tenant/status/review SLA;
- original Roster, Leave, and replacement Roster source links;
- unique active case per tenant/original Roster;
- unique non-null apply claim;
- case event order and tenant/event-type time.

Runtime bootstrap calls `services.duty_coverage.ensure_schema()` after canonical
Roster schema initialization. The SQL migration and runtime schema column sets were
compared in automated tests.

## 4. Repository and State Foundation

`DutyCoverageRepository` is constructed with one required `tenant_id`. Every case
read/list/write includes that tenant scope.

Implemented commands:

| Command | Allowed transition |
| --- | --- |
| create | new case -> `DRAFT` plus `CASE_CREATED` event |
| `mark_ready` | `DRAFT` -> `READY` |
| `submit_for_approval` | `READY` -> `PENDING_APPROVAL` |
| `approve` | `PENDING_APPROVAL` -> `APPROVED` |
| `reject` | `PENDING_APPROVAL` -> `REJECTED` |
| `cancel` | pre-apply states -> `CANCELLED` |
| `expire` | `DRAFT`/`READY` -> `EXPIRED` |
| apply claim | claims `APPROVED` without changing schedule/status |

Commands compare `expected_revision`, update one row with compare-and-swap, and
append the event on the caller-owned connection. Apply-claim replay with the same
token is idempotent; a competing token is rejected.

`APPLIED`, `EMERGENCY_APPLIED`, review, and recovery states exist for schema
forward-compatibility but have no Phase 1 HTTP command. The generic transition
service rejects attempts to force those outcomes.

## 5. Permission Matrix

| Permission | HR Superadmin | Manager Operational | Supervisor | Admin Asisten | Client Admin |
| --- | ---: | ---: | ---: | ---: | ---: |
| `duty_coverage.view` | yes | yes | yes, assigned sites | yes | no |
| `duty_coverage.coordinate` | yes | yes | yes, assigned sites | yes | no |
| `duty_coverage.approve` | yes | yes | no | no | no |
| `duty_coverage.apply` | yes | yes | no | no | no |
| `duty_coverage.emergency_apply` | yes | yes | yes, assigned sites | no | no |
| `duty_coverage.emergency_review` | yes | yes | no | no | no |
| `duty_coverage.cancel` | yes | yes | yes, assigned sites | yes | no |

Duty Coverage endpoints use tenant role-policy overlays through
`_tenant_user_has_permission()`, rather than relying on the broad legacy Roster
permission. A supervisor list/detail/create scope is further intersected with
`supervisor_sites`. Client Admin remains outside the endpoint allowlist.

## 6. Feature Flag

Feature key: `duty_coverage_tukar_jaga`

```text
global: DUTY_COVERAGE_TUKAR_JAGA_ENABLED (default 0)
tenant: independent_feature_duty_coverage_tukar_jaga (default false)
effective: global AND tenant
```

The Owner Tool Builder now supports a catalog of independent features instead of a
single hard-coded Employee Import key. Tukar Jaga appears as its own card and does
not alter package/add-on selection. Existing Employee Import behavior and browser
selector tests were updated to remain feature-specific.

When effective feature state is off:

- create mutation returns `coverage_feature_disabled` with HTTP 404;
- list/detail history remains readable to an authorized actor;
- tenant preference is preserved when only the global kill switch is off.

## 7. Migration and Recovery Evidence

The migration was rehearsed twice on a disposable copy of the initialized database:

- rerun produced no duplicate table/index/trigger failure;
- runtime and migration case-table column sets matched;
- `PRAGMA integrity_check` returned `ok`;
- `PRAGMA foreign_key_check` returned zero findings;
- empty rollback removed the feature tables/triggers;
- rollback with a case/event present was rejected with
  `coverage_rollback_not_empty`.

This is local SQLite evidence. PostgreSQL translation/rehearsal and any target
environment migration remain unproven and must use the repository's external
cutover process.

## 8. Automated Verification

Targeted runs before the combined gate:

- Duty Coverage foundation: 5 passed;
- Employee Import Feature Builder, including browser reload: 5 passed.

Combined gate:

```text
173 passed, 0 failed, 0 skipped in 707.37 seconds (00:11:47)
```

The 29 selected suites covered:

- Duty Coverage unit/domain/repository/database/API/security cases;
- migration rerun, schema parity, integrity, FK, and rollback rehearsal;
- Tool Builder API plus local browser reload behavior;
- Employee Import UI/rollout regression;
- Assignment, Shift/Roster, Rotation, Work Plan, Leave, Attendance;
- Timesheet, Overtime, and Payroll downstream regression;
- Jinja template integrity.

Post-documentation validation:

- `tests/test_validate_docs.py`: 1 failed because five unchanged Employee Import
  Phase 4–8 reference documents use legacy metadata status `COMPLETE`;
- a scoped validator assertion passed and proved the complete remaining error set is
  exactly those five clean/out-of-scope files;
- no Duty Coverage document, link, metadata, or code reference finding remained.

Explicit protected-table row-count assertions proved that Duty Coverage
create/transition/claim did not change:

`employee_rosters`, `assignments`, `leave_requests`, `attendance_events`,
`attendance_calculations`, `timesheets`, `overtime_requests`, or `payroll`.

## 9. Residual Risks and Boundary

- No target PostgreSQL or hosted migration evidence exists.
- No Tukar Jaga workflow UI exists; Owner Tool Builder is only the feature control.
- No candidate eligibility is implemented until Phase 2.
- No Leave readiness, Roster apply, emergency override, Attendance lock, or recovery
  command is implemented.
- Apply claim has no public endpoint and cannot mark a case applied. Claim completion
  and release belong to the atomic Roster command in Phase 4.
- Notifications remain deferred; case events are the transaction-authoritative
  history, not a delivery queue.
- Repository-wide documentation governance remains red only for five unchanged
  Employee Import evidence metadata statuses; correcting that separate concern was
  intentionally not mixed into Tukar Jaga Phase 1.

## 10. Phase 1 Gate

- additive schema/repository/state foundation: complete locally;
- tenant/site isolation and tenant-aware permission: proven;
- immutable/transaction-aware events: proven;
- feature-off mutation denial plus history access: proven;
- disposable migration rerun/rollback: proven;
- no canonical-domain mutation: proven;
- Phase 2 authorization: requires a new user instruction.
