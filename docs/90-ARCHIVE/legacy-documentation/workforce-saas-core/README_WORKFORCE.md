---
title: "Workforce SaaS Core Documentation"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Workforce SaaS Core Documentation

## Tujuan Folder

Folder ini adalah sumber rujukan core architecture untuk transformasi HRIS GMI dari HRIS outsource/presensi-app menjadi:

> Workforce Operations Enterprise SaaS Platform

Dokumen di folder ini wajib dibaca sebelum memulai perubahan SaaS, terutama perubahan yang menyentuh tenant, package, role, module access, API key, provisioning, billing, atau data model.

## Aturan Kerja

- Setiap fase dimulai dengan membaca dokumen yang relevan di folder ini.
- Setiap fase diakhiri dengan memperbarui dokumen yang relevan jika ada keputusan baru.
- Jangan membuat migration sebelum `07-data-model-impact.md` dan checklist readiness disepakati.
- Jangan refactor `app.py` hanya karena target arsitektur berubah.
- Jangan mengganti istilah core tanpa memperbarui glossary dan dokumen terkait.
- Jangan memakai Tenant Owner sebagai aktor core tenant HRIS; kuasa penuh HRIS tenant berada pada HRD/PIC HR (`hr_superadmin`).

## Keputusan Core Authority

Domain tenant HRIS memakai HRD/PIC HR / Superadmin HR sebagai pemegang kuasa penuh operasional kepegawaian. Istilah Tenant Owner tidak dipakai sebagai role tenant HRIS karena di lapangan pemilik bisnis/perusahaan biasanya sudah memberi mandat pengelolaan kepegawaian kepada HRD/PIC HR.

Skema core:

```
Single Branch:
HRD/PIC HR / Superadmin HR -> Employee

Multi Branch:
HRD Pusat / Superadmin HR -> Branch/Site Admin -> Employee

Outsource:
HRD Provider / Superadmin HR -> Client Admin / PIC Client -> Branch/Site Admin -> Employee
```

Backend provisioning harus membuat PIC awal tenant sebagai `hr_superadmin` untuk semua organization type, termasuk `single_branch`. Detail keputusan ada di `69-hris-core-authority-hierarchy-decision.md`.

## Keputusan Vertical Add-on

Default product tetap HRIS SaaS global / HRIS pure. Patrol Ops dan Guard Tour bukan default fasilitas semua tenant, tetapi vertical/custom operational add-on untuk kebutuhan spesifik, terutama outsourcing/workforce security.

Prinsip:

```text
HRIS package = core HRIS capacity
Organization type = shape of company/workforce hierarchy
Industry vertical / use-case = custom operational context
Add-on activation = actual feature availability
```

HRIS Enterprise memberi eligibility untuk Patrol Ops dan Guard Tour, tetapi fitur hanya tampil/aktif jika add-on diaktifkan. Public tenant registration tidak menampilkan toggle Guard Tour/Patrol Ops agar tenant non-security tidak membaca modul security sebagai default. Employee V2 default tetap HRIS pure. Detail keputusan ada di `70-vertical-add-on-patrol-guard-tour-decision.md`.

## Future Core Backlog: Workmode

Workmode (`onsite`, `hybrid`, `remote`) adalah calon modul core yang potensial dibutuhkan tenant, tetapi belum menjadi scope implementasi sekarang. Saat ini workmode masih bersifat informasi/mock administratif dan belum memengaruhi policy attendance, GPS, payroll, schedule, atau routing.

Catatan arah masa depan: workmode kemungkinan memiliki hirarki aturan panjang. Contoh: mode `remote` dapat membuka aturan GPS absensi yang lebih fleksibel dibanding `onsite`. Desain final perlu dipikirkan sebagai modul/policy tersendiri, bukan sekadar field label di site setup. Detail backlog dicatat di `59-package-tier-refactor-roadmap.md`.

## Urutan Baca

