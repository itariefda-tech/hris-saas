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

## Remaining external boundary

Hosted scheduler registration, real device check-in, target notification delivery,
and operator sign-off require explicit target-environment authorization. Local code
and disposable evidence must not be represented as production proof.
