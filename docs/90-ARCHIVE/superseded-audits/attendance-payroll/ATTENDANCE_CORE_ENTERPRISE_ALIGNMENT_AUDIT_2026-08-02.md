---
title: "Attendance Core Enterprise Alignment Audit Findings"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Attendance Core Enterprise Alignment Audit Findings

Date: 2026-08-02
Scope: Holiday Calendar, Break Management, Attendance Processing, Attendance Regularization, Leave Management.
Mode: source, schema, CLI data-quality, regression-test, and Playwright browser audit. Last implementation/verification update: 2026-08-06. The Playwright runner falls back to an installed system Chrome/Edge binary when the bundled Chromium binary is unavailable.

## Executive Status

| Module | Status | Action |
| --- | --- | --- |
| Holiday Calendar | AUTOMATED VERIFIED | CRUD/API/UI, edit/archive/reload browser flow, recurring yearly calculation, effective period, scope, and Attendance Processing integration are covered by automated tests. |
| Break Management | AUTOMATED VERIFIED | Optional Break Management CRUD/edit/archive/reload browser flow and policy fallback/calculation contract are covered by automated tests. |
| Attendance Processing | AUTOMATED VERIFIED | Materialized auto-checkout and explicit early-check-in contracts are regression-tested. The isolated canonical browser flow now proves GPS capture, final calculation, Timesheet approval/lock, Overtime approval/period lock, and Payroll official-source authority through reload and database assertions. Deployment scheduler and physical-device behavior remain external release checks, not application-code blockers. |
| Attendance Regularization | AUTOMATED VERIFIED | Employee V2 request-only Draft -> Submitted -> Cancelled browser lifecycle and persistence are covered; approval-capable internals remain compatibility-only. |
| Leave Management | PRODUCTION-READY / AUTOMATED VERIFIED | Leave Policy and Employee V2 Draft -> Submitted -> Cancelled browser lifecycle are covered while preserving internal approval compatibility. |

## Evidence Snapshot

- Schema exists locally for `holidays`, `attendance_policies`, `attendance_events`, `attendance_calculations`, `attendance_correction_requests`, `manual_attendance_requests`, `leave_requests`, `timesheets`, and related tables.
- Local row counts are sparse: `holidays`, `attendance_events`, `attendance_calculations`, `attendance_correction_requests`, `manual_attendance_requests`, `leave_requests`, `timesheets`, and `employee_rosters` all have 0 rows in `presensi.db`; `attendance_policies`, `assignments`, `sites`, and `employees` each have 1 row.
- Attendance Processing rules are in backend helpers, especially `_attendance_calculation_day_result`, `_attendance_holiday_context`, `_attendance_leave_context`, `_attendance_calculated_break_minutes`, and canonical persistence helpers.
- Existing Attendance Architecture doc already points the canonical chain to `attendance_events -> attendance_calculations -> timesheets -> overtime -> payroll`.

## Findings

### F-01 Holiday Calendar is CRUD/API-integrated and targeted browser-verified

- Severity: Medium
- Status: fixed / automated-verified
- Category: missing / inconsistent
- Evidence: `holidays` table now keeps `tenant_id`, `client_id`, `site_id`, `holiday_date`, `holiday_type`, `pay_status`, `status`, `effective_from`, `effective_to`, `recurrence_type`, and actor columns. Calculation reads active one-time and yearly recurring holidays through `_attendance_holiday_context`.
- Implementation: added Holiday Calendar as a child tab under HR Management `Schedule Rules`, retained `/dashboard/admin/holidays` as a compatibility redirect, added API endpoints under `/api/holidays`, archive action, tenant/client/site scope validation, audit logging, and regression tests.
- Design correction: shift off day and Holiday Calendar both affect whether a date is counted as a working day, but ownership differs. Shift off day is schedule/roster pattern; Holiday Calendar is a date-specific exception that can override the schedule.
- Impacted chain: HR Management Schedule Rules -> Holiday Calendar -> `/api/holidays` -> `holidays` -> `_attendance_holiday_context` -> `_attendance_calculation_day_result` -> `attendance_calculations`.
- Verification: targeted Playwright E2E now covers create, reload persistence, edit, archive, archived filtering, and JavaScript runtime errors. Recurring holiday calculation remains covered by backend pytest.
- Recommendation: retain a short visual responsive smoke before release; no repeat manual CRUD proof is required unless the deployment environment differs materially.

### F-02 Break Management is now optional child contract with policy fallback

- Severity: Medium
- Status: fixed / automated-verified
- Category: optional child contract
- Evidence: `attendance_policies` still contains compatibility break fields, and `break_schedules` now adds scoped optional break schedule rows for client/site/employee plus optional shift matching. `tenant_id` remains internal ownership metadata only and is not exposed as a Break Management scope. Calculation resolves active Break Management first and falls back to `_attendance_break_policy_from_policy` when no schedule matches.
- Design correction: Break Management is not a mandatory primary module. It is an optional override for enterprise break rules. If a tenant ignores the Break Management form, Attendance Processing remains compatible with existing policy-level break configuration.
- Impacted chain: HR Management Policies -> Break Management -> `/api/break-schedules` -> `break_schedules` -> `_resolve_break_schedule_with_conn` -> `_attendance_calculated_break_minutes` -> `attendance_calculations.break_minutes`.
- Verification: targeted Playwright E2E now covers create, reload persistence, edit, archive, archived filtering, basic mobile visibility, and JavaScript runtime errors. Break precedence and immutable snapshot behavior remain covered by backend pytest.
- Recommendation: retain a short real-device visual smoke; do not repeat the automated CRUD flow manually unless deployment-specific behavior differs.

### F-03 Attendance Processing application flow is automated-verified

