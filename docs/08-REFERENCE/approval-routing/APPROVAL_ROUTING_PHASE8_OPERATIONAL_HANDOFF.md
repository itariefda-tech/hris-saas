---
title: Approval Routing Operational Handoff and Target Pilot Pack
document_type: active
status: ACTIVE
module: saas-platform
concern: approval-routing-delegation
phase: 8
last_verified: 2026-08-20
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/approval_routing/foundation.py
  - services/approval_routing/absence_coverage.py
  - services/duty_coverage.py
  - docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L5_ROLLOUT.md
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE9_OPERATOR_RUNBOOK.md
---

# Approval Routing Operational Handoff and Target Pilot Pack

## Purpose and boundary

This is a non-mutating handoff checklist for the first authorized target pilot of
Approval Routing and layered Duty Coverage. It does not authorize tenant activation,
policy creation, employee/roster mutation, deployment, or external communication.
Only the named change authority may approve each execution checkpoint.

Local disposable readiness is recorded in
`docs/08-REFERENCE/approval-routing/DUTY_COVERAGE_LAYERED_DC_L5_ROLLOUT.md`.
External rollout remains `HOLD` until this pack is completed and explicitly signed.

## Required owners

| Decision | Named owner | Recorded approval | Required before |
| --- | --- | --- | --- |
| Business scope and participant consent | Product + HR | pilot scope record | any target data access |
| Target tenant/type/site selection | HR Operations | tenant/site identifier | feature or policy activation |
| Change window and operator | Operations | start/end window and operator | any mutation |
| Backup and restore verification | Database/Operations | backup path, checksum, restore result | any mutation |
| Incident and rollback authority | Operations lead | contact and decision authority | feature or policy activation |
| Permission/tenant review | Security or delegated reviewer | reviewer and result | pilot start |
| Final pilot acceptance | Product + HR + Operations | all three sign-offs | scope expansion |

A missing name, date, or approval blocks the pilot. Technical access does not replace
business authorization.

## Preflight checklist

Complete these checks against the selected target before enabling anything:

- [ ] Confirm environment classification: local development, staging, or production.
- [ ] Confirm target tenant, approval type `duty_coverage_planned`, Client/Site, and
      a single bounded pilot window.
- [ ] Confirm the feature is default-off before the window and capture effective
      global switch, tenant entitlement, and active routing-policy state.
- [ ] Capture counts for Duty Coverage cases, events, outbox rows, and affected
      canonical `employee_rosters`; record expected baseline.
- [ ] Create a native backup, record its absolute protected location and SHA-256, and
      restore it to a separate disposable target. Require integrity `ok`, zero
      foreign-key errors, and baseline count parity.
- [ ] Confirm no unrelated active Leave, Attendance, Timesheet, Overtime, or Payroll
      period will be affected by the bounded pilot scope.
- [ ] Confirm Admin, Supervisor, Coordinator, requester, and emergency reviewer are
      distinct users where separation of duties requires it.
- [ ] Confirm operator has access to the existing Duty Coverage operations, audit,
      notification outbox, and rollback/recovery procedures.

## Authorized pilot sequence

Execute in order, stopping immediately at any failed assertion:

1. Enable only the approved tenant/type/scope feature and create or activate the
   approved routing policy. Record policy/assignment/responsibility keys.
2. Confirm Supervisor and Coordinator visibility is scoped; verify direct Admin route
   denial for non-Admin personas.
3. Run one planned flow: request -> coordinator decision/consent -> Supervisor
   decision -> canonical Apply. Verify no second schedule authority is written.
4. Confirm audit events, notification intent/delivery, revision handling, and reload
   state. Do not bulk approve or retry a stale decision without reloading.
5. If separately approved, run one emergency flow. Verify it reaches
   `REVIEW_PENDING` before a distinct reviewer performs retrospective review.
6. Verify the affected `employee_rosters` record only through the canonical owner and
   compare it with the preflight snapshot.
7. Capture operator feedback for Admin, Coordinator, Supervisor, and reviewer before
   any scope expansion.

## Kill switch, incident, and rollback

**Immediate stop conditions:** incorrect tenant/scope visibility, unexpected roster
mutation, failed domain/routing consistency, exhausted notification retry, failed
backup/restore, unexplained audit gap, or any security/permission anomaly.

1. Stop new routing mutations by disabling the approved tenant/scope policy or the
   approved feature switch according to the named change authority.
2. Do not delete events, policy history, assignments, cases, or audit records.
3. Preserve request keys, task/case keys, revisions, timestamps, actor identities,
   error codes, and relevant redacted logs for incident review.
4. For a planned applied coverage case, use the existing Duty Coverage recovery owner
   only when its proof/revision guard allows exact restoration. Do not edit
   `employee_rosters` directly.
5. For emergency coverage, keep the retrospective review and recovery evidence; do
   not bypass the `REVIEW_PENDING` lifecycle.
6. Restore the native backup only under the named rollback authority and only after
   confirming scope, impact, and recovery decision. Validate integrity/FK/count parity
   after restore.
7. Keep external rollout `HOLD` until Product, HR, and Operations jointly accept the
   incident outcome or authorize a new pilot window.

## Sign-off record

| Checkpoint | Owner | Name | Date/time | Decision | Evidence link |
| --- | --- | --- | --- | --- | --- |
| Preflight and target scope | Product + HR |  |  | pending |  |
| Backup and restore | Operations |  |  | pending |  |
| Security/permission review | Security reviewer |  |  | pending |  |
| Planned pilot result | Operations + HR |  |  | pending |  |
| Emergency pilot result, if approved | Operations + HR |  |  | not started |  |
| Scope expansion or hold | Product + HR + Operations |  |  | HOLD |  |

## Current status

The pack is ready for manual completion. A tenant-19/Site-20 **disposable clone**
pilot was executed on 2026-08-20 with explicit user authorization: planned and
emergency flows, kill-switch, IDOR, notification, backup/restore, and recovery all
passed (`2 PASS, 0 FAIL, 0 SKIP`). The active database was rechecked afterwards with
integrity `ok`, zero foreign-key errors, and zero tenant-19 Duty Coverage
cases/events/outbox/rosters.

This is not a target-active pilot and does not complete the sign-off matrix. No active
tenant feature entitlement or routing policy was changed. The next technical action
remains blocked until named owners approve a concrete target-active change window and
recovery path.
