# POST-R1H Downstream Readiness Audit

## Audit Decision

- Phase: `DS-0 — Post-R1H Downstream Audit`
- Status: **Completed and Verified**
- Audit date: 2026-07-19
- Repository baseline: branch `main`, commit `88daadb`
- Scope: read-only architecture, schema, data-quality, security, performance, tests, and documentation audit
- Database changes: none
- Application behavior changes: none
- DS-0 recommended next phase: **DS-1 — Canonical Attendance Calculation**
- Current recommended next phase after DS-2 completion: **DS-3 — Canonical Timesheet**

Shift Core is ready as an upstream authority. The downstream chain is not yet ready
to be treated as one enterprise-grade, end-to-end payroll authority. The most
important gap is that Attendance Calculation is still a persisted dry-run contract,
while reports and Payroll continue to have separate calculation/read paths.

## Scope and Method

The audit covered:

- Attendance Calculation, break, late, early leave, missing punch, and correction;
- Timesheet and overtime;
- leave, holiday, rest day, and absence precedence;
- Payroll V2 and legacy Payroll;
- Reports, CSV/export, Employee Portal, Supervisor-facing flows, Communication,
  Patrol, and billing applicability;
- feature flags, background jobs, fixtures, documentation, schema, indexes,
  performance evidence, permissions, and tenant isolation;
- the local `presensi.db`, source code, migrations, tests, and current integration
  documentation.

No DS-1 implementation, new domain table, cutover, legacy removal, or large
downstream modification was performed in DS-0.

## Executive Readiness

| Area | Status | Audit conclusion |
|---|---|---|
| Shift Master and Employee Roster | Ready | `employee_rosters` is the active Employee Shift authority by business date. |
| Attendance snapshot | Ready with compatibility path | Snapshot-first historical reconstruction exists; live resolver is retained only for legacy records without a snapshot and is marked with provenance. |
| Attendance Events | Ready as fact input | Canonical event contract and writer bridge exist, with idempotency and tenant-aware tests. |
| Attendance Calculation | Partial / blocker | `attendance_calculation_dry_runs` is not a final, versioned, lockable canonical result. |
| Break rules | Partial | Only a flat snapshot `break_minutes` can be deducted; paid, unpaid, fixed, event-based, limit, and overnight-break rules are not first-class. |
| Leave, Holiday, Rest Day | Partial / blocker | Off-day exists; Leave is used by some reports but not by the calculation engine; authoritative Holiday/Work Calendar is absent. |
| Timesheet | Not implemented | No canonical table, service, approval workflow, route, or lock model was found. |
| Overtime | Not implemented | Payroll accepts manual overtime inputs, but there is no candidate calculation plus request/approval authority. |
| Payroll | Partial / dual path | Legacy and Work Plan V2 attendance summaries coexist behind a feature flag; all local tenants have V2 disabled. |
| Reports and Export | Partial | Core attendance reports reconstruct schedule snapshots, but consumers are not yet consolidated and three baseline report/export tests fail. |
| Portal | Partial | Employee dashboard still reads `employee_schedules` for schedule presentation. |
| Communication and Patrol | Compatible | Post-R1H Shift context is roster-based; no new Shift authority was found. |
| Billing by Shift | Not applicable | No verified business rule requires billing from Shift; do not create it merely because Shift data exists. |
| Operations | Partial | A generic background-job framework exists, but no calculation/timesheet/payroll downstream worker is registered. |

## Source Inventory

