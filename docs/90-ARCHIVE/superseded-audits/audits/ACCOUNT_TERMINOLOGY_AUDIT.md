---
title: "Account Terminology Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Account Terminology Audit

Status: Tahap 1 — audit saja  
Tanggal audit: 2026-07-19  
Workspace: `hris-saas`  
Target terminologi bisnis: `Account` / `Accounts`  
Status implementasi: belum dilakukan

## 1. Ringkasan eksekutif

Aplikasi saat ini menggunakan `tenant` bukan hanya sebagai label SaaS, tetapi sebagai kontrak teknis utama untuk:

- identitas organisasi pemilik ruang data;
- isolasi baris melalui `tenant_id`;
- scope user, client, site, employee, assignment, attendance, payroll, dan audit;
- session dan authorization;
- subscription, module entitlement, API key, webhook, integration, dan rate limit;
- onboarding, provisioning, trial, readiness, serta console Platform Owner;
- fixture, seed, smoke test, dokumentasi arsitektur, dan kontrak integrasi.

Inventarisasi case-insensitive menemukan sekitar **10.321 kemunculan** kata atau substring `tenant` pada **201 file** yang diperiksa:

| Kelompok | File terdampak |
|---|---:|
| Source Python non-test | 9 |
| Template | 28 |
| Static JavaScript/CSS | 6 |
| Test | 36 |
| Dokumentasi aktif dan historis | 116 |
| Migration SQL | 1 |
| Root/config/roadmap lain | 5 |

Konsentrasi terbesar berada di:

| Lokasi | Perkiraan kemunculan |
|---|---:|
| `app.py` | 4.335 |
| `tests/test_workforce_saas_phase2_3_baseline.py` | 1.436 |
| `tests/test_operational_workflow_continuity.py` | 590 |
| `services/employee/core_service.py` | 268 |
| Dokumentasi workforce SaaS | ratusan, tersebar pada lebih dari 80 dokumen |

Kesimpulan:

1. `Account` tepat sebagai istilah domain dan UI yang lebih netral.
2. `tenant_id` saat ini adalah security boundary, bukan sekadar nama kosmetik.
3. Database, session, reason code, API payload lama, dan query scope **harus dipertahankan sementara**.
4. Perubahan awal yang aman adalah label UI dan sebuah façade domain `account` yang tetap memakai sumber data `tenants`.
5. Tidak boleh dibuat tabel `accounts` baru selama tabel `tenants` masih menjadi source of truth.
6. Rename schema `tenant_id -> account_id` tidak direkomendasikan pada fase terminologi ini.
7. Struktur `organization/company`, `organization/clients`, `organization/locations`, dan `organization/structure` sudah ada dan tidak boleh digabungkan ke Account.

## 2. Metode dan batas audit

Audit dilakukan terhadap working tree saat ini, termasuk perubahan Organization yang belum dikomit. Audit bersifat read-only terhadap runtime dan schema. Satu-satunya artefak baru adalah dokumen ini.

Pola inventaris utama:

```bash
rg -i -l "tenant" \
  -g '!*.db' -g '!*.sqlite*' -g '!.venv/**' \
  -g '!node_modules/**' -g '!__pycache__/**'
```

Pola simbol internal:

```bash
rg -o -i '\b[A-Za-z_]*tenant[A-Za-z_]*\b' \
  app.py services models repositories scripts organization
```

Pola istilah ambigu:

```bash
rg -n -i '\b(account|accounts|user_account|company_account|client_account|customer|customer_account|workspace|license_holder)\b'
```

Database binary, virtual environment, dependency vendor, dan cache build tidak dimasukkan. Dokumentasi historis tetap dihitung karena masih menjadi referensi proyek, tetapi tidak semuanya harus ditulis ulang.

## 3. Definisi domain target

| Istilah | Makna |
|---|---|
| Account | Perusahaan, organisasi, atau pelanggan yang memiliki ruang data, konfigurasi, pengguna, lisensi, dan deployment aplikasi. |
| User | Individu yang memiliki akses login. |
| Company | Profil perusahaan atau legal entity di dalam Account. |
| Client | Perusahaan pengguna jasa outsourcing yang dikelola oleh Account. |
| Organization | Kumpulan modul company, clients, locations, dan structure. |
| Location | Head office, branch, site, regional office, atau operational point. |
| Deployment | Model atau lokasi instalasi aplikasi. |
| Instance | Unit runtime teknis aplikasi. |
| License | Hak penggunaan aplikasi: subscription, perpetual, trial, atau enterprise. |
| Plan | Paket fitur, kapasitas, dan layanan. |
| Tenant | Istilah teknis lama yang dipertahankan sementara untuk database isolation dan compatibility. |

Hierarki target:

```text
Account
├── Company Profile
├── License / Plan
├── Deployment / Instance
├── Users
├── Organization
│   ├── Company
│   ├── Clients
│   ├── Locations
│   └── Structure
└── Clients
```

