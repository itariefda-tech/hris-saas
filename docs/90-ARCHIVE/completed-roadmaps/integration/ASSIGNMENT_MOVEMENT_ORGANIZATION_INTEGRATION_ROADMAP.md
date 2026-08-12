---
title: "Assignment Movement Organization Integration Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/assignment.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Assignment Movement Organization Integration Roadmap

Date: 2026-07-18

Status: STAGE 8 complete. Assignment, Movement, Rehire, and Organization Structure integration is implemented, documented, regressed, and handed over.

## Baseline Rules

Movement/Rehire is protected. Do not rebuild movement request tables, approval workflow, scheduler, apply engine, MovementService, RehireService, movement history, employment periods, or stale-data guard.

Organization Structure is protected. Do not create duplicate department, position, job level, grade, reporting-line, organization chart, or Movement-Organization adapter components.

Assignment owns operational placement only. It answers where the employee works operationally: tenant/client/project if available, site, default shift, work mode, assignment period, and deployment history.

`sites` remains the canonical operational-location master. Branch is only an alias/compatibility term for site. `branches` must remain provisioning/compatibility only.

## Source-Of-Truth Matrix

| Domain | Source of truth | Assignment behavior |
| --- | --- | --- |
| Company/legal entity | `tenants` / `company_profiles` | Scope assignment, do not duplicate. |
| Organization unit | `departments` | Reference/snapshot only. |
| Position | `positions` | Reference/snapshot only. |
| Job level | `job_levels` | Reference/snapshot only. |
| Grade | `grades` | Reference/snapshot only. |
| Reporting line | `positions.reports_to_position_id` | Read for org context only. |
| Employee organization state | `employee_employments` | Do not replace. |
| Operational location | `sites` | Canonical assignment location. |
| Branch business term | Alias/compatibility for `sites` | Compatibility label only. |
| Legacy branch table | `branches` | No new authority. |

## Stage Checklist

### STAGE 0 - Assignment Runtime Audit

- [x] Audit active assignment schema and identity fields.
- [x] Audit branch/site compatibility paths.
- [x] Audit pending assignment bridge.
- [x] Audit route/UI lifecycle behavior.
- [x] Audit Movement/Rehire hook status.
- [x] Audit existing consumer dependency surface.
- [x] Produce `ASSIGNMENT_INTEGRATION_CURRENT_STATE_AUDIT.md`.

### STAGE 1 - Unified Integration Roadmap

- [x] Lock Movement/Rehire non-rebuild boundaries.
- [x] Lock Organization Structure non-rebuild boundaries.
- [x] Lock `sites` as canonical operational location.
- [x] Define staged Assignment hardening path.
- [x] Define implementation gates and blockers.
- [x] Produce `ASSIGNMENT_MOVEMENT_ORGANIZATION_INTEGRATION_ROADMAP.md`.

### STAGE 2 - Assignment Data Contract And Identity

- [x] Define canonical assignment identity contract.
- [x] Plan additive employee identity bridge without breaking `employee_user_id`.
- [x] Define tenant/client/site consistency validation rules.
- [x] Define `branch_id` compatibility semantics as snapshot/alias only.
- [x] Define data-quality report for user/employee/email duplicates.
- [x] Add migration/backfill plan with rollback notes.
- [x] Implement Phase 2A read-only data-quality report/command.
- [x] Add tests for report command and unresolved assignment identity blocker.
- [x] Add nullable canonical `assignments.employee_id` schema.
- [x] Backfill `assignments.employee_id` from unambiguous `employee_user_id -> users.email -> employees.email` mapping.
- [x] Preserve existing `employee_user_id` compatibility field.
- [x] Leave `branch_id` unchanged and keep compatibility warning documented.
- [x] Add full service-level tests for identity mapping and site canonical behavior before Movement/Rehire integration.
- [x] Produce `ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md`.

Gate:

