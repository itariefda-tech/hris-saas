---
title: HRIS SaaS Module Status
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-09-07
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
| Android Mobile | PARTIAL | [android-mobile-blueprint.md](05-MODULES/android-mobile-blueprint.md) | 2026-09-01 | SaaS Platform, Employee, Assignment, Shift & Work Mode, Attendance | A0/A1 are complete locally; A2 build/device-smoke is green with its API 26/current-device matrix pending. A3 adds an HTTPS-only auth/bootstrap client, in-memory access token, Keystore-encrypted refresh/session/cache, serialized refresh, cached/offline/update-required states, and fail-closed revocation. Android unit 2 PASS, backend Mobile API fixture suite 12 PASS, and APK install/cold-launch on Android 13/API 33 are green. Live login/revocation UI acceptance is deferred because no endpoint is configured and `MOBILE_API_ENABLED=0` remains | Keep `MOBILE_API_ENABLED=0`; complete A2 device matrix and A3 live HTTPS test-account/device acceptance, then obtain external security/release review before distribution. |
| SaaS Platform | PARTIAL | [saas-platform.md](05-MODULES/saas-platform.md) | 2026-09-03 | database, auth | P0 tenant-wipe containment remains closed; a separate global Platform Owner `Back to Factory` reset is implemented locally with layered confirmation, mandatory dated verified SQLite backup, prebuilt canonical baseline, rollback, and forced logout. Product UI labels the customer scope as `Akun Bisnis` while canonical internals remain `tenant` | Keep tenant wipe contained; review and deploy the global reset separately, then run controlled target recovery/UAT before operational use. |
| Organization | PARTIAL | [organization.md](05-MODULES/organization.md) | 2026-09-02 | SaaS Platform | Client Create/Edit now requires only tenant-scoped Client Name; optional legal/contact/PIC fields may be completed later, while the minimal Client remains available as a Site parent | Run visual Client Create/Edit and Client -> Site UAT; preserve tenant and duplicate-name guards. |
| Project Workspace | PARTIAL | [project-workspace.md](05-MODULES/project-workspace.md) | 2026-09-07 | Organization, Employee, Assignment, PKWT, Shift & Work Mode, Attendance, Leave, Timesheet & Overtime, Payroll, Reporting | Batch 4 technical implementation is complete locally: Project Reports and exact-Site Attendance CSV are available; 20 focused Project tests plus 19 canonical financial regressions pass with no schema, migration, calculation, or writer added. Manual UAT and full multi-entrypoint mutation remain open | Run manual Batch 1–4 UAT, then design reusable canonical actions for a Project-owned Workforce experience. |
| Employee | PARTIAL | [employee.md](05-MODULES/employee.md) | 2026-08-30 | Organization, SaaS Platform | P1-A private decision pack is generated and validator-bound for 212 modified groups, 62 orphan-only groups, 3 ambiguous cases, and one policy over 67 history events; all 278 decisions remain pending and production mutation is explicitly unauthorized | Obtain named HR/data/audit-owner completion, run strict pack validation, then rehearse only the approved classes on a fresh disposable clone. |
| Assignment & Deployment | PARTIAL | [assignment.md](05-MODULES/assignment.md) | 2026-09-02 | Employee, Organization, PKWT | Phase A–F, Employee V2 projection, guarded production Phase C cutover, and local two-session Admin Assignment -> Employee hard-reload closure are complete; create now supports atomic bulk Employee placement, while required Position selection is sourced tenant-safely from active Organization Structure | Run visual desktop/mobile UAT for bulk Employee and Position selectors, then complete the controlled two-session operator UAT; address Employee-child FK debt separately. |
| Shift & Work Mode | PARTIAL | [shift-work-mode.md](05-MODULES/shift-work-mode.md) | 2026-08-29 | Assignment | Publication P0–P2 remains deployed. Perubahan Terjadwal code and additive schema are active online at `06487b285a14`; migration preserved the historical FK baseline at 878 and started both workflow tables empty. Local UAT is green at 75 unique PASS; first real two-actor UAT and external Rotation/Crew pilot remain | Run one controlled future-dated request with separate authorized requester/approver and capture operator sign-off. |
| Attendance | PARTIAL | [attendance.md](05-MODULES/attendance.md) | 2026-08-30 | Shift & Work Mode | Local two-session Employee GPS check-in -> Admin KPI refresh is green with exact tenant/Employee/Assignment persistence; target publication still lacks physical-device Attendance evidence | Run the controlled physical-device UAT during a published schedule window and verify its exact publication key. |
| Leave | PARTIAL | [leave.md](05-MODULES/leave.md) | 2026-08-10 | Employee, Attendance | none | Preserve request/approval and attendance-blocking boundary. |
| Timesheet & Overtime | PARTIAL | [timesheet-overtime.md](05-MODULES/timesheet-overtime.md) | 2026-08-31 | Attendance | Duty Coverage Compensation and Work Time Exception Center Phase 0–4 plus Phase 5 local verification/synthetic pilot are engineering-complete; external acceptance remains | Obtain Product/HR/Operations/Payroll sign-off, name hosted scheduler/alert owner, then run target non-production operator pilot. |
| Payroll | PARTIAL | [payroll.md](05-MODULES/payroll.md) | 2026-08-31 | Attendance, Timesheet, Overtime | Exact authority, paid/unpaid Leave boundary, both salary schemes, stale reopen, one-time coverage, audit UX, and local release-safety regression are proven; production cutover remains | Preserve official authority and obtain Product/HR/Operations/Payroll cutover sign-off. |
| PKWT | PARTIAL | [pkwt.md](05-MODULES/pkwt.md) | 2026-08-24 | Employee, Assignment | exact identity and period containment passed Assignment Phase F regression; UI/external operations remain | Verify target-environment PKWT operations during separately approved cutover. |
| Reporting | PARTIAL | [reporting.md](05-MODULES/reporting.md) | 2026-08-10 | operational domains | downstream parity | Verify each report against its canonical domain owner. |
| Patrol Ops | PARTIAL | [patrol-ops.md](05-MODULES/patrol-ops.md) | 2026-08-10 | SaaS Platform, Employee | optional add-on | Keep add-on gating and production evidence explicit. |