Catatan: `Clients` tampil pada hierarki bisnis Account dan juga dikelola melalui domain Organization. Ini bukan duplikasi data; keduanya menunjuk sumber `clients` yang sama.

## 4. Inventaris penggunaan

### 4.1 Source Python non-test

Semua source Python yang mengandung `tenant`:

- `app.py`
- `models/employee/core.py`
- `repositories/employee/core_repository.py`
- `services/assignment.py`
- `services/employee/core_service.py`
- `services/employee/permissions.py`
- `services/organization.py`
- `scripts/production_rehearsal.py`
- `scripts/staff_ho_seed.py`

Simbol paling dominan:

| Simbol | Perkiraan jumlah | Klasifikasi |
|---|---:|---|
| `tenant_id` | 2.579 | Database/security/integration — pertahankan |
| `tenant` | 277 | Campuran UI/domain/internal |
| `_resolve_tenant_id_for_user` | 110 | Security scope — pertahankan, façade boleh ditambah |
| `tenants` | 103 | Table/list/payload/UI |
| `employee_tenant_id` | 82 | Employee authorization — pertahankan |
| `tenant_settings` | 47 | Table/domain config — table pertahankan |
| `tenant_name` | 35 | Payload/UI — alias additive dimungkinkan |
| `_get_tenant_by_id` | 37 | Repository helper — façade additive dimungkinkan |
| `_normalize_tenant_org_type` | 29 | Business compatibility — pertahankan sementara |
| `_resolve_tenant_id_for_site` | 27 | Isolation resolver — pertahankan |
| `tenant_registration_requests` | 24 | Table/lifecycle — table pertahankan |
| `tenant_api_keys` | 21 | Table/integration contract — pertahankan |
| `_resolve_tenant_id_for_client` | 20 | Isolation resolver — pertahankan |
| `tenant_modules` | 14 | Entitlement table — pertahankan |
| `tenant_slug` | 13 | Provisioning/API — alias additive saja |
| `_tenant_subscription_summary` | 13 | License/plan domain candidate |
| `tenant_context` | 3+ | Authorization contract — compatibility wajib |

Konstanta penting:

- `TENANT_ORG_SINGLE_BRANCH`
- `TENANT_ORG_MULTI_BRANCH`
- `TENANT_ORG_OUTSOURCING`
- `TENANT_DEFAULT_SLUG`
- `TENANT_DEFAULT_NAME`
- `TENANT_DEFAULT_COMPANY_CODE`
- `TENANT_SETTING_*`
- `TENANT_REGISTRATION_*`
- `TENANT_API_*`
- `DEMO_TENANT_*`
- `INITIAL_TENANT_ADMIN_PASSWORD`

### 4.2 Direktori dan modul

Kondisi saat ini:

- Tidak ada package `tenant/`.
- Tidak ada package `account/` atau blueprint `accounts`.
- Mayoritas lifecycle tenant berada di monolit `app.py`.
- Template tenant berdiri pada file `tenant_*.html` dan `platform_tenant*.html`.
- Package `organization/` sudah aktif dengan submodule:
  - `organization/company`
  - `organization/clients`
  - `organization/locations`
  - `organization/structure`

Rekomendasi:

- Jangan memindahkan Organization ke dalam folder Account secara fisik.
- Fase domain dapat menambahkan façade `account/` yang memanggil helper/data tenant lama.
- Jangan menduplikasi controller, service, model, atau repository.

### 4.3 Route dan endpoint

Route lama yang membawa istilah tenant:

```text
POST /api/tenant/operational/snapshot
GET|POST /tenant/register
POST /api/tenant/register

GET /platform/tenants
GET /platform/tenants/{tenant_id}
POST /platform/tenants/{tenant_id}/wipe
POST /platform/tenants/{tenant_id}/clean-records

GET /platform/tenant-requests
GET /platform/tenant-requests/{request_id}
POST /platform/tenant-requests/{request_id}/approve
POST /platform/tenant-requests/{request_id}/reject
POST /platform/tenant-requests/{request_id}/delete
POST /platform/tenant-requests/{request_id}/convert-to-onboarding

GET /platform/onboarding
POST /platform/onboarding/create
GET /platform/onboarding/{tenant_id}

GET /tenant/console
GET /tenant/onboarding/status
POST /tenant/onboarding/repair
GET /tenant/modules
GET /tenant/security
GET /tenant/api-keys
POST /tenant/api-keys/{api_key_id}/revoke

GET /api/tenant/company-profile
PUT|POST /api/tenant/company-profile
GET /api/tenant/company-profile/status
POST /api/tenant/company-profile/sync-ho-site
POST /api/tenant/company-profile/sync-internal-ho
```

Endpoint function lama meliputi:

- `tenant_register`
- `platform_tenants`
- `platform_tenant_detail`
- `platform_tenant_wipe`
- `platform_tenant_clean_records`
- `platform_tenant_requests`
- `platform_tenant_request_detail`
- `platform_tenant_request_approve`
- `platform_tenant_request_reject`
- `platform_tenant_request_delete`
- `tenant_console`
- `tenant_modules_console`
- `tenant_security_console`
- `tenant_api_keys_console`
- `tenant_onboarding_status`
- `tenant_onboarding_repair`

Target route yang diminta belum tersedia:

```text
/admin/accounts
/admin/accounts/{account_id}
/admin/accounts/{account_id}/profile
/admin/accounts/{account_id}/license
/admin/accounts/{account_id}/deployment
/admin/accounts/{account_id}/users
/admin/accounts/{account_id}/organization
/admin/accounts/{account_id}/clients
```

Risiko desain: pengelolaan lintas Account saat ini berada di namespace `/platform`, sedangkan target memakai `/admin/accounts`. Harus diputuskan apakah `/admin/accounts` hanya untuk Platform Owner atau juga Account Admin. Tanpa keputusan ini, route guard dapat salah memberi akses lintas Account.

### 4.4 Template dan UI

Semua template terdampak:

- `templates/tenant_register.html`
- `templates/index.html`
- `templates/dashboard/admin_payroll.html`
- `templates/dashboard/admin_policies.html`
- `templates/dashboard/admin_reports.html`
- `templates/dashboard/admin_settings.html`
- `templates/dashboard/base.html`
- `templates/dashboard/client.html`
- `templates/dashboard/onboarding_create.html`
- `templates/dashboard/onboarding_status.html`
- `templates/dashboard/onboarding_tenant_detail.html`
- `templates/dashboard/owner_console.html`
- `templates/dashboard/platform_api_keys.html`
- `templates/dashboard/platform_console.html`
- `templates/dashboard/platform_security.html`
- `templates/dashboard/platform_setup.html`
- `templates/dashboard/platform_tenant_detail.html`
- `templates/dashboard/platform_tenant_request_detail.html`
- `templates/dashboard/platform_tenant_requests.html`
- `templates/dashboard/platform_tenants.html`
- `templates/dashboard/tenant_api_keys.html`
- `templates/dashboard/tenant_console.html`
- `templates/dashboard/tenant_modules.html`
- `templates/dashboard/tenant_security.html`
- `templates/organization/clients/index.html`
- `templates/organization/company/index.html`
- `templates/organization/locations/index.html`
- `templates/organization/structure/index.html`

Label bisnis yang aman diprioritaskan setelah persetujuan:

| Lama | Target |
|---|---|
| Tenant | Account |
| Tenants | Accounts |
| Tenant Registration | Account Registration |
| Tenant Request | Account Request |
| Tenant Admin Console | Account Admin Console |
| Tenant Onboarding | Account Onboarding |
| Tenant Modules | Account Modules |
| Tenant Security | Account Security |
| Tenant Scope | Account Scope |
| Tenant Settings | Account Settings |
| Tenant Detail | Account Detail |
| Tenant Subscription | Account License atau Account Plan sesuai konteks |
| Tenant API Keys | Account API Keys |

Variable Jinja seperti `tenant`, `tenants`, `tenant_id`, dan `payload.tenant` tidak boleh diubah bersamaan dengan label tanpa compatibility context.

### 4.5 JavaScript dan CSS

File static terdampak:

- `static/js/app.js`
- `static/js/owner_console.js`
- `static/js/employee_v2_pages.js`
- `static/css/app.css`
- `static/css/dashboard.css`
- `static/css/owner_platform.css`

Kontrak penting:

- Public registration mengirim ke `/api/tenant/register`.
- Form/DOM memakai `form-tenant`, `toast-tenant`, `data-tenant-*`, dan ID `tenant*`.
- Owner Console memakai `tenant_id` pada query string dan request payload.
- Initial JSON memakai `tenants` dan `tenantId`.
- CSS memiliki selector `.tenant-*`.
- Error mapping Employee V2 memakai reason code `tenant_policy_missing`.

Label teks dapat diubah lebih dahulu. Endpoint, JSON key, selector DOM, dan reason code harus memakai alias atau dipertahankan sampai seluruh frontend bermigrasi.

### 4.6 Database dan data isolation

Source of truth saat ini:

```text
table: tenants
primary key: tenants.id
isolation key: tenant_id
```

Tabel bernama tenant:

- `tenants`
- `tenant_registration_requests`
- `tenant_settings`
- `tenant_modules`
- `tenant_api_keys`
- `tenant_api_usage_logs`
- `tenant_webhook_endpoints`
- `tenant_integrations`
- `tenant_role_policies`

Tabel yang secara eksplisit membawa `tenant_id` atau foreign key ke `tenants` mencakup:

- `company_profiles`
- `branches`
- `projects`
- `subscriptions`
- `subscription_addons`
- `invoices`
- `users`
- `user_sessions`
- `user_scopes`
- `clients`
- `sites`
- `employees`
- `employee_employments`
- `employee_employment_periods`
- `employee_movement_requests`
- `assignments`
- `attendance`
- `attendance_policies`
- `audit_logs`
- `shifts`
- `work_mode_policies`
- `employee_rosters`
- tabel Organization untuk department/unit, position, level, dan grade;
- `operational_metric_snapshots`
- `patrol_analytics_snapshots`
- `workforce_intelligence_snapshots`
- `sensitive_documents`
- `security_retention_runs`
- `login_monitoring_snapshots`
- `platform_background_jobs`

Constraint dan index kritis meliputi:

- foreign key `tenant_id -> tenants.id` dengan campuran `CASCADE` dan `SET NULL`;
- unique `(tenant_id, code/key/name/role_key)` pada hierarchy, module, integration, dan role policy;
- unique employee number per tenant;
- index scope client/site/employee/assignment/attendance/audit;
- index subscription, invoice, API usage, webhook, integration, snapshot, retention, dan background job per tenant.

Temuan khusus: dictionary schema additive di `app.py` memuat key `"tenants"` dua kali secara literal. Dalam Python, key pertama akan ditimpa key kedua. Ini merupakan temuan terpisah yang perlu diperiksa saat fase schema hardening, tetapi tidak boleh diperbaiki sebagai bagian audit terminologi tanpa scope tambahan.

Keputusan audit: seluruh nama tabel, kolom, FK, unique constraint, dan index di atas **dipertahankan** pada fase UI/domain.

### 4.7 Session, authentication, authorization, dan permission

`tenant_id` tersimpan dalam:

- dataclass `User`;
- `session["user"]["tenant_id"]`;
- tabel `users`;
- tabel `user_sessions`;
- actor payload Employee;
- audit detail;
- API key identity.

Guard utama:

- `_require_tenant_context`
- `_require_subscription_status`
- `_require_module_access`
- `_require_permission`
- `_require_scope`
- `_require_enterprise_route_guard`
- `_tenant_user_has_permission`
- `_tenant_scope_allows_client`
- `_tenant_scope_allows_site`
- `services.employee.permissions.EmployeePermissionChecker`
- scope checks pada `services.organization.OrganizationService`

Resolver kritis:

- `_resolve_tenant_id_for_user`
- `_resolve_tenant_id_for_client`
- `_resolve_tenant_id_for_site`
- `_employee_tenant_id`
- `_normalize_tenant_id`
- `_resolve_request_tenant_setting_id`

Reason code/contract yang sudah dipakai:

- `tenant_context_required`
- `tenant_inactive`
- `tenant_policy_missing`
- `tenant_scope_denied`
- `subscription_required`
- `module_access_denied`
- audit action seperti `TENANT_WIPED`
- entity type `tenant`
- event `tenant_registration_*`

Temuan risiko tinggi: beberapa guard masih mengenali `legacy_admin_session` saat session admin tidak memiliki `tenant_id`, `client_id`, dan `site_id`. Refactor terminology tidak boleh mengubah perilaku fallback ini secara diam-diam. Perubahan session ke `account_id` tanpa dual-read akan memutus session lama atau mengubah boundary authorization.

### 4.8 API, serializer, dan integration contract

Kontrak eksternal/semieksternal yang ditemukan:

- route `/api/tenant/*`;
- query parameter `tenant_id`;
- request key `tenant_id`;
- object request `tenant`;
- key `tenant_name`, `tenant_slug`;
- response key `tenant_id`, `tenant`, `tenants`;
- Owner Console initial payload `tenants`, `tenantId`;
- payment resolver menerima `tenant_id`, `tenant`, `tenant_slug`, dan `tenant_name`;
- API key record terikat `tenant_id`;
- API usage rate limit dihitung per tenant;
- webhook dan integration registry bernama tenant;
- audit/log JSON menyimpan `tenant_id`;
- operational/report metadata menyimpan `tenant_id`;
- CLI output menampilkan `Tenant`.

Tidak ditemukan cache backend khusus tenant yang dominan. Namun terdapat key konfigurasi aplikasi berbentuk `_tenant_app_setting_key(...)`, invoice key yang menyertakan `tenant_id`, storage metadata dokumen dengan `tenant_id`, dan background job payload dengan `tenant_id`. Semuanya harus diperlakukan sebagai compatibility contract.

### 4.9 Environment dan deployment

Environment variable aktif:

- `DEMO_TENANT_ENABLED`
- `DEMO_TENANT_NAME`
- `DEMO_TENANT_ORGANIZATION_TYPE`
- `DEMO_TENANT_PACKAGE`
- `DEMO_TENANT_TRIAL_DAYS`
- `DEMO_TENANT_ADMIN_NAME`
- `DEMO_TENANT_ADMIN_USERNAME`
- `DEMO_TENANT_ADMIN_PASSWORD`
- `DEMO_TENANT_ADMIN_ROLE`
- compatibility lama `DEMO_TENANT_USERNAME`
- compatibility lama `DEMO_TENANT_PASSWORD`

Nilai tersebut ada di `.env` lokal dan dibaca langsung oleh `app.py`. Jangan menghapusnya. Alias `DEMO_ACCOUNT_*` dapat ditambahkan kemudian dengan precedence yang terdokumentasi.

Deployment sekarang belum memodelkan Account sebagai entitas terpisah dari runtime Instance. Account tidak boleh disamakan dengan container, database file, host, atau deployment instance.

### 4.10 Test dan fixture

Semua test terdampak:

- `tests/test_api_access_feature.py`
- `tests/test_attendance_calculation_stage5.py`
- `tests/test_attendance_context_stage2.py`
- `tests/test_attendance_correction_stage6.py`
- `tests/test_attendance_event_stage4.py`
- `tests/test_attendance_stage9_parity.py`
- `tests/test_attendance_writer_stage7.py`
- `tests/test_employee_core7_phase2.py` sampai `test_employee_core7_phase13.py`
- `tests/test_employee_dashboard_v2.py`
- `tests/test_employee_movement_status_rehire_phase2.py`
- `tests/test_employee_movement_status_rehire_phase3.py`
- `tests/test_employee_movement_status_rehire_phase4.py`
- `tests/test_employee_movement_status_rehire_phase6.py`
- `tests/test_employee_movement_status_rehire_phase7.py`
- `tests/test_employee_movement_status_rehire_phase8.py`
- `tests/test_employee_movement_status_rehire_phase9.py`
- `tests/test_hris_flow_integrity.py`
- `tests/test_operational_workflow_continuity.py`
- `tests/test_organization_structure_management_phase_org2.py`
- `tests/test_organization_structure_management_phase_org6.py`
- `tests/test_outsource_enterprise_playwright_smoke.py`
- `tests/test_production_readiness_gates.py`
- `tests/test_theme_owner_settings.py`
- `tests/test_work_plan_stage3.py`
- `tests/test_workforce_saas_phase2_3_baseline.py`

Test existing merupakan aset compatibility. Test lama tidak boleh langsung diubah dari `tenant_id` menjadi `account_id`; fase implementasi harus menambahkan test Account baru sambil mempertahankan test tenant isolation lama.

### 4.11 Dokumentasi

Penggunaan tersebar pada:

- `README.md`
- `docs/90-ARCHIVE/legacy-documentation/root-architecture.md`
- `DOCS_START_HERE.md`
- `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md`
- `docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md`
- `docs/workforce-saas-core/` (lebih dari 80 dokumen, termasuk model, scope, provisioning, registration, console, security, API, package, dan readiness);
- `docs/employee/`;
- `docs/assignment/`;
- `docs/integration/`;
- `docs/organization/`;
- `docs_lama/`;
- migration `migrations/20260710_employee_core7_phase2.sql`.

Dokumen historis tidak harus ditulis ulang. Rekomendasi:

- dokumen canonical baru memakai Account;
- dokumen lama diberi banner “historical terminology: Tenant” jika masih dirujuk;
- nama file historis tidak diubah agar link tidak rusak;
- `Tenant` tetap dijelaskan sebagai technical legacy term pada glossary.

## 5. Klasifikasi temuan

### A. UI dan label bisnis — prioritas aman

Termasuk:

- judul halaman;
- menu dan breadcrumb;
- label tabel/form;
- flash message untuk manusia;
- heading Platform Owner;
- onboarding copy;
- Tenant Console copy;
- subtitle Organization yang masih menyebut tenant.

Status: aman diubah setelah approval dengan test snapshot/Jinja.

### B. Domain dan internal application code — perubahan bertahap

Termasuk:

- helper `_tenant_*`;
- variable `tenant`, `tenants`, `tenant_name`;
- lifecycle provisioning;
- subscription/module helpers;
- console payload;
- template context;
- service parameters.

Status: jangan bulk rename. Tambahkan façade/wrapper `account` terlebih dahulu, lalu migrasikan caller per boundary.

### C. Database dan data isolation — jangan diubah sekarang

Termasuk:

- `tenants`;
- `tenant_id`;
- seluruh FK/index/unique constraint;
- session persistence;
- API key scope;
- audit trail;
- tenant-aware query;
- storage metadata;
- job payload.

Status: wajib dipertahankan.

### D. Istilah ambigu — wajib dilindungi

Penggunaan `account` saat ini tidak selalu berarti domain Account:

| Penggunaan | Makna sebenarnya | Tindakan |
|---|---|---|
| `bank_account`, `account_number`, `bank_accounts` | Rekening bank | Pertahankan |
| `integration_status.account` pada rehire | Aktivasi login User | Jangan dipakai untuk domain Account; pertahankan kontrak lama atau migrasikan ke `user_access` pada API version baru |
| `Account Security` pada Employee V2 | Keamanan login User | Idealnya `User Access & Security`; bukan Account domain |
| `user account` pada pesan rehire | Credential/login User | Gunakan `User Access` pada copy baru |
| `customer` / `workforce_scope=customer` | Scope client outsourcing | Pertahankan; bukan Account |
| accounting/chart of accounts | Domain keuangan | Tidak boleh tersentuh replacement |
| owner | Role Platform Owner/otoritas | Bukan Account |
| company | Legal/company profile | Bukan Account |
| client | Pelanggan jasa outsourcing | Bukan Account |
| organization | Modul company/client/location/structure | Bukan Account |

## 6. Mapping terminologi

| Lama | Target domain/UI | Status teknis fase awal |
|---|---|---|
| tenant | account | Ubah pada domain/UI; pertahankan pada legacy contract |
| tenants | accounts | Ubah label; payload lama tetap |
| tenant_name | account_name | Tambah alias; jangan hapus key lama |
| tenant_code | account_code | Tambah alias jika digunakan |
| tenant_slug | account_slug | Tambah alias; slug lama tetap source |
| tenant_profile | account_profile | Domain alias |
| tenant_settings | account_settings | Service/domain alias; tabel lama tetap |
| tenant_license | account_license | Istilah target |
| tenant_subscription | account_plan atau account_license | Tentukan menurut konteks |
| tenant_context | account_context | Wrapper baru; reason/session lama tetap |
| current_tenant | current_account | Wrapper baru |
| active_tenant | active_account | Wrapper baru |
| tenant_service | account_service | Modul façade, bukan duplicate service |
| tenant_repository | account_repository | Adapter ke tabel `tenants` |
| tenant_id | account_id | `tenant_id` tetap canonical technical key; alias hanya di boundary |
| Tenant Admin | Account Admin | UI saja; role key lama tetap |
| Tenant Owner | Account owner/license holder bila konteks bisnis | Perlu keputusan role |

## 7. Aman diubah langsung setelah persetujuan

1. Visible copy `Tenant` menjadi `Account`.
2. Page title, heading, menu, breadcrumb, empty state, dan explanatory text.
3. Label `Tenant Scope` menjadi `Account Scope`.
4. Label `Tenant Registration Request` menjadi `Account Registration Request`.
5. Subtitle Organization yang menyebut tenant.
6. Dokumentasi canonical dan glossary baru.
7. CLI display label, selama output bukan parsed automation contract.
8. CSS class dapat dibiarkan tenant walau label berubah; rename selector bukan prioritas.

## 8. Harus dipertahankan sementara

1. Table `tenants` dan seluruh tabel `tenant_*`.
2. Kolom `tenant_id`.
3. Foreign key, index, unique constraint, dan backfill lama.
4. Session key `tenant_id`.
5. User dataclass field `tenant_id`.
6. Query/form/API key `tenant_id`.
7. Route lama `/tenant/*`, `/platform/tenants*`, `/api/tenant/*`.
8. Endpoint name lama yang dipakai `url_for`.
9. JSON key `tenant`, `tenants`, `tenant_id`, `tenant_name`, `tenant_slug`.
10. Environment `DEMO_TENANT_*`.
11. Reason code dan audit event lama.
12. Permission/scope enum teknis `TENANT`.
13. Test tenant isolation existing.
14. Dokumentasi historis dan link file lama.

## 9. Risiko perubahan

| Risiko | Level | Dampak |
|---|---|---|
| Cross-Account data leak karena query scope terlepas | Kritis | User melihat data Account lain |
| Session lama tidak terbaca | Kritis | Logout massal atau guard bypass |
| Rename FK/index tanpa migration lengkap | Kritis | Corrupt/orphan data dan downtime |
| Route lama dihapus | Tinggi | Bookmark, frontend, integrasi, dan test 404 |
| API key/payload berubah diam-diam | Tinggi | Consumer gagal atau salah scope |
| `Account` tertukar dengan login User | Tinggi | Desain permission dan UX ambigu |
| `Account` tertukar dengan rekening/accounting | Tinggi | Bulk replacement merusak payroll/finance |
| Platform Owner route salah diberikan ke Account Admin | Tinggi | Eskalasi hak akses lintas Account |
| Dual field tidak konsisten | Tinggi | `account_id` dan `tenant_id` menunjuk entitas berbeda |
| Duplikasi tabel/service | Tinggi | Dua source of truth |
| Audit event/reason code berubah | Sedang–tinggi | SIEM, support, dan test kehilangan continuity |
| Environment lama tidak didukung | Sedang | Demo/deployment gagal start |
| Dokumentasi historis ditulis ulang | Sedang | Hilang konteks keputusan dan broken link |
| Rename CSS/DOM sekaligus | Sedang | UI/JavaScript rusak tanpa nilai bisnis |

