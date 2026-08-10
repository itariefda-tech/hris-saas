---
title: Reporting
document_type: canonical
status: ACTIVE
module: reporting
owner: reporting
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/ADVANCED_REPORTING.md
  - docs/90-ARCHIVE/legacy-documentation/Roadmap_advance-reporting.md
code_references:
  - app.py
  - tests/test_report_export_portal_ds6.py
---

# Reporting

Reporting owns read-only projections, filters, exports, templates, and schedules. It does not own Employee, Assignment, Attendance, or Payroll facts; every report must use the current canonical domain source and tenant/permission scope.

Status is `PARTIAL` because reporting routes/tables/tests exist while full parity across evolving downstream contracts is not globally proven.