- Severity: Medium
- Status: fixed / automated-verified
- Category: UX-runtime / downstream authority
- Evidence: tests pass for event contract, materialized/idempotent auto-checkout, explicit early check-in, calculation, correction, canonical Timesheet, Overtime engine, and admin Timesheet/Overtime UI. Backend rules cover late, early check-in, early checkout, missing checkout, gross/net minutes, break deduction, holiday precedence, leave precedence, roster/off-day, and inactive employee handling.
- Browser evidence: `tests/test_attendance_payroll_playwright_e2e.py` runs against an isolated database and a real browser. It clicks employee GPS check-in/check-out, reloads Attendance, finalizes the canonical calculation, then clicks through Timesheet generate/submit/approve, Overtime create/approve/period-lock, and Payroll generate. It asserts HTTP responses, UI state after reload, no `pageerror`, persisted locks, and Payroll `official_source` authority in the database.
- External boundary: the repository proves the processor and CLI behavior, but cannot prove that a particular deployment scheduler invokes the CLI or that production phone GPS/camera permissions work.
- Impacted chain: Attendance event -> `attendance_events` -> `_attendance_calculation_day_result` -> `attendance_calculations` -> Timesheet/Report/Payroll contracts.
- Recommendation: use this as the automated application checkpoint. First modernize the stale legacy integration suite to isolated canonical fixtures, then add the canonical Playwright flow to CI. After that, run an automated staging scheduler/worker rehearsal using disposable data; the staging step needs deployment-environment authorization/configuration.

### F-04 Attendance Regularization has two paths and status semantics do not match this phase

- Severity: High
- Status: fixed / automated-verified
- Category: duplicate / inconsistent
- Evidence: `attendance_correction_requests` and `attendance_correction_histories` exist with correction dry-run linkage. Legacy/manual flow also exists through `manual_attendance_requests`. Current correction statuses include `DRAFT`, `PENDING`, `APPROVED`, `REJECTED`, and `CANCELLED`.
- Gap: prompt requires request-only lifecycle with Draft, Submitted, Cancelled and no approval. Existing canonical correction still contains approval/review semantics; removing it would break compatibility and tests, so this must be aligned by adapter/UX rather than deletion.
- Implementation: added Employee Dashboard V2 Attendance Regularization form and history under Attendance Permission; added employee-scoped `/api/attendance/regularizations` list/create, `/submit`, and `/cancel`; exposed draft Submit and Cancel actions from the employee-facing log; mapped internal `PENDING` to Submitted in employee-facing payload while keeping approval statuses internal for legacy compatibility.
- Impacted chain: Manual/correction UI/API -> `manual_attendance_requests` or `attendance_correction_requests` -> correction event overlay -> dry-run/canonical recalculation.
- Verification: Playwright now covers Draft -> Submitted -> Cancelled, reload persistence, UI refresh after mutation, and database status persistence.
- Recommendation: keep admin Approval Workflow integration as a separate future phase.

### F-05 Leave Management is adapted for employee lifecycle and scoped leave types

- Severity: High
- Status: fixed / automated-verified
- Category: adapter / compatibility
- Evidence: `/api/leave/create`, `/api/leave/request`, `/api/leave/my`, `/api/leave/pending`, `/api/leave/approve`, and `/api/leave/reject` exist. `leave_requests` has employee, assignment, client, site, status, approver, and attachment fields. Attendance check-in blocks approved leave and calculation reads approved leave. `leave_policies` now controls whether Annual, Sick, Permission, Special, and Unpaid leave are enabled for client/site/employee scope.
- Implementation: create route accepts `request_action=draft|submit`, draft stores `draft`, submit stores approval-compatible `pending`, and employee-owned submit/cancel endpoints move Draft -> Submitted and Draft/Submitted -> Cancelled. Employee-facing payload exposes `status_label`, `can_submit`, and `can_cancel`; admin approval queue remains limited to internal `pending`.
- Compatibility: stored leave type values remain legacy-compatible `izin`/`sakit` where required by existing consumers, and internal `approved`/`rejected` remains available for admin approval and downstream Attendance Calculation. Only `approved` leave is treated as an official attendance blocker.
- Verification: Playwright now covers the employee Draft -> Submitted -> Cancelled click-flow and persistence after reload; server-rendered selectors, API lifecycle, approval queue, and attendance blocker behavior remain covered by backend regression.
- Impacted chain: HR Management Policies -> Leave Policy -> `leave_policies` -> Employee Attendance Permission UI -> `/api/leave/request` -> `leave_requests` -> `_attendance_leave_context` / dashboards.
- Recommendation: use F-05 as the production handoff checkpoint, then run a short real-device visual smoke before release sign-off.

### F-06 Canonical operational browser chain is automated-verified

- Severity: Medium
- Status: fixed / automated-verified
- Category: UX-runtime / downstream authority
- Evidence: Employee Attendance group contains permission/report/check/selfie surfaces; admin Timesheet/Overtime UI exists; manual attendance template exists; Holiday Calendar admin UI now exists under HR Management `Schedule Rules`.
- Evidence: targeted browser mutation and persistence coverage now exists for Holiday Calendar, Break Management, Leave, and Regularization.
- Evidence: the full isolated Attendance capture/processing -> Timesheet -> Overtime -> Payroll flow now has automated browser, network, reload, and final database authority assertions.
- External boundary: real-device proof capture, detailed visual responsive review, and deployment scheduler invocation were intentionally not executed in this no-manual phase.
- Recommendation: add this Playwright flow to CI and run an automated staging scheduler rehearsal. Keep physical-device and subjective visual checks as explicit release-environment risks rather than claiming they were automated.

## Endpoint Inventory

