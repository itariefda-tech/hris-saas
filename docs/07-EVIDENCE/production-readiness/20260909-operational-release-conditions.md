---
title: Operational Release Conditions Closure 2026-09-09
document_type: evidence
status: HISTORICAL
module: saas-platform
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - .env.production.example
  - deploy.sh
  - scripts/production_backup.py
  - scripts/run_scheduled_job.sh
  - ops/systemd/
  - tests/test_operational_release_tools.py
  - tests/test_deploy_script_contract.py
---

# Operational Release Conditions Closure — 2026-09-09

Status: **IMPLEMENTATION READY — TARGET HOST ACTIVATION PENDING**

Repository: `hris-saas`

Branch/HEAD: `dev` / `5e3724f` plus audited worktree changes

This closes the implementation gap behind the three P1 operational conditions from
the production-readiness audit. It does not claim that a remote, Linux target host,
proxy, credential, or production scheduler was configured from this workstation.

## 1. Gate

# OPERATIONAL RELEASE CONDITIONS — READY FOR HOST ACTIVATION

| Prior P1 condition | Implementation status | Target status |
|---|---|---|
| Production environment preflight | READY | Actual server `.env` must pass |
| Off-host database and file backup | COMMAND + SYSTEMD READY | Remote/encrypted storage configuration required |
| Required scheduler registration | UNITS + LOCKED WRAPPER READY | Enable only jobs required by enabled features |

Engineering implementation P1 remaining: **0**.

External owner/operator activation actions remaining: **3**.

## 2. Production environment contract

The canonical safe template is `.env.production.example`. It contains no usable
credential and intentionally fails preflight until `FLASK_SECRET` is replaced.

| Variable/control | Required | Production expected | Runtime default | Risk |
|---|---:|---|---|---|
| `FLASK_SECRET` | Yes | Random, at least 32 chars; not dev/test/placeholder | None; startup fails | CRITICAL session integrity |
| `SESSION_COOKIE_SECURE` | Yes | `true` behind HTTPS | False | HIGH cookie exposure |
| `FLASK_ENV` | Yes in template | `production` | Docker image sets production | MEDIUM mode drift |
| `FLASK_DEBUG` | Yes in template | `0` | Gunicorn does not enable debug | HIGH information exposure if enabled |
| `ENABLE_SEED_DATA` | Yes | `0` | OFF | HIGH unwanted test data |
| `DEMO_TENANT_ENABLED` | Yes | `0` | OFF | HIGH unwanted demo tenant/account |
| `PRESENSI_DB_PATH` | Contract | `/data/presensi.db` | Repository-local outside deploy | CRITICAL persistence |
| `PRESENSI_UPLOAD_ROOT` | Contract | `/data/uploads` | Static tree outside deploy | CRITICAL file persistence |
| `PRESENSI_GENERATED_ROOT` | Contract | `/data/generated` | Image tree outside deploy | HIGH generated artifact persistence |
| `EMPLOYEE_IMPORT_STORAGE_ROOT` | Contract | `/data/employee-imports` | Instance tree outside deploy | HIGH staging persistence |
| `MOBILE_API_ENABLED` | No | `0` unless separately approved | OFF | HIGH exposed experimental API |
| Employee Import flag | No | `0` unless tenant rollout approved | OFF | MEDIUM; cleanup timer required if ON |
| Duty Coverage flag | No | `0` unless rollout approved | OFF | MEDIUM add-on workflow |
| Approval Routing flag | No | `0` unless rollout approved | OFF | HIGH workflow routing |
| Roster publication gate | Tenant controlled | Review per tenant | Controlled setting | HIGH schedule publication behavior |
| Payroll v2 cutover | Tenant controlled | Review per tenant | Controlled setting | CRITICAL payroll authority |
| Bootstrap owner credentials | Conditional pair | Use host secret management or disable bootstrap | Absent | CRITICAL privileged identity |

The preflight accepts explicit boolean forms only for material feature flags. It never
prints secret values.

### Explicit command

```bash
cd /opt/hris-saas
./deploy.sh --preflight /opt/hris-saas/.env /opt/hris-saas-data
```

Expected terminal state:

```text
PRODUCTION PREFLIGHT
Secret               PASS
Secure Cookie        PASS
Debug                PASS
Seed                 PASS
Demo                 PASS
Feature Flags        PASS
Persistent Storage   PASS
Database             PASS

RESULT: PASS
```

Normal `deploy.sh` executes the same preflight after preparing the persistent
directories, so explicit preflight and deploy cannot drift into separate validators.

## 3. Off-host backup contract

`scripts/production_backup.py` snapshots:

```text
/opt/hris-saas-data/presensi.db
/opt/hris-saas-data/uploads
/opt/hris-saas-data/generated
/opt/hris-saas-data/employee-imports
```

Behavior:

1. acquires a non-blocking local backup lock;
2. creates a SQLite online backup from a read-only source connection;
3. requires `integrity_check=ok` and records the existing FK finding count;
4. rejects symlinks in protected file roots;
5. snapshots file roots and records SHA-256 per file;
6. creates a mode-`0600` timestamped compressed archive and checksum sidecar;
7. transfers to a configurable absolute `file:` target or `rclone:` remote;
8. downloads/rehashes or rehashes the destination to verify the transferred archive;
9. exits non-zero on snapshot, integrity, transfer, or verification failure;
10. retains seven local staging archives by default; remote retention is provider-owned.

An absolute `file:` target inside `/opt/hris-saas-data` is rejected. A target outside
that directory can still be the same physical host, so the operator must prove it is an
off-host/NAS mount. For `rclone:`, credentials remain in the host's rclone configuration,
never the repository.

Examples:

```bash
# Mounted NAS/off-host filesystem
python3 scripts/production_backup.py backup \
  --target file:/mnt/hris-offsite \
  --local-retention-count 7

# Provider-neutral rclone remote
python3 scripts/production_backup.py backup \
  --target rclone:hris-remote:production \
  --local-retention-count 7
```

Because the archive contains employee, Attendance, and HR documents, the selected
transport and destination must provide encryption in transit and at rest. For rclone,
use an HTTPS-backed provider and/or a configured crypt remote; for `file:`, use an
encrypted off-host mount. Recommended remote retention is 30 daily restore points,
implemented using provider lifecycle/remote policy rather than destructive generic
deletion in this script.

### Host backup activation

Create `/etc/hris-saas/backup.env` with mode `0600`:

```text
OFFSITE_BACKUP_TARGET=rclone:hris-remote:production
BACKUP_LOCAL_RETENTION_COUNT=7
```

Then install and enable `hris-saas-offsite-backup.service` and
`hris-saas-offsite-backup.timer`. Do not mark backup active until a journal entry shows
all five PASS lines and the remote archive can be independently verified.

## 4. Restore rehearsal and recovery

Disposable rehearsal command:

```bash
cd /opt/hris-saas
python3 scripts/production_backup.py rehearse
```

The rehearsal creates a synthetic SQLite database and one sample in each persistent
file root, backs them up, transfers them to a separate filesystem target, removes the
disposable restore target, restores the archive, verifies its checksum and SQLite
integrity, and confirms all sample files exist. It never reads or writes the production
database.

An existing archive can be checked read-only with:

```bash
python3 scripts/production_backup.py verify \
  --archive /exact/path/hris-backup-YYYYMMDDTHHMMSSZ.tar.gz
```

Production restore remains an explicit incident action: stop traffic/container,
verify the selected archive and checksum, preserve the current incident data, extract
to a separate location, verify database/files, then atomically place the approved
database and file directories with correct ownership. Application image rollback does
not restore data.

## 5. Scheduler matrix

| Job | Required when | Proposed cadence | Host registration | Failure impact |
|---|---|---|---|---|
| Attendance auto-checkout | Any active policy uses auto-checkout | Every 10 minutes | systemd timer ready; enable conditionally | Open attendance remains unresolved |
| Employee effective date | Future Movement/Rehire is used | Every 10 minutes | systemd timer ready; enable conditionally | Approved dated change remains unapplied |
| Employee Import cleanup | Import is production-enabled | Daily 02:30 local host time | systemd timer ready; enable conditionally | Expired staging data accumulates |

`scripts/run_scheduled_job.sh` is an allowlisted wrapper. It uses one `flock` per job,
checks the application container is running, executes the existing Flask CLI inside
that container, sends output/error to systemd journal, and preserves non-zero command
status. Overlap is skipped safely. The container already owns the `.env` loaded by
`deploy.sh`; systemd does not duplicate application credentials.

