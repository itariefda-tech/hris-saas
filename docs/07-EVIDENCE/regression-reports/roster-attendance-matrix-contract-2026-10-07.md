---
title: Roster and Attendance matrix linkage verification
document_type: evidence
status: HISTORICAL
module: attendance
owner: attendance-and-scheduling
last_verified: 2026-10-07
verified_against_commit: f51a5fde plus local worktree
code_references:
  - app.py
  - services/roster_matrix_service.py
  - static/js/project_matrix_pan.js
  - static/js/roster_matrix_order.js
  - static/css/project_matrix.css
  - templates/dashboard/_project_matrix_controls.html
  - tests/test_project_matrix_contract.py
---

# Roster–Attendance matrix contract: local verification

Classification: EVIDENCE. Current contracts remain in
[Attendance](../../05-MODULES/attendance.md#keterikatan-matriks-roster-dan-matriks-presensi)
and [Shift and Work Mode](../../05-MODULES/shift-work-mode.md).
This is a local implementation checkpoint, not a release or production acceptance.

## Ownership and scope

`GET /dashboard/admin/rosters` remains the schedule-plan view. Its dated source
is `employee_rosters`, and its workforce eligibility comes from canonical
Assignment overlap. `GET /dashboard/admin/attendance?view=matrix` remains the
realization view. It follows the same Site calendar, canonical Employee identity,
and default roster workforce/order through the shared read projection
`_project_matrix_inputs` and `_roster_matrix_period`.

The peer links preserve canonical `sites.id` and payroll month. Existing
destination permissions and tenant/Client restrictions continue to apply.
Attendance-only legacy employees and historical evidence outside the period's
roster cohort are retained and explicitly identified. They do not grant roster
authoring eligibility.

Both matrices use one hand-pan implementation and one employee-order implementation:
drag without modifiers, Shift for text selection, native touch scrolling;
one-row arrows, Shift + click for five rows, and A–Z sorting. Preferences retain
the existing per-tenant/account/Site v1 storage key, migrate only unambiguous
account aliases to Employee IDs, and preserve temporarily absent employees.
Navigation, reload, and other tabs in the same browser origin share the order.
Preferences never write domain data or change server PDF ordering.

Attendance cells also show the planned shift code and tooltip with planned
times and Final/Belum Final. Punch and approved Leave keep their display
precedence. A planned OFF does not manufacture attendance. Cancelled rosters
do not count as active schedules. Plan HK/OFF totals and realization totals
remain distinct.

No new endpoint writer, schema migration, publication rule, correction rule,
Timesheet calculation, Overtime calculation, or Payroll authority was introduced.

## Automated results

Final outcomes across **89 distinct pytest cases: 87 PASS, 2 FAIL, 0 SKIP**.
The two remaining failures are global baseline inventory/governance checks,
not unexplained matrix-flow failures. All scoped matrix and downstream behavior
cases passed. The global repository gates are therefore not reported as green.

- Broad regression: 73 PASS, 3 FAIL, 0 SKIP (76 cases, 953.69 seconds).
- New shared matrix contract suite: 13 PASS, 0 FAIL, 0 SKIP (189.35 seconds).
- Add/Edit browser and Jinja rerun: 4 PASS, 1 FAIL, 0 SKIP (107.57 seconds).
  This resolves the stale period-selector failure from the broad run.
- Final tenant/Leave/Off case plus existing matrix/calendar tests:
  10 PASS, 0 FAIL, 0 SKIP (79.72 seconds); these overlap the cases above.
- Final HTTP parity smoke: 1 PASS, 0 FAIL, 0 SKIP (18.36 seconds).
  Final browser rerun explicitly dragging both Roster and Attendance:
  1 PASS, 0 FAIL, 0 SKIP (52.41 seconds). Both overlap the cases above.
- `py_compile`, Node syntax checks for both shared plugins, and `git diff --check`
  passed. Baseline comparisons below also passed.

Broad regression covered:

```text
tests/test_attendance_matrix_and_payroll_scheme.py
tests/test_roster_matrix_view.py
tests/test_roster_payroll_period_matrix.py
tests/test_roster_navigation_order.py
tests/test_roster_matrix_pdf_export.py
tests/test_roster_publication_p0.py
tests/test_daily_roster_shift_contract.py
tests/test_attendance_subpages_navigation.py
tests/test_attendance_payroll_integration.py
tests/test_attendance_downstream_stage8.py
tests/test_jinja_template_integrity.py
tests/test_validate_docs.py
```

New cases cover both cutoff schemes, cross-year periods, leap February,
Site timezone boundaries, period-cohort parity, Employees without accounts,
canonical identity after account/email changes, ambiguous legacy preferences,
foreign-tenant Assignment/punch/Leave rejection, historical attendance after
transfer/end, cancelled schedules, OFF with actual attendance/Leave,
and read-only domain snapshots.

The real-endpoint browser case covers preference upgrade, five-row and one-row
movement, A–Z, peer navigation, reload, cross-tab synchronization, duplicate
initialization, drag on both matrices without modifiers, Shift selection, storage denial,
desktop 1440px/mobile 390px, both themes, visible controls, and toolbar bounds.
It asserts no page errors and unchanged snapshots of Assignment, roster,
legacy attendance, canonical events/calculations, Timesheet, and Payroll tables.

All mutations used disposable SQLite fixtures under `.tmp-tests/`. Browser
tests used real localhost endpoints with the existing scoped buffered-document
harness to avoid Windows development-server truncation. They did not substitute
fixture HTML for the application endpoints. The small ambiguous-preference test
uses isolated synthetic DOM and storage only.

JUnit evidence is available locally in:

```text
.tmp-tests/matrix-contract-regression.xml
.tmp-tests/matrix-contract-complete.xml
.tmp-tests/matrix-contract-rerun.xml
.tmp-tests/matrix-contract-scope-final.xml
.tmp-tests/matrix-contract-http-final.xml
.tmp-tests/matrix-contract-both-pan.xml
```

## Failures diagnosed and resolved

- The first Leave query assumed `leave_requests.tenant_id`, which this schema
  does not have. Tenant now derives from canonical Employee/User; email-only
  compatibility requires an unambiguous tenant. Foreign-tenant Leave does not
  contaminate the selected matrix, and canonical Leave survives email changes.
- Attendance reorder buttons were initially placed outside their table cell.
  Browser foster-parenting broke plugin initialization. Correct table markup
  restored the handlers; the cross-tab browser case then passed.
- Mobile toolbar actions were clipped. Scoped wrapping and bounds assertions
  prove every peer/month/Print control remains inside the toolbar and viewport.
- An older Daily Roster test searched for retired `#roster-period-start`.
  It now asserts the visible canonical `#roster-period-month` and its value;
  create, reload, edit/cancel, and scoped Shift fallback all passed on rerun.
- The Jinja inventory checker recognized only extends/include. It now also
  recognizes literal import/from references, retaining missing/orphan assertions.
- Test setup was corrected to apply the existing identity migration before
  inserting a no-account Assignment, take snapshots after application startup,
  and explicitly select the fixture Site. Storage-denial injection now affects
  only the matrix preference key. These changes preserve the intended assertions.
- Chromium initially could not start because host C: temporary storage was full.
  Process-local TEMP/TMP now use the disposable repository test directory on D:;
  no host files or persistent settings were deleted or modified.

## Remaining baseline gate failures

`test_repository_documentation_governance_is_valid` reports **29 existing
violations**: missing/invalid metadata and duplicate Android module authority.
Replacing the three modified canonical/execution documents with their HEAD
contents in a read-only validation comparison produces exactly the same
29 violations. This change introduces none.

`test_static_template_references_exist_and_are_not_orphaned` reports **9 existing
inventory entries** with the corrected import/from parser. Comparing HEAD app
and templates against the current worktree gives identical entries and no new
orphan. One known limitation is that the scanner inspects `app.py` only, while
`dashboard/attendance_bulk.html` is rendered by `services/attendance_bulk.py`.
The remaining entries are existing Employee partials and Project header;
this task does not delete or invent consumers for them.

Local comparison evidence:

```text
.tmp-tests/docs-baseline-comparison.json
.tmp-tests/template-baseline-comparison.json
```

## Limits and next checkpoint

The matrix still reads the `attendance` compatibility punch projection. It does
not yet consume the final canonical `attendance_calculations` outcome directly.
Therefore this linkage proves planning/display consistency, not complete
canonical correction/overnight/Payroll result parity.
Mobile checks prove viewport layout; physical touch-device UAT remains separate.

The next safe checkpoint is manual UAT with disposable data for one MONTH_END
and one MID_MONTH Project: compare dates, Employee order, planned shift context,
and actual H/T/ISC/Alpa/OFF after reload and navigation. Priority P1 because the
matrices now share operational context and must remain easy to compare.

Further correlated capabilities should use a canonical final-result read adapter
before adding plan-versus-realization exceptions or a shared Employee/date detail
action. That follow-up needs correction, overnight work-date, Leave, and lineage
regression before changing the current realization-source contract.

No real customer/employee/payroll data was accessed. Manual production UAT,
Git publication, and deployment remain separate authorized actions.