| Area | Endpoint / route | Method | Status |
| --- | --- | --- | --- |
| Attendance capture | `/api/attendance/checkin` | POST | Existing |
| Attendance capture | `/api/attendance/checkout` | POST | Existing |
| Attendance state | `/api/attendance/today` | GET | Existing |
| Attendance state | `/api/attendance/summary` | GET | Existing |
| Attendance regularization | `/api/attendance/regularizations` | GET/POST | Existing request-only employee API |
| Attendance regularization | `/api/attendance/regularizations/<request_id>/submit` | POST | Existing request-only employee API |
| Attendance regularization | `/api/attendance/regularizations/<request_id>/cancel` | POST | Existing request-only employee API |
| Attendance regularization | `/api/attendance/manual` | POST | Existing legacy/manual path |
| Attendance regularization | `/api/attendance/pending` | GET | Existing approval-oriented path |
| Attendance regularization | `/api/attendance/approve` | POST | Existing approval-oriented path |
| Attendance regularization | `/api/attendance/reject` | POST | Existing approval-oriented path |
| Forensic review | `/api/attendance/forensic/<record_id>` | GET | Existing |
| Forensic review | `/api/attendance/forensic/<record_id>/review` | POST | Existing |
| Leave request | `/api/leave/create`, `/api/leave/request` | POST | Existing legacy create |
| Leave list | `/api/leave/my` | GET | Existing |
| Leave queue | `/api/leave/pending` | GET | Existing approval-oriented path |
| Leave approval | `/api/leave/approve`, `/api/leave/reject` | POST | Existing approval-oriented path |
| Leave policy | `/dashboard/admin/policies?tab=policies&policy_child_tab=leave-policy` | GET | Existing HR Management child UI |
| Leave policy | `/dashboard/admin/policies/leave-policy/save` | POST | Existing scoped toggle save |
| Timesheet | `/api/timesheets/generate`, `/api/timesheets`, `/api/timesheets/<id>` | POST/GET | Existing canonical downstream |
| Overtime | `/api/overtime/policies`, `/api/overtime/requests`, `/api/overtime/periods/<timesheet_id>`, `/api/overtime/periods/<timesheet_id>/<action>` | POST/GET | Existing downstream with period-state reload readback |
| Holiday Calendar | `/dashboard/admin/policies?tab=shift&shift_tab=holiday-calendar` | GET | Existing HR Management Schedule Rules child UI |
| Holiday Calendar | `/dashboard/admin/holidays` | GET | Compatibility redirect to Schedule Rules child UI |
| Holiday Calendar | `/api/holidays` | GET/POST | Existing CRUD API |
| Holiday Calendar | `/api/holidays/<holiday_id>` | GET/PUT/PATCH | Existing detail/update API |
| Holiday Calendar | `/api/holidays/<holiday_id>/archive` | POST/DELETE | Existing soft archive API |
| Break Management | `/dashboard/admin/policies?tab=policies&policy_child_tab=break-management` | GET | Existing optional child UI under Policies |
| Break Management | `/api/break-schedules` | GET/POST | Existing optional CRUD API |
| Break Management | `/api/break-schedules/<schedule_id>` | GET/PUT/PATCH | Existing detail/update API |
| Break Management | `/api/break-schedules/<schedule_id>/archive` | POST/DELETE | Existing soft archive API |

## Traceability Matrix

| Flow | UI action | Backend owner | Persistence | Output | Status |
| --- | --- | --- | --- | --- | --- |
| Holiday applied to calculation | HR Management Schedule Rules > Holiday Calendar | `_create_holiday`, `_update_holiday`, `_attendance_holiday_context`, `_attendance_calculation_day_result` | `holidays`, `attendance_calculations.result_json` | day status `holiday` | CONNECTED, targeted browser plus backend calculation automated |
| Break deduction | Policies > Break Management or policy setup / event break punches | `_resolve_break_schedule_with_conn`, `_attendance_break_policy_from_schedule`, `_attendance_break_policy_from_policy`, `_attendance_calculated_break_minutes` | `break_schedules`, `attendance_policies`, `attendance_events`, `attendance_calculations.break_minutes` | net work minutes | CONNECTED, targeted browser plus backend calculation automated |
| Daily processing | Employee V2 Attendance GPS actions or legacy backfill | `_attendance_calculation_day_result`, `_persist_attendance_calculation` | `attendance_events`, `attendance_calculations` | status, early check-in, late/early checkout, missing/net minutes | CONNECTED, canonical browser E2E automated |
| Regularization | Manual/correction request | `_create_manual_request`, `_create_attendance_correction_request`, `_transition_attendance_correction_request` | `manual_attendance_requests`, `attendance_correction_requests`, `attendance_correction_histories` | correction event overlay / dry-run preview | CONNECTED, targeted browser automated |
| Leave request | Employee permission/leave form | `_create_leave_request`, `_list_leave_requests_by_email`, `_transition_leave_request_employee` | `leave_requests` | Draft/Submitted/Cancelled employee lifecycle, pending approval queue, approved-leave attendance blocker | CONNECTED, automated-verified |
| Leave type toggle | HR Management Policies > Leave Policy | `_upsert_leave_policy`, `_resolve_leave_policy_for_user`, `_resolve_leave_policy_for_context` | `leave_policies` | enabled leave type options and API validation | CONNECTED, automated-verified |
| Attendance to reporting/payroll foundation | GPS capture -> final calculation -> Timesheet approval -> Overtime approval/lock -> Payroll generate | canonical calculation/timesheet/overtime/payroll helpers | `attendance_events`, `attendance_calculations`, `timesheets`, `timesheet_entries`, `overtime_*`, `payroll_records` | immutable approvals/locks and Payroll official-source authority | CONNECTED, browser/network/reload/database automated |

## Commands Run

```text
python -m py_compile app.py
python -m pytest tests/test_holiday_calendar_crud.py -q
python -m pytest tests/test_break_management_crud.py -q
python -m pytest tests/test_attendance_event_stage4.py tests/test_attendance_calculation_stage5.py tests/test_attendance_correction_stage6.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_admin_timesheet_overtime_ui.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
python -m flask --app app attendance-correction-data-quality-report --json-output
python -m flask --app app attendance-event-data-quality-report --json-output
python -m flask --app app attendance-context-data-quality-report --json-output
python -m flask --app app attendance-downstream-contract-report --json-output
python -m flask --app app attendance-stage9-parity-checklist --json-output
```

## Verification Result

