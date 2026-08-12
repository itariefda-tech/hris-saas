---
title: "Attendance, Time & Scheduling Current-State Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Attendance, Time & Scheduling Current-State Audit

Date: 2026-07-18

Status: STAGE 0 complete. Runtime code, schema, migrations, UI, JavaScript, services, routes, and tests were not changed.

## Post-audit decision — Attendance Policy validity

- `effective_from` remains required.
- `effective_to` is opt-in and defaults to no expiry; the Admin UI hides it behind an OFF/ON badge.
- Enabling expiry without entering a date is normalized back to OFF on submit.
- Policies within 30 days of expiry are labelled `Akan berakhir` in Admin policy status.
- When no active employee/site/client policy exists but matching policy history does exist, runtime reports `tenant_policy_gap` and blocks check-in/check-out while keeping the employee dashboard and attendance history available.
- A policy gap no longer silently inherits the owner-platform attendance method defaults.

## Executive Summary

The existing Time, Attendance, Shift, Work Mode, Roster, and Payroll V2 bridge is active but not yet aligned with the protected Assignment identity contract end-to-end.

What is active:

- Employee attendance APIs exist for proof, readiness, check-in, checkout, today, summary, forensic review, manual requests, approvals, reports, CSV, and payroll consumption.
- `attendance` is the active raw-ish attendance action table. It stores one row per check-in/checkout/manual action, with assignment/site/policy/work-plan snapshots and anti-fraud evidence.
- Shift master, work mode policy, site shift availability, employee roster, and payroll work-plan review schemas exist.
- Work-plan resolution is implemented and prefers employee roster for a date, then falls back to active assignment default shift/work mode.
- Payroll has a work-plan based candidate/official path behind Payroll V2 cutover flags.
- Admin roster UI and Employee V2 attendance UI consume the work-plan contract.

Main gaps:

- Attendance self-service still starts from session `users.id` and employee email, then resolves employee by email. It stores `attendance.employee_id`, but the runtime path is not yet canonical `employees.id` first.
- Assignment lookup used by check-in/checkout is `_get_active_assignment(user.id)`, which selects the current active user assignment, not a full canonical `employee_id` plus as-of-date resolver.
- `attendance.site_id` exists, but branch compatibility remains in writers/readers. Several reporting and manual paths use `branch_id` or `COALESCE(site_id, branch_id, ...)`.
- Raw event and calculation are not separated. `attendance` stores raw action data together with interpreted fields such as `late_flag`, `early_checkout_flag`, scheduled shift snapshot, risk status, and work-plan snapshot.
- Work date is `today` from server date for self-service writes. Overnight shifts are marked in snapshots and duration helper handles checkout after midnight, but check-in/checkout duplicate checks still use the same date key and there is no dedicated overnight work-date policy.
- Attendance correction history table exists, but runtime correction appears to be manual request approval plus forensic review, not a complete correction workflow that preserves before/after and triggers recalculation.
- Timesheet tables/routes were not found. Overtime is payroll/profile metadata only, not an approved overtime workflow.
- Local `presensi.db` has no attendance, roster, shift, payroll, manual request, correction, or device rows; the local DB proves schema presence, not populated production behavior.

## Scope and Non-Scope

Scope:

- Existing Employee/User to Assignment, Site, Work Plan, Roster, Attendance Event, Calculation, Correction/Approval, Report, and Payroll consumer paths.
- Schema/bootstrap evidence from `presensi.db` and `app.py`.
- Route/controller/helper evidence from `app.py`.
- Template evidence from `templates/dashboard/admin_attendance.html`, `templates/dashboard/admin_rosters.html`, and `templates/dashboard/manual_attendance.html`.
- Service evidence from `services/assignment.py`.
- Test evidence from `tests/test_workforce_saas_phase2_3_baseline.py`, `tests/test_attendance_payroll_integration.py`, and `tests/test_hris_flow_integrity.py`.

Non-scope:

