---
title: HRIS SaaS Domain Rules
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/69-hris-core-authority-hierarchy-decision.md
code_references:
  - app.py
  - services/employee/
  - services/assignment.py
  - services/organization.py
  - tests/
---

# HRIS SaaS Domain Rules

1. Every mutable business query and command is tenant-scoped. Global lookup is allowed only for an explicit platform-owner responsibility.
2. Package/module access and role/permission checks are separate gates. Passing one does not imply passing the others.
3. Company Profile readiness is an onboarding/operational gate; tests opening gated admin routes must establish the prerequisite explicitly.
4. Employee owns identity and lifecycle profile. `employee_id` is the internal relation key and `employee_number` is the canonical business identifier; email is compatibility/contact data, not identity authority.
5. Organization owns units, levels, grades, positions, and chart relationships. Assignment owns dated deployment to client/site/project context.
6. Daily work planning resolves from a canonical roster when present, with explicitly governed assignment fallback. Work-mode policies are versioned and must resolve tenant-safely.
7. Rotation/Crew may generate a preview/batch, but accepted schedules are persisted as `employee_rosters` and existing canonical roster data retains precedence.
8. Attendance events are immutable operational facts. Attendance calculation is derived; correction/leave approval changes eligibility or calculation inputs through its owning workflow.
9. Payroll authority is `attendance_events -> attendance_calculations -> approved/locked Timesheet -> approved Overtime/locked period -> Payroll`. The official calculation source is `approved_timesheet_and_overtime`.
10. Completion records prove a past checkpoint only. Roadmaps own future work only. ADRs own accepted architecture decisions. Archive content owns no current behavior.
11. Runtime code, active schema/migration, and passing tests override stale prose. Conflicts must be recorded as documentation drift before implementation follows either side.
12. External production, hosted runner, scheduler registration, and physical-device claims require evidence from those environments.

