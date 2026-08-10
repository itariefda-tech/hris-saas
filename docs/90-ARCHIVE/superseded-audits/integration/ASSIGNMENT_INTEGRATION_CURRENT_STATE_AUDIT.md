---
title: "Assignment Integration Current State Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/assignment.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Assignment Integration Current State Audit

Date: 2026-07-18

Status: STAGE 0 complete. Runtime code, schema, migrations, tests, and UI are unchanged.

## Outcome

Assignment & Deployment is active as an operational placement runtime, but it is not ready to be promoted directly into the historical operational-placement authority without an additive data-contract stage first.

The previous Assignment audit remains valid. The current runtime still uses `assignments.employee_user_id` as the employee identity bridge, still keeps branch/site compatibility writes, still allows direct mutable assignment admin operations, and still lacks a dedicated Assignment service/repository boundary. Per the task instruction, implementation must stop before runtime changes because these are source-of-truth, identity, and migration-risk blockers.

## Audit Evidence

| Area | Runtime evidence | Finding |
| --- | --- | --- |
| Assignment schema | `app.py:31977` creates `assignments` | Base table exists and is operational. |
| Employee identity | `app.py:31977` stores `employee_user_id`; `templates/dashboard/admin_assignments.html:30` posts `employee_user_id` | Assignment is keyed to `users.id`, not canonical employee/employment identity. |
| Operational location | `app.py:31977` stores `site_id`; `templates/dashboard/admin_assignments.html:39` posts `site_id` | `sites` is already the active operational location reference. |
| Branch compatibility | `app.py:24946`, `app.py:30527`, `app.py:30951`, `app.py:44462` include branch/site fallback or propagation | Compatibility logic still risks treating branch as a second operational source. |
| Pending assignment bridge | `app.py:31998` creates `pending_employee_assignments`; `app.py:26065` inserts pending rows | Pending assignment is email-based and incomplete for enterprise assignment authority. |
| Active assignment lookup | `app.py:20790` defines `_get_active_assignment(user_id)` | Runtime consumers resolve assignment by user id. |
| Listing helpers | `app.py:24194`, `app.py:24237` list assignment through user/site joins | Admin and downstream views depend on the current user bridge. |
| Create lifecycle | `app.py:25869`, `app.py:25900` create assignments | Create logic is centralized in helper functions inside `app.py`, not a service. |
| Admin routes | `app.py:49675`, `app.py:49738`, `app.py:49873`, `app.py:49895` expose create/update/end/delete | CRUD route layer can mutate/end/delete assignment runtime directly. |
| Admin delete UI | `templates/dashboard/admin_assignments.html:153` posts to `admin.assignments_delete` | Hard-delete remains available in admin UI. |
| Movement/Rehire hook | `static/js/employee_movement_status.js:89`, `static/js/employee_movement_status.js:403` | Rehire/movement UI can display assignment integration status and payload, but this is not yet a real Assignment service contract. |
| Rehire tests | `tests/test_employee_movement_status_rehire_phase6.py:132`, `tests/test_employee_movement_status_rehire_phase7.py:101` | Current rehire integration expects `pending_manual_setup`, not automatic authoritative assignment apply. |
| Assignment consumers | `tests/test_attendance_payroll_integration.py`, `tests/test_hris_flow_integrity.py`, `tests/test_operational_workflow_continuity.py` | Attendance, payroll, operational readiness, and historical flow tests depend on existing assignment behavior. |

## Source-Of-Truth Review

| Domain | Locked baseline | Assignment action |
| --- | --- | --- |
| Company/legal entity | `tenants` / `company_profiles` | Reuse only. |
| Organization unit | `departments` | Reference only for context/snapshot; do not duplicate. |
| Position | `positions` | Reference only for movement-to-assignment validation/snapshot; do not duplicate. |
| Job level | `job_levels` | Reference only; do not duplicate. |
| Grade | `grades` | Reference only; do not duplicate. |
| Reporting line | `positions.reports_to_position_id` | Organization Chart remains authoritative. |
| Employee organization state | `employee_employments` | Assignment must not replace organization employment state. |
| Operational location | `sites` | Canonical target for assignment placement. |
| Branch business term | Alias/compatibility for `sites` | Must be compatibility-only and never source of truth. |
| Legacy branch | `branches` | Provisioning/compatibility only. |

## Findings

### 1. Identity Contract Is Ambiguous

