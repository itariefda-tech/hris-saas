---
title: Reversible Employee policy authoring freeze for online UAT
document_type: evidence
status: LOCAL-VERIFIED-ONLINE-UAT-PENDING
module: employee/work-rules
last_verified: 2026-09-28
verified_against_commit: worktree based on a8440ae
---

# Policies / Leave Policy UAT freeze

The operator explicitly selected freezing old policy authoring while keeping
transaction regulations intact and using Employee Capability for facilities.
Push to dev, promotion to main, and online deployment are authorized for this UAT.

## Implementation and activation

- Set `LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED=0` in the deployment environment.
- Five admin mutations and three Client Portal mutations return HTTP 409 with
  `LEGACY_EMPLOYEE_POLICY_WRITES_DISABLED` after existing access/CSRF guards.
- Policies authoring navigation is hidden/redirected; Client Portal forms show a
  freeze notice; Employee Capability displays the freeze and remains writable.
- Restore `1` and recreate the application container to reopen these endpoints.
- No schema migration, policy deletion, or Attendance/Leave data rewrite is part
  of this change. Regulation reads and internal schema/bootstrap repair remain.
- This switch does not replace tenant cutover. Read-only production preflight
  found tenant 2 already active with 7 capability settings. No new tenant cutover
  is required for that operational tenant; other tenants are not newly migrated.

## Verification

Final coverage: **47 distinct tests passed, 0 unresolved failures, 0 skips**.
The isolated combined run produced 46 passed / 1 failed; the failed assertion
expected `/dashboard/employee` instead of the registered `/dashboard/pegawai`
alias. It now checks `url_for('dashboard_employee')`; focused rerun: 1 passed.

Test files:

- `test_employee_policy_uat_freeze.py` (3 tests, including real Chromium browser)
- `test_employee_capability_full_migration.py`
- `test_employee_capability_phase3.py`
- `test_leave_policy_toggle.py`
- `test_employee_capability_admin_ui.py` (including real Chromium browser)
- `test_break_management_crud.py`
- `test_work_rules_binder_ui.py`
- `test_admin_attendance_policy_labels.py`
- `test_policy_list_table_ui.py`

Assertions prove all 8 blocked writers, unchanged synthetic policy/Attendance
rows, unchanged unauthorized-role behavior, reversible switch, persisted
Capability values after a fresh HTTP read, opposing legacy flags overridden by
Capability after cutover, retained Work Rules pages, mobile Attendance response
contract, and browser notice/stale-form rejection with no JavaScript errors.
Existing static binder assertions were updated to require both cutover and
freeze conditions, not removed.

All mutation tests use disposable SQLite fixtures under the isolated worktree's
`.tmp`. Playwright was installed only under the original repository's ignored
`.tmp/uat-browser-tools`, reusing installed Chromium. Desktop (1440px) and mobile
(390px) screenshots were inspected. At 390px, the admin builder extends past the
visible content area; these checks do not certify full mobile layout usability.
No shared layout/CSS redesign was included in this authoring-freeze release.

Earlier invalid attempts were diagnosed: form test requests lacked the existing
CSRF form field; a new worktree lacked the parent pytest temp directory; and a
concurrent checkout reset removed the in-progress tracked changes. The CSRF
fixture and temp directory were corrected, and the final changes/tests were
recovered to an isolated worktree. No authentication/security assertion was
weakened to obtain passing tests.

Python AST parsing and `git diff --check` passed. Production deployment health,
runtime switch activation, and user-operated online UAT are separate from these
local test results.

## Worktree safety

Initial dev/main and remotes matched `3513580`; the old release worktree had no
unique commits. During implementation, another process reset the working copy,
fast-forwarded dev/main to published `a8440ae`, and left temporary untracked files
in the main worktree. This task recovered on `fix/employee-policy-uat-freeze` in
`D:/Github/hris-saas-policy-uat`, based on `a8440ae`. Those other files and the
other process's changes are preserved. Only explicit UAT files are staged.

## Online UAT handoff

Priority: verify one intended Project/Employee through Employee Capability,
reload the dashboard, and confirm the facility state follows Capability while
old policy forms cannot save. Check Attendance and Leave closure/approval flows
using operator-approved UAT data. This is authorized UAT; permanent policy
deletion remains deferred until the results are accepted.
