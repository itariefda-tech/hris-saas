---
title: Roster Publication P2 Operational Evidence
document_type: evidence
status: HISTORICAL
module: shift-work-mode
last_verified: 2026-08-27
verified_against_commit: worktree
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code,
> schema, migrations, and tests.

# Roster Publication P2 Operational Evidence

## Scope

Local disposable verification for notification/alert, Attendance publication-key
provenance, and coverage/gap per site. No production database, external scheduler,
physical device, or synthetic production Attendance was used.

## Proven behavior

- canonical Attendance event persists `roster_publication_key` from Work Plan;
- verifier distinguishes waiting, evidenced, mismatch, and missing publication;
- off-day contributes zero expected Attendance employee-day;
- a publication finalized across all sites resolves only through the requested
  site's Roster items;
- the dated monitor creates one in-app alert for a stable mismatch fingerprint and
  creates no duplicate on replay;
- Finalisasi renders per-site published days, evidenced/expected employee-days,
  gaps, and mismatch count;
- Roster remains the schedule owner and no verifier/dashboard path creates an
  Attendance event.

## Automated verification

Command:

```bash
PYTHONPATH=. .venv/bin/pytest -q \
  tests/test_roster_publication_p0.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_rotation_downstream_rcr4b.py \
  tests/test_duty_coverage_phase7_recovery.py \
  tests/test_attendance_payroll_playwright_e2e.py \
  tests/test_admin_timesheet_overtime_ui.py
```

Result: **32 PASS, 0 FAIL, 0 SKIP** in 279.69 seconds.

Additional syntax gate: `.venv/bin/python -m py_compile app.py` — PASS.

## Target rollout and UAT

Release `main@2a2cb24` was deployed through `deploy.sh` after a consistent SQLite
backup. The deploy gate reported HTTP health success, `integrity=ok`, and the same
878 pre-existing foreign-key violations before and after startup.

Target evidence:

- publication schema and `attendance_events.roster_publication_key` are present;
- one active publication contains 960 immutable items for the September window;
- the 10-minute systemd monitor is enabled/active and its first run exited `0`;
- authorized Admin login, Finalisasi coverage dashboard, publication detail, and
  CSV export passed against the public URL;
- authorized Owner login and console passed, while the tenant Roster route returned
  `403` as designed;
- credential drift was repaired only after explicit authorization: a consistent
  backup preceded one bounded `hr_superadmin` alignment, six old sessions were
  revoked, and one audit event was recorded;
- post-UAT database integrity remains `ok`, FK baseline remains 878, publication
  count remains one, item count remains 960, and Attendance event count remains zero.

## Remaining external boundary

The verifier returns `WAITING_ATTENDANCE` for the published workday because no real
Attendance event exists. A physical-device Employee check-in and PIC site sign-off
remain necessary; no synthetic event was created to close this evidence gap.
