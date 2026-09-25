---
title: Roster browser baseline repair — local verification
document_type: evidence
status: COMPLETE_LOCAL
module: shift-work-mode
last_verified: 2026-09-26
verified_against_commit: worktree
code_references:
  - tests/test_daily_roster_bulk_mode.py
  - tests/test_daily_roster_shift_contract.py
  - templates/dashboard/admin_rosters.html
  - static/js/daily_roster_shift_setup.js
---

# Roster browser baseline repair

## Outcome

The Daily Roster Chromium baseline is green again. No Roster writer, schema, permission,
or product behavior changed. The repair aligns the browser scenario with two existing
canonical UI contracts:

- Shift setup is collapsed when Shift options already exist and opens through the
  accessible `Create Shift` button.
- Bulk Employee selection is memory-only and starts empty after reload.

The test now asserts the collapsed state, opens `Create Shift`, and then creates the
Site-scoped shared Shift. After the later reload it explicitly selects eligible Employee
rows before verifying that an Employee-owned Shift makes the shared Shift intersection
invalid; removing that Employee restores a valid preview state.

## Root cause

The scenario predated the collapsed `Create Shift` interaction and continued filling a
hidden field directly. It also depended on checkbox state surviving a hard reload, despite
the documented reload contract clearing the selection. The first mismatch caused the
original timeout; correcting it exposed the second stale assumption. Runtime behavior was
consistent with the canonical Shift/Roster documentation in both cases.

## Verification

All mutation coverage used disposable pytest SQLite fixtures and a local Flask server.

| Gate | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| Exact Chromium baseline | 1 | 0 | 0 |
| Daily bulk + Daily Shift contract regression | 12 | 0 | 0 |
| `git diff --check` | PASS | 0 | 0 |

The combined regression covers Site-scoped Shift creation, Bulk mode, Shift precedence,
preview/apply/replay, CSRF, month guards, atomic failure, reload, desktop/mobile state,
and browser page errors. Production data, deployment, and external systems were not used.