| Domain fact/result | Current source | Authority classification | Notes |
|---|---|---|---|
| Employee schedule by date | `employee_rosters` + `shifts` | Canonical | Resolver is fail-closed when the roster is missing. |
| Attendance fact | `attendance_events` | Canonical target | Canonical writer bridge exists. |
| Attendance compatibility fact | `attendance` | Legacy operational source | Still read by reports and existing Payroll summaries. |
| Historical schedule evidence | Event `context_snapshot_json`, then legacy Attendance snapshot/columns | Canonical historical evidence | Snapshot wins over mutable master data. |
| Daily attendance result | `attendance_calculation_dry_runs` | Candidate only | Version is `stage5.dry_run.v1`; it is not final/locked. |
| Attendance correction | Attendance correction request/history tables | Canonical overlay candidate | Approval and result linkage are covered by stage tests. |
| Break evaluation | Work Plan snapshot `break_policy` / flat `break_minutes` | Incomplete | Frequently `not_configured`; no enterprise break policy contract. |
| Leave | `leave_requests` | Existing domain source | Approved leave is checked by absence reporting, but not by the calculation engine. |
| Holiday/work calendar | None | Missing | Generic calendar events are not an authoritative holiday source. |
| Rest/off day | Employee Roster status/Shift context | Canonical schedule context | Supported by the calculation candidate and absence report. |
| Timesheet | None | Missing | No source may be declared canonical yet. |
| Overtime approval | None | Missing | `overtime_hours`, rate, and JSON in Payroll are values/snapshots, not approval evidence. |
| Payroll result | `payroll` | Existing result source | Approved Payroll has mutation protection and stored snapshots. |
| Future schedule UI | `employee_schedules` in some consumers | Supporting/legacy parallel source | Must be cut over to Roster in a later consumer phase; it must not become a second authority. |

## Consumer Matrix

| Consumer | Current input | Snapshot behavior | Readiness / action |
|---|---|---|---|
| Check-in/out writer | Legacy Attendance plus canonical event bridge | Captures Work Plan context when enabled | Preserve bridge until controlled legacy retirement. |
| Attendance Calculation dry-run | Attendance Events, correction overlay, event snapshot; live Roster only for legacy gaps | Snapshot-first, provenance on live fallback | Promote through DS-1 with immutable versions and lock semantics. |
| Attendance report | Legacy `attendance`, then immutable schedule context reconstruction | Snapshot-first | Cut over only after DS-1/Timesheet source is available. |
| Late report | Attendance report result | Inherits report reconstruction | Same cutover as Attendance report. |
| Absence report | Employee population, Roster, legacy Attendance, approved Leave | Uses Roster expectation; no Holiday source | Fix precedence in DS-2, not in DS-0. |
| Advanced reporting | Legacy `attendance` plus reconstructed schedule context | Mixed | Consolidate in DS-6. |
| Calendar/schedule reporting | `employee_schedules` | Live supporting source | Migrate future schedule display to Employee Roster in DS-6. |
| Employee Portal schedule | `employee_schedules` | Live supporting source | Migrate future schedule display to Employee Roster in DS-6. |
| Supervisor-facing reporting | Existing report/service routes | Mixed | Define Timesheet approval view after DS-3. |
| Payroll legacy | `_calculate_attendance_summary_by_cycle` | Reads existing attendance path | Compatibility only after cutover. |
| Payroll V2 | `_calculate_attendance_summary_by_work_plan_cycle` | Roster/Work Plan path and stored Payroll snapshot | Disabled locally; not an official canonical Timesheet source. |
| Communication | Employee Roster Shift context | Current-date roster context | Compatible; verify again in DS-6 regression. |
| Patrol | Employee Roster Shift context | Current-date roster context | Compatible; verify again in DS-6 regression. |
| Billing | No verified Shift dependency | Not applicable | Keep `Billing by Shift = NOT APPLICABLE` unless a business requirement is approved. |
| CSV/export | Mirrors individual report implementations | Mixed | Baseline exposes a forensic CSV header regression; consolidate formats in DS-6. |

## Duplicate Calculation Paths

### Attendance and Payroll

Two Payroll attendance-summary paths remain:

1. `_calculate_attendance_summary_by_cycle`
2. `_calculate_attendance_summary_by_work_plan_cycle`

The active choice is controlled by tenant setting
`enable_shift_workmode_payroll_v2` and environment override
`SHIFT_WORKMODE_PAYROLL_V2`. This preserves rollback, but it also means the
system still has two potential attendance-summary engines. Neither consumes an
approved canonical Timesheet because that domain does not exist yet.

The current Attendance Calculation candidate is a third calculation surface:
`_attendance_calculation_day_result` persisted through
`_attendance_calculation_dry_run`. Its result is not yet the official source for
Payroll or all reports.

### Absence, late, and schedule interpretation

- late and early checkout are calculated in the Stage 5 candidate;
- late reporting also derives values through the legacy attendance-report path;
- absence reporting separately evaluates Employee/date expectations;
- portal/calendar views still interpret `employee_schedules`.

