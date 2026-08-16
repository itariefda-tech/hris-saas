---
title: Duty Coverage Tukar Jaga Phase 4 Canonical Apply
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
  - tests/test_duty_coverage_phase4_apply.py
  - tests/test_duty_coverage_phase3_planned.py
  - tests/test_duty_coverage_phase2_candidates.py
  - tests/test_duty_coverage_phase1_foundation.py
---

# Duty Coverage / Tukar Jaga — Phase 4 Canonical Apply

Execution date: 2026-08-16  
Implementation actor: Codex  
Authorization: user instruction `oke lanjut jalankan phase 4`  
Target tenant/database mutation: not performed  
Test storage: disposable local SQLite databases

## 1. Outcome

Phase 4 completes the planned flow from an approved Duty Coverage case to the
canonical `employee_rosters` schedule authority. It does not create a parallel
schedule table and does not alter the original employee's roster.

Supported apply shapes are:

```text
APPROVED planned case + replacement has no roster
-> insert one canonical scheduled replacement roster

APPROVED planned case + replacement has an unlocked off-day roster
-> transform that same row in place and retain before/after evidence
```

Locked off-day override and all emergency behavior remain reserved for Phase 5.
A scheduled non-off-day roster, Attendance evidence, stale candidate, invalid
Assignment, non-approved Leave, or cross-tenant compatibility row fails closed.

## 2. Runtime Surface and Permission

```text
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/planned/apply
permission: duty_coverage.apply
feature: duty_coverage_tukar_jaga, global plus tenant toggle
transaction: BEGIN IMMEDIATE -> service -> COMMIT or full ROLLBACK
```

The actor tenant comes from the authenticated session. Site access is checked
before the write transaction, and every case/roster lookup used by apply is scoped
again by tenant. Foreign-tenant cases are concealed; actors without the apply
permission receive a denial.

## 3. Atomic Transaction Trace

The caller owns one transaction for the entire command:

```text
validate request key and expected revision
-> find exact idempotency replay
-> compare-and-set APPLY_CLAIMED and increment revision
-> append APPLY_CLAIMED event
-> re-resolve selected candidate and deterministic freshness
-> re-read Leave readiness
-> revalidate original duty/Shift/Work Mode
-> re-read replacement Assignment/Roster/Attendance conflicts
-> insert roster or transform unlocked off-day row
-> capture canonical after snapshot
-> compare-and-set case APPLIED and increment revision
-> append ROSTER_CREATED or OFF_DAY_ROSTER_REPLACED
-> append PLANNED_APPLIED
-> commit
```

Five injected failures were tested after claim, after roster write, after case
update, after roster event, and after applied event. Caller rollback restored the
complete case, roster, and event collections at every boundary.

## 4. Canonical Roster Contract

The replacement roster copies the target duty's date, Shift, site, client, and
explicit versioned Work Mode context. It uses the replacement employee's dated
Assignment, never the absent employee's Assignment. Provenance is persisted as:

```text
source = duty_coverage
source_reference = <opaque case key>
work_mode_policy_id/version_id = target duty policy version
work_mode_policy_snapshot = complete immutable policy snapshot
work_mode_resolution_provenance.strategy = duty_coverage_planned_apply
```

For a missing roster, the before snapshot is `{"state":"absent"}`. For an
unlocked off-day row, the stored before and after snapshots share the same roster
ID and prove the in-place transformation. The original duty roster is byte-for-byte
unchanged.

Existing generic Roster bulk update is prevented from overwriting the applied
coverage row. Rotation/Crew existing-roster precedence is covered by the expanded
regression gate.

## 5. Revalidation and Failure Behavior

Apply revalidates within the write transaction:

- planned case status, revision, confirmation, and approval;
- original roster, active Shift, tenant, and strict Work Mode version key;
- selected candidate identity and freshness;
- dated replacement Assignment and same-site/client scope;
- linked Leave current canonical approval/readiness;
- replacement roster state and lock;
- Attendance events, calculations, and compatible legacy evidence.

