---
title: Approval Routing Phase 3 — Absence Coverage Foundation
document_type: evidence
status: HISTORICAL
module: approval-routing-delegation
phase: 3
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/absence_coverage.py
  - services/duty_coverage.py
  - migrations/20260817_approval_routing_phase3.sql
  - tests/test_approval_routing_phase3_absence_coverage.py
---

# Approval Routing Phase 3 — Absence Coverage Foundation

## Scope and boundary

Phase 3 adds the default-off `leave_absence` adapter and one linked planned Duty
Coverage case for a scheduled absence. It does not replace either domain owner:
Leave remains the only owner of `leave_requests` state and approved Leave remains
the Attendance evidence; Duty Coverage remains the only owner of planned case state
and only its existing Apply path may mutate canonical `employee_rosters`.

The runtime hook is active only when both `APPROVAL_ROUTING_ENABLED` and the existing
Duty Coverage tenant feature gate are enabled. No policy, responsibility, or tenant
opt-in is created by schema initialization.

## Delivered contract

- `LeaveAbsenceApprovalAdapter` resolves tenant, requester, Client/Site, material
  checksum, `coverage_required`, and the opaque domain reference from the canonical
  Leave request plus canonical roster evidence.
- `duty_coverage_coordinator_assignments` stores date-effective, scope-bound Kepala
  Regu responsibility after Employee, user, active Assignment, tenant, scope, and
  overlap checks.
- `leave_duty_coverage_links` links one active planned case per Leave request/duty;
  events are append-only and the route snapshot is kept separately from Leave and
  Duty Coverage statuses.
- Candidate lookup reuses `DutyCoverageCandidatePreviewService`; the coordinator
  command accepts signed canonical candidate/assignment proof, freshness checksum,
  consent method and bounded note—never free-text employee identity.
- Coordinator actions are `APPROVE_WITH_REPLACEMENT`, reasoned `REJECT`, or
  `ESCALATE_WITHOUT_REPLACEMENT`. The combined command uses a savepoint, CAS/revision
  checks, and request-key idempotency so invalid candidate or owner failure leaves
  link, routing step, case, Leave, and events unchanged.
- Material Leave changes invalidate the linked routing task and planned case without
  altering Leave approval state. Tenant, expired responsibility, cross-scope,
  requester self-decision, and duplicate-link paths are denied.

## State and compensation matrix

| Coordinator action | Leave owner state | Duty Coverage owner state | Link/routing outcome |
|---|---|---|---|
| Start covered absence | `pending` | `DRAFT` | `PENDING_COORDINATOR` |
| Approve with replacement | `pending` | `DRAFT` | Coordinator step approved; next route step pending |
| Reject | `rejected` via Leave adapter | `CANCELLED` | Link rejected; routing completed |
| Escalate without replacement | `pending` | `DRAFT` | Link escalated; next route step pending |
| Material Leave change | unchanged by invalidation | `CANCELLED` | Link/task invalidated |
| Candidate/owner command failure | unchanged | unchanged | Savepoint rollback; no false success |

The Phase 3 adapter does not approve a Leave merely by selecting a replacement and
does not apply a Duty Coverage case to roster. Supervisor/API/UI routing, delegation,
notifications, and external tenant rollout remain later roadmap work.

## Local verification

Disposable SQLite fixtures were used; no active tenant or production-like database
was mutated.

| Command | Result |
|---|---|
| `.venv/bin/python -m pytest -q tests/test_approval_routing_phase3_absence_coverage.py` | 9 passed, 0 failed, 0 skipped, 59.20s |
| `.venv/bin/python -m pytest -q tests/test_duty_coverage_phase1_foundation.py tests/test_approval_routing_phase2_foundation.py` | 19 passed, 0 failed, 0 skipped, 45.56s |
| `.venv/bin/python -m py_compile app.py services/approval_routing/absence_coverage.py services/duty_coverage.py` | passed |

The Phase 3 suite proves additive/idempotent schema, immutable link events,
backup/restore, empty rollback, exactly-once start, canonical candidate/consent,
rollback on candidate failure, reject/escalation separation, material invalidation,
and tenant/scope/expiry/self-decision/default-off denials. The Duty Coverage
foundation regression additionally covers the extended empty-only rollback guard.

## Remaining boundary

This is a local, default-off foundation. It is not a Supervisor Workspace, Employee
coordinator UI, public endpoint, notification/outbox integration, active policy, or
external/pilot rollout. The child Duty Coverage roadmap DC-L0 through DC-L3 still
requires its own complete evidence before parent Phase 4 may start.
