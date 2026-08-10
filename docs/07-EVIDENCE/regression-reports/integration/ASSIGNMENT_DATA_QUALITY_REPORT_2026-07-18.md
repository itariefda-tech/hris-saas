---
title: "Assignment Data Quality Report"
document_type: evidence
status: HISTORICAL
module: assignment
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Assignment Data Quality Report

Date: 2026-07-18

Latest command:

```powershell
python -m flask --app app assignment-data-quality-report --json-output
```

Database:

- `D:\Github\hris-saas-1\presensi.db`
- Driver: `sqlite`

## Outcome

The target database remains ready after additive Assignment identity schema/backfill from a blocker perspective.

Summary:

- Ready for additive schema/backfill: yes
- Blockers: 0
- Warnings: 1

## Check Summary

| Check | Severity | Count |
| --- | --- | ---: |
| Duplicate user emails | blocker | 0 |
| Duplicate employee emails | blocker | 0 |
| Duplicate active employment work emails | blocker | 0 |
| Assignments missing user | blocker | 0 |
| Assignment user email does not map to exactly one employee email | blocker | 0 |
| Assignment employee_id missing after additive backfill | blocker | 0 |
| Assignment employee_id email conflicts with employee_user_id email | blocker | 0 |
| Assignment user email maps to multiple employment work emails | blocker | 0 |
| Assignments missing site | blocker | 0 |
| Assignment client_id conflicts with site client_id | blocker | 0 |
| Assignment branch_id differs from site_id | warning | 1 |
| Assignment rows with branch_id equal to site_id | info | 0 |
| Pending assignment email identity ambiguity | blocker | 0 |

## Warning Rows

### Assignment Branch Compatibility

One assignment row has `branch_id` different from `site_id`.

| assignment_id | site_id | branch_id | site_name |
| ---: | ---: | ---: | --- |
| 1 | 3 | 4 | Head Office - Main Office |

Interpretation:

- This is not a blocker for additive `employee_id` backfill.
- This row must be treated as branch compatibility metadata, not operational source of truth.
- Before removing or rewriting branch compatibility behavior, classify whether `branch_id=4` is a legacy branch snapshot, provisioning artifact, or stale value.

## Recommendation

Proceed to STAGE 3 AssignmentRepository/AssignmentService, while keeping a branch compatibility note for `assignment_id=1`.

Do not remove `employee_user_id` or `branch_id` yet. The next stage should wrap the additive identity contract in AssignmentRepository/AssignmentService and keep legacy route behavior compatible.
