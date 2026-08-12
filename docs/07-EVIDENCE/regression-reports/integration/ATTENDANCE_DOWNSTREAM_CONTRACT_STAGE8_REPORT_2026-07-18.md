---
title: "Attendance Downstream Contract Stage 8 Report"
document_type: evidence
status: HISTORICAL
module: attendance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Attendance Downstream Contract Stage 8 Report

Date: 2026-07-18

Status: READY for Stage 8 contract review in seeded/validated data, but official report/payroll cutover remains closed.

Scope:

- Build a read-only Attendance downstream output contract.
- Map Stage 5 calculation dry-run into report/payroll-ready summary fields.
- Preserve existing report, CSV, and payroll runtime paths.
- Do not rebuild Payroll.

Contract Version:

- `stage8.downstream_contract.v1`

CLI:

```text
python -m flask --app app attendance-downstream-contract-report --employee-id <employees.id> --start-date YYYY-MM-DD --end-date YYYY-MM-DD --json-output
python -m flask --app app attendance-downstream-contract-report --employee-email <email> --period YYYY-MM --json-output
```

Contract Sections:

- `attendance_summary_contract`: scheduled days, present days, absent days, late days/minutes, early leave days/minutes, missing punch days, net work minutes, under-minimum days, off days, unresolved schedule/assignment counts, calculation version, and source summary.
- `csv_export_contract`: required metadata columns for future export compatibility while preserving legacy columns.
- `payroll_input_contract`: payroll-ready attendance payload that keeps `official_calculation_source = existing_payroll_path` and `candidate_calculation_source = attendance_downstream_contract`.
- `timesheet_boundary`: explicitly out of scope.
- `overtime_boundary`: candidate-only; payable overtime still needs a separate approved owner.

Safety Gates:

- `dry_run_only = true`
- `official_report_payroll_cutover = false`
- `no_payroll_rebuild = true`
- Canonical `employee_id` is required before downstream report/payroll contract review.

Local Data-Quality Note:

The local CLI run with `stage5@test.local` correctly returned `ready_for_stage8 = false` because that email does not resolve to a canonical employee in the current local DB. This is expected and intentional: Stage 8 downstream payroll/report contract must not be considered ready without canonical employee identity.

Verification:

```text
python -m py_compile app.py tests\test_attendance_downstream_stage8.py
python -m pytest tests/test_attendance_downstream_stage8.py -q --tb=short
python -m pytest tests/test_attendance_downstream_stage8.py tests/test_attendance_writer_stage7.py tests/test_attendance_correction_stage6.py tests/test_attendance_calculation_stage5.py tests/test_attendance_event_stage4.py tests/test_work_plan_stage3.py tests/test_attendance_context_stage2.py -q --tb=short
```

Result:

- Stage 8 targeted tests: 3 passed.
- Stage 2 through Stage 8 targeted regression: 26 passed.

Current Recommendation:

Review Stage 8 output fields against the exact existing Attendance report, CSV export, and Payroll V2 expectations before any consumer cutover. The safest next step is Stage 9 regression/cleanup/handover plus a parity checklist using real seeded employees with canonical `employee_id`; only after that should report/payroll cutover be considered.
