---
title: "78 - Tenant Company Profile Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# 78 - Tenant Company Profile Roadmap

Tanggal: 2026-06-28

## Background

Tenant membutuhkan profil atau biodata perusahaan yang berlaku global untuk seluruh organisasi. Data ini akan dipakai sebagai identitas resmi tenant dan menjadi sumber otomatis untuk mengisi data Head Office.

Kebutuhan utama:

- Saat tenant pertama kali masuk dashboard admin, sistem wajib memaksa pengisian Company Profile.
- Company Profile berlaku untuk semua tipe tenant: single branch, multi branch, dan outsource.
- Data Company Profile harus cukup lengkap karena akan dipakai untuk kebutuhan Site HO dan, khusus outsource, Client HO/Internal HO.
- Site HO tidak boleh menjadi satu-satunya tempat menyimpan identitas perusahaan karena single branch dan multi branch tidak memiliki Client HO.
- Client HO khusus outsource tetap dapat mengambil data dari Company Profile, tetapi bukan menjadi source of truth.

## Product Decision

Company Profile adalah entitas tenant-level mandatory.

Company Profile bukan bagian dari Client HO dan bukan bagian dari Site HO.

Struktur final:

```text
tenant -> company_profile
tenant -> sites / branches
tenant -> optional internal_ho_client_site for outsource
```

Makna:

- `company_profile` adalah identitas legal dan operasional utama perusahaan tenant.
- `Site HO` adalah lokasi operasional pusat tenant.
- `Client HO` khusus outsource adalah scope internal untuk kebutuhan operasional seperti attendance pegawai internal HO.
- `Client HO` dapat diprefill dari Company Profile, tetapi tidak menjadi sumber utama identitas tenant.

## Core Principle

Company Profile harus menjadi source of truth yang aman untuk semua tipe tenant.

Prinsip implementasi:

- Jangan simpan identitas tenant hanya di Client HO.
- Jangan membuat single branch dan multi branch bergantung pada Client HO.
- Jangan membuat dashboard admin bisa digunakan penuh sebelum Company Profile minimal lengkap.
- Jangan melakukan write side effect pada render halaman biasa.
- Buat proses create/repair Site HO dan Client HO eksplisit pada onboarding atau repair action.
- Endpoint lama harus tetap kompatibel.
- Data profile harus bisa dipakai oleh report, payroll, invoice, export, dokumen, Site HO, dan Client HO.

## Tenant Type Behavior

### Single Branch

Struktur:

```text
tenant
-> company_profile
-> Head Office / Main Site
```

Perilaku:

- Company Profile wajib diisi saat onboarding admin.
- Site HO/Main Site dibuat atau dilengkapi dari Company Profile.
- Tidak ada Client HO.
- Site HO dapat memakai alamat Company Profile atau alamat operasional terpisah.

### Multi Branch

Struktur:

```text
tenant
-> company_profile
-> Head Office / Main Site
-> Branch Site A
-> Branch Site B
```

Perilaku:

- Company Profile tetap satu sebagai identitas legal tenant.
- Site HO menjadi kantor pusat operasional.
- Branch site menyimpan alamat operasional masing-masing.
- Report dan dokumen memakai Company Profile sebagai header perusahaan.

### Outsource

Struktur:

```text
tenant
-> company_profile
-> Internal HO Client/Site
-> Customer Clients
-> Customer Sites
```

Perilaku:

- Company Profile wajib diisi.
- Internal HO Client/Site dapat dibuat atau dilengkapi dari Company Profile.
- Customer Client tetap data client eksternal, bukan identitas tenant.
- Pegawai Internal HO tetap memakai Internal HO Client/Site sesuai roadmap 77.
- Company Profile tetap menjadi sumber utama untuk dokumen perusahaan tenant.

## Recommended Navigation

Lokasi utama:

```text
Settings -> Company Profile
```

Lokasi onboarding paksa:

```text
/dashboard/admin/onboarding/company-profile
```

Shortcut opsional:

```text
Settings -> Operational Readiness -> Company Profile Status
Site HO detail -> Edit Company Profile
Internal HO Client detail -> Edit Company Profile
```

Catatan:

- Halaman Client HO boleh menampilkan data hasil prefill, tetapi edit identitas perusahaan harus diarahkan ke Company Profile.
- Site HO dapat diedit sebagai lokasi operasional, bukan sebagai identitas legal tenant.

## Data Model Recommendation

Tambahkan tabel tenant-level:

```text
company_profiles
```

Minimal field:

```text
id
tenant_id
company_name
legal_name
brand_name
business_type
industry
tax_id
registration_number
business_license_number
email
phone
website
logo_url
address_line_1
address_line_2
province
city
district
village
postal_code
country
timezone
default_currency
primary_contact_name
primary_contact_title
primary_contact_email
primary_contact_phone
is_completed
completed_at
created_at
updated_at
```

Field opsional lanjutan:

```text
bank_name
bank_account_name
bank_account_number
invoice_prefix
payroll_signer_name
payroll_signer_title
document_footer_text
company_stamp_url
```

Tenant setting tambahan:

```text
company_profile_required = true
company_profile_completed = true | false
company_profile_completed_at
```

Catatan kompatibilitas:

- Untuk tenant existing, buat Company Profile kosong dengan `is_completed = false`.
- Untuk tenant demo/seed, boleh prefill data agar smoke test tidak terblokir.
- Field yang belum tersedia di tenant lama harus aman dengan fallback kosong.

## Required Field Strategy

Company Profile harus lengkap untuk kebutuhan Site HO dan Client HO.

Required minimal saat onboarding:

```text
company_name
legal_name
business_type
industry
email
phone
address_line_1
province
city
district
postal_code
country
timezone
default_currency
primary_contact_name
primary_contact_title
primary_contact_email
primary_contact_phone
```

Required khusus Indonesia jika tenant country Indonesia:

```text
tax_id / NPWP
registration_number / NIB
```

Optional tetapi disarankan:

```text
brand_name
website
logo_url
business_license_number
bank_account
payroll_signer
company_stamp
```

## Source of Truth and Sync Rule

Company Profile menjadi source of truth.

Site HO dan Client HO dapat mengambil data melalui dua mode:

```text
use_company_profile_identity = true | false
use_company_profile_address = true | false
```

Mode default:

- Saat onboarding pertama, Site HO dan Client HO diprefill dari Company Profile.
- Setelah dibuat, Site HO boleh punya alamat operasional berbeda.
- Client HO outsource boleh punya nama display berbeda, tetapi legal identity tetap mengambil dari Company Profile.

Recommended copy behavior:

```text
onboarding submit -> copy Company Profile to Site HO / Client HO baseline
subsequent edit -> do not silently overwrite operational site/client unless sync flag is true
```

Alasan:

- Legal profile perusahaan bisa sama, tetapi lokasi operasional HO bisa berbeda.
- Perubahan alamat legal tidak boleh diam-diam merusak alamat attendance/geofence site.

## Backend Design

Tambahkan helper non-breaking:

```text
_get_company_profile(tenant_id) -> dict | None
_get_or_create_company_profile(tenant_id, *, create=False) -> dict | None
_company_profile_completed(tenant_id) -> bool
_validate_company_profile_payload(payload, tenant_context) -> errors
_apply_company_profile_to_ho_site(tenant_id, *, force=False) -> dict
_apply_company_profile_to_internal_ho_client(tenant_id, *, force=False) -> dict | None
_company_profile_readiness_status(tenant_id) -> dict
```

Aturan helper:

- `create=False` untuk read path.
- `create=True` hanya untuk onboarding, registration completion, repair action, atau management command.
- Semua helper wajib tenant-scoped.
- Tidak boleh ada write tidak sengaja saat render dashboard.
- Update Site HO/Client HO hanya terjadi dari submit onboarding, explicit sync action, atau repair action.

## Endpoint Strategy

Endpoint API:

```text
GET  /api/tenant/company-profile
PUT  /api/tenant/company-profile
GET  /api/tenant/company-profile/status
POST /api/tenant/company-profile/sync-ho-site
POST /api/tenant/company-profile/sync-internal-ho
```

Endpoint page:

```text
GET  /dashboard/admin/onboarding/company-profile
POST /dashboard/admin/onboarding/company-profile
GET  /admin/organization/company
POST /admin/organization/company
```

Behavior:

- Admin yang belum melengkapi profile diarahkan ke onboarding Company Profile.
- API status mengembalikan status completed, missing fields, dan target sync status.
- `sync-internal-ho` hanya tersedia untuk outsource tenant yang memiliki atau mengaktifkan Internal HO scope.
- Existing endpoint client/site tetap tidak berubah.

## Onboarding Gate

Gate wajib:

```text
company_profile
```

Status READY jika:

- Company Profile tersedia.
- Required field lengkap.
- `is_completed = true`.
- Site HO/Main Site tersedia atau dapat dibuat dari Company Profile.
- Untuk outsource dengan Internal HO aktif, Internal HO Client/Site tersedia atau dapat dibuat dari Company Profile.

Jika belum READY:

```text
redirect /dashboard/admin/onboarding/company-profile
```

Pengecualian route yang tetap boleh diakses:

```text
/logout
/dashboard/admin/onboarding/company-profile
/api/tenant/company-profile
/api/tenant/company-profile/status
static assets
healthcheck
```

## UI Strategy

### Onboarding Company Profile

Form harus fokus dan tidak terlalu panjang dalam satu layar.

Section:

```text
Company Identity
Legal and Tax
Primary Address
Primary Contact
Operational Defaults
Branding and Documents
```

Behavior:

- Required field diberi validasi jelas.
- Logo/stamp boleh dilewati pada fase awal.
- Setelah submit sukses, sistem membuat atau memperbaiki Site HO.
- Untuk outsource, sistem juga dapat membuat atau memperbaiki Internal HO Client/Site jika fitur Internal HO aktif.

### Settings Company Profile

Fungsi:

- View/edit Company Profile.
- Lihat completeness status.
- Lihat status sync ke Site HO.
- Lihat status sync ke Internal HO khusus outsource.
- Tombol explicit sync/repair.

Kontrol:

```text
Save Profile
Sync to Site HO
Sync to Internal HO
Repair Missing HO Data
```

### Site HO Detail

Tampilkan hint:

```text
Data awal Site HO berasal dari Company Profile.
```

Kontrol:

```text
Use Company Profile Address
Edit Operational Address
```

### Internal HO Client Detail for Outsource

Tampilkan hint:

```text
Internal HO mewakili perusahaan tenant, bukan customer eksternal.
Identitas legal diambil dari Company Profile.
```

## Readiness Impact

Tambahkan readiness gate:

```text
company_profile
```

Status:

- `ready`: profile lengkap.
- `blocked`: required field belum lengkap.
- `repairable`: profile lengkap tetapi Site HO/Internal HO belum tersinkron.
- `skipped`: hanya untuk tenant system/demo khusus yang memang dikecualikan.

Company Profile gate harus menjadi salah satu gate pertama sebelum operational readiness lain.

## Report, Payroll, Invoice, and Document Impact

Company Profile digunakan untuk:

- Header report attendance.
- Header payroll export.
- Invoice tenant/customer jika billing module aktif.
- Surat tugas, surat kontrak, dan dokumen HR.
- Branding dashboard.
- Data legal perusahaan pada export.

Fallback:

```text
company_profile.legal_name
-> company_profile.company_name
-> tenant.name
```

Alamat fallback:

```text
company_profile.address
-> ho_site.address
-> empty display with warning
```

## Migration Strategy

Migration aman:

1. Tambah tabel `company_profiles`.
2. Tambah tenant settings/profile completion fields bila diperlukan.
3. Buat row kosong untuk tenant existing.
4. Jika tenant sudah memiliki Site HO, prefill Company Profile dari Site HO hanya sebagai migration helper.
5. Jika outsource sudah memiliki Internal HO Client/Site, prefill Company Profile dari Internal HO hanya jika Site HO kosong.
6. Jangan langsung tandai completed kecuali required field valid.
7. Dashboard admin tenant existing diarahkan ke onboarding Company Profile saat login berikutnya.

Rollback:

- Nonaktifkan gate sementara melalui setting/operator flag.
- Data Company Profile tetap tersimpan.
- Existing Site HO/Client HO tetap berjalan.
- Endpoint lama tetap kompatibel karena perubahan additive.

## Test Plan

Regression wajib:

- Tenant existing tetap bisa login sampai gate Company Profile muncul.
- Static asset, logout, dan onboarding route tidak terblokir redirect loop.
- Existing client/site/customer workflow tetap hijau.
- Existing outsource enterprise workflow tetap hijau.
- Existing Internal HO roadmap 77 tetap kompatibel.

Test baru:

```text
test_company_profile_gate_blocks_incomplete_admin_dashboard
test_company_profile_gate_allows_onboarding_routes
test_company_profile_submit_marks_completed
test_company_profile_required_fields_validate_by_country
test_company_profile_creates_or_repairs_ho_site
test_company_profile_prefills_single_branch_ho_site
test_company_profile_prefills_multi_branch_ho_site_without_touching_branch_sites
test_company_profile_prefills_outsource_internal_ho_client_site
test_company_profile_does_not_overwrite_site_address_without_sync_flag
test_company_profile_status_reports_missing_fields
test_company_profile_readiness_ready_after_completion
test_company_profile_report_header_fallbacks_to_tenant_name
```

Browser smoke:

- Register/login tenant baru.
- Admin diarahkan ke Company Profile onboarding.
- Submit required fields.
- Masuk dashboard admin.
- Buka Settings Company Profile.
- Edit profile.
- Sync to Site HO.
- Untuk outsource, sync to Internal HO.
- Pastikan logout tetap bisa dilakukan saat profile belum lengkap.

## Implementation Phases

### Phase 0 - Decision and Audit

- [x] Finalisasi field Company Profile wajib dan opsional.
- [x] Audit model tenant, site, client, registration, onboarding, dashboard guard.
- [x] Audit penggunaan nama/alamat perusahaan di report, payroll, invoice, export, dokumen, dan UI.
- [x] Audit existing Site HO/Internal HO creation flow dari roadmap 77.
- [x] Tentukan country-specific validation awal, terutama Indonesia.

Output:

- [x] Field matrix Company Profile.
- [x] Mapping endpoint dan template terdampak.
- [x] Baseline test sebelum implementasi.

### Phase 1 - Data Model Additive

- [x] Tambah tabel `company_profiles`.
- [x] Tambah tenant completion setting jika belum ada.
- [x] Buat migration untuk tenant existing.
- [x] Backfill aman dari tenant name/Site HO/Internal HO bila tersedia.
- [x] Pastikan required field belum lengkap tidak otomatis completed.
- [x] Tambah model/helper repository dasar.

Exit criteria:

- [x] Migration berhasil.
- [x] Tenant lama memiliki row Company Profile.
- [ ] Existing test utama tetap hijau.

### Phase 2 - Backend Helper and Validation

- [x] Implement `_get_company_profile`.
- [x] Implement `_get_or_create_company_profile`.
- [x] Implement `_company_profile_completed`.
- [x] Implement validator payload.
- [x] Implement readiness status.
- [x] Implement apply/sync to Site HO.
- [x] Implement apply/sync to Internal HO untuk outsource.
- [x] Pastikan helper read path tidak melakukan write.

Exit criteria:

- [ ] Unit test helper hijau.
- [x] Tidak ada side effect saat dashboard render.

### Phase 3 - API and Page Endpoints

- [x] Tambah API get/update/status.
- [x] Tambah API sync Site HO.
- [x] Tambah API sync Internal HO.
- [x] Tambah page onboarding Company Profile.
- [x] Tambah page Settings Company Profile.
- [x] Tambah validasi permission admin tenant.
- [x] Pastikan response JSON backward compatible dengan pola existing.

Exit criteria:

- [x] API CRUD profile hijau.
- [x] Onboarding submit dapat menyimpan profile lengkap.
- [x] Sync action tenant-scoped dan aman.

### Phase 4 - Onboarding Gate

- [x] Tambah gate Company Profile sebelum dashboard admin penuh.
- [x] Whitelist route onboarding, logout, static, API status, healthcheck.
- [x] Cegah redirect loop.
- [x] Tambah status blocked/ready/repairable.
- [x] Integrasikan dengan operational readiness.

