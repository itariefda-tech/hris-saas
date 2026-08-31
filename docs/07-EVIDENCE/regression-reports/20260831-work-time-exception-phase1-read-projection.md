---
title: Work Time Exception Phase 1 Read Projection Regression
document_type: evidence
status: ACTIVE
module: cross-module
concern: work-time-exception-reconciliation
environment: disposable-local-sqlite
verified_at: 2026-08-31
verified_against_commit: worktree
canonical_references:
  - ../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - ../../04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - ../../06-EXECUTION/active-roadmaps/work-time-exception-reconciliation.md
code_references:
  - ../../../app.py
  - ../../../services/work_time_exceptions.py
  - ../../../tests/test_work_time_exception_phase1.py
---

# Work Time Exception Phase 1 Read Projection Regression

## Result

Phase 1 selesai lokal sebagai additive read-only projection:

```text
canonical owners
-> bounded tenant-scoped normalization
-> GET /api/work-time/exceptions
-> no schema/domain mutation
```

Focused suite:

```text
.venv/bin/python -m pytest -q tests/test_work_time_exception_phase1.py
4 PASS, 0 FAIL, 0 SKIP
```

Combined owner regression:

```text
.venv/bin/python -m pytest -q \
  tests/test_work_time_exception_phase1.py \
  tests/test_canonical_timesheet_ds3.py \
  tests/test_overtime_engine_ds4.py \
  tests/test_payroll_source_ds5.py \
  tests/test_approval_routing_phase7_timesheet.py \
  tests/test_approval_routing_phase7_overtime.py
23 PASS, 0 FAIL, 0 SKIP dalam 97,03 detik
```

## Proven contract

- tenant and requested Client/Site scope fail closed;
- Employee role cannot access the endpoint;
- Attendance and Payroll families are omitted without their view permission;
- POST is unavailable (`405`) and GET performs zero database change;
- exception key is PII-free and remains stable when source revision changes;
- period, owner, severity, limit, and opaque cursor validation are bounded;
- keyset pages have no duplicate row;
- 1.000 Employee/Timesheet source fixture returns at most 200 rows under the
  1,5-second target with at most 12 SELECT statements and no per-row query;
- ADR-004 Roster authority and ADR-005 Attendance-to-Payroll chain are unchanged.

## Residual boundary

- Phase 1 has no browser UI; loading/empty/error/mobile/keyboard/ARIA remain Phase 2.
- Projection is current-state only. Resolved history is not persisted by design.
- Export, SLA escalation, notification, and reconciliation UI remain later phases.
- PostgreSQL behavior is not proven by this SQLite evidence.
- No production data, policy, schema, or external environment was changed.
