---
title: "Vertical Add-on Decision: Patrol Ops and Guard Tour"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Vertical Add-on Decision: Patrol Ops and Guard Tour

## Status

Status: **approved and mapped to backend/Jinja baseline**.

Tanggal keputusan: 2026-06-03.

## Keputusan

Produk default tetap **HRIS SaaS global**. Patrol Ops dan Guard Tour tidak boleh menjadi bagian dari skema default HRIS pure, karena tidak semua tenant/company membutuhkan operasi patroli, checkpoint, atau guard workflow.

Patrol Ops dan Guard Tour diposisikan sebagai **vertical/custom operational add-on** untuk tenant yang memiliki kebutuhan spesifik, terutama tenant `outsourcing_workforce` dengan vertical/use-case security.

## Prinsip Produk

```txt
Default product = HRIS SaaS global
Vertical capability = optional add-on / custom tier extension
```

Default HRIS pure mencakup:

- Employee management
- Attendance
- Leave
- Payroll
- Reports
- Settings
- Branch/site/work location sesuai organization type

Vertical/custom capability mencakup:

- Patrol Ops
- Guard Tour
- Checkpoint validation
- Patrol analytics
- Security incident/reporting flow
- Realtime patrol map

## Layer Keputusan

Package tidak boleh menjadi satu-satunya penentu munculnya Patrol Ops atau Guard Tour.

Urutan keputusan:

```txt
Organization type
-> Industry vertical / workforce use case
-> Subscription package
-> Bundle
-> Add-on eligibility
-> Add-on activation
-> Role permission
-> Scope
```

Makna:

- `organization_type` menentukan bentuk organisasi.
- `industry_vertical` atau `workforce_use_case` menentukan konteks bisnis khusus.
- `package` menentukan kapasitas HRIS dan eligibility.
- `add-on` menentukan apakah fitur vertical benar-benar aktif.
- Permission dan scope tetap membatasi aksi user.

## Mapping Awal

| Tenant context | Default HRIS | Patrol Ops | Guard Tour |
| --- | --- | --- | --- |
| `single_branch` regular company | Active by package | Not default | Not default |
| `multi_branch` regular company | Active by package/bundle | Not default | Not default |
| `outsourcing_workforce` non-security | Active by Enterprise | Optional/custom only | Optional/custom only |
| `outsourcing_workforce` security | Active by Enterprise | Recommended add-on | Recommended add-on |

Catatan penting: `outsourcing_workforce` tidak otomatis berarti security. Outsourcing bisa security, cleaning, manpower umum, sales force, atau use-case lain.

## Future-Proofing

Layer vertical/use-case disiapkan agar custom berikutnya tidak merusak HRIS core.

Contoh future vertical add-on:

| Future vertical/use-case | Possible add-on |
| --- | --- |
| Security | `patrol_ops`, `guard_tour` |
| Cleaning/facility service | `task_checklist`, `site_quality_audit` |
| Sales/marketing field force | `field_sales_ops`, `visit_tracking` |
| Delivery/logistics workforce | `route_visit_ops`, `proof_of_delivery` |

Yang dibangun sekarang hanya keputusan dan rancangan untuk Patrol Ops + Guard Tour. Sales/marketing dan vertical lain dicatat sebagai future concern, bukan scope implementasi saat ini.

## Penerapan Yang Dirancang

Implementation baseline 2026-06-03:

- Enterprise suite/package no longer auto-enables `patrol` / Guard Tour or `patrol_ops`.
- `patrol_ops` is mapped as its own subscription add-on module.
- Dashboard menu visibility reads active tenant add-ons before showing Guard Tour or Patrol Ops.
- Admin route guards require explicit active add-on for Guard Tour and Patrol Ops.
- Public tenant registration no longer exposes an on/off Guard Tour toggle; security vertical add-on is inferred from reviewed use-case context, not a generic tenant checkbox.
- Tenant provisioning can still treat an internal/reviewed security use-case signal as a recommendation source for vertical add-ons.
- Sidebar Jinja separates Patrol Ops visibility from Guard Tour visibility.
- Employee V2 dashboard defaults to pure HRIS surfaces and hides Patrol Ops/Guard Tour KPI, facility tiles, bottom navigation, partial API pages, and manual routes unless the tenant has the explicit add-on active.

