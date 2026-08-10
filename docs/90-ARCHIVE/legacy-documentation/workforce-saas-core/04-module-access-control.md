---
title: "Module Access Control"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Module Access Control

## Ringkasan

Module Access Control adalah sistem gating yang menentukan apakah tenant, user, atau API key boleh memakai fitur tertentu.

Dalam HRIS GMI existing, beberapa fitur sudah dikendalikan oleh package, add-on, owner toggle, client toggle, dan role guard. Target baru adalah menyatukan pola tersebut menjadi model yang konsisten untuk Workforce Operations Enterprise SaaS Platform.

## Faktor Penentu Akses

Module aktif berdasarkan kombinasi:

- Subscription package
- Commercial bundle
- Add-on
- Experience profile
- Role permission
- Tenant scope
- API scope

Tidak ada satu faktor yang cukup sendirian.

Contoh:

- API Access aktif secara global, tetapi tenant belum punya add-on API Access, maka request API tetap ditolak.
- Tenant punya Advanced Reporting, tetapi user hanya Employee, maka fitur tidak boleh tampil.
- User Branch Admin punya permission attendance, tetapi hanya untuk branch miliknya.
- API key punya scope attendance, tetapi tidak boleh mengambil payroll.

## Flow Validasi

```txt
Subscription
-> Bundle/Add-on
-> Experience Profile
-> Module Access
-> Role Permission
-> Scope Validation
-> Feature Access
```

### 1. Subscription

Validasi status subscription:

- trial
- active
- past_due
- suspended
- expired
- cancelled

Jika subscription tidak valid, fitur berbayar harus ditolak atau masuk grace behavior sesuai policy.

### 2. Module Access

### 2a. Bundle / Add-on

Validasi apakah capability berasal dari package, bundle, add-on, atau manual override.

Sumber:

- Package baseline.
- Pro Plus Bundle.
- Add-on eligible.
- Enterprise-only add-on.
- Manual provisioning oleh Platform Owner.

### 2b. Experience Profile

Validasi apakah bentuk pengalaman tenant memang boleh melihat atau memakai workflow tersebut.

Profile awal:

- `starter_basic`
- `single_company_pro`
- `multi_branch_pro_bundle`
- `enterprise_workforce_ops`

Contoh:

- `single_company_pro` tidak melihat Client/Sites/Assignments sebagai workflow utama dan route admin terkait ditolak.
- `multi_branch_pro_bundle` boleh memakai Work Locations, tetapi tidak mendapat Client Organization outsourcing.
- `enterprise_workforce_ops` tetap boleh memakai Client, Site, Assignment, Billing, Contract, Guard Tour, API, dan audit/security sesuai permission dan add-on.

### 3. Module Access

Validasi apakah module tersedia untuk tenant.

Sumber:

- Subscription Package
- Bundle
- Add-on Module
- Manual provisioning oleh Platform Owner

### 4. Role Permission

Validasi apakah role user memiliki permission untuk action.

Contoh permission:

- `attendance.view`
- `attendance.approve`
- `payroll.process`
- `report.export`
- `api_key.manage`
- `audit.view`

### 5. Scope Validation

Validasi apakah user boleh mengakses data dalam scope tertentu.

Scope:

- Global/platform
- Tenant
- Client Organization
- Branch
- Project
- Site
- Self

### 6. Feature Access

Jika semua validasi lolos, feature dapat digunakan.

Feature access harus diterapkan di:

- Menu/navigation
- Page rendering
- API endpoint
- Export
- Background job
- Webhook
- Report builder

## Module Catalog Awal

| Module | Package Source | Add-on Source | Scope Minimal | Catatan |
| --- | --- | --- | --- | --- |
| Attendance | Basic+ | Core | Tenant/Site/Self | Modul utama HRIS GMI |
| Employee Management | Basic+ | Core | Tenant/Branch/Site | Limited pada Basic |
| Leave | HRIS Pro+ | Core | Tenant/Self | Tidak aktif pada Basic |
| Payroll | HRIS Pro+ | Core | Tenant/Branch | Basic payroll pada HRIS Pro |
| Multi Branch | Pro Plus Bundle / `HRIS_PRO_PLUS` compatibility | Bundle | Tenant/Branch | Branch policy dan branch reporting |
| Client Organization | HRIS Enterprise | Package | Tenant/Client | Untuk outsourcing/security/manpower |
| Project/Site Hierarchy | HRIS Enterprise | Package | Project/Site | Site existing tetap dipakai |
| Guard Tour | Eligible Enterprise | Add-on | Site/Project | Add-on operasional security |
| API Access | Policy-based | Add-on | Tenant/Client/API scope | Perlu API key dan rate limit |
| Advanced Reporting | Pro Plus/Enterprise | Add-on | Tenant/Client/Branch/Site | Report analytics dan export |
| AI Analysis | Enterprise | Add-on | Tenant/Client/Project | Insight enterprise |

