---
title: Payroll
document_type: canonical
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md
  - docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
code_references:
  - app.py
  - payroll_engine.py
  - tests/test_payroll_source_ds5.py
  - tests/test_attendance_payroll_playwright_e2e.py
---

# Payroll

Payroll owns payroll records, employee payroll profiles as calculation inputs, generation/review/cutoff behavior, and exports. Its official time authority is approved/locked Timesheet plus approved Overtime/locked period derived from canonical Attendance calculations.

`official_calculation_source` is `approved_timesheet_and_overtime`. Legacy attendance rows, raw events alone, or employee payroll-profile placeholders cannot authorize final calculation.

Status is `PARTIAL`: canonical local test coverage exists, while production cutover, environment-specific approvals, and operational rollback evidence remain separate.

Assignment Phase E meneruskan exact Employee ID yang sudah dipilih ke resolver
authority Payroll. Final authority lookup tetap menggunakan approved/locked
Timesheet milik `employee_id` tersebut dan locked Overtime period; email hanya input
profil/pay-cycle compatibility, bukan penghubung Assignment atau sumber perhitungan.