Runtime assignment identity is still `employee_user_id`, while Movement/Rehire/Organization baselines are centered around employee/employment structures. This makes automatic Movement/Rehire assignment apply unsafe until a stable bridge is defined.

Required before runtime implementation:

- Add an explicit assignment identity contract.
- Decide whether `employee_id` becomes a new nullable/additive column first, then backfilled.
- Preserve `employee_user_id` for compatibility until all consumers are migrated.
- Add checks for duplicate user/employee/email identity mappings.

### 2. Branch/Site Compatibility Is Not Yet Hardened

The locked decision says `sites` is canonical and branch is alias/compatibility. Runtime still contains paths that can populate `branch_id` from `site_id`, and other paths read branch/site fallback values. That must be documented and constrained before assignment hardening.

Required before runtime implementation:

- Treat `site_id` as canonical assignment location.
- Stop introducing new `branches` authority.
- Convert `branch_id` to compatibility snapshot/alias only.
- Add a migration/backfill report before changing existing rows.

### 3. Lifecycle Is Mutable And Delete-Friendly

Assignment create/update/end/delete still exists as direct admin runtime. This is acceptable for current operations, but not enough for historical placement authority because updates can mutate historical attributes and delete can remove records referenced by attendance, payroll, patrol, readiness, and audit flows.

Required before runtime implementation:

- Introduce immutable lifecycle events or audit snapshots.
- Replace hard delete with archive/cancel behavior in the service boundary.
- Keep old delete route guarded or compatibility-only until UI and tests are migrated.

### 4. Service Boundary Is Missing

Assignment has helpers in `app.py`, but no clear AssignmentService/Repository boundary comparable to MovementService/RehireService. Movement/Rehire integration should call an Assignment service, not duplicate assignment rules in route/UI code.

Required before runtime implementation:

- Add service/repository layer as an additive wrapper around existing helpers.
- Keep current route behavior passing through compatibility paths.
- Move lifecycle validation into the service before Movement/Rehire adapters use it.

### 5. Rehire Integration Is Still Manual/Pending

Rehire currently exposes `integration_status` and assignment payload awareness, but tests expect manual setup status. This confirms the hook exists, while real assignment apply remains pending.

Required before runtime implementation:

- Convert rehire assignment hook to call AssignmentService.
- Preserve `integration_status` so admin can see pending assignment/account/payroll actions.
- Add failure tracking before automatic apply.

## Verification Of Previous Assignment Audit

| Previous audit item | Current status |
| --- | --- |
| `assignments.employee_user_id` references users, not employees | Confirmed. |
| `site_id` is the active operational placement reference | Confirmed. |
| `branch_id = site_id` compatibility/fallback exists | Confirmed. |
| Pending assignment is email-keyed | Confirmed. |
| Project is not part of base assignment contract | Still not confirmed as canonical base assignment field. |
| Assignment route logic is concentrated in `app.py` | Confirmed. |
| Assignment status is narrow compared with enterprise lifecycle | Confirmed. |
| Hard delete exists | Confirmed. |
| Movement/Rehire hook does not yet apply real assignment authority | Confirmed. |
| Attendance/payroll/operational consumers depend on current behavior | Confirmed. |

## Stage Report

Outcome:

- STAGE 0 audit completed.
- No runtime implementation started.
- Critical blockers found, so the task should proceed only to STAGE 1 roadmap and then pause before code/schema changes.

Reused:

- Existing Movement/Rehire baseline.
- Existing Organization Structure baseline.
- Existing Assignment docs under `docs/assignment`.
- Existing assignment runtime evidence from `app.py`, templates, static JS, and tests.

Extended:

- Added integration-level audit that reconciles Assignment with Movement and Organization baselines.

New Components:

- `docs/90-ARCHIVE/superseded-audits/integration/ASSIGNMENT_INTEGRATION_CURRENT_STATE_AUDIT.md`

Files Changed:

- Documentation only.

DB Changes:

- None.

Runtime Integration:

- None.

Compatibility:

- Existing compatibility behavior preserved by not changing runtime.

Tests:

- Not run for STAGE 0 because this is documentation-only and runtime is intentionally unchanged.

Risks:

- Direct runtime implementation without STAGE 2 would risk identity mismatch, branch/site source-of-truth drift, historical assignment deletion, and Movement/Rehire duplicate integration logic.

Next Stage:

- Complete STAGE 1 unified roadmap.
- Do not start STAGE 2 implementation until the data contract and migration/backfill gates are accepted.
