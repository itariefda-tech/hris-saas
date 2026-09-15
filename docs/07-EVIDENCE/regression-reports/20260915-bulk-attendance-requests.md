---
title: Bulk retrospective Attendance requests — local verification
document_type: evidence
status: HISTORICAL
module: attendance
owner: attendance
last_verified: 2026-09-15
verified_against_commit: worktree
supersedes: []
code_references:
  - services/attendance_bulk.py
  - app.py
  - templates/dashboard/attendance_bulk.html
  - static/js/attendance_bulk.js
  - static/css/attendance_bulk.css
  - tests/test_attendance_bulk.py
  - tests/test_attendance_bulk_browser.py
---

# Bulk retrospective requests

Implemented from `origin/dev@bba0b16` on an isolated feature branch because the main
checkout had unrelated README/development-script changes and `dev` was already
checked out in another worktree. The unrelated changes were preserved.

The existing Leave owner already accepts a backdated date range and attachment.
The missing capability was Employee submission of several Attendance correction
days with shared photo evidence and grouped review. The implementation reuses
correction requests, histories, events, calculations and the existing routing
adapter; no schema migration, new schedule owner or Payroll writer was introduced.

## Verification results

Final local verification: **112 PASS, 0 FAIL, 0 SKIP** across these non-overlapping
test selections:

| Selection | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| `test_attendance_bulk.py`, `test_attendance_bulk_browser.py` | 32 | 0 | 0 |
| Calculation Stage 5, Correction Stage 6, Attendance Approval Routing Phase 7, Leave Policy, Downstream Stage 8, canonical Timesheet DS3, Payroll Source DS5, Attendance/Payroll integration, Employee legacy navigation | 80 | 0 | 0 |

Commands (Windows local `.venv/Scripts/python.exe -m pytest -q`):

```text
tests/test_attendance_bulk.py tests/test_attendance_bulk_browser.py
tests/test_attendance_calculation_stage5.py tests/test_attendance_correction_stage6.py tests/test_approval_routing_phase7_attendance.py tests/test_leave_policy_toggle.py tests/test_attendance_downstream_stage8.py tests/test_canonical_timesheet_ds3.py tests/test_payroll_source_ds5.py tests/test_attendance_payroll_integration.py tests/test_employee_legacy_navigation.py
```

The final feature suite took 127.34 seconds; the broader regression including
legacy browser cases took 992.44 seconds. A separate focused final hours check
passed 4 tests (27 intentionally deselected); those tests overlap the 32 above.
Python compile, JavaScript syntax and scoped `git diff --check` passed.

All mutation used generated fixtures and disposable SQLite/upload/private evidence
directories. Browser verification used localhost with separate signed Employee
and approver fixture sessions. No operational `presensi.db`, real Employee data,
production API or deployment was used. Playwright was installed in the repository
virtual environment; tests used the locally available Chromium browser.

Local run artifacts were retained under ignored `.pytest_cache/bulk-20260915/`:
the final feature JUnit report is `bulk-release-results.xml`, with screenshots
under `bulk-release-check/test_bulk_employee_to_approver0/`.
Desktop, mobile and review screenshots were inspected; visible input/button
bounds are checked against the mobile viewport, not merely document scroll width.

## Proven behavior

- A five-day phone-outage request persists five pending correction rows and no
  Attendance events before approval; identical UUID/body/photo retry adds no rows.
- Approval atomically persists ten correction-source events, five active draft
  calculations and per-day decision histories. Repeated/stale decisions fail.
  Standard Attendance finalization then feeds five Timesheet entries, approved/
  locked Timesheet and locked Overtime into Payroll with source
  `approved_timesheet_and_overtime`.
- A ten-day historical hospitalization request uses one Leave request, accepts a
  supporting image, and affects all ten dates after existing Leave approval.
  The browser separately submits a ten-day sickness range and reads persisted
  pending status after hard refresh.
- Missing-check-in-only preserves an existing checkout and rejects a proposed
  check-in after that checkout on a day shift. Overnight tests cover normal
  22:00–06:00 duty and actual arrival after midnight, with correct event dates,
  business date and duration; reversed event order fails.
