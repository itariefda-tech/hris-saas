---
title: ADR-005 Attendance-to-Payroll authority chain
document_type: decision
status: ACTIVE
module: attendance-payroll
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md
code_references:
  - app.py
  - payroll_engine.py
  - tests/test_attendance_payroll_playwright_e2e.py
  - tests/test_payroll_source_ds5.py
---

# ADR-005 — Attendance-to-Payroll Authority Chain

Status: Accepted  
Date: 2026-08-10  
Module: attendance-payroll

## Context

Legacy attendance rows, canonical events/calculations, timesheets, overtime, and payroll have historically overlapped.

## Decision

The official chain is `attendance_events -> attendance_calculations -> approved/locked Timesheet -> approved Overtime/locked period -> Payroll`. Payroll records identify `official_calculation_source = approved_timesheet_and_overtime`.

## Consequences

Corrections, leave, schedule context, approval, locks, and recalculation must affect their owning stage. Payroll cannot silently calculate from the legacy attendance table.

The runtime retirement contract is `ds9.legacy_retirement.v1`. The canonical
Attendance writer is mandatory, legacy Payroll calculation is preview/read-only,
and retired environment or tenant controls cannot restore legacy authority.

## Prohibited Legacy Paths

- legacy `attendance` as official Payroll source;
- Payroll generation before required approval/lock gates;
- independent duplicate attendance calculation ownership.

## Supersedes

Older attendance/payroll roadmaps and repeated canonical-contract prose.

## Code Evidence

Attendance/timesheet/overtime/payroll tables and the canonical contract/E2E tests.

