---
title: "Attendance Correction Approval Dry-Run Linkage Report"
document_type: evidence
status: HISTORICAL
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Attendance Correction Approval Dry-Run Linkage Report

Date: 2026-07-18

Command:

```powershell
python -m flask --app app attendance-correction-data-quality-report --json-output
```

Status: READY for STAGE 6 contract review.

Summary:

- Mode: correction/approval design plus dry-run linkage only
- Official report/payroll cutover: false
- Check-in/checkout writer cutover: false
- Blockers: 0
- Warnings: 0
- Database: `D:\Github\hris-saas-1\presensi.db`
- Driver: sqlite

Implemented correction contract:

| Area | Stage 6 behavior |
| --- | --- |
| Correction history and approval | Adds `attendance_correction_requests` and `attendance_correction_histories` with draft, submit, approve, reject, and cancel transitions. |
| Before/after/reason/actor | Stores immutable `before_json`, `after_json`, `reason`, requester, reviewer, and history snapshots. |
| Recalculation | Links each correction to Stage 5 dry-run preview via `dry_run_calculation_key`, `dry_run_before_json`, and `dry_run_after_json`. |
| Payroll/report lock interaction | Tracks `payroll_lock_status` and `report_lock_status` for later downstream handling. |

Recommendation:

Proceed to STAGE 7 only after reviewing the correction contract and explicitly approving writer integration. Stage 7 may connect check-in/checkout to canonical context and raw event contracts, but should remain feature-flagged/reversible until Stage 8 report/payroll cutover is separately validated.
