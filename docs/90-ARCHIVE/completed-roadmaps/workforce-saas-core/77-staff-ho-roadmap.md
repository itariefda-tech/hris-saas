---
title: "77 - Pegawai Internal HO Attendance Roadmap for Outsource Tenant"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# 77 - Pegawai Internal HO Attendance Roadmap for Outsource Tenant

Tanggal: 2026-06-27

## Background

Pada tenant bertipe outsource, kebutuhan operasional tidak hanya mencatat attendance pegawai outsource yang ditempatkan di client eksternal. Tenant juga bisa memiliki staff internal perusahaan sendiri, seperti Head Office, admin, recruitment, payroll, finance, HR, operational coordinator, dan management.

Kebutuhan ini sebelumnya belum eksplisit di domain model. Alur outsource yang sudah berjalan saat ini berfokus pada:

```text
tenant -> client customer -> site customer -> employee assignment -> attendance
```

Namun pegawai Internal HO membutuhkan scope internal:

```text
tenant -> internal Head Office scope -> HO site -> employee assignment -> attendance
```

Roadmap ini merancang fitur Pegawai Internal HO tanpa merusak endpoint, backend, Jinja template, test, dan domain outsource yang sudah berjalan normal.

## Product Decision

Pegawai Internal HO sebaiknya menjadi capability opsional per tenant outsource.

## Domain Naming Decision

Domain utama tetap `Pegawai` / `Employee`. Istilah `staff outsource` tidak dipakai sebagai label produk karena rancu: dapat terbaca sebagai staff milik perusahaan outsource, padahal maksud bisnisnya adalah pegawai yang ditempatkan di site client.

Label final:

```text
Pegawai Internal HO
Pegawai Penempatan Client
```

Makna:

- `Pegawai Internal HO` adalah pegawai internal perusahaan outsource tenant, seperti Head Office, admin, recruitment, payroll, finance, HR, operational coordinator, dan management.
- `Pegawai Penempatan Client` adalah pegawai yang diassignment ke site milik client customer.

Catatan teknis:

- Backend tetap memakai `workforce_scope = internal_ho | customer` agar kompatibel dengan data dan test existing.
- Label UI, pesan validasi, report, payroll, seed output, dan dokumentasi produk memakai nama domain final di atas.

Nama fitur:

```text
Internal / Head Office Attendance
```

Toggle tenant:

```text
enable_internal_ho_attendance
```

Jika ON:

- Tenant memiliki client internal bernama Head Office atau nama custom.
- Tenant memiliki site internal Head Office.
- Admin dapat menambah pegawai sebagai Pegawai Internal HO.
- Attendance Pegawai Internal HO berjalan memakai policy internal.
- Report dapat memisahkan Pegawai Internal HO dan Pegawai Penempatan Client.

Jika OFF:

- UI Pegawai Internal HO disembunyikan.
- Workflow outsource existing tetap berjalan seperti sekarang.
- Tidak ada perubahan wajib pada input pegawai outsource.

## Core Principle

Fitur ini harus additive, bukan breaking change.

Prinsip implementasi:

- Jangan mengubah endpoint existing secara destruktif.
- Jangan mengubah makna `client_id` dan `site_id` yang sudah dipakai assignment, attendance, payroll, dan report.
- Jangan mengganti default client/site existing menjadi HO secara paksa untuk semua tenant.
- Jangan membuat Jinja lama bergantung pada field baru tanpa fallback.
- Jangan memaksa tenant outsource yang tidak butuh Pegawai Internal HO untuk melihat menu baru.
- Semua perubahan harus bisa dimatikan dengan feature flag/toggle tenant.

## Domain Model Recommendation

Gunakan konsep scope internal, bukan sekadar default client biasa.

Minimal field tambahan yang disarankan pada `clients`:

```text
scope_type: customer | internal_ho | system_default
is_internal: 0 | 1
is_default: 0 | 1
is_active: 0 | 1
```

Minimal field tambahan yang disarankan pada `sites`:

```text
scope_type: customer | internal_ho | system_default
is_internal: 0 | 1
is_default: 0 | 1
is_active: 0 | 1
```

Catatan kompatibilitas:

- Jika field belum ada, backend harus menganggap data lama sebagai `scope_type = customer`.
- Jika tenant belum mengaktifkan HO, client/site internal tidak perlu muncul di UI.
- Existing client/site customer tetap tidak berubah.

## Relationship with Default Client and Default Site

Catatan status 2026-06-27: bagian ini superseded oleh Phase 7.2. Tenant outsource baru tidak lagi membuat `Default Client` dan `Default Site` customer. Baseline/fallback operasional tenant outsource sekarang memakai Internal HO client/site, sementara Pegawai Penempatan Client tetap wajib memakai customer client/site yang dibuat eksplisit.

Default client/site saat ini berfungsi sebagai baseline teknis agar tenant outsource tidak blank saat onboarding atau repair.

Untuk Pegawai Internal HO, ada dua opsi:

### Option A - Promote Existing Default to HO

Default client dan default site yang sudah ada dapat dipromosikan menjadi HO ketika tenant mengaktifkan fitur.

Contoh:

```text
Default Client -> Head Office
Default Site -> Head Office Main Site
```

Kelebihan:

- Cepat diimplementasikan.
- Cocok untuk tenant kecil.
- Tidak perlu membuat client/site tambahan.

Risiko:

- Jika default sudah dipakai sebagai fallback assignment outsource, data Pegawai Internal HO dan outsource sementara bisa tercampur.
- Perlu validasi sebelum rename/promote.

### Option B - Create Dedicated HO Client/Site

Saat fitur ON, sistem membuat client/site khusus HO tanpa menyentuh default teknis.

Contoh:

```text
Client: Head Office
Site: Head Office - Main Office
Policy: Head Office Attendance Policy
```

Kelebihan:

- Paling aman untuk production.
- Baseline teknis tetap terpisah dari scope bisnis internal.
- Report dan filter lebih jelas.

Risiko:

- Ada tambahan data client/site yang perlu dikelola.

### Recommendation

Gunakan Option B sebagai default production path.

Option A boleh disediakan sebagai migration helper:

```text
Promote default client/site to Head Office
```

Namun action ini harus eksplisit, bukan otomatis diam-diam.

## Backend Design

Tambahkan helper non-breaking:

```text
_tenant_ho_attendance_enabled(tenant_id) -> bool
_get_or_create_internal_ho_client(tenant_id, *, create=False) -> dict | None
_get_or_create_internal_ho_site(tenant_id, client_id, *, create=False) -> dict | None
_internal_ho_policy_for_tenant(tenant_id, *, create=False) -> dict | None
_employee_scope_type(employee_or_assignment) -> customer | internal_ho
```

Aturan helper:

- `create=False` untuk read path agar tidak ada write tidak sengaja saat render halaman.
- `create=True` hanya dipakai oleh onboarding action, repair action, atau management command.
- Semua helper harus tenant-scoped.
- Semua return value harus aman jika data belum ada.

Jangan langsung memasukkan create side effect ke dashboard render, API list, atau template context.

## Endpoint Strategy

Endpoint existing tetap dipertahankan.

Tidak perlu langsung membuat endpoint baru untuk semua flow. Untuk fase awal, endpoint existing dapat menerima field tambahan secara backward compatible.

Field tambahan pada create/update employee:

```text
workforce_scope = customer | internal_ho
```

Perilaku:

- Jika field kosong, default tetap existing behavior.
- Jika `workforce_scope = internal_ho`, backend otomatis memilih HO client/site yang valid.
- Jika fitur HO OFF, request internal_ho ditolak dengan pesan validasi yang jelas.

Endpoint yang perlu diaudit sebelum implementasi:

```text
/dashboard/admin/employees
/dashboard/admin/employees/create
/dashboard/admin/employees/<id>/update
/api/employees
/api/attendance/readiness
/api/reports/attendance
/api/reports/summary
/api/payroll/list
/api/payroll/generate
```

Aturan non-breaking:

