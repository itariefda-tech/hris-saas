---
title: Duty Coverage Tukar Jaga Phase 3 Planned Coordination
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage-tukar-jaga
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - services/duty_coverage.py
  - app.py
  - tests/test_duty_coverage_phase3_planned.py
  - tests/test_duty_coverage_phase2_candidates.py
  - tests/test_duty_coverage_phase1_foundation.py
---

# Duty Coverage / Tukar Jaga — Phase 3 Planned Coordination

Execution date: 2026-08-16  
Implementation actor: Codex  
Authorization: user instruction `lanjut phase 3`  
Roster apply mutation: not implemented  
Target-environment rollout: not performed

## 1. Outcome

Phase 3 completes backend coordination for a planned Duty Coverage case through
`APPROVED`, without writing the canonical Roster or mutating Leave. The flow now
supports:

```text
create from scheduled roster (Phase 1)
or create from tenant/site/date-safe Leave CTA
-> candidate preview
-> select/change candidate
-> record coordinator-attested consent
-> READY
-> PENDING_APPROVAL
-> APPROVED or REJECTED
-> optional pre-apply CANCELLED
```

Phase 3 deliberately stops before roster apply. Every response reports
`roster_apply_available=false`.

## 2. Runtime Surface

```text
POST /dashboard/admin/rosters/duty-coverage/cases/from-leave
GET  /dashboard/admin/rosters/duty-coverage/cases/<case_key>/planned
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/planned/candidate
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/planned/confirmation
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/planned/coordinate
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/planned/decision
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/planned/cancel
```

Action permissions remain separate:

- create/select/confirmation/ready/submit: `duty_coverage.coordinate`;
- approve/reject: `duty_coverage.approve`;
- cancel: `duty_coverage.cancel`;
- reload-safe detail: `duty_coverage.view`.

All mutations also require the effective global plus tenant feature toggle. History
and planned detail remain readable while the toggle is off, consistent with the
Phase 1 kill-switch contract. Supervisor access is restricted by
`supervisor_sites`; a foreign tenant/site is concealed as not found.

## 3. Leave Ownership and Readiness

The CTA resolver derives Leave ownership through stable `employee_id` and the
Employee tenant, then verifies site snapshot, date range, and exactly one matching
scheduled roster. Name/email are not identity keys.

Leave remains read-only. Phase 3 distinguishes two approvals:

```text
Duty Coverage APPROVED = operational coordinator/approver accepts the replacement
Leave approved          = Leave owner authorizes the absence
```

A case may reach Duty Coverage `APPROVED` while Leave is `pending`, as frozen in
Phase 0. Its detail then returns `leave_ready_for_apply=false`. Only an approved,
still scope-valid Leave returns readiness true. Rejected, cancelled, missing,
deleted, or mismatched Leave remains not ready. Phase 4 must re-read and enforce
this inside the apply transaction.

Tests changed the linked Leave externally through `pending`, `approved`, `rejected`,
and `cancelled`; planned detail reflected each current canonical state without
writing the Leave row.

## 4. Candidate Selection and Consent

Selection accepts only the Phase 2 case-bound opaque `candidate_key` plus its
freshness token and an expected case revision. The server resolves the key back to
an active dated Assignment and re-evaluates all Phase 2 blockers. Raw Employee or
Assignment IDs from a client are not accepted as a selector.

Candidate freshness now covers duty/origin context, Assignment/identity timestamps,
and conflict evidence, but is independent of case revision. Case revision is a
separate compare-and-set input. This prevents a successful selection from making
its own candidate evidence stale while still detecting concurrent case changes.

Coordinator-attested consent allows only:

- `in_person`;
- `phone`;
- `chat`.

`self_service` remains deferred because no employee confirmation UI exists. A
sanitized note and server timestamp are mandatory. The current method/actor/time is
stored on the case; the consent note and candidate freshness are retained in the
immutable `CONFIRMATION_RECORDED` event. Email addresses and Indonesian-format
phone numbers in the note are replaced with explicit redaction markers before the
event is written.

Changing a selected candidate before apply:

- appends `CANDIDATE_REPLACED` without overwriting earlier events;
- returns the case to `DRAFT`;
- clears active consent and approval fields;
- preserves the previous candidate and selection evidence in event history.

