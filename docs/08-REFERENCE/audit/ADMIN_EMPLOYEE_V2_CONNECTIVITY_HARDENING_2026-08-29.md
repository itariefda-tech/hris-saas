---
title: Admin and Employee V2 Connectivity Hardening
document_type: evidence
status: ACTIVE
module: cross-module
last_verified: 2026-08-30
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

The 2026-08-30 local closure additionally proves the interaction in both directions
with two independent browser sessions: Admin Assignment edit reaches Employee V2
after a cache-disabled hard reload, and Employee GPS check-in reaches the Admin
`Pegawai hadir` KPI after refresh.

No production/non-disposable database, credential, or real employee data was changed
by the implementation. The reviewed code was subsequently deployed through the
guarded release path at `main@792bdbf081d7`; deployment evidence is recorded below.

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
| Admin Assignment -> Employee V2 | Admin Edit form -> CSRF/session -> Assignment update -> independent Employee session -> cache-disabled hard reload -> updated job title | Connected and persisted |
| Employee Attendance -> Admin Overview | Employee GPS proof/check-in -> tenant/Employee/Assignment persistence -> independent Admin session -> hard refresh -> `Pegawai hadir` delta | Connected and persisted |
| Platform Owner Overview | Platform Owner role -> explicit global scope -> existing global readers | Preserved |

## Verification

All task-scope and dependency gates are green:

- 2026-08-30 cross-dashboard closure: 79 PASS, 0 FAIL, 0 SKIP across Employee V2,
  assisted account, Admin connectivity, and Attendance/Payroll integration, including
  the real two-session Chromium case;
- focused canonical identity plus Break/Patrol downstream rerun: 4 PASS, 0 FAIL,
  0 SKIP;
- documentation validation: 356 files, zero broken link, duplicate authority/roadmap,
  metadata violation, or stale active reference;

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

- Employee-first Userless Assignment schema is active online after the guarded Phase C
  production cutover; permission-aware operator UAT remains.
- Employee V2 personal Schedule reads the ADR-004 canonical `employee_rosters`
  projection by Employee ID. The legacy `employee_schedules` table remains a supporting
  source and is intentionally not rendered as an operational schedule.
- Employee V2 biometric login, device sync, asset logistics, and document-verification
  workflows are explicitly shown as unavailable. Profile/archive values are labelled
  as data completeness, not verified operational state.
- Two-session operator UAT on the selected browser/device remains pending; use the
  [controlled checklist](../../07-EVIDENCE/regression-reports/20260830-admin-employee-v2-cross-dashboard-local-uat.md).

## Deployment evidence

- Promoted `dev -> main` fast-forward at `792bdbf081d7`.
- Target checkout: `/opt/hris-saas`, clean `main`, server `HEAD=origin/main`.
- Immutable image: `hris-saas-app:792bdbf081d7`.
- Consistent SQLite backup: `/opt/hris-saas-data/backups/presensi-792bdbf081d7-20260830-091954.db`, mode `0600`.
- Local/public HTTP: `200` / `200`.
- Database: `integrity_check=ok`; FK baseline `878` before and after.
- Recent container log scan: no `traceback`, `exception`, `critical`, or `fatal` marker.
- No migration, Assignment cutover, recovery, or production business-data mutation was
  run by normal deployment.

## Next priority

Run the short controlled two-session operator UAT and record sign-off. This is P1 and
safe on a designated non-production/test Employee. After it passes, prioritize
Employee V2 truthfulness: replace static biometric/sync/asset/document claims with
canonical data or explicit unavailable/unverified states.
