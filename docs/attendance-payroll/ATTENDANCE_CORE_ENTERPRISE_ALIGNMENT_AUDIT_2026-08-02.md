# Attendance Core Enterprise Alignment Audit Findings

Date: 2026-08-02
Scope: Holiday Calendar, Break Management, Attendance Processing, Attendance Regularization, Leave Management.
Mode: source, schema, CLI data-quality, and regression-test audit. Browser E2E is not part of the automated pass; a Playwright smoke was attempted for F-05, but the local browser binary is not installed.

## Executive Status

| Module | Status | Action |
| --- | --- | --- |
| Holiday Calendar | EXISTING / E2E UNVERIFIED | CRUD/API/UI, recurring yearly, effective period, scope, archive, and Attendance Processing integration are implemented under Schedule Rules; browser E2E remains pending. |
| Break Management | EXISTING / E2E UNVERIFIED | Optional Break Management child UI/API is implemented with fallback to policy-level break fields; browser E2E remains pending. |
| Attendance Processing | PENDING / EXISTING CORE | Backend calculation core exists and is regression-tested; auto-checkout, explicit early-check-in result, and browser E2E remain pending before production-complete status. |
| Attendance Regularization | EXISTING / E2E UNVERIFIED | Employee V2 request-only Regularization surface is implemented on top of canonical correction requests with Draft/Submitted/Cancelled UX labels; approval-capable internals remain compatibility-only. |
| Leave Management | PRODUCTION-READY / AUTOMATED VERIFIED | Leave Policy can disable Annual Leave/Cuti or other leave types per client/site/employee scope, and Employee V2 exposes Draft/Submitted/Cancelled lifecycle while preserving internal `pending`/`approved`/`rejected` approval compatibility. Browser Playwright smoke was attempted but the local browser binary is not installed. |

## Evidence Snapshot

- Schema exists locally for `holidays`, `attendance_policies`, `attendance_events`, `attendance_calculations`, `attendance_correction_requests`, `manual_attendance_requests`, `leave_requests`, `timesheets`, and related tables.
- Local row counts are sparse: `holidays`, `attendance_events`, `attendance_calculations`, `attendance_correction_requests`, `manual_attendance_requests`, `leave_requests`, `timesheets`, and `employee_rosters` all have 0 rows in `presensi.db`; `attendance_policies`, `assignments`, `sites`, and `employees` each have 1 row.
- Attendance Processing rules are in backend helpers, especially `_attendance_calculation_day_result`, `_attendance_holiday_context`, `_attendance_leave_context`, `_attendance_calculated_break_minutes`, and canonical persistence helpers.
- Existing Attendance Architecture doc already points the canonical chain to `attendance_events -> attendance_calculations -> timesheets -> overtime -> payroll`.

## Findings

### F-01 Holiday Calendar is now CRUD/API-integrated, browser E2E remains pending

- Severity: Medium
- Status: fixed / browser-unverified
- Category: missing / inconsistent
- Evidence: `holidays` table now keeps `tenant_id`, `client_id`, `site_id`, `holiday_date`, `holiday_type`, `pay_status`, `status`, `effective_from`, `effective_to`, `recurrence_type`, and actor columns. Calculation reads active one-time and yearly recurring holidays through `_attendance_holiday_context`.
- Implementation: added Holiday Calendar as a child tab under HR Management `Schedule Rules`, retained `/dashboard/admin/holidays` as a compatibility redirect, added API endpoints under `/api/holidays`, archive action, tenant/client/site scope validation, audit logging, and regression tests.
- Design correction: shift off day and Holiday Calendar both affect whether a date is counted as a working day, but ownership differs. Shift off day is schedule/roster pattern; Holiday Calendar is a date-specific exception that can override the schedule.
- Impacted chain: HR Management Schedule Rules -> Holiday Calendar -> `/api/holidays` -> `holidays` -> `_attendance_holiday_context` -> `_attendance_calculation_day_result` -> `attendance_calculations`.
- Remaining gap: browser E2E click-flow and responsive validation have not been run in a live browser.
- Recommendation: manually test create/edit/archive from the browser, then proceed to Break Management because it is the next clearest partial module.

### F-02 Break Management is now optional child contract with policy fallback