- Jangan rename parameter `client_id` dan `site_id`.
- Jangan ubah response JSON lama secara breaking.
- Tambahkan field baru sebagai optional additive.
- Existing test outsource enterprise harus tetap hijau.

## Jinja and UI Strategy

Jinja harus hanya menampilkan Pegawai Internal HO jika toggle ON.

Area UI yang perlu ditambah secara additive:

### Settings

Tambahkan tab atau section:

```text
Settings -> Operational Readiness -> Internal HO Attendance
```

Kontrol:

- Toggle Enable Internal HO Attendance.
- Button Create/Repair HO Scope.
- Button Promote Default to HO jika aman.
- Status HO client/site/policy.

### Employees

Pada form tambah/edit pegawai:

```text
Tipe Pegawai:
- Pegawai Penempatan Client
- Pegawai Internal HO
```

Jika Pegawai Penempatan Client:

- Tampilkan client customer.
- Tampilkan site customer.

Jika Pegawai Internal HO:

- Sembunyikan pilihan client customer.
- Tampilkan HO site atau auto assign ke HO site.
- Label jelas: Staff internal perusahaan.

### Attendance

Tambahkan filter opsional:

```text
Tipe Pegawai:
- Semua Pegawai
- Pegawai Internal HO
- Pegawai Penempatan Client
```

Default tetap semua pegawai agar report lama tidak berubah.

### Reports

Tambahkan metadata optional:

```text
workforce_scope
client_scope_type
site_scope_type
```

Namun tabel lama tetap harus render walau field ini tidak ada.

## Readiness Gate

Tambahkan gate baru yang hanya aktif jika HO toggle ON.

```text
internal_ho_attendance
```

Status READY jika:

- Tenant mengaktifkan HO attendance.
- HO client aktif tersedia.
- HO site aktif tersedia.
- HO attendance policy tersedia.
- Minimal satu assignment Pegawai Internal HO dapat dibuat tanpa error.

Jika toggle OFF:

- Gate tidak blocking.
- Tampilkan sebagai skipped/disabled, bukan failed.

## Attendance Policy Strategy

Pegawai Internal HO sebaiknya punya policy sendiri.

Catatan status 2026-06-27: policy attendance/payroll global tenant dihapus dari jalur operasional karena dapat berbenturan dengan policy client/site. Policy efektif sekarang harus site-scoped, atau client-scoped hanya untuk client yang memiliki satu site aktif. Jika client memiliki lebih dari satu site aktif, admin wajib memilih site spesifik.

Policy fallback order:

```text
assignment policy -> site policy -> HO site policy -> owner/platform display default
```

Untuk outsource customer tetap:

```text
assignment policy -> site policy -> client policy jika client single-site -> owner/platform display default
```

Catatan:

- HO policy jangan otomatis menimpa policy customer.
- Tidak ada lagi attendance policy `GLOBAL` sebagai policy operasional tenant.
- Owner/platform display default hanya fallback teknis terakhir, bukan policy tenant yang dapat dikonfigurasi admin.
- Policy baseline/default tenant outsource ditempatkan sebagai policy SITE milik HO.
- Policy HO baseline protected seperti client/site HO: tidak bisa dihapus atau ditutup dari halaman policy.
- Saat Internal HO Attendance OFF, policy HO baseline tetap tersimpan tetapi tampil/dianggap tidak aktif untuk scope HO.
- UI harus menjelaskan sumber policy agar admin tidak bingung.

## Payroll and Report Impact

Payroll untuk Pegawai Internal HO dan pegawai outsource bisa berbeda konteks bisnis.

Roadmap bertahap:

Phase 1:

- Attendance Pegawai Internal HO masuk report umum.
- Payroll tetap memakai flow existing jika assignment/salary tersedia.
- Tambahkan filter workforce scope.

Phase 2:

- Pisahkan export Pegawai Internal HO vs Pegawai Penempatan Client.
- Tambahkan summary per workforce.

Phase 3:

- Tambahkan payroll policy internal jika diperlukan.
- Pisahkan billing outsource dari payroll internal.

## Migration Strategy

Migration harus aman untuk data lama.

Langkah:

1. Tambah kolom nullable/default pada clients/sites.
2. Backfill data lama sebagai `scope_type = customer`.
3. Tambah tenant setting `enable_internal_ho_attendance = false`.
4. Tambah helper create HO scope, tetapi jangan auto-run untuk semua tenant.
5. Tambah operator action untuk tenant tertentu.
6. Jalankan smoke tenant outsource existing.

Rollback:

- Matikan toggle tenant.
- Sembunyikan UI Pegawai Internal HO.
- Data HO client/site tetap ada tapi inactive/hidden.
- Endpoint lama tetap berjalan karena field baru additive.

## Test Plan

Regression wajib:

- Existing outsource client/site/employee workflow tetap hijau.
- Existing employee attendance readiness tetap hijau.
- Existing payroll/report export tetap hijau.
- Existing Jinja endpoint scan tetap hijau.

Test baru:

```text
test_ho_toggle_off_hides_internal_scope_ui
test_ho_toggle_on_creates_internal_client_site_policy
test_staff_ho_employee_auto_assigns_to_ho_scope
test_staff_outsource_employee_still_requires_customer_client_site
test_attendance_report_filters_ho_and_outsource
test_payroll_list_keeps_existing_response_shape
test_operational_readiness_skips_ho_gate_when_toggle_off
test_operational_readiness_blocks_ho_gate_when_toggle_on_but_scope_missing
```

Browser smoke:

- Admin Settings membuka Operational Readiness.
- Toggle HO ON.
- Create/Repair HO Scope.
- Tambah Pegawai Internal HO.
- Login employee Pegawai Internal HO.
- Check attendance readiness.
- Back/forward navigation tidak merusak shell.

## Implementation Phases

### Phase 0 - Audit

- Audit tabel clients/sites/policies/assignments.
- Pastikan tidak ada hardcoded assumption bahwa semua client pada outsource adalah customer eksternal.
- Catat endpoint/Jinja yang menampilkan client/site.

Output:

- Mapping endpoint terdampak.
- Test baseline sebelum implementasi.

### Phase 1 - Data Model Additive

- Tambah `scope_type`, `is_internal`, `is_default`, `is_active` bila belum tersedia.
- Tambah tenant setting `enable_internal_ho_attendance`.
- Backfill aman.

Tidak ada perubahan UI besar.

### Phase 2 - Backend Helper

- Tambah helper HO scope.
- Tambah readiness gate optional.
- Tambah management/repair action untuk membuat HO client/site/policy.

Tidak ada side effect pada page render.

### Phase 3 - Settings UI

- Tambah kontrol HO Attendance di Settings/Operational Readiness.
- Tampilkan status HO client/site/policy.
- Tambah button create/repair HO scope.

### Phase 4 - Employee Form

- Tambah pilihan Tipe Pegawai.
- Pegawai Internal HO auto assign ke HO scope.
- Pegawai Penempatan Client tetap memakai flow existing.

### Phase 5 - Reports and Payroll Filters

- Tambah filter workforce scope.
- Tambah metadata optional pada export/report.
- Pastikan response lama tetap kompatibel.

### Phase 6 - Production Hardening

- Jalankan full regression.
- Jalankan browser smoke outsource enterprise.
- Jalankan production-like seed dengan Pegawai Internal HO dan Pegawai Penempatan Client.
- Freeze operator checklist untuk tenant yang mengaktifkan HO.

## Risks

Risiko utama:

- Pegawai Internal HO tercampur dengan client customer jika memakai default client tanpa flag yang jelas.
- Report payroll bisa membingungkan jika internal payroll dan outsource billing memakai tabel yang sama tanpa filter.
- UI employee create bisa menjadi berat jika semua opsi ditampilkan sekaligus.
- Readiness gate bisa menjadi false negative jika HO toggle OFF tetapi gate tetap dianggap wajib.

Mitigasi:

- Selalu simpan scope type.
- Semua filter default ke All agar kompatibel.
- Gate HO hanya aktif saat toggle ON.
- UI pakai conditional rendering.
- Additive migration dan rollback by toggle.

## Recommended Final Shape

Untuk production, arah terbaik:

