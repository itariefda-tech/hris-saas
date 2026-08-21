---
title: Supervisor Approval Dashboard Phase 1.5 Readiness Preview
document_type: evidence
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
phase: 1.5
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/foundation.py
  - templates/dashboard/admin_approval_routing.html
  - static/js/admin_approval_routing.js
  - tests/test_duty_coverage_layered_dc_l4.py
---

# Supervisor Approval Dashboard — Phase 1.5 Readiness Preview

## Delivered local slice

The existing Admin Approval Routing control plane now exposes a dry-run preview for
a draft `duty_coverage_planned` policy:

```text
GET /dashboard/admin/approval-routing/api/policies/<policy_key>/preview
```

`ApprovalRoutingService.preview_policy_readiness` uses the same tenant, admin,
`approval.routing.manage`, draft-policy, route, effective-date, and deterministic
primary/backup assignment rules as policy activation. It returns only:

- policy/type/scope/route/effective-date snapshot;
- `direct` or `after_coordinator` route context;
- target step type, primary assignment key/user ID, and backup count;
- missing/ambiguous non-coordinator assignment issues;
- an explicit dry-run statement.

The Admin panel provides `Preview kesiapan` next to each draft. It tells the operator
whether a direct route is `langsung tanpa Kepala Regu` or a route needs the
Kepala-Regu layer. This classification comes from the server route snapshot, never
from Employee headcount or browser input.

## Safety boundary

Preview is read-only. It does not activate a policy, write assignment, create a task,
resolve a domain request, mutate Leave/Duty Coverage/Roster, or grant permissions.
`COORDINATOR` is represented as `REQUIRES_EFFECTIVE_RESPONSIBILITY`; actual
scope/date-effective Kepala Regu resolution remains a request-context guard owned by
the existing coordinator service. A draft can therefore be structurally ready for
activation while an actual layered request still fails closed if no effective
responsibility exists.

User lifecycle remains in existing tenant User Management: HR Superadmin creates or
activates the tenant-bound role `supervisor`; Routing Admin configures assignment and
policy. The preview does not create users or alter role/permission policy.

## Focused smoke

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_duty_coverage_layered_dc_l4.py` | 2 passed, 0 failed, 0 skipped, 17.17s |
| `./.venv/bin/python -m py_compile app.py services/approval_routing/foundation.py tests/test_duty_coverage_layered_dc_l4.py` | passed |
| `node --check static/js/admin_approval_routing.js` | passed |
| `git diff --check` | passed |

The focused test proves a draft preview returns the deterministic Admin target,
reports direct route context, keeps the policy `DRAFT`, and creates no extra routing
instance before explicit activation.

## Remaining gate

Target-active activation, named incident/recovery owner, change window, two-scenario
UAT (no-Kepala-Regu and effective Kepala Regu), broader security/browser audit, and
Product/HR/Operations sign-off remain pending. Phase 2 must use the preview contract
but does not itself authorize tenant rollout.
