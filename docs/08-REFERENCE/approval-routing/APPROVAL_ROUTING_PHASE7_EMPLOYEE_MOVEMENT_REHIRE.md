---
title: Approval Routing Phase 7 Employee Movement and Rehire
document_type: evidence
status: ACTIVE
module: employee
concern: approval-routing-delegation
phase: 7
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - app.py
  - services/employee/core_service.py
  - services/approval_routing/employee_movement.py
  - tests/test_approval_routing_phase7_employee_movement.py
---

# Phase 7 — Employee Movement and Rehire Adapters

## Delivered local slice

- `employee_movement` and `employee_rehire` are default-off, policy-eligible
  adapters over the existing `employee_movement_requests` lifecycle table. Their
  distinct owner services retain movement versus rehire validation, audit, approval,
  scheduling, and Apply authority.
- Submitted requests now use additive `approval_revision`. An effective
  `supervisor_then_admin` policy creates a two-step routing task; only the final
  routing callback invokes the owner service approval transition. Apply remains a
  separate canonical owner action and is not performed by Routing.
- Scope is resolved only from the owner-controlled Assignment snapshot. A request has
  no client/site input exposed to the adapter or browser as authority.
- Legacy Movement/Rehire approve/reject endpoints return
  `approval_routing_required` while a matching Routing instance is active. They stay
  canonical when feature/policy is off or no Routing task exists.

## Verification

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_employee_movement.py` | 2 passed, 0 failed, 0 skipped, 3.65s |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_approval_routing_phase7_employee_movement.py tests/test_employee_movement_status_rehire_phase3.py tests/test_employee_movement_status_rehire_phase4.py tests/test_employee_movement_status_rehire_phase7.py tests/test_employee_movement_status_rehire_phase8.py tests/test_employee_movement_status_rehire_phase9.py` | 16 passed, 0 failed, 0 skipped, 64.15s |
| `./.venv/bin/python -m py_compile app.py services/employee/core_service.py services/approval_routing/employee_movement.py tests/test_approval_routing_phase7_employee_movement.py` | passed |
| `git diff --check` | passed |

## Compatibility and rollout boundary

- Legacy Movement/Rehire decision endpoints are removal candidates only; they are
  not removed in Phase 7.
- The existing Supervisor workspace remains Duty-Coverage-specific and does not yet
  project or decide Employee Movement/Rehire tasks. Therefore this is local adapter
  proof, not an enabled tenant rollout of `supervisor_then_admin`.
- Payroll final approval remains withheld pending its separate threat/risk review.