## Hubungan Dengan Owner Toggle Lama

Owner toggle lama tidak dihapus.

Owner toggle lama harus diposisikan sebagai:

> Legacy/manual provisioning mode

Fungsinya:

- Menjadi master availability untuk fitur tertentu.
- Membantu aktivasi enterprise/custom contract.
- Menjaga kompatibilitas UI dan behavior existing.
- Menjadi fallback sebelum subscription engine dan payment gateway matang.

Namun, owner toggle lama tidak boleh menjadi satu-satunya source of truth jangka panjang.

Target baru:

- Package menentukan eligibility.
- Bundle memperluas package untuk capability komersial seperti Pro Plus Bundle.
- Experience profile menentukan bentuk UX/menu dan sebagian route expectation.
- Add-on menentukan aktivasi modul.
- Role menentukan action.
- Scope menentukan data.
- API scope menentukan integrasi.
- Owner toggle menjadi override/manual provisioning yang diaudit.

## Prinsip Backward Compatibility

Karena HRIS GMI existing sudah memiliki client add-on dan owner/global toggle:

- Data legacy seperti `clients.addons` dapat dipertahankan sebagai fallback.
- Source of truth baru sebaiknya diarahkan ke tabel module/add-on yang lebih eksplisit.
- Saat kedua sumber ada, aturan prioritas harus jelas.
- Perubahan manual oleh Platform Owner harus dicatat ke audit log.
- UI lama tidak boleh langsung rusak saat Module Access Control baru disiapkan.

## Risiko Yang Harus Dijaga

- Menu disembunyikan tetapi endpoint tetap terbuka.
- Add-on aktif di UI tetapi tidak divalidasi di backend.
- API key valid tetapi scope module tidak dicek.
- Client Admin melihat data client lain.
- Branch Admin melihat site di branch lain.
- Employee melihat data employee lain.
- Owner toggle global membuat semua tenant otomatis mendapat fitur tanpa billing decision.

## Implementasi Phase 4

Phase 4 mulai menjadikan `tenant_modules` sebagai hasil efektif dari subscription tenant:

```txt
subscriptions
-> subscription_addons
-> tenant_modules
```

Sumber module yang dipakai:

- `package` untuk module bawaan package.
- `addon` untuk module seperti Guard Tour, API Access, Advanced Reporting, dan AI Analysis.
- `manual` tetap dipertahankan untuk provisioning khusus Platform Owner.

Helper backend awal:

- `_tenant_subscription_summary(tenant_id)`
- `_tenant_module_enabled(tenant_id, module_key)`
- `_activate_tenant_subscription(...)`
- `_set_subscription_addons(...)`
- `_set_tenant_subscription_status(...)`

Status subscription menentukan efektivitas module:

- `trial` dan `active`: module aktif sesuai package/add-on selama belum melewati `current_period_end`.
- `past_due`: module tetap aktif hanya jika masih berada dalam `grace_until`.
- `cancelled`: akses dapat tetap aktif sampai `current_period_end`.
- `suspended` dan `expired`: module berbayar tidak efektif.

Catatan hardening:

- Beberapa route lama masih membaca owner/global add-on sebagai fallback.
- Route baru yang menyentuh fitur SaaS sebaiknya memakai `_tenant_module_enabled` setelah tenant scope ter-resolve.

## Expired Trial Browser Contract

Request navigasi HTML untuk tenant dengan subscription berstatus `trial` dan
`current_period_end` yang sudah lewat menampilkan dialog **Masa Trial Telah Berakhir** dengan
status HTTP `402`. Dialog memakai `role="alertdialog"`, fokus awal, keyboard focus trap,
light/dark theme, responsive mobile, serta aksi `Coba Lagi` dan `Keluar`.

Kontrak ini tidak mengubah authority subscription dan tidak memperpanjang trial secara otomatis.
API serta request JSON tetap menerima payload canonical:

```json
{
  "ok": false,
  "message": "Subscription tenant tidak mengizinkan akses fitur ini.",
  "reason": "subscription_inactive"
}
```

Status suspended, cancelled, atau subscription yang belum tersedia tidak boleh salah dilabeli
sebagai trial berakhir. Aktivasi kembali tetap dilakukan melalui workflow Platform Owner yang
berwenang, bukan melalui dialog atau mutation database langsung.