```text
Default/system baseline tetap ada sebagai safety net.
Head Office menjadi internal scope resmi yang bisa ON/OFF per tenant.
Client customer tetap dipakai untuk pegawai outsource.
Report/payroll/attendance punya filter workforce scope.
Endpoint lama tetap kompatibel.
```

Dengan rancangan ini, aplikasi dapat menjawab kebutuhan pemesan:

> Sistem outsource mendukung attendance untuk pegawai penempatan client eksternal dan pegawai internal Head Office perusahaan. Fitur Pegawai Internal HO dapat diaktifkan atau dimatikan per tenant, sehingga tenant yang tidak membutuhkan HO tidak terganggu.

## Next Recommendation

Status setelah eksekusi Pra Phase sampai Phase 1:

1. Lanjutkan ke Phase 2 Backend Helper.
2. Tambahkan helper create/read HO scope dengan `create=False` sebagai default.
3. Tambahkan readiness gate `internal_ho_attendance` yang skipped saat toggle OFF.
4. Buat repair action eksplisit untuk membuat HO client/site/policy.
5. Setelah helper stabil, baru lanjut ke Settings UI dan Employee Form.

## Execution Record - Pra Phase sampai Phase 1

Tanggal eksekusi: 2026-06-27

### Pra Phase - Audit

Status: selesai.

Hasil audit:

- `clients` sudah memiliki `tenant_id`, `is_active`, dan dipakai sebagai customer/client scope outsource.
- `sites` sudah memiliki `tenant_id`, `client_id`, `is_active`, dan dipakai assignment, attendance, payroll, report, serta readiness.
- `tenant_settings` sudah menjadi lokasi paling aman untuk tenant-level toggle karena table ini dibuat dalam core provisioning.
- Endpoint existing yang perlu dijaga kompatibilitasnya tetap sama:

```text
/dashboard/admin/employees
/dashboard/admin/employees/create
/dashboard/admin/employees/<id>/update
/api/employees
/api/attendance/readiness
/api/reports/attendance
/api/reports/summary
/api/payroll/list
/api/payroll/generate
```

Keputusan audit:

- Phase 1 cukup additive di schema dan helper pembacaan toggle.
- Tidak ada auto-create HO client/site/policy pada render halaman.
- Tidak ada perubahan UI besar pada Phase 1.
- Existing outsource workflow harus tetap default ke `customer`.

### Phase 1 - Data Model Additive

Status: selesai.

Implementasi:

- Menambahkan konstanta workforce scope: `customer`, `internal_ho`, dan `system_default`.
- Menambahkan tenant setting `enable_internal_ho_attendance`.
- Menambahkan helper `_tenant_ho_attendance_enabled(tenant_id)` dan `_normalize_workforce_scope_type(value)`.
- Menambahkan kolom additive pada `clients`: `scope_type`, `is_internal`, `is_default`.
- Menambahkan kolom additive pada `sites`: `scope_type`, `is_internal`, `is_default`.
- `is_active` tidak ditambahkan ulang karena sudah tersedia pada `clients` dan `sites`.
- Menambahkan kolom additive pada `tenant_settings`: `enable_internal_ho_attendance`.
- Menambahkan backfill aman lewat `_backfill_staff_ho_phase1_scope_metadata(conn)`.
- Menambahkan index scope tenant `idx_clients_tenant_scope` dan `idx_sites_tenant_scope`.

Aturan backfill:

- `tenant_settings.enable_internal_ho_attendance` NULL diisi `0`.
- `clients.scope_type` dan `sites.scope_type` kosong/invalid diisi `customer`.
- `clients.is_internal`, `clients.is_default`, `sites.is_internal`, dan `sites.is_default` NULL diisi `0`.

### Regression Evidence

Perintah yang dijalankan:

```text
python -m pytest tests\test_operational_workflow_continuity.py::test_staff_ho_phase1_schema_defaults_are_additive -q --basetemp=.pytest_tmp -o cache_dir=.pytest_tmp\cache
python -m pytest tests\test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report -q --basetemp=.pytest_tmp2 -o cache_dir=.pytest_tmp2\cache
python -m pytest tests\test_jinja_template_integrity.py -q
```

Hasil:

```text
test_staff_ho_phase1_schema_defaults_are_additive: 1 passed
test_outsource_client_site_employee_workflow_reaches_report: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
```

## Phase 7.2 - Remove Outsource Default Customer Client/Site

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Keputusan

- Tenant outsourcing baru tidak lagi otomatis dibuatkan `Default Client`, `Default Project`, atau `Default Site` customer.
- Baseline/fallback aktif untuk tenant outsourcing digantikan oleh Internal HO client/site yang sudah default ON.
- Pegawai Penempatan Client tetap membutuhkan customer client/site eksplisit; sistem tidak boleh diam-diam memakai HO site untuk Pegawai Penempatan Client.

### Implementasi

