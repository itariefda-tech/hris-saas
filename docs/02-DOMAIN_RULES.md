---
title: HRIS SaaS Domain Rules
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-09-09
verified_against_commit: 5e3724f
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

1. Every mutable business query and command is tenant-scoped. Global lookup is allowed
   only for an explicit platform-owner responsibility.
2. Package/module access and role/permission checks are separate gates. Passing one does
   not imply passing the others.
3. Company Profile readiness is an onboarding/operational gate; tests opening gated
   Admin routes must establish the prerequisite explicitly.
4. Employee owns identity and lifecycle profile. `employees.id` is the internal relation
   key and `employee_number` is the canonical business identifier; email and legacy User
   relation are compatibility/contact data, not identity authority.
5. Organization owns units, levels, grades, positions, and chart relationships.
   Assignment owns effective-dated operational deployment.
6. In outsourcing placement, `sites.id` is the canonical location identity. Site,
   Branch, Project, and Penempatan may be labels for that same Site; Client remains the
   separate commercial/customer owner.
7. `employee_rosters` is the only dated daily schedule authority. Missing roster is a
   blocker. Assignment and legacy Site Shift do not provide schedule fallback.
8. Rotation/Crew and Duty Coverage may preview or govern schedule changes, but accepted
   schedules converge on `employee_rosters`; publication records are evidence only.
9. Attendance events are immutable operational facts. Attendance Calculation is derived;
   correction and Leave approval act only through their owning workflows.
10. Payroll authority is `attendance_events -> attendance_calculations ->
    approved/locked Timesheet -> approved Overtime/locked period -> Payroll`. The
    official calculation source is `approved_timesheet_and_overtime`.
11. Project Workforce / Project Workspace is excluded WIP, not a canonical domain owner
    or a second persistence/writer layer.
12. Completion records prove a past checkpoint only. Roadmaps own future work only. ADRs
    own accepted decisions. Archive content owns no current behavior.
13. Runtime code, active schema/migration, and passing tests override stale prose.
    Conflicts must be recorded as documentation drift before implementation follows
    either side.
14. External production, hosted runner, scheduler registration, and physical-device
    claims require evidence from those environments.
