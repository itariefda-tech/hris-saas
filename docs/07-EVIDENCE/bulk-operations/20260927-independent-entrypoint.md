---
title: Bulk Operations independent entrypoint verification
document_type: evidence
status: ACTIVE
module: cross-domain-operations
last_verified: 2026-09-27
verified_against_commit: worktree
supersedes: []
code_references:
  - templates/dashboard/base.html
  - templates/dashboard/_hr_management_sidebar_children.html
  - templates/dashboard/admin_bulk_operations.html
  - tests/test_sidebar_browser.py
  - tests/test_bulk_operations_workspace_matrix.py
  - tests/test_project_workspace.py
---

# Bulk Operations independent entrypoint

## Implemented scope

Bulk Operations has one top-level matrix-icon link immediately before Calendar and
its own active state. Employee and HR Management submenus no longer contain Bulk.
The page header identifies a workspace and offers `Buka List Employee` as a contextual
link rather than implying an Employee parent page. Existing navigation classes and
theme tokens are reused; no new CSS, inline styles or external plugin was introduced.

Global, Project Workspace and Bulk are documented as peer working methods in the
[Bulk contract](../../06-EXECUTION/active-roadmaps/bulk-operations-workspace.md),
Employee module, application map, current state, module status, UI reference and
Project roadmap. Project content is prohibited from embedding/linking a Bulk workspace;
the shared global sidebar still supports navigation between methods. Site filtering
in Bulk uses the existing canonical Assignment-derived cohort.

Existing role/view, Employee entitlement and per-command guards remain the access
boundary. No endpoint, database schema, domain writer, business policy or field
allowlist was changed. The readiness matrix distinguishes the five currently editable
uniform fields from domain commands and future profile-field expansion. Additional
fields require a complete patch/clear, validation, permission, version and batch
contract, not just enabling an input. Project WIP, operator UAT and production gates
are unchanged.

## Verification

- `.venv/bin/python -m pytest -q tests/test_sidebar_browser.py tests/test_sidebar_collapsed_layout.py tests/test_bulk_operations_workspace_matrix.py tests/test_bulk_operations_workspace_batch1.py --tb=short`:
  **32 PASS / 0 FAIL / 0 SKIP**, 325.43s. Covers top-level order/active state,
  Calendar-independent visibility, access-limited navigation, expanded/collapsed/mobile
  layouts, matrix selection/filter/reload/drag, and Employee preview/apply, conflict,
  idempotency, rollback and profile preservation.
- Project targeted regression: **3 PASS / 0 FAIL / 0 SKIP**, 26 deselected, 52.25s.
  Eight rendered Project pages contain no Bulk shortcut/embed/script; the common
  sidebar has exactly one independent Bulk link. No Project Bulk route is registered.
- Seven changed contract documents plus this evidence: metadata, local links and code
  references pass. Changed templates and Python tests parse; `git diff --check` passes.

All database-backed tests use synthetic fixtures under pytest temporary directories;
sidebar tests render synthetic Jinja context and local assets without a database.

## Failures resolved during verification

- The initial Project run returned **2 PASS / 1 FAIL**, 26 deselected. The added test
  attempted to render the Payroll tab with the default-disabled test feature and got
  HTTP 403. Its fixture now enables the same synthetic feature setting used by the
  existing Project Payroll/Reports tests. Application authorization was not changed;
  the rerun above passed with the original HTTP 200 assertions.
- Scoped documentation validation found a pre-existing missing archive self-reference
  in the edited UI reference. The reference now points to its actual active path, and
  the same validation passed on rerun.

## Remaining boundary

This change establishes standalone navigation and its contract. Expanded generic
profile editing is not claimed as implemented. Physical-operator acceptance of the
three working methods remains a local UAT checkpoint; no deployment was performed.