- Do not proceed if existing rows cannot be mapped safely from user/email to employee identity.
- Do not proceed if branch/site rows reveal conflicting source-of-truth usage.

### STAGE 3 - Assignment Service/Repository Hardening

- [x] Create AssignmentRepository around existing assignment table access.
- [x] Create AssignmentService for create, update draft-equivalent, activate, end, archive/cancel-safe, and history hooks.
- [x] Keep current route helpers as compatibility wrappers.
- [x] Move validation to service boundary for service-backed helper paths.
- [x] Add idempotent active-assignment replacement guard.
- [x] Add stale-data/concurrency guard for assignment updates.
- [x] Add service tests before route changes.

Gate:

- Service must preserve current active assignment consumers.
- Existing attendance/payroll/operational tests must keep passing before Movement/Rehire integration.

### STAGE 4 - Assignment Lifecycle And Admin Runtime

- [x] Replace hard-delete behavior with archive/cancel flow at service level.
- [x] Preserve delete route only as guarded compatibility route.
- [x] Add assignment lifecycle/status model beyond `ACTIVE` and `ENDED` through `ARCHIVED`.
- [x] Add assignment archive metadata/audit payload.
- [x] Update admin UI copy to use archive lifecycle action.
- [x] Keep HR Management boundary; do not alter sidebar/topbar/theme system.
- [x] Add lifecycle/helper/template tests for archive behavior.

Gate:

- Historical assignment rows must remain inspectable.
- Assignment admin changes must not mutate historical placement without audit trail.

### STAGE 5 - Movement-Assignment Integration

- [x] Define which movement types affect operational assignment.
- [x] Build Movement-to-Assignment adapter calling AssignmentService.
- [x] Use movement before/after snapshots without duplicating Organization Structure logic.
- [x] Validate assignment payload against canonical `sites`.
- [x] Preserve organization display snapshot separately from operational assignment snapshot.
- [x] Add stale-data guard if assignment target changes before movement apply.
- [x] Add scheduled movement apply tests that verify assignment idempotency.

Gate:

- MovementService remains protected baseline.
- Adapter must be additive and must not fork movement apply engine.

### STAGE 6 - Rehire-Assignment Integration

- [x] Convert rehire assignment hook from manual/pending status into service-backed assignment creation when payload is complete.
- [x] Keep `integration_status` visible for assignment/account/payroll follow-up.
- [x] Create new employment period first, then assignment placement.
- [x] Prevent duplicate identity assignment on rehire.
- [x] Add retry/failure tracking for assignment apply.
- [x] Add rehire route/API/UI tests covering pending and successful assignment integration.

Gate:

- RehireService remains protected baseline.
- Assignment apply must be idempotent across scheduler/route retries.

### STAGE 7 - Organization Chart Operational Context

- [x] Enrich Organization Chart nodes with current assignment context where useful.
- [x] Show site/client/work mode as operational context, not org source of truth.
- [x] Preserve vacant/filled position logic from Organization Chart baseline.
- [x] Defer tenant/site filters until needed for operational context.
- [x] Add tests for chart context without duplicating Assignment authority.

Gate:

- Organization Chart remains structure-first.
- Assignment context must not alter reporting-line calculations.

### STAGE 8 - Regression, Artifact Cleanup, Documentation, And Handover

- [x] Run assignment, movement, rehire, organization, attendance, payroll, and operational workflow regression tests.
- [x] Update API/routes documentation.
- [x] Update scheduler/operation notes if assignment retry hooks are added.
- [x] Document state transitions.
- [x] Document assignment boundary versus organization boundary.
- [x] Document known limitations and compatibility paths.
- [x] Remove or mark orphan docs/routes/helpers only after runtime replacement is complete.
- [x] Produce handover document.

## Remaining Compatibility Notes