- No runtime implementation.
- No schema/migration changes.
- No permission changes.
- No UI/JavaScript changes.
- No test fixes.
- No commit, push, deploy, or data cleanup.

## Protected Baselines

Organization Structure remains protected:

| Domain | Source of truth |
| --- | --- |
| Organization unit | `departments` |
| Position | `positions` |
| Job level | `job_levels` |
| Grade | `grades` |
| Reporting line | `positions.reports_to_position_id` |
| Employee organization state | `employee_employments` |
| Organization Chart | Organization Structure service |

Employee Movement and Rehire remain protected. Movement/Rehire own request reason, approval, before/after, effective date, scheduler, apply history, stale guard, movement history, rehire workflow, and employment period.

Assignment baseline is protected and already completed through integration STAGE 8:

- `assignments.employee_id` exists as additive canonical employee identity.
- `assignments.employee_user_id` remains legacy compatibility.
- `sites.id` is canonical operational location.
- `branch_id` remains compatibility metadata.
- AssignmentService/AssignmentRepository exist in `services/assignment.py`.
- Assignment delete is archived through service behavior.
- Movement/Rehire can store and apply `assignment_payload` and `operational_assignment_snapshot`.
- Known warning remains: local DB assignment `id=1`, `site_id=3`, `branch_id=4`.

## Runtime Flow Map

Current employee self-service runtime:

| Step | Current behavior | Evidence |
| --- | --- | --- |
| Authenticate | Employee API requires employee role session. | `app.py:3692`, `app.py:3729`, `app.py:3747`, `app.py:3985` |
| Resolve employee | Looks up employee by `user.email`; blocks if missing. | `app.py:3776`, `app.py:3781`, `app.py:3991` |
| Resolve assignment | Calls `_get_active_assignment(user.id)`. | `app.py:3785`, `app.py:3994`, `app.py:20809` |
| Resolve site | Reads site from assignment `site_id`. | `app.py:3792`, `app.py:3997` |
| Resolve policy | Reads attendance policy by site/client/assignment shift. | `app.py:3803`, `app.py:4002`, `app.py:21293` |
| Resolve work plan | Calls `_resolve_employee_work_plan(user.id, today)`. | `app.py:3808`, `app.py:4007`, `app.py:38457` |
| Validate leave/state | Blocks approved leave, duplicate check-in, duplicate checkout. | `app.py:3812`, `app.py:3821`, `app.py:4010` |
| Validate method/evidence | Validates GPS, QR, selfie, proof nonce, device/selfie metadata. | `app.py:3854`, `app.py:3909`, `app.py:44261`, `app.py:44359` |
| Write attendance | Inserts a row into `attendance` with assignment/site/policy/work-plan/risk snapshots. | `app.py:44822`, `app.py:44958` |
| Reporting | Reports read `attendance`, then re-resolve assignment by employee email/date. | `app.py:40861`, `app.py:41187` |
| Payroll | Payroll can read baseline attendance summary or work-plan summary depending feature flag. | `app.py:39299`, `app.py:39434`, `app.py:39631` |

## Active Schema and Services

Active tables found in local SQLite schema:

| Table | Current status | Key columns |
| --- | --- | --- |
| `attendance` | ACTIVE | `employee_id`, `employee_email`, `date`, `time`, `action`, `assignment_id`, `site_id`, `branch_id`, `policy_snapshot`, `work_plan_snapshot`, scheduled shift fields, risk/evidence fields |
| `attendance_policies` | ACTIVE | `tenant_id`, `scope_type`, `client_id`, `site_id`, `shift_id`, duration/grace/GPS/selfie/payroll fields |
| `attendance_proof_nonces` | ACTIVE | proof nonce, `user_id`, action, method, assignment/site, expiry/use timestamps |
| `attendance_devices` | ACTIVE | `user_id`, `employee_email`, device hashes, trusted status |
| `attendance_corrections` | PARTIAL | before/after/reason/status fields exist, but no complete runtime correction workflow found |
| `manual_attendance_requests` | ACTIVE SUPPORTING | employee/email/date/time/action/reason/status/review fields |
| `shifts` | ACTIVE | start/end, grace, `minimum_work_minutes`, `is_overnight`, `is_off_day`, tenant/code |
| `work_mode_policies` | ACTIVE | table exists; local DB has 5 default rows |
| `site_shift_availability` | ACTIVE | site/shift default availability |
| `employee_rosters` | ACTIVE | `employee_user_id`, assignment/site/shift/work mode/date/status/lock/approval |
| `employee_schedules` | LEGACY/SUPPORTING | calendar schedule source, syncable to rosters |
| `payroll` | ACTIVE CONSUMER | attendance summary, work-plan review, overtime JSON, official source |