| Check | Result |
| --- | --- |
| Python compile | Passed |
| Holiday Calendar CRUD/API regression | 2 passed |
| Break Management CRUD/API/calculation regression | 2 passed |
| Attendance Regularization request-only regression | 1 passed |
| Attendance/Timesheet/Overtime regression suite | 32 passed |
| Jinja template integrity | 4 passed |
| Correction data-quality report | 0 blockers, 0 warnings |
| Attendance event data-quality report | 0 blockers, 0 warnings; info row notes 0 missing-punch events in local DB |
| Attendance context data-quality report | 0 blockers, 1 warning: assignment branch/site compatibility mismatch |
| Downstream contract report without employee argument | Failed by expected empty identity blocker |
| Stage 9 parity checklist | Passed handover readiness with 0 blockers and 1 warning; payroll period was not selected |
| Targeted Playwright browser regression | 3 passed: navigation lifecycle, Holiday/Break CRUD persistence, Leave/Regularization lifecycle persistence |
| Canonical Attendance-to-Payroll Playwright E2E | 1 passed: real browser clicks, network responses, reload persistence, locks, no JavaScript runtime errors, and final database authority |

## Implementation Update - Holiday Calendar

Implemented after the initial audit:

- extended the existing `holidays` schema with `effective_from`, `effective_to`, `recurrence_type`, `created_by_user_id`, and `updated_by_user_id`;
- added scoped Holiday Calendar helpers for list/detail/create/update/archive;
- added Holiday Calendar under the HR Management `Schedule Rules` parent tab, next to Shift Setup and Work Mode Setup;
- retained `/dashboard/admin/holidays` as a redirect to `Schedule Rules > Holiday Calendar`;
- added `/api/holidays`, `/api/holidays/<holiday_id>`, and `/api/holidays/<holiday_id>/archive`;
- updated Attendance Processing holiday resolution to support one-time dates and yearly recurring dates within effective periods;
- added regression coverage in `tests/test_holiday_calendar_crud.py` for page/API CRUD and recurring holiday calculation.

Verification after implementation:

```text
python -m py_compile app.py
python -m pytest tests/test_holiday_calendar_crud.py -q
python -m pytest tests/test_attendance_calculation_stage5.py tests/test_attendance_event_stage4.py tests/test_attendance_correction_stage6.py tests/test_holiday_calendar_crud.py -q
python -m pytest tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_admin_timesheet_overtime_ui.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
```

Results:

- `tests/test_holiday_calendar_crud.py`: 2 passed.
- Attendance calculation/event/correction plus Holiday: 20 passed.
- Timesheet/Overtime/admin UI: 14 passed.
- Jinja integrity: 4 passed.

## Implementation Update - Schedule Rules Tab Merge

Applied after the Holiday Calendar CRUD/API implementation:

- renamed the HR Management parent tab from `Shift` to `Schedule Rules`;
- moved Holiday Calendar from a separate top-level HR Management tab into `Schedule Rules > Holiday Calendar`;
- kept Shift Setup and Work Mode Setup as sibling child tabs;
- kept `/dashboard/admin/holidays` as a compatibility redirect to `/dashboard/admin/policies?tab=shift&shift_tab=holiday-calendar`;
- removed the standalone Holiday Calendar template and reused the same panel inside the Schedule Rules workspace.

Verification after tab merge:

```text
python -m py_compile app.py
python -m pytest tests/test_holiday_calendar_crud.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
python -m pytest tests/test_admin_timesheet_overtime_ui.py -q
```

Results:

- `tests/test_holiday_calendar_crud.py`: 2 passed.
- `tests/test_jinja_template_integrity.py`: 4 passed.
- `tests/test_admin_timesheet_overtime_ui.py`: 2 passed.

## Implementation Update - Break Management

Applied after the Schedule Rules tab merge:

- added non-destructive `break_schedules` schema for optional client/site/employee scoped break rules; `tenant_id` is retained only as internal isolation metadata;
- added `/api/break-schedules`, `/api/break-schedules/<schedule_id>`, and `/api/break-schedules/<schedule_id>/archive`;
- added `Policies > Break Management` child tab with create/list/edit/archive UI;
- corrected Break Management scope UX/API to expose only Client, Site, and Employee; Tenant remains internal metadata and is not a selectable scope;
- updated Attendance Processing so active Break Management rows override policy-level break fields only when they match the employee/date/shift scope;
- preserved fallback to existing `attendance_policies.break_*` fields when no active Break Management row matches;
- preserved immutable event snapshot behavior: new Break Management affects new event snapshots, not already captured historical event snapshots.

Implementation update - Employee V2 event-based Break:

- added Employee Dashboard V2 Break In / Break Out actions only when the matched Break Management row is `event_based`;
- kept fixed break behavior automatic with no employee Break In / Break Out buttons;
- added `/api/attendance/break-start` and `/api/attendance/break-end` through the existing attendance writer path so legacy attendance rows and canonical `attendance_events` remain aligned;
- guarded break actions by active check-in, not-yet-checkout state, active event-based Break Management scope, existing work mode method validation, and existing GPS/selfie/QR proof rules.

Verification after Break Management implementation:

```text
python -m py_compile app.py
python -m pytest tests/test_break_management_crud.py -q
python -m pytest tests/test_attendance_calculation_stage5.py -q
python -m pytest tests/test_holiday_calendar_crud.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
python -m pytest tests/test_admin_timesheet_overtime_ui.py tests/test_admin_attendance_policy_labels.py -q
```

Results:

- `tests/test_break_management_crud.py`: 2 passed.
- `tests/test_attendance_calculation_stage5.py`: 12 passed.
- `tests/test_holiday_calendar_crud.py`: 2 passed.
- `tests/test_jinja_template_integrity.py`: 4 passed.
- Admin UI related tests: 8 passed.

## Implementation Update - Attendance Regularization

Applied after marking F-03 as pending:

- added employee-scoped request-only Regularization APIs on top of `attendance_correction_requests`;
- added Employee Dashboard V2 `Attendance Permission` Regularization form with Save Draft and Submit actions;
- added employee Submit action for saved Draft rows and cancellation for Draft/Submitted requests only;
- mapped internal `PENDING` to employee-facing `Submitted`, without removing internal `APPROVED`/`REJECTED` compatibility for existing admin approval paths;
- limited Employee V2 regularization types to check-in/check-out missing or update punch cases.

Verification after Attendance Regularization implementation:

```text
python -m py_compile app.py
python -m pytest tests/test_attendance_correction_stage6.py::test_stage6_employee_regularization_request_only_api -q
python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_permission_renders_regularization_form -q
python -m pytest tests/test_jinja_template_integrity.py -q
node --check static/js/employee_v2_pages.js
python -m pytest tests/test_attendance_correction_stage6.py -q
python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_break_buttons_follow_event_based_break_scope tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_permission_renders_regularization_form tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_phase4_subpages_render -q
```

Results:

- Employee Regularization request-only API: 1 passed.
- Employee V2 Regularization form render: 1 passed.
- Jinja integrity: 4 passed.
- JavaScript syntax check: passed.
- Attendance correction stage 6 suite: 4 passed.
- Employee V2 attendance targeted suite: 3 passed.

## Implementation Update - Leave Policy Toggle

Applied after F-05 analysis:

- added scoped `leave_policies` runtime schema for client/site/employee Leave Policy;
- added HR Management `Policies > Leave Policy` child tab with create/edit type-level toggles;
- defaulted Annual Leave / Cuti Tahunan to OFF in the create form for outsource-security policy creation;
- kept Sick, Permission, Special, and Unpaid Leave independently toggleable;
- updated Employee V2 Attendance Permission payload so disabled leave types do not render as employee options;
- updated `/api/leave/request` validation so disabled leave types are rejected server-side even if submitted manually;
- preserved legacy `leave_requests` storage and approval compatibility by mapping normalized leave types back to existing `izin`/`sakit` values.

Verification after Leave Policy toggle implementation:

```text
python -m py_compile app.py
node --check static/js/employee_v2_pages.js
python -m pytest tests/test_leave_policy_toggle.py -q
python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_permission_renders_regularization_form tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_phase4_subpages_render -q
python -m pytest tests/test_break_management_crud.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
python -m pytest tests/test_hris_flow_integrity.py::test_leave_uses_assignment_relation_and_locks_final_status tests/test_hris_flow_integrity.py::test_duplicate_leave_request_is_rejected_atomically tests/test_hris_flow_integrity.py::test_leave_snapshot_survives_employee_reassignment -q
python -m pytest tests/test_attendance_calculation_stage5.py::test_ds2_holiday_precedes_approved_leave tests/test_attendance_calculation_stage5.py::test_ds2_approved_leave_precedes_rest_day_and_absence -q
```

Results:

- Leave Policy toggle regression: 1 passed.
- Employee V2 attendance targeted suite: 2 passed.
- Break Management regression: 2 passed.
- Jinja integrity: 4 passed.
- Legacy leave flow integrity: 3 passed.
- Approved leave attendance calculation precedence: 2 passed.
- Python compile and JavaScript syntax check: passed.

## Implementation Update - Leave Lifecycle Adapter

Applied after Leave Policy toggle:

- updated employee leave creation so `request_action=draft` stores internal `draft`, while submit stores existing approval-compatible `pending`;
- added employee-owned `/api/leave/requests/<request_id>/submit` and `/api/leave/requests/<request_id>/cancel`;
- mapped employee-facing statuses to Draft, Submitted, and Cancelled while retaining internal `approved`/`rejected` for legacy approval;
- added stable Save Draft, Submit, Submit Draft, and Cancel controls/selectors in Employee V2 leave form/history for eligible Draft/Submitted rows;
- kept admin approval queue limited to internal `pending` and rejected admin approval attempts against Draft/Cancelled rows;
- changed active leave dashboard helper to read only `approved` leave so Draft/Submitted/Cancelled never become attendance blockers.

Verification after Leave lifecycle adapter:

```text
python -m py_compile app.py
node --check static/js/employee_v2_pages.js
node --check static/js/employee_v2.js
python -m pytest tests/test_leave_policy_toggle.py -q
python -m pytest tests/test_jinja_template_integrity.py -q
python -m pytest tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_permission_renders_regularization_form tests/test_employee_dashboard_v2.py::test_employee_v2_attendance_phase4_subpages_render -q
python -m pytest tests/test_hris_flow_integrity.py::test_leave_uses_assignment_relation_and_locks_final_status tests/test_hris_flow_integrity.py::test_duplicate_leave_request_is_rejected_atomically tests/test_hris_flow_integrity.py::test_leave_snapshot_survives_employee_reassignment -q
python -m pytest tests/test_attendance_calculation_stage5.py::test_ds2_holiday_precedes_approved_leave tests/test_attendance_calculation_stage5.py::test_ds2_approved_leave_precedes_rest_day_and_absence -q
python -m pytest tests/test_break_management_crud.py -q
```

Results:

- Leave Policy and lifecycle regression: 2 passed, including disabled Annual Leave/Cuti, Draft -> Submitted -> Cancelled employee flow, approval queue isolation, draft/cancelled approval rejection, replacement submit after cancel, and approved-leave-only attendance blocker behavior.
- Jinja integrity: 4 passed.
- Employee V2 attendance targeted suite: 2 passed.
- Legacy leave flow integrity: 3 passed.
- Approved leave attendance calculation precedence: 2 passed.
- Break Management regression: 2 passed.
- Python compile and JavaScript syntax checks: passed.

## Implementation Update - Automated Browser Regression

Applied after the targeted browser audit:

- corrected the Playwright server helper so Flask app context cleanup stays in the correct thread;
- allowed Playwright tests to use an installed system Chrome/Edge binary when bundled Chromium is unavailable;
- added live browser Holiday Calendar and Break Management create, reload, edit, archive, archived-filter, persistence, and basic mobile visibility coverage;
- added live browser Leave and Attendance Regularization Draft -> Submitted -> Cancelled coverage, including reload and database persistence assertions;
- isolated `change_password.js` and `profile_photo.js` to prevent duplicate global `csrfToken` declarations on Admin Dashboard pages;
- bypassed stale Employee V2 GET cache when refreshing Leave and Regularization history after mutations.

