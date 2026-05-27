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

## Istilah Standar

Istilah berikut dipakai konsisten di seluruh dokumen:

- Platform Owner
- Tenant Organization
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

Phase 2, Phase 3, Phase 4, Phase 5, Phase 6, Phase 7, Phase 8, Phase 9, Phase 9.1, Phase 10, Phase 11, Phase 12, dan Phase 13 berada pada status implemented as additive foundation.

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
- Beberapa keputusan final sebelum coding masih harus ditutup di `08-implementation-readiness-checklist.md`.
