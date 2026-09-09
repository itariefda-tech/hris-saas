---
title: Roster Group Panel Layout Verification
document_type: evidence
status: HISTORICAL
module: shift-work-mode
last_verified: 2026-09-06
verified_against_commit: 25ffea1
supersedes: []
code_references:
  - templates/dashboard/admin_rosters.html
  - tests/test_roster_group_panel_layout.py
---

# Roster Group panel layout — 2026-09-06

Scope: presentation only, on the existing dirty `dev` worktree. Existing setup/generator changes were preserved. No database outside disposable pytest fixtures was used.

Removed the introductory labels, moved scheduled-change/history buttons into the setup card header, and placed the batch limit beside Generate Roster. Corrected two closing div tags outside a disabled template-modal conditional: those tags prematurely closed the padded binder containers.

Verification:
- `tests/test_roster_group_panel_layout.py`: final rerun 1 PASS, 0 FAIL, 0 SKIP. Chromium at 1440 and 390 pixels proves card containment/padding, both modal open/close actions, horizontal overflow bounds, and reload. Initial assertions raced CSS visibility transitions; explicit visibility waits fixed the test synchronization.
- `tests/test_roster_group_setup.py`: 4 PASS, 1 FAIL, 0 SKIP. Existing browser test selects disabled Site before Client and expects the former client text field; current local form requires the Client dropdown first. Outside this layout change.
- `tests/test_shift_rotation_ui_rcr3b.py`: 1 PASS, 3 FAIL, 0 SKIP. Existing tests expect the template-create modal/form disabled by the pre-existing local `{% if false %}` block, including its legacy browser wizard. Presentation assertions for removed introductory copy were updated; the broader legacy flow was not rewritten.
- `git diff --check`: PASS.

The broader module suite is not green. Next priority: reconcile existing UI tests with the in-progress setup flow before module release. Manual visual review of this layout is safe locally. No deployment or commit of mixed existing changes was performed.

## Follow-up: unified form with Company Profile field layout

User requested removal of the three numbered/wrapped form parts. The setup now uses one borderless fieldset inside the existing card, retaining the existing JavaScript busy-state disabling behavior. Main fields follow Company Profile's two-column grid, 12px grid gap, 6px label gap, and input inset; mobile uses one column and full-width inputs.

Focused Chromium rerun: `tests/test_roster_group_panel_layout.py` — 1 PASS, 0 FAIL, 0 SKIP (72.67s). Proves a single borderless fieldset without step legends, desktop/mobile alignment, Client-to-Site selection, dynamic pattern addition, panel padding, both modal buttons, reload, and no horizontal overflow. `git diff --check` passed. Prior broader-suite gaps above remain; this presentation-only follow-up does not claim module-wide regression closure. Safe next step: local visual UAT.

## Follow-up: restore daily roster field styling and five columns

The user superseded the Company Profile field preference. Setup fields now reuse `roster-form-grid roster-daily-form-grid` directly: five desktop columns, two below 980px, one below 640px, and full-width controls without Company Profile inset. The single borderless fieldset remains.

Focused Chromium rerun: 1 PASS, 0 FAIL, 0 SKIP (50.13s). Includes five-column computed layout, full-width field alignment, mobile stacking, Client/Site selection, pattern addition, modal actions, reload, and overflow checks. `git diff --check` passed. Prior broader module test gaps remain unchanged. Safe next step: local visual review.

## Push/promotion checkpoint

User explicitly requested all local changes be pushed to dev and promoted to main, then directed short verification rather than extending the suite. The restored Template modal and Setup-to-Generate selection are included. Browser tests now follow the combined setup and Crew selector; compatibility transfer preparation uses retained authenticated HTTP endpoints.

Executed checks:
- Focused suite: 19 PASS, 1 FAIL, 0 SKIP. Failure was obsolete `Jadwal pada Tanggal Mulai` server-rendered copy assertion; updated to current setup controls.
- Regression suite: 27 PASS, 5 FAIL, 0 SKIP. Two old Template selector browser failures were corrected. Remaining failures: one obsolete child-tabs assertion and two downstream fixture failures inserting Shift without the required owner scope.
- Targeted rerun: 4 PASS, 1 FAIL, 0 SKIP. The focused read-model test and all three RCR3C tests pass; downstream transfer fixture still fails before exercising the changed flow.
- JavaScript syntax checks and `git diff --check`: PASS.

No full-suite green claim: three unique known broader-suite failures remain (one UI assertion and two fixture failures). Promotion proceeds under the user's explicit instruction to publish all changes with limited testing. Follow-up priority: align old downstream Shift fixtures with canonical ownership and update the stale child-tab expectation. No deployment or production database mutation was requested or executed.

## Remove optional setup name and end-date fields

Removed Nama Pola and the shared optional Tanggal Selesai from the setup form and JavaScript payload. Existing server defaults generate `<Site> — Rotasi` and an open-ended setup. Per-member dates and the existing API contract remain available; Assignment containment is unchanged. The main row now has five fields.

Focused verification: setup Preview/Save/reload plus layout/modal desktop/mobile tests — 2 PASS, 0 FAIL, 0 SKIP (95.47s). The browser test verifies persisted automatic name and NULL setup end date, zero roster writes on setup save, and input-change preview invalidation. Node syntax and `git diff --check` passed. Prior unrelated regression gaps above remain separate.
