---
title: Canonical Module Index
document_type: reference
status: ACTIVE
module: repository
last_verified: 2026-09-12
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md
code_references:
  - app.py
  - services/
  - tests/
---

# Canonical Module Index

Read only the module relevant to the task. Each baseline module has one canonical
document. Status details belong in [03-MODULE_STATUS.md](../03-MODULE_STATUS.md), and
the application-wide map belongs in
[00-CURRENT-APPLICATION-MAP.md](../00-CURRENT-APPLICATION-MAP.md).

| Module | Canonical document | Owner / boundary | Main dependency / ADR |
|---|---|---|---|
| Android Mobile | [android-mobile-blueprint.md](android-mobile-blueprint.md) | default-off client/API contract; no second business owner | SaaS, Employee, Assignment, Attendance |
| SaaS Platform | [saas-platform.md](saas-platform.md) | tenant/package/module/access | [ADR-001](../04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md) |
| Organization | [organization.md](organization.md) | Client, canonical Site, hierarchy/master structure | ADR-001 |
| Recruitment | [recruitment.md](recruitment.md) | applicant intake/review; controlled handoff only | Employee / ADR-002 |
| Employee | [employee.md](employee.md) | identity/profile/lifecycle/import | [ADR-002](../04-DECISIONS/ADR-002-employee-identity-lifecycle-owner.md) |
| Assignment | [assignment.md](assignment.md) | effective-dated deployment | [ADR-003](../04-DECISIONS/ADR-003-assignment-separate-dated-domain.md) |
| Shift & Work Mode | [shift-work-mode.md](shift-work-mode.md) | Work Rules and roster schedule | [ADR-004](../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md) |
| Attendance | [attendance.md](attendance.md) | event and calculation facts | [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md) |
| Leave | [leave.md](leave.md) | Leave policy/request/approval | Attendance / ADR-005 |
| Timesheet & Overtime | [timesheet-overtime.md](timesheet-overtime.md) | review, approval, locks | Attendance / ADR-005 |
| Payroll | [payroll.md](payroll.md) | final payroll calculation | Timesheet & Overtime / ADR-005 |
| PKWT | [pkwt.md](pkwt.md) | fixed-term contracts | Employee + Assignment / ADR-002 |
| Reporting | [reporting.md](reporting.md) | read-only projections/exports | operational domain owners |
| Patrol Ops | [patrol-ops.md](patrol-ops.md) | optional patrol/guard-tour add-on | SaaS + Employee / ADR-001 |

## WIP firewall

Project Workforce / Project Workspace is not a canonical module in this baseline. Its
surviving material is an
[active execution roadmap](../06-EXECUTION/active-roadmaps/project-workspace.md), not an
authority that can redefine Site, Assignment, Roster, Attendance, Work Time, or Payroll.