Verification:

```text
python -m py_compile app.py
node --check static/js/change_password.js
node --check static/js/profile_photo.js
node --check static/js/employee_v2_pages.js
python -m pytest tests/test_holiday_calendar_crud.py tests/test_break_management_crud.py tests/test_attendance_event_stage4.py tests/test_attendance_calculation_stage5.py tests/test_attendance_correction_stage6.py tests/test_leave_policy_toggle.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_admin_timesheet_overtime_ui.py tests/test_jinja_template_integrity.py -q
python -m pytest tests/test_outsource_enterprise_playwright_smoke.py -q
```

Results:

- backend, persistence, template, timesheet, and overtime regression: 43 passed;
- Playwright browser regression: 3 passed;
- Python and JavaScript syntax checks: passed.

## Implementation Update - Canonical Attendance-to-Payroll Browser E2E (2026-08-05)

Point 1 is complete at the automated application layer without requiring a user-run manual test:

- added an isolated Playwright flow in `tests/test_attendance_payroll_playwright_e2e.py` using a temporary database and installed Chrome/Edge fallback;
- clicked Employee V2 GPS check-in and check-out and asserted successful network responses plus Attendance state after reload;
- finalized the canonical daily calculation and asserted the persisted result is eligible for downstream Timesheet generation;
- clicked Timesheet generate, submit, and approve, then verified approved/locked state after reload;
- clicked Overtime policy/request creation, approval, and period lock, then verified the period-state readback and absence of the invalid Lock action after reload;
- clicked Payroll generation and asserted that the persisted record uses `official_source`, the approved Timesheet, approved/locked Overtime, and the canonical authority snapshot;
- added `GET /api/overtime/periods/<timesheet_id>` so the Overtime UI can read and render persisted lock state after reload;
- removed the obsolete manual `overtime_multiplier` input from the Payroll generate request because the canonical Payroll endpoint rejects manual Overtime authority;
- eliminated shared global `csrfToken` name collisions across Payroll and common dashboard scripts; the browser test now requires an empty `pageerror` list.

Verification after implementation:

```text
python -m py_compile app.py tests/test_attendance_payroll_playwright_e2e.py
node --check static/js/change_password.js
node --check static/js/profile_photo.js
node --check static/js/dashboard_theme.js
python -m pytest tests/test_attendance_payroll_playwright_e2e.py -q --tb=short
python -m pytest tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_payroll_source_ds5.py tests/test_admin_timesheet_overtime_ui.py tests/test_attendance_auto_checkout.py -q --tb=short
```

Results:

- canonical browser E2E: 1 passed in 42.80 seconds;
- canonical Timesheet, Overtime, Payroll source, admin UI, and auto-checkout regression: 22 passed;
- Python compile, JavaScript syntax, and `git diff --check`: passed;
- at this 2026-08-05 checkpoint, the older `tests/test_attendance_payroll_integration.py` was not yet a valid green gate because its fixture collided with the current seeded `users.id` and still used pre-canonical authority expectations. This historical gap is resolved by the 2026-08-06 update below; no application behavior was weakened to satisfy the suite.

Automated application work remaining for point 1: none. External environment proof remains listed below and must not be represented as completed by local automation.

## Implementation Update - Legacy Integration Modernization and CI (2026-08-06)

The follow-up recommendation is implemented without manual testing:

- modernized `tests/test_attendance_payroll_integration.py` so every test receives its own `tmp_path` SQLite database and no longer collides with the bootstrap owner row;
- provisioned canonical tenant ownership, active subscription/module context, tenant pay-cycle cutoff settings, geofence, and immutable Work Mode policy/version snapshots in the fixture;
- replaced pre-canonical Payroll creation assumptions with approved/locked Timesheet plus locked Overtime-period authority fixtures;
- retained explicit client/site scope assertions while isolating subscription/permission plumbing that is outside each focused integration scenario;
- updated the advanced Payroll scenario so Overtime amount comes from approved Overtime authority; manual `overtime_hours` and `overtime_multiplier` values are no longer treated as official Payroll input;
- added `.github/workflows/attendance-payroll-canonical.yml` with a `canonical-backend` job and a dependent `canonical-browser` job;
- the CI backend job installs production requirements, compiles the application/tests, and runs the legacy-modernized plus DS-3/DS-4/DS-5/UI/auto-checkout gates;
- the CI browser job installs Playwright Chromium with Linux dependencies and runs the canonical Attendance-to-Payroll E2E after the backend gate succeeds;
- workflow triggers are limited to `main` pushes and pull requests that touch relevant application, UI, test, requirement, or workflow paths; permissions are read-only and redundant runs are cancelled by concurrency control.

Verification:

```text
python -m pytest tests/test_attendance_payroll_integration.py -q --tb=short
python -m pytest tests/test_attendance_payroll_integration.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_payroll_source_ds5.py tests/test_admin_timesheet_overtime_ui.py tests/test_attendance_auto_checkout.py -q --tb=short
python -m pytest tests/test_attendance_payroll_playwright_e2e.py -q --tb=short
python -m py_compile app.py tests/test_attendance_payroll_integration.py tests/test_attendance_payroll_playwright_e2e.py
node --check static/js/change_password.js
node --check static/js/profile_photo.js
node --check static/js/dashboard_theme.js
git diff --check
```

Results:

- modernized legacy integration suite: 22 passed;
- exact combined CI backend gate: 44 passed in 103.95 seconds;
- canonical browser E2E: 1 passed in 45.77 seconds;
- workflow YAML parsed successfully and contains both required jobs;
- Python compile, JavaScript syntax, and diff whitespace validation: passed.

