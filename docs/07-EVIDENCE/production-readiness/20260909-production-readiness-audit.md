---
title: Production Readiness Audit 2026-09-09
document_type: evidence
status: HISTORICAL
module: saas-platform
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - Dockerfile
  - deploy.sh
  - app.py
  - scripts/production_rehearsal.py
  - tests/test_deploy_script_contract.py
  - tests/test_production_readiness_gates.py
  - tests/test_production_hardening_ds8.py
---

# Production Readiness Audit — 2026-09-09

Status: **COMPLETE — READY WITH CONDITIONS**

Repository: `hris-saas`

Branch/HEAD: `dev` / `5e3724f` plus audited worktree changes

This Track B audit ran while the core HRIS was under Manual UAT freeze. It inspected
and hardened the production shell without changing Employee, Assignment, Roster,
Attendance calculation, Leave approval, Timesheet, Overtime, or Payroll rules.

## 1. Verdict

# PRODUCTION READINESS GATE — READY WITH CONDITIONS

The local deployment contract is safe and operable for a controlled release. It now
fails closed on material environment mistakes, has a dependency-aware health probe,
persists all identified runtime file roots across container replacement, emits usable
Gunicorn/container logs, and retains the existing verified SQLite pre-deploy backup and
application-image rollback.

The repository cannot prove three target-environment facts. Before public production,
the operator must provide a production `.env` that passes preflight, configure off-host
recovery for database plus file storage, and register/own the scheduler jobs for every
automatic behavior being offered. The local Mac `.env` is intentionally development
oriented and failed the production preflight because secure-cookie, seed, and demo
values are not production values; no secret value was printed or changed.

## 2. Deployment map

```text
origin/main
  -> clean server checkout + ff-only pull
  -> immutable image hris-saas-app:<12-char SHA>
  -> container hris-saas
  -> Gunicorn app:create_app()
  -> 127.0.0.1:5010
  -> external reverse proxy/TLS (operator-owned)
  -> https://app.feira.my.id/
```

The container publishes only loopback port `5010`. Reverse-proxy configuration, TLS,
forwarded-header policy, and public-domain routing are not stored in this repository.
The deploy script treats public URL failure as a warning after local health succeeds.

## 3. Production readiness matrix

| Area | Current State | Risk | Production Blocker? | Action |
|---|---|---|---|---|
| Deployment | Immutable SHA image from clean `origin/main`; serialized by `flock` | LOW | No | Keep `dev -> main` promotion gate and deploy only clean `main` |
| Runtime | Gunicorn, one default worker, loopback binding; startup initializes additive schema | MEDIUM | No | One worker is conservative for SQLite; measure before changing concurrency |
| Persistence | Entire `/opt/hris-saas-data` mounted at `/data` | LOW | No | Preserve mount and host ownership |
| Database | `/data/presensi.db`, WAL, FK ON, 30s busy timeout | MEDIUM | No | Keep integrity/FK delta gates; historical FK debt remains untouched |
| Uploads/selfies/Leave | `/data/uploads`; Leave writers corrected from image filesystem | LOW | No | Include directory in off-host backup |
| Employee documents | Private subtree below persistent upload root | LOW | No | Include subtree and preserve mode/ownership |
| Generated PKWT | Corrected from `/app/generated_documents` to `/data/generated` | LOW | No | Include generated directory in file recovery set |
| Employee Import staging | Corrected from container instance storage to `/data/employee-imports` | LOW | No | Required only when import flag is enabled; retain cleanup job |
| Backup | Consistent SQLite online backup, integrity/FK verified, mode `0600`, SHA-tagged name | HIGH | **Condition** | Same-host copy is rollback protection, not disaster recovery; replicate off-host |
| Restore | Disposable DB restore works; production restore is deliberately manual | MEDIUM | **Condition** | Assign named operator and rehearse exact target-native restore |
| Health | `/healthz` checks DB plus upload/generated/import storage; Docker healthcheck uses it | LOW | No | Monitor local probe through the proxy layer |
| Scheduler | Idempotent CLI jobs exist, but deploy creates no worker/cron/timer | HIGH | **Condition** | Register only required jobs with named owner, cadence, lock, alert, and retry |
| Logging | Deploy stdout/stderr, rollback tail, Gunicorn access/error/captured output | LOW | No | Add host log rotation/capacity monitoring operationally |
| Security | Secret required at startup; deploy now validates secret length, secure cookie, seed/demo/debug off | MEDIUM | **Condition** | Production target `.env` must pass preflight |
| File delivery | Branding remains public; other `/uploads/*` now requires authentication and is `private, no-store` | MEDIUM | No for controlled release | Tenant/resource-bound file authorization remains P2 hardening |
| Feature flags | Material experimental/add-on paths are env and/or tenant controlled | LOW | No | Record approved values before release |
| Rollback | Failed release restores prior image; database is never silently restored | MEDIUM | No | Use separate database/file recovery decision |