Local DB row counts on 2026-07-18:

| Table | Rows |
| --- | ---: |
| `attendance` | 0 |
| `attendance_corrections` | 0 |
| `manual_attendance_requests` | 0 |
| `attendance_policies` | 1 |
| `shifts` | 0 |
| `work_mode_policies` | 5 |
| `site_shift_availability` | 0 |
| `employee_rosters` | 0 |
| `employee_schedules` | 0 |
| `assignments` | 1 |
| `payroll` | 0 |
| `attendance_devices` | 0 |

Services:

- Assignment has a real service boundary: `services/assignment.py`.
- Attendance, roster, shift, work mode, reports, payroll helpers are still concentrated in `app.py`.
- No dedicated AttendanceService, AttendanceCalculationService, RosterService, TimesheetService, or OvertimeService was found.

## Employee Identity Contract

Current runtime identity:

| Runtime Path | Current Identity | Canonical Target | Compatibility Needed | Risk |
| --- | --- | --- | --- | --- |
| Employee self-service readiness | `users.id` session plus `users.email -> employees.email` | `employees.id` with `users.id` as account identity | Keep session user for login; resolve canonical employee explicitly | HIGH: employee without login cannot use this path; email remains bridge |
| Employee check-in/checkout | `_get_active_assignment(user.id)` plus `_employee_by_email(user.email)` | `employees.id` plus Assignment as-of work date | Keep `user_id` for self-service auth only | HIGH: current assignment resolution is user-id based |
| Attendance record storage | `attendance.employee_id` stores employee id; `employee_email` also stored | `attendance.employee_id` canonical, email as display/snapshot | Keep email for legacy report/export | MEDIUM: readers still join by email |
| Roster | `employee_rosters.employee_user_id` | `employee_id` or assignment id with canonical employee | Keep `employee_user_id` during compatibility | HIGH: roster precedence is not canonical employee based |
| Assignment | `employee_id` additive plus `employee_user_id` legacy | `assignments.employee_id` | Keep `employee_user_id` until consumers migrate | MEDIUM: service exists but attendance does not use it canonically |
| Manual attendance request | `manual_attendance_requests.employee_id` plus email | `employees.id` plus assignment/site snapshot | Keep email for legacy requester visibility | HIGH: approved insert lacks assignment/work-plan snapshot |
| Reports/export | employee email, user id filters, assignment re-resolved by email/date | canonical employee id/date context | Keep email filters for exports | HIGH: historical report can drift if assignment resolution changes |
| Payroll | employee email input and `payroll.employee_id`; attendance summaries by email | canonical employee id period input | Keep employee email API until migrated | MEDIUM: payroll can read work plan but identity is still email-heavy |

Conclusion: Attendance stores `employee_id`, but its main runtime identity is still session user and email. Canonical `employees.id` is not yet the primary input contract across check-in, roster, reports, and payroll.

## Assignment-Attendance Integration

Confirmed active integration:

- Attendance check-in/checkout requires an active assignment for the logged-in user.
- `attendance.assignment_id` and `attendance.site_id` are written by `_create_attendance_record`.
- Work-plan snapshot includes `assignment_id`, shift, work mode, and location validation source.
- Work-plan resolver checks assignment as-of the target date in `_resolve_employee_work_plan_with_conn`.