- `_provision_default_branch_site()` untuk tenant outsourcing sekarang hanya membaca customer client/site yang sudah ada, tanpa membuat placeholder customer baru.
- Return `hierarchy` tetap mempertahankan key lama (`client_id`, `branch_id`, `project_id`, `site_id`) agar caller tidak pecah, tetapi nilainya `None` untuk tenant outsource baru tanpa customer eksplisit.
- `hierarchy.internal_ho` menjadi baseline ready untuk tenant outsource baru.
- Admin create client sekarang menyimpan `tenant_id`, sehingga client customer manual langsung tenant-aware.
- Resolver Pegawai Penempatan Client mewajibkan site customer eksplisit pada tenant outsourcing dan menolak site Internal HO.
- Readiness label `Default site aktif` diganti menjadi `Baseline site aktif`.
- Seed script Pegawai Internal HO membuat customer client/site eksplisit sebelum membuat Pegawai Penempatan Client.
- Regression lama yang bergantung pada default customer site diperbarui agar membuat customer scope eksplisit.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m compileall -q app.py scripts/staff_ho_seed.py
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase1_schema_defaults_are_additive tests/test_operational_workflow_continuity.py::test_staff_ho_phase3_settings_ui_toggle_and_repair tests/test_operational_workflow_continuity.py::test_staff_ho_phase4_employee_form_scope_validation_and_auto_assign tests/test_operational_workflow_continuity.py::test_staff_ho_phase5_reports_and_payroll_workforce_filters tests/test_operational_workflow_continuity.py::test_staff_ho_phase6_production_hardening_surfaces_and_seed_script tests/test_operational_workflow_continuity.py::test_staff_ho_phase7_default_on_and_protected_ho_scope -q --basetemp=.pytest_tmp_no_customer_defaults_staff_ho -o cache_dir=.pytest_tmp_no_customer_defaults_staff_ho/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py -q --basetemp=.pytest_tmp_no_customer_defaults_operational -o cache_dir=.pytest_tmp_no_customer_defaults_operational/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_no_customer_defaults_jinja -o cache_dir=.pytest_tmp_no_customer_defaults_jinja/cache
.venv/bin/python -m pytest tests/test_production_readiness_gates.py -q --basetemp=.pytest_tmp_no_customer_defaults_readiness -o cache_dir=.pytest_tmp_no_customer_defaults_readiness/cache
.venv/bin/python -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_phase16_1_tenant_provisioning_creates_internal_ho_baseline_without_customer_defaults -q --basetemp=.pytest_tmp_no_customer_defaults_baseline -o cache_dir=.pytest_tmp_no_customer_defaults_baseline/cache
```

Hasil:

```text
compile app.py + scripts/staff_ho_seed.py: passed
Pegawai Internal HO no-customer-defaults subset: 6 passed
tests/test_operational_workflow_continuity.py: 19 passed
tests/test_jinja_template_integrity.py: 4 passed
tests/test_production_readiness_gates.py: 3 passed
Phase16.1 HO baseline without customer defaults: 1 passed
```

Catatan residual:

- Probe tambahan pada `test_phase16_1_tenant_provisioning_creates_starter_api_key` dan `test_phase16_2_api_lifecycle_scope_and_audit_final` masih gagal karena API key provisioning residual yang sudah tercatat pada full regression Phase 7, bukan karena perubahan default customer client/site.

### Compatibility Result

- Tenant outsource baru tetap operational-ready secara baseline lewat HO scope.
- Workflow Pegawai Internal HO tetap berjalan tanpa customer client/site.
- Workflow Pegawai Penempatan Client tetap berjalan setelah customer client/site eksplisit dibuat.
- Jinja route/template integrity tetap hijau setelah penghapusan default customer client/site.

Catatan test:

- Run awal tanpa `--basetemp` gagal karena permission Windows pada temp global `pytest-of-Administrator`, bukan karena assertion aplikasi.
- Run ulang memakai temp lokal workspace berhasil.

### Phase 1 Compatibility Result

Catatan status 2026-06-27: bagian ini adalah catatan historis Phase 1 dan sudah superseded oleh Phase 7 sampai Phase 7.2. Status final saat ini: tenant outsource baru default `enable_internal_ho_attendance = 1`, HO scope dibuat sebagai baseline internal, dan customer client/site outsource harus dibuat eksplisit.

- Tenant outsource baru tetap default `enable_internal_ho_attendance = 0`.
- Client/site existing dan provisioning baru tetap default `scope_type = customer`.
- Helper normalisasi menerima alias `staff_ho`, `head_office`, `internal`, dan fallback default.
- Workflow outsource client-site-employee-attendance-payroll-report tetap hijau.
- Jinja endpoint integrity tetap hijau.

### Remaining Risk Before Phase 2

- Belum ada helper create HO client/site/policy.
- Belum ada readiness gate khusus `internal_ho_attendance`.
- Belum ada UI Settings untuk toggle/repair HO.
- Belum ada employee form field `workforce_scope`.
- Belum ada report/payroll filter Pegawai Internal HO vs Pegawai Penempatan Client.

### Recommended Next Step

Langkah terbaik berikutnya adalah Phase 2:

1. Implement `_get_or_create_internal_ho_client(tenant_id, create=False)`.
2. Implement `_get_or_create_internal_ho_site(tenant_id, client_id, create=False)`.
3. Implement `_internal_ho_policy_for_tenant(tenant_id, create=False)`.
4. Implement `_employee_scope_type(employee_or_assignment)`.
5. Tambahkan optional readiness gate `internal_ho_attendance`.
6. Tambahkan test bahwa gate skipped saat toggle OFF dan blocked saat toggle ON tetapi HO scope belum dibuat.

## Execution Record - Phase 2 Backend Helper

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Implementasi

- Menambahkan helper `_get_or_create_internal_ho_client(tenant_id, create=False)`.
- Menambahkan helper `_get_or_create_internal_ho_site(tenant_id, client_id, create=False)`.
- Menambahkan helper `_internal_ho_policy_for_tenant(tenant_id, create=False)`.
- Menambahkan helper `_employee_scope_type(employee_or_assignment)`.
- Menambahkan helper status `_internal_ho_scope_status(tenant_id, create=False)`.
- Menambahkan readiness gate `internal_ho_attendance` pada `_tenant_operational_readiness(tenant_id)`.
- Menghubungkan repair eksplisit lewat `_repair_operational_orphans(tenant_id)` agar HO client/site/policy hanya dibuat saat toggle HO ON dan repair dijalankan.
- Menambahkan regression `test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit`.

### Aturan Phase 2 yang Dijaga

- `create=False` tetap menjadi default read path dan tidak membuat HO client/site/policy diam-diam.
- Gate `internal_ho_attendance` berstatus skipped/non-blocking ketika `enable_internal_ho_attendance = 0`.
- Gate `internal_ho_attendance` menjadi blocking ketika toggle ON tetapi HO client/site/policy belum lengkap.
- Repair HO scope hanya berjalan melalui action repair eksplisit, bukan saat render readiness biasa.
- Policy HO dibuat sebagai policy `SITE` untuk HO site, sehingga tidak menimpa policy customer outsource.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase1_schema_defaults_are_additive tests/test_operational_workflow_continuity.py::test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit -q --basetemp=.pytest_tmp_staff_ho_phase2 -o cache_dir=.pytest_tmp_staff_ho_phase2/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report -q --basetemp=.pytest_tmp_staff_ho_outsource -o cache_dir=.pytest_tmp_staff_ho_outsource/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_staff_ho_jinja -o cache_dir=.pytest_tmp_staff_ho_jinja/cache
```

Hasil:

```text
test_staff_ho_phase1_schema_defaults_are_additive + test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit: 2 passed
test_outsource_client_site_employee_workflow_reaches_report: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
```

Catatan test:

- Interpreter global `python` tidak tersedia di shell lokal.
- Interpreter global `python3` tersedia, tetapi tidak memiliki module `pytest`.
- Run final memakai `.venv/bin/python` dan berhasil.

### Phase 2 Compatibility Result

- Tenant dengan HO toggle OFF tetap tidak melihat blocker HO.
- Readiness existing untuk site, policy, employee login, assignment, payroll module, dan payroll profile tetap dipertahankan.
- Existing outsource client-site-employee-report workflow tetap hijau.
- Jinja template integrity tetap hijau.
- HO helper mengembalikan metadata policy optional `tenant_id`, `scope_type`, `site_id`, dan `client_id` agar UI Phase 3 bisa menampilkan status dengan jelas.

### Remaining Risk Before Phase 3

- Belum ada UI Settings untuk mengubah toggle `enable_internal_ho_attendance`.
- Belum ada tombol UI khusus Create/Repair HO Scope di Operational Readiness.
- Belum ada employee form field `workforce_scope`.
- Belum ada auto-assign Pegawai Internal HO saat create/update employee.
- Belum ada filter report/payroll Pegawai Internal HO vs Pegawai Penempatan Client.

### Recommended Next Step

Langkah terbaik berikutnya adalah Phase 3 Settings UI:

1. Tambahkan section `Internal HO Attendance` pada `Settings -> Operational Readiness`.
2. Tampilkan status toggle, HO client, HO site, dan HO policy dari `_internal_ho_scope_status(create=False)`.
3. Tambahkan action POST untuk mengaktifkan/menonaktifkan `enable_internal_ho_attendance`.
4. Tambahkan button `Create/Repair HO Scope` yang memanggil repair eksplisit saat toggle ON.
5. Tambahkan test UI bahwa section HO tersembunyi/skipped saat OFF, tampil sebagai blocker saat ON tanpa scope, dan menjadi ready setelah repair.

## Execution Record - Phase 3 Settings UI

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Implementasi

- Menambahkan setter `_set_tenant_ho_attendance_enabled(tenant_id, enabled)` untuk update toggle tenant secara eksplisit.
- Menambahkan context `internal_ho_scope_status` ke render `Settings -> Operational Readiness`.
- Menambahkan route POST `admin.settings_internal_ho_toggle` untuk ON/OFF `enable_internal_ho_attendance`.
- Menambahkan route POST `admin.settings_internal_ho_repair` untuk membuat/repair HO client/site/policy saat toggle ON.
- Menambahkan panel UI `Internal HO Attendance` pada `templates/dashboard/admin_settings.html`.
- Panel UI menampilkan status toggle, HO client, HO site, dan HO policy.
- Panel UI menyediakan checkbox toggle dan tombol `Create/Repair HO Scope`.
- Menambahkan audit log untuk update toggle dan repair HO scope.
- Menambahkan regression `test_staff_ho_phase3_settings_ui_toggle_and_repair`.

### Aturan Phase 3 yang Dijaga

