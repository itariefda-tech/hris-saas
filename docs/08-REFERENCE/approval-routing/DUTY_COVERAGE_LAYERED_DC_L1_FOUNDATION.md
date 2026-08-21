---
title: Duty Coverage Layered Approval DC-L1 Foundation
document_type: evidence
status: HISTORICAL
module: shift-work-mode
concern: duty-coverage-layered-approval
phase: DC-L1
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - migrations/20260817_approval_routing_phase3.sql
  - services/approval_routing/absence_coverage.py
  - services/duty_coverage.py
  - tests/test_approval_routing_phase3_absence_coverage.py
---

# Duty Coverage Layered Approval DC-L1 Foundation

## Additive persistence

Phase 3 adds `duty_coverage_coordinator_assignments`, `leave_duty_coverage_links`,
and immutable `leave_duty_coverage_link_events`. The migration is additive and
creates no active policy, coordinator responsibility, or tenant opt-in.

Coordinator responsibility is Employee-bound and validates tenant, matching user,
active Assignment, canonical Site/Client scope, effective period, and overlap.
The link has unique active Leave/duty and active case constraints, while its
snapshot stores only routing/link context; existing Duty Coverage case revision and
state remain domain-owned.

## Rehearsal and invariants

The disposable SQLite Phase 3 suite proves idempotent migration, immutable events,
backup/restore, empty rollback, exactly-once link start, duplicate-link protection,
cross-tenant/scope denial, expired responsibility denial, and default-off/no-write.
The extended empty-only `rollback_schema` includes these Phase 3 tables and rejects
non-empty rollback before any drop.

## Result

Existing cases are not backfilled or mutated. The focused verification recorded in
`APPROVAL_ROUTING_PHASE3_ABSENCE_COVERAGE.md` is 9 PASS and the Duty Coverage plus
Routing foundation regression is 19 PASS, both with 0 FAIL/SKIP.