Limitations:

- Check-in/checkout call `_get_active_assignment(user.id)`, which uses current active assignment by user id and only then the target work plan.
- `_active_assignment_context(user, date_key)` calls `_get_active_assignment(user.id)` first, then rejects if date is outside that assignment. It does not search for another assignment valid on the requested historical date.
- Reports call `_assignment_for_employee_date_with_conn(conn, email, date_key)` to improve date context, but the path is email based and report-specific.
- Manual approval inserts attendance without `assignment_id`, `site_id`, `policy_snapshot`, or `work_plan_snapshot`; it writes `branch_id` from compatibility scope.

Target impact: Stage 2 should introduce a single Attendance Assignment Context resolver that accepts canonical `employee_id`, optional `user_id`, and work timestamp/date, then returns assignment/site/tenant/work-plan context.

## Site and Tenant Resolution

Current:

- Self-service attendance resolves site from `assignment.site_id`.
- `_create_attendance_record` writes `site_id` from site/assignment and sets `branch_id = site_id` when client id exists.
- If client id is missing, `_enterprise_scope_for_employee_email()` resolves from `users.branch_id/site_id`, active assignment site, or employee site/branch.
- Report reads use `COALESCE(a.site_id, a.branch_id, e.site_id, e.branch_id)` and assignment joins.
- Bootstrap/backfill uses `COALESCE(attendance.site_id, attendance.branch_id)` for tenant/project repair.

Classification:

- `site_id`: ACTIVE but not exclusive.
- `branch_id`: LEGACY compatibility, still present in attendance read/write paths.
- Tenant resolution: PARTIAL; stored on attendance when available, but also derived from site/client/user/employee/assignment in reports.

Risk: Attendance can still treat branch/site fallback as equivalent. This is acceptable as compatibility only, but it is not aligned with the Assignment target boundary.

## Shift Master

Current:

- `shifts` table exists with `start_time`, `end_time`, `grace_minutes`, `rules_json`, `tenant_id`, `code`, `minimum_work_minutes`, `is_overnight`, and `is_off_day`.
- Shift helpers exist in `app.py`: `_get_shift_by_id`, `_list_shifts`, `_create_shift`, `_update_shift`, `_toggle_shift`, `_shift_snapshot_from_row`.
- Admin settings routes exist for shift create/update.
- Local DB currently has 0 shift rows.

Classification: ACTIVE schema and runtime, but local data empty.

Gaps:

- Break rules are not represented as first-class calculation fields.
- Timezone is not on shift master; site has `timezone`.
- No separate shift pattern/rotation master table was found; roster bulk pattern accepts shift ids.

## Work Schedule and Calendar

Current:

- `employee_schedules` exists with employee/date/start/end/break fields.
- Calendar tables exist (`calendar_events`, `calendar_notes`, `calendar_tasks`) but no `work_calendar` or `holiday` table was found.
- `_sync_employee_schedules_to_rosters()` can convert employee schedules into rosters when shift can be matched.

Classification:

- `employee_schedules`: EXISTING SUPPORTING MODULE / LEGACY calendar schedule.
- Work calendar/holiday: NOT FOUND as authoritative attendance calendar.
- Public/company/site holiday behavior: NOT FOUND in core attendance calculation.

## Roster and Precedence

Current:

- `employee_rosters` table exists with date, assignment, site, shift, work mode, lock, approval, and source fields.
- Admin roster page exists at `templates/dashboard/admin_rosters.html` with list, daily create/update, bulk generate, copy, import CSV, and lock tabs.
- Routes exist under admin blueprint for `/rosters`, save, bulk-generate, copy, import, and lock.
- `_resolve_employee_work_plan_with_conn()` reads roster first for `employee_user_id` and `roster_date`; if found, it returns `source = roster`.
- If roster is absent, the resolver reads active assignment for the date and returns `source = assignment`.
- Tests verify roster override, overnight shift snapshot, payroll work-plan dry run, Employee V2 summary, and roster bulk tools.

