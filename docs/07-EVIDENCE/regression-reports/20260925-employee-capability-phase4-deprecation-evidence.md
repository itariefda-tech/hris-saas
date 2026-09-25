---
title: Employee Capability Phase 4 local deprecation evidence
document_type: evidence
status: COMPLETE-LOCAL-EXTERNAL-OBSERVATION-PENDING
module: employee/work-rules
last_verified: 2026-09-25
verified_against_commit: worktree
code_references:
  - app.py
  - tests/test_employee_capability_phase4.py
  - tests/test_employee_capability_phase3.py
  - tests/test_mobile_a4_a6_a7_delivery.py
---

# Employee Capability Phase 4 — local deprecation evidence

## Outcome

Phase 4 engineering is complete locally. It does not remove, rename, migrate, or
disable any legacy Attendance, Leave, Break, web, or Android contract. Production
zero-use remains unproven until a real observation window and external access logs are
reviewed.

## Implemented evidence controls

- Configuration route hits are recorded as `EMPLOYEE_CAPABILITY_ROUTE_HIT`.
- Canonical and compatibility writer calls are recorded as
  `EMPLOYEE_CAPABILITY_WRITER_USAGE`.
- Both use existing `audit_logs`; no migration file or telemetry table was added.
- Mobile Attendance today/check-in/checkout, employee Attendance check-in/out, and
  Break operational transitions are deliberately excluded from synchronous route
  telemetry.
- `employee-capability-phase4-report` reports canonical/legacy usage and always keeps
  `legacy_removal_allowed=false` while external evidence and explicit cutover approval
  are missing.
- Rollback snapshots contain table counts and SHA-256 fingerprints only; row payloads
  and Employee PII are not exported.
- `employee-capability-phase4-rehearsal` is triple-guarded for disposable databases and
  projects legacy availability inside a savepoint before rolling it back.

## Local verification

- `tests/test_employee_capability_phase4.py`: route and writer telemetry, fail-closed
  removal gate, snapshot restoration, legacy-table preservation, and CLI disposable
  guards.
- Focused capability/Android compatibility regression: **22 passed, 1 skipped,
  7 deselected**. The skip is the optional Playwright visual check; server-rendered UI,
  JavaScript syntax, and API contracts passed.
- `python -m py_compile app.py`: passed.
- Rehearsal result on disposable fixtures: `PASS`, rollback fingerprint restored, no
  production database mutation.

## Remaining external gate

The first production deployment starts evidence collection; it does not prove
zero-use. Legacy removal or full cutover requires a separately approved observation
window, external proxy/API-gateway access-log review, Android compatibility sign-off,
and a recoverable deployment plan. Until then, all compatibility endpoints, fields,
tables, and writers remain active.
