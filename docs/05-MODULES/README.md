---
title: Canonical Module Index
document_type: reference
status: ACTIVE
module: repository
last_verified: 2026-09-07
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

Read only the module relevant to the task. Each module has exactly one canonical document.

| Module | Status | Canonical document | Owner / boundary | Main dependencies | Active execution | ADR | Superseded legacy sources |
|---|---|---|---|---|---|---|---|
| SaaS Platform | PARTIAL | [saas-platform.md](saas-platform.md) | tenant/package/module/access | auth, database | external production proof only | [ADR-001](../04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md) | workforce core phase docs |
| Organization | PARTIAL | [organization.md](organization.md) | hierarchy/master structure | SaaS Platform | none | ADR-001 | organization roadmap/audits |
| Project Workspace | PARTIAL | [project-workspace.md](project-workspace.md) | validated Site context and contextual multi-entrypoint UI | Organization, Employee, Assignment, PKWT, Roster, Attendance, Timesheet & Overtime, Payroll, Reporting | [Batch 4 technical complete locally](../06-EXECUTION/active-roadmaps/project-workspace.md) | ADR-001/003/004/005 | project workspace audit/blueprint |
| Employee | PARTIAL | [employee.md](employee.md) | identity/profile/lifecycle | Organization | none | [ADR-002](../04-DECISIONS/ADR-002-employee-identity-lifecycle-owner.md) | Employee phase roadmaps |
| Assignment | PARTIAL | [assignment.md](assignment.md) | dated deployment | Employee, Organization | [roadmap](../06-EXECUTION/active-roadmaps/assignment-deployment.md) | [ADR-003](../04-DECISIONS/ADR-003-assignment-separate-dated-domain.md) | assignment TODO/integration plans |
| Shift & Work Mode | PARTIAL | [shift-work-mode.md](shift-work-mode.md) | roster/schedule resolution | Assignment | [external pilot](../06-EXECUTION/active-roadmaps/shift-rotation-crew-outsource.md) | [ADR-004](../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md) | roadmap 79, R0-R7, design history |
| Attendance | PARTIAL | [attendance.md](attendance.md) | event and calculation facts | Shift & Work Mode | device/deployment proof only | [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md) | attendance audits/roadmaps |
| Leave | PARTIAL | [leave.md](leave.md) | leave policy/request/approval | Employee, Attendance | none | ADR-005 | historical attendance docs |
| Timesheet & Overtime | PARTIAL | [timesheet-overtime.md](timesheet-overtime.md) | review, approval, locks | Attendance | target-environment operations | ADR-005 | cutoff/roadmap records |
| Payroll | PARTIAL | [payroll.md](payroll.md) | final payroll calculation | Timesheet & Overtime | production cutover | ADR-005 | payroll roadmaps |
| PKWT | PARTIAL | [pkwt.md](pkwt.md) | fixed-term contracts | Employee | none | ADR-002 | PKWT audit/roadmap |
| Reporting | PARTIAL | [reporting.md](reporting.md) | read-only projections/exports | all operational domains | downstream parity | ADR-001/005 | advanced reporting roadmap |
| Patrol Ops | PARTIAL | [patrol-ops.md](patrol-ops.md) | optional patrol/guard-tour add-on | SaaS Platform, Employee | production proof | ADR-001 | legacy patrol roadmaps |

