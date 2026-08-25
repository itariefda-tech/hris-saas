---
title: HRIS SaaS Module Status
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-08-25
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
| Employee | PARTIAL | [employee.md](05-MODULES/employee.md) | 2026-08-25 | Organization, SaaS Platform | XLSX Phase 18 external gates remain; bulk Phase H–K selection, atomic Movement Draft, canonical Resign, soft Archive, and unique expiring assisted-account provisioning are complete locally; assisted login remains locked pending onboarding and legacy Client Dashboard convergence remains absent | Implement Phase L onboarding-only photo/password gate; keep deployment and external account mutation off until Phase M rollout evidence and explicit approval. |
| Assignment & Deployment | PARTIAL | [assignment.md](05-MODULES/assignment.md) | 2026-08-24 | Employee, Organization, PKWT | Phase A–F complete locally: readiness/activation, Employee-first schema rehearsal, selector/API/list/reload, PKWT/downstream convergence, Chromium hard reload, concurrency, and Import handoff are proven in 122 tests; non-disposable cutover remains | Prepare controlled migration/deployment plan with backup, preview, recovery owner, target smoke, sign-off, and explicit approval. |
| Shift & Work Mode | PARTIAL | [shift-work-mode.md](05-MODULES/shift-work-mode.md) | 2026-08-24 | Assignment | Employee-first Work Plan read proven; external Rotation/Crew pilot and Duty Coverage external go-live remain on hold | Provide staging/production target, credentials, change window, named backup/incident owners, operator feedback, and Product/HR/Operations sign-off. |
| Attendance | PARTIAL | [attendance.md](05-MODULES/attendance.md) | 2026-08-24 | Shift & Work Mode | Employee-first identity/account link and Assignment Phase F regression proven; physical device/deployment boundary remains | Keep physical device and target-environment evidence separate from local Assignment completion. |
| Leave | PARTIAL | [leave.md](05-MODULES/leave.md) | 2026-08-10 | Employee, Attendance | none | Preserve request/approval and attendance-blocking boundary. |
| Timesheet & Overtime | PARTIAL | [timesheet-overtime.md](05-MODULES/timesheet-overtime.md) | 2026-08-24 | Attendance | Employee-ID authority regression proven; target lock/approval operations remain | Verify approval and lock flow in target environment before payroll cutover. |
| Payroll | PARTIAL | [payroll.md](05-MODULES/payroll.md) | 2026-08-24 | Attendance, Timesheet, Overtime | exact Employee ID canonical authority proven; production cutover remains | Preserve official calculation authority and complete external cutover proof. |
| PKWT | PARTIAL | [pkwt.md](05-MODULES/pkwt.md) | 2026-08-24 | Employee, Assignment | exact identity and period containment passed Assignment Phase F regression; UI/external operations remain | Verify target-environment PKWT operations during separately approved cutover. |
| Reporting | PARTIAL | [reporting.md](05-MODULES/reporting.md) | 2026-08-10 | operational domains | downstream parity | Verify each report against its canonical domain owner. |
| Patrol Ops | PARTIAL | [patrol-ops.md](05-MODULES/patrol-ops.md) | 2026-08-10 | SaaS Platform, Employee | optional add-on | Keep add-on gating and production evidence explicit. |
