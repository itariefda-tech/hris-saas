---
title: Duty Coverage Phase 9 Operator Runbook
document_type: reference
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
  - tests/test_duty_coverage_phase9_operational.py
  - tests/test_duty_coverage_phase9_playwright_e2e.py
---

# Duty Coverage Phase 9 Operator Runbook

This runbook covers local and approved non-production operation. It does not
authorize production deployment, tenant rollout, destructive rollback, or
post-evidence roster rewriting.

## 1. Preflight

Confirm all of the following before enabling mutation:

1. `DUTY_COVERAGE_ENABLED=1` is present in the selected environment only.
2. The target tenant has `independent_feature_duty_coverage` enabled.
3. The actor has the action-specific permission and correct site scope.
4. Database backup owner, incident owner, time window, and rollback authority are
   named.
5. Phase 9 local regression is green and target-environment migration evidence is
   recorded separately.

History remains readable when the kill switch is off. Never enable a tenant only
to inspect existing cases.

## 2. Disposable Migration and Restore Rehearsal

Run against a disposable local database or an explicitly approved non-production
copy:

```bash
flask duty-coverage-operational-rehearsal --tenant-id <TENANT_ID>
```

The command uses SQLite online backup, applies the migration twice on the copy,
backs that migrated copy up again, restores it to another temporary database, and
checks integrity, foreign keys, required schema objects, and tenant row-count
parity. Temporary files are deleted automatically. A local PASS does not prove
PostgreSQL or hosted backup/restore.

Do not run schema rollback after any Duty Coverage case, event, security event, or
notification intent exists. The runtime rollback contract rejects non-empty data.

## 3. Notification Worker and Retry

Process due in-app notification intents for one tenant:

```bash
flask duty-coverage-notifications-process --tenant-id <TENANT_ID> --limit 100
```

Delivery is deduplicated by tenant, case, event revision, and recipient. Failures
retain only the exception class, use bounded backoff, and stop after five attempts.
A processing lease older than 15 minutes is recovered automatically. Registering
the recurring command in a hosted scheduler is an external deployment action and
must be evidenced during Phase 10.

If `coverage_notification_delivery_repeated_failure` appears:

1. keep the roster/case result; notification failure must not roll it back;
2. verify the in-app `notifications` table and database write availability;
3. run one tenant-scoped retry command;
4. if attempts are exhausted, keep the outbox row, capture the alert output, and
   escalate to the incident owner rather than editing attempt counters manually.

## 4. Operations, Audit, and Alert Lookup

Authenticated users with `duty_coverage.view` can read:

```text
GET /dashboard/admin/rosters/duty-coverage/operations
```

The result is tenant-scoped and supervisor site-scoped. Review these alerts:

| Alert | Operator action |
| --- | --- |
| `coverage_review_overdue` | Assign a different emergency reviewer; do not self-review. |
| `coverage_apply_inconsistent` | Stop mutation, compare case audit and canonical roster, and open an incident. |
| `coverage_apply_claim_stale` | Use proof-bound stale-claim recovery only after checking no roster/apply event exists. |
| `coverage_security_denial_spike` | Review role/site assignments and security-event digests; do not request raw payload logging. |
| `coverage_repeated_emergency` | Review operational staffing pattern; do not auto-discipline or auto-change assignment. |
| `coverage_notification_delivery_repeated_failure` | Run bounded retry and inspect notification infrastructure. |

Audit reconstruction must show who, when, why, and the exact roster before/after
snapshot. Security events store an opaque case digest, not the raw case key.

## 5. Stale Apply Claim

The recovery endpoint is:

```text
POST /dashboard/admin/rosters/duty-coverage/operations/
     stale-claims/<case_key>/recover
```

Required input is current revision, explicit confirmation, and reason. The actor
also needs the apply permission matching planned/emergency mode. Recovery is
rejected until the claim is 15 minutes old, or whenever a replacement roster,
applied timestamp, roster source reference, or applied event exists. It clears
claim metadata only and never mutates roster.
Confirm that exactly one `STALE_APPLY_CLAIM_RECOVERED` event is appended.

## 6. Safe Recovery and Downstream Incident Boundary

- Before apply: cancel the case; no roster mutation exists.
- After apply but before downstream evidence: use `Pulihkan Roster` only when the
  server reports recovery eligible and exact before/after proof matches.
- After Attendance, Timesheet, Overtime, or Payroll evidence: do not force-delete,
  unlock, or restore roster. Escalate to that domain's correction/reopen owner.
- Emergency recovery requires retrospective review to finish first.

## 7. Kill Switch

To contain new mutation, set the global switch off in the environment and restart
the application through the normal launcher. If containment is tenant-specific,
disable only `independent_feature_duty_coverage` through the Owner feature control.

After disabling:

1. verify list/detail/history and operations remain readable;
2. verify create/apply/review/recovery return `coverage_feature_disabled`;
3. preserve all case, event, security, and notification rows;
4. record who changed the switch, why, when, and the incident reference.

Do not delete schema or history as a kill-switch mechanism.

## 8. Handover Evidence

Record tenant/site/date scope, operator and reviewer identities, feature state,
migration/backup/restore output, notification retry output, operations alerts,
browser evidence, PASS/FAIL/SKIP counts, benchmark dataset/target/result, incident
owner, residual risks, and approval. Phase 10 cannot claim rollout without this
target-environment evidence and Product/HR/Operations sign-off.
