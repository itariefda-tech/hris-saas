---
title: Duty Coverage Phase 7 Downstream Integration and Safe Recovery
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - services/duty_coverage.py
  - app.py
  - static/js/duty_coverage_phase6.js
  - tests/test_duty_coverage_phase7_recovery.py
  - tests/test_duty_coverage_phase6_playwright_e2e.py
  - tests/test_attendance_calculation_stage5.py
  - tests/test_canonical_timesheet_ds3.py
  - tests/test_overtime_engine_ds4.py
  - tests/test_attendance_payroll_integration.py
  - tests/test_shift_rotation_preview_rcr2.py
---

# Duty Coverage — Phase 7 Downstream Integration and Safe Recovery

Execution date: 2026-08-16
Implementation actor: Codex
Authorization: user instruction `lanjut jalankan phase 7`
Test storage: disposable local SQLite databases

## 1. Outcome

Phase 7 adds an explicit, audited safe-recovery command without creating a new
schedule or downstream owner. A planned `APPLIED` case, or an emergency case whose
retrospective review has reached `REVIEWED`/`REVIEW_REJECTED`, can restore the exact
pre-apply roster state only while no downstream evidence exists.

The operator action requires both `duty_coverage.cancel` and the apply permission
for the case mode (`duty_coverage.apply` or `duty_coverage.emergency_apply`), a
mandatory reason, explicit confirmation, current revision, and the tenant/site
scope already used by the case. An unresolved emergency review cannot be bypassed
through recovery.

## 2. Recovery Contract

Recovery revalidates the persisted replacement roster against the complete
`replacement_after_snapshot_json`, `source='duty_coverage'`, and the case key.

- If apply inserted a new replacement roster, the case reference is detached and
  that exact row is deleted in the same transaction.
- If apply transformed an off-day row, every snapshotted roster field is restored
  to `replacement_before_snapshot_json`, including Work Mode provenance, lock,
  actor, and timestamp fields.
- The case transitions through `RECOVERY_REQUIRED` to terminal `CLOSED`.
- Immutable `RECOVERY_REQUESTED` and `RECOVERY_COMPLETED` events retain request,
  reason, checksums, operation, actor, and history evidence.
- Request-key replay is idempotent. Any failure before claim, after roster recovery,
  or after event append rolls the transaction back completely.

Recovery never reverses Leave, Assignment, Attendance, Timesheet, Overtime, or
Payroll data.

## 3. Downstream Blockers and Incident Guidance

The service refuses automatic recovery when any of these records touches the
replacement employee and duty date:

- raw/legacy Attendance event or active Attendance Calculation;
- active Timesheet entry;
- Overtime request or active locked Overtime period;
- Payroll record whose period includes the duty date.

The API and UI identify the owner-specific correction path. Once Attendance or
later evidence exists, operators must preserve the historical roster and use
Attendance Correction, Timesheet reopen/correction, Overtime period reopen, or
Payroll correction/recalculation as appropriate. Duty Coverage does not mutate or
silently invalidate those owners.

## 4. Attendance and Authority Proof

Automated tests prove that the replacement employee's readiness resolves the
applied `employee_rosters` row, including an overnight shift whose checkout falls
on the following calendar day while retaining the original work date. The absent
employee remains `on_leave` when Leave is approved and becomes `absent` through
Attendance expectation when that Leave is cancelled and no punch exists.

The dependency gate proves the existing authority chain remains:

```text
attendance_events
-> attendance_calculations
-> approved/locked Timesheet
-> approved Overtime + locked period
-> Payroll official_calculation_source = approved_timesheet_and_overtime
```

Rotation regeneration's existing-roster preservation regression also remains
green; it does not overwrite the Duty Coverage roster authority.

## 5. UI and Browser Evidence

The Roster `Penggantian` detail shows a `Safe Recovery` section with blocker and
incident guidance. `Pulihkan Roster` appears only when the server reports recovery
eligible and the actor holds both required permissions. The modal requires a
reason and explicit confirmation.

Chromium E2E completes Emergency Apply, review by a different user, recovery, and
reload. The persisted case remains `CLOSED`, the inserted roster is absent, and a
single immutable `RECOVERY_COMPLETED` event remains.

## 6. Automated Verification

Final local results:

```text
Phase 7 focused domain/API/recovery:       14 PASS, 0 FAIL, 0 SKIP in 88.77s
Duty Coverage Phase 1–7 non-browser:      46 PASS, 0 FAIL, 0 SKIP in 264.66s
Duty Coverage browser flows:               2 PASS, 0 FAIL, 0 SKIP in 66.61s
Attendance/Timesheet/Overtime/Payroll/
Rotation dependency gate:                54 PASS, 0 FAIL, 0 SKIP in 228.15s
```

Focused coverage includes pre-apply cancel, inserted-row recovery, exact unlocked
and locked off-day
restore, apply-equivalent permission, idempotent replay, three injected rollback
boundaries, Attendance/Timesheet/Overtime/Payroll denials, emergency review gate,
Leave/no-show precedence, replacement readiness, and overnight date boundary.

## 7. Residual Boundary

Phase 7 does not add two-person recovery approval beyond requiring the existing
cancel/recovery plus mode-equivalent apply permissions. It also does not automate
post-evidence correction, reopen downstream records, or prove PostgreSQL/hosted
behavior. Security/concurrency observability hardening remains Phase 8; broader
browser/performance/operational drills remain Phase 9; controlled external rollout
remains Phase 10.
