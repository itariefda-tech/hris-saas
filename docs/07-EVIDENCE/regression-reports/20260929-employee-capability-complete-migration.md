# Employee Capability: runtime cutover and physical storage migration

Date: 2026-09-29. Classification: EVIDENCE, not a new architecture authority.

## Scope and release boundary

User requested completion of the Policies/Leave Policy migration, including all old
table data and preparation of physical deletion. Implementation and rehearsal use
disposable local databases. This evidence does not certify an online deployment,
live migration, live table deletion, or operator UAT acceptance.

The replacement stores are `employee_capability_attendance_rules` and
`employee_capability_leave_rules`. Every original row is copied, including inactive
and historical configurations and tenants that have not yet enabled facility cutover.
IDs, columns, constraints, indexes and sequence values are preserved. Attendance,
Leave requests, approval facts, roster and payroll are not rewritten. Their existing
domain owners remain in place.

Existing databases MUST undergo the explicit stopped-writer storage migration before
this application starts. Startup intentionally refuses an unmigrated old store.
Storage migration and each tenant's facility cutover are separate operations.
See the [maintenance runbook](../../08-REFERENCE/employee-capability-storage-migration.md).

## Runtime repairs

- V2 attendance method controls now reflect effective Capability, including GPS,
  QR and Selfie, rather than a conflicting owner/old-policy method suggestion.
- Leave choices and submission validation share the Capability resolver after
  cutover; it does not query the preserved old Leave configuration store.
- Home facilities, full-page and partial-page Guard Tour/Patrol guards agree.
  Direct Patrol API calls reject disabled facilities and retain product entitlement.
- New dated Work Plan snapshots use effective Auto Checkout. Existing event
  snapshots remain unchanged; a mistaken compatibility key was corrected.
- Old admin and Client Portal writers remain retired for migrated tenants even
  when the temporary UAT freeze switch is restored. HR Superadmin's old entrypoint
  redirects to Employee Capability; Client Portal's old policy card is hidden.
- All active application SQL and production rehearsal SQL use the replacement
  stores. Historical migration files are retained as history.

## Storage safeguards and rehearsal

The standalone command offers `preflight`, `apply` and `prepare-drop`. It never imports
the Flask application. Apply requires a named existing database, maintenance
confirmation, expected source checksum and a separate matching full-database backup.
The backup's schema, all table contents, sequences and version are compared under
the migration write lock. Unknown SQL consumers and integrity/FK errors block apply.
All copies, indexes, six old-table write guards and the migration marker commit
atomically. Injected failure rolls them back together.

`prepare-drop` checks the original backup digest, unchanged old source, dependencies,
and inclusion of every original row in the new stores. It produces SQL only. The SQL
rechecks inclusion under a write lock before dropping old tables. Rehearsal executed
that SQL only on disposable databases, then booted the actual application and exercised
facility cutover without recreating old tables.

External readers/jobs cannot be proven absent by database-local inspection. Their
inventory, maintenance scheduling, fresh recovery backup and online UAT remain
release requirements before any live deletion.

## Automated verification

Interpreter: `C:/Users/Administrator/.venv-presensi/Scripts/python.exe`.
All mutations used per-test `.tmp` databases; no operational database was tested.
JUnit files below are local ignored artifacts under the implementation worktree.

- `canonical-storage-suite.xml`: 44 PASS, 0 FAIL, 0 SKIP. Capability Phase 1/3/4,
  tenant migration, ON/OFF freeze invariance, direct guards, Leave projection,
  Auto Checkout and initial storage tests.
- `canonical-v2.xml`: 50 PASS, 2 FAIL, 0 SKIP. Both failures were static frontend
  contracts corrected below; all four admin connectivity tests passed.
- `canonical-payroll.xml`: 61 PASS, 1 FAIL, 0 SKIP. Attendance-to-Payroll integration
  contributed 23 PASS and operational workflow 30 PASS/1 FAIL. The one failure is
  the pre-existing orphan-assignment issue described below.
- `final-focused.xml`: 11 PASS, 1 FAIL, 0 SKIP. All nine final storage tests passed,
  including whole-database backup integrity, full application startup, deletion and
  facility cutover. The remaining stale home asset assertion was corrected.
- `final-ui-contracts.xml`: 5 PASS, 0 FAIL, 0 SKIP. Reruns cover both failed V2
  contracts, Phase 9 UI checks and both affected workforce policy baseline cases.
- `final-leave-owner.xml`: 2 PASS, 0 FAIL, 0 SKIP. SQL tracing proves migrated Leave
  does not read either the old or preserved regulation table with the switch ON/OFF.