These are acceptable as audited transitional paths, but they must not remain
multiple official engines after DS-1 through DS-6.

## Snapshot Authority

Historical schedule resolution currently follows this precedence:

1. immutable Attendance Event context snapshot;
2. legacy Attendance Work Plan snapshot;
3. legacy persisted scheduled columns;
4. live Employee Roster resolver only for a legacy record that has no snapshot.

The fourth path must remain explicitly labelled as legacy provenance. Missing live
Roster must remain unresolved; no Assignment, Site, Client, Tenant, default Shift,
or hardcoded-hours fallback is allowed.

Approved Payroll mutation protection exists, and Payroll persists calculation
metadata. The Attendance dry-run result, however, is updated by its calculation key
and has no `final`, `locked`, controlled reopening, or append-only recalculation
version contract. It therefore cannot yet be the historical authority required by
the roadmap.

## Behavioral Audit

### Attendance Calculation

The candidate engine already supports:

- first check-in and last checkout;
- gross, break, and net minutes;
- grace/late minutes and early-checkout minutes;
- missing punch, missing checkout, absent, present, late, early-checkout, and
  off-day statuses;
- overnight adjustment;
- correction overlay;
- snapshot-first evaluation and legacy provenance;
- deterministic calculation key/idempotent persistence.

Unresolved items:

- no official `attendance_calculations` model;
- recalculation overwrites the same dry-run key instead of appending a version;
- no final/lock/reopen workflow;
- Leave and Holiday are absent from calculation precedence;
- batch readiness can be reported while individual unresolved-day blockers remain;
- no downstream job, period lock, or production-volume evidence.

### Break

The engine can subtract a flat snapshot break duration. It cannot yet distinguish:

- paid versus unpaid;
- fixed versus event-based;
- minimum required break;
- maximum deduction;
- multiple breaks;
- breaks crossing midnight.

The authoritative owner of evaluation rules should be Attendance Policy, while Shift
continues to own only the basic time pattern.

### Leave, Holiday, Rest Day

- Approved Leave exists and is checked by absence reporting.
- The absence report can label a row `ON_LEAVE`, but Leave is not part of the daily
  Attendance Calculation result.
- Off-day/Roster rest-day behavior exists.
- No authoritative Holiday or Work Calendar table/domain was found.
- Generic `calendar_events` must not be promoted implicitly into an HR holiday
  authority.
- The required precedence `Employee active → Roster → Holiday → Approved Leave →
  Rest/Off Day → attendance expectation` is not yet implemented end to end.

### Timesheet

No canonical Timesheet table, service, API, page, version, approval status, lock,
reopening flow, or export was found. Existing Attendance summaries are not a
substitute for an approved Timesheet.

### Overtime

Payroll profile/runs contain overtime rate, hours, multiplier, and JSON snapshots,
and advanced Payroll can calculate an amount from supplied values. No authoritative
request, eligibility calculation, candidate, supervisor approval, audit trail, or
period-lock workflow was found. A late checkout must not be interpreted as payable
overtime.

## Legacy Dependencies and Debt

| Debt | Evidence / impact | Retirement prerequisite |
|---|---|---|
| Legacy `attendance` read/write path | Reports and existing Payroll still consume it. | Canonical calculation and consumer parity. |
| Canonical Attendance dual-write flag | `ATTENDANCE_CANONICAL_WRITER_ENABLED` bridges old and new facts. | Zero-use evidence and controlled DS-9 retirement. |
| Two Payroll summary engines | V2 flag selects different calculations. | DS-3/DS-5 official Timesheet source and parity. |
| `assignment_fallback_days` terminology | Schema, UI/review logic, tests, and docs still expose it although Shift fallback was removed. | Reclassify/preserve history in DS-5; do not revive Assignment Shift. |
| `employee_schedules` consumers | Employee Portal/calendar read a parallel supporting schedule source. | Roster-based consumer cutover in DS-6. |
| Legacy live resolver for snapshotless records | Historical compatibility only. | Backfill/provenance evidence; never silently guess. |
| Stale documentation | `docs/TODO-shift-workmode-payroll.md` still says Assignment fallback remains. | Correct during the owning DS-5 documentation update. |
| Test fixture assumptions | Some integration routes assume superadmin access that current permission enforcement rejects. | Decide expected permission contract before changing code or tests. |
| CSV first-line assumption | Forensic test expects field headers on line 1, while export emits company metadata first. | Establish export contract in DS-6. |

