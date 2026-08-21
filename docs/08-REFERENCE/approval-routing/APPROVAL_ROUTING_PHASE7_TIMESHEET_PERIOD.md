---
title: Approval Routing Phase 7 Timesheet Period
document_type: evidence
status: ACTIVE
module: timesheet-overtime
concern: approval-routing-delegation
phase: 7
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/timesheet_period.py
  - tests/test_approval_routing_phase7_timesheet.py
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
---

# Phase 7 — Timesheet Period Adapter

## Delivered local slice

- `timesheet_period` is a policy-eligible high-risk adapter limited initially to
  `admin_direct`; it remains default-off until an effective policy and assignment
  resolve for the submitted Timesheet.
- A submitted Timesheet receives an additive `approval_revision` and can create a
  Routing task. If that task is active, the legacy approve/reject endpoint returns
  `approval_routing_required`; it cannot bypass the Routing decision.
- The terminal Routing callback invokes the existing Timesheet owner transition on
  the same SQLite transaction. That transition exclusively validates source freshness,
  writes Timesheet history/status, and locks canonical Attendance calculations.
- Reopen, source validation, Timesheet lock, Overtime period lock, and Payroll
  authority remain owned by their existing services. No tenant policy, feature flag,
  assignment, or rollout state was enabled by this work.

## Verification

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_timesheet.py tests/test_canonical_timesheet_ds3.py` | 7 passed, 0 failed, 0 skipped, 16.09s |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_timesheet.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_attendance_payroll_integration.py` | 36 passed, 0 failed, 0 skipped, 112.14s |
| `./.venv/bin/python -m py_compile app.py services/approval_routing/timesheet_period.py` | passed |
| `git diff --check` | passed |

The focused proof covers opt-in policy absence, site-scoped `admin_direct` task
creation, active-routing exclusivity, atomic approval through the owner transition,
and canonical Attendance calculation locking. The downstream suite preserves the
Timesheet, Overtime, and Payroll authority chain required by ADR-005.

## Boundary and next gate

- Existing legacy approval remains available only when the feature/policy is off or
  no Routing task is active. It is not removed.
- Supervisor/multi-step Timesheet routes, target rollout, and Payroll-impacting
  final controls remain out of scope. Continue Phase 7 with Overtime policy-risk
  classification and adapter design before implementation.