- OFF days are excluded. Invalid dates/ranges, missing roster, overlap, invalid/
  oversized/missing photo, lost or changed evidence, stale schedule preview,
  locked Attendance and approved Payroll fail closed.
- Injected failure on day two of creation leaves no rows/history/photo; injected
  day-two approval failure rolls back status, history, events and calculations.
- Tenant/Employee ownership, CSRF, role/permission denial and private evidence
  access are covered. Self-approval and cross-tenant evidence access are denied.
- Default-off routing retains legacy scoped review; configured `admin_direct`
  routes decide through the existing adapter and its permissions. Both APPROVE
  and REJECT complete routing while preserving the distinct source/step decision.
  Employee cancellation invalidates active routing tasks and creates no events.
- Bulk cancellation/resubmission and a per-day decision followed by refreshed
  approval of the remaining pending days retain source history.
- Desktop/mobile submit, photo review, approval, post-reload status and absence
  of duplicate events are proven through real HTTP/browser actions. Legacy
  navigation and shared Attendance/Timesheet/Payroll regression remain green.

## Failures found and resolved

| Finding | Root cause and correction | Final evidence |
|---|---|---|
| Multipart submit returned 403 | Existing CSRF guard reads the form field for multipart requests. Shared bulk fetch now includes the token in FormData. | API and browser pass |
| Final Timesheet initially saw an unfinalized result | Bulk calculation originally supplied account identity unlike the Employee-only finalization path, yielding different calculation keys. Bulk now uses the same canonical Employee input as finalization. | Five-day flow reaches official Payroll |
| Mobile form was clipped | Shared Admin CSS imposes a 700px card minimum. A bulk-scoped override and constrained grid/input widths remove it; Employee page hides Admin navigation. | Mobile bounds assertion and screenshot pass |
| Overnight timestamps could use the wrong calendar day | Business date had been used for every corrected punch. Bulk now derives next-day event timestamps from the overnight schedule and validates chronological order. | 22:00 and 01:00 arrival cases pass |
| Test harness setup/expectation errors | Initial temp parent was absent; an oversized parametrized value generated an excessive test ID; helper lookup and terminal routing status assumptions were incorrect; a test insertion temporarily split a test body. Fixtures/IDs/helper references and assertions were corrected to the established contracts. | Full final suite passes, including source and step rejection assertions |

## Documentation and remaining boundaries

Canonical [Attendance](../../05-MODULES/attendance.md),
[Leave](../../05-MODULES/leave.md) and the
[application map](../../00-CURRENT-APPLICATION-MAP.md) were updated.
The repository-wide documentation validator still reports **six pre-existing
violations** involving Android/mobile metadata and duplicate module authority.
Its result was compared with the same validator reading these changed documents
from `HEAD`; the error sets are identical, with **zero introduced violations**.
The affected baseline paths are:

- `docs/05-MODULES/hris-android-native-phase5.md`;
- `docs/05-MODULES/android-mobile-blueprint.md` (duplicate-authority pair);
- `docs/06-EXECUTION/active-roadmaps/mobile-pilot-release-checklist.md`;
- `docs/07-EVIDENCE/completion-records/integration/MOBILE_ATTENDANCE_PHASE_A5_EXECUTION_RECORD_2026-09-13.md`.

Those files were not changed. Whole-worktree whitespace checking also reports the
pre-existing README trailing blank line; scoped feature checking passes.

This is local implementation evidence. Operator UAT and target persistent private
storage/backup remain deployment acceptance requirements. The private evidence
directory (`instance/private/attendance-bulk`, configurable through
`ATTENDANCE_BULK_EVIDENCE_ROOT`) must be restored together with the database.
The feature does not enable routing policies, change Leave policy/backdate quotas,
automatically reopen locked periods, or deploy the application. Cross-Assignment
Leave and new layered Attendance approval routes remain outside this task.

Next checkpoint: operator UAT on disposable data is safe to perform directly.
Before any production activation, prioritize persistence/backup verification
because a missing evidence file deliberately blocks approval; host changes require
deployment authorization.