Classification: ACTIVE, but still keyed by `employee_user_id` rather than canonical `employee_id`.

Precedence verified:

1. Employee roster on date.
2. Active assignment on date.
3. Missing plan returns `ready = False` with blocker.

Site/company fallback is not a mature explicit schedule fallback; work mode policy defaults exist, but shift fallback requires assignment or roster.

## Raw Attendance Events

Current raw-ish event table: `attendance`.

Fields include:

- Fact fields: date, time, action, method, source, created_at, device_time, lat/lng, selfie path/hash, device hashes, proof/device evidence.
- Context fields: employee id/name/email, tenant/client/site/branch, assignment id, manual request id.
- Snapshot fields: policy snapshot, work plan snapshot, scheduled shift fields, work mode fields.
- Interpreted fields: late flag, early checkout flag, location flags, risk score/level/status.

Classification: ACTIVE but mixed raw event and interpretation table.

Gaps:

- No separate immutable `attendance_events` table found.
- No punch grouping/session table found.
- No idempotency key for check-in/checkout ingestion beyond same-day action uniqueness checks and proof nonce validation.
- Multiple punches are largely blocked by daily check-in/check-out existence checks.

## Attendance Calculation

Current:

- Late is calculated at write time using `calculate_late()` and schedule context.
- Early checkout is calculated at write time using `_early_checkout_flag()`.
- Duration helper `calculate_work_duration()` handles checkout time less than check-in by adding 24 hours.
- Payroll work-plan calculation aggregates attendance by cycle and checks minimum work minutes.
- Report APIs compute late minutes/status from stored rows and assignment context.

Classification: PARTIAL.

Gaps:

- No separate `attendance_calculations` table.
- No calculation version/snapshot beyond policy/work-plan JSON on raw attendance rows and payroll `calculation_version`.
- No recalculation queue/command found for attendance after roster/shift/policy correction.
- Break deduction is not applied as a first-class attendance calculation. `employee_schedules` has `break_start/break_end`, but core attendance calculation does not use a formal break policy.
- Missing punch is implicit in reports/payroll, not stored as calculation status.

## Overnight and Timezone Handling

Current:

- Shift snapshot marks `is_overnight` from explicit flag or start time greater than end time.
- Attendance row stores `scheduled_is_overnight`.
- `calculate_work_duration()` supports checkout after midnight by adding 24 hours when checkout minutes are lower than check-in minutes.

Gaps:

- Self-service writes always use `_today_key()` and server time for `attendance.date` and `attendance.time`.
- Duplicate action checks use employee email plus that date.
- There is no documented work-date derivation policy for check-in before midnight and checkout after midnight.
- Site `timezone` exists, but self-service write path does not show a robust site-timezone conversion policy.

Classification: PARTIAL; overnight flags exist, but authoritative work-date policy is missing.

## Attendance Correction and History

Current:

- `attendance_corrections` table exists with `attendance_id`, `before_json`, `after_json`, `reason`, `status`, created/review fields, and soft-delete fields.
- Manual attendance request approval exists and inserts an attendance row atomically.
- Forensic review updates review status/note for anti-fraud review.

Gaps:

- No active route found that creates/approves a full `attendance_corrections` workflow.
- Manual approval writes to `attendance` directly and does not store assignment/work-plan/policy snapshot.
- No recalculation trigger after manual approval/correction.
- No payroll lock integration found for corrections.
- Hard cleanup/delete migration helpers exist for legacy normalization, but normal admin correction should not rely on destructive paths.

Classification: PARTIAL / HOOK ONLY for correction table; ACTIVE for manual request approval.

## Timesheet Status

Search result:

- No table, route, service, template, or test named timesheet was found in runtime search.

Classification: NOT FOUND / OPTIONAL FUTURE DOMAIN.

Boundary:

- Do not create timesheet as part of Attendance core unless a future instruction requires project/task hour allocation.

## Overtime Status

Current:

- Payroll profile has `overtime_rate`.
- Payroll table has `overtime_json`.
- Payroll calculation carries overtime breakdown if available.

Gaps:

- No overtime request table/service/approval route was found.
- No planned overtime versus actual overtime reconciliation was found.
- No approved overtime contract feeding payroll was found.

Classification: PARTIAL payroll metadata only / OPTIONAL FUTURE DOMAIN.

Boundary:

- Do not treat worked duration or late checkout as approved payable overtime.

## Reporting and Export

Current:

- Admin attendance page uses `admin_attendance.html`.
- Basic CSV export exists at admin `/attendance/csv`.
- Report APIs exist for attendance, summary, late, absent, and advanced report variants.
- Reports read `attendance` rows and often re-resolve assignment by employee email/date.
- CSV output includes company metadata preamble and risk/evidence columns.

Classification: ACTIVE.

Gaps:

- Reports read raw/interpreted attendance rows, not a stable attendance calculation table.
- Report site resolution still includes `branch_id` compatibility fallback.
- Historical reports may drift if assignment lookup by email/date changes and attendance lacks stable context on older/manual rows.

## Payroll Dependency

Current:

- Payroll has baseline attendance summary and work-plan based summary.
- Payroll V2 cutover determines whether official source is baseline or work plan.
- Payroll stores work-plan dry-run JSON, scheduled/roster/fallback/off/mobile/onsite counts, under-minimum work days, and review approval fields.
- Tests verify payroll work-plan dry run, official source, cutover readiness, review approval, bulk approval, and monitoring.

Classification: ACTIVE CONSUMER.

Gaps:

- Payroll still accepts employee email and reads attendance by email-heavy paths.
- There is no approved overtime source.
- There is no separate attendance calculation output contract; payroll consumes helper summaries.

## Permission and Tenant Isolation

Current:

- Employee APIs require employee roles.
- Manual attendance approval has backend permission guard through `_require_manual_approver`, `_can_approve_manual`, and `_approver_can_handle`.
- Admin pages and API routes use role/module guards.
- Tests cover attendance approval permission and tenant API scope.

Known residuals from Assignment handover:

| Residual | Classification | Notes |
| --- | --- | --- |
| Legacy report API fixture returns 403 with session-only `user_id=0` | TEST FIXTURE DRIFT | Do not weaken production authorization to pass old fixture. |
| Attendance CSV expectation changed after company metadata preamble | EXPECTATION DRIFT | Update test expectation when in scope. |
| Signup selfie persistence residual | PRODUCT DEFECT or TEST DRIFT, UNCERTAIN | Needs focused reproduction. |
| Staff HO readiness older assumption | LEGACY COMPATIBILITY | Related to internal/HO site assumptions. |
| Branch/site admin flow compatibility assumptions | LEGACY COMPATIBILITY | Must be preserved until canonical site migration completes. |
| Some suites need `DISABLE_PLATFORM_OWNER_SEED=1` | ENVIRONMENT/SEED ISSUE | Do not alter product permission behavior for this. |

## Existing Test Coverage

Targeted tests found:

- `tests/test_workforce_saas_phase2_3_baseline.py` verifies work-plan resolver, roster override, overnight shift snapshot, attendance readiness/snapshot, payroll work-plan dry run, Payroll V2 cutover, roster UI/tools, Employee V2 work-plan summary, payroll review, monitoring, and permission gates.
- `tests/test_attendance_payroll_integration.py` verifies policy resolution and payroll period/attendance integration, but it seeds attendance rows directly in several cases.
- `tests/test_hris_flow_integrity.py` verifies attendance policy snapshot storage and some guard-tour dependencies on attendance/assignment/site.
- `test_api_attendance.py` is a local debug script, not a pytest-style core suite.

Gaps:

- No dedicated canonical `employee_id` attendance identity suite.
- No historical transfer/rehire attendance context suite.
- No manual request assignment/site/work-plan snapshot test.
- No raw event versus recalculation suite.
- No correction history plus payroll lock suite.
- No formal holiday/work calendar suite.
- No approved overtime workflow suite.