Optional/default-off jobs were deliberately not registered:

- `employee-approval-sla-process`;
- `roster-publication-monitor-process`;
- `duty-coverage-notifications-process`;
- `work-time-sla-process`;
- report scheduling.

### Linux registration procedure

```bash
cd /opt/hris-saas
sudo install -m 0644 ops/systemd/*.service ops/systemd/*.timer /etc/systemd/system/
sudo systemctl daemon-reload

# Enable only conditions actually in use:
sudo systemctl enable --now hris-saas-attendance-auto-checkout.timer
sudo systemctl enable --now hris-saas-employee-effective-date.timer
sudo systemctl enable --now hris-saas-employee-import-cleanup.timer

# Backup is required after remote configuration is verified:
sudo systemctl enable --now hris-saas-offsite-backup.timer
```

Verify with `systemctl list-timers 'hris-saas*'` and
`journalctl -u '<exact-unit>'`. Disable any conditional core timer whose corresponding
feature is not used. Installation/activation was not executed from this workstation.

## 6. Reverse proxy/TLS operator check

Status: **OPERATOR VERIFICATION REQUIRED — NON-CODE BLOCKER ONLY**.

- [ ] Public domain resolves to the intended host.
- [ ] Certificate chain and hostname are valid.
- [ ] HTTP redirects to HTTPS.
- [ ] Reverse proxy targets `127.0.0.1:5010` only.
- [ ] `/healthz` is reachable through the intended monitoring path.
- [ ] Proxy upload limit supports the app maximum (currently 12 MiB request cap).
- [ ] Forwarded scheme/client headers are set by trusted proxy only.
- [ ] Container port is not publicly exposed.

## 7. Release operations checklist

### PRE-DEPLOY

- [ ] `main` checkout clean and equal to `origin/main`.
- [ ] Production `.env` preflight reports `RESULT: PASS`.
- [ ] Latest off-host backup reports snapshot/files/integrity/transfer/remote PASS.
- [ ] `/opt/hris-saas-data` and all persistent roots are mounted/writable.
- [ ] Required timers are active; conditional unused timers remain disabled.

### DEPLOY

- [ ] Immutable image build succeeds.
- [ ] Container reports healthy.
- [ ] Local `/healthz` returns HTTP 200.
- [ ] Post-start SQLite integrity/FK-delta gate passes.

### POST-DEPLOY

- [ ] Minimal authorized login succeeds.
- [ ] Database integrity remains `ok`.
- [ ] One disposable upload/download check succeeds.
- [ ] Required scheduler units show a successful recent run.
- [ ] Public HTTPS, redirect, proxy, and intended health path pass.

## 8. Findings and scope

P0: **0**.

P1 implementation gaps: **0**.

P1 target activation conditions: **3** — actual environment preflight, verified
encrypted off-host target, and required timer registration.

P2 post-go-live hardening remains unchanged: tenant/resource authorization for generic
uploads, non-root container after volume rehearsal, storage/log capacity alerting, and
proxy observability.

Core UAT invalidation: **NONE**. No core route, schema, calculation, approval,
lifecycle, writer, or UI behavior changed.

## 9. Focused verification

| Check | Result |
|---|---|
| Backup snapshot/transfer/verification/restore rehearsal | PASS |
| Production preflight placeholder rejection + valid fixture | PASS |
| Scheduler command resolution, overlap skip, and exit propagation | PASS |
| systemd required/optional unit boundary | PASS |
| Operational release tools | 4 PASS, 0 FAIL, 0 SKIP |
| Combined operational tools + deploy contract | 8 PASS, 0 FAIL, 0 SKIP in 3.04s |
| Python compile and Bash syntax | PASS |

No full pytest, Playwright, production DB, target remote, systemd daemon, proxy, DNS,
or external service was used. Final documentation and diff checks are recorded at
handoff.

## 10. Next gate

After the three target activation actions are evidenced and Manual Operational UAT is
accepted, proceed to **FINAL PRODUCTION RELEASE AUDIT**. Do not reopen core
implementation unless UAT identifies a material defect.
