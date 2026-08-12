---
title: "Work Plan Data Quality Report"
document_type: evidence
status: HISTORICAL
module: reporting
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Work Plan Data Quality Report

Date: 2026-07-18

Command:

```powershell
python -m flask --app app work-plan-data-quality-report --json-output
```

Status: READY for STAGE 3 follow-up review.

Summary:

- Blockers: 0
- Warnings: 0
- Database: `D:\Github\hris-saas-1\presensi.db`
- Driver: sqlite

Checks:

| Check | Severity | Count | Meaning |
| --- | --- | ---: | --- |
| `rosters_missing_canonical_employee` | blocker | 0 | Roster rows have canonical `employee_id` bridge. |
| `roster_canonical_employee_overlap` | blocker | 0 | No active duplicate roster for one canonical employee/date. |
| `roster_assignment_identity_mismatch` | blocker | 0 | Roster identity matches Assignment identity. |
| `roster_assignment_scope_mismatch` | blocker | 0 | Roster tenant/client/site scope matches Assignment scope. |
| `roster_shift_missing_or_inactive` | blocker | 0 | Roster shift references are active. |
| `shift_hours_missing` | warning | 0 | Active working shifts have start/end time. |
| `roster_shift_not_available_for_site` | blocker | 0 | Roster shift is allowed for explicit site availability. |
| `employee_schedules_supporting_source` | info | 1 | Legacy `employee_schedules` remains a supporting source; current row count is 0. |

Recommendation:

Proceed to STAGE 4 only after reviewing the Stage 3 contract and test evidence. Keep check-in/checkout unchanged until STAGE 7; next safe work is defining immutable Attendance Event contract and idempotency/duplicate behavior.