## 10. Strategi backward compatibility

### Route

- Tambahkan route Account baru sebagai alias/wrapper ke controller yang sama.
- Route lama tetap hidup selama masa deprecation.
- GET page lama dapat redirect `308` atau render controller yang sama.
- POST/API lama sebaiknya tidak redirect lintas method; gunakan handler bersama.
- Jangan membuat controller atau source data duplikat.

### Internal domain

Contoh konsep, bukan implementasi Tahap 1:

```text
account_repository.get(account_id)
    -> legacy tenant repository/table tenants

current_account(user)
    -> _resolve_tenant_id_for_user(user)
    -> _get_tenant_by_id(tenant_id)
```

### API

- Input sementara menerima `account_id` atau `tenant_id`.
- Jika keduanya dikirim dan berbeda, return `400` conflict; jangan memilih diam-diam.
- Response dapat menambah `account_id` sambil mempertahankan `tenant_id`.
- `account_id` dan `tenant_id` harus selalu bernilai sama selama transisi.
- Key lama diberi deprecation metadata/version, bukan langsung dihapus.

### Session

- Tetap tulis dan baca `tenant_id` pada fase awal.
- Jika `account_id` diperkenalkan, lakukan dual-read dan konsistensi check.
- Jangan mengubah fallback `legacy_admin_session` tanpa audit security terpisah.

### Environment

- Tambahkan `DEMO_ACCOUNT_*` sebagai nama baru.
- Pertahankan `DEMO_TENANT_*`.
- Precedence yang direkomendasikan: `DEMO_ACCOUNT_*`, lalu fallback `DEMO_TENANT_*`.
- Log warning jika kedua nama ada tetapi nilainya berbeda.

### Audit dan integration

- Pertahankan `tenant_id`, entity type, reason code, serta event name lama.
- UI audit dapat menampilkan label Account tanpa mengubah stored event.
- Integration baru dapat memperoleh alias additive.

## 11. Strategi migration

### Rekomendasi utama

Jangan lakukan migration schema. Gunakan:

```text
Database isolation key : tenant_id
Domain terminology     : Account
Internal façade        : account
UI label               : Account
```

### Jika rename schema diwajibkan di masa depan

Harus menjadi proyek terpisah dengan:

1. backup dan restore rehearsal;
2. daftar penuh tabel/FK/index/unique;
3. migration expand (`account_id` additive);
4. backfill dan checksum;
5. dual-write dengan conflict detection;
6. query/ORM cutover;
7. API dan session dual-read;
8. data-isolation regression;
9. orphan detection;
10. cross-account leak test;
11. deployment canary;
12. rollback sebelum contract;
13. contract phase untuk menghapus `tenant_id` hanya setelah semua consumer selesai.

Tidak direkomendasikan membuat view/table `accounts` yang bisa ditulis terpisah. Jika view compatibility diperlukan, harus read-only dan menunjuk `tenants`.

## 12. Roadmap fase implementasi yang direkomendasikan

### Fase 0 — keputusan

- Setujui boundary Account.
- Putuskan ownership route `/admin/accounts`.
- Putuskan license versus plan pada tiap konteks.
- Setujui bahwa `tenant_id` tetap technical key.

### Fase 1 — UI terminology

- Ubah visible label saja.
- Pertahankan route, endpoint, variable, DOM selector, dan payload lama.
- Update Jinja/UI tests.
- Tambahkan glossary awal.

### Fase 2 — Account domain façade

- Tambahkan namespace/module `account`.
- Adapter membaca table `tenants`.
- Tambahkan `current_account`, `account_context`, `account_settings`, `account_license`.
- Jangan memindahkan Organization.
- Tambahkan unit test façade dan scope.

### Fase 3 — route Account additive

- Tambahkan target route Account.
- Reuse controller/service/repository lama.
- Pertahankan route tenant.
- Tambahkan active navigation dan breadcrumb Account.
- Test route lama dan baru.

### Fase 4 — API compatibility

- Tambahkan input/output alias Account.
- Conflict validation untuk dual ID.
- Dokumentasikan deprecation.
- Pertahankan `/api/tenant/*` sampai consumer inventory selesai.

### Fase 5 — environment, log display, dan dokumentasi

- Tambahkan alias `DEMO_ACCOUNT_*`.
- Ubah display audit/CLI tanpa mengubah stored technical event.
- Buat `ACCOUNT_DOMAIN.md`, `ACCOUNT_MIGRATION.md`, `ACCOUNT_COMPATIBILITY.md`, dan `TERMINOLOGY_GLOSSARY.md`.
- Banner terminology pada dokumen historis yang masih aktif dirujuk.