- Severity: Medium
- Status: fixed / browser-unverified
- Category: optional child contract
- Evidence: `attendance_policies` still contains compatibility break fields, and `break_schedules` now adds scoped optional break schedule rows for client/site/employee plus optional shift matching. `tenant_id` remains internal ownership metadata only and is not exposed as a Break Management scope. Calculation resolves active Break Management first and falls back to `_attendance_break_policy_from_policy` when no schedule matches.
- Design correction: Break Management is not a mandatory primary module. It is an optional override for enterprise break rules. If a tenant ignores the Break Management form, Attendance Processing remains compatible with existing policy-level break configuration.
- Impacted chain: HR Management Policies -> Break Management -> `/api/break-schedules` -> `break_schedules` -> `_resolve_break_schedule_with_conn` -> `_attendance_calculated_break_minutes` -> `attendance_calculations.break_minutes`.
- Remaining gap: browser E2E click-flow and responsive validation have not been run in a live browser.
- Recommendation: manually test create/edit/archive from the browser and verify a new attendance event snapshot uses Break Management while older immutable attendance snapshots remain stable.

### F-03 Attendance Processing core exists, but completion depends on browser and operational E2E

- Severity: Medium
- Status: pending
- Category: unverified / UX-runtime
- Evidence: tests passed for event contract, calculation, correction, canonical timesheet, overtime engine, and admin timesheet/overtime UI. Backend rules cover late, early checkout, missing checkout, gross/net minutes, break deduction, holiday precedence, leave precedence, roster/off-day, and inactive employee handling.
- Gap: early check-in is not visible as a first-class stored result in `attendance_calculations`; `auto_checkout` exists in policy/config fields, but this audit did not confirm a materialized auto-checkout processor path. Browser E2E was not run.
- Impacted chain: Attendance event -> `attendance_events` -> `_attendance_calculation_day_result` -> `attendance_calculations` -> Timesheet/Report/Payroll contracts.
- Recommendation: treat processing as backend-ready but not production-validated. Add explicit early-check-in and auto-checkout verification before declaring enterprise complete.

### F-04 Attendance Regularization has two paths and status semantics do not match this phase

- Severity: High
- Status: fixed / browser-unverified
- Category: duplicate / inconsistent
- Evidence: `attendance_correction_requests` and `attendance_correction_histories` exist with correction dry-run linkage. Legacy/manual flow also exists through `manual_attendance_requests`. Current correction statuses include `DRAFT`, `PENDING`, `APPROVED`, `REJECTED`, and `CANCELLED`.
- Gap: prompt requires request-only lifecycle with Draft, Submitted, Cancelled and no approval. Existing canonical correction still contains approval/review semantics; removing it would break compatibility and tests, so this must be aligned by adapter/UX rather than deletion.
- Implementation: added Employee Dashboard V2 Attendance Regularization form and history under Attendance Permission; added employee-scoped `/api/attendance/regularizations` list/create, `/submit`, and `/cancel`; exposed draft Submit and Cancel actions from the employee-facing log; mapped internal `PENDING` to Submitted in employee-facing payload while keeping approval statuses internal for legacy compatibility.
- Impacted chain: Manual/correction UI/API -> `manual_attendance_requests` or `attendance_correction_requests` -> correction event overlay -> dry-run/canonical recalculation.
- Recommendation: run browser E2E for Draft -> Submitted -> Cancelled on Employee V2 and keep admin Approval Workflow integration as a separate future phase.

### F-05 Leave Management is adapted for employee lifecycle and scoped leave types

- Severity: High
- Status: fixed / automated-verified
- Category: adapter / compatibility
- Evidence: `/api/leave/create`, `/api/leave/request`, `/api/leave/my`, `/api/leave/pending`, `/api/leave/approve`, and `/api/leave/reject` exist. `leave_requests` has employee, assignment, client, site, status, approver, and attachment fields. Attendance check-in blocks approved leave and calculation reads approved leave. `leave_policies` now controls whether Annual, Sick, Permission, Special, and Unpaid leave are enabled for client/site/employee scope.
- Implementation: create route accepts `request_action=draft|submit`, draft stores `draft`, submit stores approval-compatible `pending`, and employee-owned submit/cancel endpoints move Draft -> Submitted and Draft/Submitted -> Cancelled. Employee-facing payload exposes `status_label`, `can_submit`, and `can_cancel`; admin approval queue remains limited to internal `pending`.
- Compatibility: stored leave type values remain legacy-compatible `izin`/`sakit` where required by existing consumers, and internal `approved`/`rejected` remains available for admin approval and downstream Attendance Calculation. Only `approved` leave is treated as an official attendance blocker.
- Remaining gap: live browser click-flow validation was not completed because the local Playwright browser binary is not installed; server-rendered selectors, API lifecycle, approval queue, and attendance blocker behavior are covered by automated regression.
- Impacted chain: HR Management Policies -> Leave Policy -> `leave_policies` -> Employee Attendance Permission UI -> `/api/leave/request` -> `leave_requests` -> `_attendance_leave_context` / dashboards.
- Recommendation: use F-05 as the production handoff checkpoint, then run a manual/live browser smoke before release sign-off if a browser runtime is available.

