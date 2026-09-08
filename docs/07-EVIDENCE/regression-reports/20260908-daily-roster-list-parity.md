---
title: Daily roster list parity — local verification
document_type: evidence
module: shift-work-mode
status: COMPLETE_LOCAL
last_verified: 2026-09-08
---

# Daily roster list parity

## Scope and implementation

The daily source-local list now calls the same Jinja table macro as the global
Roster list. Columns, status/lock metadata, Client–Site, Shift times, work-mode
source, row edit/delete controls and publication states share one implementation.
Daily Import opens the existing modal. Bulk exposes Copy, Lock and Delete through
the canonical endpoints with month, Site and optional Employee scope.

The selection controller resolves the menu from `aria-controls`; the old hardcoded
global menu ID broke the daily menu. Empty daily results retain table controls so
selection initialization cannot abort subsequent authoring initialization. The
controller does not initialize on a tab without its action modal. Daily rows still
exclude `rotation_template`; global rows remain cross-source. No domain writer,
schema, migration, permission model or business policy changed.

## Verification environment

All mutation tests use the existing `r1b_db`/Duty Coverage fixtures, disposable
SQLite files under pytest temporary directories, synthetic actors and a local
Flask server. Browser evidence uses Chromium at desktop and 390-pixel mobile widths.
No operational database, employee data, deployment or production resource was used.

## Initial findings and corrections

- Daily menu lookup and empty-table initialization were runtime defects; both were
  corrected in the shared template/controller.
- The legacy daily browser selector matched both Preview Shift and Simpan Roster.
  It now targets the roster authoring form and supplies an explicit fixture date.
- The old Copy response assertion omitted the existing `site_id` redirect parameter;
  the exact response assertion now follows the current endpoint contract.
- The Group browser check now tests the native fieldset disabled property and an
  actual disabled child input, waits for the Project navigation, and checks browser
  errors. The shared selection script skips tabs without the action modal.
- New test setup was corrected to use a persisted actor for publication foreign
  keys, a proper MultiDict, and the exact Site-preserving Copy redirect.

## Results

Final results across the targeted runs: **29 unique PASS, 0 FAIL, 0 SKIP**.
Repeated tests are counted once; the separate legacy global Copy browser test was
not selected in the publication/copy service gate.

| Gate | PASS | FAIL | SKIP |
|---|---:|---:|---:|
| `test_daily_roster_shift_contract.py` | 6 | 0 | 0 |
| `test_roster_copy_progress_ui.py` | 5 | 0 | 0 |
| `test_roster_readiness_modal_ui.py` | 3 | 0 | 0 |
| `test_roster_group_panel_layout.py` | 1 | 0 | 0 |
| `test_daily_roster_list_parity.py` | 2 | 0 | 0 |
| `test_roster_publication_p0.py` + `test_roster_selected_copy.py -k 'not browser'` | 12 | 0 | 0 |

The final parity rerun passed 2/2 after the last template change. It proves identical
rendered daily/global table contents, Import modal opening, mobile overflow, real
Copy/Delete/Lock requests, exact selected-row persistence, reload, Final retention,
CSRF rejection, wrong-Site rejection without deletion, and daily exclusion/global
inclusion of `rotation_template`. The Group rerun passed 1/1; daily authoring and
its guards passed in a 7-PASS rerun (including the repeated Bulk guard).
Publication regression proves schedule/publication and downstream Work Plan evidence
without modifying domain implementation. `git diff --check` passed. Canonical prose,
existing navigation and references remain intact.

## Limits and next checkpoint

This evidence covers local SQLite and synthetic browser flows. Target deployment,
real operator UAT and PostgreSQL behavior are not established. Next: focused manual
UAT of daily/global parity at desktop/mobile widths on development; this is a safe
non-production checkpoint and does not authorize deployment.