## Schema and Index Audit

Local row counts at audit time:

| Table | Rows |
|---|---:|
| `shifts` | 1 |
| `attendance_policies` | 2 |
| `employee_rosters` | 0 |
| `employee_schedules` | 0 |
| `attendance` | 0 |
| `attendance_events` | 0 |
| `attendance_calculation_dry_runs` | 0 |
| `leave_requests` | 0 |
| `payroll` | 0 |

Missing first-class target tables:

- `attendance_calculations`;
- `timesheets`;
- `overtime_requests`;
- `holidays`;
- `work_calendars`.

Schema findings:

- `PRAGMA foreign_key_check` returns zero violations.
- Roster Employee/date lookup uses
  `uq_employee_rosters_tenant_employee_date`.
- Attendance Events, legacy Attendance, Payroll, Leave, and dry-run calculation have
  useful primary range/filter indexes.
- `attendance_policies` has no dedicated secondary index.
- Leave precedence currently relies primarily on a status index; Employee/email plus
  date-range evaluation is not optimally indexed.
- Attendance Event ordered reads may require a temporary B-tree.

No index should be added solely from this zero-volume local database. DS-1/DS-2 must
define the final query shapes first, followed by representative `EXPLAIN QUERY PLAN`
and load measurements.

## Data-Quality Findings

| Check | Result | Classification |
|---|---|---|
| Shift/Assignment quality | 0 blocker, 1 warning | Assignment `id=6` has `branch_id=20` and `site_id=16`; this is organization context, not a Shift fallback. |
| Attendance context quality | 0 blocker, 1 warning | Same branch/site compatibility mismatch. |
| Work Plan quality | 0 blocker, 0 warning | Ready, but one aggregate-row metric reports `count=1` while its payload says `schedule_count=0`. |
| Attendance Event quality | 0 blocker, 0 warning | Ready, but the missing-punch aggregate has the same `count=1` versus payload-zero reporting defect. |
| Correction quality | 0 blocker, 0 warning | No local correction blockers. |
| Foreign keys | 0 violations | Pass. |
| Production-volume representativeness | Not available | Local downstream tables are empty, so parity and throughput cannot be inferred. |

The aggregate-row count defects are reporting-quality debt: a query returning one
summary row is being counted as one finding even when the aggregate value is zero.
They do not create a Shift authority problem, but should be corrected with the
owning data-quality phase.

## Feature Flags and Tenant State

| Switch | Current role | Finding |
|---|---|---|
| `ATTENDANCE_CANONICAL_WRITER_ENABLED` | Bridges legacy Attendance write to canonical event write | Keep during transition; verify deployment value explicitly. |
| Tenant `enable_shift_workmode_payroll_v2` | Selects Payroll Work Plan summary | Disabled for all local tenants inspected. |
| `SHIFT_WORKMODE_PAYROLL_V2` | Global environment override/cutover rollback | Unset locally. |

Local Payroll V2 readiness:

- tenant 16: disabled and blocked;
- tenant 15: disabled and ready;
- tenant 1: disabled and blocked.

Feature flags are compatibility controls, not evidence that both paths may remain
official indefinitely.

## Background Jobs and Operations

The generic `platform_background_jobs` queue supports enqueueing, due-job execution,
attempt tracking, and retry. Registered work is operational/security monitoring;
no Attendance Calculation, Timesheet, Overtime, or Payroll downstream batch job was
found.

Additional findings:

- schedule reminders are manually triggered and still note a future cron;
- report schedules are persisted, but an authoritative report-generation worker was
  not found;
- Employee movement effective-date processing has its own retry behavior;
- `employee_schedules` can be synchronized to Roster as a compatibility adapter,
  but it must not become a second schedule authority.

Job design belongs after canonical result/lock contracts exist. Creating automation
in DS-0 would automate an unsettled authority.

## Test Fixture and Documentation Audit

Test fixtures already cover snapshot immutability, overnight handling, correction
overlay, writer idempotency, cross-tenant Roster access, and the Stage 2–9
compatibility chain. The remaining fixture debt is:

- several Attendance–Payroll integration tests construct an `hr_superadmin`
  session whose expected report access no longer matches current authorization;
- fixtures exercise small synthetic periods, not representative monthly volume;
- no Timesheet, Holiday authority, Overtime approval, or period-lock fixture can
  exist until those contracts are defined;
- compatibility fixtures still assert historical `assignment_fallback_days`
  fields and must not be interpreted as permission to restore Assignment Shift.

Documentation reviewed:

- `SHIFT_MANAGEMENT_CURRENT_STATE_AUDIT.md`;
- `docs/integration/ATTENDANCE_TIME_SCHEDULING_CURRENT_STATE_AUDIT.md`;
- `docs/integration/ATTENDANCE_TIME_SCHEDULING_INTEGRATION_ROADMAP.md`;
- Stage 5 through Stage 9 Attendance reports under `docs/integration/`;
- `docs/TODO-shift-workmode-payroll.md`;
- `docs/workforce-saas-core/79-shift-workmode-payroll-roadmap.md`.

The Stage reports remain useful historical implementation evidence. The older
Payroll roadmap/TODO still contains pre-R1H Assignment fallback language and must be
marked historical or corrected in DS-5. This DS-0 audit is the controlling
post-R1H downstream readiness record; it does not rewrite historical completion
reports.

## Performance Readiness

Positive evidence:

- the key tenant/Employee/date Roster lookup uses its unique index;
- core fact/result tables have practical date and identity indexes;
- stage regression tests complete within normal local test duration.

Missing evidence:

- the local database has no representative Attendance Event, Roster, Timesheet, or
  Payroll-period volume;
- no monthly calculation batch benchmark;
- no export-volume, concurrent punch, SQLite lock, retry/crash-recovery, or
  multi-tenant load rehearsal;
- no Timesheet workload exists to test.

Conclusion: query structure is sufficient for development continuation, but
production performance is **not verified**.

## Permission and Tenant-Isolation Audit

Existing tests cover important cross-tenant Shift/Roster denials, attendance context
mismatch, and report/Payroll scope denials. Resolver and Roster paths require tenant
context. No DS-0 evidence indicates a reintroduced cross-tenant Shift fallback.

The audit does not claim a complete enterprise permission matrix. Baseline tests
expose two report endpoints returning `403` where their older integration fixtures
expect `200` for `hr_superadmin`. This must be resolved as an explicit authorization
contract decision, not by weakening access checks to make tests green.

Required later gates:

- role × endpoint × tenant/client/site permission matrix;
- Employee self-only and Supervisor team-only tests;
- cross-tenant Timesheet and Overtime denial once those domains exist;
- export/bulk scope and audit-evidence tests.

## Baseline Tests

| Command / suite | Result | Notes |
|---|---:|---|
| Attendance Context Stage 2 through Parity Stage 9 plus R1E compatibility | **36 passed** | `62.37s`; canonical context, events, dry-run, correction, writer, downstream contract, parity, and snapshot compatibility. |
| `tests/test_attendance_payroll_integration.py` | **19 passed, 3 failed** | `61.52s`; failures are recorded baseline debt below. |
| Combined SHIFT-R1H verification inherited at roadmap start | **108 passed** | Upstream Shift Core gate; not replaced by this downstream test run. |

Baseline failures:

1. `test_attendance_report_accepts_site_id_and_exposes_site_id`: expected `200`,
   received `403`.
2. `test_attendance_forensic_export_and_face_match_reference_hash`: expected
   `Face Match Status` in line one, but CSV starts with `Company,-`.
3. `test_advanced_reporting_endpoints_return_analytics`: expected `200`, received
   `403`.

DS-0 intentionally does not alter permissions or export format to mask these
findings.

## Risk Register

