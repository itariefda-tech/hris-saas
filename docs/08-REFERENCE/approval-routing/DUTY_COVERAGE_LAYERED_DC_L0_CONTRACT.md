---
title: Duty Coverage Layered Approval DC-L0 Contract
document_type: evidence
status: HISTORICAL
module: shift-work-mode
concern: duty-coverage-layered-approval
phase: DC-L0
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - services/duty_coverage.py
  - services/approval_routing/registry.py
  - app.py
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_CANONICAL_REGISTRY.md
---

# Duty Coverage Layered Approval DC-L0 Contract

## Canonical boundary

`duty_coverage_planned` is the sole routing type for planned replacement and uses
`DutyCoveragePlannedApprovalAdapter` as its reserved adapter key. The domain owner
is `DutyCoveragePlannedService`; it owns planned `DRAFT`, `READY`,
`PENDING_APPROVAL`, `APPROVED`, `REJECTED`, and `CANCELLED` state in
`duty_coverage_cases`. Decision is not Apply: only `DutyCoverageApplyService` may
mutate canonical `employee_rosters`.

Emergency remains outside this adapter: Emergency Apply -> retrospective review is
unchanged. Existing planned routes remain compatibility endpoints until a later
Supervisor UI/API phase; no new endpoint is introduced by DC-L0.

## Traceability matrix

| Concern | Canonical contract |
|---|---|
| Approval type / label | `duty_coverage_planned` / `Penggantian` |
| Owner / table | Duty Coverage / `duty_coverage_cases` |
| Decision permission | existing `duty_coverage.approve` |
| Separate Apply permission | existing `duty_coverage.apply` |
| Routes | `supervisor_primary`, coordinator variants, approved high-risk variants; default is `legacy_current` |
| Existing planned endpoints | `.../planned/coordinate`, `.../planned/decision`, `.../planned/apply` |
| Domain events / delivery | immutable Duty Coverage events and existing tenant notification outbox |
| Scope | canonical tenant -> Client -> Site; `branch_id` is compatibility-only |
| Leave link | one active link uses `leave_duty_coverage_links`; neither link nor routing owns Leave or Roster state |

## Collision resolution

- No second planned-case table, route engine, or Roster writer is introduced.
- `duty_coverage.approve` is retained as the domain decision permission, while
  `approval.routine.decide` is the independent routing permission used by later
  routing decisions.
- `Penggantian` is the UI label; `duty_coverage_planned` remains the only approval
  type key. `permission`, `izin`, and free-text replacement names are not aliases.
- The existing Admin planned endpoints remain compatibility paths, not a parallel
  approval adapter. Supervisor/Employee routes require their separate later gates.

## Gate result

The registry and current runtime audit show no duplicate table authority, domain
owner, permission semantic, or route key. This contract is consistent with the
parent registry and ADR-004 roster ownership.
