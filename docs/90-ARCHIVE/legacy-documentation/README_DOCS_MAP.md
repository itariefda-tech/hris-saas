---
title: "Documentation Map"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Documentation Map

Dokumen ini mengklasifikasi file Markdown repo agar manusia dan agent tahu harus mulai dari mana sebelum coding.

## Prinsip Klasifikasi

- Root repo hanya untuk entry point utama dan dokumen yang sangat sering dibaca.
- `docs/` adalah area dokumentasi aktif lintas modul.
- `docs/workforce-saas-core/` adalah sumber utama keputusan SaaS dan execution record.
- `docs_lama/` adalah arsip historis, bukan source of truth default.
- Jangan membuat dokumen baru tanpa menaruhnya di kategori yang tepat.

## Root Repo Documents

| File | Kategori | Status | Fungsi |
| --- | --- | --- | --- |
| `AGENTS.md` | Repository agent guidance | Active | Aturan proaktif, pattern-aware, batas otonomi, traceability, rekomendasi lanjutan, dan definition of done. |
| `DOCS_START_HERE.md` | Start here | Active | Pintu masuk utama untuk manusia dan agent sebelum coding. |
| `README.md` | Product overview | Active | Ringkasan produk, local dev, package, organization model, dan konsep SaaS. |
| `docs/90-ARCHIVE/legacy-documentation/root-architecture.md` | Architecture snapshot | Reference | Snapshot arsitektur high-level. Perlu dibandingkan dengan workforce core jika menyentuh keputusan terbaru. |
| `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md` | Historical master roadmap | Reference | Timeline transformasi besar dari HRIS lama ke SaaS. Banyak status sudah diteruskan ke `docs/workforce-saas-core/`. |
| `docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md` | Current audit/progress | Active | Audit kesiapan modul HRIS Enterprise Outsource dan roadmap uji HO -> employee outsource. |
| `docs/08-REFERENCE/audit/tutorial_prompt_audit.md` | Audit tutorial | Active | Prompt audit full-stack, browser E2E, traceability, orphan/mock, route, endpoint, domain owner, dan persistence. |

Aturan root:

- Jangan menambah dokumen root kecuali dokumen itu menjadi entry point utama.
- Dokumen teknis modul baru sebaiknya masuk `docs/` atau `docs/workforce-saas-core/`.

## Active Docs