| ID | Risk | Severity | Evidence | Mitigation phase |
|---|---|---|---|---|
| R-01 | Multiple attendance calculation paths can disagree. | Critical | Dry-run candidate, legacy Payroll summary, and Work Plan Payroll summary coexist. | DS-1, then DS-5 |
| R-02 | Historical calculation can be overwritten rather than versioned/locked. | Critical | Dry-run upserts by calculation key. | DS-1 |
| R-03 | Leave/Holiday/off-day precedence can produce an incorrect absence/payability result. | High | Leave is not in calculation; Holiday authority is absent. | DS-2 |
| R-04 | Payroll can consume summaries without approved Timesheet authority. | Critical | Timesheet domain is absent. | DS-3 and DS-5 |
| R-05 | Manual overtime input could be mistaken for approved overtime. | High | No request/calculation/approval chain. | DS-4 |
| R-06 | Reports/portals can disagree on schedule source. | High | Reports use legacy Attendance reconstruction; portal/calendar use `employee_schedules`. | DS-6 |
| R-07 | Compatibility flags conceal indefinite dual operation. | High | Canonical writer and Payroll V2 flags remain. | DS-5 and DS-9 |
| R-08 | Authorization expectations are inconsistent. | High | Two baseline report tests return unexpected `403`. | DS-6/DS-8 |
| R-09 | Export consumers can depend on inconsistent headers/layouts. | Medium | Forensic CSV baseline failure. | DS-6 |
| R-10 | Empty local data masks parity/performance defects. | High | Core downstream local tables have zero rows. | DS-8 |
| R-11 | DQ aggregate counts can misstate zero findings as one. | Medium | Work Plan and missing-punch summary rows. | DS-1/owning DQ update |
| R-12 | Stale Assignment fallback terminology may lead to architectural regression. | Medium | Schema/UI/docs/tests retain `assignment_fallback_days`. | DS-5 and DS-9 |

## Recommended Phase Order

The audited order remains:

1. DS-1 — Canonical Attendance Calculation
2. DS-2 — Break, Leave, Holiday, and Rest-Day Rules
3. DS-3 — Canonical Timesheet
4. DS-4 — Overtime Engine
5. DS-5 — Payroll Source Consolidation
6. DS-6 — Report, Export, and Portal Consistency
7. DS-7 — Operational Workflow and Bulk Automation
8. DS-8 — Production Readiness and Hardening
9. DS-9 — Legacy Retirement and Documentation

### DS-0 Recommended Next Phase

**Proceed only with DS-1 — Canonical Attendance Calculation.**

Reason: Timesheet, Overtime, Payroll consolidation, and report cutover all require a
single immutable daily Attendance result. DS-1 should promote the proven Stage 5
logic into an official append-versioned result with final/lock/reopen behavior,
fail-closed day readiness, correction provenance, and explicit calculation source.
DS-2 through DS-9 must remain unstarted until the relevant predecessor is verified.

## DS-0 Checklist

- [x] Audit Attendance Calculation.
- [x] Audit Timesheet.
- [x] Audit overtime.
- [x] Audit Payroll source.
- [x] Audit Reports dan Export.
- [x] Audit Portal.
- [x] Audit Leave/Holiday.
- [x] Audit background job.
- [x] Audit legacy feature flags.
- [x] Audit schema dan indexes.
- [x] Audit performance.
- [x] Audit permission dan tenant isolation.
- [x] Jalankan baseline tests.
- [x] Catat seluruh legacy debt.
- [x] Rekomendasikan tepat satu fase berikutnya: DS-1.

# Downstream Progress Tracker

## Overall Status

- Shift Core: Completed and Verified
- Attendance Snapshot: Completed and Verified
- Current phase: DS-2 completed; awaiting authorization for DS-3
- Last completed phase: DS-2 — Break, Leave, Holiday, and Rest-Day Rules
- Overall progress: 30% (3 of 10 phases completed)
- Last updated: 2026-07-20
- Updated by: Codex

## Phase Summary

