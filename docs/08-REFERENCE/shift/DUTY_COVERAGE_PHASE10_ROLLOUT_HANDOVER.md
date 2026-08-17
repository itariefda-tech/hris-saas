---
title: Duty Coverage Phase 10 Controlled Rollout and Handover
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage
owner: scheduling
last_verified: 2026-08-17
verified_against_commit: worktree
code_references:
  - app.py
  - services/duty_coverage.py
  - tests/test_duty_coverage_phase10_rollout.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE9_OPERATOR_RUNBOOK.md
---

# Duty Coverage — Phase 10 Controlled Rollout dan Handover

Execution date: 2026-08-17
Authorized target: tenant `19`, local development SQLite
Authorization: user instruction approving Phase 10 and tenant 19
Decision: local controlled rollout complete; external go-live remains on hold

## 1. Scope and Safety Boundary

The active tenant 19 database was used only for read-only preflight/smoke,
tenant-scoped notification-worker inspection, and native backup/restore proof. No
synthetic Employee, Assignment, Leave, Roster, Attendance, Timesheet, Payroll, or
Duty Coverage case was inserted into the active database.

Planned and emergency mutations ran against disposable databases whose canonical
tenant ID was explicitly `19`. This preserves target identity and schema behavior
without leaving immutable synthetic case/event history in the active tenant.

This evidence does not identify the local environment as staging or production and
does not authorize hosted deployment.

## 2. Active Tenant 19 Preflight

| Check | Result |
| --- | --- |
| Tenant | `19`, active |
| Site | one active site (`20`) |
| Operator availability | one active HR Superadmin |
| Global switch | `DUTY_COVERAGE_ENABLED=1` |
| Tenant entitlement | `independent_feature_duty_coverage=true` |
| Effective feature state | enabled, package-independent |
| Workspace | HTTP 200, `Koordinasi Penggantian` visible |
| Operations endpoint | HTTP 200, tenant scope `19` |
| Cases/events/outbox/rosters | `0 / 0 / 0 / 0` before and after rehearsal |
| Metrics/alerts | zero cases, failures, inconsistencies, overdue reviews, and alerts |
| Database integrity/FK | `ok` / zero findings |

The tenant has no current roster data, so a real operational replacement cannot be
created without manufacturing business records. The approved safe path is the
tenant-19 disposable pilot below.

## 3. Native Backup and Restore

The pre-pilot SQLite online backup is retained locally and gitignored:

```text
backups/presensi_duty_coverage_phase10_tenant19_pre_pilot_20260817.sqlite3
SHA-256: a1d70c254793391bcf9f851a8946998dba3d5921d67c62756f48d064bcb36511
```

The backup opened with integrity `ok`. A native restore to a separate temporary
SQLite database also returned integrity `ok`, zero foreign-key errors, tenant 19
present, and exact parity of zero case/event/outbox/roster rows. The temporary
restore was deleted after verification; the pre-pilot backup remains available.

The Phase 9 migration rehearsal was also executed against the active target source
through a disposable copy: migration applied twice, required objects present,
integrity `ok`, foreign-key errors zero, restore integrity `ok`, and tenant counts
equal. This remains SQLite-local evidence, not PostgreSQL proof.

## 4. Planned Pilot — Disposable Tenant 19

The planned flow proved:

1. approved Leave, candidate selection/consent/approval, and freshness validation;
2. kill switch blocks Apply with `coverage_feature_disabled` while history remains
   readable;
3. a different tenant receives 404 for the case;
4. Apply writes one canonical replacement roster and reaches `APPLIED`;
5. in-app notification intent reaches `delivered`;
6. operations metrics and exact audit reconstruction are available;
7. safe recovery closes the case and returns tenant roster count to its exact
   pre-apply value.

## 5. Emergency Pilot — Disposable Tenant 19

The emergency flow proved:

1. controlled locked off-day override retains the exact lock and reaches
   `REVIEW_PENDING`;
2. a different manager reviews and rejects the emergency evidence;
3. metrics report one emergency, zero overdue review, and no inconsistent apply;
4. notification intents reach `delivered`;
5. recovery reaches `CLOSED` and restores the complete locked off-day row exactly;
6. immutable events include `EMERGENCY_APPLIED`, `REVIEW_COMPLETED`, and
   `RECOVERY_COMPLETED`.

## 6. Target Kill Switch and Worker Smoke

With the global switch simulated off against the target-local database:

- history/workspace remained HTTP 200;
- operations remained HTTP 200;
- create mutation returned HTTP 404 `coverage_feature_disabled`;
- the persisted tenant entitlement was not changed.

The tenant-scoped notification command selected zero due rows and reported zero
delivered, failed, exhausted, or stale-recovered rows. A recurring hosted scheduler
is not configured by this local run.

## 7. Automated Verification

```text
Phase 10 tenant-19 rollout tests:              2 PASS, 0 FAIL, 0 SKIP in 11.47s
Duty Coverage Phase 1–10 non-browser:         57 PASS, 0 FAIL, 0 SKIP in 289.44s
Duty Coverage Chromium matrix:                 5 PASS, 0 FAIL, 0 SKIP in 201.66s
Attendance/Timesheet/Overtime/Payroll/Rotation:58 PASS, 0 FAIL, 0 SKIP in 233.77s
Python and JavaScript syntax / diff checks:    PASS
Active DB and native restore integrity/FK:     ok / zero findings
```

The repository documentation validator still reports five pre-existing Employee
Import evidence records with invalid `COMPLETE` metadata. It reports no Duty
Coverage violation and those unrelated documents were not changed.

## 8. Handover and External Hold

Completed locally:

- target tenant/site and feature-state proof;
- native SQLite backup and restore;
- planned/emergency tenant-19 disposable pilot;
- permission/IDOR, notification, metrics, audit, alert, kill-switch, review, and
  recovery proof;
- full local regression and known-limit documentation.

Still required before staging or production go-live:

- exact hosted environment and credentials;
- named change window, backup owner, incident owner, and rollback authority;
- PostgreSQL/native hosted backup and restore when applicable;
- hosted scheduler and alert-delivery evidence;
- representative target data and operator feedback from admin, coordinator,
  approver, and reviewer;
- explicit Product/HR/Operations post-pilot sign-off.

Until those inputs exist, the external rollout decision is `HOLD`. Tenant 19 remains
enabled in the already-authorized local development environment only.
