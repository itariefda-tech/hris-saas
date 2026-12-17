---
title: Active Execution Index
document_type: execution
status: ACTIVE
module: repository
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/
  - tests/
  - .github/workflows/attendance-payroll-canonical.yml
---

# Active Execution Index

Execution documents describe unfinished rollout, acceptance, or future work. They never
replace the current application map, a canonical module rule, or an accepted ADR.
`DRAFT` means the described runtime must be treated as unavailable until code/tests
prove otherwise.

## Baseline-related concerns

- [Real GMI Payroll](active-roadmaps/real-gmi-payroll.md) — **ACTIVE**, 15 fase / 5 batch.
  Owner mulai dari **[peta enam tahap](active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi)**
  pada roadmap yang sama: satu urutan, batas paket pertama, posisi dan dokumen pendukung.
  Batch 1 safety verified; penyelesaian teknis Batch 2 menambahkan 7-table additive
  compensation foundation, immutable revisions/idempotency, resolver, existing-routing
  adapters dan guarded API/readiness. Default-off; migration hanya di disposable DB.
  Arah POL-01–11 diterima; detail formula/override/prorata, statutory validation dan
  real activation tetap memiliki gate pengesahan. Batch 3 G1 tersedia lokal: Matrix diagnostik,
  contextual source links dan persisted snapshot projection. P0 4 Oktober menambahkan
  kamus/formula draft dan executable reference pack. H/I masih memerlukan applicable
  source/statutory validation dan scoped owner acceptance.
  Koreksi owner 4 Oktober: pengembangan draft berjalan tanpa attendance aktual;
  dua kalender tersedia pada **Payroll → Rancangan & Simulasi**. Formula Gate
  membatasi pemakaian aktual, bukan pembangunan layar/kontrak/simulasi.
  [Register pengesahan Payroll](../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md)
  mengumpulkan keputusan yang sudah diterima dan seluruh pertanyaan tersisa dalam satu lembar kerja.
  Full accepted phases tetap 1/15 (6,7%); Formula Gate belum PASS.

- [Employee Capability](active-roadmaps/employee-capability-architecture.md) — **DRAFT**
  architecture for tier entitlement, tenant-controlled Employee facilities,
  domain regulations, compatibility migration, and optional Break Time facility.
  Phase 0, Phase 1, and Phase 2 are locally complete. Dashboard, legacy-state,
  Attendance web/mobile, Leave web/mobile, and Break read/enforcement paths use the
  additive capability model behind a default-OFF rollout switch. External evidence,
  activation, and Phase 3 admin write adapter remain separate gates.

- [Employee Legacy Dashboard Entry Point](active-roadmaps/employee-legacy-dashboard-unification.md)
  ? Batch 1/A navigation/menu capability locally verified; legacy readiness/actions and certification remain Batch B/C.

- [Android Mobile](active-roadmaps/android-mobile-roadmap.md) — local/default-off
  foundation; live HTTPS/device and external security/release gates remain.
- [Assignment & Deployment](active-roadmaps/assignment-deployment.md) — canonical
  convergence and remaining operator/recovery gates.
- [Shift Rotation & Crew external pilot](active-roadmaps/shift-rotation-crew-outsource.md)
  — local implementation complete; external pilot evidence pending.
- [Testing and Verification Governance](active-roadmaps/testing-verification-governance.md)
  — local/hosted test strategy and remaining regression-governance work.
- [Employee Import XLSX](active-roadmaps/import_data_emplyee.md) — create-only v5 path;
  historical v1-v4 phases remain evidence inside the roadmap, not current download
  instructions.
- [Duty Coverage](active-roadmaps/duty-coverage.md) — governed replacement workflow;
  external rollout gates remain.
- [Duty Coverage Compensation](active-roadmaps/duty-coverage-compensation.md) — local
  engineering complete; operator/owner sign-off and rollout remain.
- [Work Time Exception & Reconciliation](active-roadmaps/work-time-exception-reconciliation.md)
  — local gates complete; external owner/scheduler/pilot gates remain.
- [Approval Routing & Delegation](active-roadmaps/approval-routing-delegation.md) —
  default-off orchestration and remaining controlled rollout.
- [Supervisor Approval Dashboard](active-roadmaps/supervisor-approval-dashboard.md) —
  supervisor inbox concern; domain owners retain final authority.
- [Supervisor Lapangan di Employee Android](active-roadmaps/field-supervisor-employee-android.md) —
  **DRAFT**, phased DANRU/Chief approval in the existing Employee Android dashboard;
  Reports To, Roster Group, Site mandate, and decision/report gates are tracked
  separately from the existing administrative Supervisor workspace.
- [Duty Coverage Layered Approval](active-roadmaps/duty-coverage-layered-approval.md) —
  optional layered adapter; canonical Roster/Duty Coverage contracts remain.
- [Outsource Site Operations Workspace](active-roadmaps/site-operations-workspace-outsource.md)
  — **DRAFT** proposal; no runtime availability claim.
- [Client Dashboard v2 Rebuild](active-roadmaps/client-dashboard-rebuild.md)
  — **ACTIVE** project-centric UI shell and selected-Site Work Time approval inbox;
  browser/UAT and broader Client lifecycle parity remain open.
- [Bulk Operations Workspace](active-roadmaps/bulk-operations-workspace.md)
  — **ACTIVE** cross-domain orchestration roadmap; Phase 0 and Employee Batch 1
  (workspace, memory staging, uniform-size preview/apply) are locally verified.
  Assignment/Position/Employment/Roster phases remain planned.
- [Roster Matrix PDF Export](active-roadmaps/roster-pdf-export.md) — **DRAFT** proposal;
  endpoint, renderer, and UI button are not implemented.

## Excluded WIP

- [Project Workspace](active-roadmaps/project-workspace.md) — implementation/WIP record
  deliberately excluded from the current canonical application baseline. It cannot
  create a Project domain owner or override canonical Site/domain writers.

When an execution concern is fully accepted or abandoned, move its completion proof to
evidence/history and remove it from this active index.