### Fase 6 — optional technical rename

- Hanya melalui RFC/migration terpisah.
- Tidak dibutuhkan untuk mencapai tujuan terminologi bisnis.

## 13. Test wajib untuk fase implementasi

Baseline yang harus ditambah tanpa menghapus test tenant lama:

- Account dapat dibuat melalui façade dan dibaca dari row `tenants`.
- Account tidak membuat source data baru.
- User hanya mengakses Account dari `tenant_id` yang diizinkan.
- Platform Owner dapat mengakses Account sesuai guard.
- Account Admin tidak dapat mengakses Account lain.
- Data employee/client/site/attendance/payroll tetap terisolasi.
- Route Account baru berfungsi.
- Route tenant lama tetap berfungsi.
- Session lama dengan `tenant_id` tetap valid.
- `current_account` menunjuk row tenant yang benar.
- `account_id` dan `tenant_id` conflict ditolak.
- Account tidak tertukar dengan User.
- Account tidak tertukar dengan Company.
- Account tidak tertukar dengan Client.
- Organization routes tetap berfungsi.
- License/Plan tetap menunjuk subscription existing.
- Deployment/Instance tidak dipalsukan jika model belum ada.
- Tidak ada orphan FK.
- Jinja dan JavaScript endpoint tidak rusak.
- Breadcrumb dan active navigation benar.
- API contract lama tidak berubah diam-diam.
- Audit log tetap menyimpan technical isolation key.
- Cross-account leak tests mencakup list, detail, update, delete, export, API, dan background job.

## 14. Dokumentasi target setelah implementasi

Belum dibuat pada Tahap 1 karena instruksi meminta audit lebih dahulu. Setelah fase implementasi disetujui:

- `ACCOUNT_DOMAIN.md`
- `ACCOUNT_MIGRATION.md`
- `ACCOUNT_COMPATIBILITY.md`
- `TERMINOLOGY_GLOSSARY.md`

Dokumen ini menjadi input awal untuk keempat dokumen tersebut.

## 15. Keputusan yang masih membutuhkan persetujuan

1. **Technical key:** apakah disetujui `tenant_id` tetap tanpa batas waktu sebagai isolation key? Rekomendasi: ya.
2. **Route ownership:** apakah `/admin/accounts` hanya untuk Platform Owner, atau Account Admin juga dapat membukanya? Rekomendasi: index/detail lintas Account hanya Platform Owner.
3. **Self-service route:** untuk Account Admin, apakah console baru memakai `/admin/account/*` singular atau route scoped `/admin/accounts/{current_id}/*`? Rekomendasi: route scoped dengan guard current Account.
4. **Legacy route policy:** berapa lama `/tenant/*` dan `/platform/tenants*` dipertahankan? Rekomendasi: minimal satu release stabil setelah semua consumer terinventarisasi.
5. **API alias:** apakah response langsung menambahkan `account_id` dan tetap mengirim `tenant_id`? Rekomendasi: ya, additive.
6. **Endpoint API:** apakah `/api/account/*` ditambah sekarang atau menunggu API version baru? Rekomendasi: alias additive pada versi sekarang, penghapusan lama hanya pada major version.
7. **License versus Plan:** subscription aktif ditampilkan sebagai `Account Plan`, sedangkan hak penggunaan/status legal sebagai `Account License`? Rekomendasi: ya.
8. **Environment alias:** apakah `DEMO_ACCOUNT_*` menggunakan precedence di atas `DEMO_TENANT_*`? Rekomendasi: ya.
9. **Audit/reason code:** apakah stored event lama tetap tenant sementara display menjadi Account? Rekomendasi: ya.
10. **Ambiguous rehire contract:** apakah `integration_status.account` dipertahankan atau dimigrasikan ke `user_access`? Rekomendasi: pertahankan pada contract lama, gunakan `user_access` pada contract baru.
11. **Role naming:** apakah role key teknis yang mengandung tenant tetap dipertahankan? Rekomendasi: ya; ubah label saja.
12. **Schema rename:** apakah rename `tenants/tenant_id` dikeluarkan sepenuhnya dari refactor terminologi ini? Rekomendasi: ya.
13. **Temuan dictionary duplicate key:** apakah audit/fix schema additive dijadikan task terpisah? Rekomendasi: ya.

## 16. Gate sebelum implementasi

Implementasi tidak boleh dimulai sampai keputusan minimal berikut disetujui:

- `tenant_id` tetap technical isolation key;
- ownership dan permission route Account;
- strategi route/API compatibility;
- pemisahan Account dari User/Company/Client/Organization;
- mapping Account License versus Account Plan.

Status gate saat dokumen ini dibuat: **menunggu review dan instruksi lanjutan**.
