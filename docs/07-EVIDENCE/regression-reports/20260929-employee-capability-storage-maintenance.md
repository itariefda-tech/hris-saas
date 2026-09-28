# Employee Capability production storage maintenance

Date: 2026-09-29. Classification: EVIDENCE.

## Outcome

Authorized maintenance completed on `/opt/hris-saas-data/presensi.db`.
Production runs `hris-saas-app:3a65870252cd`, promoted from `dev` to `main`
without force push or changes to other local worktrees. The previous running image
was `hris-saas-app:2e797fadacbd`; newer Project Workspace commits were preserved.

Maintenance execution: **01:12:24–01:13:31 WIB**, 67 seconds including setup and
postflight. The public maintenance gate was confirmed HTTP 503 at 01:12:26 WIB.
Public service was restored after database and application verification.

- All 4 `attendance_policies` rows were copied to `employee_capability_attendance_rules`.
- All 2 `leave_policies` rows were copied to `employee_capability_leave_rules`.
- Old tables remain intact, protected by 6 insert/update/delete retirement guards.
- `prepare-drop` passed and produced guarded SQL preparation; no table was dropped.
- Tenant facility markers were preserved: tenant 2 remains active with 7 settings
  and 64 values. Storage maintenance did not activate other tenant facility cutovers.
- `LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED=0` remains unchanged.

## Execution and recovery controls

The immutable image was built before downtime. Production secret/cookie/debug/seed/
storage/database preflight passed without printing secret values. Writer inventory
identified the application container and the Roster publication monitor timer;
the timer/service and application were stopped during migration. No open database
handle remained before the backup and migration.

A temporary HTTP 503 gate isolated public requests. The original Nginx configuration
was preserved, syntax-checked and restored byte-for-byte after postflight. The timer
was reactivated and verified active. The old stopped container remains available as
`hris-saas-precap-20260929-3a65870252cd`, alongside its original image.

The full SQLite backup used the backup API and passed integrity/FK checks. Apply
verified its full-database digest under a write lock before copying tables atomically.
Fingerprints for 26 Attendance, Leave, roster, approval, Payroll, Timesheet, Overtime
and Employee Capability tables were identical before migration, after migration and
after application startup. No transaction facts or existing Capability settings changed.

Automatic recovery was limited to the closed-public-access phase. After public traffic
was reopened, restoring an old database would require preserving/reconciling subsequent
writes; an old image alone is not a valid rollback against the new storage layout.

## Verification and issues resolved

- Local storage regression rerun: **9 PASS, 0 FAIL, 0 SKIP**, including CLI execution
  with Python `-S` (no site packages), backups, rollback, parity and deletion rehearsal.
- Production `PRAGMA integrity_check`: **ok**; foreign-key violations: **0**.
- Application container: **healthy**.
- Local `/healthz`, public `/healthz` and public login page: **HTTP 200**.
- Served V2 page-module JavaScript matched the deployed source byte-for-byte.
- Postflight log counts: **0** `Traceback`, `OperationalError`, `no such table`, `[ERROR]`.
- Prepared deletion checks passed; 26 preserved-table fingerprints matched.

Host preflight initially found that importing `services` loaded application dependencies
(`defusedxml`) absent from host Python. Commit `3a65870` loads the standalone storage
module directly; no host package was installed. The CLI regression now runs with `-S`.

The first public-gate probe raced Nginx's asynchronous reload and safely aborted before
stopping writers, taking the migration backup or changing the database. The original
configuration was restored and the old application remained healthy. The retry waited
for a confirmed 503 before proceeding. A connection reset on the first new-container
health probe was transient during startup; the subsequent health and independent
postflight checks passed.

The prior local V2/downstream campaign remains documented in
[complete migration evidence](20260929-employee-capability-complete-migration.md):
225 unique cases passed, 1 independently confirmed pre-existing orphan-assignment
failure, 0 skips. That unrelated identity-repair defect was not changed here.
Production checks were non-mutating operational smoke checks after maintenance;
authenticated employee browser UAT remains the operator's next checkpoint.

## Server recovery and evidence locations

- Backup: `/opt/hris-saas-data/backups/presensi-before-capability-storage-20260929-3a65870252cd.db`.
- Evidence directory: `/opt/hris-saas-data/maintenance/capability-storage-20260929-3a65870252cd-r2/`.
- Metadata: `preflight.json`, `apply.json`, `independent-postflight.json`.
- Preservation: `facts-before.json`, `facts-after-migration.json`, `facts-after-startup.json`.
- Deletion preparation: `prepared-drop.json` (contains the exact guarded SQL).

These artifacts remain on the server with restrictive permissions. No database or
employee data was downloaded or committed to Git.

## Next checkpoint

Priority 1: operator UAT on the online Employee V2 dashboard (method selection,
Leave draft/reload, Guard Tour/Patrol access and disabled-facility enforcement).
This is safe to begin now. Live physical deletion remains a separate accepted
maintenance step after UAT and external-consumer verification, following the
[storage runbook](../../08-REFERENCE/employee-capability-storage-migration.md).