| Phase | Scope | Status | Progress | Test Result | Notes |
|---|---|---|---:|---|---|
| DS-0 | Post-R1H Audit | [x] Completed and Verified | 100% | 55 passed, 3 known baseline failures; upstream gate 108 passed | No implementation or DB change. |
| DS-1 | Canonical Attendance Calculation | [x] Completed and Verified | 100% | 40 passed | Official append-versioned `attendance_calculations` result with draft/final/locked lifecycle and controlled reopen. |
| DS-2 | Break, Leave, Holiday, Rest Day | [x] Completed and Verified | 100% | 45 passed | Attendance Policy break rules, explicit Holiday authority, approved Leave, inactive employee, and rest/off-day precedence are part of canonical calculation. |
| DS-3 | Canonical Timesheet | [ ] Not Started | 0% | Not Run | Depends on DS-1 and DS-2. |
| DS-4 | Overtime Engine | [ ] Not Started | 0% | Not Run | Depends on approved Timesheet contract. |
| DS-5 | Payroll Source Consolidation | [ ] Not Started | 0% | Not Run | Must not run concurrently with DS-4. |
| DS-6 | Reports, Export, Portal | [ ] Not Started | 0% | Not Run | Includes current report/export baseline debt. |
| DS-7 | Operational Automation | [ ] Not Started | 0% | Not Run | Only after authority and lock contracts. |
| DS-8 | Production Hardening | [ ] Not Started | 0% | Not Run | Requires representative load data. |
| DS-9 | Legacy Retirement | [ ] Not Started | 0% | Not Run | Final phase only. |

## Phase DS-0 Completion Record

### Status

- Status: Completed and Verified
- Started: 2026-07-19
- Completed: 2026-07-19
- Progress: 100%
- Branch: `main`
- Commit at audit start: `88daadb`
- Executor: Codex

### Completed Checklist

- [x] Inventoried canonical, supporting, compatibility, and missing sources.
- [x] Mapped downstream consumers and duplicate calculation paths.
- [x] Verified snapshot authority and fail-closed requirement.
- [x] Audited schema, indexes, local data quality, performance evidence, permissions,
  tenant isolation, flags, jobs, fixtures, tests, and documentation.
- [x] Recorded risks and legacy debt.
- [x] Recommended exactly DS-1 as the next phase.

### Architecture Decision

DS-0 preserves the Post-R1H architecture:

```text
Shift Master
    → Employee Roster per business date
    → Attendance immutable snapshot
```

No Assignment/Site/default/hardcoded Shift fallback is permitted. The next
architectural authority to establish is a canonical, immutable, versioned daily
Attendance Calculation.

### Files Changed

- `POST_R1H_DOWNSTREAM_READINESS_AUDIT.md`

### Database Changes

None.

### Data Migration

None.

### Tests Executed

See **Baseline Tests** above.

### Workflow Verified

The code and tests verify the Roster → event/snapshot → calculation-candidate
contract. Timesheet → Overtime → official Payroll remains intentionally unverified
because those canonical downstream domains are incomplete or absent.

### Compatibility Preserved

All existing controllers, services, models, database data, feature flags, routes,
and legacy read/write paths were left unchanged.

### Regression Findings

- two report authorization expectation mismatches;
- one forensic CSV layout expectation mismatch;
- misleading aggregate-row counts in two DQ summaries.

### Deferred Items

All DS-1 through DS-9 implementation.

### Risks Remaining

See **Risk Register**. The immediate critical risks are duplicate calculation
authority, overwrite-style recalculation, and the absence of an approved canonical
Timesheet source for Payroll.

## Phase DS-1 Completion Record

### Completed Items

- [x] Added official `attendance_calculations` schema bootstrap.
- [x] Promoted Stage 5 daily calculation output into DS-1 canonical result records.
- [x] Preserved dry-run compatibility in `attendance_calculation_dry_runs`.
- [x] Added append-versioned recalculation with one active version per calculation key.
- [x] Added draft/final/locked lifecycle status without replacing the attendance day status.
- [x] Added locked-result protection and explicit reopen reason handling.
- [x] Added fail-closed DS-1 readiness when day-level schedule/shift blockers exist.
- [x] Added CLI entry point: `attendance-calculation-canonical-run`.

### Architecture Decision

DS-1 establishes `attendance_calculations` as the canonical daily Attendance
Calculation result table. Recalculation no longer overwrites the official result:
each run appends a new `result_version`, deactivates the prior active version, and
keeps the full result JSON plus event, snapshot, blocker, and warning evidence.

The dry-run table remains as a compatibility and diagnostic path only. Report,
export, portal, Payroll, Timesheet, Overtime, Holiday, Leave, and period-lock
cutovers remain explicitly out of scope until their later downstream phases.

### Files Changed

- `app.py`
- `tests/test_attendance_calculation_stage5.py`
- `POST_R1H_DOWNSTREAM_READINESS_AUDIT.md`

