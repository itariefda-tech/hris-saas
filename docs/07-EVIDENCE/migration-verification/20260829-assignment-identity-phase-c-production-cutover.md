---
title: Assignment Identity Phase C Production Cutover
document_type: evidence
status: ACTIVE
module: assignment
concern: assignment-canonical-employee-identity-production-cutover
environment: production
verified_at: 2026-08-29
release_commit: 820a6ae0d8c6
canonical_references:
  - ../../05-MODULES/assignment.md
  - ../../04-DECISIONS/ADR-003-assignment-separate-dated-domain.md
code_references:
  - ../../../services/assignment_identity_migration.py
  - ../../../scripts/assignment_identity_phase_c_cutover.py
  - ../../../tests/test_assignment_identity_phase_c.py
---

# Assignment Identity Phase C Production Cutover

This record is operational evidence. Assignment ownership remains canonical in the
Assignment module document and ADR-003.

## Authorization and release

- Explicit non-disposable migration and deployment authorization was received on
  2026-08-29.
- Connectivity/guard release: `e66809e0f49e`.
- Backup-ownership hotfix and final runtime: `820a6ae0d8c6`.
- Final immutable image: `hris-saas-app:820a6ae0d8c6`.
- `origin/main`, server checkout, and container image matched during final deploy.

## Target preview

The production database was opened read-only before any migration. The preview found:

- SQLite integrity: `ok`;
- Assignment: 35 total, 35 canonical, 0 backfill, 0 ambiguous, 0 unresolved;
- pending Assignment: 0;
- Phase C blocker: 0;
- Assignment foreign-key violation: 0;
- historical global foreign-key violation: 878;
- source checksum:
  `b907d89c3698e88b62c52b4c6a7cf667761154b81124764062966bf6f2cb566f`;
- historical FK fingerprint:
  `6a38db6d43f5b31b3e2fbe11c4dd8a2fc5bae9da4a48c0171487b6498d7d8ffb`.

The 878 historical violations belong to 12 Employee-child groups. None belongs to or
references the Assignment table. This cutover did not repair, delete, suppress, or
reinterpret those rows. The explicit migration mode required the exact baseline set
to remain unchanged and would roll back on any introduced or removed violation.

## Rehearsal and recovery

The deploy backup was copied to a server-side disposable rehearsal database. Guarded
apply on that copy proved:

- schema changed to mandatory `employee_id` and `tenant_id` plus optional
  `employee_user_id`;
- Phase C tenant and overlap triggers became active;
- Assignment remained 35 and every recorded operational table count stayed unchanged;
- integrity remained `ok`;
- FK count remained 878 and the exact fingerprint stayed identical;
- the rehearsal backup retained the old schema and passed integrity/preview checks.

Production apply created a dedicated pre-cutover backup:

```text
/opt/hris-saas-data/backups/presensi-pre-assignment-phase-c-e66809e0f49e-20260829-190844.db
```

Backup evidence:

- mode: `0600`;
- owner/group: aligned to the live database owner/group;
- integrity: `ok`;
- old schema verified (`employee_user_id` mandatory, Employee/Tenant optional);
- Assignment: 35;
- FK baseline: 878;
- SHA-256:
  `20bc5e623f9281905f5a830da50028e7686dde206ab440a2f9800e3bf6fa9603`.

The first container-created backup correctly had mode `0600`, but its host ownership
was `root:root`. This did not affect backup validity or migration, but it prevented the
deployment operator from recomputing SHA directly. Ownership was corrected to match
the live database, SHA was reverified, and hotfix `820a6ae0d8c6` now preserves source
database UID/GID automatically. Restore was not required and was not executed.

## Production apply

The cutover acquired the shared deploy lock, stopped the application, repeated the
read-only preview without a writer race, verified the expected checksum, created the
dedicated backup, and ran one atomic transaction.

Result:

- status: `APPLIED`;
- Assignment before/after: 35 / 35;
- backfill: 0 Assignment / 0 pending;
- global FK before/after: 878 / 878;
- exact FK baseline preserved: true;
- integrity before/after: `ok` / `ok`;
- operational row counts unchanged;
- application restarted healthy.

## Final postflight

- live Phase C preview: ready and already applied;
- `assignments.employee_id`: `NOT NULL`;
- `assignments.tenant_id`: `NOT NULL`;
- `assignments.employee_user_id`: nullable;
- Assignment blocker/FK violation: 0 / 0;
- local HTTP: 200;
- public HTTP: 200;
- unauthenticated Admin boundary: 302;
- unauthenticated Employee V2 API boundary: 403;
- recent traceback/exception/critical/fatal markers: 0;
- final deploy backup also passed integrity with unchanged FK baseline 878.

Local release verification before deployment was 85 PASS, 0 FAIL, 0 SKIP in one run,
covering Phase C migration/backup/recovery, Assignment UI/downstream, Employee V2,
assisted account, tenant isolation, Chromium, and deploy contract. The focused
backup-ownership regression then passed 9/9.

## Remaining boundaries

- A permission-aware operator should still create/list/reload one Employee-without-User
  Assignment during controlled UAT; automated and schema evidence are complete.
- The 878 historical Employee-child violations require a separate bounded data-quality
  inventory and remediation plan. They are not an Assignment Phase C blocker anymore
  and must not be bulk-corrected without independent review and recovery approval.
- Employee V2 static biometric/sync/asset/document states and legacy personal schedule
  projection remain UI truthfulness concerns.