Local implementation is complete. The workflow itself cannot be claimed as remotely green until the branch is pushed and GitHub Actions runs it on a pull request or `main` push.

## Remote Publication Update (2026-08-06)

- branch `agent/attendance-payroll-canonical-ci` was pushed to `itariefda-tech/hris-saas`;
- draft pull request `#1` was opened against `main`: `https://github.com/itariefda-tech/hris-saas/pull/1`;
- the initial implementation commit is `dc0b9ad` and includes the canonical browser E2E, modernized integration suite, runtime fixes, CI workflow, and documentation;
- GitHub Actions generated terminal `startup_failure` runs before creating any job or log, including run `31052931323` for the pull request;
- replacing action majors with broadly compatible `actions/checkout@v4` and `actions/setup-python@v5`, removing optional trigger/concurrency settings, and finally testing a one-step `echo` diagnostic workflow produced the same startup failure;
- the canonical workflow and its minimal diagnostic variant both pass `actionlint`; repository Actions permissions report `enabled=true` and `allowed_actions=all`; GitHub service status reports Actions operational;
- therefore the remote blocker is outside the application/test workflow and is consistent with a private-repository hosted-runner entitlement, billing, or account-level Actions restriction. No test job actually started, so remote green status must not be claimed.

The full canonical workflow was restored after diagnosis. Local authority remains 44 backend tests plus one complete Playwright E2E passing. Remote CI remains blocked until the repository owner resolves the GitHub Actions hosted-runner/account setting and re-runs the PR workflow.

## Implementation Decision

No duplicate runtime module was created. The audit found existing canonical Attendance Core tables and helpers, so implementation extended the existing `holidays` table and Attendance Processing resolver instead of creating duplicate repositories, APIs, or tables. Confirmed runtime correction already present in the working tree before this report: the undefined `contract` usage in `_scan_operational_orphans` was removed, and `work_mode_contract` is bound inside `_attendance_calculation_day_result`.

Completed runtime sequence:

1. Materialized auto-checkout processing and idempotency regression are implemented.
2. Explicit first-class early-check-in result and persistence coverage are implemented.
3. Playwright covers Attendance capture/processing -> Timesheet -> Overtime -> Payroll with reload and final database assertions.

The repository owner selected a non-GitHub verification route. The exact local release gate and the external-process scheduler rehearsal below now provide the application and worker-process checkpoints without depending on a hosted runner. The historical PR startup failure remains recorded, but it is no longer the selected release-test path.

## Remaining External Release Verification (Not Executed in This No-Manual Phase)

- Subjective desktop/mobile visual quality such as spacing and action readability is not proven by functional assertions.
- Physical phone GPS, camera/selfie, and QR hardware permission behavior is not equivalent to desktop browser emulation.
- A deployment scheduler/worker must be observed invoking auto-checkout; local pytest proves processor logic and idempotency, not the running infrastructure schedule.
- Environment-specific asset caches, secrets, reverse proxy, and worker configuration remain outside the isolated local E2E.
- The GitHub Actions workflow is locally parsed and its exact commands pass locally. Its remote PR runs reached `startup_failure` before any job started, so they are not application-test evidence.

## Implementation Update - Local External-Process Scheduler Rehearsal (2026-08-07)

The non-GitHub release path is implemented and executed:

- extended the existing canonical `scripts/production_rehearsal.py` helper with `--mode attendance-scheduler`;
- created an isolated disposable SQLite database with tenant, employee, assignment, shift, roster, Work Mode snapshot, auto-checkout policy, and an open check-in event;
- invoked the real `python -m flask --app app attendance-auto-checkout-process` command from a separate OS process, matching the command boundary used by cron, Task Scheduler, or a deployment worker;
- invoked the command a second time against the same database to verify retry safety;
- asserted canonical event and compatibility attendance persistence, stable source request identity, final Attendance Calculation, explicit early check-in, and downstream Timesheet readiness;
- removed the disposable rehearsal database after verification.

Verification:

```text
python scripts/production_rehearsal.py --mode attendance-scheduler --workdir .tmp-attendance-scheduler-rehearsal
python -m pytest tests/test_production_readiness_gates.py::test_attendance_scheduler_rehearsal_runs_cli_out_of_process_and_is_idempotent tests/test_attendance_auto_checkout.py -q --tb=short
```

Results:

- first external CLI invocation: 1 candidate, 1 checkout created, 0 errors;
- second external CLI invocation: 0 candidates and no duplicate checkout;
- canonical and compatibility checkout row count: exactly 1 each;
- calculation: Present, check-in `07:45`, checkout `17:00`, early check-in 15 minutes;
- downstream Timesheet readiness: true;
- focused scheduler plus auto-checkout regression: 5 passed in 10.53 seconds.

Boundary: this proves the application worker command from a separate process with disposable data. It does not prove a specific staging scheduler service because this checkout contains no staging target/credential or registered external worker, and the product README still lists external workers as future deployment work. Selecting and configuring the deployment scheduler is a separate operational decision.

## Local Free Release Verification and Audit Closure (2026-08-07)

The repository owner requested that the former manual handoff be completed with free automated methods and without GitHub usage. The replacement gate ran locally on Windows `10.0.26100`, Python `3.13.10`, installed Chrome `151.0.7922.77`, Playwright, Flask/Werkzeug HTTPS with an ephemeral self-signed certificate, and disposable SQLite databases. No GitHub Actions, hosted runner, paid browser service, or external deployment was used.

