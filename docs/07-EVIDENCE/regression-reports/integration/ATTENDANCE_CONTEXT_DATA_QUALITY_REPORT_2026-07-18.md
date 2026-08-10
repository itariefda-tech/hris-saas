---
title: "Attendance Context Data Quality Report"
document_type: evidence
status: HISTORICAL
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Attendance Context Data Quality Report

Date: 2026-07-18

Command:

```powershell
python -m flask --app app attendance-context-data-quality-report --json-output
```

Database:

- `D:\Github\hris-saas-1\presensi.db`
- Driver: `sqlite`

## Outcome

The local database is ready for the read-only Stage 2 Attendance context resolver.

Summary:

- Ready for Stage 2: yes
- Blockers: 0
- Warnings: 1

## Check Summary

| Check | Severity | Count |
| --- | --- | ---: |
| Active assignments missing canonical employee_id | blocker | 0 |
| Assignments missing canonical site | blocker | 0 |
| Assignment client_id conflicts with site.client_id | blocker | 0 |
| Assignment branch_id differs from canonical site_id | warning | 1 |
| Attendance rows without resolvable canonical employee_id | blocker | 0 |
| Attendance employee_id conflicts with employee_email | blocker | 0 |
| Attendance branch_id differs from canonical site_id | warning | 0 |
| Roster employee_user_id cannot map to one canonical employee | blocker | 0 |

## Warning Rows

### Assignment Branch Compatibility

| assignment_id | site_id | branch_id |
| ---: | ---: | ---: |
| 1 | 3 | 4 |

Interpretation:

- This matches the known Assignment compatibility warning.
- It is not a blocker for the read-only Attendance context resolver.
- Attendance must treat `branch_id` as compatibility metadata and must not use it to choose operational location.

## Recommendation

Proceed to Stage 3 only after reviewing the Stage 2 implementation and tests.

Do not cut over check-in/checkout yet. The new resolver is intentionally read-only and not wired into runtime Attendance writers.
