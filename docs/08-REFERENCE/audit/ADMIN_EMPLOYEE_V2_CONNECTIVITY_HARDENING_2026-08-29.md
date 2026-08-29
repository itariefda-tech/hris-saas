---
title: Admin and Employee V2 Connectivity Hardening
document_type: evidence
status: COMPLETE
module: cross-module
last_verified: 2026-08-29
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - tests/test_admin_employee_v2_connectivity.py
  - tests/test_employee_dashboard_v2.py
  - tests/test_employee_account_phase_k.py
---

# Admin and Employee V2 Connectivity Hardening

## Outcome

Two confirmed blockers from the Admin–Employee V2 connectivity audit are fixed
locally:

1. Admin Overview no longer exposes another tenant's Client, Site, Employee,
   Attendance count, operational alert/summary, audit log, or Calendar widget data.
2. Employee V2 resolves an assisted-account User to an existing Employee-first
   Assignment whose optional `employee_user_id` is null.

No production/non-disposable database, external environment, deployment, credential,
or real employee data was changed.

## Canonical behavior

Admin Overview resolves the authenticated tenant before reading business data.
Platform-global reads remain explicit to Platform Owner. Calendar projections accept
both tenant and optional Client scope.

Employee V2 uses the persisted account link:

```text
users.id
-> employee_account_provisionings.user_id
-> employee_account_provisionings.employee_id
-> assignments.employee_id
-> Employee V2 profile and Assignment context
```

The resolver rejects cross-tenant matches, does not use email as canonical identity,
and does not mutate `assignments.employee_user_id`. The direct User relation remains
only a compatibility path when no canonical provisioning relation exists.

## Traceability

| Flow | Trace | Status |
|---|---|---|
| Admin Overview | Browser/GET `/dashboard/admin/` -> admin guard -> tenant resolver -> scoped Client/Site/Employee/Attendance/alerts/audit/Calendar readers -> SQLite -> Jinja/DOM | Connected and tenant-safe |
| Calendar widgets API | GET `/api/admin/calendar/dashboard/widgets` -> role/add-on guard -> tenant/client scope -> scoped schedule/task/event/alert queries -> JSON | Connected and tenant-safe |
| Employee V2 Assignment | Employee V2 payload -> active Assignment resolver -> provisioning relation -> canonical Employee ID -> Assignment -> profile job title/Site/Client | Connected without Assignment mutation |
| Platform Owner Overview | Platform Owner role -> explicit global scope -> existing global readers | Preserved |

## Verification

All task-scope and dependency gates are green:

- connectivity regression: 3 PASS, including Chromium mobile, no page error, no
  horizontal overflow, and no foreign-tenant labels;
- Employee V2 + assisted account + Assignment identity: 56 PASS;
- selected tenant/RBAC plus Assignment Chromium gate: 8 PASS;
- platform regression excluding seven proven baseline failures: 125 PASS, 0 FAIL,
  7 explicitly deselected;
- syntax and patch validation: `py_compile` and `git diff --check` pass.

The full platform file produced 125 PASS and 7 FAIL. The same seven node IDs failed
unchanged against a clean `git archive HEAD` snapshot, proving they are pre-existing
baseline failures rather than regressions from this implementation:

- `test_shift_workmode_phase2_resolver_requires_roster`;
- `test_shift_workmode_phase3_attendance_readiness_and_snapshot_use_work_plan`;
- `test_shift_workmode_phase5_admin_settings_ui_markers`;
- `test_shift_r1f_site_availability_is_read_only_and_assignment_shift_is_not_written`;
- `test_shift_workmode_phase7b_bulk_copy_import_and_lock_helpers`;
- `test_shift_workmode_phase7b_bulk_ui_markers`;
- `test_single_branch_admin_policy_setup_hides_outsource_fields_and_saves_site_policy`.

Those tests concern stale Shift/Work Mode/Roster fixtures/UI markers and a Policy
assertion outside this task. Their assertions were not weakened and their domains
were not modified.

## Remaining boundaries

- Employee-first Userless Assignment requires the separately controlled Phase C
  database cutover on non-disposable environments.
- Employee V2 personal Schedule still reads legacy `employee_schedules` rather than
  the ADR-004 canonical roster projection.
- Several Employee V2 biometric/sync/asset/document labels remain static or derived
  and must not yet be treated as verified operational state.

## Next priority

The release blocker is the controlled Phase C Assignment identity cutover on the
target non-disposable environment. Prepare backup, preview, recovery ownership,
target smoke, and sign-off, then request explicit approval before migration or
deployment. Until that approval exists, the next safe local UI task is Employee V2
truthfulness: replace static biometric/sync/asset/document claims with canonical data
or explicit unavailable/unverified states.
