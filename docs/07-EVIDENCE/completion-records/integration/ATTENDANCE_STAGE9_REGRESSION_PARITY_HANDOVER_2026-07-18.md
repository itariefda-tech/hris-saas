---
title: "Attendance Stage 9 Regression, Parity, Cleanup, and Handover"
document_type: evidence
status: HISTORICAL
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Attendance Stage 9 Regression, Parity, Cleanup, and Handover

Date: 2026-07-18

Status: HANDOVER READY with documented residual broad-regression items. Official report/payroll cutover remains disabled.

## Scope Completed

- Added Stage 9 parity checklist CLI.
- Compared existing Attendance report counts, CSV compatibility metadata, existing Payroll calculation fields, and Stage 8 downstream contract.
- Used a real local canonical employee for parity smoke check.
- Kept report/payroll official consumers on existing paths.
- Documented operational commands and known limitations.

## CLI

```text
python -m flask --app app attendance-stage9-parity-checklist --employee-id <employees.id> --period YYYY-MM --json-output
python -m flask --app app attendance-stage9-parity-checklist --employee-email <email> --start-date YYYY-MM-DD --end-date YYYY-MM-DD --json-output
```

## Local Canonical Employee Parity Smoke

Employee used:

- `employee_id`: 1
- `employee_email`: `rahmat@gmail.com`
- `tenant_id`: 7
- `client_id`: 3
- `site_id`: 3

Command:

```text
python -m flask --app app attendance-stage9-parity-checklist --employee-id 1 --period 2026-07 --json-output
```

Result summary:

- `ready_for_handover`: true
- `official_report_payroll_cutover`: false
- `mismatches`: 0
- Attendance report present days matched Stage 8 contract.
- Attendance report late days matched Stage 8 contract.
- Payroll attendance days, working days, late days, absent days, and under-minimum work days matched Stage 8 payroll input contract.
- CSV legacy columns remained preserved and candidate metadata columns are declared.

Important data note:

- The local employee has no attendance events in July 2026 and shift/work-plan schedule is incomplete, so parity matched on a zero-attendance/absence scenario. This is acceptable for smoke/handover, but not enough for cutover approval.

## Verification

Targeted Stage 2 through Stage 9:

```text
python -m pytest tests/test_attendance_stage9_parity.py tests/test_attendance_downstream_stage8.py tests/test_attendance_writer_stage7.py tests/test_attendance_correction_stage6.py tests/test_attendance_calculation_stage5.py tests/test_attendance_event_stage4.py tests/test_work_plan_stage3.py tests/test_attendance_context_stage2.py -q --tb=short
```

Result:

- 28 passed.

Template integrity:

```text
python -m pytest tests/test_jinja_template_integrity.py -q
```

Result:

- 4 passed.

Stage 9 targeted:

```text
python -m py_compile app.py tests\test_attendance_stage9_parity.py
python -m pytest tests/test_attendance_stage9_parity.py -q --tb=short
```

Result:

- 2 passed.

## Broad Regression Notes

Command:

```text
$env:DISABLE_PLATFORM_OWNER_SEED='1'; python -m pytest tests/test_attendance_payroll_integration.py -q --tb=short
```

Result:

- 19 passed.
- 3 failed.

Residual failures:

- `test_attendance_report_accepts_site_id_and_exposes_site_id`: endpoint returned 403 in the broad fixture.
- `test_attendance_forensic_export_and_face_match_reference_hash`: CSV now starts with document identity header (`Company,-`) before forensic columns.
- `test_advanced_reporting_endpoints_return_analytics`: endpoint returned 403 in the broad fixture.

Setup note:

- Without `DISABLE_PLATFORM_OWNER_SEED=1`, the same broad file fails earlier because `_init_db()` seeds platform owner `users.id=1`, while the legacy fixture also inserts `users.id=1`.

## Cleanup and Artifact Audit

Artifacts added/extended:

- Stage 2 resolver/report: used by Stage 5, Stage 7, Stage 8, and Stage 9.
- Stage 3 work-plan contract: used by Stage 5 calculation and Stage 8 summary.
- Stage 4 `attendance_events`: used by Stage 5 calculation and Stage 7 feature-flagged writer bridge.
- Stage 5 calculation dry-run: used by Stage 8 downstream contract.
- Stage 6 correction/approval dry-run linkage: preserved for future recalculation review.
- Stage 7 canonical writer bridge: feature-flagged by `ATTENDANCE_CANONICAL_WRITER_ENABLED`.
- Stage 8 downstream output contract: read-only, consumed by Stage 9 parity checklist.
- Stage 9 parity checklist: compares existing report/payroll behavior with Stage 8 contract.

No official report/payroll cutover was performed.

## Handover State

Operational commands:

```text
python -m flask --app app attendance-context-data-quality-report --json-output
python -m flask --app app work-plan-data-quality-report --json-output
python -m flask --app app attendance-event-data-quality-report --json-output
python -m flask --app app attendance-calculation-dry-run-report --employee-id <employees.id> --start-date YYYY-MM-DD --end-date YYYY-MM-DD --json-output
python -m flask --app app attendance-correction-data-quality-report --json-output
python -m flask --app app attendance-canonical-writer-data-quality-report --json-output
python -m flask --app app attendance-downstream-contract-report --employee-id <employees.id> --period YYYY-MM --json-output
python -m flask --app app attendance-stage9-parity-checklist --employee-id <employees.id> --period YYYY-MM --json-output
```

Cutover status:

- Check-in/checkout canonical writer bridge: available behind `ATTENDANCE_CANONICAL_WRITER_ENABLED`.
- Official Attendance report cutover: not enabled.
- Official Payroll cutover: not enabled.

Known limitations:

- Local real-employee parity used a zero-attendance period; positive attendance parity is covered by seeded tests.
- Local employee has incomplete shift/work-plan setup for July 2026.
- Broad payroll integration has 3 residual failures documented above.
- Existing manual approval writer is still not cut over to the exact same canonical event bridge as self-service check-in/checkout.

Current Recommendation:

Stop here for this integration pass. Do not enable official report/payroll cutover from this state. The completed handover package is ready for human review with the documented residual broad-regression items.
