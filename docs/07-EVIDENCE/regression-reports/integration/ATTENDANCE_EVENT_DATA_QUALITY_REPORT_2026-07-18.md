---
title: "Attendance Event Data Quality Report"
document_type: evidence
status: HISTORICAL
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Attendance Event Data Quality Report

Date: 2026-07-18

Command:

```powershell
python -m flask --app app attendance-event-data-quality-report --json-output
```

Status: READY for STAGE 4 contract review.

Summary:

- Blockers: 0
- Warnings: 0
- Database: `D:\Github\hris-saas-1\presensi.db`
- Driver: sqlite

Checks:

| Check | Severity | Count | Meaning |
| --- | --- | ---: | --- |
| `attendance_events_missing_core_fields` | blocker | 0 | Raw events have required immutable contract fields. |
| `attendance_events_invalid_type_or_source` | blocker | 0 | Event type/source values are within the Stage 4 contract. |
| `attendance_events_missing_context` | warning | 0 | Events retain at least one employee identity. |
| `attendance_events_missing_proof_metadata` | warning | 0 | Self-service/device events preserve proof metadata when present. |
| `attendance_events_missing_punch_rows` | info | 1 | Missing punches are represented by explicit event types; current row count is 0. |

Recommendation:

Proceed to STAGE 5 as a dry-run calculation contract only. Do not cut over check-in/checkout writers yet; keep `attendance_events` as an additive contract foundation until Stage 7 writer integration.
