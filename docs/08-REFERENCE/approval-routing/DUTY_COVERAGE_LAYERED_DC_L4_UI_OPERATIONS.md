---
title: Duty Coverage Layered Approval DC-L4 UI Operations Contract
document_type: reference
status: ACTIVE
module: shift-work-mode
concern: duty-coverage-layered-approval
phase: DC-L4
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/absence_coverage.py
  - services/approval_routing/foundation.py
  - services/duty_coverage.py
  - docs/08-REFERENCE/approval-routing/APPROVAL_ROUTING_CANONICAL_REGISTRY.md
---

# Duty Coverage Layered Approval DC-L4 UI Operations Contract

## Status and sequencing

This contract freezes DC-L4 integration boundaries after DC-L0 through DC-L3 service
gates. Parent Phase 5 owns the approved Supervisor UI/UX contract; parent Phase 6
owns Supervisor shell/API implementation. The implemented DC-L4 surfaces use those
contracts and remain default-off until tenant feature/policy opt-in.

## Canonical routes and surfaces

| Persona | Intended surface | Allowed purpose | Explicitly excluded |
|---|---|---|---|
| Supervisor | parent `/dashboard/supervisor` and scoped approval task detail | Read sanitized `Penggantian` task; approve/reject only assigned pending routing step | Admin routing policy, assignment, responsibility, Roster Apply, emergency apply, payroll data |
| Kepala Regu | parent-reserved Employee `Persetujuan Regu` surface | Read own effective-scope Leave/Coverage bundle; select canonical replacement; approve/reject/escalate coordinator step | Supervisor inbox, Admin surfaces, Roster Apply, direct case mutation outside coordinator command |
| Admin | existing Admin routing/policy and Duty Coverage operations | Configure/activate policy, assignment/responsibility, audited SLA takeover, legacy operations during compatibility window | Silent direct completion of a routed task, mutation of a completed routing history |

The UI label is `Penggantian`; the approval type is always
`duty_coverage_planned`. Case decision and canonical Roster Apply remain separate.
Existing Admin planned endpoints remain compatibility paths and must call the same
owner service; they do not establish an Admin-only second routing implementation.

## Visibility and action matrix

| Field/action | Supervisor | Kepala Regu | Admin |
|---|---|---|---|
| Task/case key, Client/Site, duty date, Shift | assigned task only | own responsibility scope only | tenant scope per existing guard |
| Absent/replacement minimal display | yes, decision minimum | yes, decision minimum | existing authorized operations view |
| Candidate search/consent | read-only linked summary | only through coordinator command | existing coordinate permission only |
| Approve/reject planned coverage | assigned routing step plus domain permission | no | only route/policy-assigned step or audited takeover |
| Escalate without replacement | no | effective coordinator step only | view/audit/takeover only |
| Planned Apply / recovery | no | no | existing `duty_coverage.apply`/recovery permissions only |
| Policy, assignment, responsibility mutation | no | no | `approval.routing.manage` only |

Every task surface must independently verify feature, tenant, actor role, routing
permission, domain permission, assigned pending step, canonical scope, expected
routing/domain revision, and material checksum. Wrong tenant/scope/task returns the
opaque not-found contract; no UI visibility is an authorization control.

## Emergency, takeover, and lifecycle boundary

- Emergency remains `Emergency Apply -> REVIEW_PENDING -> retrospective review`;
  coordinator routing is never a pre-apply blocker.
- Planned `APPROVED` remains non-applied until the existing Apply owner validates and
  writes `employee_rosters` atomically.
- SLA reminder/escalation and Admin takeover use existing routing snapshot/event
  contracts. Takeover needs eligible policy/SLA, explicit reason, permission, and
  immutable audit; it never removes previous step history.
- Leave material changes invalidate the link/task and cancel linked planned coverage
  through its owner. UI reload must show blocked/invalidated state rather than retry
  a stale decision.
- Notification delivery is the tenant-scoped Duty Coverage outbox. UI reports intent
  or delivery state only; it never sends directly from browser code.

## Required implementation proofs

Before any DC-L4 checkbox may be marked complete, provide API and browser evidence
for all three personas: direct and layered route; denied role/tenant/scope; stale and
retry; reload; emergency separation; Admin takeover; desktop/mobile overflow;
loading, empty, error, blocked, and invalidated states. Run the existing planned
Apply/emergency/recovery/outbox regressions in addition to routing and Leave suites.

## Implementation evidence

- Employee `Persetujuan Regu` uses the canonical linked-service decision command;
  Chromium proves escalation, terminal rejection, stale retry, reload safety, and
  390px overflow.
- Supervisor `Penggantian` remains a scoped decision projection with server-side
  Admin-route denial; desktop/mobile decision and reload evidence is present.
- Admin control plane is `/dashboard/admin/approval-routing`. Its draft policy,
  assignment, coordinator responsibility, activation, and takeover endpoints call
  only `ApprovalRoutingService` or `CoordinatorResponsibilityService`; feature,
  tenant, role, and permission guards remain server-side.
- Admin takeover is explicitly reasoned and invokes the existing SLA/CAS/audit
  command. It is denied before the snapshot SLA threshold and does not complete a
  domain task itself.
- Emergency remains in existing Admin Duty Coverage operations and is separately
  verified as `Emergency Apply -> REVIEW_PENDING -> retrospective review`.
- Disposable focused suite on 2026-08-20: 61 PASS, 0 FAIL, 0 SKIP across routing,
  layered approval, Supervisor/Employee/Admin Chromium, planned apply, emergency,
  recovery, and notification outbox regressions.
