---
title: Shift and Work Mode
document_type: canonical
status: ACTIVE
module: shift-work-mode
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md
  - docs/90-ARCHIVE/superseded-audits/work-mode/WORK_MODE_CURRENT_STATE_AUDIT.md
code_references:
  - app.py
  - services/duty_coverage.py
  - migrations/20260816_duty_coverage_phase1.sql
  - tests/test_duty_coverage_phase1_foundation.py
  - tests/test_duty_coverage_phase2_candidates.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE2_CANDIDATE_PREVIEW.md
  - tests/test_duty_coverage_phase3_planned.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE3_PLANNED_COORDINATION.md
  - tests/test_duty_coverage_phase4_apply.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE4_CANONICAL_APPLY.md
  - tests/test_duty_coverage_phase5_emergency.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE5_EMERGENCY_REVIEW.md
  - tests/test_shift_rotation_crew_rcr1.py
  - tests/test_shift_rotation_preview_rcr2.py
  - tests/test_work_mode_r0_observability.py
---

# Shift and Work Mode

Owns shift master data, versioned work-mode policies, daily roster, work-plan
resolution, snapshots, and review/audit contracts. `employee_rosters` is the dated
schedule authority. Runtime resolution is roster-only: Assignment and legacy Site
Shift availability are not schedule fallbacks. Dated Assignment remains a separate
eligibility/context owner for authoring workflows.

Rotation/Crew is a deterministic planning tool: template and effective membership produce preview/checksum/batch output, which applies into the canonical roster with existing-data precedence and tenant/site scope. It cannot become a second schedule authority.

Status is `PARTIAL`: RCR-0 through RCR-5 and a local disposable rehearsal are
complete; external pilot evidence remains pending. Duty Coverage/Tukar Jaga Phase 0
contract freeze, Phase 1 additive foundation, Phase 2 read-only candidate preview,
Phase 3 planned coordination, Phase 4 atomic planned apply, and Phase 5 emergency
apply/review are complete locally. Workflow UI, notification delivery,
recovery/downstream review enforcement, and target-environment migration remain
pending. Planned/emergency apply writes only the replacement schedule to canonical
`employee_rosters`, using the replacement Assignment and target duty context while
preserving the original roster plus Leave/Assignment/Attendance/downstream owners.
Missing replacement rosters are inserted; unlocked off-day rows are transformed in
place; and locked off-day rows require the dedicated emergency permission, retain
their exact lock, fail closed on Attendance evidence, and enter mandatory
retrospective review with a 24-hour SLA. Scheduled non-off-day rows remain blockers.
