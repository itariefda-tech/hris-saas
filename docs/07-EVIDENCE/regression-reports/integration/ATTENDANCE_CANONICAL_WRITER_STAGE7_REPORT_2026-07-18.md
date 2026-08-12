---
title: "Attendance Canonical Writer Stage 7 Report"
document_type: evidence
status: HISTORICAL
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Attendance Canonical Writer Stage 7 Report

Date: 2026-07-18

Status: READY for Stage 7 feature-flagged writer bridge review.

Scope:

- Check-in/checkout writer may touch canonical Attendance context for the first time in this stage.
- Legacy `attendance` write remains preserved.
- Canonical `attendance_events` linkage is additive and feature-flagged.
- Report/payroll cutover remains closed until Stage 8.

Feature Flag:

- `ATTENDANCE_CANONICAL_WRITER_ENABLED`
- Default: off.
- Enabled behavior: after legacy `attendance` insert succeeds, the writer creates an additive canonical `attendance_events` row linked by `source_record_id` and `source_request_id = attendance:<id>`.
- Disabled behavior: writer keeps legacy behavior and does not create Stage 7 canonical event linkage.

Runtime Rules Implemented:

- Legacy `attendance` remains the preserved compatibility row.
- Canonical resolver is consulted only behind the feature flag.
- New canonical event snapshot uses canonical `employee_id`, assignment as-of-date, `site_id`, `client_id`, `tenant_id`, and work-plan context where ready.
- `branch_id` remains compatibility metadata and is not used as the canonical operational location authority.
- Canonical event metadata records `official_report_payroll_cutover = false`.

Verification:

```text
$env:ATTENDANCE_CANONICAL_WRITER_ENABLED='1'; python -m flask --app app attendance-canonical-writer-data-quality-report --json-output
```

Result summary:

- `ready_for_stage7`: true
- `feature_flag_enabled`: true
- `reversible_path`: true
- `legacy_attendance_preserved`: true
- `official_report_payroll_cutover`: false
- `blocker_count`: 0
- `warning_count`: 0

Checks:

- `canonical_writer_events_without_legacy_attendance`: 0 blocker rows.
- `canonical_writer_scope_mismatch`: 0 blocker rows.
- `legacy_attendance_without_stage7_event`: 0 warning rows in the current local report run.

Targeted Tests:

```text
python -m py_compile app.py tests\test_attendance_writer_stage7.py
python -m pytest tests/test_attendance_writer_stage7.py -q --tb=short
python -m pytest tests/test_attendance_writer_stage7.py tests/test_attendance_correction_stage6.py tests/test_attendance_calculation_stage5.py tests/test_attendance_event_stage4.py tests/test_work_plan_stage3.py tests/test_attendance_context_stage2.py -q --tb=short
```

Result:

- 4 passed.
- 23 passed for Stage 2 through Stage 7 targeted regression.

Current Recommendation:

Review Stage 7 explicitly before enabling `ATTENDANCE_CANONICAL_WRITER_ENABLED` outside a controlled environment. After review, enable the flag for limited check-in/checkout parity observation only. Keep report/payroll on existing paths until Stage 8 defines and verifies the downstream output contract.
