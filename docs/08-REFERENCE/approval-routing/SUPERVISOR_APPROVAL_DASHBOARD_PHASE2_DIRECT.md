---
title: Supervisor Approval Dashboard Phase 2 Direct Path
document_type: evidence
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
phase: 2
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/absence_coverage.py
  - services/approval_routing/supervisor_inbox.py
  - templates/dashboard/supervisor_workspace.html
  - static/js/supervisor_workspace.js
  - tests/test_supervisor_approval_dashboard_phase2.py
---

# Supervisor Approval Dashboard — Phase 2 Direct Path

## Delivered local slice

`leave_absence` now supports a direct Supervisor route when the server resolves an
active `supervisor_primary` policy. `DirectLeaveSupervisorApprovalAdapter` creates
the normal Approval Routing instance from a pending Leave request, with the canonical
Leave reference, revision, material checksum, requester, Client, and Site snapshot.

The submit dispatcher resolves the policy from the Leave owner snapshot:

- `supervisor_primary` creates a direct Supervisor task without requiring a Kepala
  Regu, Duty Coverage entitlement, or Duty Coverage case;
- coordinator routes remain owned by `AbsenceCoverageRoutingService` and continue to
  require the existing Duty Coverage capability/responsibility contract;
- no active policy produces no task and retains `legacy_current`;
- no browser input determines route, headcount, tenant, Client, Site, or approver.

The Supervisor runtime now uses `SupervisorApprovalInbox` for the two allowlisted
types. Decision dispatch remains adapter-specific:

- `leave_absence` invokes the Leave owner decision command;
- `duty_coverage_planned` invokes the existing Duty Coverage owner command;
- the UI has no Roster Apply/action path and does not write a parallel domain state.

## UI behavior

The existing workspace now lists and filters `Izin Tidak Masuk` and `Penggantian`.
It displays `Langsung ke Supervisor` only for the server-projected direct route, and
`Setelah keputusan Kepala Regu` only when the instance has a coordinator step.
Existing Penggantian fields remain available as compatibility projection aliases.

## Focused smoke

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_supervisor_approval_dashboard_phase2.py tests/test_supervisor_approval_inbox_phase1.py` | 3 passed, 0 failed, 0 skipped, 14.63s |
| `./.venv/bin/python -m py_compile app.py services/approval_routing/absence_coverage.py services/approval_routing/supervisor_inbox.py` | passed |
| `node --check static/js/supervisor_workspace.js` | passed |
| `git diff --check` | passed |

The direct-path smoke disables Duty Coverage on the disposable fixture, creates an
effective Site-scoped Supervisor assignment/policy, starts Leave routing through the
runtime submit hook, reads the assigned Supervisor inbox, submits approval with
routing/domain revisions, confirms the Leave owner writes `approved`, and confirms
no Duty Coverage case exists.

## Deferred verification

Full cross-tenant/scope/IDOR, coordinator bundle, mobile browser/accessibility,
rejection/stale/retry, legacy endpoint exclusivity, UAT, and target rollout audits
remain pending. No policy or tenant feature was activated by this implementation.
