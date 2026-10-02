# Field Supervisor Batch 1 — Local Evidence

Date: 2026-10-03
Scope: F2 + F3 + F4, local disposable databases and Android debug build.

## Implemented

- Admin creates a Site DANRU mandate only from a READY diagnostic proving the
  effective Position Reports To chain, Assignment, Crew membership, and Crew leader.
- `coordinator_primary` lets the assigned Employee DANRU make the final Leave decision.
- `admin_direct` provides the configured central fallback when a Site has no DANRU.
- Employee Android exposes `Persetujuan Tim` through server capability, with inbox,
  detail, server eligible candidates, consent recording, approve, and reject.
- A DANRU final approval with replacement approves Leave, approves Duty Coverage,
  and applies the replacement to canonical `employee_rosters` in one savepoint.
- Existing Approval Routing databases are upgraded additively to accept the new route.

## Verification

- Focused end-to-end/browser/API set: `5 passed in 107.79s`.
- Combined backend regression:
  `tests/test_approval_routing_phase2_foundation.py`,
  `tests/test_approval_routing_phase3_absence_coverage.py`,
  `tests/test_employee_duty_coverage_phase6_integration.py`, and
  `tests/test_field_supervisor_diagnostic_f1.py`:
  **44 passed in 652.75s; 0 failed; 0 skipped**.
- Python compile check: PASS.
- Android `compileDebugKotlin`, `testDebugUnitTest`, and `assembleDebug`: PASS.
- Android `lintDebug --rerun-tasks`: PASS. The first lint run found one ignored
  `local.properties` path escaping issue; the local path was escaped and the rerun passed.

## Boundaries

- No production policy was activated, no live migration was run, and no deployment
  or Git publication was performed.
- Physical Android device UAT, dedicated approval history, mandate revoke workflow,
  central fallback replacement selection, emergency handling, and complete case
  reporting remain in F5/F7.