## 4. Persistence classification

| Data | Runtime path | Classification | Redeploy result |
|---|---|---|---|
| SQLite database | `/data/presensi.db` | SAFE PERSISTENT | Preserved |
| General uploads/profile/branding | `/data/uploads` | SAFE PERSISTENT | Preserved |
| Attendance selfies | `/data/uploads/attendance` | SAFE PERSISTENT | Preserved |
| Leave attachments | `/data/uploads/leave` | SAFE PERSISTENT after remediation | Preserved |
| Employee documents | `/data/uploads/_employee_documents_private` | SAFE PERSISTENT | Preserved |
| Generated PKWT HTML | `/data/generated/pkwt` | SAFE PERSISTENT after remediation | Preserved |
| Employee Import staging | `/data/employee-imports` | SAFE PERSISTENT after remediation | Preserved |
| Deploy DB backups | `/data/backups` | SAFE ACROSS REDEPLOY, SAME-HOST RISK | Preserved unless host/storage fails |

Generated report exports are response/temporary projections; no second durable report
file store was found. PKWT import preview files use instance storage only as temporary
request processing material, not as the canonical contract record.

## 5. Backup and recovery contract

### Backup behavior proved

- A non-empty live SQLite database is copied with the SQLite online-backup API before
  container replacement.
- The destination is checked with `PRAGMA integrity_check` and
  `PRAGMA foreign_key_check`, then set to mode `0600`.
- Naming is `presensi-<release-sha>-<YYYYMMDD-HHMMSS>.db`.
- Post-start validation rejects integrity failure or any increase above the pre-deploy
  FK-violation baseline.
- There is no automatic backup retention and no automatic off-host replication.

### Application rollback

On health or database-gate failure, `deploy.sh` prints the last 150 container log lines,
removes the failed container, and starts the previous image with the same persistent
mount. It intentionally does not roll back the database.

### Database restore procedure (explicit operator action)

1. Stop the application container and record the failed image SHA and incident time.
2. Select one exact backup under `/opt/hris-saas-data/backups`; never use a glob as the
   restore target.
3. Open that backup read-only and require `integrity_check=ok`; record its FK-check
   count and checksum.
4. Preserve the current database as a timestamped incident artifact; do not overwrite
   it until the selected backup is verified.
5. Restore the verified backup to `/opt/hris-saas-data/presensi.db`, mode `0600`, with
   the expected service ownership.
6. Start the intended immutable image, then require `/healthz` HTTP 200 and rerun the
   read-only integrity/FK checks.
7. Run a minimal authenticated smoke and record operator, backup name/checksum, image
   SHA, outcome, and any known data window loss.

### Upload/file recovery procedure

Application-image rollback cannot restore uploads. Recover `uploads`, `generated`, and
`employee-imports` from one timestamp-consistent off-host snapshot, first preserving
the incident directories. Verify ownership, sample database-referenced files, health,
and authenticated download before reopening traffic. No off-host snapshot mechanism is
implemented in this repository, so this is a required target-environment condition.

## 6. Scheduler inventory

| Job | Classification | Trigger in repository | Deployed by `deploy.sh`? | Effect if never run |
|---|---|---|---|---|
| `attendance-auto-checkout-process` | REQUIRED when auto-checkout policy is enabled | Flask CLI; bounded and idempotent | No | Open check-ins remain open; calculations/timesheets wait for closure |
| `employee-effective-date-apply` | REQUIRED when future Movement/Rehire is used | Flask CLI; bounded/audited | No | Approved dated changes do not become effective automatically |
| `employee-approval-sla-process` | OPTIONAL operational SLA | Flask CLI | No | Reminder/escalation notifications are delayed |
| `roster-publication-monitor-process` | OPTIONAL/controlled rollout monitor | Flask CLI per tenant | No | Publication drift is not proactively notified |
| `employee-import-cleanup` | REQUIRED only when Employee Import is enabled | Flask CLI | No | Expired private staging data is retained |
| `duty-coverage-notifications-process` | DEFAULT-OFF add-on | Flask CLI per tenant | No | Notification outbox retries do not run |
| `work-time-sla-process` | DEFAULT-OFF with Approval Routing | Flask CLI per tenant | No | SLA/outbox processing does not run; no auto-approval occurs |
| Report schedules | PARTIAL — rows can be created, no execution worker found | No matching runner proved | No | A configured schedule does not produce/send a report automatically |
| Payroll processing | MANUAL by design | Explicit canonical commands/UI | Not applicable | No silent payroll generation occurs |

The Attendance scheduler command passed an out-of-process idempotency rehearsal: first
run created one checkout, second run selected none, and downstream calculation and
Timesheet readiness remained valid. This proves the command, not hosted registration.

## 7. Material feature flags

