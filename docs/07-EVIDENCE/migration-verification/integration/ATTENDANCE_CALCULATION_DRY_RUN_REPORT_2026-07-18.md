---
title: "Attendance Calculation Dry-Run Report"
document_type: evidence
status: HISTORICAL
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Attendance Calculation Dry-Run Report

Date: 2026-07-18

Command:

```powershell
python -m flask --app app attendance-calculation-dry-run-report --employee-email admin@example.com --start-date 2026-07-18 --end-date 2026-07-18 --json-output
```

Status: READY for STAGE 5 contract review.

Summary:

- Mode: dry-run only
- Persisted: false
- Blockers: 0
- Warnings: 0
- Database: `D:\Github\hris-saas-1\presensi.db`
- Driver: sqlite

Implemented calculation contract:

| Area | Stage 5 behavior |
| --- | --- |
| Work-date derivation | Uses explicit `work_date` from `attendance_events` or legacy `attendance.date`. |
| Scheduled versus actual | Reads Stage 3 work-plan contract and compares with event punches. |
| Late/early/gross/net/break/overnight | Produces daily `late_minutes`, `early_checkout_minutes`, `gross_work_minutes`, `break_minutes`, `net_work_minutes`, and `is_overnight`. |
| Multiple punches | Dry-run policy is `earliest_checkin_latest_checkout`. |
| Recalculation version | Uses `stage5.dry_run.v1` and deterministic `calculation_key`. |
| Dry-run parity | Reads `attendance_events` first and falls back to legacy `attendance`; no report/payroll cutover. |

Recommendation:

Proceed to STAGE 6 correction/approval design only after reviewing the dry-run output shape. Keep calculation dry-run separate from official attendance reports/payroll until STAGE 8, and keep check-in/checkout writer cutover gated for STAGE 7.