### 1. Data Model / Setting

Tambahkan atau manfaatkan field tenant-level:

```txt
tenants.organization_type
tenants.industry_vertical        # future/additive
tenants.workforce_use_case       # future/additive alternative
tenant_addons / subscription_addons
tenant_modules
```

Nilai awal yang disarankan:

```txt
industry_vertical:
- general
- security
- cleaning
- sales_marketing
- manpower

addon keys:
- patrol_ops
- guard_tour
```

Untuk baseline saat ini belum ada migration field `industry_vertical`; sinyal security sementara berasal dari `needs_guard_tour` pada tenant registration dan recommendation helper `workforce_use_case`.

### 2. Package and Add-on Eligibility

Aturan awal:

```txt
HRIS Pro:
- Patrol Ops: not default, custom/policy gated only
- Guard Tour: not default, custom/policy gated only

Pro Plus Bundle:
- Patrol Ops: custom/policy gated only
- Guard Tour: custom/policy gated only

HRIS Enterprise:
- Patrol Ops: eligible
- Guard Tour: eligible
```

Eligibility bukan activation. Fitur hanya aktif jika add-on diaktifkan untuk tenant.

### 3. Recommendation Logic

Recommendation helper perlu mengembalikan:

```txt
organization_type
industry_vertical / workforce_use_case
recommended_package
recommended_bundle
eligible_addons
recommended_addons
active_by_default_modules
custom_vertical_addons
```

Baseline helper sekarang mengembalikan `workforce_use_case` dan `recommended_addons`.

Contoh:

```txt
outsourcing_workforce + security
-> HRIS Enterprise
-> recommended_addons: patrol_ops, guard_tour

outsourcing_workforce + manpower/general
-> HRIS Enterprise
-> eligible_addons: patrol_ops, guard_tour
-> recommended_addons: none
```

### 4. Dashboard and Jinja

Default HRIS dashboard tidak menampilkan Patrol Ops dan Guard Tour.

Public registration juga tidak menampilkan toggle "Butuh Guard Tour/Patroli" karena toggle tersebut membuat tenant non-security merasa modul security adalah pilihan default. Kebutuhan security vertical dicatat melalui review use-case atau proses onboarding internal, lalu dipetakan menjadi rekomendasi add-on.

Menu tampil hanya jika:

```txt
tenant package eligible
AND add-on active
AND module active
AND permission true
AND scope valid
```

Untuk single branch dan multi branch regular, menu Patrol Ops/Guard Tour disembunyikan kecuali custom add-on aktif secara eksplisit.

### 5. Backend Guard

Route Patrol Ops dan Guard Tour harus melewati guard:

```txt
login
-> tenant context
-> subscription status
-> module/add-on access
-> permission
-> scope
```

Manual URL tidak boleh membuka route Patrol Ops/Guard Tour jika add-on tidak aktif.

### 6. Copy and UX

Copy produk harus membedakan:

- HRIS core
- Enterprise hierarchy
- Vertical add-on

Hindari bahasa yang membuat Guard Tour terasa otomatis tersedia untuk semua Enterprise tenant. Gunakan bahasa seperti:

```txt
Eligible add-on for security workforce operations.
```

bukan:

```txt
Included in Enterprise by default.
```

## Acceptance Criteria

- [x] Default HRIS pure tidak menampilkan Patrol Ops/Guard Tour.
- [x] Enterprise outsourcing non-security tidak otomatis menampilkan Patrol Ops/Guard Tour.
- [x] Outsourcing security dapat direkomendasikan Patrol Ops/Guard Tour sebagai add-on.
- [x] Manual URL ke route Patrol Ops/Guard Tour ditolak jika add-on tidak aktif.
- [x] Public tenant registration tidak menampilkan toggle Guard Tour/Patrol Ops.
- [x] Employee V2 default dimurnikan sebagai HRIS global tanpa KPI/menu/fasilitas Patrol Ops/Guard Tour.
- [ ] Tool Builder/Add-on Console membedakan eligible, recommended, active, dan not eligible.
- [x] Dokumentasi package tidak lagi menyiratkan Guard Tour sebagai default Enterprise module.