## 5. State, Idempotency, and Reload Safety

Every mutation requires `expected_revision`. The case update uses a conditional
tenant/id/revision/status statement and the audit event is appended in the same
caller-owned transaction.

Every Phase 3 command also requires an 8–128 character `request_key`. Its payload
checksum is stored in immutable event details:

- exact replay returns the persisted detail with `command_replayed=true`;
- the same key with a different payload returns
  `coverage_idempotency_conflict`;
- a stale revision with a new key returns `coverage_stale_revision`.

This is the JSON/API equivalent of PRG for Phase 3: mutation responses provide a
canonical `detail_url`, GET detail is persistence-backed, and browser/network replay
does not duplicate commands. The HTML workspace and literal form redirect remain a
Phase 6 UI concern.

## 6. Audit and Notification Intent

Phase 3 appends stable events:

```text
CASE_CREATED_FROM_LEAVE
CANDIDATE_SELECTED / CANDIDATE_REPLACED
CONFIRMATION_RECORDED
CASE_READY
APPROVAL_REQUESTED
APPROVED / REJECTED
CANCELLED
```

Each Phase 3 event records a logical notification intent with an audience such as
coordinator, planned approver, replacement Employee, or original Employee. It does
not write the legacy `notifications` table and does not claim delivery. Actual
outbox/delivery integration remains Phase 6.

## 7. Transaction and No-Mutation Evidence

An injected event-write failure occurred after the candidate case update. The
caller rollback restored the original case row and event count exactly, proving no
partial candidate selection.

Valid, invalid, stale, replayed, approved, rejected, cancelled, and
candidate-replaced flows compared complete before/after rows for:

```text
employee_rosters
assignments
leave_requests
attendance_events
attendance_calculations
timesheets
overtime_requests
payroll
notifications
```

All were unchanged by Duty Coverage commands. No roster with
`source='duty_coverage'` was created.

## 8. Automated Verification

Targeted Phase 1–3 gate:

```text
14 passed, 0 failed, 0 skipped in 46.75 seconds
```

Expanded local dependency/downstream gate across 36 selected suites:

```text
267 passed, 0 failed, 0 skipped in 616.44 seconds (00:10:16)
```

Coverage includes Duty Coverage service/API/security/rollback, Assignment, Leave,
Shift/Roster, Rotation/Crew, Work Mode, Attendance event/calculation/correction,
Timesheet, Overtime, and Payroll source/integration. All suites use disposable local
test databases; tenant production data was not touched.

Post-documentation verification:

- Python compilation and scoped diff checks: passed;
- scoped Duty Coverage/canonical documentation validation: passed;
- repository-wide `tests/test_validate_docs.py`: 1 failed only because five
  unchanged Employee Import Phase 4–8 evidence files still use the legacy invalid
  metadata status `COMPLETE`;
- an exact-set assertion proved no Phase 3, Duty Coverage, roadmap, or canonical
  status document finding exists. The final targeted run occurred after consent-note
  email/phone redaction was added; the 267-test expanded gate preceded only that
  isolated sanitization hardening.

## 9. Residual Risks and Boundary

- No Roster apply exists; an `APPROVED` case has no schedule effect in Phase 3.
- Candidate key resolution may scan paginated site candidates during selection;
  production cardinality must be calibrated in Phase 9.
- Request-key replay lookup scans the small per-case immutable event history; an
  indexed command ledger is deferred unless production measurements justify it.
- Notification intent is audit metadata, not a delivery queue or delivery proof.
- No HTML workspace/browser E2E exists; Phase 3 proves JSON persistence/reload.
- PostgreSQL and hosted-environment behavior remain unproven.
- Rest/hour/consecutive/certification/position remain explicit `not_evaluated`.

## 10. Phase 3 Gate

- planned case from roster or Leave CTA: complete locally;
- candidate select/change plus preserved history: proven;
- coordinator consent and permission separation: proven;
- pending/approved/rejected/cancelled Leave readiness: proven read-only;
- READY/PENDING_APPROVAL/APPROVED/REJECTED/CANCELLED: proven;
- idempotent replay, stale revision, reload detail, and rollback: proven;
- no Roster/Leave/downstream mutation: proven;
- Phase 4 canonical apply authorization: requires a new user instruction.
