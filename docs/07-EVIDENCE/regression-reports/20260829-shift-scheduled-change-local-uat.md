---
title: Shift Scheduled Change Local Controlled UAT
document_type: evidence
status: COMPLETE
module: shift-work-mode
concern: scheduled-crew-change
environment: disposable-local-sqlite
verified_at: 2026-08-29
verified_against_commit: worktree
canonical_references:
  - ../../05-MODULES/shift-work-mode.md
  - ../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
code_references:
  - ../../../app.py
  - ../../../migrations/20260829_shift_scheduled_change_v1.sql
  - ../../../tests/test_shift_scheduled_change_v1.py
---

# Shift Scheduled Change Local Controlled UAT

This record is implementation evidence, not canonical architecture and not proof of
staging/production rollout.

## Authorized boundary

- Target: isolated disposable local SQLite database.
- No `.env` value, active application database, customer/employee operational data,
  external host, production service, or deployment command was used.
- Workflow authority remained `employee_rosters` under ADR-004.

## Migration and recovery evidence

- Preflight ready: yes.
- Partial schema: no.
- Preflight checksum:
  `32f8dc090d6b9a38c1e3f594cc6b885d0f6e2d9c5d03810d9e82eb59380192d4`.
- Additive migration apply: passed.
- Idempotent migration replay: passed.
- `PRAGMA integrity_check`: `ok` before and after native SQLite backup.
- `PRAGMA foreign_key_check`: zero violations before and after backup restore.
- Restored workflow tables: `shift_scheduled_changes` and
  `shift_scheduled_change_events`.
- SQL migration was also executed twice on a disposable fixture and remained
  repeatable.

## Controlled operator flow

Dedicated test command:

```text
.venv/bin/python -m pytest -q tests/test_shift_scheduled_change_v1.py
```

Initial result: 9 PASS, 0 FAIL, 0 SKIP in 70.46 seconds. A follow-up production
preflight exposed a historical non-zero FK baseline, so the migration guard was
aligned with the canonical deploy invariant: capture before, reject only newly
introduced violations, and report before/after counts. The added disposable baseline
test passed; the dedicated suite became 10 PASS, 0 FAIL, 0 SKIP.

Proven behavior:

- requester creates a persisted checksum-bound two-Employee Crew swap preview;
- requester self-approval is denied;
- a different `manage_schedule` actor approves;
- the same approver applies membership and roster mutations atomically;
- old membership ends on D-1 and target membership starts on D;
- retry is idempotent and does not duplicate membership or roster rows;
- route, CSRF, permission, tenant scope, persistence, and browser reload are connected;
- Chromium desktop/mobile renders the binder tab, date controls, dynamic move rows,
  and no horizontal body overflow;
- manual source, Final/locked, canonical publication evidence, and Attendance snapshot
  preserve the roster and block the full request;
- forced roster mutation failure rolls back membership mutations and leaves the
  request approved;
- exact before/after evidence is retained and Work Plan resolves the revised
  canonical roster.

## Dependency and downstream regression

Non-browser command covered Rotation RCR-1 through RCR-5, roster publication,
Employee roster identity, Work Plan, and Attendance Calculation.

Result: 65 PASS, 0 FAIL, 3 DESELECTED in 301.45 seconds. The three deselected tests
are existing browser cases; the new workflow Chromium case passed in the dedicated
controlled UAT above.

Checkpoint total: 75 unique PASS, 0 FAIL. A focused follow-up Rotation/Publication
gate passed 51 tests with 0 failures and 1 existing browser case deselected. Static
gates also passed for Python syntax,
JavaScript syntax, diff whitespace, documentation links, and migration SQL presence.

## Remaining boundary

- No named external non-production target was supplied, so no target migration or
  external UAT was executed.
- No promotion to `main`, deployment, production mutation, or real Attendance data
  verification is represented by this evidence.
- Before operational enablement, use a named non-production tenant/site, assign
  requester/approver/PIC, capture target-native backup and restore evidence, and
  obtain Product/HR/Operations sign-off.