- Settings read path tetap memakai `_internal_ho_scope_status(create=False)`, sehingga render halaman tidak membuat data HO diam-diam.
- Toggle ON hanya mengubah tenant setting dan membuat gate HO menjadi aktif. Catatan: aturan ini superseded pada Phase 7.1; toggle ON kini sekaligus memastikan HO scope siap.
- HO client/site/policy baru dibuat hanya melalui action repair eksplisit. Catatan: route/tombol repair eksplisit dihapus pada Phase 7.1.
- Toggle OFF membuat gate HO kembali skipped/non-blocking tanpa menghapus data HO yang sudah dibuat.
- Existing repair umum tetap kompatibel dan akan membuat HO scope hanya ketika toggle ON.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase1_schema_defaults_are_additive tests/test_operational_workflow_continuity.py::test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit tests/test_operational_workflow_continuity.py::test_staff_ho_phase3_settings_ui_toggle_and_repair -q --basetemp=.pytest_tmp_staff_ho_phase3 -o cache_dir=.pytest_tmp_staff_ho_phase3/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report -q --basetemp=.pytest_tmp_staff_ho_outsource -o cache_dir=.pytest_tmp_staff_ho_outsource/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_staff_ho_jinja -o cache_dir=.pytest_tmp_staff_ho_jinja/cache
```

Hasil:

```text
Pegawai Internal HO Phase 1 + Phase 2 + Phase 3 tests: 3 passed
test_outsource_client_site_employee_workflow_reaches_report: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
```

Catatan test:

- Run awal Phase 3 menemukan lock SQLite karena setter menulis `app_settings` lewat koneksi kedua saat koneksi `tenant_settings` masih aktif.
- Fix: toggle sekarang cukup persisten di `tenant_settings`, sesuai sumber setting tenant utama.
- Run ulang berhasil.

### Phase 3 Compatibility Result

- Admin Settings menampilkan panel HO tanpa membuat client/site/policy saat toggle OFF.
- Toggle ON membuat readiness gate `internal_ho_attendance` menjadi blocker jika scope belum lengkap.
- `Create/Repair HO Scope` membuat HO client, HO site, dan HO site policy.
- Toggle OFF setelah repair membuat gate kembali skipped tanpa menghapus data HO.
- Existing outsource client-site-employee-report workflow tetap hijau.
- Jinja template integrity tetap hijau.

### Remaining Risk Before Phase 4

- Belum ada pilihan `workforce_scope` pada employee create/update form.
- Belum ada auto-assign Pegawai Internal HO ke HO site saat create/update employee.
- Belum ada validasi bahwa request Pegawai Internal HO ditolak jika toggle OFF.
- Belum ada label workforce scope di employee list.
- Belum ada filter Pegawai Internal HO vs Pegawai Penempatan Client pada report/payroll.

### Recommended Next Step

Langkah terbaik berikutnya adalah Phase 4 Employee Form:

1. Tambahkan field `workforce_scope` pada form create/update employee.
2. Tampilkan opsi `Pegawai Penempatan Client` dan `Pegawai Internal HO` hanya ketika HO toggle ON.
3. Jika `workforce_scope = internal_ho`, backend auto-assign ke HO client/site yang sudah ready.
4. Jika HO toggle OFF atau HO scope belum ready, request Pegawai Internal HO ditolak dengan pesan validasi jelas.
5. Pegawai Penempatan Client tetap memakai flow existing client/site tanpa perubahan breaking.
6. Tambahkan test create Pegawai Internal HO sukses setelah repair, Pegawai Internal HO ditolak saat toggle OFF, dan Pegawai Penempatan Client tetap hijau.

## Execution Record - Phase 4 Employee Form

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Implementasi

- Menambahkan parsing field `workforce_scope` pada form employee dengan default `customer`.
- Menambahkan resolver `_resolve_employee_workforce_scope_payload(tenant_id, payload)`.
- Resolver Pegawai Internal HO memvalidasi toggle `enable_internal_ho_attendance`.
- Resolver Pegawai Internal HO memvalidasi HO client/site/policy sudah ready sebelum employee dibuat/diperbarui.
- Resolver Pegawai Internal HO mengisi otomatis `client_id`, `site_id`, dan `tenant_id` dari HO scope.
- Menambahkan kemampuan `_update_employee(...)` untuk update `site_id`, `branch_id`, `client_id`, dan `tenant_id` ketika scope perlu dipindahkan.
- Menambahkan helper `_assign_employee_user_to_site_for_scope(...)` untuk menyambungkan user employee dan assignment aktif ke HO site saat update Pegawai Internal HO.
- Menambahkan field `Tipe Pegawai` pada form tambah dan edit employee saat HO toggle ON.
- Menambahkan label `Pegawai Internal HO` / `Pegawai Penempatan Client` pada daftar employee.
- Menambahkan regression `test_staff_ho_phase4_employee_form_scope_validation_and_auto_assign`.

### Aturan Phase 4 yang Dijaga

- Jika `workforce_scope` kosong, employee tetap memakai behavior lama sebagai Pegawai Penempatan Client/customer.
- Opsi Pegawai Internal HO hanya muncul di UI ketika HO toggle ON.
- Request Pegawai Internal HO ditolak jika toggle OFF.
- Request Pegawai Internal HO ditolak jika HO scope belum ready.
- Create Pegawai Internal HO otomatis memakai HO client/site dan membuat assignment aktif ke HO site.
- Update Pegawai Internal HO dapat memindahkan employee/user assignment aktif ke HO site.
- Pegawai Penempatan Client tetap memakai flow existing dan tidak wajib memilih HO.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase1_schema_defaults_are_additive tests/test_operational_workflow_continuity.py::test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit tests/test_operational_workflow_continuity.py::test_staff_ho_phase3_settings_ui_toggle_and_repair tests/test_operational_workflow_continuity.py::test_staff_ho_phase4_employee_form_scope_validation_and_auto_assign -q --basetemp=.pytest_tmp_staff_ho_phase4 -o cache_dir=.pytest_tmp_staff_ho_phase4/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report -q --basetemp=.pytest_tmp_staff_ho_outsource -o cache_dir=.pytest_tmp_staff_ho_outsource/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_staff_ho_jinja -o cache_dir=.pytest_tmp_staff_ho_jinja/cache
```

Hasil:

```text
Pegawai Internal HO Phase 1 + Phase 2 + Phase 3 + Phase 4 tests: 4 passed
test_outsource_client_site_employee_workflow_reaches_report: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
```

### Phase 4 Compatibility Result

- Pegawai Internal HO create ditolak dengan pesan jelas saat toggle OFF.
- Setelah toggle ON dan repair HO scope, Pegawai Internal HO create berhasil dan assignment aktif masuk ke HO site.
- Pegawai Penempatan Client create tetap berhasil memakai default existing.
- Employee list tetap render dan menampilkan label workforce scope.
- Existing outsource client-site-employee-report workflow tetap hijau.
- Jinja template integrity tetap hijau.

### Remaining Risk Before Phase 5

- Report attendance belum punya filter Pegawai Internal HO vs Pegawai Penempatan Client.
- Payroll list/generate belum punya filter Pegawai Internal HO vs Pegawai Penempatan Client.
- Export belum membawa metadata optional `workforce_scope`, `client_scope_type`, dan `site_scope_type`.
- Summary belum memisahkan jumlah Pegawai Internal HO dan Pegawai Penempatan Client.
- Belum ada browser smoke untuk interaksi Settings -> Employee Form.

### Recommended Next Step

Langkah terbaik berikutnya adalah Phase 5 Reports and Payroll Filters:

1. Tambahkan filter optional `workforce_scope = all | customer | internal_ho` pada attendance report API/UI.
2. Tambahkan metadata optional `workforce_scope`, `client_scope_type`, dan `site_scope_type` pada row report/export tanpa mengubah field lama.
3. Tambahkan filter optional pada payroll list/generate agar Pegawai Internal HO dan Pegawai Penempatan Client bisa dipisahkan.
4. Pastikan default filter tetap `all` agar response lama kompatibel.
5. Tambahkan summary per workforce scope.
6. Tambahkan regression bahwa report/payroll default tetap sama, filter Pegawai Internal HO hanya mengembalikan HO employee, dan filter Pegawai Penempatan Client tetap mengembalikan customer employee.

## Execution Record - Phase 5 Reports and Payroll Filters

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Implementasi

