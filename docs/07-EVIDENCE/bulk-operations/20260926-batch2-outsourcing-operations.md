---
title: Bulk Operations Workspace Batch 2 Evidence
document_type: evidence
status: COMPLETE_LOCAL
module: employee-assignment-organization
verified_on: 2026-09-26
verified_against_commit: worktree
---

# Bulk Operations Workspace Batch 2

Batch 2 completes roadmap Phases 4–6 locally. The workspace now provides contextual
Assignment, Position, and Employment/Status commands over the signed Employee selection.
Domain ownership is unchanged.

## Implemented behavior

- Assignment preview validates exact tenant, Employee readiness, Client/Site ownership,
  active Position, dates, current timeline, and a content fingerprint. Apply is actor,
  tenant, expiry, digest, version, and idempotency guarded.
- Assignment create/replacement calls `AssignmentService` inside one caller-owned
  transaction. Replacement retains ended history and historical labels; Position sync
  continues through the existing coordinator.
- `assignment_bulk_batches`, `assignment_bulk_items`, and `assignment_bulk_events` are
  additive control/receipt tables. They do not become current placement authority.
- Position validates active same-tenant `positions.id` and optional Department dependency,
  then reuses `EmployeeBulkMovementCoordinator` to create atomic individual Movement
  Drafts with `source=bulk_workspace`.
- Employment/Status is limited to the active-status Movement contract. Initial activation,
  Exit/blacklist, Archive, Rehire, Submit, Approval, Apply, and account provisioning are
  not exposed as generic commands.
- The command UI uses the existing memory-only selection, persisted domain tabs on hard
  reload, responsive command panels, preview outcomes, blocker messages, and receipt links.

## Verification

All mutation tests used disposable `tmp_path` SQLite databases.

| Gate | Result |
|---|---:|
| Batch 2 migration/service/API/rollback/stale/workflow/browser cases | 7 PASS, 0 FAIL, 0 SKIP |
| Batch 1 workspace regression, including Chromium | 4 PASS, 0 FAIL, 0 SKIP |
| Existing Movement coordinator replay/rollback/API selection | 3 PASS, 0 FAIL, 3 deselected |
| Existing Assignment bulk/Position regression selection | 4 PASS, 0 FAIL, 18 deselected |
| Position synchronization and Movement placement regression | 6 PASS, 0 FAIL, 0 SKIP |
| Assignment handoff and non-browser dated Roster regression | 7 PASS, 0 FAIL, 1 deselected |
| Python compile, JavaScript syntax, and `git diff --check` | PASS |

The Batch 2 Chromium case selected an Employee in the workspace, switched to Assignment,
created a server preview, applied it, reloaded the canonical projection, and observed no
page errors. Service coverage also proves idempotent replay, Site becoming inactive after
preview, cross-domain state preservation, and rollback when the second Assignment writer
fails.

## Downstream baseline follow-up

A broader combined downstream run reached 25 PASS before the existing Roster browser test
`test_daily_bulk_browser_toggle_scope_preview_apply_reload` failed because its setup panel
remained hidden after the mode toggle. The exact test failed identically on clean commit
`9f844e7`, before Batch 2, and no Roster source was changed by Batch 2. The follow-up on
2026-09-26 established that the test still assumed the pre-collapse setup UI and browser
checkbox persistence after reload. The browser scenario now opens the canonical `Create
Shift` control and explicitly restores its Bulk Employee selection before checking Shift
precedence. The exact Chromium test passes 1/1 and the combined daily bulk/Shift contract
regression passes 12/12. See the
[dedicated Roster evidence report](../regression-reports/20260926-roster-browser-baseline.md).

## Remaining boundaries

- Workspace access remains limited to the Batch 1 proven roles and explicit tenant scope.
  Client Admin, Supervisor, and other Site-scoped roles remain fail closed pending Phase 8.
- Assignment commands are capped at 100 Employee and Movement commands retain their
  existing 50-Employee limit. Representative 500–1,000 Employee performance is still a
  Phase 9 gate.
- Production migration, deployment, and real-data validation were not run.
