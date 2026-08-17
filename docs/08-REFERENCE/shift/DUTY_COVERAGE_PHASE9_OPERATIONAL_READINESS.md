---
title: Duty Coverage Phase 9 Browser Performance and Operational Readiness
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - app.py
  - services/duty_coverage.py
  - migrations/20260816_duty_coverage_phase1.sql
  - static/js/duty_coverage_phase6.js
  - tests/test_duty_coverage_phase9_operational.py
  - tests/test_duty_coverage_phase9_playwright_e2e.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE9_OPERATOR_RUNBOOK.md
---

# Duty Coverage — Phase 9 Browser, Performance, and Operational Readiness

Execution date: 2026-08-16
Implementation actor: Codex
Authorization: user instruction `lanjut jalankan phase 9`
Test storage: disposable local SQLite databases and temporary screenshots

## 1. Outcome

Phase 9 completes local operational readiness without deploying or touching real
tenant data. The browser matrix now covers happy paths, blockers, retry, two tabs,
double submit, permission/IDOR denial, cancellation, safe recovery, and reload
persistence. Candidate and apply latency are calibrated on disposable data.
Notification delivery now uses a durable tenant-scoped outbox with bounded retry,
and operators have executable retry/rehearsal commands plus a runbook.

The UI also hides planned Apply until canonical Leave is ready and current candidate
freshness exists. Backend revalidation remains authoritative.

## 2. Durable Notification Contract

`duty_coverage_notification_outbox` stores one intent per tenant, case, event
revision, and recipient. The domain transaction commits before enqueue/delivery;
notification failure cannot roll back or falsify an applied roster.

- immediate delivery is attempted after enqueue;
- failures store only exception class and use 1/5/15/60/240-minute backoff;
- a processing lease older than 15 minutes returns to retry;
- five attempts is the hard cap;
- retry is deduplicated and delivered rows are not resent;
- operations metrics expose pending/failed/delivered/exhausted counts;
- repeated failure emits `coverage_notification_delivery_repeated_failure`.

The tenant-scoped command is:

```text
flask duty-coverage-notifications-process --tenant-id <TENANT_ID> --limit 100
```

## 3. Browser Matrix

Chromium proves:

1. planned Leave → candidate → consent → approval → apply → reload;
2. emergency → apply → different reviewer → recovery → reload;
3. empty candidate and Attendance-conflict candidate blockers;
4. pending Leave and replacement-roster conflict suppress unsafe Apply;
5. cancellation persists after reload and creates no replacement roster;
6. aborted detail request exposes Retry and succeeds on retry;
7. two tabs plus double submit produce one applied roster/event and one stale
   response, with no partial write;
8. insufficient apply permission returns 403 with valid CSRF;
9. cross-tenant case access returns 404;
10. back/forward, hard refresh, mobile, theme, focus/accessibility, and duplicate
    initialization regressions remain green.

Tests write screenshots to pytest temporary storage and assert non-empty files.

## 4. Performance Calibration

Local Mac development environment, disposable SQLite:

| Flow | Dataset | Query/transaction | Observed | Local target |
| --- | --- | --- | --- | --- |
| Candidate search | 1,000 matching active candidates, page 100 | 8 SELECT | 0.0368 s | < 2.0 s |
| Planned apply HTTP path | Approved case, canonical revalidation and insert | `BEGIN IMMEDIATE` | 0.1772 s | < 2.0 s |

Candidate query count remains bounded by page size rather than total matching
candidate count. These numbers calibrate local regression only; they are not a
production SLA or PostgreSQL benchmark.

## 5. Migration, Backup, and Restore Rehearsal

`flask duty-coverage-operational-rehearsal --tenant-id <TENANT_ID>` performs:

1. SQLite online backup to a temporary database;
2. idempotent Duty Coverage migration twice on the copy;
3. integrity and foreign-key checks;
4. backup and restore of the migrated copy;
5. restored integrity/foreign-key checks;
6. required table/index/trigger verification;
7. tenant row-count parity for cases, events, security events, outbox, and roster.

Automated rehearsal result: integrity `ok`, zero foreign-key errors, required
objects present, row counts equal, and temporary restore deleted after completion.

## 6. Automated Verification

Final local results:

```text
Phase 9 focused operational/performance/runbook:  5 PASS, 0 FAIL, 0 SKIP in 15.27s
Duty Coverage Phase 1–9 non-browser:             55 PASS, 0 FAIL, 0 SKIP in 194.89s
Duty Coverage Chromium browser matrix:            5 PASS, 0 FAIL, 0 SKIP in 132.95s
Attendance/Timesheet/Overtime/Payroll/Rotation:  58 PASS, 0 FAIL, 0 SKIP in 147.01s
Python/JavaScript syntax and diff checks:         PASS
```

The repository-wide documentation validator reports five pre-existing invalid
`COMPLETE` metadata statuses under Employee Import. It reports no Duty Coverage
violation; those unrelated records were not changed in this phase.

## 7. Runbook and Residual Boundary

The operator workflow is documented in
`DUTY_COVERAGE_PHASE9_OPERATOR_RUNBOOK.md`, including preflight, retry, alerts,
stale claim, safe recovery, downstream incident boundary, kill switch, rehearsal,
and handover evidence.

Phase 9 does not prove PostgreSQL locking, hosted scheduler registration, hosted
backup/restore, target-tenant performance, external alert delivery, or real rollout.
Those require an approved environment, owner, change window, backup/incident owner,
and Product/HR/Operations sign-off in Phase 10.
