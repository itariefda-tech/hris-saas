# Roster matrix payroll period verification — 2026-10-07

Classification: EVIDENCE. Canonical behavior remains documented in
`docs/05-MODULES/shift-work-mode.md`.

## Scope

The matrix month reads the authorized canonical Site's
`sites.payroll_cutoff_scheme` through the existing payroll period resolver.
October 2026 is 1–31 October for MONTH_END and 16 September–15 October for
MID_MONTH. Matrix date columns, Assignment overlap, HK/OFF totals, PDF,
monthly operational signatures, and default readiness/finalization ranges
use the selected payroll period. Global Roster and Project Workspace use
the same resolver. Daily/Group authoring dates and the results list's calendar
filter remain independent. Existing dated links map to their containing
payroll period.

This change introduces no schema migration, payroll calculation change,
roster generation, or production data mutation.

## Verification

Final combined run: **44 PASS, 0 FAIL, 0 SKIP** in 471.65 seconds.
Five browser tests ran with the scoped buffered localhost document transport;
they were not skipped. All earlier failing scenarios passed in this final run.

```powershell
& 'C:\Users\Administrator\.venv-presensi\Scripts\python.exe' -m pytest `
  tests/test_roster_payroll_period_matrix.py `
  tests/test_roster_navigation_order.py `
  tests/test_roster_readiness_modal_ui.py `
  tests/test_roster_matrix_view.py `
  tests/test_roster_matrix_pdf_export.py `
  tests/test_roster_selected_copy.py `
  tests/test_daily_roster_list_parity.py `
  tests/test_daily_roster_bulk_mode.py `
  tests/test_roster_group_setup.py::test_setup_http_permission_csrf_and_reload `
  -q -x --tb=short --show-capture=no --basetemp=.pytest-roster-payperiod-complete
```

Coverage includes month-end/mid-month boundaries, cross-year periods, leap
February, Site timezone defaults, old GET links, invalid month rejection,
foreign-tenant PDF denial, historical Assignment overlap, read-only roster
projection, HTML/PDF date and total parity, Project Workspace, independent
list filters, Apply redirects, CSRF and dated Assignment validation, selected
copy, persistent employee ordering, browser reload, mobile/desktop bounds,
and light/dark themes.

`py_compile` and `git diff --check` also passed.

Before release, the isolated change fast-forwarded to the already-deployed
`6376e254` base without overlapping files. Additional integration verification
(`test_roster_payroll_period_matrix.py` plus `test_global_project_filter.py`)
passed **14 tests, 0 failures, 0 skips** in 116.13 seconds. Production preflight
passed all eight gates before publication. Foreign Work Rules edits in the
canonical dev worktree were retained outside the release commit.

## Failures resolved during verification

- An explicit list calendar month was overwritten by the matrix/authoring
  month. Explicit `list_month` now retains its own scope, including Reset
  and Group list submission.
- The new Apply redirect attempted dictionary access on a SQLite Row.
  Site metadata is now converted before resolving its payroll month;
  single and Bulk Apply on 16 September correctly open payroll October.
- Chromium intermittently received truncated HTML from the Windows
  localhost development server (`ERR_CONTENT_LENGTH_MISMATCH`), although
  a fresh HTTP response contained the complete matrix. Disabling cache
  did not resolve it. The scoped browser harness buffers the real document
  response and preserves redirects, cookies, application endpoints and
  all UI assertions; it does not substitute fixture HTML or change runtime
  server behavior.

## Limits and release state

All mutations used disposable SQLite fixtures. Browser checks prove the
application behavior through the buffered localhost transport, not production
network delivery. Production/manual UAT, Git publication and deployment
are separate from this implementation. No production deployment had been
performed at this verification checkpoint; the subsequent complete deployment
package was explicitly authorized by the user.

Next checkpoint: manually compare Projects using both payroll schemes for
the same month and compare the displayed dates with Export PDF.
