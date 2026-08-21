---
title: Supervisor Approval Dashboard Phase 6 Local Handoff
document_type: evidence
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
phase: 6
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - app.py
  - services/approval_routing/supervisor_inbox.py
  - services/approval_routing/absence_coverage.py
  - templates/dashboard/supervisor_workspace.html
  - static/js/supervisor_workspace.js
  - static/css/supervisor_workspace.css
  - tests/test_supervisor_approval_dashboard_phase2.py
  - tests/test_supervisor_approval_dashboard_phase3.py
  - tests/test_supervisor_approval_dashboard_phase4_ui.py
  - tests/test_supervisor_approval_dashboard_phase5.py
---

# Supervisor Approval Dashboard — Phase 6 Local Handoff

## Local completion statement

The Supervisor Approval Dashboard is locally implemented through Phase 0–5 and is
ready for controlled local/UAT preparation. It is **not target-rollout-ready**. The
dashboard supports only the allowlisted `leave_absence` and
`duty_coverage_planned` types, through server-authorized Supervisor assignment and
per-domain permission checks.

```text
Local implementation: COMPLETE
Focused local smoke: COMPLETE
Full verification audit: PENDING
Tenant/policy activation: HOLD
Target/staging/production rollout: HOLD
```

## UAT scenario A — Tenant kecil tanpa Kepala Regu

**Precondition:** named HR Superadmin, Routing Admin, Supervisor, recovery owner,
and approved disposable/UAT tenant scope. User has role `supervisor`, active tenant
identity, `approval.workspace.view`, `approval.routine.decide`, and `leave.approve`.

1. Routing Admin creates effective `PRIMARY` Supervisor assignment for
   `leave_absence` at the selected Site.
2. Routing Admin creates `DRAFT` policy `supervisor_primary`, then runs readiness
   preview. Preview must identify `route_context=direct` and the expected Supervisor
   target without creating a task.
3. Authorized change owner activates only the approved tenant/type/Site policy.
4. Employee submits a new Izin Tidak Masuk request in the selected scope.
5. Supervisor signs in to `/dashboard/supervisor`; inbox shows `Izin Tidak Masuk`
   and `Langsung ke Supervisor`.
6. Supervisor opens detail, confirms scope/SLA/revision, and approves or rejects.
7. Verify Leave owner status/history changes exactly once; verify no Duty Coverage
   case, Roster Apply, or auto-created Kepala Regu path exists for this direct case.
8. Refresh dashboard and confirm task disappears from inbox and appears only in the
   deciding Supervisor's `Riwayat Saya`.

**Stop conditions:** wrong tenant/scope target, task assigned only from role without
assignment, unexpected Duty Coverage case/Roster mutation, duplicate decision, or
unexplained error. Disable policy; do not delete task/audit history.

## UAT scenario B — Tenant dengan Kepala Regu efektif

**Precondition:** all scenario A controls plus date-effective Kepala Regu
responsibility, canonical Employee/Assignment scope, Duty Coverage feature/owner
readiness, and a replacement candidate only on disposable/UAT data.

1. Routing Admin previews `coordinator_then_supervisor` draft and confirms it is
   `after_coordinator`; validate Supervisor assignment and Kepala Regu responsibility
   separately.
2. Activate only the approved policy after named owner/change-window confirmation.
3. Employee submits scheduled Izin Tidak Masuk request; Kepala Regu opens contextual
   Employee approval surface, selects canonical replacement, and records consent
   through the existing coordinator command.
4. Supervisor opens the resulting Leave task. Detail must show read-only
   `Koordinasi Kepala Regu` bundle: status, replacement-selected state, consent
   method/time, coverage status, and escalation guidance only.
5. Supervisor approves/rejects its assigned step. Verify Leave and Duty Coverage
   owner statuses remain distinct; planned `APPROVED` is not Roster Apply.
6. If testing escalation without replacement, verify Leave remains pending and the
   dashboard guidance instructs operational/Admin follow-up; no auto-reject occurs.
7. Refresh dashboard, history, and owner operations view; ensure no candidate identity
   or consent note is visible in Supervisor projection.

**Stop conditions:** expired/cross-scope Kepala Regu accepted, candidate identity
leakage, Supervisor Roster Apply access, or any domain/routing inconsistency.

## Activation and rollback checklist

- [ ] Named Product/HR/Operations change authority approves target tenant/type/Site.
- [ ] Named backup/recovery and incident owner are recorded.
- [ ] Native backup/recovery path and baseline counts are verified on the selected
      environment.
- [ ] Feature remains default-off before change window; no synthetic UAT data remains
      in active tenant data.
- [ ] Readiness preview policy/assignment keys, route context, and expected target
      Supervisor are recorded.
- [ ] Rollback action is policy deactivation or approved feature switch according to
      change authority; never delete policy/assignment/task/event history.
- [ ] Existing `legacy_current` behavior is checked for a scope/type that remains off.

## Deferred verification audit

- browser Chromium desktop and `390px` mobile visual/interaction proof;
- keyboard/focus/screen-reader and reduced-motion review;
- cross-tenant/Client/Site IDOR, Admin direct URL/API denial, permission-only and
  assignment-only denial;
- stale/retry/double-click/reload, invalidation, coordinator race, notification, SLA
  overdue/blocked/takeover, and delegation expiry/reassignment;
- Leave/Duty Coverage owner separation, canonical Roster authority, ADR-005
  downstream regression, backup/restore, and target-environment operational proof.

## Next generic inbox recommendation

**Priority P2 — Overtime and Movement/Rehire generic projections.** Their Phase 7
adapters exist locally, but should not be exposed or tenant-activated from the
Supervisor dashboard until each has a sanitized detail projection, exact owner
decision dispatch, high-risk Admin-final UI state, mobile acceptance criteria, and
the deferred audit above. This is safe to design locally; target policy activation
requires explicit business authorization.
