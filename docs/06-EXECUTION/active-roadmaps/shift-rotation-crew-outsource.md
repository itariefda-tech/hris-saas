---
title: Shift Rotation and Crew External Pilot
document_type: execution
status: IN_REVIEW
module: shift-work-mode
concern: shift-rotation-crew-external-pilot
owner: scheduling
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
code_references:
  - app.py
  - tests/test_shift_rotation_crew_rcr1.py
  - tests/test_shift_rotation_preview_rcr2.py
  - tests/test_shift_rotation_scale_handover_rcr5a.py
---

# Shift Rotation and Crew External Pilot

## Scope

Collect external pilot evidence for the already implemented Rotation & Crew workflow. Do not add another schedule authority or reopen completed RCR-0 through RCR-5 implementation.

## Completed baseline

- RCR-0 through RCR-5: complete.
- Local disposable migration/rehearsal: green at the recorded implementation checkpoint.
- Canonical output: `employee_rosters` under [ADR-004](../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md).
- Operator and migration/rollback references are under `docs/08-REFERENCE/shift/`.

## Remaining pilot work

- [ ] Select an explicitly approved non-production tenant/site and pilot date window.
- [ ] Record preflight data/checksum and confirm existing-roster precedence.
- [ ] Run preview with representative overnight/off-day rotation and effective Crew membership.
- [ ] Apply the approved batch and assert tenant/site scope, idempotent retry, audit events, and reload persistence.
- [ ] Verify Attendance readiness resolves the applied roster without reading a parallel rotation schedule.
- [ ] Exercise operational rollback; use schema rollback only if zero-use criteria are proven.
- [ ] Store pilot evidence under `docs/07-EVIDENCE/` and update module status.

## Acceptance and exit criteria

- Pilot has explicit tenant/site/date scope and isolated evidence.
- Preview and applied output match the recorded checksum.
- Existing roster rows are not silently overwritten.
- Retry is idempotent and audit history is retained.
- Attendance consumes canonical roster output.
- Rollback path is evidenced and limitations are documented.

## Blocker

External environment and owner-approved pilot data are required. Local automation cannot close this concern.