- `canonical-downstream.xml`: 74 PASS, 0 FAIL, 0 SKIP. Freeze/admin UI, mobile API,
  Leave, legacy navigation, Shift policy resolution, Attendance Calculation,
  Auto Checkout, canonical Payroll source and Break CRUD.
- `physical-browser-drained-rerun.xml`: 2 PASS, 0 FAIL, 0 SKIP in 509.11 seconds.
  Both switch values passed the physical-deletion browser scenario with clean
  worker teardown. Screenshots are in `.tmp/physical-browser-drained-rerun/`.

After deduplicating test case names and applying the final targeted reruns, the
verification above covers **225 PASS, 1 explained pre-existing FAIL, 0 SKIP**.
No unexplained migration failure remains. This is targeted module/downstream
verification, not a run of the entire repository test collection.

JavaScript syntax checks and Python compilation passed. `git diff --check` passed.

Representative local commands (use a fresh disposable `--basetemp` per run):

```powershell
& C:/Users/Administrator/.venv-presensi/Scripts/python.exe -m pytest tests/test_employee_capability_storage.py tests/test_employee_v2_policy_freeze_audit.py tests/test_employee_capability_full_migration.py tests/test_employee_capability_phase1.py tests/test_employee_capability_phase3.py tests/test_employee_capability_phase4.py tests/test_attendance_auto_checkout.py -q --basetemp=.tmp/storage-rehearsal
& C:/Users/Administrator/.venv-presensi/Scripts/python.exe -m pytest tests/test_employee_dashboard_v2.py tests/test_admin_employee_v2_connectivity.py -q --basetemp=.tmp/v2-regression
$env:PYTHONPATH='D:/Github/hris-saas-1/.tmp/uat-browser-tools'
& C:/Users/Administrator/.venv-presensi/Scripts/python.exe -m pytest tests/test_employee_capability_cutover_browser.py -q --basetemp=.tmp/browser-rehearsal
```

The browser uses installed Chrome and real local Flask routes. It checks desktop
1440x1000 and mobile 390x844 for both freeze-switch values after physical table removal:
GPS method/hidden QR panel, readiness response, reload, available annual Leave,
draft save and persistence, Guard Tour direct entry, and no JavaScript page errors.
This is not a real GPS/camera attendance punch, a real-employee test, or online UAT.

## Failures investigated

1. The original audit exposed disagreement between Capability and V2 method/Leave/
   vertical access decisions. These are repaired by the shared effective resolvers
   and covered by the 14 cutover regression cases.
2. New direct-API denial probes initially omitted a JSON body and correctly hit CSRF
   rejection before the capability guard. The probes now send JSON plus the CSRF
   header; security validation was not bypassed.
3. Existing UI assertions expected obsolete title/cache/variable strings. They now
   assert the actual established contract. Windows CRLF size differences are normalized
   to Git's LF source size; budget thresholds were not increased. The existing V2 page
   adapter also exceeded its source budget, so unchanged date-picker/announcement
   widgets moved into the existing page module, with coordinated cache versions.
   A temporal initialization error introduced during that extraction was fixed before
   final browser verification.
4. Earlier browser attempts encountered background-prefetch timeouts and requests
   outliving fixture teardown. The final harness serves concurrent real requests and
   drains its workers before restoring the database fixture. An intermediate test
   indentation/collection error was also fixed. Earlier runs are not claimed as final
   physical-deletion browser certification.
5. `test_operational_orphan_repair_is_idempotent` fails when onboarding repair attempts
   an Assignment for a user without a resolvable canonical Employee. The same test was
   rerun on unchanged `dev` at `758f41c` and failed at `AssignmentService._resolve_identity`
   with the same canonical employee validation error (`capability-baseline-orphan.xml`,
   0 PASS/1 FAIL/0 SKIP). The migration does not modify that repair or identity resolver.
   This is an explained, pre-existing issue outside this migration; its assertion and
   validation were retained. It prevents claiming the entire expanded suite is green.

## Git and operational follow-up

Implementation is isolated from other worktrees. Concurrent Project Workspace commits
`887fd74` and `758f41c` modify `admin_employees.html`, outside this change; they must be
preserved during integration. No force push, reset, broad cleanup, or production
mutation is part of this work.

Priority 1: execute the explicit storage maintenance and online UAT before considering
live table deletion. This release cannot use an ordinary rolling deployment because
old and new application versions use different table names. Deletion remains prepared,
not executed online. The separate orphan-repair defect should be resolved in its owning
Employee/Assignment task without weakening canonical identity validation.
