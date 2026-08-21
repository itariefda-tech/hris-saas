---
title: Duty Coverage Layered Approval DC-L2 Supervisor Bridge
document_type: evidence
status: HISTORICAL
module: shift-work-mode
concern: duty-coverage-layered-approval
phase: DC-L2
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - services/approval_routing/absence_coverage.py
  - tests/test_duty_coverage_layered_dc_l2.py
---

# Duty Coverage Layered Approval DC-L2 Supervisor Bridge

`DutyCoveragePlannedApprovalAdapter` creates a `supervisor_primary` task only
from a canonical `PENDING_APPROVAL` planned case and invokes
`DutyCoveragePlannedService.decide` inside the routing decision savepoint. The
routing task completes only after the owner returns a new domain revision and
checksum. The adapter has no Roster write path; `duty_coverage.apply` remains
separate.

Local disposable verification:

| Command | Result |
|---|---|
| `.venv/bin/python -m pytest -q tests/test_duty_coverage_layered_dc_l2.py tests/test_approval_routing_phase3_absence_coverage.py tests/test_approval_routing_phase2_foundation.py` | 25 passed, 0 failed, 0 skipped, 70.51s |

The tests prove Site-scoped Supervisor assignment/policy; sanitized, assignment-bound
projection; role, permission, task, and cross-tenant denial; terminal owner-domain
approval; replay-safe routing decision; completed/consistent routing snapshot;
deduplicated Duty Coverage outbox intents; and zero Roster apply mutation. The
feature-off case returns `legacy_current` and writes no routing task.

## Boundary

This closes the DC-L2 service adapter gate only. The projection is a service contract
for the future Supervisor Workspace, not a new UI/API route. Parent Phase 5/6 retains
ownership of Supervisor shell, endpoint, mobile, and browser evidence. DC-L3 may now
continue as the next child service phase; it must not implement Employee UI/API until
the parent UI gate authorizes it.
