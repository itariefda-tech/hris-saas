---
title: "Attendance Core Enterprise Architecture"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Attendance Core Enterprise Architecture

Last updated: 2026-08-02
Status: enterprise audit and architecture validation checkpoint

## Objective

Dokumen ini adalah checkpoint audit, gap analysis, architecture validation,
refactor boundary, integration, testing, dan documentation untuk Attendance Core.
Arahnya mengikuti kontrak canonical terbaru:

```text
attendance_events
-> attendance_calculations
-> approved and locked timesheets
-> approved overtime_requests and locked overtime period
-> payroll with official_calculation_source = approved_timesheet_and_overtime
```

Jalur lama seperti `attendance_summary_by_cycle`, Payroll V2 `work_plan`, dan
Assignment fallback hanya boleh dibaca sebagai compatibility atau historical
evidence. Jalur tersebut tidak boleh dijadikan authority resmi baru.

## Audit Summary

| Module | Existing | Partial | Missing | Action |
| --- | --- | --- | --- | --- |
| Policy & Rules | Yes | Yes | No | Keep `attendance_policies`; use configurable rule columns and data-quality checks; do not hardcode rule behavior in UI. |
| Work Schedule | Yes | Yes | No | Use Employee Roster as current schedule authority; Shift/Work Mode remain master data and context. |
| Attendance Capture | Yes | Yes | No | Keep self-service/manual/device event contracts converging into `attendance_events`; legacy `attendance` remains compatibility. |
| Work Mode | Yes | Yes | No | Use `work_mode_policies` and version snapshots; Work Mode controls context/location, not payroll authority. |
| Attendance Processing | Yes | Yes | No | Use `attendance_calculations` as versioned daily authority; raw Attendance must not be payroll authority. |
| Attendance Regularization | Yes | Yes | No | Manual/correction flows create requests and canonical recalculation evidence; approval workflow remains bounded to existing request lifecycle. |
| Leave Management | Yes | Yes | No | Approved leave is an input to Attendance Calculation; leave approval engine is separate from Attendance Core. |
| Timesheet | Yes | No | No | `timesheets` and `timesheet_entries` are canonical approved/locked period authority. |
| Overtime | Yes | No | No | `overtime_requests`, calculations, histories, and period locks provide payable Overtime authority. |
| Attendance Dashboard | Yes | Yes | No | Dashboard/report views must read calculated/contract data and avoid processing side effects. |
| Attendance Reports | Yes | Yes | No | Reports expose canonical outputs where available and preserve legacy CSV compatibility. |
| Attendance Audit Trail | Yes | Yes | No | Audit logs, histories, event snapshots, and calculation versions exist; immutable event discipline must be preserved. |
| Attendance Compliance | Yes | Yes | No | Compliance/risk views are read-only consumers of attendance facts and calculations. |

## Gap Analysis

Confirmed architecture gaps from the current audit pass:

- Attendance remains a modular-monolith implementation in `app.py`; there is no
  separate Attendance service package yet. This is acceptable for now because the
  repo pattern still keeps many canonical helpers in the Flask monolith.
- Legacy `attendance` still exists beside canonical `attendance_events`. It must
  stay readable for compatibility, but new authority should keep moving through
  canonical events and calculations.
- Some dashboards and legacy reports still compute or coalesce compatibility data.
  They must not be used as proof that the canonical processing layer is optional.
- Policy, break, holiday, leave, timesheet, and overtime rules are now represented
  in backend contracts, but browser E2E coverage is still lighter than the full
  audit prompt requires.
- Root-level `ROADMAP.md` is intentionally not created because repo guidance keeps
  module documentation under `docs/`.

No confirmed duplicate table or missing enterprise module requires creating a new
Attendance module in this pass. Existing canonical tables and routes should be
extended instead of recreated.

## Architecture Validation

Canonical source map:

| Domain | Canonical source |
| --- | --- |
| Organization | Organization Structure and tenant hierarchy |
| Employee | `employees` and Employee master/detail services |
| Assignment | `assignments` through Assignment service/contracts |
| Site | `sites` as operational location/geofence |
| Shift | `shifts` as master time definition |
| Roster | `employee_rosters` as current Employee/date schedule authority |
| Work Mode | `work_mode_policies` and version snapshots |
| Attendance fact | `attendance_events` |
| Attendance result | `attendance_calculations` |
| Period authority | approved and locked `timesheets` |
| Overtime authority | approved `overtime_requests` plus locked overtime period |
| Payroll authority | `payroll_authority_json` from approved timesheet and overtime |

Key architecture rules:

1. Attendance Capture writes facts; it does not approve payroll.
2. Attendance Processing derives versioned calculation results; it does not mutate
   Employee, Assignment, or Shift master data.
3. Regularization and Leave produce requests/evidence; they do not bypass the
   canonical calculation and timesheet gates.
4. Timesheet approval locks the Attendance result snapshot for a period.
5. Overtime payable value comes only from approved Overtime requests and a locked
   period, not from late checkout alone.
