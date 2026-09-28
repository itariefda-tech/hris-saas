# Employee Capability storage maintenance

Status: explicit migration and deletion preparation; no automatic production execution.
The authorized 2026-09-29 production run is recorded in
[maintenance evidence](../07-EVIDENCE/regression-reports/20260929-employee-capability-storage-maintenance.md).
Old production tables remain frozen pending UAT and separate retirement.

This release requires maintenance before startup on an existing database. Do not use
an ordinary rolling deployment: an old binary writes old tables, while the new binary
requires the new store. Stop all web/background/CLI writers for the migration window.

## Target and preservation

- `attendance_policies` becomes `employee_capability_attendance_rules`.
- `leave_policies` becomes `employee_capability_leave_rules`.
- Every tenant, historical/inactive row, ID, date, Shift/Site/Client/Employee scope,
  regulation value, unknown extension column, constraint, index, and sequence is copied.
- Attendance events/calculations, requests, approvals, roster, payroll, and their
  snapshots are not rewritten. Existing policy IDs still identify the copied rule.
- Domain validators/resolvers keep ownership. Storage migration does not itself enable
  facilities or activate tenant cutover markers.

The standalone script imports no Flask application and requires an explicit database
path. `preflight` and `prepare-drop` open the database read-only. `apply` opens an existing
database in read/write mode; it cannot accidentally create a database at a mistyped path.

## Maintenance order

1. Inventory the release/worktrees and stop all writers. Preserve the current image/ref.
   Build the image before downtime. Confirm the public maintenance response before
   stopping writers; reverse-proxy reload acknowledgement may precede the new worker
   accepting requests. Keep public traffic closed until postflight succeeds.
2. Make a consistent SQLite backup with the SQLite backup API (including WAL contents);
   do not copy only the main database file while WAL writers are active. Keep the backup
   outside any directory subject to release cleanup.
3. Run the standalone preflight using the new source, before starting the new app:

   ```text
   python scripts/migrate_employee_capability_storage.py preflight --database <database>
   ```

   Record its `source_checksum`, counts and blockers. Unknown views/triggers/foreign
   keys referring to old tables, integrity errors, or unexplained existing destinations
   block migration. Never bypass these checks.
4. Apply against the same stopped-writer database and matching backup:

   ```text
   python scripts/migrate_employee_capability_storage.py apply --database <database> --backup-path <backup> --expected-checksum <checksum> --confirm-maintenance
   ```

   Apply uses `BEGIN IMMEDIATE`, checks that the backup matches the entire database
   (schema, table contents, sequences and database version), verifies every copied column/row and foreign keys,
   records `employee_capability_storage_migrations`, and commits atomically. Failure
   rolls back destination tables/indexes/triggers/marker together. Old tables remain,
   with insert/update/delete guards rejecting old-binary writes. Repeated apply with
   the same original backup/checksum is idempotent, including after completed retirement.
5. Start the new application. Verify health, employee facilities, Attendance/Leave,
   permission/tenant isolation, and no database errors. Tenant facility cutover still
   uses `employee-capability-migration-preflight` and the backup/checksum-gated
   `employee-capability-migration-apply` CLI. Its source-count keys now name the
   canonical rule tables. Already migrated tenants retain their markers/settings.
6. Run online UAT before deleting the frozen recovery copies.

## Prepare deletion, do not execute automatically

```text
python scripts/migrate_employee_capability_storage.py prepare-drop --database <database> --backup-path <original-backup>
```

The output contains `ready`, checksum, and exact `sql` for review. This command never
drops a table. It verifies the original full-database backup digest, both canonical stores to exist,
the old source to be unchanged, no remaining SQL dependencies, and every original row
to still exist with all values in the canonical store. New canonical rows are allowed.
An edited/deleted original blocks preparation and requires explicit reconciliation;
do not weaken the check or discard the original to make it pass.

Before executing the reviewed SQL, stop writers again, take a fresh full backup,
rerun preparation, and confirm external scripts/jobs have moved to the new names.
The SQL rechecks original-row inclusion under `BEGIN IMMEDIATE` before dropping the
six old-write guards and two old tables. Abort and `ROLLBACK` on any error. Run integrity,
foreign-key, startup, and employee checks afterwards. Application startup never
recreates the retired tables. Database-local checks cannot certify unknown external
read-only consumers; their operational inventory remains a release responsibility.

## Recovery

Before the new application accepts writes, restore the verified full backup and old
image in the stopped-writer window if migration/postflight fails. Do not run an old
binary against frozen tables and assume it is a valid rollback.

After new writes, preserve a fresh backup and reconcile the delta before any restoration;
blindly restoring the pre-migration backup would lose transactions. Do not remove the
new store or disable legacy guards to improvise rollback. Keep both recovery copies
until UAT and deletion preparation are accepted.
