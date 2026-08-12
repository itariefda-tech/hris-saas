---
title: "Canonical Attendance-to-Payroll Contract"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Canonical Attendance-to-Payroll Contract

Contract version: `ds9.legacy_retirement.v1`  
Effective: 2026-07-21

## Authority chain

1. `attendance_events` is the immutable punch fact boundary.
2. `attendance_calculations` is the versioned daily calculation authority.
3. `timesheets` and `timesheet_entries` are the approved, locked period authority.
4. `overtime_requests` plus the active approved `overtime_calculations` row are the
   only payable Overtime authority.
5. `payroll` is official only when `official_calculation_source` equals
   `approved_timesheet_and_overtime` and `payroll_authority_json` revalidates.
6. Reports and portals expose the canonical source without treating raw Attendance
   as Payroll authority.

## Approval boundaries

Automation may finalize Attendance, generate a Timesheet draft, close a settled
Overtime period, and generate a Payroll draft. It may not approve Timesheets,
Overtime requests, or Payroll.

## Retired behavior

- Payroll generation from `attendance_summary_by_cycle` or `work_plan`;
- Payroll V2 tenant/env cutover and default-policy controls;
- Work Plan Review approval as an official Payroll gate;
- manual Payroll Overtime hours, multiplier, or amount;
- disabling the canonical Attendance event writer;
- Assignment fallback as a current schedule or Payroll authority.

Historical rows using retired source labels remain readable and are returned with
`is_historical_legacy: true` and `read_only: true`. They cannot be regenerated,
adjusted, or approved.

## Operations

- Run `flask canonical-workflow-run` for bounded orchestration.
- Run `flask canonical-workflow-data-quality-report` for durable workflow checks.
- Run `flask production-hardening-report --run-backup` before a major go-live.
- Treat any DS-8 blocker as a stop condition. Volume warnings require a sanitized
  production-like rehearsal but do not change authority semantics.