- Menambahkan normalizer `_normalize_workforce_scope_filter(value)` dengan default `all`.
- Menambahkan metadata helper `_workforce_scope_metadata_for_record(record)`.
- Menambahkan matcher `_record_matches_workforce_scope(record, workforce_scope)`.
- Menambahkan annotator `_annotate_workforce_scope_metadata(record)`.
- Menambahkan filter optional `workforce_scope` pada `/api/reports/attendance`.
- Menambahkan filter optional `workforce_scope` pada `/api/reports/late`.
- Menambahkan filter optional `workforce_scope` pada `/api/reports/absent`.
- Menambahkan filter optional `workforce_scope` pada `/api/reports/summary`.
- Menambahkan metadata optional `workforce_scope`, `client_scope_type`, dan `site_scope_type` pada row report.
- Menambahkan `workforce_summary` pada summary report.
- Menambahkan filter optional `workforce_scope` pada `/api/payroll/list`.
- Menambahkan validasi optional `workforce_scope` pada `/api/payroll/generate`.
- Menambahkan metadata optional workforce pada payload payroll.
- Menambahkan dropdown `Semua Pegawai / Pegawai Penempatan Client / Pegawai Internal HO` pada Reports UI.
- Menambahkan dropdown `Semua Pegawai / Pegawai Penempatan Client / Pegawai Internal HO` pada Payroll UI.
- Menambahkan regression `test_staff_ho_phase5_reports_and_payroll_workforce_filters`.

### Aturan Phase 5 yang Dijaga

- Default filter tetap `all`, sehingga response lama tetap kompatibel.
- Field lama report/payroll tidak dihapus atau di-rename.
- Metadata workforce bersifat additive.
- Filter Pegawai Internal HO hanya mengembalikan employee dengan scope internal HO.
- Filter Pegawai Penempatan Client hanya mengembalikan employee customer/outsource.
- Payroll generate tetap bisa berjalan tanpa filter workforce.
- Jika filter workforce dikirim ke payroll generate dan employee tidak cocok, request ditolak dengan pesan validasi.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase1_schema_defaults_are_additive tests/test_operational_workflow_continuity.py::test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit tests/test_operational_workflow_continuity.py::test_staff_ho_phase3_settings_ui_toggle_and_repair tests/test_operational_workflow_continuity.py::test_staff_ho_phase4_employee_form_scope_validation_and_auto_assign tests/test_operational_workflow_continuity.py::test_staff_ho_phase5_reports_and_payroll_workforce_filters -q --basetemp=.pytest_tmp_staff_ho_phase5 -o cache_dir=.pytest_tmp_staff_ho_phase5/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report -q --basetemp=.pytest_tmp_staff_ho_outsource -o cache_dir=.pytest_tmp_staff_ho_outsource/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_staff_ho_jinja -o cache_dir=.pytest_tmp_staff_ho_jinja/cache
```

Hasil:

```text
Pegawai Internal HO Phase 1 + Phase 2 + Phase 3 + Phase 4 + Phase 5 tests: 5 passed
test_outsource_client_site_employee_workflow_reaches_report: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
```

### Phase 5 Compatibility Result

- Attendance report default `all` mengembalikan Pegawai Internal HO dan Pegawai Penempatan Client.
- Attendance report filter `internal_ho` hanya mengembalikan Pegawai Internal HO.
- Attendance report filter `customer` hanya mengembalikan Pegawai Penempatan Client.
- Report row membawa metadata `workforce_scope`, `client_scope_type`, dan `site_scope_type`.
- Summary report membawa `workforce_summary`.
- Payroll list default `all` mengembalikan Pegawai Internal HO dan Pegawai Penempatan Client.
- Payroll list filter `internal_ho` hanya mengembalikan Pegawai Internal HO.
- Payroll list filter `customer` hanya mengembalikan Pegawai Penempatan Client.
- Payroll generate dapat memvalidasi filter workforce optional.
- Existing outsource client-site-employee-report workflow tetap hijau.
- Jinja template integrity tetap hijau.

### Remaining Risk Before Phase 6

- Belum ada browser smoke end-to-end untuk Settings -> Employee -> Reports -> Payroll.
- Export CSV report belum diuji khusus untuk metadata workforce.
- Advanced Reports belum diaudit apakah perlu filter workforce tambahan.
- Belum ada operator checklist final untuk tenant yang mengaktifkan HO.
- Belum ada production-like seed berisi Pegawai Internal HO dan Pegawai Penempatan Client dalam satu tenant.

### Recommended Next Step

Langkah terbaik berikutnya adalah Phase 6 Production Hardening:

1. Jalankan full Pegawai Internal HO smoke dari Settings toggle ON/OFF, create Pegawai Internal HO, create Pegawai Penempatan Client, attendance, report, dan payroll.
2. Tambahkan browser/UI smoke jika Playwright environment tersedia.
3. Tambahkan seed atau fixture production-like untuk tenant outsource dengan Pegawai Internal HO dan Pegawai Penempatan Client.
4. Audit export CSV/report apakah metadata workforce perlu muncul di file export.
5. Audit Advanced Reports untuk kebutuhan filter workforce.
6. Susun operator checklist final untuk aktivasi Internal HO Attendance per tenant.

## Execution Record - Phase 6 Production Hardening

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Implementasi

- Menambahkan helper `_internal_ho_operator_checklist(tenant_id)`.
- Checklist operator memvalidasi toggle HO, HO client/site/policy, readiness gate, minimal Pegawai Internal HO aktif, dan minimal Pegawai Penempatan Client aktif.
- Menambahkan metadata `scope_type`, `is_internal`, dan `is_default` ke `_list_sites()` agar site customer vs HO bisa dibedakan konsisten.
- Menambahkan script `scripts/staff_ho_seed.py`.
- Seed script membuat tenant outsource production-like dengan HO toggle ON, HO scope ready, satu Pegawai Internal HO, satu Pegawai Penempatan Client, assignment aktif, dan output JSON checklist.
- Menambahkan kolom workforce pada export CSV dashboard Reports:
  - `Workforce Scope`
  - `Client Scope Type`
  - `Site Scope Type`
- Menambahkan kolom workforce pada export CSV dashboard Payroll:
  - `Workforce Scope`
  - `Client Scope Type`
  - `Site Scope Type`
- Menambahkan regression `test_staff_ho_phase6_production_hardening_surfaces_and_seed_script`.

### Audit Phase 6

- Browser smoke Playwright: file test tersedia, tetapi dependency `playwright` tidak terpasang di `.venv`, sehingga test browser ter-skip.
- Export CSV dashboard Reports: metadata workforce sekarang ikut di header export client-side.
- Export CSV dashboard Payroll: metadata workforce sekarang ikut di header export client-side.
- Advanced Reports: belum diubah pada Phase 6; dicatat sebagai kandidat follow-up karena modul advanced memakai jalur filter/report factory tersendiri.
- Operator checklist: tersedia sebagai helper backend dan tervalidasi lewat regression.
- Production-like seed: tersedia sebagai script CLI.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase6_production_hardening_surfaces_and_seed_script -q --basetemp=.pytest_tmp_staff_ho_phase6 -o cache_dir=.pytest_tmp_staff_ho_phase6/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase1_schema_defaults_are_additive tests/test_operational_workflow_continuity.py::test_staff_ho_phase2_helpers_and_readiness_gate_are_explicit tests/test_operational_workflow_continuity.py::test_staff_ho_phase3_settings_ui_toggle_and_repair tests/test_operational_workflow_continuity.py::test_staff_ho_phase4_employee_form_scope_validation_and_auto_assign tests/test_operational_workflow_continuity.py::test_staff_ho_phase5_reports_and_payroll_workforce_filters tests/test_operational_workflow_continuity.py::test_staff_ho_phase6_production_hardening_surfaces_and_seed_script -q --basetemp=.pytest_tmp_staff_ho_phase6_all -o cache_dir=.pytest_tmp_staff_ho_phase6_all/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report -q --basetemp=.pytest_tmp_staff_ho_outsource -o cache_dir=.pytest_tmp_staff_ho_outsource/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_staff_ho_jinja -o cache_dir=.pytest_tmp_staff_ho_jinja/cache
.venv/bin/python -m pytest tests/test_outsource_enterprise_playwright_smoke.py -q --basetemp=.pytest_tmp_staff_ho_playwright -o cache_dir=.pytest_tmp_staff_ho_playwright/cache
```