Stable negative outcomes include stale revision/candidate, Leave not ready,
Attendance conflict, roster conflict/race, locked roster permission requirement,
permission denial, and cross-tenant concealment. A deliberately inconsistent
foreign-tenant compatibility roster remains unchanged and causes a safe unique-row
race response instead of being adopted or re-tenanted.

## 6. Idempotency and Concurrency Evidence

Each command requires an 8–128 character request key. The command checksum binds
the case, candidate freshness token, and planned-apply action.

- exact replay returns the persisted APPLIED case and roster with
  `idempotent_replay=true`;
- replay does not append a second apply event or create another roster;
- a competing tab using the old revision and another key fails stale;
- compare-and-set claim and finalization protect both revision boundaries;
- SQLite write serialization maps database-lock contention to the stable
  `coverage_apply_in_progress` response.

## 7. Protected Owners and Downstream Read

Full-row before/after assertions prove apply does not write:

```text
assignments
leave_requests
attendance_events
attendance_calculations
attendance
timesheets
overtime_requests
payroll
notifications
```

After commit and a new connection, Attendance's canonical work-plan resolver reads
the replacement row from `employee_rosters`, reports `source=roster`, preserves the
replacement Assignment, and resolves the copied Shift and `ONSITE` Work Mode.

## 8. Automated Verification

Focused Phase 4 gate after tenant hardening:

```text
6 passed, 0 failed, 0 skipped in 24.62 seconds
```

Combined Duty Coverage Phase 1–4 gate before the final isolated tenant-query
hardening:

```text
19 passed, 0 failed, 0 skipped in 64.63 seconds
```

Expanded local dependency/downstream gate across 43 selected suites after all
Phase 4 code and test changes:

```text
295 passed, 0 failed, 1 skipped in 940.70 seconds (00:15:40)
```

The expanded gate covers Duty Coverage, feature control, Assignment, Shift/Roster,
Rotation/Crew, Work Mode, Leave, Attendance event/calculation/correction/writer,
Timesheet, Overtime, and Payroll. The one skip is the existing local HTTPS
rehearsal in `test_attendance_local_release_verification.py`, which requires
optional cryptography tooling. A focused `-rs` rerun of the browser-related suites
confirmed 10 PASS and that exact one SKIP. Phase 4 has no UI until Phase 6 and its
API, database, and downstream behavior all ran. No production or tenant 19 data
was touched.

Python compilation and scoped `git diff --check` passed. The repository-wide docs
validator still reports exactly five pre-existing Employee Import Phase 4–8 files
whose metadata uses the legacy invalid status `COMPLETE`; no Duty Coverage,
canonical Shift/Work Mode, roadmap, or Phase 4 evidence finding was introduced.

## 9. Residual Boundary

- Phase 4 exposes the JSON apply endpoint; the operator workspace and browser E2E
  are Phase 6 scope.
- Locked off-day and emergency apply remain unavailable until Phase 5 adds the
  dedicated permission, reason, retained-lock, snapshot guard, and retrospective
  review contract.
- Notification intent is audit metadata, not delivery proof.
- PostgreSQL/hosted database behavior and target-environment migration remain
  unproven.
- Rest/hour/consecutive-day/certification/position rules remain explicit
  `not_evaluated` until canonical policy owners exist.

## 10. Phase 4 Gate

- canonical insert and unlocked off-day transformation: proven;
- transaction rollback at every mutation boundary: proven;
- exact replay and competing-tab behavior: proven;
- original duty and protected domain owners unchanged: proven;
- replacement roster persistence and Attendance resolver read: proven;
- tenant/site/permission/stale/Attendance/Leave/lock negative paths: proven;
- Rotation/Bulk overwrite regression: proven;
- Phase 5 emergency/locked override authorization: requires a new user instruction.
