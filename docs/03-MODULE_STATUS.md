---
title: HRIS SaaS Module Status
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-11-03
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

`FUNCTIONAL` means the canonical software flow passed minimum-sufficient certification;
manual qualifiers remain explicit and do not imply production readiness. `PARTIAL` means
a material rollout, external-proof, legacy-convergence, or workflow gap remains. Detailed feature status is in the
[current application map](00-CURRENT-APPLICATION-MAP.md); this table is only an index.

Employee Capability has an explicit, backup-gated physical policy-storage migration.
Existing databases must follow the [maintenance runbook](08-REFERENCE/employee-capability-storage-migration.md)
before starting this code. Local copy/drop rehearsals do not certify live migration or UAT.
Halaman modul legacy Policies pada Work Rules telah dieliminasi dan seluruh pengaturan fasilitas dipusatkan pada Employee Capability (`admin.employee_capabilities`), dengan navigasi Work Rules terdiri dari: Shift, Break Time, Holiday, dan Employee Capability. Akses ke URL legacy Policies secara otomatis diarahkan ke Employee Capability. Seluruh sub-halaman Global Work Rules kini dilengkapi toggle on/off KPI seragam yang persisten (localStorage `work_rules_kpi_state`) dan anti-flicker selaras dengan standar Organization dan Work Schedule.

| Module | Status | Canonical document | Current boundary / open gate |
|---|---|---|---|
| Android Mobile | PARTIAL / DEFAULT-OFF | [android-mobile-blueprint.md](05-MODULES/android-mobile-blueprint.md) | Backend/mobile foundation exists; live HTTPS account/device acceptance and external security/release review remain. |
| SaaS Platform | PARTIAL / RELEASE-CONDITIONED | [saas-platform.md](05-MODULES/saas-platform.md) | Release tooling is implementation-ready; clean `main`, target preflight, off-host backup, scheduler activation, and post-deploy health/proxy evidence remain final operator gates. |
| Organization | PARTIAL | [organization.md](05-MODULES/organization.md) | Client, canonical Site, and Organization Structure exist; preserve Site identity and validate target UI flows. |
| Recruitment | FUNCTIONAL | [recruitment.md](05-MODULES/recruitment.md) | Public Security Officer intake, private documents, tenant-scoped review, and one-way acceptance to Employee Draft are locally verified. Recruitment does not activate or assign Employees. |
| Employee | FUNCTIONAL | [employee.md](05-MODULES/employee.md) | Identity, readiness/activation, Position, lifecycle, import handoff, downstream Assignment and guarded uniform-size edits are locally certified. Historical FK debt remains excluded. |
| Bulk Operations (working method) | ACTIVE / LOCALLY VERIFIED SLICES | [Employee integration](05-MODULES/employee.md#bulk-operations-as-an-independent-working-method), [workspace contract](06-EXECUTION/active-roadmaps/bulk-operations-workspace.md) | Independent workspace under Features, alongside Calendar and Reports; Employee uniform matrix plus Assignment/Position/Employment/Roster commands. No new domain owner or Project-owned Bulk UI. Additional editable fields remain subject to proven service/validation contracts; operator UAT and release are separate. |
| Assignment & Deployment | FUNCTIONAL | [assignment.md](05-MODULES/assignment.md) | Employee-first effective deployment, Client/Site scope, overlap/replacement, and optional Position contract are certified. |
| Shift & Work Mode | FUNCTIONAL — MANUAL OPERATOR UAT PENDING | [shift-work-mode.md](05-MODULES/shift-work-mode.md) | Daily, bulk, Rotation, and Shift Swap (Danru delegation toggle & Superadmin fallback) writers converge on `employee_rosters`; target operator/publication acceptance remains. |
| Attendance | FUNCTIONAL — MANUAL DEVICE UAT PENDING | [attendance.md](05-MODULES/attendance.md) | Roster readiness → events → calculations is certified; physical GPS/camera/QR remains manual. |
| Leave | FUNCTIONAL | [leave.md](05-MODULES/leave.md) | Request lifecycle, canonical approval state, Attendance effect, and paid/unpaid Payroll effect are certified. |
| Timesheet & Overtime | FUNCTIONAL | [timesheet-overtime.md](05-MODULES/timesheet-overtime.md) | Generate/review/approve/lock, Auto-First Overtime (Pre/Post-checkout, Pre/Post-Duty Darurat, Overtime Period Lock), fallback manual terisolasi, tab 03 Kontrol & Audit (Exception Radar dengan sync `overtime_authorizations` + Audit & Export), dan Payroll/Client/DSBEV1 cross-layer verified locally. |
| Payroll | FUNCTIONAL — OPERATOR/POLICY ACCEPTANCE PENDING | [payroll.md](05-MODULES/payroll.md) | Existing Payroll preserves locked Timesheet/Overtime authority. Setup Policy directly updates `sites.payroll_calculation_scheme` and persists versioned configuration revisions officially in the database, directly active for calculation readiness. Official PPU BPJS 2026 setup uses Project minimum wage/NPP/risk defaults and Employee reported wages/participation snapshots, validates Employee Finance and feeds Generate with versioned BPJS calculation. Official PPh21 TER/annual reconciliation and Project/Employee setup are installed and verified by automated tests. Compensation rates follow approval lifecycle, and Generate produces payroll record drafts for operator review prior to final Approve. |
| PKWT | PARTIAL | [pkwt.md](05-MODULES/pkwt.md) | Exact Employee identity and period containment exist; target-environment operation remains. |
| Reporting | PARTIAL | [reporting.md](05-MODULES/reporting.md) | Read-only projections/exports exist; each report still requires parity with its domain owner. |
| Patrol Ops & Guard Tour | PARTIAL / ADD-ON | [patrol-ops.md](05-MODULES/patrol-ops.md) | Guard Tour is connected to Employee V1/V2, Android, and Admin/Superadmin on the canonical patrol domain; production/device acceptance remains explicit. |

## Excluded WIP

Project Workforce / Project Workspace is intentionally not listed as a canonical module.
Its current code and surviving documentation are isolated as an
[active WIP execution concern](06-EXECUTION/active-roadmaps/project-workspace.md), and
must not be used to redefine baseline domain ownership.