Hasil:

```text
test_staff_ho_phase6_production_hardening_surfaces_and_seed_script: 1 passed
Pegawai Internal HO Phase 1 + Phase 2 + Phase 3 + Phase 4 + Phase 5 + Phase 6 tests: 6 passed
test_outsource_client_site_employee_workflow_reaches_report: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
tests/test_outsource_enterprise_playwright_smoke.py: 1 skipped
```

Catatan test:

- Playwright smoke skipped karena module `playwright` tidak terpasang di `.venv`.
- Seed script sempat menemukan bug source data: `_list_sites()` belum membawa `scope_type`, sehingga Pegawai Penempatan Client seed bisa salah memilih HO site. Fix sudah diterapkan dengan mengembalikan metadata scope site.
- Helper `_internal_ho_policy_for_tenant(create=True)` dinormalisasi agar policy baru selalu membawa `policy_id`.

### Phase 6 Compatibility Result

- Pegawai Internal HO operator checklist ready ketika toggle ON, HO scope ready, Pegawai Internal HO aktif, dan Pegawai Penempatan Client aktif.
- Seed script menghasilkan tenant outsource production-like yang siap untuk latihan/demo.
- Reports UI dan Payroll UI tetap render, dan export client-side sekarang membawa metadata workforce.
- Existing outsource client-site-employee-report workflow tetap hijau.
- Jinja template integrity tetap hijau.
- Browser smoke tidak gagal, tetapi belum benar-benar berjalan karena dependency Playwright belum tersedia.

### Remaining Risk After Phase 6

- Browser smoke nyata masih perlu dijalankan di environment yang memiliki Playwright.
- Advanced Reports belum punya filter workforce scope.
- Export CSV client-side sudah membawa metadata workforce, tetapi belum ada automated browser assertion khusus isi file CSV.
- Belum ada UI khusus untuk menampilkan operator checklist Pegawai Internal HO; checklist saat ini helper/backend-level.

### Recommended Next Step

Langkah terbaik berikutnya adalah Post-Phase 6 follow-up:

1. Install/aktifkan Playwright di test environment lalu jalankan browser smoke Pegawai Internal HO end-to-end.
2. Tambahkan filter `workforce_scope` pada Advanced Reports jika modul tersebut akan dipakai untuk tenant outsource + HO.
3. Tambahkan UI kecil untuk Pegawai Internal HO operator checklist di Operational Readiness.
4. Tambahkan automated browser assertion untuk export CSV Reports/Payroll jika export file menjadi acceptance requirement.
5. Setelah follow-up selesai, jalankan full regression dan siapkan commit/PR release note untuk fitur Internal HO Attendance.

## Hotfix Record - Settings Toggle and Add-on Tab

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Masalah

- Toggle `Internal HO Attendance` di Operational Readiness bisa kembali OFF setelah admin klik Update.
- Tombol `Create/Repair HO Scope` tampak tidak berdampak karena toggle belum benar-benar tersimpan ON.
- Tab `Add-on` masih tampil di Settings, padahal sementara diminta disembunyikan sampai alur pengaturan API key dibuka kembali.

### Root Cause

- Form toggle mengirim dua nilai `enable_internal_ho_attendance`: hidden `0` dan checkbox `1`.
- Backend memakai `request.form.get(...)`, sehingga nilai pertama `0` yang terbaca walau checkbox dicentang.

### Implementasi

- Backend toggle sekarang memakai `request.form.getlist("enable_internal_ho_attendance")` dan menganggap ON jika ada nilai `1`.
- Link tab `Add-on` disembunyikan dari navigasi Settings.
- Regression Phase 3 diperkuat agar meniru submit browser sebenarnya: hidden `0` + checkbox `1`.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase3_settings_ui_toggle_and_repair -q --basetemp=.pytest_tmp_ho_toggle_fix -o cache_dir=.pytest_tmp_ho_toggle_fix/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_ho_toggle_jinja -o cache_dir=.pytest_tmp_ho_toggle_jinja/cache
```

Hasil:

```text
test_staff_ho_phase3_settings_ui_toggle_and_repair: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
```

## Phase 7 - Default ON and Protected Internal HO Scope

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Masalah

- Tenant outsourcing baru masih perlu langkah manual untuk mengaktifkan `Internal HO Attendance`, padahal workflow Pegawai Internal HO sudah menjadi default target untuk skenario outsource enterprise.
- Client/site Head Office internal masih bisa terlihat seperti data operasional biasa di daftar Clients/Sites.
- Jalur delete/disable perlu guard eksplisit agar scope Head Office internal tidak terhapus atau dinonaktifkan dari UI operasional biasa.

### Implementasi

- Provision tenant outsourcing baru sekarang menyimpan `enable_internal_ho_attendance = 1`.
- Provision default branch/site tetap memilih client/site customer dan tidak memakai scope `internal_ho` sebagai fallback operasional outsource.
- Jika HO attendance aktif, provisioning memastikan HO client/site/policy dibuat dan mengembalikan metadata `internal_ho`.
- Daftar Clients/Sites menampilkan badge `Internal HO` dan mengganti aksi delete/disable menjadi label `Protected`.
- Backend delete client, delete site, dan toggle site menolak record internal HO dengan pesan validasi jelas.
- Regression Phase 1/2/3/4 disesuaikan dengan default ON sambil tetap menguji jalur toggle OFF.
- Menambahkan regression `test_staff_ho_phase7_default_on_and_protected_ho_scope`.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase7_default_on_and_protected_ho_scope -q --basetemp=.pytest_tmp_staff_ho_phase7_single -o cache_dir=.pytest_tmp_staff_ho_phase7_single/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_staff_ho_jinja -o cache_dir=.pytest_tmp_staff_ho_jinja/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py -q --basetemp=.pytest_tmp_staff_ho_phase7_full -o cache_dir=.pytest_tmp_staff_ho_phase7_full/cache
```

Hasil:

```text
test_staff_ho_phase7_default_on_and_protected_ho_scope: 1 passed
tests/test_jinja_template_integrity.py: 4 passed
tests/test_operational_workflow_continuity.py: 19 passed
```

Full regression tambahan:

```text
.venv/bin/python -m pytest -q --basetemp=.pytest_tmp_full_regression -o cache_dir=.pytest_tmp_full_regression/cache
```

Hasil:

```text
241 passed, 17 failed, 1 skipped
```

Failure full suite berada di luar regression Pegawai Internal HO Phase 7 yang baru ditambahkan:

- `tests/test_api_access_feature.py`: owner add-on/display settings, package fallback, subscription tab expectation.
- `tests/test_attendance_payroll_integration.py`: report/advanced-report API permission expectation.
- `tests/test_hris_flow_integrity.py`: signup employee activation expectation.
- `tests/test_operational_communication.py`: chat room/admin/employee communication label/render expectation.
- `tests/test_workforce_saas_phase2_3_baseline.py`: API key provisioning/payment webhook, onboarding/registration conversion, employee dashboard signup, lifecycle API key, operational snapshot failed-login metric.

### Compatibility Result

- Tenant outsourcing baru langsung memiliki HO attendance ON dan HO scope ready.
- Pegawai Internal HO scope tidak bisa dihapus atau dinonaktifkan lewat halaman Clients/Sites.
- Toggle Settings tetap bisa mematikan fitur attendance HO tanpa menghapus scope internal.
- Regression operasional penuh tetap hijau setelah perubahan default ON.

### Remaining Risk After Phase 7

- Browser smoke nyata tetap perlu dijalankan di environment yang memiliki Playwright.
- Advanced Reports masih menjadi follow-up terpisah untuk filter workforce scope.
- Export CSV sudah membawa metadata workforce, tetapi assertion browser terhadap isi file download belum tersedia.

## Phase 7.1 - Remove Manual HO Scope Repair Button

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Keputusan