### Database Changes

Runtime schema bootstrap now creates `attendance_calculations` when needed. The
new table stores append-versioned daily calculation results with lifecycle fields:
`result_version`, `lifecycle_status`, `is_active`, `finalized_at`, `locked_at`,
`reopened_from_id`, and `reopen_reason`.

### Verification

| Command / suite | Result | Notes |
|---|---:|---|
| `python -m py_compile app.py` | Passed | Syntax verification. |
| `tests/test_attendance_calculation_stage5.py` | 7 passed | DS-1 append, lock/reopen, fail-closed readiness, and CLI coverage. |
| Stage 2 through Stage 9 plus R1E compatibility | 40 passed | `59.00s`; downstream compatibility retained after DS-1. |

### Deferred Items

At DS-1 completion, DS-2 through DS-9 remained unstarted. DS-1 did not introduce
Holiday authority, Leave precedence, canonical Timesheet, Overtime approval,
Payroll source consolidation, report/export/portal cutover, background workers,
production-volume benchmarking, or legacy retirement.

## Phase DS-2 Completion Record

### Completed Items

- [x] Added Attendance Policy break rule fields for fixed and event-based breaks.
- [x] Added explicit `holidays` authority table instead of promoting generic calendar events.
- [x] Added approved Leave evaluation to the daily Attendance Calculation engine.
- [x] Added Employee active-state evaluation to the daily rule precedence.
- [x] Added DS-2 precedence inside canonical daily calculation:
  `Employee active -> Roster -> Holiday -> Approved Leave -> Rest/Off Day -> attendance expectation`.
- [x] Preserved rest/off-day behavior from Employee Roster and Shift context.
- [x] Added DS-2 calculation metadata: `rules_version`, `day_type`, `precedence_source`,
  `employee_active_context`, `holiday_context`, and `leave_context`.
- [x] Preserved DS-1 canonical persistence so DS-2 outputs append into `attendance_calculations`.

### Architecture Decision

DS-2 keeps Attendance Policy as the owner of break evaluation rules and keeps Shift
as the owner of the basic time pattern only. Holiday rules use the new explicit
`holidays` authority table; generic `calendar_events` remains a schedule/calendar
feature and is not treated as an HR holiday source.

Leave is read only from approved `leave_requests`. Holiday has precedence over
approved Leave for the same employee/date, and both precede rest/off-day and
ordinary attendance expectation. Inactive Employee state has the highest
precedence and prevents a day from being treated as ordinary attendance.

### Files Changed

- `app.py`
- `tests/test_attendance_calculation_stage5.py`
- `POST_R1H_DOWNSTREAM_READINESS_AUDIT.md`

### Database Changes

Runtime schema bootstrap now adds these Attendance Policy fields when needed:
`break_type`, `break_minutes`, `break_paid`, `break_start`, `break_end`,
`break_min_minutes`, and `break_max_minutes`.

Runtime schema bootstrap also creates `holidays` with tenant/client/site/date
scope and indexes for date-based calculation lookup.

### Verification

| Command / suite | Result | Notes |
|---|---:|---|
| `python -m py_compile app.py tests\test_attendance_calculation_stage5.py` | Passed | Syntax verification. |
| `tests/test_attendance_calculation_stage5.py` | 12 passed | DS-1 plus DS-2 break, holiday, leave, rest-day, and inactive-employee coverage. |
| `tests/test_work_plan_stage3.py` | 4 passed | Work Plan contract compatibility retained. |
| Stage 2 through Stage 9 plus R1E compatibility | 45 passed | `69.82s`; downstream compatibility retained after DS-2. |

### Deferred Items

DS-3 through DS-9 remain unstarted. This phase does not introduce canonical
Timesheet approval, Overtime approval, Payroll source consolidation, report/export
or portal cutover, background workers, production-volume benchmarking, period
locks, or legacy retirement.

### Recommended Next Phase

Proceed with **DS-3 — Canonical Timesheet**. DS-1 and DS-2 now provide the daily
calculation authority and day-rule precedence needed for Timesheet generation and
approval. Do not start Payroll consolidation or report cutover before DS-3 is
verified, because Payroll and reports still need an approved Timesheet boundary
rather than consuming raw daily calculations directly.
