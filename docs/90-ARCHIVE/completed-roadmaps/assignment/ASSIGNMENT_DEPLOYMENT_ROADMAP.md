---
title: "Assignment & Deployment Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/assignment.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Assignment & Deployment Roadmap

Date: 2026-07-11  
Source: Employee Core 7 Phase 14 recommendation

## Target Model

```text
Employee identity
-> Tenant
-> Client (optional by organization type)
-> Branch (optional)
-> Project (optional)
-> Site / work location
-> Default shift and work mode
-> Effective start/end period
-> Immutable placement history
```

## Phase 0 - Audit and Safety Baseline

- [x] Separate scope from Employee Core 7.
- [x] Audit existing schema, routes, identity keys, hierarchy, shift/work-mode, and consumers.
- [x] Identify compatibility fallbacks and critical risks.
- [x] Record guardrails before runtime changes.

## Phase 1 - Finalize Data Contract

- [ ] Define immutable employee linkage and transition from `employee_user_id`.
- [ ] Define tenant/client/branch/project/site ownership and snapshot rules.
- [ ] Define effective-period and overlap rules.
- [ ] Define lifecycle statuses and transfer/end/archive reasons.
- [ ] Define roster versus assignment precedence.
- [ ] Define pending-assignment convergence.
- [ ] Define permissions, masking, audit, retention, and soft-delete rules.
- [ ] Map all legacy fields and consumers.

## Phase 2 - Additive Database Foundation

- [ ] Add stable employee reference without removing `employee_user_id`.
- [ ] Add valid project/branch hierarchy references and indexes.
- [ ] Add lifecycle, reason, audit, and archive fields.
- [ ] Add overlap protection strategy.
- [ ] Backfill hierarchy from site idempotently.
- [ ] Document rollback and compatibility reads.

## Phase 3 - Service and Repository Boundary

- [ ] Create tenant-scoped assignment repository.
- [ ] Create assignment/deployment service.
- [ ] Centralize date, overlap, hierarchy, and permission validation.
- [ ] Centralize create, transfer, end, archive, and history operations.
- [ ] Keep compatibility adapters for attendance/payroll/report consumers.

## Phase 4 - Admin UI and API

- [ ] Placement history timeline.
- [ ] Create/schedule/transfer/end workflows.
- [ ] Cascading client/branch/project/site selection.
- [ ] Shift/work-mode defaults with roster precedence explanation.
- [ ] Actionable validation and readiness status.
- [ ] Remove normal hard-delete UI.

## Phase 5 - Consumer Migration

- [ ] Attendance and readiness.
- [ ] Roster and payroll.
- [ ] Leave and operational snapshots.
- [ ] Employee V2 and client scope.
- [ ] Patrol/guard tour and reports.
- [ ] Retire legacy employee placement fallbacks only after verification.

## Phase 6 - Testing and Handover

- [ ] Migration/backfill and rollback tests.
- [ ] Cross-tenant/client/site permission tests.
- [ ] Effective-date boundary and overlap tests.
- [ ] Historical snapshot regression tests.
- [ ] Attendance/payroll/roster regression tests.
- [ ] Documentation and production cutover checklist.

## Recommended Next Step

Execute Phase 1 only. Produce a field dictionary, legacy mapping, validation rules, lifecycle state machine, and consumer migration matrix before changing schema or runtime code.

