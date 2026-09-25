---
title: Bulk Operations Phase 0 audit
document_type: evidence
status: COMPLETE
module: cross-domain-operations
last_verified: 2026-09-25
verified_against_commit: 3caa8ff
---

# Phase 0 — audit and contract freeze

Documentation-only audit. No operational database was inspected; no runtime, schema,
permission grant or production configuration was changed. Source baseline: dev 3caa8ff.
The [active blueprint](../../06-EXECUTION/active-roadmaps/bulk-operations-workspace.md)
section 14 owns future design decisions. This file records evidence, not a new domain owner.

## Findings and implementation consequences

| Source inspected | Finding | Decision |
|---|---|---|
| `app.py:employees`, `EmployeeDirectoryService.search`, `repositories/employee/core_repository.py:search_directory` | Directory page size capped at 100, four sort keys with ID tie-break; Client Admin filtered after pagination by email in route | Reuse query owner, add explicit scope before count/page; do not reuse route response as authorization |
| `static/js/employee_bulk_phase_h.js` | Selection is DOM/current-page only | New selection token freezes ordered canonical IDs; no silent all-filtered expansion |
| `services/employee/bulk_movement.py`, migration `20260825_employee_bulk_phase_i.sql` | Action CHECK has four fixed actions; item Movement FK; 50 Employee cap, token/digest/version/replay patterns | Reuse safety patterns and existing action coordinators, not table semantics for profile editing |
| `services/employee/bulk_lifecycle.py`, `services/account_provisioning.py` | Child result/history rows reference existing batches/items; lifecycle cap 20 | Preserve existing tables/limits; additive workspace control tables planned for Phase 3 |
| `AdditionalInfoService.update_profile`, `validate_additional_profile` | Full 11-field replacement, caller-owned transaction, five optional text size fields | First slice is five uniform/equipment sizes; merge server-side raw profile to preserve unedited fields |
| `PersonalProfileService.update_profile`, `validate_personal_profile` | COALESCE updates and default Indonesia nationality | Do not treat as general PATCH or clear-capable editor |
| `EmployeePermissionChecker` | Global-role bypass and missing-tenant permissive cases; actor has no Site scope | Workspace must explicitly bind tenant and authorized IDs; no blind reuse of permission checker alone |
| `app.py:_create_assignments_bulk_with_log` | BEGIN IMMEDIATE, readiness loop, canonical writer; audits after commit | Reuse readiness/domain rules with caller-owned transactional adapter, not self-committing helper inside workspace transaction |
| `AssignmentService` | Validates entity relationships; actor is audit input, not complete authorization; update edits existing row | Preserve route-level authorization and replacement-history orchestration, not service call alone |
| `services/position_sync.py`, `app.py:employees_position_update` | Immediate authorized Position write synchronizes Employment and ACTIVE/non-expired Assignment; no Draft-only gate on this endpoint | Correct blueprint overstatement that every operational change requires Movement |
| `app.py:employees_inline_placement_update` | Draft-only Department/Position editor with explicit operational rejection | Keep entry-point restriction; do not generalize it to canonical Position endpoint |
| `app.py:_daily_roster_preview_response`, `daily_roster_apply`, `_shift_r1g_preview`, `_shift_r1g_apply_batch` | Native preview/token/checksum/batch mechanisms already exist | Adapt/link native Roster receipts; employee_rosters remains schedule owner |

Position sync currently matches ACTIVE/non-expired rows without a start-date predicate;
future ACTIVE assignments can be affected. Its schema helper can backfill Position IDs.
Phase 5 must include future-row and initialization side-effect tests, not promise only
current-day changes. This audit does not change that business behavior.

## Navigation and guards inventory

Existing Employee directory links are in `templates/dashboard/base.html`,
`admin_employees.html`, `employees/_header.html`, and
`partials/employee_create_form.html`; `app.py` preserves Employee post-action redirects.
No links are renamed. New toolbar link and HR Management child are separate insertion
points. Admin endpoint permission map, module entitlement map, role checks and CSRF
must all be wired; adding a sidebar entry alone is insufficient.

Existing permissions: Employee view/manage sets in `services/employee/permissions.py`;
Assignment view `manage_assignments` and create/update `manage_project`; daily Roster
write `manage_project`, rotation/setup `manage_schedule`; Organization masters use
Organization permission sets. Employee Position changes are not Organization master
CRUD. Existing Movement create/approve/apply remain distinct permissions.

## Drift corrected in the blueprint

The draft conflated inline Draft restriction with all Position entry points. Runtime
and ADR-003 permit coordinated immediate writes; Movement owns its dated/approval flow.
The draft also implied deferred conflict/permission work: minimum checks are now explicit
Batch 1 gates. The general current-state docs contain older baseline dates; inspected
runtime and module/ADR contracts, not historical phase prose, informed this audit.

## Verification boundary

- Existing Position service tests: 3 PASS, 0 FAIL, 0 SKIP, in-memory SQLite.
- Employee Additional Profile API test: initial collection ERROR due to missing declared
  reportlab dependency. Installed declared reportlab==4.4.3 in repository .venv;
  rerun: 1 PASS, 0 FAIL, 0 SKIP using tmp_path SQLite. Final total: 4 PASS,
  0 FAIL, 0 SKIP; initial collection error resolved.
- Documentation: 3 files passed frontmatter, fenced-block and local-link checks;
  git diff --check passed.
- No workspace API/browser/performance result claimed: workspace is not implemented.
- No full suite, hosted CI, live database audit or production mutation was run.

## Phase 0 exit assessment

Ownership, first field whitelist, permission/scope rules, proposed endpoints, additive
persistence choice, token/version design, limits, clipboard semantics, transaction/audit
contract and downstream test gates are frozen in the blueprint. These are implementation
choices under the authorized audit; they are not a separate claim of user approval for
new security grants or deployment. Phase 1 may build read-only foundation. Later write
phases remain gated by their actual integrity tests and measured capacity.
