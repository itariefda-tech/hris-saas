---
title: Supervisor Approval Dashboard Phase 0–1 Contract
document_type: evidence
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
phase: 0-1
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - services/approval_routing/supervisor_inbox.py
  - services/approval_routing/absence_coverage.py
  - services/approval_routing/foundation.py
  - services/approval_routing/registry.py
  - tests/test_supervisor_approval_inbox_phase1.py
  - app.py
---

# Supervisor Approval Dashboard — Phase 0–1 Contract Evidence

## Scope completed

Phase 0 audited the existing `Penggantian` workspace and frozen contract. The
existing `/dashboard/supervisor` and `/api/supervisor/approvals` currently use the
`DutyCoveragePlannedApprovalAdapter` only. The new `SupervisorApprovalInbox` is a
read-only projection service; it does not replace the existing route, template, API,
decision command, policy, assignment, or feature gate.

Phase 1 adds the generic projection contract for the first two allowlisted types:

| Approval type | Owner | Projection label | Decision permission | Phase 1 state |
| --- | --- | --- | --- | --- |
| `leave_absence` | Leave | `Izin Tidak Masuk` | `leave.approve` | read-only inbox/detail only |
| `duty_coverage_planned` | Duty Coverage | `Penggantian` | `duty_coverage.approve` | read-only inbox/detail only |

Unknown, unregistered, non-allowlisted, unassigned, wrong-tenant, wrong-role, or
missing-domain tasks fail closed. No generic fallback or domain-table write exists.

## Server-authoritative contract

`SupervisorApprovalInbox` requires all of the following before returning data:

- active Supervisor user in the same tenant;
- `approval.workspace.view` and `approval.routine.decide`;
- decision permission for each projected domain type;
- an `ACTIVE` or `BLOCKED` instance whose current step is pending `SUPERVISOR` and
  assigned to the current actor.

The caller can filter only with bounded server inputs:

- `approval_type`: `leave_absence` or `duty_coverage_planned`;
- `routing_status`: `ACTIVE` or `BLOCKED`;
- `client_id`, `site_id`, `sla_state=ALL|OVERDUE`, `limit=1..100`, and
  `offset=0..1000`.

Tenant, scope, route, actor target, coordinator requirement, policy, and assignment
are never browser authority. Direct/no-Kepala-Regu is represented as
`route_context=direct`; a task route containing a `COORDINATOR` step is represented
as `route_context=after_coordinator`. The contract does not infer either path from
the number of Employees.

## Sanitized projection

Every common task projection contains only task/type/owner/label, routing and domain
revision/status, Client/Site identifiers, date range, SLA, route context, summary,
timeline, workflow markers, action availability, and reload-safe marker.

The first two summaries are intentionally narrow:

- Leave: `request_kind` and whether a Duty Coverage link exists;
- Duty Coverage: `mode` and whether a replacement is selected.

No reason text, employee email, raw attachment, candidate identity, consent note,
address/contact data, payroll/bank data, policy settings, Roster identifier/mutation,
or Admin audit-global projection is emitted. Timeline contains event type, time, and
step sequence/type only. Blocked/delegated/taken-over workflow markers are derived
from Routing state/events; invalidated/no-scope is a fail-closed non-actionable
result, to be rendered by later UI phases.

## Owner and rollback boundary

The service invokes no domain decision. Leave remains the only writer for Leave
status/history. Duty Coverage remains the only writer for case status and canonical
Roster Apply remains a separate owner command. The inbox does not mutate
`employee_rosters`, Attendance, Timesheet, Overtime, Payroll, or any routing table.
Existing feature-off and `legacy_current` behavior is unchanged.

## Focused smoke

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_supervisor_approval_inbox_phase1.py` | 2 passed, 0 failed, 0 skipped, 10.28s |
| `./.venv/bin/python -m py_compile services/approval_routing/supervisor_inbox.py tests/test_supervisor_approval_inbox_phase1.py` | passed |
| `git diff --check` | passed |

The focused fixture proves direct Leave and Duty Coverage task projection, per-domain
permission filtering, sanitized field allowlist, scope/type/status filter bounds,
timeline/workflow projection, assigned-task-only access, and fail-closed invalid
filter behavior.

## Deferred verification and next gate

Full security, browser/mobile, accessibility, performance, migration/backup-restore,
and downstream regression are intentionally deferred to the audit session. Phase 2
may now implement the direct no-Kepala-Regu path and generic UI integration only from
this frozen projection/authorization contract.
