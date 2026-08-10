---
title: "SaaS Package Model"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# SaaS Package Model

## Ringkasan

SaaS Package Model mendefinisikan bagaimana HRIS GMI dijual sebagai Workforce Operations Enterprise SaaS Platform. Package menentukan fitur inti yang tersedia, add-on yang dapat diaktifkan, limitasi trial, dan eligibility untuk API Access serta module enterprise.

Istilah resmi setelah package/tier refactor:

- Subscription Package: paket berlangganan tenant.
- Commercial Bundle: perluasan komersial di atas package utama, misalnya Pro Plus Bundle.
- Add-on Module: modul tambahan yang dapat diaktifkan di luar package utama.
- Experience Profile: bentuk pengalaman dashboard tenant berdasarkan package, organization type, bundle, dan add-on.
- Module Access Control: mekanisme gating fitur berdasarkan package, bundle, add-on, role, scope, dan API scope.

Keputusan produk saat ini:

- Package utama adalah `BASIC`, `HRIS_PRO`, dan `HRIS_ENTERPRISE`.
- `HRIS_PRO_PLUS` tetap ada sebagai compatibility key di database/code, tetapi bahasa produk diarahkan menjadi **Pro Plus Bundle** di atas HRIS Pro.
- Outsourcing/workforce tetap wajib HRIS Enterprise.
- Patrol Ops dan Guard Tour bukan default HRIS pure. Keduanya adalah vertical/custom operational add-on yang eligible/recommended hanya untuk tenant dengan kebutuhan tertentu, terutama outsourcing/workforce security.

## Package

### Basic

Target user:

- Tenant baru yang sedang trial.
- Perusahaan kecil yang ingin mencoba presensi dan employee management.
- Prospek onboarding sebelum memilih package berbayar.

Durasi:

- Trial tenant request default 30 hari.

Module aktif:

- Attendance basic
- Employee management basic
- Basic reporting terbatas

Limitasi:

- Kuota employee terbatas.
- Tidak ada multi branch penuh.
- Tidak ada payroll production workflow.
- Tidak ada API Access.
- Tidak ada Guard Tour.
- Tidak ada Advanced Reporting.
- Tidak ada AI Analysis.

### HRIS Pro

Target user:

- Perusahaan reguler single branch.
- HR internal yang butuh HRIS operasional harian.

Module aktif:

- Employee management
- Attendance
- Leave
- Payroll basic
- Reports Dashboard

Limitasi:

- Struktur branch terbatas.
- Reporting masih basic.
- Guard Tour, API Access, Advanced Reporting, dan AI Analysis tetap add-on atau tidak tersedia sesuai kebijakan produk.

### Pro Plus Bundle

Target user:

- Perusahaan reguler multi branch.
- Organisasi yang membutuhkan pemisahan operasional per cabang.

Posisi produk:

- Bundle komersial di atas HRIS Pro.
- Compatibility key existing tetap `HRIS_PRO_PLUS`.
- Direkomendasikan untuk `multi_branch` internal, bukan outsourcing/workforce.

Module / capability aktif:

- Semua module HRIS Pro
- Multi branch
- Branch policy
- Branch reporting
- Operational monitoring
- Advanced RBAC lite

Limitasi:

- Tidak ditujukan sebagai full outsourcing hierarchy.
- Client Organization, project/site hierarchy enterprise, dan Guard Tour skala besar tetap diarahkan ke HRIS Enterprise.

### HRIS Enterprise

Target user:

- Perusahaan outsourcing.
- Security company.
- Manpower enterprise.
- Organisasi dengan struktur client, branch, project, site, dan workforce assignment.

Module aktif:

- Semua capability HRIS Pro + Pro Plus Bundle
- Multi client / Client Organization
- Project/site hierarchy
- Workforce assignment
- Advanced RBAC
- Audit logging
- Patrol Ops / Guard Tour eligibility, not active by default
- API Access eligibility
- Advanced Reporting eligibility
- AI Analysis eligibility

Catatan:

- Beberapa add-on enterprise tetap dapat dibuat terpisah walaupun tenant memakai HRIS Enterprise, misalnya API Access untuk integrasi eksternal yang perlu kontrak dan security review.

## Add-on Module

### Guard Tour

Dipakai untuk security operation dan patrol workflow. Guard Tour adalah vertical/custom add-on, bukan default module semua tenant.

Fitur:

- Checkpoint validation
- Patrol operation
- Patrol analytics
- Realtime patrol map

### Patrol Ops

Dipakai untuk operasi patroli security yang membutuhkan penugasan, monitoring, dan kontrol lapangan.

Fitur:

- Patrol assignment
- Patrol checkpoint status
- Security incident workflow
- Patrol operational dashboard

### API Access

Dipakai untuk integrasi eksternal.

Fitur:

- API key per tenant/client
- Scope per module
- Usage log
- Rate limit
- Token rotate/revoke

### Advanced Reporting

Dipakai untuk analitik attendance, leave, assignment, client/site performance, dan export.

Fitur:

