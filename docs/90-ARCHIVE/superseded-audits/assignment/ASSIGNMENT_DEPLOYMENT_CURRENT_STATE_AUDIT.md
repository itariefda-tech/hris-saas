---
title: "Assignment & Deployment - Current State Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/assignment.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Assignment & Deployment - Current State Audit

Date: 2026-07-11  
Status: Phase 0 audit complete; runtime unchanged

## Scope and Boundary

Assignment & Deployment owns employee placement history across tenant, client, branch, project, site, effective dates, work location, shift, and work mode. Employee Core 7 remains closed and owns employee master data only.

## Existing Runtime

The current `assignments` table already supports `employee_user_id`, `tenant_id` (added by compatibility schema), `client_id`, `site_id`, `branch_id`, `shift_id`, `work_mode_policy_id`, `default_work_mode`, `job_title`, start/end dates, and ACTIVE/ENDED status. Admin routes provide list, create, update-as-history in selected cases, end, and delete. Pending assignments bridge employee email to a user created later.

Assignment is already consumed by attendance readiness/check-in, roster fallback, payroll working-day resolution, Employee V2, client/site scoping, leave snapshots, patrol/guard-tour operations, reports, and audit events. `site_id` remains the operational anchor.

## Data and Identity Findings

1. `assignments.employee_user_id` references `users.id`, not `employees.id`. Employee identity still relies on email/user compatibility.
2. Legacy `employees.site_id`, `client_id`, and `branch_id` remain fallback metadata and must not become authoritative again.
3. `project_id` is not part of the base assignment table contract, despite the target tenant/client/branch/project/site hierarchy.
4. Assignment create derives `client_id` from site, but currently writes `branch_id = site_id`; this is not a valid branch mapping contract.
5. Site already carries hierarchy context and should be the source for tenant/client/branch/project validation and snapshots.
6. Pending assignments are email-keyed and lack the complete tenant/client/branch/project/work-mode context of normal assignments.

## Lifecycle and Validation Findings

- Status is limited to ACTIVE/ENDED; draft, scheduled, cancelled, transferred, and archived semantics are absent.
- Create closes every active assignment for the user at the new start date. Overlap policy and inclusive/exclusive boundary semantics are not explicitly defined.
- Routes normalize dates but do not consistently reject `end_date < start_date`.
- Updating identity/site/start can create a history row, but ordinary updates can still mutate historical attributes in place.
- A hard-delete route exists. This risks breaking historical attendance, leave, payroll, patrol, and reporting references.
- There is no explicit soft-delete/archive field or reason/effective metadata for transfer/end actions.

## Security and Scope Findings

- HR/client-admin guards and client-admin site checks exist.
- Tenant is generally resolved through site/user compatibility helpers, but a single service-layer scope contract is not yet authoritative.
- Audit events exist for create/update/end/delete; destructive delete should be removed from normal operation after compatibility review.
- Assignment business logic is concentrated in `app.py`, not a separately testable service/repository boundary.

## Shift and Work Location Findings

- Assignment already stores default shift and work mode, with site-availability validation.
- Roster correctly overrides assignment defaults; assignment remains the fallback.
- Work location is represented indirectly by site plus default work mode. A separate free-text location should not be introduced unless a non-site deployment use case is approved.

## Risk Classification

| Priority | Finding | Risk |
| --- | --- | --- |
| Critical | Hard delete and unstable user/email identity | Historical references can be orphaned |
| High | Incorrect `branch_id = site_id` write | Scope/reporting corruption |
| High | Missing project/effective-period contract | Incomplete enterprise placement history |
| High | Date overlap/range policy incomplete | Multiple or ambiguous active placements |
| Medium | Pending assignment context differs | Inconsistent provisioning result |
| Medium | Logic remains in routes | Difficult validation and regression testing |

## Guardrails

- Do not modify or drop Core 7 child tables.
- Do not remove legacy fallback columns until every consumer reads assignment history safely.
- Keep roster-over-assignment precedence.
- Preserve historical assignment IDs referenced by transactions.
- Introduce an immutable employee link additively; keep `employee_user_id` during transition.
- Replace hard delete with archive/end for records that may have dependencies.

## Phase 0 Conclusion

The module is operational but not yet a complete enterprise deployment-history authority. It is ready for Phase 1 Data Contract, not for an immediate schema rewrite.

