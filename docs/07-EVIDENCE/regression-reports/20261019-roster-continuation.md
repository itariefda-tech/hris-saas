# Roster Group continuation — local verification

Classification: EVIDENCE. Date: 2026-10-19.

## Delivered behavior

- Matriks Roster, Tabel Roster, and Add Roster link to one continuation flow in
  Add Roster / Roster Group, retaining canonical Site context.
- Existing template anchor and crew phase continue across period boundaries.
  Preview shows the previous and next planned positions, including repeated-shift
  day numbers. An incidental roster override does not reset the template cycle.
- Default dates follow the next Site payroll period. MID_MONTH October 2026
  defaults to 16 October–15 November 2026.
- Existing preview/checksum/apply writer remains authoritative. Existing/locked
  roster rows are preserved; replay is idempotent; changed sources require a new
  preview. No schema migration or new Shift, Crew, or template is required.

## Verification

All mutation tests used temporary SQLite fixtures under `.tmp-tests/`.

- `python -m pytest tests/test_shift_rotation_preview_rcr2.py tests/test_shift_rotation_routes_rcr3a.py -q --basetemp=.tmp-tests/roster-continuation-baseline`
  — 14 PASS, 0 FAIL, 0 SKIP.
- `python -m pytest tests/test_shift_rotation_downstream_rcr4b.py tests/test_roster_payroll_period_matrix.py tests/test_roster_navigation_order.py tests/test_roster_group_setup.py -q --basetemp=.tmp-tests/roster-continuation-regression`
  — 26 PASS, 0 FAIL, 0 SKIP. Includes Attendance → Timesheet → Payroll and browser
  coverage of existing Rotation and payroll-period navigation.
- `python -m pytest tests/test_roster_continuation.py -q --basetemp=.tmp-tests/roster-continuation-final`
  — 6 PASS, 0 FAIL, 0 SKIP. Covers previous-period preservation, Pagi day 1 → day 2,
  all six phases across year/leap-day boundaries, scope/date/membership guards,
  stale-source rejection, preview/apply/reload, replay, CSRF, and browser operation.
- Python compilation, JavaScript syntax, and `git diff --check` passed.
- Browser tested desktop 1440 px and mobile 390 px, light/dark themes, actual form
  submission through Preview and Apply, final-period redirect, and persistence
  after reload. Screenshot review checked the continuation form in both layouts;
  final browser rerun followed compact action-button and mode-label adjustments.

Final selected suites: **46 PASS, 0 FAIL, 0 SKIP**. Earlier feature run had 5 PASS;
it was superseded by the six-test final run. No unexplained failures.

## Boundaries and next checkpoint

No VPS login, operational database read/write, tenant discovery, production roster
generation, deployment, or main promotion was performed. The screenshot and the
user's confirmation that the source is Roster Group supplied the use case.
PMR Bitung's actual persisted template, crew phase, and membership validity remain
operator UAT checks. Priority P2: review the 15 October → 16 October transition per
regu before applying any production continuation. Production activation remains a
separately authorized operation.