1. `00-product-positioning.md`
2. `01-saas-package-model.md`
3. `02-tenant-and-organization-model.md`
4. `03-role-and-access-model.md`
5. `04-module-access-control.md`
6. `05-api-key-subscription-model.md`
7. `06-payment-and-provisioning-flow.md`
8. `07-data-model-impact.md`
9. `08-implementation-readiness-checklist.md`
10. `09-phase-1-foundation-record.md`
11. `10-tenant-client-mapping-decision.md`
12. `11-phase-2-3-target-data-model.md`
13. `12-tenant-scope-validation-spec.md`
14. `13-organization-hierarchy-spec.md`
15. `14-phase-2-3-execution-record.md`
16. `15-phase-4-subscription-execution-record.md`
17. `16-phase-5-payment-execution-record.md`
18. `17-phase-6-api-platform-execution-record.md`
19. `18-phase-8-operational-workforce-execution-record.md`
20. `19-phase-7-enterprise-security-execution-record.md`
21. `20-phase-9-enterprise-scaling-execution-record.md`
22. `21-phase-9-1-audit-fix-execution-record.md`
23. `22-phase-10-route-guard-access-enforcement-plan.md`
24. `23-phase-10-route-guard-access-enforcement-execution-record.md`
25. `24-platform-owner-management-architecture.md`
26. `25-tenant-administration-architecture.md`
27. `26-subscription-and-module-management.md`
28. `27-enterprise-security-management.md`
29. `28-platform-management-route-mapping.md`
30. `29-phase-11-enterprise-management-foundation-execution-record.md`
31. `30-phase-12-legacy-route-guard-rollout-plan.md`
32. `31-enterprise-scope-validation-model.md`
33. `32-enterprise-route-audit-logging-model.md`
34. `33-phase-12-legacy-route-guard-execution-record.md`
35. `34-phase-13-legacy-form-admin-blueprint-hardening-plan.md`
36. `35-enterprise-audit-taxonomy-finalization.md`
37. `36-strict-scope-validation-hardening.md`
38. `37-phase-13-hardening-execution-record.md`
39. `38-enterprise-permission-matrix.md`
40. `39-role-module-scope-governance.md`
41. `40-support-access-and-impersonation-policy.md`
42. `41-subscription-and-api-key-governance.md`
43. `42-phase-14-permission-governance-execution-record.md`
44. `43-phase-15-saas-admin-console-plan.md`
45. `44-platform-owner-console-ui-map.md`
46. `45-tenant-admin-console-ui-map.md`
47. `46-phase-15-admin-console-execution-record.md`
48. `47-saas-onboarding-lifecycle.md`
49. `48-organization-type-and-package-recommendation.md`
50. `49-tenant-provisioning-foundation.md`
51. `50-basic-trial-lifecycle-foundation.md`
52. `51-phase-16-1-onboarding-orchestration-execution-record.md`
53. `52-end-to-end-demo-flow.md`
54. `53-regression-and-smoke-test-plan.md`
55. `54-demo-readiness-summary.md`
56. `55-phase-16-2-final-stabilization-execution-record.md`
57. `56-tenant-registration-flow.md`
58. `57-platform-tenant-request-core-update.md`
59. `57-tenant-registration-ui-map.md`
60. `58-tenant-registration-execution-record.md`
61. `59-package-tier-refactor-roadmap.md`
62. `60-package-tier-phase-0-audit-record.md`
63. `61-package-tier-phase-1-decision-options.md`
64. `62-package-tier-phase-2-experience-profile.md`
65. `63-package-tier-phase-3-dashboard-menu-masking.md`
66. `64-package-tier-phase-4-tool-builder-refactor.md`
67. `65-package-tier-phase-5-route-guard-tightening.md`
68. `66-package-tier-phase-6-onboarding-recommendation-refactor.md`
69. `67-package-pricing-alignment-decision-note.md`
70. `68-package-tier-phase-8-optional-cutover.md`
71. `69-hris-core-authority-hierarchy-decision.md`
72. `70-vertical-add-on-patrol-guard-tour-decision.md`
73. `71-operational-workflow-continuity-audit-roadmap.md`
74. `72-operational-workflow-route-map.md`
75. `73-outsource-enterprise-jinja-workflow-audit.md`
76. `74-production-readiness-hardening-followup.md`
77. `75-production-cutover-hardening-execution.md`
78. `76-employee-v2-performance-ux-audit-plan.md`
79. `77-staff-ho-roadmap.md`
80. `78-tenant-company-profile-roadmap.md`
81. `79-shift-workmode-payroll-roadmap.md`
82. `80-documentation-classification-index.md`

## Dokumen Core

