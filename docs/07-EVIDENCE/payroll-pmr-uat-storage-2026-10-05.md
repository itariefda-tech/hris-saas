---
title: PT. PRIMA MAKMUR BITUNG Setup Payroll VPS storage activation
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-05
verified_against_commit: 7cebe91d36c8
code_references:
  - app.py
  - services/payroll_compensation.py
  - services/payroll_setup_configuration.py
  - tests/test_payroll_setup.py
---

# Setup Payroll VPS storage activation

The user explicitly authorized VPS modification to open Setup Payroll UAT for
PT. PRIMA MAKMUR BITUNG, tenant 2, canonical Site 7, period 2026-09
(16 August through 15 September 2026). This checkpoint opens draft storage and
source review; it does not accept component policy, approve tariff, calculate
final payroll, or change employee statutory data or Attendance.

## Readiness correction

The live checkout/image at preflight was `80f886875c69`. Compensation and Setup
tables were absent, database integrity was `ok`, and foreign-key violations were
zero. Approval foundation tables already existed and were preserved.

The private source actually already existed at `/data/payroll-setup/2/7.json`,
mounted from `/opt/hris-saas-data/payroll-setup/2/7.json`. The earlier deployment
checkpoint inspected the application default directory and inferred source absence.
The runtime had `PAYROLL_SETUP_SOURCE_DIR=/data/payroll-setup`, but `create_app()`
did not read that environment variable. The application now maps it to Flask config.
The private file remains excluded from Git and the Docker image.

## Backup, rehearsal and additive migration

With the deployment lock held, SQLite backup API created:

- `/opt/hris-saas-data/backups/presensi-before-payroll-setup-20261005-074239.db`
- `/opt/hris-saas-data/backups/presensi-rehearsal-payroll-setup-20261005-074239.db`

Both are restricted to mode 0600 and retained on the VPS. Rehearsal installed
the canonical Compensation and Setup migrations twice. Existing schema SQL and
all existing table row counts were unchanged, nine new tables were empty,
`total_changes=0`, integrity `ok`, and foreign-key violations zero.

Live apply required the schema to match the verified snapshot. The same canonical
installers created seven Compensation tables and two Setup tables, with no row
inserts or backfill. Existing schema was unchanged, all nine new tables were empty,
`total_changes=0`, integrity `ok`, and foreign-key violations zero. Approval
policies, assignments and approvers were not seeded or migrated.

## Private source and feature activation

The remote 48 tariff records and fingerprint were compared with the reviewed local
extract (also checked against workbook Lookup). Existing source metadata was
preserved. Only `configuration_defaults` was added: period 2026-09, source blanks
inactive, Gross PPh21 recommendation and final non-statutory earning half-up IDR.
These are the user-accepted period draft choices; other periods remain unresolved.

Source backup:
`/opt/hris-saas-data/backups/payroll-source-2-7-before-defaults-20261005-074435.json`.
The source was replaced atomically after an unchanged-content gate, mode 0600.
Result SHA256: `6964b462de817a1dcf8d87b86830de2d27ef7281ee14369449b9d6a26ead28e9`.
The strict source loader accepted the result for tenant 2/Site 7.

The environment was backed up privately at
`/opt/hris-saas-data/backups/hris-env-before-payroll-draft-20261005-074455.env`.
Only `PAYROLL_COMPENSATION_ENABLED=1` was added/updated, atomically; all other keys
and the source directory setting were preserved. Secret values were not emitted.
Production deployment preflight passed all eight gates after this change.

## Release and verification

Application commit `7cebe91d36c8` was published atomically to remote `dev` and
`main` after checking both were ancestors. The dirty foreign main workspace and
in-progress UI edits in the checked-out `dev` worktree were preserved; that local
`dev` checkout was not advanced underneath its uncommitted edits.

`deploy.sh` passed all preflight gates, fast-forwarded the clean server checkout,
built `hris-saas-app:7cebe91d36c8` and created another consistent backup:
`/opt/hris-saas-data/backups/presensi-7cebe91d36c8-20261005-144803.db`.
The container became healthy, integrity was `ok`, and foreign-key violations
remained zero. One connection reset during startup was followed by a successful
health retry; no rollback was required.

Local verification: **53 passed, 0 failed, 0 skipped** across Setup source/identity,
configuration API and storage, Compensation and Payroll browser save/reload tests.
The added regression proves the environment directory is read by `create_app()`
and the GET setup endpoint loads that source. `py_compile` and `git diff --check`
passed. Tests use disposable SQLite and workbook fixtures.

Read-only postflight in the active container confirmed the source environment and
Compensation flag, strict source loading, available storage, the 25-employee cohort
and the expected period defaults. All nine new tables still had zero rows and
the connection performed zero writes. `production_authorized=false` and
`can_calculate_real_gmi=false`. Internal `/healthz` returned ready; unauthenticated
public Payroll returned HTTP 302 to the login flow. This verifies storage/source
readiness, not an authenticated live GET/POST or human approval.

Repository documentation validation still reports **27 pre-existing violations**
(metadata/status and duplicate Android module authority). The validator's initial
new evidence status issue was corrected to the supported `ACTIVE` status while
retaining `document_type: evidence`; the touched documents now have zero violations.
Remaining file findings were compared with committed content and are unchanged.
The global documentation audit is not claimed as passing and unrelated documents
were not modified.

Authenticated live-page save/reload must be checked by the operator through their
own session. No fake live user/session, test payroll row, tariff approval or final
payroll was created. Automated save/reload tests use disposable local fixtures.

Final payroll remains blocked by the [period preflight](payroll-pmr-preflight-2026-10-05.md):
PTKP and verified Finance profiles, BPJS membership/effective status and rules,
accepted component treatment and tariff approval, and final Attendance plus
approved/locked Timesheet and Overtime. The September scheduled payday is not proof
of actual payment or tax recognition.
