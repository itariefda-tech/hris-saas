# 77 - Staff HO Attendance Roadmap for Outsource Tenant

Tanggal: 2026-06-27

## Background

Pada tenant bertipe outsource, kebutuhan operasional tidak hanya mencatat attendance pegawai outsource yang ditempatkan di client eksternal. Tenant juga bisa memiliki staff internal perusahaan sendiri, seperti Head Office, admin, recruitment, payroll, finance, HR, operational coordinator, dan management.

Kebutuhan ini sebelumnya belum eksplisit di domain model. Alur outsource yang sudah berjalan saat ini berfokus pada:

```text
tenant -> client customer -> site customer -> employee assignment -> attendance
```

Namun staff HO membutuhkan scope internal:

```text
tenant -> internal Head Office scope -> HO site -> employee assignment -> attendance
```

Roadmap ini merancang fitur Staff HO tanpa merusak endpoint, backend, Jinja template, test, dan domain outsource yang sudah berjalan normal.

## Product Decision

Staff HO sebaiknya menjadi capability opsional per tenant outsource.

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
- Admin dapat menambah pegawai sebagai Staff HO.
- Attendance Staff HO berjalan memakai policy internal.
- Report dapat memisahkan Staff HO dan Staff Outsource.

Jika OFF:

- UI Staff HO disembunyikan.
- Workflow outsource existing tetap berjalan seperti sekarang.
- Tidak ada perubahan wajib pada input pegawai outsource.

## Core Principle

Fitur ini harus additive, bukan breaking change.

Prinsip implementasi:

- Jangan mengubah endpoint existing secara destruktif.
- Jangan mengubah makna `client_id` dan `site_id` yang sudah dipakai assignment, attendance, payroll, dan report.
- Jangan mengganti default client/site existing menjadi HO secara paksa untuk semua tenant.
- Jangan membuat Jinja lama bergantung pada field baru tanpa fallback.
- Jangan memaksa tenant outsource yang tidak butuh Staff HO untuk melihat menu baru.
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

Default client/site saat ini berfungsi sebagai baseline teknis agar tenant outsource tidak blank saat onboarding atau repair.

Untuk Staff HO, ada dua opsi:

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

- Jika default sudah dipakai sebagai fallback assignment outsource, data Staff HO dan outsource sementara bisa tercampur.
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

Jinja harus hanya menampilkan Staff HO jika toggle ON.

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
Workforce Type:
- Staff Outsource
- Staff HO
```

Jika Staff Outsource:

- Tampilkan client customer.
- Tampilkan site customer.

Jika Staff HO:

- Sembunyikan pilihan client customer.
- Tampilkan HO site atau auto assign ke HO site.
- Label jelas: Staff internal perusahaan.

### Attendance

Tambahkan filter opsional:

```text
Workforce:
- All
- Staff HO
- Staff Outsource
```

Default tetap All agar report lama tidak berubah.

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
- Minimal satu assignment Staff HO dapat dibuat tanpa error.

Jika toggle OFF:

- Gate tidak blocking.
- Tampilkan sebagai skipped/disabled, bukan failed.

## Attendance Policy Strategy

Staff HO sebaiknya punya policy sendiri.

Policy fallback order:

```text
assignment policy -> site policy -> HO policy -> tenant/global policy
```

Untuk outsource customer tetap:

```text
assignment policy -> site policy -> client policy -> tenant/global policy
```

Catatan:

- HO policy jangan otomatis menimpa policy customer.
- Owner/platform global policy tetap menjadi fallback terakhir.
- UI harus menjelaskan sumber policy agar admin tidak bingung.

## Payroll and Report Impact

Payroll untuk Staff HO dan pegawai outsource bisa berbeda konteks bisnis.

Roadmap bertahap:

Phase 1:

- Attendance Staff HO masuk report umum.
- Payroll tetap memakai flow existing jika assignment/salary tersedia.
- Tambahkan filter workforce scope.

Phase 2:

- Pisahkan export Staff HO vs Staff Outsource.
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
- Sembunyikan UI Staff HO.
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
- Tambah Staff HO.
- Login employee Staff HO.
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

- Tambah pilihan Workforce Type.
- Staff HO auto assign ke HO scope.
- Staff Outsource tetap memakai flow existing.

### Phase 5 - Reports and Payroll Filters

- Tambah filter workforce scope.
- Tambah metadata optional pada export/report.
- Pastikan response lama tetap kompatibel.

### Phase 6 - Production Hardening

- Jalankan full regression.
- Jalankan browser smoke outsource enterprise.
- Jalankan production-like seed dengan Staff HO dan Staff Outsource.
- Freeze operator checklist untuk tenant yang mengaktifkan HO.

## Risks

Risiko utama:

- Staff HO tercampur dengan client customer jika memakai default client tanpa flag yang jelas.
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

> Sistem outsource mendukung attendance untuk pegawai outsource di client eksternal dan staff internal Head Office perusahaan. Fitur Staff HO dapat diaktifkan atau dimatikan per tenant, sehingga tenant yang tidak membutuhkan HO tidak terganggu.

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

Catatan test:

- Run awal tanpa `--basetemp` gagal karena permission Windows pada temp global `pytest-of-Administrator`, bukan karena assertion aplikasi.
- Run ulang memakai temp lokal workspace berhasil.

### Phase 1 Compatibility Result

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
- Belum ada report/payroll filter Staff HO vs Staff Outsource.

### Recommended Next Step

Langkah terbaik berikutnya adalah Phase 2:

1. Implement `_get_or_create_internal_ho_client(tenant_id, create=False)`.
2. Implement `_get_or_create_internal_ho_site(tenant_id, client_id, create=False)`.
3. Implement `_internal_ho_policy_for_tenant(tenant_id, create=False)`.
4. Implement `_employee_scope_type(employee_or_assignment)`.
5. Tambahkan optional readiness gate `internal_ho_attendance`.
6. Tambahkan test bahwa gate skipped saat toggle OFF dan blocked saat toggle ON tetapi HO scope belum dibuat.