## Broad Regression Residual Classification

| Item | Classification | Action |
| --- | --- | --- |
| Report fixture 403 with session-only `user_id=0` | TEST FIXTURE DRIFT | Fix fixture identity/session if later in scope. |
| Attendance CSV expectation after metadata preamble | EXPECTATION DRIFT | Update CSV tests to include document preamble. |
| Signup selfie persistence | UNCERTAIN | Reproduce before classifying as product defect. |
| Staff HO readiness old assumption | LEGACY COMPATIBILITY | Reconcile with internal site/Assignment contract later. |
| Branch/site admin assumptions | LEGACY COMPATIBILITY | Keep branch as compatibility only; migrate readers gradually. |
| `DISABLE_PLATFORM_OWNER_SEED=1` requirement | ENVIRONMENT/SEED ISSUE | Document in test command notes. |

## Source-of-Truth Conflicts

| Data/Action | Current Owner | Current Storage | Current Consumer | Target Owner | Required Adapter | Status |
| --- | --- | --- | --- | --- | --- | --- |
| employee identity | Mixed user/email/employee | `users`, `employees`, `attendance.employee_id/email` | attendance APIs, reports, payroll | `employees.id` | EmployeeIdentityResolver | PARTIAL |
| login identity | Session user | `users.id` | employee APIs | `users.id` | Auth-to-employee bridge | ACTIVE |
| tenant | Derived/stored | `tenant_id` across records | reports/payroll/admin | tenant/company scope | Tenant context snapshot | PARTIAL |
| client | Assignment/site/attendance | `client_id` | reports/payroll | Assignment/site snapshot | Assignment context resolver | PARTIAL |
| site | Assignment plus attendance | `assignments.site_id`, `attendance.site_id` | attendance/report/payroll | `sites.id` | Canonical site adapter | PARTIAL |
| branch compatibility | Legacy fallback | `branch_id` | reports/manual/repair paths | Compatibility only | Branch-to-site presenter | LEGACY |
| Assignment period | Assignment | `assignments.start_date/end_date/status` | attendance readiness/report | Assignment | as-of-date resolver | PARTIAL |
| default shift | Assignment | `assignments.shift_id` | work plan/payroll | Assignment | Work-plan resolver | INTEGRATED |
| work mode | Assignment/work mode policy | assignment fields, `work_mode_policies` | readiness/attendance/payroll | Assignment default, roster override | Work-plan resolver | INTEGRATED |
| shift definition | Shift master | `shifts` | work plan/attendance/payroll | Shift/Work Schedule | Shift snapshot | ACTIVE |
| working hours | Shift master | `shifts.start_time/end_time` | late/early/payroll | Shift/Work Schedule | Calculation contract | PARTIAL |
| break policy | Legacy schedule only | `employee_schedules.break_*` | not core calculation | Shift/Work Schedule | Break policy model | NOT FOUND |
| work calendar | Calendar/task docs | calendar tables | admin calendar | Work Calendar | Calendar-to-workday adapter | NOT FOUND |
| roster | Roster | `employee_rosters` keyed by user | work plan/payroll/UI | Roster | employee_id migration adapter | ACTIVE/PARTIAL |
| raw attendance event | Attendance table | `attendance` | reports/payroll | Attendance Event | immutable event contract | ACTIVE/PARTIAL |
| attendance work date | Server date | `attendance.date` | all consumers | Attendance Calculation policy | work-date resolver | PARTIAL |
| attendance status | Derived flags/report labels | `late_flag`, report status | reports/payroll | Attendance Calculation | calculation table/result | PARTIAL |
| worked duration | Helper derived | not stored as event calc | payroll work-plan helper | Attendance Calculation | calculation result | PARTIAL |
| late/early minutes | Late derived, early flag | flags plus report minutes | reports/payroll | Attendance Calculation | recalculable calc | PARTIAL |
| missing punch | Implicit | none | reports/payroll | Attendance Calculation | missing-punch status | NOT FOUND |
| correction | Manual request/correction hook | `manual_attendance_requests`, `attendance_corrections` | admin attendance | Attendance Correction | correction workflow | PARTIAL |
| overtime | Payroll metadata | `overtime_rate`, `overtime_json` | payroll | Overtime | separate approval contract | PARTIAL |
| timesheet | none | none | none | Timesheet | future module | NOT FOUND |
| payroll input | Payroll helper | `payroll`, helper summaries | payroll APIs/UI | Payroll | attendance output contract | PARTIAL |
| report/export | Reports | `attendance`, CSV | admin/report APIs | Reporting | calculation/report view | ACTIVE/PARTIAL |
| selfie/location evidence | Attendance anti-fraud | `attendance`, `attendance_devices` | review/report | Attendance Event | evidence metadata contract | ACTIVE |

