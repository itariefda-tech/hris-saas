---
title: HRIS SaaS Module Status
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes:
  - docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md
  - docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md
code_references:
  - app.py
  - services/
  - migrations/
  - tests/
---

# HRIS SaaS Module Status

Statuses are conservative and evidence-based. `PARTIAL` means active runtime capability exists but at least one material rollout, consumer, external-proof, or workflow gap remains.

| Module | Status | Canonical Document | Last Verified | Dependencies | Active Concern | Next Action |
|---|---|---|---|---|---|---|
| SaaS Platform | PARTIAL | [saas-platform.md](05-MODULES/saas-platform.md) | 2026-08-21 | database, auth | Approval Routing Phase 0–7 local default-off implementation complete; no active tenant policy or external rollout | Complete Phase 8 security/operations evidence before any tenant rollout. |
| Organization | PARTIAL | [organization.md](05-MODULES/organization.md) | 2026-08-10 | SaaS Platform | none | Validate full tenant-isolated UI persistence when next changed. |
| Employee | PARTIAL | [employee.md](05-MODULES/employee.md) | 2026-08-24 | Organization | XLSX Review Buffer complete locally; template/validator hardening Phase 12–18 planned after operational false-rejection evidence | Execute Phase 12 forensic audit and synthetic non-PII reproduction; keep external rollout HOLD through Phase 18 UAT/sign-off. |
| Assignment & Deployment | PARTIAL | [assignment.md](05-MODULES/assignment.md) | 2026-08-10 | Employee, Organization | canonical convergence | Continue the single active Assignment roadmap. |
| Shift & Work Mode | PARTIAL | [shift-work-mode.md](05-MODULES/shift-work-mode.md) | 2026-08-17 | Assignment | external Rotation/Crew pilot; Duty Coverage Phase 10 local tenant-19 rollout complete, external go-live on hold | Provide staging/production target, credentials, change window, named backup/incident owners, operator feedback, and Product/HR/Operations sign-off. |
| Attendance | PARTIAL | [attendance.md](05-MODULES/attendance.md) | 2026-08-10 | Shift & Work Mode | device/deployment boundary | Re-run scoped local gate after documentation moves; keep device evidence separate. |
| Leave | PARTIAL | [leave.md](05-MODULES/leave.md) | 2026-08-10 | Employee, Attendance | none | Preserve request/approval and attendance-blocking boundary. |
| Timesheet & Overtime | PARTIAL | [timesheet-overtime.md](05-MODULES/timesheet-overtime.md) | 2026-08-10 | Attendance | lock/approval operations | Verify approval and lock flow in target environment before payroll cutover. |
| Payroll | PARTIAL | [payroll.md](05-MODULES/payroll.md) | 2026-08-10 | Attendance, Timesheet, Overtime | production cutover | Preserve official calculation authority and complete external cutover proof. |
| PKWT | PARTIAL | [pkwt.md](05-MODULES/pkwt.md) | 2026-08-10 | Employee | none | Expand only from verified service/migration contracts. |
| Reporting | PARTIAL | [reporting.md](05-MODULES/reporting.md) | 2026-08-10 | operational domains | downstream parity | Verify each report against its canonical domain owner. |
| Patrol Ops | PARTIAL | [patrol-ops.md](05-MODULES/patrol-ops.md) | 2026-08-10 | SaaS Platform, Employee | optional add-on | Keep add-on gating and production evidence explicit. |
