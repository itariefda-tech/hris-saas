---
title: Daily Roster list context regression
document_type: evidence
status: HISTORICAL
module: shift-work-mode
last_verified: 2026-09-08
---

# Daily Roster list context

UAT reported a successful save followed by missing daily-list rows. Read-only VPS
checks at release `069655d` confirmed three persisted manual September rosters,
valid User joins, and consistent tenant/Site/Assignment scope. The initial missing
User-join hypothesis was rejected. No operational data was copied or modified.

Local navigation defects were established:

- Save appended an Employee filter even though Daily Roster only exposes Project
  and month filters. A synthetic HTTP regression proved another Employee's roster
  was omitted from that page.
- The Daily Roster binder link dropped the selected Site, so returning from the
  global list required selecting Project again before rows could render.
- The existing Bulk browser test initially stopped at an ambiguous submit
  selector (Shift Setup versus Roster Preview). Scoping the selector to the roster
  form exposed a further defect: successful Bulk Apply discarded mode/batch
  context. The redirect now preserves both; error redirects also retain Site.

The daily route now ignores legacy Employee query filters, daily Save omits that
filter, and the binder link preserves Site/month. The global list retains its
explicit Employee filter. No schedule writer, schema, publication policy, or
Attendance/Payroll authority was changed.

## Verification

All mutating tests use disposable temporary SQLite fixtures. The new HTTP
regression failed before the fix and passed afterward. Existing focused tests
passed 8/8. The combined gate ran:

```sh
.venv/bin/python -m pytest -q tests/test_daily_roster_shift_contract.py tests/test_daily_roster_list_parity.py tests/test_daily_roster_bulk_mode.py tests/test_roster_publication_p0.py tests/test_payroll_source_ds5.py
```

Initial result: 22 PASS, 1 FAIL, 0 SKIP (ambiguous Bulk test selector). The first
targeted rerun exposed the lost Bulk context described above. After the redirect
fix, the entire `tests/test_daily_roster_bulk_mode.py` rerun was 5 PASS, 0 FAIL,
0 SKIP. Final scope: 23 unique tests PASS, zero unresolved failures, zero skips.
No assertions were removed or weakened. Publication atomicity/idempotency,
Attendance gating, disposable migration rehearsal, and locked Timesheet/Overtime
Payroll source guards passed in the combined run.

The browser regression additionally checks Save, global-list navigation, return
to Daily Roster, hard reload, retained Project, and visible persisted row before
continuing existing Edit/mobile checks.

Syntax, `git diff --check`, and canonical module-document links passed. Local
`npm run dev` returned HTTP 200 through Flask and BrowserSync.

## Limits

Exact operator UAT reproduction still requires the reported Project/month and
navigation sequence. These tests prove the two identified visibility defects;
they do not establish a live deployment or operator acceptance. VPS access was
diagnostic only; no deployment, migration, or data repair was performed.
