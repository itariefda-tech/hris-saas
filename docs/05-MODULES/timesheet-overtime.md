---
title: Timesheet and Overtime
document_type: canonical
status: ACTIVE
module: timesheet-overtime
owner: time-review
last_verified: 2026-08-10
verified_against_commit: 92ddc03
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