| Former manual check | Status | Automated evidence and boundary |
| --- | --- | --- |
| Desktop/mobile visual responsive smoke | LOCAL AUTOMATED PASS | Real Chrome loaded Holiday Calendar, Break Management, Timesheet, Overtime, Payroll, Employee Attendance, Leave, and Regularization surfaces at desktop and `390x844` mobile/touch viewports. Critical controls were visible/reachable; the existing CRUD and lifecycle Playwright flows also proved reload persistence. This is functional responsive evidence, not a subjective human design review. |
| Physical-device GPS, camera/selfie, and QR | AUTOMATED SUBSTITUTE PASS / PHYSICAL HARDWARE DEFERRED | Playwright emulated mobile/touch and geolocation. Allowed GPS persisted Attendance, denied GPS showed a clear rejection without a write, out-of-geofence GPS returned a rejection without a write, denied camera showed a clear rejection, Chrome fake-media captured a live selfie into session storage, and a signed site/action-scoped QR completed check-in through the UI and persisted after reload. A real phone sensor, OEM permission dialog, and physical camera/QR lens were not executed and must not be represented as physical-device proof. |
| Release environment | LOCAL HTTPS AUTOMATED PASS / DEPLOYED ENVIRONMENT DEFERRED | Local HTTPS loaded current application CSS/JavaScript, checked application responses for HTTP 500, asserted no JavaScript `pageerror`, rejected HTTP subresources as mixed content, preserved the authenticated session across Flask server restart, and preserved a Draft Regularization in SQLite after restart. Reverse proxy, real container storage, production secrets, and deployed cache behavior remain environment-specific and were not claimed. |
| Assignment branch/site compatibility warning | ACCEPTED / CORE-IMPORTANT DEFERRED / NOT BLOCKER | `attendance-context-data-quality-report --json-output` returned `ready_for_stage2=true`, `blocker_count=0`, and one warning on active `assignment_id=1`: `tenant_id=7`, `client_id=3`, `employee_id=1`, `employee_user_id=7`, canonical `site_id=3`, compatibility `branch_id=4`. Read-only classification confirmed that `site_id=3` is the valid operational site `Head Office - Main Office`, while `branch_id=4` is the valid compatibility branch `Head Office Default Branch`; both belong to the same tenant/client. No data correction is required now. Attendance continues to use canonical `site_id`. |

Additional free local evidence:

```text
python -m pytest tests/test_attendance_local_release_verification.py -q --tb=short
python -m pytest tests/test_outsource_enterprise_playwright_smoke.py -q --tb=short
python -m pytest tests/test_attendance_payroll_playwright_e2e.py -q --tb=short
python -m pytest tests/test_attendance_payroll_integration.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_payroll_source_ds5.py tests/test_admin_timesheet_overtime_ui.py tests/test_attendance_auto_checkout.py -q --tb=short
python scripts/production_rehearsal.py --mode attendance-scheduler --workdir .tmp-attendance-scheduler-rehearsal-free
python -m pytest tests/test_production_readiness_gates.py tests/test_attendance_context_stage2.py -q --tb=short
python -m flask --app app attendance-context-data-quality-report --json-output
```

Recorded results:

- local release browser/device gate: 3 passed; after enabling local HTTPS, the HTTPS/restart case passed again independently and the two device cases passed together;
- existing Attendance Core Playwright regression: 3 passed;
- canonical Attendance-to-Payroll Playwright E2E: 1 passed;
- exact canonical backend gate: 44 passed;
- production readiness plus Attendance context regression: 10 passed;
- external-process auto-checkout rehearsal: first invocation created exactly one checkout with zero errors, second invocation created none, calculation was `present`, and Timesheet readiness was true;
- current database Attendance context report: zero blockers and the single recorded branch/site compatibility warning above;
- Python compilation passed.

Auto-checkout deployment scheduler registration remains `DEFERRED / SKIPPED BY OWNER`. The free external-process rehearsal proves the worker command and retry safety, but it does not prove a particular staging/production scheduler service.

Final decision: `CONDITIONAL / APPLICATION AUDIT CLOSED`. Attendance Core implementation and locally executable verification are complete. This audit is closed for application work without GitHub. The recorded `assignment_id=1` branch/site difference is accepted as valid compatibility metadata and is not a release blocker. Production rollout sign-off remains conditional on environment-specific deployment ownership; physical-device and deployed-infrastructure claims remain explicitly deferred rather than falsely marked passed.

## CORE / IMPORTANT Deferred Record - Branch and Site Contract (2026-08-07)

Owner decision: skip implementation for the current Attendance Core closing checkpoint and retain this item as an explicit core data-contract backlog.

| Field | Decision |
| --- | --- |
| Classification | `CORE / IMPORTANT` |
| Criticality | Important for long-term data-contract clarity, but `NOT CRITICAL` for the current Attendance runtime |
| Status | `DEFERRED / ACCEPTED COMPATIBILITY` |
| Release impact | `NOT A BLOCKER` |
| Current authority | `assignments.site_id` remains the only canonical operational location for Attendance |
| Compatibility boundary | `assignments.branch_id` remains organization/provisioning compatibility metadata and must not select Attendance location |
| Current classified row | `assignment_id=1`, `site_id=3` (`Head Office - Main Office`), `branch_id=4` (`Head Office Default Branch`), same `tenant_id=7` and `client_id=3` |
| Data action now | None; do not rewrite `branch_id=4` to `3` |

Future core work, when explicitly resumed:

1. Refine Assignment/Attendance data-quality checks so a valid branch and site are checked for tenant/client consistency instead of requiring equal numeric IDs across different tables.
2. Preserve `site_id` as canonical Attendance authority and prevent new writers from treating `branch_id` as a site selector.
3. Add regression coverage for valid distinct branch/site identifiers and real cross-tenant/client mismatch blockers.
4. Update the related Assignment/Organization integration documentation after the checker contract is changed.

This deferred record does not reopen the Attendance Core application audit and does not authorize automatic mutation of assignment data.

## Publication Update (2026-08-07)

- implementation and local release verification commit: `059feac` (`add local attendance release verification`);
- branch: `agent/attendance-payroll-canonical-ci`;
- draft pull request: `#1`, retitled to `Verify canonical Attendance-to-Payroll and local release gate`;
- selected evidence route: free local pytest, Playwright/installed Chrome, local HTTPS, disposable SQLite, and external-process rehearsal;
- GitHub Actions is not used as release evidence and remote green is not claimed;
- the PR remains Draft because physical-device and deployed-environment ownership are explicitly deferred.
