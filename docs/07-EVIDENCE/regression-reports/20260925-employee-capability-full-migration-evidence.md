---
title: Employee Capability full migration local evidence
document_type: evidence
status: COMPLETE-LOCAL-PRODUCTION-APPLY-PENDING
module: employee/work-rules
last_verified: 2026-09-25
verified_against_commit: worktree
code_references:
  - app.py
  - tests/test_employee_capability_full_migration.py
---

# Employee Capability full migration — local evidence

## Outcome

The full migration and legacy availability retirement path is implemented locally.
No production database, live Attendance row, deployment, or Android source was changed.

## Pre-migration proof

- source SQLite `quick_check`: `ok`;
- source foreign-key check: empty;
- consistent SQLite backup created on drive D:;
- Phase 4 rollback rehearsal passed for tenants 1, 2, and 3;
- projected writes: tenant 1 = 0, tenant 2 = 5, tenant 3 = 1;
- legacy regulation fingerprints were unchanged and rollback fingerprints matched.

## Disposable full cutover proof

- tenant 1: 1 setting, 14 values;
- tenant 2: 6 settings, 50 values;
- tenant 3: 2 settings, 22 values;
- total: 3 active cutover markers, 9 settings, 86 values;
- post-cutover SQLite integrity: `ok`;
- post-cutover foreign-key check: empty;
- `attendance`, `attendance_events`, and `attendance_calculations` fingerprints were
  identical before and after each tenant migration;
- source `presensi.db` SHA-256 remained unchanged during the disposable apply;
- Android Attendance response fields remain available and are projected from canonical
  capability decisions after cutover.
- the Policies/Leave Policy authoring surface redirects to Shift after tenant cutover;
  its tab and legacy availability controls are no longer rendered, while Shift, Break
  Time, and Holiday remain available.

## Automated verification

- full migration, admin builder, and legacy adapter regression: `13 passed, 1 skipped`;
- capability shadow/Phase 4, Leave Policy, Break, Work Rules, and Attendance Policy UI
  regression: `39 passed`;
- `python -m py_compile app.py`: passed;
- `git diff --check`: passed.

Production migration remains a separate data operation. It must create a target-local
backup and use a fresh target-local preflight checksum before `--confirm-cutover`.