6. Payroll is official only when it validates the approved timesheet and overtime
   authority snapshot.

## Refactoring Summary

No structural runtime refactor was applied in this checkpoint because the audit
found that the canonical Attendance Core entities already exist. The refactor
decision is:

- do not create duplicate Attendance services, tables, routes, or repositories;
- keep legacy tables as compatibility readers until zero-use evidence exists;
- use existing DS-9 canonical helpers, CLI commands, and tests as the active
  enterprise path;
- document the authority chain so future changes do not regress to legacy
  payroll-from-raw-attendance behavior.

## Implementation Summary

Implemented in this checkpoint:

- added this `ATTENDANCE_ARCHITECTURE.md` under `docs/attendance-payroll/`;
- updated the repo documentation map and README pointer to make the architecture
  document discoverable;
- restored the missing local `work_mode_contract` binding inside canonical
  Attendance Calculation so DS1/DS3/DS4 contract tests pass again.

Existing implementation already present in codebase:

- canonical event schema and writer contract for `attendance_events`;
- versioned `attendance_calculations`;
- canonical timesheet generation, submit, approve, reject, reopen, and export;
- overtime request, calculation, approval, rejection, period lock, and reopen;
- canonical workflow commands and data-quality reports;
- admin UI surface for Timesheet and Overtime.

## Integration Summary

Primary integration flow:

```text
Employee/Device/Manual attendance action
-> Attendance context resolver
-> attendance_events
-> attendance_calculations
-> timesheets / timesheet_entries
-> overtime_requests / overtime_calculations / overtime_period_locks
-> payroll official source approved_timesheet_and_overtime
-> dashboard, reports, export, compliance
```

Integration guardrails:

- frontend displays backend decisions and must not own attendance business rules;
- reports and dashboards are read-only consumers;
- no approval workflow should be invented inside Regularization or Leave beyond
  existing bounded request lifecycle;
- Approval Workflow integration can be built later on top of submitted request
  states without changing canonical Attendance authority.

## Testing Summary

Primary regression targets for this architecture:

```text
python -m py_compile app.py
python -m pytest tests/test_attendance_payroll_integration.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_payroll_source_ds5.py tests/test_admin_timesheet_overtime_ui.py tests/test_attendance_auto_checkout.py -q --tb=short
python -m pytest tests/test_attendance_payroll_playwright_e2e.py -q --tb=short
python -m pytest tests/test_jinja_template_integrity.py -q
```

The isolated canonical browser E2E is now implemented in
`tests/test_attendance_payroll_playwright_e2e.py`. It proves real browser actions,
network responses, reload persistence, final Timesheet and Overtime locks, Payroll
official-source authority, and a clean JavaScript `pageerror` stream. This is an
application-layer checkpoint; it does not prove deployment scheduler or physical
device behavior.

The former Attendance/Payroll integration suite is now canonical and isolated:
each test uses a temporary database with tenant pay-cycle configuration, immutable
Work Mode roster snapshots, and approved/locked Timesheet plus Overtime-period
authority for Payroll creation. The exact backend gate passes 44 tests, and the
browser gate passes one complete E2E. Both gates are wired into
`.github/workflows/attendance-payroll-canonical.yml`; its remote runner result is
tracked separately below.

Remote publication on 2026-08-06 opened draft PR `#1`, but GitHub Actions stopped
at `startup_failure` before creating any job or log. The complete workflow and a
minimal one-step diagnostic both pass `actionlint` and fail identically. Repository
Actions permissions are enabled/all-actions, and GitHub reports the Actions service
operational. Treat remote CI as externally blocked by private-repository hosted
runner entitlement, billing, or an account-level restriction; do not treat the
local 44 backend plus one browser pass as remote runner evidence.

## Open Risks

- The canonical Attendance -> Timesheet -> Overtime -> Payroll browser mutation
  chain is complete. Dashboard/Reports breadth, subjective responsive visuals,
  and physical-device proof capture remain external release coverage.
- Legacy report paths and raw attendance compatibility remain active and should be
  monitored with data-quality commands before cutover decisions.
- Moving Attendance helpers out of `app.py` into a dedicated service package would
  be a larger architecture refactor and should be authorized as a separate phase.

## Next Recommended Step

Priority: deployment confidence.

The repository owner selected a non-GitHub verification route. The exact local
release gate now passes 44 backend tests plus one canonical browser E2E. The
existing `scripts/production_rehearsal.py` also provides an
`attendance-scheduler` mode that invokes the real Flask auto-checkout CLI from a
separate OS process against disposable data, repeats the invocation, and verifies
single-write persistence plus Calculation and Timesheet output.

The next deployment decision is selecting the actual scheduler platform and
registering this command there. This checkout has no staging credential or
registered external worker, and the product roadmap still classifies external
workers as deployment backlog. That operational change requires an explicit
platform target; runtime service extraction remains a separate architecture phase.
