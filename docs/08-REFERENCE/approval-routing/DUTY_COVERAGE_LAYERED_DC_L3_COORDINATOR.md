---
title: Duty Coverage Layered Approval DC-L3 Coordinator
document_type: evidence
status: HISTORICAL
module: shift-work-mode
concern: duty-coverage-layered-approval
phase: DC-L3
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - services/approval_routing/absence_coverage.py
  - services/duty_coverage.py
  - tests/test_approval_routing_phase3_absence_coverage.py
---

# Duty Coverage Layered Approval DC-L3 Coordinator

## Coordinator contract

`AbsenceCoverageRoutingService` is the single idempotent coordinator command for a
scheduled Leave absence. It resolves coverage from canonical Leave scope and roster,
validates the date-effective Employee responsibility, and creates at most one active
Leave-to-planned-Duty-Coverage link. Candidate lookup reuses
`DutyCoverageCandidatePreviewService`; browser input cannot provide a free-text
replacement identity.

The command supports `APPROVE_WITH_REPLACEMENT`, reasoned `REJECT`, and reasoned
`ESCALATE_WITHOUT_REPLACEMENT`. It combines owner commands inside a savepoint:
candidate select, consent record, planned ready/submit, routing decision, and link
event either all succeed or roll back. `REJECT` invokes only the Leave owner for the
Leave status and cancels the linked planned case through the Duty Coverage owner.

## Linked-state matrix

| Action | Leave owner | Duty Coverage owner | Routing/link |
|---|---|---|---|
| Approve with canonical replacement | remains `pending` | `PENDING_APPROVAL` | coordinator step approved; next step pending; link `COORDINATED` |
| Reject | `rejected` | `CANCELLED` | routing completed; link `REJECTED` |
| Escalate without replacement | remains `pending` | retains `DRAFT` | next step pending; link `ESCALATED_NO_REPLACEMENT` |
| Material change | unchanged by invalidation | `CANCELLED` | task/link `INVALIDATED` |
| Candidate/owner failure | unchanged | unchanged | savepoint rollback; no false success |

The coordinator cannot approve its own Leave, choose itself as the canonical
replacement, act after responsibility expiry, cross tenant/scope, or reuse another
actor's request key. Candidate identity, Assignment proof, eligibility freshness,
consent method/note, and CAS revisions are required.

## Audit and notification

The immutable link event records request/checksum/result and owner transition. On a
successful linked case decision, a tenant-scoped Duty Coverage notification outbox
intent is enqueued transactionally for the requester, current next approver
(Supervisor or Admin according to the route), and coordinator. Replays do not create
new outbox rows. Escalation uses the same event/outbox path; it does not auto-reject
Leave.

## Local verification

Disposable SQLite only; no active tenant database or tenant policy was mutated.

| Command | Result |
|---|---|
| `.venv/bin/python -m pytest -q tests/test_approval_routing_phase2_foundation.py tests/test_approval_routing_phase3_absence_coverage.py tests/test_duty_coverage_layered_dc_l2.py tests/test_duty_coverage_phase1_foundation.py` | 31 passed, 0 failed, 0 skipped, 118.44s |

This proves schema/link idempotency, migration/backup/restore/rollback, atomic
replacement flow, candidate failure rollback, reject/escalate separation, material
invalidation, expired/cross-tenant/self-decision denials, self-replacement denial,
notification outbox dedupe, Supervisor bridge regression, and feature-off behavior.

## Boundary

This closes DC-L3 service/database behavior. It does not implement the reserved
Employee `Persetujuan Regu` routes or UI, Supervisor UI/API, browser/mobile proof,
or tenant activation. Those surfaces remain gated by parent Phase 5/6 and DC-L4.
