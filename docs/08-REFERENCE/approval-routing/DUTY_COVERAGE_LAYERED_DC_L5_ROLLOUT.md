---
title: Duty Coverage Layered Approval DC-L5 Local Rollout Evidence
document_type: evidence
status: HISTORICAL
module: shift-work-mode
concern: duty-coverage-layered-approval
phase: DC-L5
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - tests/test_duty_coverage_phase1_foundation.py
  - tests/test_duty_coverage_phase10_rollout.py
  - tests/test_duty_coverage_phase9_operational.py
  - tests/test_duty_coverage_layered_dc_l4.py
  - tests/test_duty_coverage_layered_dc_l4_playwright_e2e.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE10_ROLLOUT_HANDOVER.md
---

# Duty Coverage Layered Approval DC-L5 Local Rollout Evidence

## Boundary

This evidence is limited to local, disposable SQLite fixtures. The shared fixture
patches `app.DB_PATH` to a pytest `tmp_path`; it provisions synthetic tenants only.
No active development database, tenant entitlement, external service, scheduler, or
hosted environment was mutated by this verification.

## Verification

The following local matrix completed on 2026-08-20:

```text
Duty Coverage Phase 1–10, Routing, DC-L2/DC-L4, Supervisor/Employee/Admin browser,
Leave, Attendance, Overtime, Payroll, and Rotation downstream:
140 PASS, 0 FAIL, 0 SKIP in 986.27s

Timesheet, Assignment, Shift Assignment, and approval-notification downstream:
44 PASS, 0 FAIL, 0 SKIP in 126.02s

Combined pytest result:
184 PASS, 0 FAIL, 0 SKIP in 1112.29s (18m32s)
```

The matrix includes default-off behavior, tenant/scope/role denial, stale/retry,
SLA takeover guard, planned Apply, emergency `REVIEW_PENDING` lifecycle, recovery,
notification outbox, Chromium desktop/mobile paths, and downstream authority checks.

`tests/test_duty_coverage_phase9_operational.py` and
`tests/test_duty_coverage_phase10_rollout.py` rehearse native SQLite backup/restore
on temporary files. They prove integrity `ok`, zero foreign-key findings, migration
idempotence, restored count parity, and synthetic pilot cleanup/recovery.

## Documentation validation

`python scripts/validate_docs.py` still reports five invalid `COMPLETE` statuses in
pre-existing Employee Import evidence records (Phase 4 through Phase 8). The eight
Approval Routing evidence records touched by this effort were normalized to valid
lifecycle statuses. The five remaining failures are outside Duty Coverage/DC-L5 and
are not treated as a product/runtime regression.

## Rollout decision

Local readiness is **PASS**, but external rollout remains **HOLD**. Missing evidence:

- authorized target tenant/type/scope pilot with real operational ownership;
- named Product, HR, Operations, incident, and rollback authority;
- hosted database backup/restore and scheduler/alert delivery proof where applicable;
- operator feedback for Admin, Coordinator, Supervisor, and emergency reviewer;
- explicit external sign-off.

No tenant policy or feature entitlement was enabled by this DC-L5 verification.

## Tenant 19 clone-pilot rerun

On 2026-08-20, an explicitly authorized rerun used the Phase 10 disposable harness
retargeted to tenant `19` and Site `20`. It completed planned/emergency coverage,
backup/restore, kill-switch, IDOR, outbox, and cleanup/recovery with `2 PASS, 0 FAIL,
0 SKIP` in 16.64s. It did not mutate the active database. Post-run active-db check:
integrity `ok`, zero foreign-key errors, and zero tenant-19 cases/events/outbox/
rosters. External rollout remains `HOLD` pending the named owner sign-offs.
