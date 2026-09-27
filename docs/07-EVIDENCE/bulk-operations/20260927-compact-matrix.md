---
title: Bulk Operations Compact Matrix Verification
document_type: evidence
status: HISTORICAL
module: employee
verified_on: 2026-09-27
verified_against_commit: worktree
---

# Bulk Operations compact matrix

Scope: `/dashboard/admin/bulk-operations`, its existing Employee row projection,
shared selection/staging, and existing Assignment, Movement, and Roster commands.
All mutations used disposable pytest SQLite databases and local Flask/Chromium.

## Shift-drag matrix pan follow-up

The matrix accepts a native Shift + left-mouse drag gesture. While Shift is held, the
scroll region and its contents show a `grab` cursor; dragging changes both `scrollLeft`
and `scrollTop`, with pointer capture preserving the gesture outside the table. During
the drag the cursor becomes `grabbing` and text selection is suppressed. Releasing the
mouse retains `grab` while Shift remains held; releasing Shift restores the normal
cursor. No external plugin, endpoint, or persistence behavior is involved.

Focused browser verification created 30 disposable synthetic Employee rows to force
both overflows at 390px width. It returned **1 PASS / 0 FAIL / 0 SKIP** in 26.53s,
covering cursor states, horizontal pan, vertical pan, pointer release, and Shift release.

## Result and ownership

- The selection matrix stays visible across all five domain tabs. Only the active
  command form is shown; uniform editing controls belong to Employee.
- Matrix cells never wrap, columns follow content, and rows are 36px high. Checkbox
  and Employee name freeze on desktop and mobile; NIP follows Employee and scrolls
  with the remaining columns. Horizontal overflow stays inside the table region.
- Department/Position context comes from the existing Employee directory projection.
  Site labels/filtering use effective dated Assignment, never legacy Employee Site.
- Visible filters, removable inherited scope chips, URL persistence, and 25/50/100-row
  pagination support selecting the correct cohort. Requests past the last available
  page return the current last page.
- Existing service owners, endpoint permissions, CSRF, tenant isolation, preview
  checksums/versions, atomic writes, receipts, and downstream boundaries remain intact.
  There is no new migration or generic domain writer.

## Defects addressed

| Finding | Correction |
|---|---|
| Author `display:grid` could override hidden domain panels | Explicit hidden styling and shared matrix outside command panels |
| All-filtered checkbox reset before its value was captured | Capture requested mode before resetting staging |
| Multi-cell paste updated memory without updating input values | Validate the entire range, then render staged values; reject overflow without partial staging |
| Deselected Employee patches still submitted to preview | Confirm and discard that row's patch, and constrain preview to selected IDs |
| Page navigation could refresh the version of an unsaved patch | Preserve the original cached version until edits are applied/discarded |
| Other domain commands could discard pending uniform edits on reload | Require those edits to be resolved before freezing a command selection |
| Retry created a fresh idempotency key | Keep the key with its preview through network failures |
| Stale/failed row requests could leave misleading interactive selection | Cancel superseded loads; disable selection on error and support Refresh |
| Client/Site and Department/Position options were disconnected | Filter dependent options and clear invalid selections; backend validation remains authoritative |

## Verification

Browser coverage includes geometry, themes, mobile overflow, shared selection,
filter/reload, paste, deselection, all-filtered fill, atomic apply, lost-response retry,
stale versions across pagination, and recovery from a failed GET.

Final aggregate over 35 distinct cases after targeted reruns: **34 PASS / 1 FAIL /
0 SKIP**. The remaining failure is the unchanged repository-wide static orphan
inventory described below; all 22 Bulk Operations cases and all 9 Position/Movement
cases pass.

