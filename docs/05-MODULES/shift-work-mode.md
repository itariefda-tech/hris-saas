---
title: Shift and Work Mode
document_type: canonical
status: ACTIVE
module: shift-work-mode
owner: scheduling
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md
  - docs/90-ARCHIVE/superseded-audits/work-mode/WORK_MODE_CURRENT_STATE_AUDIT.md
code_references:
  - app.py
  - tests/test_shift_rotation_crew_rcr1.py
  - tests/test_shift_rotation_preview_rcr2.py
  - tests/test_work_mode_r0_observability.py
---

# Shift and Work Mode

Owns shift master data, site availability, versioned work-mode policies, daily roster, work-plan resolution, snapshots, and review/audit contracts. `employee_rosters` is the dated schedule authority; governed assignment data is fallback only when a roster is absent.

Rotation/Crew is a deterministic planning tool: template and effective membership produce preview/checksum/batch output, which applies into the canonical roster with existing-data precedence and tenant/site scope. It cannot become a second schedule authority.

Status is `PARTIAL`: RCR-0 through RCR-5 and a local disposable rehearsal are complete; external pilot evidence remains pending. Refer to the one active execution document only for that pending concern.