- Attendance analytics
- Leave analytics
- Geo anomaly
- Fraud detection report
- Client performance
- Custom report builder

### AI Analysis

Dipakai untuk insight enterprise.

Fitur:

- Operational anomaly summary
- Workforce intelligence
- Attendance risk insight
- Patrol trend analysis
- Executive recommendation

## Package, Bundle, and Add-on Matrix

| Module / Capability | Basic | HRIS Pro | Pro Plus Bundle | HRIS Enterprise |
| --- | --- | --- | --- | --- |
| Employee management | Limited | Included | Included | Included |
| Attendance basic | Included | Included | Included | Included |
| Leave | Not included | Included | Included | Included |
| Payroll basic | Not included | Included | Included | Included |
| Basic reporting | Limited | Included | Included | Included |
| Multi branch | Not included | Bundle only | Included | Included |
| Branch policy | Not included | Bundle only | Included | Included |
| Operational monitoring | Not included | Limited | Included | Included |
| Client Organization | Not included | Not included | Not included | Included |
| Project/site hierarchy | Not included | Not included | Internal branch/location only | Included |
| Workforce assignment backend bridge | Limited | Included as backend bridge | Branch-aware only | Included as workflow |
| Advanced RBAC | Not included | Limited | Included | Included |
| Audit logging | Limited | Basic | Included | Included |
| Patrol Ops | Add-on unavailable | Custom only | Custom/policy-gated | Add-on eligible, inactive by default |
| Guard Tour | Add-on unavailable | Custom only | Custom/policy-gated | Add-on eligible, inactive by default |
| API Access | Not included | Add-on optional by policy | Add-on optional | Add-on eligible |
| Advanced Reporting | Not included | Add-on optional | Add-on optional | Add-on eligible |
| AI Analysis | Not included | Not included | Add-on optional by policy | Add-on eligible |
| Trial tenant request 30 hari | Included | Not applicable | Not applicable | Custom contract |

## Experience Profile Matrix

| Organization Type | Package / Bundle | Experience Profile | Dashboard Direction |
| --- | --- | --- | --- |
| `single_branch` | HRIS Pro | `single_company_pro` | Simple company HRIS dashboard. |
| `multi_branch` | HRIS Pro + Pro Plus Bundle / `HRIS_PRO_PLUS` compatibility | `multi_branch_pro_bundle` | Branch-aware internal dashboard. |
| `outsourcing_workforce` | HRIS Enterprise | `enterprise_workforce_ops` | Enterprise workforce operations dashboard. |

Catatan:

- `BASIC + single_branch` memakai `starter_basic`.
- Client/Site/Assignment backend bridge boleh tetap ada untuk compatibility.
- UI single branch menyembunyikan kompleksitas enterprise.
- Patrol Ops dan Guard Tour tidak tampil pada default HRIS dashboard kecuali add-on aktif.
- `outsourcing_workforce` tidak otomatis berarti security; security vertical/use-case hanya membuat Patrol Ops dan Guard Tour recommended, bukan default global.

## Prinsip Gating Package

Package tidak boleh hanya menjadi label UI. Package, bundle, add-on, dan experience profile harus menjadi sumber keputusan untuk:

- Menu yang tampil.
- Endpoint yang dapat dipakai.
- Add-on yang eligible.
- Limit employee, branch, client, site, atau API usage.
- Permission yang bisa efektif.
- Billing dan renewal.

Untuk kompatibilitas HRIS GMI existing, owner toggle lama tetap dapat dipakai sebagai manual provisioning mode, tetapi target jangka panjang adalah package dan add-on menjadi source of truth.

## Implementasi Phase 4

Phase 4 lama membuat catalog package SaaS tenant-level secara additive:

- `BASIC`
- `HRIS_PRO`
- `HRIS_PRO_PLUS`
- `HRIS_ENTERPRISE`

Setelah refactor package/tier, interpretasi produk berubah:

- `BASIC`: starter/trial atau paid-light terbatas.
- `HRIS_PRO`: package utama untuk single branch internal.
- `HRIS_PRO_PLUS`: compatibility key untuk Pro Plus Bundle.
- `HRIS_ENTERPRISE`: package enterprise untuk outsourcing/workforce.

Package catalog disimpan di `subscription_packages`, sedangkan billing plan awal disimpan di `billing_plans`. Amount masih `0` sebagai placeholder karena pricing final dan payment gateway belum masuk Phase 4.

Subscription aktif tenant disimpan di `subscriptions` dengan status:

- `trial`
- `active`
- `past_due`
- `suspended`
- `expired`
- `cancelled`

Add-on subscription disimpan di `subscription_addons` dan disinkronkan ke `tenant_modules`.

Catatan kompatibilitas:

- Helper legacy `client_packages`, `client_addons`, dan owner/global add-on tetap tidak dihapus.
- Default tenant existing diberi subscription `HRIS_PRO` aktif sebagai bridge agar data lama tidak kehilangan module dasar.
- Route/menu existing belum seluruhnya memakai `tenant_modules`; enforcement bertahap tetap diperlukan.