| Gate | Final result |
|---|---:|
| `tests/test_bulk_operations_workspace_batch1.py` | 4 PASS / 0 FAIL / 0 SKIP |
| `tests/test_bulk_operations_workspace_batch2.py` | 7 PASS / 0 FAIL / 0 SKIP |
| `tests/test_bulk_operations_workspace_batch3.py` | 7 PASS / 0 FAIL / 0 SKIP |
| `tests/test_bulk_operations_workspace_matrix.py` | 4 PASS / 0 FAIL / 0 SKIP; final full-file rerun 68.10s |
| `tests/test_position_multi_entry_sync.py` | 3 PASS / 0 FAIL / 0 SKIP |
| `tests/test_employee_bulk_phase_i.py` | 6 PASS / 0 FAIL / 0 SKIP after browser locator repair |
| `tests/test_jinja_template_integrity.py` | 3 PASS / 1 existing inventory FAIL / 0 SKIP |
| Three workspace JS files, `node --check` | PASS |
| Changed Python files, `python -m py_compile` | PASS |
| `git diff --check` | PASS |

Main regression command:

```sh
.venv/bin/python -m pytest -q \
  tests/test_bulk_operations_workspace_batch1.py \
  tests/test_bulk_operations_workspace_batch2.py \
  tests/test_bulk_operations_workspace_batch3.py \
  tests/test_bulk_operations_workspace_matrix.py \
  tests/test_position_multi_entry_sync.py \
  tests/test_employee_bulk_phase_i.py \
  tests/test_jinja_template_integrity.py
```

That run initially returned 32 PASS / 3 FAIL / 0 SKIP. Corrections and reruns:

- Pagination fixture construction omitted required identity/contact fields, then used
  a repeated phone rejected by `idx_employees_unique_phone`. The final fixture supplies
  all required values and distinct synthetic numbers. The full matrix file rerun
  returned 4 PASS / 0 FAIL / 0 SKIP, including pagination/conflict/error recovery.
- The existing Movement browser test still searched for old `Pilih` and
  `Preview Movement` menu labels. Current markup uses `Pilih banyak` and `Movement`.
  Both navigation locators now use existing action attributes; every draft count and
  unchanged-operational-data assertion remains intact. Its targeted rerun returned
  1 PASS / 0 FAIL / 0 SKIP in 28.87s.
- `test_static_template_references_exist_and_are_not_orphaned` reports 11 existing
  candidates, including Roster, Attendance bulk, Employee partials, and Project header.
  Replacing changed template text with its `HEAD` contents in the reference scanner
  yielded an identical reference graph and the same 11 candidates. No template was
  added or removed, and the Bulk Operations template remains referenced. The other
  three integrity checks (URL endpoints, render paths, route/method uniqueness) pass.

The final API pagination-boundary change was additionally verified through
`test_matrix_api_projects_canonical_context_and_site_filter`: 1 PASS, followed by the
full four-case matrix rerun. Desktop dark/light and 390px screenshots were generated
from synthetic fixtures and inspected; theme action colors and row geometry are also
asserted in the browser test.

Repository documentation validation reports 14 existing violations. A comparison
against `HEAD` with the changed documentation replaced by its original text produced
the same 14 diagnostics: 0 added violations. They concern pre-existing metadata and
Android canonical-document duplication, including older Bulk evidence status values.
The documents changed by this task introduce no broken links or metadata violations.

## Boundary and next checkpoint

This is local engineering evidence, not production deployment or real employee data
acceptance. Manual HR operator UAT remains the next checkpoint: verify representative
scope selection, preview differences, apply, receipt, and reload in an authorized
non-production environment. Priority P2, to confirm operational usability. No new
business policy, approval bypass, or production mutation is required for that UAT.

Current behavior is maintained in the [Employee module](../../05-MODULES/employee.md)
and the [active roadmap](../../06-EXECUTION/active-roadmaps/bulk-operations-workspace.md).

## Header selection follow-up

The first column label is now two checkboxes, `[ ] | [ ]`: left selects the current
page; right selects all filtered Employees across pages. The duplicate controls above
the table were removed. Existing selection handlers, permission guards, counts, and
indeterminate state are preserved. Each checkbox has a descriptive accessible label
and tooltip, and the frozen-column offsets follow the new header width.