- `assignments.employee_user_id` remains preserved for legacy consumers during the compatibility window.
- `branch_id` remains compatibility metadata and is not operational source of truth.
- Admin delete compatibility route is preserved but now archives instead of hard-deleting assignment rows.
- Assignment route helpers remain as compatibility wrappers around AssignmentService.
- Rehire assignment status is `applied` when payload is complete; account and payroll hooks remain visible as follow-up through `integration_status`.
- Broad legacy regression suites still have non-integration residuals documented in `docs/07-EVIDENCE/completion-records/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_HANDOVER.md`; targeted Assignment-Movement-Organization regression is complete.

## Artifact Matrix

| Artifact | Status | Notes |
| --- | --- | --- |
| `docs/90-ARCHIVE/superseded-audits/integration/ASSIGNMENT_INTEGRATION_CURRENT_STATE_AUDIT.md` | Created | STAGE 0 evidence and blocker report. |
| `docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_INTEGRATION_ROADMAP.md` | Created | STAGE 1 execution checklist. |
| `docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md` | Created | STAGE 2 identity, site, branch, data-quality, and backfill plan. |
| `docs/07-EVIDENCE/regression-reports/integration/ASSIGNMENT_DATA_QUALITY_REPORT_2026-07-18.md` | Updated | Local DB report after additive backfill: 0 blockers, 1 branch compatibility warning. |
| `services/assignment.py` | Updated | Adds AssignmentRepository and AssignmentService with identity validation, active replacement guard, stale guard, end/archive behavior, metadata, and audit hook. |
| `services/__init__.py` | Updated | Exports AssignmentRepository and AssignmentService. |
| `app.py` | Extended | Adds read-only report command/helper, nullable `assignments.employee_id`, lifecycle metadata, indexes, unambiguous backfill, create-time employee identity fill, service-backed legacy helper wrappers, and archive-backed delete compatibility route. |
| `templates/dashboard/admin_assignments.html` | Updated | Admin action copy now says Archive/Arsipkan while preserving existing layout/theme/classes. |
| `tests/test_assignment_data_quality_report.py` | Updated | Covers report command, unresolved identity blocker, employee_id backfill, create-time employee_id fill, service active replacement, stale guard, archive lifecycle, legacy delete helper archive behavior, and template copy. |
| `services/employee/core_service.py` | Updated | Adds opt-in movement assignment payload adapter, operational assignment snapshot, AssignmentService apply call, and assignment stale guard. |
| `tests/test_organization_structure_management_phase_org6.py` | Updated | Covers Movement-to-Assignment apply, separate organization vs operational snapshots, and stale assignment guard. |
| `tests/test_employee_movement_status_rehire_phase6.py` | Updated | Covers Rehire-to-Assignment apply through AssignmentService and integration_status assignment applied/account-payroll pending. |
| `tests/test_employee_movement_status_rehire_phase7.py` | Updated | Covers route/API/UI rehire apply integration_status after assignment apply. |
| `tests/test_employee_movement_status_rehire_phase8.py` | Updated | Covers scheduler due rehire assignment apply with valid site payload. |
| `services/organization.py` | Updated | Adds holder-level `operational_assignment` context from active assignments without changing position/unit authority. |
| `tests/test_organization_structure_management_phase_org2.py` | Updated | Covers organization chart holder operational assignment context while preserving vacant/filled/reporting summary. |
| `docs/07-EVIDENCE/completion-records/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_HANDOVER.md` | Created | STAGE 8 handover, routes, scheduler notes, state transition, boundaries, known limitations, and regression evidence. |
| Runtime code | Organization chart context added | No route rewrite, branch rewrite, destructive assignment delete, or chart authority change. |
| Schema/migration | Additive | Adds nullable `assignments.employee_id` and indexes. |
| Tests | Added | Phase 2-8 identity, lifecycle, Movement, Rehire, Organization Chart, scheduler, and regression coverage added. |

## Recommendation

The integration is complete through STAGE 8. Continue with normal product hardening and review the one branch compatibility warning row before any future branch cleanup.