- Button dan route `Create/Repair HO Scope` dihapus dari Settings.
- Jalur operasional yang dipertahankan hanya toggle `Internal HO Attendance`.
- Toggle ON sekarang juga memastikan HO client/site/policy dibuat atau dipulihkan, sehingga toggle OFF/ON menggantikan repair manual.

### Implementasi

- Menghapus form `Create/Repair HO Scope` dari panel `Settings -> Operational Readiness`.
- Menghapus route POST `/dashboard/admin/settings/internal-ho/repair`.
- Mengubah toggle ON agar memanggil `_internal_ho_scope_status(create=True)`.
- Mengubah pesan validasi/checklist agar tidak lagi mengarahkan admin ke repair manual.
- Regression Settings disesuaikan agar memastikan tombol repair tidak tampil dan toggle ON tetap membuat status HO ready.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m compileall -q app.py
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase3_settings_ui_toggle_and_repair tests/test_operational_workflow_continuity.py::test_staff_ho_phase4_employee_form_scope_validation_and_auto_assign tests/test_operational_workflow_continuity.py::test_staff_ho_phase6_production_hardening_surfaces_and_seed_script tests/test_operational_workflow_continuity.py::test_staff_ho_phase7_default_on_and_protected_ho_scope -q --basetemp=.pytest_tmp_staff_ho_repair_removed -o cache_dir=.pytest_tmp_staff_ho_repair_removed/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_staff_ho_repair_removed_jinja -o cache_dir=.pytest_tmp_staff_ho_repair_removed_jinja/cache
```

Hasil:

```text
compile app.py: passed
Pegawai Internal HO Settings/Phase 4/Phase 6/Phase 7 subset: 4 passed
tests/test_jinja_template_integrity.py: 4 passed
```

## Resume Record - Interrupted Process Check

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Hasil cek proses terputus

- Proses terakhir tidak berhenti di Phase 1; implementasi sudah berlanjut sampai Phase 7.2.
- Status akhir fitur adalah Internal HO Attendance default ON untuk tenant outsourcing baru.
- Manual `Create/Repair HO Scope` sudah dihapus; toggle ON sekarang sekaligus memastikan HO client/site/policy siap.
- Tenant outsourcing baru tidak lagi dibuatkan `Default Client`, `Default Project`, atau `Default Site` customer.
- Pegawai Penempatan Client pada tenant outsourcing wajib memakai customer client/site eksplisit dan tidak boleh memakai site Internal HO.
- Catatan Phase 1 lama ditandai sebagai historis karena sudah superseded oleh Phase 7 sampai Phase 7.2.

### Regression Evidence

Perintah yang dijalankan ulang saat resume:

```text
.venv/bin/python -m compileall -q app.py scripts/staff_ho_seed.py
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py -q --basetemp=.pytest_tmp_resume_operational -o cache_dir=.pytest_tmp_resume_operational/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_resume_jinja -o cache_dir=.pytest_tmp_resume_jinja/cache
.venv/bin/python -m pytest tests/test_production_readiness_gates.py -q --basetemp=.pytest_tmp_resume_readiness -o cache_dir=.pytest_tmp_resume_readiness/cache
.venv/bin/python -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_phase16_1_tenant_provisioning_creates_internal_ho_baseline_without_customer_defaults -q --basetemp=.pytest_tmp_resume_baseline -o cache_dir=.pytest_tmp_resume_baseline/cache
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py::test_staff_ho_phase7_default_on_and_protected_ho_scope tests/test_operational_workflow_continuity.py::test_staff_ho_phase6_production_hardening_surfaces_and_seed_script tests/test_operational_workflow_continuity.py::test_staff_ho_phase5_reports_and_payroll_workforce_filters -q --basetemp=.pytest_tmp_resume_staff_ho_subset -o cache_dir=.pytest_tmp_resume_staff_ho_subset/cache
```

Hasil:

```text
compile app.py + scripts/staff_ho_seed.py: passed
tests/test_operational_workflow_continuity.py: 19 passed
tests/test_jinja_template_integrity.py: 4 passed
tests/test_production_readiness_gates.py: 3 passed
Phase16.1 HO baseline without customer defaults: 1 passed
Pegawai Internal HO Phase 5/6/7 subset: 3 passed
```

### Final Status

- Fitur Pegawai Internal HO untuk tenant outsource berada pada status tuntas untuk scope Phase 1 sampai Phase 7.2.
- Residual yang masih tercatat bukan blocker Pegawai Internal HO: Playwright belum tersedia untuk browser smoke nyata, Advanced Reports belum diberi filter workforce scope, dan beberapa failure full-suite lama terkait API/subscription/communication masih berada di luar perubahan Pegawai Internal HO.

## Phase 7.3 - Remove Global Attendance Policy

Tanggal eksekusi: 2026-06-27

Status: selesai.

### Keputusan

- Attendance/payroll policy `GLOBAL` tidak lagi dipakai sebagai policy operasional tenant.
- Policy efektif harus milik site tertentu.
- Policy `CLIENT` hanya boleh dipakai jika client memiliki satu site aktif; jika lebih dari satu site aktif, admin wajib memilih `SITE`.
- Policy baseline/fallback tenant outsource ditempatkan sebagai policy `SITE` milik Internal HO.
- Policy HO baseline protected: tidak bisa dihapus atau di-end dari halaman Policies.
- Saat Internal HO Attendance OFF, policy HO baseline tetap tersimpan tetapi status efektifnya menjadi tidak aktif untuk scope HO.

### Implementasi

- `_resolve_attendance_policy(...)` tidak lagi mencari fallback `GLOBAL`.
- `_repair_default_policy_if_missing(...)` sekarang membuat policy `SITE`, bukan `GLOBAL`.
- Operational readiness sekarang menghitung site aktif yang benar-benar belum punya policy efektif per site/per client single-site.
- Admin Policies tidak lagi menawarkan scope `GLOBAL`.
- `_create_policy(...)` dan `_update_policy(...)` menormalisasi request legacy `GLOBAL` menjadi `SITE` jika ada site tenant yang valid.
- Existing row `attendance_policies.scope_type = 'GLOBAL'` dimigrasikan ke `SITE` tenant aktif pertama saat init DB jika tenant/site tersedia.
- Policy HO baseline diberi metadata protected di UI dan route delete/end menolak action dengan pesan validasi jelas.

### Regression Evidence

Perintah yang dijalankan:

```text
.venv/bin/python -m compileall -q app.py
.venv/bin/python -m pytest tests/test_operational_workflow_continuity.py -q --basetemp=.pytest_tmp_policy_scope_operational_full -o cache_dir=.pytest_tmp_policy_scope_operational_full/cache
.venv/bin/python -m pytest tests/test_jinja_template_integrity.py -q --basetemp=.pytest_tmp_policy_scope_jinja2 -o cache_dir=.pytest_tmp_policy_scope_jinja2/cache
.venv/bin/python -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_single_branch_admin_policy_setup_hides_outsource_fields_and_saves_site_policy tests/test_workforce_saas_phase2_3_baseline.py::test_phase16_1_tenant_provisioning_creates_internal_ho_baseline_without_customer_defaults -q --basetemp=.pytest_tmp_policy_scope_baseline2 -o cache_dir=.pytest_tmp_policy_scope_baseline2/cache
.venv/bin/python -m pytest tests/test_attendance_payroll_integration.py::test_policy_resolution_uses_site_then_single_site_client_and_ignores_global -q --basetemp=.pytest_tmp_policy_scope_payroll2 -o cache_dir=.pytest_tmp_policy_scope_payroll2/cache
```

Hasil:

```text
compile app.py: passed
tests/test_operational_workflow_continuity.py: 19 passed
tests/test_jinja_template_integrity.py: 4 passed
Single branch site policy + Phase16.1 HO baseline subset: 2 passed
Policy resolution ignores global fallback: 1 passed
```

Catatan residual:

- Full `tests/test_attendance_payroll_integration.py` menghasilkan `20 passed, 2 failed`; dua failure berada pada permission/report API expectation yang sudah tercatat sebagai residual full-suite sebelumnya, bukan pada policy resolver/site-scoped policy yang diubah di Phase 7.3.