Focused verification:
`pytest -q tests/test_bulk_operations_workspace_matrix.py -k 'compact_frozen or paste_selection'`
returned **2 PASS / 0 FAIL / 0 SKIP**, with 2 unrelated cases deselected (65.58s).
Desktop/mobile freeze and overflow, theme rendering, all-filtered selection, preview,
apply/retry/reload passed. The generated desktop screenshot was inspected. Jinja parse
and scoped `git diff --check` also passed. No backend contract changed.

## Side Filter Panel V1 follow-up

The matrix now adopts `ui.side-filter-panel.v1.bulk-operations` through the shared
presentation wrapper and header partial. Search remains beside an icon-only filter
trigger. Desktop opens the compact panel to the left; mobile opens it below the
trigger with a scrollable body. Status, Site, Department, Position, sort, and direction
remain connected to the existing row/selection endpoints and canonical domain queries.

Panel edits and Reset are local until Apply. Reset clears inherited filters as well,
without closing the panel, sending a row request, or discarding staged Employee edits.
Apply retains the unsaved-edit confirmation. Search uses the applied scope while
preserving pending panel edits; applied scope chip labels reflect applied values.
Filters survive reload via the URL. Shared matrix selection and compact/frozen columns
are preserved.

Verification used disposable SQLite fixtures and local Flask/Chromium:

| Gate | Result |
|---|---:|
| `tests/test_bulk_operations_workspace_matrix.py` | 5 PASS / 0 FAIL / 0 SKIP |
| `tests/test_ui_filter_panel.py` | 1 PASS / 0 FAIL / 0 SKIP |
| `tests/test_bulk_operations_workspace_batch1.py` | 4 PASS / 0 FAIL / 0 SKIP |

The first two files ran together in 100.05s; Batch 1 ran in 57.29s. Aggregate:
**10 PASS / 0 FAIL / 0 SKIP**. Browser coverage includes staged Reset/Apply,
independent search, reload, inherited-filter removal, Escape/focus return, dirty-edit
cancel/accept, desktop positioning, mobile bounds/scrolling, and the existing matrix
selection, paste, preview/apply, retry, pagination/conflict, and GET-error recovery.
Dark/light desktop and 390px mobile screenshots were inspected. Backend cases retain
coverage for canonical context, tenant/permission guards, atomic writes, idempotency,
and stale selection/preview rejection.

JavaScript, changed Python, and Jinja syntax checks passed. Changed-document metadata,
links, code references, and `git diff --check` passed. Repository documentation still
reports the same 14 pre-existing diagnostics, all outside the changed documents.
No failure occurred in this follow-up's selected tests. Production and real Employee
data were not used. The next checkpoint is manual HR UAT of the filter workflow
(P2, usability confirmation; safe in an authorized non-production environment).

## Stable filter panel during page scrolling

The external page scrollbar reproduced a panel height change from 357.98px to 507px
at a 1440×700 viewport. Field spacing itself stayed constant: the scroll handler
recomputed `maxHeight` from the trigger's changing viewport position, expanding the
visible panel body. The new height assertion failed against the previous implementation.

The panel now recalculates its available height only on opening or viewport resize.
Page scrolling updates position while preserving that height; positioning clamps to
the actual panel bounds so it remains visible. Internal body scrolling stays independent
of page scrolling. No filter/query or backend contract changed.

Final focused command:
`pytest -q tests/test_bulk_operations_workspace_matrix.py -k side_filter --tb=short`
returned **3 PASS / 0 FAIL / 0 SKIP**, with 4 unrelated cases deselected (73.79s).
Coverage includes outer scrolling down/up, stable panel/field geometry, inner scrolling,
viewport resize, desktop/mobile, and the existing Reset/Apply/search/reload regression.
Desktop/mobile screenshots were inspected. JavaScript and test Python syntax,
changed-document references, and `git diff --check` passed.

During test construction, two harness cases used a positional argument for Playwright's
keyword-only `arg`; that call was corrected before reproducing the UI defect. The
subsequent height-regression failure was fixed by separating resizing from positioning.
All verification used disposable local fixtures. Manual scroll UAT is the next safe
checkpoint (P2, to confirm the reported interaction in the operator's browser).