## Duplicate and Orphan Artifacts

Potential duplicate/source conflicts:

- `attendance.employee_id` currently means employee table id, while older helper `_attendance_checkins_for_date` treats `attendance.employee_id` as user id fallback when mapping checkins. This is a HIGH risk naming/legacy conflict.
- `attendance.site_id` and `attendance.branch_id` both exist and are coalesced in readers.
- `employee_rosters.employee_user_id` duplicates canonical employee identity work.
- `employee_schedules` overlaps with roster but is now best treated as legacy calendar schedule/sync source.
- `attendance_corrections` exists but lacks full workflow usage.
- Payroll has `overtime_json`, but no Overtime authority creates it as an approved domain object.

Not found:

- `attendance_events` table.
- `attendance_calculations` table.
- `work_calendar` table.
- `holiday` table.
- `timesheet` table/service/route/template.
- `overtime_requests` or equivalent approval workflow.

## Critical Blockers

CRITICAL:

- Attendance canonical identity is not complete. Check-in/checkout still resolve through `users.id` and email before storing `employee_id`.
- Raw events and calculations are mixed in the same `attendance` table, with no recalculation contract.
- Work-date policy for overnight shifts is not authoritative.

HIGH:

- Attendance assignment resolution is not a reusable canonical employee/as-of-date resolver.
- Branch fallback remains in attendance/report/manual paths.
- Manual attendance approval inserts incomplete attendance context with no assignment/site/work-plan/policy snapshot.
- Reports can re-resolve historical assignment by email/date instead of relying on stable attendance context.
- Roster is keyed by `employee_user_id`.

MEDIUM:

- Break rules, work calendar, and holiday handling are not first-class.
- Attendance correction table exists but workflow is incomplete.
- Payroll work-plan integration is stronger than core attendance calculation, so downstream Payroll can become more mature than upstream Attendance.
- Local DB has empty runtime rows for the audited modules, limiting data-quality confidence.

LOW:

- Timesheet and advanced Overtime are missing optional domains and should stay out of core Attendance implementation.
- Some test residuals are fixture/expectation/environment issues, not production authorization fixes.

## Recommended Boundary

Required core for next implementation:

- Canonical employee identity resolution.
- Assignment as-of-date and canonical site context.
- Roster-over-assignment work-plan resolution migrated toward canonical employee.
- Immutable raw attendance event contract.
- Separate attendance calculation result/contract.
- Work-date and overnight policy.
- Manual/correction history with recalculation trigger.
- Report/payroll output contract.
- Permission and tenant/site validation in backend.

Existing supporting modules to keep and connect:

- `attendance_policies`
- `shifts`
- `work_mode_policies`
- `site_shift_availability`
- `employee_rosters`
- `employee_schedules` as legacy/sync source only
- Payroll V2 work-plan review
- Manual attendance request approval, after context hardening

Optional/future:

- Timesheet/project/task hours.
- Approved overtime request workflow.
- Advanced biometric/device ingestion.
- AI anomaly detection beyond current fraud scoring.
- New payroll/leave engines.

Stop condition met: Stage 0 produced documentation only and no runtime changes.