### F-06 UI implementation is present for related flows, but not complete for all five modules

- Severity: Medium
- Status: confirmed
- Category: UX-runtime / missing
- Evidence: Employee Attendance group contains permission/report/check/selfie surfaces; admin Timesheet/Overtime UI exists; manual attendance template exists; Holiday Calendar admin UI now exists under HR Management `Schedule Rules`.
- Gap: browser click-flow validation was not performed for the new Holiday Calendar and Break Management UI.
- Recommendation: run browser E2E for Holiday Calendar and Break Management before moving to Leave/Regularization lifecycle cleanup.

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
| Overtime | `/api/overtime/policies`, `/api/overtime/requests`, `/api/overtime/periods/<timesheet_id>/<action>` | POST/GET | Existing downstream |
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
| Holiday applied to calculation | HR Management Schedule Rules > Holiday Calendar | `_create_holiday`, `_update_holiday`, `_attendance_holiday_context`, `_attendance_calculation_day_result` | `holidays`, `attendance_calculations.result_json` | day status `holiday` | CONNECTED, browser E2E unverified |
| Break deduction | Policies > Break Management or policy setup / event break punches | `_resolve_break_schedule_with_conn`, `_attendance_break_policy_from_schedule`, `_attendance_break_policy_from_policy`, `_attendance_calculated_break_minutes` | `break_schedules`, `attendance_policies`, `attendance_events`, `attendance_calculations.break_minutes` | net work minutes | CONNECTED, browser E2E unverified |
| Daily processing | Attendance events or legacy backfill | `_attendance_calculation_day_result`, `_persist_attendance_calculation` | `attendance_events`, `attendance_calculations` | status, late/early/missing/net minutes | CONNECTED, E2E unverified |
| Regularization | Manual/correction request | `_create_manual_request`, `_create_attendance_correction_request`, `_transition_attendance_correction_request` | `manual_attendance_requests`, `attendance_correction_requests`, `attendance_correction_histories` | correction event overlay / dry-run preview | PARTIAL, status mismatch |
| Leave request | Employee permission/leave form | `_create_leave_request`, `_list_leave_requests_by_email`, `_transition_leave_request_employee` | `leave_requests` | Draft/Submitted/Cancelled employee lifecycle, pending approval queue, approved-leave attendance blocker | CONNECTED, automated-verified |
| Leave type toggle | HR Management Policies > Leave Policy | `_upsert_leave_policy`, `_resolve_leave_policy_for_user`, `_resolve_leave_policy_for_context` | `leave_policies` | enabled leave type options and API validation | CONNECTED, automated-verified |
| Attendance to reporting/payroll foundation | Generate calculations -> timesheet -> overtime | canonical calculation/timesheet/overtime helpers | `attendance_calculations`, `timesheets`, `timesheet_entries`, `overtime_*` | report/export/payroll source contract | CONNECTED, official payroll cutover guarded |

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

## Implementation Decision

No duplicate runtime module was created. The audit found existing canonical Attendance Core tables and helpers, so implementation extended the existing `holidays` table and Attendance Processing resolver instead of creating duplicate repositories, APIs, or tables. Confirmed runtime correction already present in the working tree before this report: the undefined `contract` usage in `_scan_operational_orphans` was removed, and `work_mode_contract` is bound inside `_attendance_calculation_day_result`.

The safe implementation deliverable for this pass is this audit finding report. The next runtime implementation should be narrow and staged:

1. Run browser E2E for `Schedule Rules > Holiday Calendar` create/edit/archive and holiday calculation visibility.
2. Run browser E2E for `Policies > Break Management` create/edit/archive and a new attendance event snapshot using the schedule.
3. Normalize Leave and Regularization request lifecycle presentation to Draft/Submitted/Cancelled while preserving legacy approval-compatible statuses internally.
4. Add browser E2E tests before declaring the five modules enterprise-ready.

## Manual Test Scenarios Needed

- Create a holiday, run attendance calculation for that date, verify status `holiday` after reload.
- Configure unpaid fixed break, create check-in/out, run calculation, verify net minutes subtract break minutes.
- Configure optional Break Management for a site/shift, create new check-in/out events, run calculation, verify `break_policy.source = break_schedule`.
- Submit leave request as employee, verify it appears in My Leave, reloads, and does not expose approval controls in request-only phase.
- Submit regularization for missing check-in/check-out, verify Draft -> Submitted -> Cancelled UX without Approval Workflow controls.
- Desktop and mobile click test for Employee Attendance, Manual Attendance, Timesheet, Overtime, and any new Holiday/Break UI.
