---
title: Approval Routing Phase 7 Overtime Request
document_type: evidence
status: ACTIVE
module: timesheet-overtime
concern: approval-routing-delegation
phase: 7
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/overtime_request.py
  - tests/test_approval_routing_phase7_overtime.py
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
---

# Phase 7 — Overtime Request Adapter

## Delivered local slice

- `overtime_request` now has a default-off, policy-eligible adapter for canonical
  submitted `overtime_requests`; no active policy/assignment creates no Routing task.
- `supervisor_primary` is valid only below `risk_rules.high_risk_min_minutes`.
  `supervisor_then_admin` requires the same bounded threshold and preserves distinct
  Supervisor then Admin decisions.
- The additive `approval_revision` protects stale terminal commands. Terminal Routing
  decisions invoke the existing Overtime owner transition in the same SQLite
  transaction; only that owner evaluates evidence, approves/locks calculations, and
  writes Overtime history.
- The legacy Overtime approve/reject endpoint returns `approval_routing_required`
  while an active Routing instance exists. Legacy approval remains canonical when no
  active Routing task exists; no compatibility path, Timesheet lock, Overtime period
  lock, or Payroll authority is removed.

## Verification

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_overtime.py` | 2 passed, 0 failed, 0 skipped, 6.78s |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_overtime.py tests/test_overtime_engine_ds4.py tests/test_canonical_timesheet_ds3.py tests/test_attendance_payroll_integration.py` | 37 passed, 0 failed, 0 skipped, 113.47s |
| `./.venv/bin/python -m py_compile app.py services/approval_routing/overtime_request.py tests/test_approval_routing_phase7_overtime.py` | passed |
| `git diff --check` | passed |

The owner/downstream suite verifies normal opt-in routing, high-risk two-step
completion, atomic owner approval, Timesheet locking, Overtime calculation authority,
and the ADR-005 Attendance-to-Payroll chain.

## Compatibility and rollout boundary

- `POST /api/overtime/requests/<id>/approve|reject` is a compatibility path only
  while no active Routing task exists; it is a Phase 7 removal candidate, not removed.
- The existing Supervisor workspace is currently Duty-Coverage-specific and has no
  generic Overtime task projection/decision endpoint. Therefore `supervisor_primary`
  and `supervisor_then_admin` remain local adapter proof only, not tenant rollout
  candidates, until the canonical workspace/API supports this approval type.
- Payroll-impacting final approval remains withheld pending its separate threat/risk
  review. Movement/Rehire local adapter proof is completed separately; neither slice
  authorizes tenant rollout until generic workspace/API support is available.
