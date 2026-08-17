---
title: Duty Coverage Phase 8 Security Concurrency Audit and Observability
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - services/duty_coverage.py
  - app.py
  - migrations/20260816_duty_coverage_phase1.sql
  - tests/test_duty_coverage_phase8_hardening.py
---

# Duty Coverage — Phase 8 Security, Concurrency, Audit, and Observability

Execution date: 2026-08-16
Implementation actor: Codex
Authorization: user instruction `lanjut jalankan phase 8`
Test storage: disposable local SQLite databases

## 1. Outcome

Phase 8 closes the local security and operational visibility gate without adding a
schedule, Leave, Attendance, Timesheet, Overtime, or Payroll owner. Existing opaque
case keys, tenant-bound repositories, site scoping, CSRF, route permissions,
optimistic revisions, idempotency keys, and `BEGIN IMMEDIATE` apply transactions
remain authoritative.

New behavior:

- all persisted reason, rejection, cancellation, emergency, review, confirmation,
  recovery, and stale-claim notes redact email addresses and phone numbers;
- permission, scope, IDOR, and self-review denials can be written to immutable
  `duty_coverage_security_events` with actor tenant, actor, role, route, site when
  known, and a SHA-256 case-key digest instead of the raw case key or request body;
- the read-only operations endpoint returns tenant/site-scoped metrics, alert
  output, consistency results, and stale-claim inventory;
- audit reconstruction returns actor, timestamp, reason, and exact persisted
  before/after snapshots from immutable case events;
- a stale apply claim can be cleared without roster mutation only after its claim
  age exceeds 15 minutes and all proof gates pass.

## 2. Security Matrix

| Concern | Enforcement and evidence |
| --- | --- |
| Tenant IDOR | Repository queries bind actor tenant; foreign case lookup returns 404 and records only an opaque digest in the actor tenant. |
| Site scope | Supervisor case access remains site-bound; cross-site access is returned as not found and telemetry carries the denied site only when already resolved safely. |
| Permission escalation | Every endpoint retains route permission enforcement; stale claim recovery additionally checks planned `apply` or emergency `emergency_apply` according to case mode. |
| CSRF/session | Global session-backed CSRF guard still rejects JSON mutation without the matching token before service execution. |
| Self-review | Emergency applier cannot review the same action; the denial is included in security telemetry. |
| PII/log safety | Notes are bounded, control-character stripped, and email/phone redacted. Security records contain no payload, raw note, or raw case key. |
| Kill switch | Operations/history remains readable while disabled; stale-claim recovery and all other Duty Coverage mutations remain blocked. |
| Immutability | Database triggers reject update/delete of domain events and security-denial events. |

## 3. Concurrency and Replay Matrix

- planned and emergency apply continue to use revision CAS, unique roster
  constraints, deterministic claim tokens, request checksums, and immediate SQLite
  transactions;
- double click, different request key, stale revision, competing candidate roster,
  and injected rollback boundaries remain covered by Phase 1–7 regression;
- the Phase 8 two-admin race opens two database connections against the same stale
  claim: exactly one CAS winner clears the claim, the loser receives
  `coverage_stale_revision`, exactly one recovery event is appended, and roster row
  count remains unchanged;
- timeout/database-lock responses remain retryable and never claim successful
  roster mutation.

## 4. Stale Apply-Claim Recovery Contract

Recovery is allowed only when all conditions hold:

1. feature and tenant entitlement permit mutation;
2. actor can view the case, is within site scope, and has mode-equivalent apply
   permission;
3. explicit confirmation, bounded/redacted reason, and current revision are sent;
4. the claim is at least 15 minutes old and the case remains in the pre-apply state;
5. `replacement_roster_id` and `applied_at` are empty;
6. no tenant roster has `source='duty_coverage'` and this case reference;
7. no applied or roster-mutation event exists for the case;
8. the CAS still matches the exact claim token and revision.

The command clears only claim metadata, increments the case revision, and appends
`STALE_APPLY_CLAIM_RECOVERED` with a claim-token checksum and proof summary. It
never creates, updates, deletes, unlocks, or restores an `employee_rosters` row.

## 5. Metrics, Alerts, Consistency, and Audit

The operations snapshot provides case counts by mode/status, event counts, apply
claim/success/failure counters, emergency/review/locked-override/cancel/
recovery counters, average minutes to candidate selection/confirmation/apply,
security denial distribution, blocker distribution, consistency issue count, and
stale-claim count.

Alerts cover overdue emergency review, applied-case/roster inconsistency, stale
claim, repeated emergency for an employee/site in 30 days, and a security-denial
spike. The consistency checker validates tenant-bound roster presence,
`source='duty_coverage'`, exact case source reference, and equality with the
persisted after snapshot.

Candidate preview and idempotent replay remain side-effect-free. Therefore
no-candidate rate and replay volume are reported explicitly as unavailable rather
than fabricated; production request instrumentation and representative load
calibration remain Phase 9 work.

## 6. Automated Verification

Final local results:

```text
Phase 8 focused security/concurrency/observability: 4 PASS, 0 FAIL, 0 SKIP in 16.02s
Duty Coverage Phase 1–8 non-browser:              50 PASS, 0 FAIL, 0 SKIP in 182.22s
Duty Coverage Chromium browser flows:             2 PASS, 0 FAIL, 0 SKIP in 64.05s
Attendance/Timesheet/Overtime/Payroll/Rotation:   58 PASS, 0 FAIL, 0 SKIP in 146.65s
Static syntax and whitespace checks:             PASS
```

No test touched the repository's real database or tenant 19 runtime data.

## 7. Residual Boundary

Local SQLite proves the checked-out code only. PostgreSQL locking, hosted route
behavior, production-scale candidate-search instrumentation, durable notification
outbox/retry, external alert delivery, backup/restore rehearsal, and operator
runbook remain unproven. Those are Phase 9 or target-environment concerns. Phase 8
does not deploy, mutate real tenant data, auto-correct downstream evidence, or
start Phase 9.
