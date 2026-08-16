---
title: Duty Coverage Tukar Jaga Phase 5 Emergency Apply and Review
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
  - tests/test_duty_coverage_phase5_emergency.py
  - tests/test_duty_coverage_phase4_apply.py
  - tests/test_duty_coverage_phase3_planned.py
  - tests/test_duty_coverage_phase2_candidates.py
  - tests/test_duty_coverage_phase1_foundation.py
---

# Duty Coverage / Tukar Jaga — Phase 5 Emergency Apply and Review

Execution date: 2026-08-16  
Implementation actor: Codex  
Authorization: user instruction `jalankan phase 5`  
Target tenant/database mutation: not performed  
Test storage: disposable local SQLite databases

## 1. Outcome

Phase 5 adds the backend/API emergency path for last-minute Duty Coverage and a
retrospective review workflow. The dedicated command may create a missing
replacement roster, transform an unlocked off-day roster, or override a locked
off-day roster. It can never overwrite a scheduled non-off-day roster.

Every successful emergency apply writes only the canonical `employee_rosters`
schedule authority, records `EMERGENCY_APPLIED`, and immediately places the case in
`REVIEW_PENDING` with a 24-hour SLA. Review may approve to `REVIEWED` or reject to
`REVIEW_REJECTED`, but the emergency applier cannot review the same case.

No new migration was required: Phase 1 already provisioned emergency actor/time,
review due/reviewer/time/note, state, event, claim, snapshot, and index fields.

## 2. Runtime Surface and Permission

```text
GET  /dashboard/admin/rosters/duty-coverage/cases/<case_key>/emergency
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/emergency-apply
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/review
```

- detail/history requires `duty_coverage.view` and remains readable while the
  feature mutation switch is off;
- apply requires `duty_coverage.emergency_apply`;
- review requires `duty_coverage.emergency_review`;
- authenticated tenant and supervisor site scope are server-derived;
- `client_admin` receives no Duty Coverage permission by default;
- apply and review mutations run inside caller-owned `BEGIN IMMEDIATE`
  transactions.

## 3. Mandatory Emergency Inputs

Emergency Apply requires:

- expected case revision and idempotency request key;
- opaque candidate key plus latest deterministic freshness token;
- `explicit_confirmation=true`;
- confirmation method `in_person`, `phone`, or `chat`;
- non-empty confirmation note;
- emergency reason code `emergency`, `no_show`, or `sick`;
- non-empty reason note.

Email and Indonesian-format telephone values are redacted before notes enter event
history. The server calculates and records `time_to_shift_start_minutes` and the
target shift start; the client cannot submit a final state or computed timing.

## 4. Atomic Emergency Trace

One transaction performs:

```text
validate mode/status/revision/request/explicit confirmation/reason
-> compare-and-set APPLY_CLAIMED
-> re-resolve origin, candidate, Assignment, Shift, Work Mode, and freshness
-> give committed Attendance evidence hard-blocker precedence
-> re-read replacement roster and classify none/off-day/conflict
-> insert or controlled off-day update
-> verify locked_at is byte-for-byte retained when locked override is used
-> persist replacement identities, before/after snapshots, reason, consent,
   emergency actor/time, apply time, review due time
-> record roster event and EMERGENCY_APPLIED
-> transition EMERGENCY_APPLIED -> REVIEW_PENDING
-> record REVIEW_REQUIRED and commit once
```

Injected failures after claim, before Attendance check, after roster write, after
case apply, after emergency event, after review-pending transition, and after review
event all restored the complete case, roster, and event collections on rollback.

## 5. Locked Roster and Attendance Race

The dedicated emergency update accepts an existing row only when it is active,
scheduled, tenant-valid off-day. Its conditional update binds both `updated_at` and
the original `locked_at`; the update does not write the lock column. A post-write
assertion also compares before/after lock values before the transaction may commit.

Generic roster edit remains unable to mutate the locked result. The regression test
attempted a normal manual upsert after emergency apply and proved source,
source-reference, and lock unchanged.

The check-in race rehearsal used two SQLite connections:

1. Attendance acquired the write lock and inserted a canonical check-in event;
2. the competing emergency transaction could not acquire its write claim;
3. after Attendance committed, emergency retry re-read candidate evidence;
4. apply failed with `coverage_attendance_snapshot_locked`;
5. the Attendance event remained and the case/rosters stayed unchanged.

No Attendance, Leave, Assignment, Timesheet, Overtime, Payroll, or notification row
is fabricated by the emergency service.

## 6. Review, SLA, and Alerts

Review requires a separate actor, expected revision, request key, approve/reject
decision, and sanitized note. Exact replay returns the persisted result without a
second review event. The same applier receives `coverage_review_self_denied`.

Emergency detail calculates a read-only effective `REVIEW_OVERDUE` state after the
24-hour due time and exposes a critical `coverage_review_overdue` alert. When an
overdue case is reviewed, the transaction first persists `REVIEW_OVERDUE` and its
event, then appends `REVIEW_COMPLETED` and the final review result.

Detail also exposes `coverage_apply_anomaly` if the replacement roster is missing,
belongs to another tenant, or no longer has matching
`source=duty_coverage/source_reference=case_key`. This is diagnostic only; it does
not silently rewrite roster history.

## 7. Idempotency, Ownership, and Reload Evidence

- exact emergency replay does not duplicate roster or events;
- a competing tab with the old revision fails stale;
- exact review replay does not duplicate review/overdue events;
- original duty roster is unchanged;
- replacement Assignment, target Shift/site/client, and Work Mode snapshot are
  preserved in the canonical roster;
- inserted and locked-override results are readable after a new connection;
- Attendance work-plan resolution reads an inserted emergency replacement from
  canonical roster even when the retrospective review result is rejection; recovery
  is a separate controlled Phase 7 command, never an implicit review side effect.

## 8. Automated Verification

Final focused Phase 5 gate:

```text
5 passed, 0 failed, 0 skipped in 17.04 seconds
```

Combined Duty Coverage Phase 1–5 gate before the final isolated kill-switch test
addition:

```text
25 passed, 0 failed, 0 skipped in 83.21 seconds
```

Expanded local dependency/downstream gate across 44 selected suites after all
Phase 5 changes:

```text
300 passed, 0 failed, 1 skipped in 957.46 seconds (00:15:57)
```

The expanded gate covers Duty Coverage, feature control, Assignment, Shift/Roster,
Rotation/Crew, Work Mode, Leave, Attendance event/calculation/correction/writer,
Timesheet, Overtime, and Payroll. The one skip is the pre-existing local HTTPS
rehearsal requiring optional cryptography tooling, not a skipped Phase 5 test. No
production or tenant 19 data was touched.

Python compilation and scoped `git diff --check` passed. The repository-wide docs
validator still reports exactly five pre-existing Employee Import Phase 4–8 files
whose metadata uses the legacy invalid status `COMPLETE`; exact-set scoped
validation passed with no Duty Coverage, canonical Shift/Work Mode, roadmap, or
Phase 5 evidence finding.

## 9. Residual Boundary

- Phase 5 is JSON API/backend only; the operator workspace and browser E2E are
  Phase 6.
- Notification intent is audit metadata; delivery/outbox integration is Phase 6.
- Safe recovery and the actual Timesheet block for unresolved/overdue review are
  Phase 7; a rejected review intentionally does not rewrite roster history.
- Abuse-rate metrics, automatic alert delivery, and stronger cross-database
  concurrency hardening are Phase 8.
- PostgreSQL/hosted behavior and target-environment migration remain unproven.
- Rest/hour/consecutive-day/certification/position remain explicit
  `not_evaluated` until their canonical policy owners exist.

## 10. Phase 5 Gate

- dedicated permission and explicit confirmation/reason: proven;
- locked off-day override with retained lock and before/after audit: proven;
- scheduled/non-eligible roster fail-closed through candidate and apply guards:
  proven;
- committed Attendance evidence wins the race: proven;
- immediate mandatory review, self-review denial, approve/reject, SLA overdue, and
  anomaly visibility: proven;
- replay, competing tab, failure injection, and full rollback: proven;
- protected owner rows and canonical Attendance resolver: proven;
- Phase 6 UI authorization: requires a new user instruction.
