---
title: Attendance
document_type: canonical
status: ACTIVE
module: attendance
owner: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/attendance-payroll/ATTENDANCE_ARCHITECTURE.md
  - docs/90-ARCHIVE/superseded-audits/attendance-payroll/ATTENDANCE_CORE_ENTERPRISE_ALIGNMENT_AUDIT_2026-08-02.md
code_references:
  - app.py
  - tests/test_attendance_payroll_playwright_e2e.py
  - tests/test_attendance_auto_checkout.py
---

# Attendance

Attendance owns proof/readiness, check-in/out and breaks, immutable `attendance_events`, derived `attendance_calculations`, policies/devices, correction/manual-request history, auto-checkout processing, and audit evidence.

Daily schedule/work-mode context is consumed from the Shift & Work Mode owner. Approved leave/corrections affect eligibility or calculation through their own workflow. The legacy `attendance` table may remain for compatibility but is not Payroll authority.

Status is `PARTIAL`: local automated flows exist, but physical GPS/camera/device behavior, deployment scheduler registration, and target-environment operations require separate evidence.

