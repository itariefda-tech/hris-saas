---
title: Evidence Index
document_type: reference
status: ACTIVE
module: repository
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - tests/
---

# Evidence Index

Evidence records describe completed checks, migrations, handovers, audits, or snapshots. They are not implementation authority. Current behavior must be verified against canonical docs, runtime, schema/migration, and tests.

- `completion-records/` — completed implementation/handover records.
- `migration-verification/` — dry-run and migration evidence.
- `regression-reports/` — dated regression/data-quality reports.
- `documentation-audit/` — historical audit and current consolidation evidence.

## Documentation governance

- [2026-09-09 consolidation and legacy cleanup](documentation-audit/20260909-documentation-consolidation.md)
  — evidence-first reclassification, canonical hierarchy repair, confirmed drift
  correction, and deletion/move record.

Recent evidence:

- [Android dashboard request UAT audit](regression-reports/20260929-android-request-uat.md) — eight Leave/correction mappings, stable retry IDs, direction-preserving history, overnight correction date, routed approval, local verification and physical-device/UAT boundaries.
- [Employee Capability Phase 4 local deprecation evidence](regression-reports/20260925-employee-capability-phase4-deprecation-evidence.md) — configuration-only telemetry, fail-closed zero-use report, PII-free rollback fingerprints, disposable savepoint rehearsal, and preserved Android Attendance boundary.
- [Duty Coverage Compensation local closure and operator UAT pack](regression-reports/20260831-duty-coverage-compensation-local-closure-uat.md) — local Phase 0–6 engineering closure, focused 8-PASS UAT rerun, residual gaps, and pending external acceptance gates.
- [Work Time Exception Phase 0 contract and ownership audit](regression-reports/20260831-work-time-exception-phase0-contract-audit.md) — frozen on-read projection, exception lifecycle, source-driven SLA, permission boundary, and performance target for Phase 1.
- [Work Time Exception Phase 1 read projection regression](regression-reports/20260831-work-time-exception-phase1-read-projection.md) — tenant-safe GET projection, permission/scope/keyset/performance evidence, and downstream regression boundary.
- [Work Time Exception Phase 2 operator inbox regression](regression-reports/20260831-work-time-exception-phase2-operator-inbox.md) — Work Time binder UI, canonical detail/deep-link, reload/mobile/accessibility/retry evidence, and the deliberate no-fake-history boundary.
- [Work Time Exception Phase 3 SLA and notification regression](regression-reports/20260831-work-time-exception-phase3-sla-notification.md) — source-owned SLA projection, tenant-safe event delivery outbox, dedupe/retry/exhausted observability, and no-auto-approval evidence.
- [Work Time Exception Phase 4 reconciliation and export regression](regression-reports/20260831-work-time-exception-phase4-reconciliation-export.md) — canonical Attendance-to-Payroll chain, SO origin/replacement reconciliation, immutable Payroll handling, tenant-safe CSV, and browser/performance evidence.
- [Work Time Exception Phase 5 local verification and synthetic pilot](regression-reports/20260831-work-time-exception-phase5-local-verification-pilot.md) — 90-pass cross-owner regression, concurrency/deduplication, restored outbox recovery, operational CLI, synthetic operator checklist, and explicit external HOLD gates.
