---
title: Timesheet and Overtime
document_type: canonical
status: ACTIVE
module: timesheet-overtime
owner: time-review
last_verified: 2026-08-29
verified_against_commit: worktree
supersedes:
  - docs/08-REFERENCE/attendance-payroll/PAYROLL_ATTENDANCE_CUTOFF_FLOW.md
code_references:
  - app.py
  - tests/test_canonical_timesheet_ds3.py
  - tests/test_overtime_engine_ds4.py
---

# Timesheet and Overtime

Timesheet owns reviewed/approved/locked attendance periods and entries. Overtime owns policies, requests, calculations, approval history, and period locks. These gates convert Attendance calculations into payroll-ready authority.

Payroll must not bypass required approvals or locks. Status is `PARTIAL` until target-environment operational handling of review, approval, lock, retry, and rollback is evidenced.

HR Management exposes `Work Time` as a permission-aware sidebar child. Within that
workspace, Timesheet and Overtime are parent binder tabs. Each retains its existing
route, authorization, lifecycle, and domain ownership.

Assignment Phase E membuktikan Timesheet key dan lookup memakai canonical
`employee_id`; `employee_user_id`/email yang tersimpan hanya snapshot/account
metadata dan bukan sumber Assignment identity atau Payroll authority.
