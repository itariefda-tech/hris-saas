---
title: Supervisor Approval Dashboard Phase 3 Coordinator Bundle
document_type: evidence
status: ACTIVE
module: saas-platform
concern: supervisor-approval-dashboard
phase: 3
verified_on: 2026-08-21
verified_against_commit: worktree
code_references:
  - services/approval_routing/supervisor_inbox.py
  - services/approval_routing/absence_coverage.py
  - static/js/supervisor_workspace.js
  - static/css/supervisor_workspace.css
  - tests/test_supervisor_approval_dashboard_phase3.py
---

# Supervisor Approval Dashboard — Phase 3 Coordinator Bundle

## Delivered local slice

The generic Supervisor detail now adds a read-only `coordinator_bundle` only after a
layered `leave_absence` task reaches its pending `SUPERVISOR` step. The bundle is
derived from the canonical Leave-to-Duty-Coverage link, case, and immutable link
event records; it does not query candidates or invoke a coordinator command.

Visible fields are deliberately narrow:

- coordinator/link status and revision;
- duty date and route snapshot;
- replacement-selected boolean;
- consent recorded boolean, method, and timestamp;
- linked Duty Coverage presence/status/revision;
- escalation state/reason code and action guidance.

The Supervisor UI renders this as `Koordinasi Kepala Regu`. It distinguishes direct
tasks from `Setelah keputusan Kepala Regu`, and it instructs the Supervisor when an
escalation without replacement needs operational/Admin follow-up.

## Privacy and ownership boundary

The bundle excludes candidate employee/user/assignment IDs, candidate checksum,
candidate contact data, raw consent note, Leave reason/attachment, and Roster
identifiers/mutations. Supervisor still receives no policy, assignment, Admin, or
Roster Apply surface. The existing coordinator service remains the only command that
chooses a canonical replacement, records consent, rejects, or escalates.

`ESCALATE_WITHOUT_REPLACEMENT` remains a blocker/audit condition; it keeps Leave
pending and does not auto-reject a right to absence. Material invalidation remains
the owner/routing lifecycle: a stale or invalidated task is not recreated by this
projection and must reload from server state.

## Focused smoke

| Command | Result |
| --- | --- |
| `PYTHONPATH=. ./.venv/bin/pytest -q tests/test_supervisor_approval_dashboard_phase3.py` | 2 passed, 0 failed, 0 skipped, 6.46s |
| `./.venv/bin/python -m py_compile services/approval_routing/supervisor_inbox.py tests/test_supervisor_approval_dashboard_phase3.py` | passed |
| `node --check static/js/supervisor_workspace.js` | passed |
| `git diff --check` | passed |

The smoke proves a canonical replacement flow produces a Supervisor bundle with
sanitized consent/coverage state and no candidate identity/note leakage. It also
proves escalation without replacement exposes its reason/guidance while Leave stays
pending.

## Deferred verification

Full API cross-tenant/scope denial, browser/mobile/accessibility, stale/retry,
invalidation reload, concurrent coordinator decisions, notification delivery, and
target rollout/UAT remain pending for the verification session. No policy, feature,
or tenant rollout was activated by this slice.