| File | Fungsi |
| --- | --- |
| `00-product-positioning.md` | Menetapkan positioning produk dan target market. |
| `01-saas-package-model.md` | Menetapkan package, add-on, trial, dan package matrix. |
| `02-tenant-and-organization-model.md` | Menetapkan tenant, organization type, hierarchy, dan istilah operasional. |
| `03-role-and-access-model.md` | Menetapkan role enterprise, platform role, tenant role, dan permission matrix awal. |
| `04-module-access-control.md` | Menetapkan module gating dan hubungan owner toggle lama dengan model baru. |
| `05-api-key-subscription-model.md` | Menetapkan konsep API key, lifecycle, scope, usage log, dan rate limit. |
| `06-payment-and-provisioning-flow.md` | Menetapkan hybrid provisioning, payment webhook flow, subscription status, dan grace period. |
| `07-data-model-impact.md` | Menetapkan dampak data model secara konseptual tanpa migration. |
| `08-implementation-readiness-checklist.md` | Menjadi checklist go/no-go sebelum coding. |
| `09-phase-1-foundation-record.md` | Mencatat hasil Phase 1 SaaS Foundation. |
| `10-tenant-client-mapping-decision.md` | Menetapkan bridge model untuk mapping tenant dan client existing. |
| `11-phase-2-3-target-data-model.md` | Menyusun target data model Phase 2/3 tanpa migration. |
| `12-tenant-scope-validation-spec.md` | Menyusun spesifikasi tenant scope validation. |
| `13-organization-hierarchy-spec.md` | Menyusun spesifikasi hierarchy branch, project, site, dan assignment. |
| `14-phase-2-3-execution-record.md` | Mencatat hasil eksekusi arsitektur Phase 2/3. |
| `15-phase-4-subscription-execution-record.md` | Mencatat hasil eksekusi subscription engine Phase 4. |
| `16-phase-5-payment-execution-record.md` | Mencatat hasil eksekusi payment gateway foundation Phase 5. |
| `17-phase-6-api-platform-execution-record.md` | Mencatat hasil eksekusi API platform foundation Phase 6. |
| `18-phase-8-operational-workforce-execution-record.md` | Mencatat hasil eksekusi operational workforce foundation Phase 8. |
| `19-phase-7-enterprise-security-execution-record.md` | Mencatat hasil eksekusi enterprise security foundation Phase 7. |
| `20-phase-9-enterprise-scaling-execution-record.md` | Mencatat hasil eksekusi enterprise scaling foundation Phase 9. |
| `21-phase-9-1-audit-fix-execution-record.md` | Mencatat hasil audit fix dan dokumentasi alignment Phase 9.1. |
| `22-phase-10-route-guard-access-enforcement-plan.md` | Menyusun audit route sensitif dan prioritas guard Phase 10. |
| `23-phase-10-route-guard-access-enforcement-execution-record.md` | Mencatat hasil eksekusi route guard foundation Phase 10. |
| `24-platform-owner-management-architecture.md` | Menetapkan arsitektur Platform Owner, Platform Operator, Billing Operator, dan Support Operator. |
| `25-tenant-administration-architecture.md` | Menetapkan arsitektur Tenant Owner/Admin, Branch Admin, Client Admin, HR Admin, Payroll Admin, dan Site Supervisor. |
| `26-subscription-and-module-management.md` | Menyelaraskan subscription lifecycle, package, add-on, dan module gating. |
| `27-enterprise-security-management.md` | Menetapkan enterprise security administration, privileged access, support access, dan tenant privacy boundary. |
| `28-platform-management-route-mapping.md` | Memetakan route enterprise management, required guard, role, module, scope, risiko, dan prioritas rollout. |
| `29-phase-11-enterprise-management-foundation-execution-record.md` | Mencatat hasil eksekusi Tenant Management & Enterprise Administration Foundation Phase 11. |
| `30-phase-12-legacy-route-guard-rollout-plan.md` | Menyusun rollout guard route legacy dan fallback hardening Phase 12. |
| `31-enterprise-scope-validation-model.md` | Menetapkan model scope GLOBAL, TENANT, CLIENT, BRANCH, PROJECT, SITE, dan SELF. |
| `32-enterprise-route-audit-logging-model.md` | Menetapkan taxonomy audit event route sensitif enterprise. |
| `33-phase-12-legacy-route-guard-execution-record.md` | Mencatat hasil eksekusi Legacy Route Guard Rollout & Enterprise Scope Hardening Phase 12. |
| `34-phase-13-legacy-form-admin-blueprint-hardening-plan.md` | Menyusun hardening plan legacy form, admin blueprint, report/export, AI detail/export/case, dan subscription/API key mapping. |
| `35-enterprise-audit-taxonomy-finalization.md` | Finalisasi taxonomy audit event enterprise untuk employee, payroll, attendance, report, AI, API key, subscription, dan support access. |
| `36-strict-scope-validation-hardening.md` | Menjelaskan soft vs strict scope validation serta strategi branch/project/site hardening. |
| `37-phase-13-hardening-execution-record.md` | Mencatat hasil eksekusi Legacy Form Guard, Admin Blueprint Hardening & Audit Taxonomy Finalization Phase 13. |
| `38-enterprise-permission-matrix.md` | Finalisasi permission matrix enterprise per role, module, permission type, security, dan API access. |
| `39-role-module-scope-governance.md` | Menetapkan hubungan role, module, permission, package, add-on, inheritance, escalation, dan tenant isolation. |
| `40-support-access-and-impersonation-policy.md` | Menetapkan support access, emergency access, impersonation restriction, approval, audit, dan forbidden action. |
| `41-subscription-and-api-key-governance.md` | Menetapkan lifecycle API key production, subscription governance, downgrade/upgrade, suspension, trial, grace, dan rollback. |
| `42-phase-14-permission-governance-execution-record.md` | Mencatat hasil eksekusi Enterprise Permission Matrix & SaaS Administration Control Layer Phase 14. |
| `43-phase-15-saas-admin-console-plan.md` | Menetapkan rencana console admin ringan, halaman minimal, role akses, action, dan batasan Phase 15. |
| `44-platform-owner-console-ui-map.md` | Memetakan halaman Platform Owner Console untuk tenant, subscription, module, API key, security, audit, dan support log. |
| `45-tenant-admin-console-ui-map.md` | Memetakan halaman Tenant Admin Console untuk organisasi, branch/site, employee, attendance, payroll, module, API, dan security. |
| `46-phase-15-admin-console-execution-record.md` | Mencatat hasil eksekusi SaaS Admin Console Foundation & Operational Control Center Phase 15. |
| `47-saas-onboarding-lifecycle.md` | Menetapkan lifecycle onboarding SaaS dari organization type sampai tenant ready state. |
| `48-organization-type-and-package-recommendation.md` | Menetapkan mapping organization type ke package recommendation dan business logic. |
| `49-tenant-provisioning-foundation.md` | Menjelaskan provisioning otomatis tenant, hierarchy, role, module, initial admin, settings, rollback, dan audit. |
| `50-basic-trial-lifecycle-foundation.md` | Menjelaskan trial tenant request 30 hari, warning/expired/restricted state, upgrade, dan module restriction. |
| `51-phase-16-1-onboarding-orchestration-execution-record.md` | Mencatat hasil eksekusi SaaS Lifecycle & Onboarding Orchestration Foundation Phase 16.1. |
| `52-end-to-end-demo-flow.md` | Menetapkan demo flow end-to-end dari Platform Owner sampai tenant operations, audit, API, dan trial restriction. |
| `53-regression-and-smoke-test-plan.md` | Menetapkan checklist regression, smoke, onboarding, gating, API, audit, permission, dan trial lifecycle. |
| `54-demo-readiness-summary.md` | Merangkum demo readiness, mock/foundation area, future backlog, batasan, dan kelebihan arsitektur. |
| `55-phase-16-2-final-stabilization-execution-record.md` | Mencatat hasil final End-to-End QA, Demo Flow & Regression Stabilization Phase 16.2. |
| `56-tenant-registration-flow.md` | Menjelaskan public tenant registration/request, approve+converted, dan boundary Platform Owner. |
| `57-platform-tenant-request-core-update.md` | Mencatat update core public tenant request, trial 30 hari, login PIC awal, API key setelah payment, deploy secret, dan cleanup manual attendance legacy. |
| `58-tenant-registration-execution-record.md` | Mencatat hasil eksekusi tenant registration UI/API dan request conversion. |
| `59-package-tier-refactor-roadmap.md` | Roadmap refactor package tier, package masking, dan optional cutover. |
| `60-package-tier-phase-0-audit-record.md` | Audit awal package tier dan dampaknya ke route/menu/module. |
| `61-package-tier-phase-1-decision-options.md` | Opsi keputusan package tier dan arah refactor. |
| `62-package-tier-phase-2-experience-profile.md` | Menetapkan experience profile per package/organization shape. |
| `63-package-tier-phase-3-dashboard-menu-masking.md` | Menetapkan masking menu/dashboard berdasarkan package dan experience profile. |
| `64-package-tier-phase-4-tool-builder-refactor.md` | Mencatat refactor owner tool builder dan add-on eligibility. |
| `65-package-tier-phase-5-route-guard-tightening.md` | Mencatat tightening route guard terhadap package/module. |
| `66-package-tier-phase-6-onboarding-recommendation-refactor.md` | Mencatat refactor rekomendasi onboarding per organization type/package. |
| `67-package-pricing-alignment-decision-note.md` | Menetapkan alignment package dan pricing. |
| `68-package-tier-phase-8-optional-cutover.md` | Mencatat cutover optional package tier. |
| `69-hris-core-authority-hierarchy-decision.md` | Menetapkan HRD/PIC HR (`hr_superadmin`) sebagai kuasa penuh tenant HRIS dan menggantikan konsep Tenant Owner di domain tenant HRIS. |
| `70-vertical-add-on-patrol-guard-tour-decision.md` | Menetapkan Patrol Ops dan Guard Tour sebagai vertical/custom add-on, bukan default HRIS pure semua tenant. |
| `71-operational-workflow-continuity-audit-roadmap.md` | Roadmap audit continuity operasional lintas tenant, client, site, employee, attendance, payroll, dan report. |
| `72-operational-workflow-route-map.md` | Peta route workflow operasional yang dipakai untuk audit continuity. |
| `73-outsource-enterprise-jinja-workflow-audit.md` | Audit jalur outsource enterprise dari admin/client sampai Employee V2. |
| `74-production-readiness-hardening-followup.md` | Follow-up hardening production readiness, Employee V2 regression, Jinja integrity, dan readiness gates. |
| `75-production-cutover-hardening-execution.md` | Eksekusi cutover hardening, audit log assertions, readiness command, dan rehearsal. |
| `76-employee-v2-performance-ux-audit-plan.md` | Source of truth Employee V2 untuk performance, UX smoothness, decoration, dan frontend boundary. |
| `77-staff-ho-roadmap.md` | Roadmap dan execution record Pegawai Internal HO untuk tenant outsource sampai Phase 7.2. |
| `78-tenant-company-profile-roadmap.md` | Roadmap dan execution record Company Profile mandatory sebagai source of truth identitas tenant. |
| `79-shift-workmode-payroll-roadmap.md` | Roadmap shift, work mode, roster, attendance, dan Payroll V2. |
| `80-documentation-classification-index.md` | Klasifikasi dokumentasi repo dan aturan mulai coding untuk agent. |

