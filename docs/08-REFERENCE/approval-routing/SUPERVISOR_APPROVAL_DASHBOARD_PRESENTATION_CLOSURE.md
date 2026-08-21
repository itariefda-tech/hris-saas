---
title: Supervisor Approval Dashboard Presentation Closure
document_type: evidence
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
phase: presentation-closure
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - app.py
  - templates/dashboard/admin_approval_routing.html
  - static/js/admin_approval_routing.js
  - tests/test_supervisor_approval_dashboard_phase2.py
  - tests/test_duty_coverage_layered_dc_l4.py
---

# Supervisor Approval Dashboard — Presentation Closure

## Audit findings closed

### 1. Legacy Leave cannot bypass active Routing

`_leave_has_active_routing_with_conn` resolves Leave tenant from canonical
`employees.tenant_id`, then checks active/blocked `leave_absence` instances by the
immutable Leave `approval_reference`. Both legacy decision endpoints return
`409 approval_routing_required` while a task is active. Legacy approval/reject
remains available only if no active Routing instance exists.

### 2. Admin activation is type-aware for first dashboard types

The Admin Routing control plane now allows exactly `leave_absence` and
`duty_coverage_planned`. Policy/assignment forms include a type selector. Draft
overview, preview, and activation retain exact type/scope/route visibility. Leave is
constrained to its implemented routes (`supervisor_primary` and
`coordinator_then_supervisor`); the coordinator route requires Duty Coverage. Legacy
payloads that omit type default to `duty_coverage_planned` for compatibility.

### 3. Delegation contract is explicitly reserved

Parent route catalogue marks `/delegate` as reserved rather than implemented. No
Supervisor delegation button/endpoint exists until the complete server contract for
delegatee, period, scope, reason, expiry, reassignment, and immutable event exists.

### 4. Supervisor login no longer ends at a feature-gate 404

Login continues to redirect the fixed `supervisor` role to `/dashboard/supervisor`.
When Approval Routing or required workspace/domain permission is not ready, that URL
now renders a non-sensitive `Workspace Persetujuan Belum Aktif` landing page with
the next Admin activation steps. The actual approval page and API remain fail-closed
(`404`/`403` as applicable), so the fallback does not expose task data or weaken the
feature gate.

## Focused presentation smoke

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_supervisor_approval_dashboard_phase2.py tests/test_duty_coverage_layered_dc_l4.py` | 5 passed, 0 failed, 0 skipped, 18.08s |
| `./.venv/bin/python -m py_compile app.py tests/test_supervisor_approval_dashboard_phase2.py tests/test_duty_coverage_layered_dc_l4.py` | passed |
| `node --check static/js/admin_approval_routing.js` | passed |
| `git diff --check` | passed |

The focused smoke proves direct Leave reaches Supervisor only through routing, a
legacy approver with valid legacy site scope receives routing-required denial while
the Leave remains pending, and Admin can create/preview/activate a direct Leave
policy with its assigned Supervisor.

The Supervisor workspace smoke additionally proves default-off login returns the
activation landing instead of 404 while `/dashboard/supervisor/approvals` and
`/api/supervisor/approvals` stay unavailable.

## Presentation boundary

Safe claim: local/mobile Supervisor dashboard and activation flow for initial Leave
and Duty Coverage types are structurally connected, default-off, and ready for
controlled UAT preparation. Do not claim target tenant rollout, full security audit,
delegation self-service, or Payroll final approval. Those remain pending/HOLD.