| File | Kategori | Fungsi |
| --- | --- | --- |
| `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md` | Documentation map | Peta klasifikasi dokumentasi aktif. |
| `docs/90-ARCHIVE/legacy-documentation/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md` | UI/UX guardrail | Source of truth UI/UX Admin Dashboard `Calm Enterprise Dashboard`. |
| `docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md` | Historical implementation record | Payroll V2/cutover content superseded by DS-5 through DS-9 canonical authority. |
| `docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md` | Shift Rotation & Crew active design | Rancangan terbuka fitur Rotasi & Regu untuk menyederhanakan roster outsourcing tanpa membuat schedule authority baru. |
| `docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_OPERATOR_GUIDE.md` | Rotation & Crew operator guide | SOP admin untuk template, Crew, effective Membership, preview, Apply, Batch History, blocker, dan eskalasi. |
| `docs/08-REFERENCE/shift/SHIFT_ROTATION_CREW_MIGRATION_ROLLBACK_RUNBOOK.md` | Rotation & Crew migration/rollback runbook | Preflight/checksum apply, post-apply smoke, zero-use schema rollback, operational rollback setelah use, dan evidence retention. |
| `docs/90-ARCHIVE/completed-roadmaps/employee/TODO-employee-data-tab6-live.md` | Employee Data Tab 6 execution record | Resume Phase 0-14, cutover enam tab binder, dan rekomendasi Assignment & Deployment. |
| `docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_PHASE14_DOCUMENTATION_HANDOVER.md` | Employee Data Tab 6 handover | Architecture, API, security, migration, rollback, changelog, dan limitations. |
| `docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Employee Movement/Status/Rehire roadmap | Phase-by-phase execution record untuk movement, employment status, rehire, scheduler, hardening, dan handover. |
| `docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_HANDOVER.md` | Employee Movement/Status/Rehire handover | Architecture, API/routes, state transition, scheduler command, assignment boundary, rollback, tests, feature matrix, dan limitations. |
| `docs/90-ARCHIVE/legacy-documentation/attendance-payroll/ATTENDANCE_ARCHITECTURE.md` | Attendance Core enterprise architecture | Audit summary, gap analysis, canonical source map, integration summary, testing summary, dan next checkpoint untuk Attendance Core. |
| `docs/90-ARCHIVE/superseded-audits/attendance-payroll/ATTENDANCE_CORE_ENTERPRISE_ALIGNMENT_AUDIT_2026-08-02.md` | Attendance Core enterprise alignment audit | Status lima modul Attendance Core, implementasi Holiday Calendar CRUD/API/UI, verification result, dan rekomendasi langkah berikutnya. |
| `docs/90-ARCHIVE/legacy-documentation/attendance-payroll/CANONICAL_ATTENDANCE_PAYROLL_CONTRACT.md` | Attendance-to-Payroll canonical contract | Authority chain DS-9 dari attendance events sampai Payroll official source. |
| `docs/08-REFERENCE/attendance-payroll/PAYROLL_ATTENDANCE_CUTOFF_FLOW.md` | Payroll cutoff flow | Status periode Attendance/Payroll, cutoff, review, lock, timesheet, overtime, dan payroll readiness. |
| `docs/90-ARCHIVE/completed-roadmaps/assignment/TODO-assignment-deployment-live.md` | Assignment & Deployment execution record | Resume audit dan kelanjutan implementasi penempatan historis. |
| `docs/90-ARCHIVE/completed-roadmaps/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md` | Assignment & Deployment roadmap | Fase data contract sampai consumer migration dan handover. |
| `docs/90-ARCHIVE/superseded-audits/workforce-saas-core/76-employee-v2-performance-ux-audit-plan.md` | Employee V2 performance, UX, decoration, and frontend boundary | Source of truth Employee V2 untuk performance audit, smoothness, decoration rules, runtime contract, dan anti-vibe-coding boundary. |

## Domain Folder Map

| Folder | Isi |
| --- | --- |
| `docs/employee/` | Employee core, lifecycle, Movement/Rehire, data mapping, validation, dan handover. |
| `docs/employee/nip/` | Audit, API, implementasi, dan completion record generator NIP. |
| `docs/hr/pkwt/` | Audit, roadmap, API, mapping, import, notification, dan kontrak dokumen PKWT. |
| `docs/attendance-payroll/` | Arsitektur Attendance Core, kontrak canonical attendance-to-payroll, dan flow payroll cutoff. |
| `docs/shift/` | Audit serta implementation record Shift, Work Mode, Roster, dan Payroll. |
| `docs/audits/` | Audit lintas domain dan catatan improvement. |
| `docs/audits/readiness/` | Audit downstream dan production readiness. |
| `docs/ui-ux/` | Guardrail UI/UX dashboard. |
| `docs/assignment/` | Assignment dan deployment. |
| `docs/integration/` | Kontrak serta laporan integrasi lintas domain. |
| `docs/organization/` | Organization domain dan roadmap structure management. |

## Workforce SaaS Core

Folder: `docs/workforce-saas-core/`

Kategori ini adalah source of truth utama untuk SaaS core. Baca `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md` sebelum mengubah tenant, package, role, module, provisioning, scope, API key, billing, outsource, readiness, atau payroll.

### Foundation 00-08

| Range | Fungsi |
| --- | --- |
| `00-08` | Product positioning, package model, tenant/organization, role/access, module access, API key, payment/provisioning, data model impact, readiness checklist. |

### Execution Records 09-23

| Range | Fungsi |
| --- | --- |
| `09-23` | Foundation execution, tenant/client mapping, scope validation, hierarchy, subscription, payment, API platform, operational workforce, security, scaling, route guard. |

### Enterprise Management 24-46

| Range | Fungsi |
| --- | --- |
| `24-46` | Platform owner, tenant administration, subscription/module management, enterprise security, route mapping, legacy guard, permission governance, SaaS admin console. |

### Onboarding and Demo Readiness 47-58

| Range | Fungsi |
| --- | --- |
| `47-58` | Onboarding lifecycle, organization recommendation, provisioning, trial lifecycle, demo flow, regression/smoke plan, final stabilization, tenant registration. |

### Package Tier and Product Decisions 59-70

| Range | Fungsi |
| --- | --- |
| `59-70` | Package tier refactor, experience profile, dashboard menu masking, tool builder, pricing alignment, HRIS core authority, Patrol Ops/Guard Tour decision. |

### Operational Readiness and Current Employee Data Tab 61-80

| Range | Fungsi |
| --- | --- |
| `71-75` | Operational workflow continuity, route map, outsource enterprise audit, production readiness, cutover hardening. |
| `76` | Employee V2 performance/UX audit plan. |
| `77` | Pegawai Internal HO roadmap and execution through Phase 7.2. |
| `78` | Tenant Company Profile mandatory roadmap and execution. |
| `79` | Shift, Work Mode, Roster, Payroll roadmap. |
| `80` | Documentation classification index. |

## Legacy Archive

Folder: `docs_lama/`

Status: archive/reference only.

Gunakan folder ini untuk:

- Membaca konteks historis.
- Membandingkan keputusan lama dengan implementasi baru.
- Audit fitur lama seperti anti-fraud, patrol, advanced reporting, UI palette, dan roadmap lama.

Jangan gunakan folder ini sebagai source of truth default jika ada dokumen aktif di:

- `README.md`
- `DOCS_START_HERE.md`
- `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md`
- `docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md`
- `docs/workforce-saas-core/` dengan nomor fase lebih baru

## Coding Start Checklist

Sebelum coding, agent wajib:

1. Baca `DOCS_START_HERE.md`.
2. Baca `docs/90-ARCHIVE/legacy-documentation/README_DOCS_MAP.md`.
3. Baca dokumen source of truth sesuai modul.
4. Baca file kode/template terkait.
5. Pastikan task tidak melanggar keputusan docs terbaru.
6. Setelah selesai, tulis ringkasan dokumen yang dipakai dan apakah dokumen perlu update.

## Status Folderisasi

Folderisasi fisik dokumen non-core telah dilakukan berdasarkan domain. Dokumen bernomor pada `docs/workforce-saas-core/` tetap di lokasi semula untuk mempertahankan urutan keputusan dan execution record.