| Capability | Control | Default |
|---|---|---|
| Mobile API V1 | `MOBILE_API_ENABLED` env | OFF |
| Employee Import | env plus tenant setting | OFF |
| Duty Coverage | env plus tenant setting | OFF |
| Approval Routing | env plus tenant policy/routing configuration | OFF |
| Roster publication gate | tenant app setting | Controlled/tenant-specific |
| Payroll v2 cutover | tenant setting/authority contract | Controlled/tenant-specific |
| Seed data | `ENABLE_SEED_DATA` env | OFF; deploy rejects ON |
| Demo tenant | `DEMO_TENANT_ENABLED` env | OFF; deploy rejects ON |

Production values must be reviewed without copying secret contents into evidence.

## 8. Security and operational findings

### P0

None.

### P1

1. **Same-host backup is not disaster recovery.** Loss of the host/data volume removes
   the live DB, deploy backups, uploads, private Employee documents, and selfies. An
   off-host, access-controlled backup and named restore owner are required.
2. **Required automation has no deployed scheduler.** Auto-checkout and future-dated
   Employee changes will not execute automatically until an operator-owned scheduler is
   registered. Do not advertise those behaviors as automatic before that gate.
3. **Target production configuration is unproved.** The local development `.env` fails
   the new production preflight. The actual server `.env` must pass without exposing
   its values before deployment.

### P2

1. Non-branding uploads now require authentication, but the generic file route is not
   yet bound to the requesting tenant/resource. Names are not directory-listable, but
   opaque naming is not a substitute for resource authorization.
2. The container runs as the image default root user. Changing this safely requires
   target volume ownership rehearsal and is not appropriate during the UAT freeze.
3. Backup retention and host log rotation are operator-owned; absent capacity controls
   can eventually fill the disk.
4. `/healthz` proves app/database/storage readiness, not reverse-proxy TLS/DNS behavior.

### P3

1. No metrics stack, HA, Kubernetes, or PostgreSQL equivalence is proved. None is a
   blocker for the present single-host SQLite operating model.

## 9. Safe hardening applied

- Added `/healthz` and Docker `HEALTHCHECK`; deploy now uses the dependency-aware probe.
- Redacted the legacy unauthenticated `/health` payload by making it a compatibility
  alias of `/healthz` instead of exposing database path and tenant/job counters.
- Added fail-closed `.env` preflight for `FLASK_SECRET` length, secure cookies,
  seed/demo, and debug mode without printing values.
- Directed Gunicorn access/error/captured output to container stdout/stderr.
- Persisted generated PKWT artifacts and Employee Import staging under `/data`.
- Moved new Leave attachments to the existing persistent upload root; historical
  static-file fallback remains readable.
- Required authentication and private/no-store caching for non-branding uploads.
- Updated the disposable scheduler rehearsal fixture to the current Shift owner
  contract; no runtime schedule behavior changed.

UAT invalidation: **NONE for core business behavior.** The only frozen-domain runtime
change is Leave attachment storage/serving hardening; repeat the attachment
upload/reload/download scenario if it was already completed before this patch. Leave
status, approval, calculation, and downstream rules are unchanged.

## 10. Focused verification

| Verification | Result |
|---|---|
| Python compile (`app.py`, rehearsal script) | PASS |
| Bash syntax (`deploy.sh`) | PASS |
| App import/create and `/healthz` registration | PASS; 653 routes including health probe |
| Deploy/env/backup contract + DB restore + scheduler rehearsal | 9 PASS, 0 FAIL, 0 SKIP in 53.31s |
| Final deploy preflight + health/storage/authenticated-upload regression | 5 PASS, 0 FAIL, 0 SKIP in 7.19s |
| DS-8 SQLite/verified-backup readiness | 1 PASS, 0 FAIL, 0 SKIP in 4.80s |
| Documentation structure | PASS; 387 Markdown, 0 broken link/duplicate authority/metadata/stale-active violation |
| `git diff --check` | PASS after final evidence edit |

One initial scheduler rehearsal failed because its synthetic Shift omitted the now
required Site owner scope. The disposable fixture was corrected to use
`scope_type='SITE'` plus `site_id`; rerun passed. No production or non-disposable DB,
external service, DNS, proxy, container, or backup was mutated.

## 11. Release conditions and next gate

Before public go-live:

1. Prepare the target `.env` and run the safe preflight; do not reuse the local dev
   values.
2. Configure and test off-host backup for the database and all three file roots.
3. Name the restore/incident owner and rehearse the procedure against a disposable or
   staging copy.
4. Register the required scheduler commands with explicit cadence, non-overlap lock,
   failure alert, and tenant scope.
5. Verify reverse-proxy TLS/domain behavior and finish the parallel Manual Operational
   UAT, repeating only the Leave attachment persistence scenario if already tested.

After those conditions and Track A evidence are complete, proceed to the final
production hardening/status audit rather than reopening core implementation.