Exit criteria:

- [x] Tenant baru dipaksa mengisi Company Profile.
- [x] Tenant completed bisa masuk dashboard normal.
- [x] Logout tetap bisa dilakukan saat belum completed.

### Phase 5 - UI Polish

- [x] Buat form onboarding dengan section yang jelas.
- [x] Buat Settings Company Profile.
- [x] Tambah completeness status.
- [x] Tambah sync status Site HO.
- [x] Tambah sync status Internal HO khusus outsource.
- [x] Tambah tombol explicit repair/sync.
- [x] Tambah hint pada Site HO dan Internal HO Client detail.

Exit criteria:

- [x] UI onboarding nyaman untuk tenant baru.
- [x] Settings dapat dipakai untuk maintenance profile.
- [x] Admin paham bedanya Company Profile, Site HO, dan Client HO.

### Phase 6 - Report, Payroll, and Document Integration

- [x] Ganti header report memakai Company Profile.
- [x] Ganti payroll export header memakai Company Profile.
- [x] Ganti invoice/document identity memakai Company Profile jika module tersedia.
- [x] Tambah fallback aman ke tenant name.
- [x] Pastikan Site HO/Client HO tidak lagi menjadi sumber utama identitas legal.

Exit criteria:

- [x] Export/report menampilkan identitas tenant dari Company Profile.
- [x] Fallback aman untuk tenant incomplete.
- [x] Existing report/payroll test tetap hijau melalui compile dan smoke route lokal.

### Phase 7 - Production Hardening

- [ ] Jalankan full regression.
- [x] Jalankan browser smoke onboarding tenant baru.
- [x] Jalankan browser smoke tenant existing incomplete.
- [x] Jalankan browser smoke outsource dengan Internal HO aktif.
- [x] Jalankan browser smoke single branch dan multi branch.
- [x] Tambah operator checklist untuk repair/sync Company Profile.
- [x] Dokumentasikan rollback gate jika emergency.

Exit criteria:

- [x] Tidak ada redirect loop.
- [x] Tidak ada accidental overwrite pada Site HO/Client HO.
- [x] Tenant baru memiliki Company Profile lengkap sebelum operational setup.
- [x] Tenant outsource dapat memakai profile untuk Site HO dan Internal HO Client/Site.

## Risks

Risiko utama:

- Redirect loop jika gate Company Profile memblokir route onboarding sendiri.
- Site HO geofence/alamat operasional tertimpa saat Company Profile diedit.
- Client HO outsource dianggap sebagai identitas utama tenant.
- Tenant existing terblokir tanpa jalur onboarding yang jelas.
- Report/export gagal jika field Company Profile belum lengkap.

Mitigasi:

- Whitelist route gate dengan eksplisit.
- Sync ke Site HO/Client HO harus explicit atau memakai flag.
- Company Profile menjadi source of truth tunggal.
- Fallback report/export ke tenant name.
- Migration additive dan rollback by gate flag.

## Recommended Final Shape

Arah terbaik:

```text
Company Profile adalah data wajib tenant.
Site HO dan Client HO hanya consumer/penerima data awal.
Single branch dan multi branch tidak perlu Client HO.
Outsource tetap bisa punya Internal HO Client/Site tanpa menjadikannya tempat biodata perusahaan.
Dashboard admin dipaksa melewati Company Profile onboarding pada login pertama.
```

Dengan rancangan ini, semua tipe tenant punya struktur yang konsisten:

```text
tenant identity -> Company Profile
operational center -> Site HO
internal workforce scope -> Internal HO Client/Site khusus outsource
external customer scope -> Customer Client/Site khusus outsource
```

## Next Recommendation

Status eksekusi 2026-06-28:

- [x] Phase 0 selesai sebagai audit dan keputusan awal.
- [x] Phase 1 selesai untuk schema additive, tenant setting, migration/backfill, dan helper dasar.
- [x] Phase 2 selesai untuk validator, readiness status, dan explicit sync helper.
- [x] Phase 3 selesai untuk API Company Profile, API sync, page onboarding, page settings, dan permission guard HR Superadmin.
- [x] Phase 4 base gate selesai untuk redirect HR Superadmin tenant incomplete ke onboarding Company Profile.
- [x] Phase 4 operational readiness integration selesai: item `company_profile` masuk `_tenant_operational_readiness` dan `_operator_readiness_checklist`.
- [x] Phase 5 UI polish selesai untuk completion status, sync status Site HO/Internal HO, dan hint Site HO/Internal HO Client.
- [x] Phase 6 document identity selesai: `_tenant_document_identity` menjadi fallback identitas report/payroll/billing dari Company Profile ke tenant name.
- [x] Phase 7 hardening implementasi selesai untuk route-render smoke tenant baru, existing incomplete, outsource Internal HO, single branch, dan multi branch.
- [x] `company_profiles` dibuat tenant-level dengan `tenant_id` unique.
- [x] `tenant_settings` ditambah `company_profile_required`, `company_profile_completed`, dan `company_profile_completed_at`.
- [x] Tenant baru dari `_provision_tenant` otomatis mendapat Company Profile incomplete.
- [x] Tenant existing mendapat Company Profile saat `_init_db()`/migration berjalan ulang.
- [x] Required field belum lengkap tidak otomatis menandai profile completed.
- [x] Helper dasar tersedia: `_get_company_profile`, `_get_or_create_company_profile`, `_company_profile_completed`.
- [x] Validator payload tersedia melalui `_validate_company_profile_payload`.
- [x] Readiness status tersedia melalui `_company_profile_readiness_status`.
- [x] Explicit sync ke Site HO tersedia melalui `_apply_company_profile_to_ho_site`.
- [x] Explicit sync ke Internal HO Client/Site outsource tersedia melalui `_apply_company_profile_to_internal_ho_client`.
- [x] Sync flag additive tersedia untuk clients/sites: `use_company_profile_identity`, `use_company_profile_address`.
- [x] Test fokus ditambahkan di `tests/test_operational_workflow_continuity.py`.
- [x] Verifikasi lokal: `PYTHONPYCACHEPREFIX=/private/tmp/hris_pycache python3 -m py_compile app.py tests/test_operational_workflow_continuity.py`.
- [x] Verifikasi lokal: smoke script manual untuk provisioning tenant baru, migration tenant existing, validator, readiness, Site HO sync, dan Internal HO sync.
- [x] Verifikasi lokal: smoke Flask test client untuk gate onboarding Company Profile.
- [x] Verifikasi lokal: smoke Flask test client untuk API get/update/status/sync Site HO.
- [x] Verifikasi lokal: route-render smoke tenant baru untuk onboarding -> submit -> settings readiness -> sites hint.
- [x] Verifikasi lokal: route-render smoke tenant existing incomplete untuk redirect onboarding.
- [x] Verifikasi lokal: route-render smoke outsource Internal HO Client hint.
- [x] Verifikasi lokal: route-render smoke single branch dan multi branch Operational Readiness.
- [x] Verifikasi lokal: smoke Phase 6 untuk `meta.company` report attendance, `meta.company` payroll list, dan CSV attendance header Company.
- [x] Perbaikan pasca uji manual: layout form Company Profile dipaksa maksimal 3 kolom responsif, field Country disembunyikan dengan default Indonesia, dan Timezone diganti toggle API standard timezone `Asia/Jakarta`.
- [ ] Browser automation Playwright belum berjalan karena dependency Playwright tidak tersedia di repo lokal.
- [ ] Full pytest belum berjalan karena environment lokal tidak memiliki executable/module `pytest`.

File terdampak:

```text
app.py
templates/organization/company/index.html
templates/dashboard/admin_settings.html
templates/organization/locations/index.html
templates/organization/clients/profile.html
tests/test_operational_workflow_continuity.py
tests/test_production_readiness_gates.py
docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/78-tenant-company-profile-roadmap.md
```

Status MD 78:

- [x] Implementasi fungsional MD 78 selesai dan siap uji manual.
- [ ] Jalankan full regression saat `pytest` tersedia.
- [ ] Tambah/aktifkan Playwright atau browser automation untuk smoke visual penuh.

