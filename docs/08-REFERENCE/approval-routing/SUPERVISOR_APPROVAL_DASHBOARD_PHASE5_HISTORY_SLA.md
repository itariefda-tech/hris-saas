---
title: Supervisor Approval Dashboard Phase 5 History and SLA
document_type: evidence
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
phase: 5
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/supervisor_inbox.py
  - templates/dashboard/supervisor_workspace.html
  - static/js/supervisor_workspace.js
  - tests/test_supervisor_approval_dashboard_phase5.py
---

# Supervisor Approval Dashboard — Phase 5 History and SLA

## Delivered local slice

The Supervisor API now provides two scoped read-only projections:

```text
GET /api/supervisor/approvals/summary
GET /api/supervisor/approvals/history
```

Summary returns only the current Supervisor's assigned pending task counts:
need action, overdue SLA, blocked, delegated event marker, and taken-over event
marker. History returns only routing steps actually decided by the current Supervisor,
with task/type/label, decision time/result, scope identifiers, route status, and due
time. It does not return decision note, candidate/Employee identity, policy data,
assignment configuration, Admin audit global data, or domain-sensitive payload.

The workspace renders counters and an expandable `Riwayat Saya` panel. Takeover and
delegation remain audit/status information only. There is no Supervisor route/button
for Admin takeover, policy/assignment mutation, Roster Apply, or delegation command.

## Delegation decision

The persistence foundation has delegation tables/events, but this checkout does not
contain a complete Supervisor self-service delegation command contract that proves
delegatee identity, effective window, scope, reason, expiry, reassignment, and
immutable event behavior. Phase 5 deliberately does **not** expose a partial
delegation action. A future delegation slice must first implement and audit that
server command; it must not be inferred from UI state.

## Focused smoke

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_supervisor_approval_dashboard_phase5.py tests/test_supervisor_approval_dashboard_phase4_ui.py` | 2 passed, 0 failed, 0 skipped, 5.54s |
| `./.venv/bin/python -m py_compile app.py services/approval_routing/supervisor_inbox.py tests/test_supervisor_approval_dashboard_phase5.py` | passed |
| `node --check static/js/supervisor_workspace.js` | passed |
| `git diff --check` | passed |

The smoke proves a direct Leave decision becomes history only for the deciding
Supervisor, summary counts remain scoped, the Leave owner persists the decision, and
the projection creates no delegation row.

## Deferred verification

Full browser/reload proof, overdue/blocked/taken-over fixture coverage, delegation
expiry/reassignment tests, Admin direct-route denial, cross-tenant/scope security,
and UAT/target rollout remain pending for the verification session. No policy or
tenant activation occurs in this phase.
