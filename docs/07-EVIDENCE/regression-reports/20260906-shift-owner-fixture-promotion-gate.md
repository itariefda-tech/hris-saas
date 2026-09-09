---
title: Shift owner fixture promotion gate
document_type: evidence
status: HISTORICAL
module: shift-work-mode
last_verified: 2026-09-06
verified_against_commit: 25ffea1 plus fixture changes in this commit
---

# Shift owner fixture promotion gate

The previous promotion gate reported 49 PASS and 11 setup ERROR because shared
Duty Coverage and R1B fixtures inserted tenant Shifts without explicit ownership.
The runtime trigger correctly rejected these rows. After those two fixtures were
corrected, the focused rerun reported 14 PASS and 3 FAIL: the nested Duty Coverage
candidate helper also inserted ownerless off-day and overnight Shifts.

All three fixture/helper insert paths now set `scope_type=SITE` and the existing
canonical Site ID for the same tenant. The R1B global Shift retains its null tenant
and owner. Runtime code, migrations, database constraints, test assertions, and
business rules were not changed by this fixture repair.

## Completed verification

All database mutations used pytest temporary SQLite fixtures. The browser test
used a local Flask server and synthetic fixture data.

| Gate | PASS | FAIL | ERROR | SKIP |
|---|---:|---:|---:|---:|
| Publication and direct fixture consumers | 26 | 0 | 0 | 0 |
| Chromium Roster Harian smoke | 1 | 0 | 0 | 0 |
| Original promotion regression gate | 60 | 0 | 0 | 0 |

The runs overlap in the five publication tests: 82 distinct tests passed across
the final successful runs. Python AST parsing passed for all three changed test
modules; `git diff --check` passed.

Commands:

```bash
.venv/bin/python -m pytest -q tests/test_roster_publication_p0.py tests/test_duty_coverage_phase1_foundation.py tests/test_duty_coverage_phase2_candidates.py tests/test_shift_employee_canonical_r1b.py --tb=short
.venv/bin/python -m pytest -q tests/test_duty_coverage_phase6_playwright_e2e.py::test_roster_daily_child_workflow_defaults_and_scopes_form_to_list --tb=short -rs
.venv/bin/python -m pytest -q tests/test_admin_attendance_policy_labels.py tests/test_holiday_calendar_crud.py tests/test_roster_readiness_modal_ui.py tests/test_shift_owner_scope.py tests/test_sidebar_collapsed_layout.py tests/test_break_management_crud.py tests/test_leave_policy_toggle.py tests/test_policy_list_table_ui.py tests/test_roster_copy_progress_ui.py tests/test_shift_rotation_routes_rcr3a.py tests/test_roster_publication_p0.py tests/test_shift_policy_resolution_shift3.py --tb=short
```

Coverage includes owner scope validation/migration, tenant and permission guards,
roster authoring/lifecycle, rotation routes, publication/Attendance gating, policy
resolution, Holiday/Break/Leave CRUD, UI contracts, and Roster Harian browser
navigation, form/list placement, and publication modal behavior.

This is a focused local promotion gate, not a full repository suite or production
UAT. Chromium smoke does not prove every scope-selector interaction. No production
data, deployment, or external infrastructure was modified by this verification.
The next checkpoint is operator UAT on disposable development data.
