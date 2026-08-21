---
title: Approval Routing Phase 7 Attendance Regularization
document_type: evidence
status: ACTIVE
module: attendance
concern: approval-routing-delegation
phase: 7
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/attendance_regularization.py
  - services/approval_routing/registry.py
  - tests/test_approval_routing_phase7_attendance.py
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
---

# Phase 7 — Attendance Regularization Adapter

## Delivered local slice

- `attendance_regularization` is now a policy-eligible routing type, limited to
  `admin_direct` for this first adapter slice. It remains default-off: submission
  keeps the existing Attendance lifecycle when no active policy resolves.
- `AttendanceRegularizationApprovalAdapter` reads only tenant-scoped
  `attendance_correction_requests` and creates a routing instance only for a
  canonical `PENDING` correction with an active policy and effective assignment.
- Terminal routing decisions invoke an owner-domain callback in the same SQLite
  transaction. The existing Attendance transition retains sole responsibility for
  correction status, immutable history, and canonical `attendance_events`.
- The correction request now has an additive `approval_revision` used for stale
  decision detection. No Payroll, Timesheet, Overtime, Roster, or legacy manual
  attendance table is written by the adapter.

## Verification

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_attendance.py tests/test_attendance_correction_stage6.py tests/test_approval_routing_phase2_foundation.py` | 19 passed, 0 failed, 0 skipped, 18.54s |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_attendance.py tests/test_attendance_correction_stage6.py tests/test_attendance_writer_stage7.py tests/test_attendance_payroll_integration.py` | 32 passed, 0 failed, 0 skipped, 104.01s |
| `./.venv/bin/python -m py_compile app.py services/approval_routing/attendance_regularization.py tests/test_approval_routing_phase7_attendance.py` | passed |
| `git diff --check` | passed |

The focused Phase 7 proof covers feature/policy absence producing no routing
instance, tenant/site policy and assignment resolution, `admin_direct` approval,
atomic owner transition, and one canonical correction-sourced Attendance event.

## Boundary and next gate

- No tenant policy, assignment, feature flag, or rollout state was activated by
  implementation or verification; all test data was disposable SQLite data.
- `attendance_manual_legacy` remains compatibility-only. No compatibility path is
  removed in Phase 7.
- A permissioned Admin list/decision API at
  `/api/admin/attendance-regularizations/approvals` exposes only assigned pending
  tasks and invokes the same atomic adapter callback. Feature-off is opaque.
- Supervisor routing, multi-step route selection, external pilot, and Payroll-impact
  final controls are outside this slice. The next Phase 7 adapter is Timesheet and
  must preserve its existing lock authority and ADR-005 chain.
