---
document_type: evidence
status: COMPLETE
module: shift-work-mode
date: 2026-10-05
---

# Global Roster navigation and employee order

## Scope

- Global `/dashboard/admin/rosters` contains the matrix and result list.
- `/dashboard/admin/rosters/add` contains Daily and Group authoring. Both pages
  place the canonical Site/Project filter above the two navigation buttons.
- Add Roster derives Daily payload month from its own start date. Group authoring
  also uses its own start date. Matrix `period_start` does not constrain either form.
- Matrix up/down controls move one row, or five with Shift held, clamped at the
  table edges. A–Z sorts employee names. localStorage retains order per tenant,
  account, and Site across reload, page navigation, period changes and Project changes.
- Existing Project Workspace composition and canonical `employee_rosters` writers
  remain in use. No schema or domain migration is introduced.

## Verification

Windows local development, Python `.venv-presensi`, pytest and Chromium Playwright.
Each mutating test used a disposable SQLite fixture under the isolated worktree.
No operational employee data was used for the browser scenarios.

Final result across the suites and focused reruns: **93 distinct tests PASS,
0 unresolved FAIL/ERROR, 0 SKIP**. Earlier failed attempts are not counted as passes.

Covered suites:

- `test_roster_navigation_order`, `test_daily_roster_shift_contract`,
  `test_daily_roster_bulk_mode`, `test_daily_roster_list_parity`.
- `test_roster_group_setup`, `test_roster_group_panel_layout`,
  `test_roster_header_actions`, `test_roster_matrix_view`.
- `test_roster_selected_copy`, `test_roster_publication_p0`,
  `test_roster_matrix_pdf_export`, `test_roster_operational_signatures`.
- `test_roster_pagination_ui`, `test_roster_import_modal_ui`,
  `test_roster_copy_progress_ui`, `test_roster_readiness_modal_ui`.
- `test_shift_rotation_routes_rcr3a`, `test_shift_rotation_downstream_rcr4b`,
  `test_shift_rotation_ui_rcr3b` (including the browser wizard).
- `test_project_workspace::test_project_scheduling_renders_scoped_roster_workspace_with_existing_writers`.

Browser coverage includes real Preview/Apply/reload for Daily and Group, Client
Admin preview/apply, Copy/Import/list actions, project scope, form dates independent
of matrix dates, one/five-row movement and boundaries, A–Z, persistent order,
temporarily absent employees, corrupted storage fallback, and no roster writes from
sorting. Desktop 1440px and mobile 390px screenshots were inspected in light/dark
themes. JavaScript syntax checks and `git diff --check` passed.

## Failures resolved

- Tests referring to authoring on the former combined page were updated to the new
  routes and responsibilities; result-list and database assertions were retained.
- Frozen right matrix columns covered the order controls on mobile. At mobile
  widths the columns now scroll, leaving the controls reachable.
- Copy progress actions ignored `hidden` because of button-row CSS. Scoped hidden
  rules now keep them unavailable while the request is running. Browser assertions
  wait for the completed operation and modal transition. A subsequent publication
  fixture had encountered a database lock after the premature Copy assertion;
  publication rerun completed with all five tests passing.
- Old browser expectations used `month` instead of canonical `period_start`, and
  expected only 16 generated days for a 16 October start. The existing canonical
  generator produces 31 days through 15 November; the test now asserts both bounds
  and the count without changing the generator.
- Partial checkbox selection uses the browser's indeterminate state. The test now
  selects all before unchecking all and still proves that the selection is cleared.

## Boundaries and release

Order is a preference in the current browser; it does not synchronize between
devices or alter the server PDF order. Storage failures show an explicit message.
Production preflight passed before release. Push/promotion and VPS deployment are
separate operations, with deployment using the existing consistent SQLite backup,
health, and integrity/FK gates. This document records local verification and does
not itself assert production deployment completion.

Checkpoint: manual operator UAT of the two pages is safe without changing business
policy. No additional feature is required for this scope.
