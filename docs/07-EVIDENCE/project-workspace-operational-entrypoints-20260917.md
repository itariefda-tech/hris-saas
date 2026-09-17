---
title: Project Workspace Operational Entrypoints Local Verification
document_type: evidence
status: HISTORICAL
module: cross-domain
owner: architecture-ui
last_verified: 2026-09-17
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - templates/dashboard/admin_assignments.html
  - templates/dashboard/admin_policies.html
  - tests/test_project_workspace.py
  - tests/test_assignment_ui_phase_d.py
---

# Local Project Setup Shift and Assignment checkpoint

Scope: Project-specific entrypoints for SITE-owned Shift create/edit/delete and
Assignment bulk create/edit/end/archive. Both reuse canonical forms and mutation
handlers. No schema, business-policy, production deployment, or Git publication.

## Database clone

The live container reported `PRESENSI_DB_PATH=/data/presensi.db`, with the `/data`
mount sourced from `/opt/hris-saas-data`. A read-only source connection and SQLite
online backup API produced the transferred snapshot. The local database was backed
up through the same API before replacement. Both files remain under ignored
`backups/vps-live-clone-20260917T102137Z/`; local runtime uses root `presensi.db`.
Integrity checks returned `ok` and foreign-key checks returned zero violations
before and after replacement. No test mutated this operational clone.

`npm run dev` started the Flask fallback on `http://127.0.0.1:5000` and `/health`
returned HTTP 200. BrowserSync dependencies are absent, so port 3000 is not the
active development entrypoint in this environment.

## Verification boundaries

- All mutation tests use synthetic SQLite fixtures isolated with pytest `tmp_path`.
- HTTP tests cover Project GET context, global entrypoint availability, canonical
  mutations, redirect/reload, foreign tenant denial and sibling Site mismatch.
- Initial legacy deep-link assertion failed because navigation deliberately changed;
  it now asserts the specific Project URL.
- Initial Shift mutation fixture returned HTTP 402 because it lacked an active
  subscription. The test now asserts this rejection, activates a synthetic Enterprise
  subscription through the canonical helper, and exercises the allowed actions.
  No production guard was removed or bypassed.
- Browser UI verification could not run: no browser is connected to the computer-use
  tool, and Playwright is not installed. Desktop/mobile/modal visual acceptance is
  pending manual UAT; this checkpoint is not a full visual or release acceptance.
- Documentation validator reports six pre-existing Android metadata/authority issues.
  An in-memory comparison against HEAD versions of changed documents confirms zero
  additional violations. Those unrelated documents were not changed.

## Automated result

Main targeted run: `tests/test_project_workspace.py` plus the selected Project,
bulk persistence/rollback, filtering, update and pagination cases in
`tests/test_assignment_ui_phase_d.py`: **31 PASS, 0 FAIL, 0 SKIP**, 26 deselected.
The selection used `-k "project or bulk_create_persists or bulk_create_rolls_back or
assignment_list_filters or phase_d_update or default_all"`. Shift-owner and binder
files supplied in that command were deselected and are checked separately below.

Follow-up run: global Shift ownership route, referenced-Shift deletion safety, four
Assignment binder checks, and static Jinja endpoints: **7 PASS**. The repository-wide
orphan-template assertion returned **1 FAIL** for nine pre-existing templates under
`dashboard/attendance_bulk.html` and `dashboard/employees/`. A comparison using HEAD
versions of modified files and excluding new templates produces exactly the same
nine orphans; new missing references=0, new orphans=0. No assertions were weakened.

Combined final runs: **38 PASS, 1 explained pre-existing FAIL, 0 SKIP**. Browser E2E
was not run due to unavailable tooling; it is not included in PASS or SKIP totals.

Python compilation, syntax parsing of nine related Jinja templates, and
`git diff --check` passed. No browser PASS is claimed.

## Follow-up

Header follow-up: coordinates replace address; live-presence counters refresh every
60 seconds using Site-local business dates and permission-scoped read-only queries.
Focused verification: `test_project_presence.py` plus
`test_project_presence_api_uses_site_date_scope_and_permission`: **3 PASS, 0 FAIL,
0 SKIP** on final rerun. The first integration run caught an incorrect off-day column
assumption; the projection now joins the roster's canonical Shift for `is_off_day`.
Synthetic coverage includes duplicate events, checkout, rejected/void/superseded
events, off-day, cancelled roster, approved/pending Leave, cross-Site/tenant data,
timezone date rollover, permission denial, and zero/missing coordinates.
Node checks covered polling success/error, stale-value clearing, hidden-page pause,
duplicate initialization and page cleanup. Browser visual UAT remains manual.

P1: manual UAT of one selected Project: Setup Shift create/edit/reload and Assignment
create/edit/end/reload. Use appropriate non-production data; the locally cloned
operational snapshot is not an automated-test fixture. Remaining PKWT, Position,
Roster, Correction, Work Time and Payroll operational entrypoints remain WIP.
