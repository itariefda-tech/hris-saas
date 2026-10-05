---
title: Setup Payroll employee earnings correction
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-05
verified_against_commit: c958aee21388925b6318d499f2d4e9d5f719f64e
code_references:
  - services/payroll_compensation.py
  - services/payroll_setup_configuration.py
  - services/approval_routing/compensation.py
  - static/js/payroll_setup_configuration.js
  - templates/dashboard/_payroll_design.html
  - scripts/payroll/install_employee_setup.py
  - tests/test_payroll_employee_setup.py
---

# Employee earnings correction

The owner corrected the model: Payroll earnings belong to each employee; Position
is an optional variable for position allowance. This supersedes the earlier Setup
UI that mapped a workbook role to one rate for every employee in that Position.

## Implemented and deployed

- Setup chooses an exact employee from effective dated Assignment on the selected
  canonical Site and period, including ended historical assignments. Employees with
  ambiguous assignments are blocked for review. Missing Position alone does not
  prevent individual base salary; an active position allowance requires Position.
- New nominal values remain empty until explicitly entered or the operator chooses
  to apply workbook reference values to the selected employee. This is an explicit
  individual draft action, not a shared role salary master or approval.
- Compensation adds `EMPLOYEE_RATE`, independent of a Site/Position salary baseline.
  Monetary values remain owned by Compensation, with sealed material, revision,
  retry, permission and approval controls. It uses the existing Compensation rate
  approval type/adapter, not an alternative approval engine. Policy metadata remains
  PROPOSED and no real approval is performed by Setup.
- Setup stores immutable employee links. Two employees in the same Position and
  workbook rate key can have distinct earnings, revisions and participation.
  Saving another employee merges the period version instead of overwriting the first.
- Legacy Position links and Employee exceptions remain available for compatibility
  and history. They are never promoted automatically to individual salary. Review
  explicitly identifies missing individual configuration for each participant.
- `resolve(..., rate_scope='EMPLOYEE')` requires approved individual rates, without
  fallback to role salary. Scope `LEGACY_POSITION` remains the compatibility default
  for existing callers. Resolution never authorizes final payroll calculation.

## Migration and rollout boundary

Versioned SQL files retain the old migrations. The explicit Compensation installer
rebuilds only the record table transactionally to widen its type constraint and
permit missing Position for employee rates. It preserves every record ID and all
old rows, referencing revisions/lines/approvals, custom record triggers/indexes,
and restores FK/alter pragmas on success or failure. Known legacy table definition
is checked before rebuild; unknown drift fails closed. Setup adds an employee-link
table with immutable/scope triggers and no backfill of Position links.

`scripts/payroll/install_employee_setup.py --database <verified-target> --backup
<new-private-path>` creates exclusive private backup and rehearsal files and runs
the canonical installers twice on the copy. Target is read-only by default. The
explicit `--apply` path requires the unchanged schema gate, rechecks integrity,
runs the same installers, and compares all original table row digests. No source
employees, rates, approvals, Attendance or payroll results are seeded. Backups
remain available; no automatic destructive restore is performed.

Code commit `c958aee` was atomically published to dev/main and deployed as
`hris-saas-app:c958aee21388`. The deploy gates and consistent database backup passed.
The explicit VPS rehearsal and live upgrade each preserved all **223 original
tables**, with integrity `ok` and zero foreign-key violations. The application was
stopped briefly for the live row-preservation comparison and restarted successfully.
Recovery files are retained privately under `/opt/hris-saas-data/backups/`:
`presensi-before-employee-c958aee-20261005.db` and its `.rehearsal` copy, plus the
separate rehearsal and deploy backups. No employee data, tariff approvals, time
approvals or payroll results were created. Runtime is healthy and public health
reports ready. Read-only postflight confirms employee storage available, 25 dated
participants, zero Compensation/Setup records and unchanged private source SHA.
Authenticated operator save/reload on real data remains manual UAT; local browser
verification uses disposable fixtures.

## Verification

Source/configuration/identity: 43 cases passed in the combined run before a later
migration mismatch stopped that run (60 passed, 1 failed). That mismatch came from
changing trigger definitions while the test process still held the prior installer
in memory. The stable Compensation/employee/browser package then passed **23 tests,
0 failed, 0 skipped**. The standalone final migration check passed, and post-merge
Payroll browser/readiness smoke passed **8 tests, 0 failed, 0 skipped**.
Project scope regression passed **33 tests, 0 failed, 0 skipped**. The three
main groups cover 99 passing cases; the extra eight smoke cases overlap. Earlier browser
verification passed both cases (save/reload, two employees, retry, desktop/mobile,
dark/light, failed storage and other-Project scope). A template encoding defect
introduced during editing was found by browser testing and fixed; test fixtures
were also corrected to provide distinct employee phone and linked user/Assignment.

Focused tests exercise independent earnings at the same Position, invalid employee
and compensation links, legacy history remaining incomplete, individual approved
resolution without baseline, denied legacy fallback, missing Position versus active
position allowance, approved legacy material preservation, rollback on denied DDL,
idempotent installation, and rehearsal CLI not mutating its target.

Statutory membership/PTKP verification, component acceptance, approved time and the
new GMI calculation/run lifecycle remain separate gates before final net pay.
