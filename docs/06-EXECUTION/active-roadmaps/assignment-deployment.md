---
title: Assignment and Deployment Active Roadmap
document_type: execution
status: ACTIVE
module: assignment
concern: assignment-deployment-canonical-convergence
owner: assignment
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md
  - docs/90-ARCHIVE/completed-roadmaps/assignment/TODO-assignment-deployment-live.md
code_references:
  - services/assignment.py
  - app.py
  - tests/test_assignment_data_quality_report.py
---

# Assignment and Deployment Active Roadmap

## Scope

Converge the existing assignment service/data path into one tenant-safe, dated deployment authority without changing Employee or Organization ownership.

## Current baseline

- Phase 0 audit and safety baseline: complete.
- Active service/repository: `services/assignment.py`.
- Active persistence: `assignments` and compatibility `pending_employee_assignments`.
- Canonical boundary: [Assignment module](../../05-MODULES/assignment.md) and [ADR-003](../../04-DECISIONS/ADR-003-assignment-separate-dated-domain.md).

## Remaining work

- [ ] Freeze lifecycle statuses, effective-date overlap rules, end/transfer/archive reasons, and idempotency contract.
- [ ] Define and test convergence from `pending_employee_assignments` without data loss.
- [ ] Ensure repository/service mutations enforce tenant, employee, client, and site scope.
- [ ] Connect admin create/list/detail actions with explicit validation, errors, permission guards, and reload persistence.
- [ ] Migrate work-plan/attendance consumers to the canonical resolver while retaining only documented compatibility.
- [ ] Add service, integration, tenant-isolation, and browser E2E regression for create/update/end/transfer and reload.
- [ ] Publish completion evidence and update the canonical module status.

## Dependencies

Employee identity, Organization structure, client/site scope, Shift & Work Mode consumer contract, and permission governance.

## Acceptance and exit criteria

- One dated assignment authority with no overlapping active assignment unless explicitly allowed.
- Tenant/resource scope proven on reads and writes.
- Pending compatibility has a measured convergence path.
- UI → route → service → database → reload is automated for the critical flow.
- Downstream consumers use the canonical contract.
- Remaining deployment/manual evidence is explicitly separated.

## Blockers

No repository-local blocker recorded. Business-policy changes to overlap, approval, or transfer semantics require owner approval before implementation.