## Istilah Standar

Istilah berikut dipakai konsisten di seluruh dokumen:

- Platform Owner
- Tenant Organization
- HRD/PIC HR / Superadmin HR
- Branch/Site Admin
- Client Admin / PIC Client
- Industry Vertical / Workforce Use Case
- Vertical Add-on
- Patrol Ops
- Guard Tour
- Subscription Package
- Module Access Control
- Tenant Provisioning
- API Key Management
- Tenant Isolation
- Organization Hierarchy
- Client Organization
- Branch
- Project
- Site
- Assignment
- Workforce Employee

## Status

Phase 1 berada pada status foundation documentation ready.

Phase 2, Phase 3, Phase 4, Phase 5, Phase 6, Phase 7, Phase 8, Phase 9, Phase 9.1, Phase 10, Phase 11, Phase 12, Phase 13, Phase 14, Phase 15, Phase 16.1, dan Phase 16.2 berada pada status implemented as additive foundation. Post Phase 16.2 tenant request core update sudah diterapkan.

Artinya:

- Struktur dokumentasi SaaS sudah tersedia.
- Istilah inti sudah distandarkan sebagai working standard.
- Tenant hierarchy, organization hierarchy, package model, RBAC model, dan module access model sudah didefinisikan.
- Bridge model tenant/client sudah dipilih dan diimplementasikan sebagai additive foundation.
- Target data model, tenant scope validation, dan organization hierarchy spec sudah tersedia.
- Tabel `tenants`, `tenant_settings`, `branches`, `projects`, dan `tenant_modules` sudah tersedia.
- Tabel `subscription_packages`, `billing_plans`, `subscriptions`, dan `subscription_addons` sudah tersedia.
- Tabel `payment_webhook_events`, `invoices`, dan `tenant_api_keys` sudah tersedia.
- Tabel `tenant_api_usage_logs`, `tenant_webhook_endpoints`, dan `tenant_integrations` sudah tersedia.
- Tabel `tenant_role_policies`, `user_sessions`, `sensitive_documents`, `security_retention_runs`, dan `login_monitoring_snapshots` sudah tersedia.
- Tabel `operational_metric_snapshots`, `patrol_analytics_snapshots`, dan `workforce_intelligence_snapshots` sudah tersedia.
- Tabel `platform_background_jobs`, `platform_health_snapshots`, `platform_scaling_readiness_checks`, dan `disaster_recovery_runs` sudah tersedia.
- Core entities sudah memiliki tenant-aware columns yang dibutuhkan untuk foundation.
- Subscription tenant dapat mengaktifkan module package/add-on ke `tenant_modules`.
- Payment webhook generic dapat mengaktifkan subscription, invoice, grace period, dan API key otomatis.
- API platform foundation dapat mengelola key tenant, usage log, rate limit, webhook registry, dan integration registry.
- Enterprise security foundation dapat mengelola role policy overlay, audit tenant-aware, session registry, dokumen sensitif, retention evaluation, dan login monitoring.
- Operational workforce foundation dapat membuat snapshot monitoring, patrol analytics, dan workforce intelligence tenant-level termasuk failed-login security signal.
- Enterprise scaling foundation dapat menjalankan background job foundation, readiness check PostgreSQL, health snapshot, dan SQLite backup metadata.
- Phase 9.1 memperketat tenant scope untuk login monitoring job dan retention evaluation serta menyelaraskan dokumentasi `security_failed_logins`.
- Phase 10 menambahkan route guard foundation untuk login, tenant context, subscription, module, permission, scope, dan tenant API key scope.
- Phase 11 menambahkan enterprise management foundation untuk Platform Owner, tenant administration, subscription/module management, security administration, route mapping, permission mapping, tenant/client/site API scoping, dan API key tenant-boundary regression.
- Phase 12 memperluas guard legacy untuk payroll, attendance approval/manual correction, employee API foundation, Guard Tour setup, AI summary/run, enterprise scope helper, dan sensitive route audit logging.
- Phase 13 memperluas guard ke legacy employee forms, admin employee forms, report/export, AI detail/export/case foundation, disabled subscription/API key legacy actions, strict scope mode, dan audit taxonomy final.
- Phase 14 finalisasi permission matrix enterprise, role-module-scope governance, admin blueprint permission mapping, support impersonation boundary, dan subscription/API key governance production foundation.
- Phase 15 menambahkan admin console Jinja ringan untuk Platform Owner dan Tenant Admin dengan subscription/module/API/security/readiness visibility serta action terbatas revoke API key dan support access audit record.
- Phase 16.1 menambahkan onboarding orchestration foundation untuk organization type selection, package recommendation, tenant provisioning, default hierarchy/module/role, trial lifecycle, dan tenant ready state.
- Phase 16.2 menyelesaikan End-to-End QA, Demo Flow & Regression Stabilization sekaligus menutup roadmap utama. Platform sudah demo-ready foundation; PostgreSQL cutover, payment vendor real, worker eksternal, observability production, dan orchestration production adalah future scaling backlog.
- Post Phase 16.2 tenant request core update menambahkan inline public tenant request, approve+converted Platform Owner, initial PIC login, 30 day trial, API key setelah payment/subscription activation, deploy secret alignment, dan cleanup Manual Attendance Request legacy.
- Beberapa keputusan final sebelum coding masih harus ditutup di `08-implementation-readiness-checklist.md`.
