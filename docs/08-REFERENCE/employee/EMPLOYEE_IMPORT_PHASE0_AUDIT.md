---
title: Employee Import XLSX Phase 0 Audit and Contract Freeze
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-12
verified_against_commit: e9929cb
supersedes: []
code_references:
  - services/employee/create_service.py
  - tests/test_employee_import_phase1_create_coordinator.py
---

# Employee Import XLSX — Phase 0 Audit dan Contract Freeze

Tanggal audit: 2026-08-12
Roadmap: `docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md`
Branch/baseline: `agent/work-mode-attendance-policy-hardening` / `7b61d72`
Scope: audit read-only, contract freeze, baseline regression, dan backup development
Runtime implementation: **belum dimulai**

## 1. Hasil Phase 0

Phase 0 menetapkan keputusan teknis berikut:

1. Import tetap `create-only`, `draft-only`, all-or-nothing, dan tenant berasal dari
   actor/session.
2. Route create individual, `_create_employee()`, dan
   `_sync_employee_data_tab6_post_create()` tidak boleh dipanggil oleh import.
3. Phase 1 harus menambah satu `EmployeeCreateCoordinator` yang menerima connection
   milik caller dan tidak melakukan `commit`, `rollback`, atau `close`.
4. Employee hasil import tidak membuat `users`, credential, assignment, site,
   attendance readiness, payroll run, notification, atau master reference.
5. Soft-deleted identity tetap dianggap terpakai. Import tidak melakukan purge,
   restore, revive, atau overwrite.
6. Reference hanya boleh diaktifkan jika mempunyai stable code, aktif, unik, dan
   tenant-scoped. Tidak ada fallback pencocokan nama.
7. Field dictionary lama dipakai sebagai inventaris bisnis, sedangkan nama kontrak
   final mengikuti schema, DTO, service, dan validator runtime aktif yang dicatat di
   dokumen ini.

Tidak ada schema, dependency XLSX, parser, route, template, JavaScript, atau mutation
runtime yang ditambahkan pada Phase 0.

## 2. Trace Create Existing dan Alasan Tidak Reusable

| Layer | Owner aktual | Temuan | Kontrak import |
| --- | --- | --- | --- |
| UI | `admin_employee_create.html` + `employee_create_form.html` | Form panjang enam bagian, submit multipart ke create route | Import menjadi workspace terpisah pada list binder; bukan reuse form/modal |
| HTTP | `POST /dashboard/admin/employees` dan `/employees/create` | Guard Employee module + `manage_employees` atau `manage_employees_add`; CSRF global aktif | Endpoint import nanti memakai guard yang sama untuk core create serta CSRF; restricted sheet memerlukan gate tambahan |
| Parsing | `_parse_employee_form()` | Menggabungkan field root, Tab 6, workforce scope, dan upload | Tidak reusable sebagai parser XLSX atau normalized command |
| Conflict | `_employee_conflict()` | Membuka connection sendiri; email/NIP/phone check tidak transaction-owned | Phase 1 membuat conflict guard pada connection caller dan mengulangnya di commit transaction |
| Root create | `_create_employee()` | Membuka connection, memanggil purge stale identity, lalu selalu commit/close | Dilarang untuk import; root create baru harus caller-owned dan tidak menghapus data |
| Tab 6 sync | `_sync_employee_data_tab6_post_create()` | Connection dan commit terpisah; exception dikumpulkan sesudah root tersimpan | Dilarang; coordinator wajib rollback penuh pada kegagalan child |
| Reference | `_resolve_*_id_by_name()` | Mencari nama tanpa tenant dan dapat membuat department/position/job level | Dilarang; code resolver hanya read-only dan tenant-scoped |
| Readiness | `_ensure_admin_employee_operational_ready()` | Dapat membuat user/password/assignment dan mengaktifkan employee | Dilarang tanpa pengecualian pada import |
| Response/reload | Redirect ke detail lalu list/detail membaca root + child | Partial Tab 6 dapat tetap terlihat sebagai root sukses | Import hanya melaporkan sukses sesudah seluruh batch commit |
| Downstream | Assignment memakai `users.id`; Employee memakai `employees.id`; sejumlah attendance/payroll lookup masih memakai email | Pembuatan employee bukan pembuatan login; email masih compatibility identity penting | Dual-write identity harus konsisten; provisioning tetap flow terpisah |

Temuan code health di luar scope Phase 0: ada definisi lama
`_sync_employee_data_tab6_post_create` sekitar `app.py:16313` yang kemudian ditimpa
definisi aktif sekitar `app.py:25926`. Phase 1 tidak boleh mengandalkan definisi
nama ganda tersebut. Pembersihannya memerlukan task terpisah karena dapat memengaruhi
helper upload existing.

## 3. Schema, Identity, dan Transaction Baseline

Database development menggunakan SQLite WAL dan `foreign_keys=ON`. Audit live schema
memberikan hasil berikut:

- `employees` memiliki 3 row pada saat backup;
- root compatibility `NOT NULL`: `nik`, `name`, `email`, `no_hp`, `address`,
  `gender`, dan `status_nikah`;
- soft delete root dan child memakai `deleted_at`, bukan `is_deleted`;
- unique global tanpa pengecualian soft delete: `lower(email)`, `nik`, dan `no_hp`;
- unique employee number aktif: `COALESCE(tenant_id, 0) + employee_number` dengan
  `deleted_at IS NULL` pada root dan employment;
- one-to-one unique tersedia untuk personal, employment, payroll-finance,
  additional-profile, dan medical-notes;
- address unik pada `employee_id + address_type + is_primary`;
- emergency contact unik pada `employee_id + priority_order`;
- primary bank dan active contract dibatasi satu per employee melalui partial unique
  index;
- seluruh child utama memiliki foreign key ke `employees.id` dengan `ON DELETE
  CASCADE`; `PRAGMA foreign_key_check` bersih;
- service Employee menerima connection dari caller dan tidak melakukan
  commit/rollback/close, sehingga dapat dipakai coordinator; root create belum
  mempunyai service canonical yang setara.

### 3.1 Duplicate/soft-delete policy yang dibekukan

| Identity | Scope/runtime | Policy import create-only |
| --- | --- | --- |
| `employee_number` / compatibility `nik` | Employee number tenant-scoped, tetapi `nik` global dan tetap reserve saat soft delete | Tolak jika bentrok global atau tenant; jangan revive/purge |
| `work_email` / compatibility `email` | Unique global case-insensitive; dipakai downstream dan provisioning | Normalize lowercase lalu tolak konflik global termasuk soft-deleted |
| `primary_phone` / compatibility `no_hp` | Unique global raw value; conflict helper juga membandingkan hasil normalisasi | Normalize sebelum validation dan tolak konflik global termasuk soft-deleted |
| KTP/NPWP/BPJS | Belum ada unique DB index canonical; nilai tersebar di compatibility/personal/payroll/compliance | Saat sheet legal diaktifkan, cek logical type + normalized number terhadap seluruh owner dalam tenant dan soft-deleted; jangan mengklaim DB constraint yang belum ada |

Perbedaan global-versus-tenant pada email/NIK/phone adalah debt schema existing,
bukan kewenangan Phase 0 untuk diubah. Phase 1 wajib menyesuaikan constraint paling
ketat agar tidak menghasilkan `IntegrityError` yang terlambat.

## 4. Reference Contract

| Reference workbook | Runtime owner | Stable key | Status final | Alasan/gate |
| --- | --- | --- | --- | --- |
| `department_code` | `departments` | `unit_code` | deferred | `departments` juga menjadi owner Organization Unit; semantik unit type harus dibekukan sebelum dua kolom menunjuk row yang sama |
| `organization_unit_code` | `OrganizationUnitService` / `departments` | `unit_code` | deferred | Sama dengan department; tidak boleh mengisi dua ID melalui asumsi nama |
| `position_code` | `positions` | `position_code` | supported Phase 6 | Resolve exact code + tenant + active + not deleted; tidak membuat position |
| `job_level_code` | `job_levels` | `level_code` | supported Phase 6 | Resolve exact code + tenant + active + not deleted |
| `grade_code` | `grades` | `grade_code` | supported Phase 6 | Resolve exact code + tenant + active + not deleted |
| `reports_to_position_code` | `positions` | `position_code` | supported Phase 6 | Resolver sama dengan position dan hierarchy check |
| `supervisor_employee_number` | `employees` / `employee_employments` | employee number | supported Phase 6 | Tenant-scoped; boleh menunjuk existing atau row batch yang sudah tervalidasi; cycle/self reference ditolak |
| `manager_employee_number` | `employees` / `employee_employments` | employee number | supported Phase 6 | Aturan sama dengan supervisor |
| `work_location_code` | Assignment & Deployment | belum ada contract import Employee | deferred | Boundary penempatan berada di Assignment, bukan Employee Master |
| `bank_code` | belum ada master bank | tidak ada | deferred | Live schema hanya memiliki `employee_bank_accounts`; tidak boleh membuat master baru |
| `payroll_group_code` | belum ada master payroll group | tidak ada | deferred | ID ada pada profile tetapi tabel/resolver canonical tidak ada |
| `salary_structure_code` | belum ada master salary structure | tidak ada | deferred | ID ada pada profile tetapi tabel/resolver canonical tidak ada |

Live development database saat audit belum mempunyai row aktif pada department,
position, job level, atau grade. Template kelak harus menghasilkan reference kosong
dengan instruksi yang jelas, bukan menerima free-text.

## 5. Final Field Matrix

Legenda:

- `supported`: masuk kontrak import v1 pada phase yang disebut, dengan owner,
  storage, validator, dan test plan yang jelas;
- `derived`: tidak dibaca sebagai authority dari workbook dan ditetapkan server;
- `deferred`: tetap tercatat, tetapi header ditolak/tidak diterbitkan sampai gate
  yang disebut tersedia;
- `forbidden`: bukan input XLSX v1.

Setiap sheet data selalu mempunyai `employee_number` sebagai relation key. Pada
child sheet, key ini hanya untuk resolusi batch dan bukan ditulis ke child table.

### 5.1 Supported fields

| Sheet / phase | Field lengkap | Type dan required rule | Owner -> target | Sensitivity | Validator/test plan |
| --- | --- | --- | --- | --- | --- |
| `Employees` / Phase 1 | `employee_number` | text, required | CreateCoordinator -> `employees.employee_number`, `employees.nik`, `employee_employments.employee_number` | public_work | new root command validator; blank/trim/length/global+tenant duplicate/rollback tests |
| `Employees` / Phase 1 | `full_name` | text, required | CreateCoordinator -> `employees.full_name`, `employees.name` | public_work | new root command validator; blank/length/rollback tests |
| `Employees` / Phase 1 | `work_email` | email, required | CreateCoordinator + EmploymentService -> `employees.email`, `employee_employments.work_email` | internal | `normalize_email` + global conflict and case tests |
| `Employees` / Phase 1 | `primary_phone` | text, required | CreateCoordinator + PersonalProfileService -> `employees.no_hp`, `employee_personal_profiles.primary_phone` | internal | new canonical phone normalizer + global conflict tests |
| `Employees` / Phase 1 | `gender`, `marital_status` | canonical enum, required | PersonalProfileService + mapper -> personal profile and compatibility root | internal/sensitive | `validate_personal_profile` + required-command tests |
| `Employees` / Phase 1 | `birth_place`, `birth_date`, `religion`, `blood_type`, `nationality`, `personal_email`, `secondary_phone` | text/date/enum/email, optional | PersonalProfileService -> `employee_personal_profiles` | sensitive | `validate_personal_profile`; date/enum/email/masking/rollback tests |
| `Employees` / Phase 1 | `employment_type`, `join_date`, `probation_start_date`, `probation_end_date`, `permanent_date`, `work_phone`, `project_or_division_name` | enum/date/text, optional | EmploymentService -> `employee_employments` | internal | `validate_employment`; enum/date-order/draft/rollback tests |
| `Addresses` / Phase 1 and 6 | `address_line` | text; exactly one primary registered row required in Phase 1 | AddressService + mapper -> `employee_addresses.address_line`, `employees.address` | sensitive | `validate_address` + non-placeholder/one-primary/rollback tests |
| `Addresses` / Phase 1 and 6 | `address_type`, `province`, `city`, `district`, `subdistrict`, `postal_code`, `is_primary`, `is_same_as_registered` | enum/text/boolean; optional except primary registered invariant | AddressService -> matching columns | sensitive | `validate_address`; explicit XLSX boolean normalization before validator, uniqueness/orphan tests |
| `Family_Members` / Phase 6 | `relationship`, `full_name`, `gender`, `birth_place`, `birth_date`, `birth_notes`, `phone_number`, `is_dependent`, `sort_order`, `notes` | row optional; `full_name` required when row exists | FamilyMemberService -> `employee_family_members` | sensitive | `validate_family_member`; enum/date/boolean/orphan/order tests |
| `Emergency_Contacts` / Phase 6 | `full_name`, `relationship`, `phone_number`, `alternate_phone`, `address`, `priority_order`, `is_primary` | row optional; priority positive | EmergencyContactService -> `employee_emergency_contacts` | sensitive | `validate_emergency_contact` plus Phase 6 name/phone completeness and boolean tests |
| `Contracts` / Phase 6 | `contract_number`, `contract_type`, `start_date`, `end_date`, `notes` | optional row; dates ordered | EmploymentService -> `employee_contracts` | internal | `validate_contract`; force draft/inactive, duplicate PKWT/rollback tests |
| `Educations` / Phase 7 | `education_level`, `institution_name`, `major`, `start_year`, `graduation_year`, `gpa`, `certificate_number`, `notes`, `sort_order` | `institution_name` required per row | EducationExperienceService -> `employee_educations` | internal | `validate_education`; year/GPA/orphan/order tests |
| `Work_Experiences` / Phase 7 | `company_name`, `position_name`, `industry`, `start_date`, `end_date`, `is_current`, `job_description`, `reason_for_leaving`, `reference_contact`, `sort_order` | `company_name` required per row | EducationExperienceService -> `employee_work_experiences` | internal | `validate_work_experience`; date/current/boolean/orphan tests |
| `Certifications` / Phase 7 | `certification_name`, `issuing_organization`, `certificate_number`, `issue_date`, `expiry_date`, `notes`, `sort_order` | `certification_name` required per row | EducationExperienceService -> `employee_certifications` | internal | `validate_certification`; date/orphan/order tests |
| `Payroll_Finance` / Phase 8 | `tax_status`, `ptkp_status`, `payment_method`, `payroll_effective_date`, `currency` | optional one-to-one | PayrollFinanceService -> `employee_payroll_finance_profiles` | restricted | `validate_payroll_finance_profile`; restricted permission/masking/audit/rollback tests |
| `Legal_Compliance` / Phase 8 | `compliance_type`, `document_number`, `issued_date`, `expiry_date`, `issuing_authority`, `notes`, `notification_hook_key` | `compliance_type` required per row; logical duplicate prohibited | LegalComplianceService -> `employee_compliance_records` | restricted | `validate_compliance`; normalized identity/masking/audit/date/duplicate tests |
| `Additional_Profile` / Phase 9 | `shirt_size`, `pants_size`, `jacket_size`, `shoe_size`, `helmet_size`, `height_cm`, `weight_kg`, `general_notes`, `hobbies` | optional one-to-one | AdditionalInfoService -> `employee_additional_profiles` | internal/sensitive | `validate_additional_profile`; measurement/masking/rollback tests |
| `Skills` / Phase 9 | `skill_name`, `skill_level`, `notes`, `sort_order` | `skill_name` required per row | AdditionalInfoService -> `employee_skills` | internal | `validate_skill`; orphan/order tests |
| `Languages` / Phase 9 | `language_name`, `language_level`, `notes`, `sort_order` | `language_name` required per row | AdditionalInfoService -> `employee_languages` | internal | `validate_language`; orphan/order tests |
| `Positions/levels` / Phase 6 | `position_code`, `job_level_code`, `grade_code`, `reports_to_position_code`, `supervisor_employee_number`, `manager_employee_number` | optional stable code/key | tenant-scoped resolver -> EmploymentService ID fields | internal | exact-code active-tenant resolver, missing/cross-tenant/ambiguous/cycle tests |

### 5.2 Derived fields

| Field | Server authority / target |
| --- | --- |
| `tenant_id`, `client_id`, `site_id`, `branch_id` | Tenant hanya dari actor; client/site/branch tidak ditulis oleh import |
| `employee_id`, seluruh child `id` | SQLite/database identity |
| `employees.nik`, `name`, `email`, `no_hp`, `address`, `gender`, `status_nikah` | Compatibility mapper dari input canonical yang disebut di matrix supported |
| `employees.full_name`, `employee_number` | Dual-write dari `full_name` dan `employee_number` canonical |
| root `place_of_birth`, `date_of_birth`, `religion`, `blood_type`, `nationality` | Compatibility mirror dari Personal bila consumer legacy masih membutuhkannya |
| root `province`, `city`, `district`, `village`, `postal_code` | Compatibility mirror dari primary registered Address; `village` berasal dari canonical `subdistrict` |
| root `bank_name`, `bank_account_number`, `bank_account_name` | Compatibility mirror hanya setelah Bank Account sheet lolos gate; saat ini tidak ditulis |
| root `ktp_number`, `npwp_number`, `bpjs_kesehatan_number`, `bpjs_tk_number` | Compatibility mirror dari satu owner Legal Compliance setelah Phase 8 gate |
| root family/emergency contact compatibility columns | Mirror dari satu primary record hanya setelah repeatable source dan precedence rule tervalidasi |
| root `first_join_date` | Compatibility mirror dari `join_date` bila dibutuhkan consumer existing |
| `employees.is_active` | selalu `0` |
| `employment_status` | selalu `draft` |
| `contract_status`, `employee_contracts.is_active` | selalu `draft` dan `0` |
| bank/payroll/document `verification_status` | `unverified`; compliance `status=pending_verification` |
| `created_at`, `updated_at`, actor fields, migration fields | server/database |
| `deleted_at`, `deleted_by`, `delete_reason` | null pada create; bukan workbook input |
| `tax_number`, `bpjs_health_number`, `bpjs_employment_number` pada personal/payroll/root compatibility | mirror dari satu record `Legal_Compliance` yang tervalidasi; bukan input ganda |

### 5.3 Deferred fields dan dictionary aliases

| Field/alias | Alasan dan owner keputusan |
| --- | --- |
| `preferred_name` | Column ada, tetapi `PersonalProfilePayload` dan validator aktif belum memuat field |
| `profile_photo_document_id`, seluruh `document_id` | Dokumen tidak diimpor dari XLSX; upload private terpisah |
| `national_id_number` langsung di Personal, `tax_number` langsung di Personal/Payroll | Input tunggal dipindahkan ke `Legal_Compliance`; mirror derived mencegah dua authority |
| `national_id_expiry_date`, `family_card_number`, `mother_maiden_name` | Belum ada storage+validator tunggal yang aktif |
| `Family_Members.national_id_number` | Storage/validator ada, tetapi audit redaction dan restricted write gate belum memadai |
| `last_working_date`, `exit_reason` pada Employee create | Tidak konsisten dengan hasil import draft baru; dimiliki Movement/exit lifecycle |
| `department_code`, `organization_unit_code` | Satu tabel/key dipakai dua semantik; perlu contract unit type canonical |
| `department_name`, `position_name`, `job_level_name` | Snapshot/display saja; tidak boleh menjadi reference authority atau free-text fallback |
| `division_id`, `cost_center_id` | Belum ada stable tenant resolver canonical |
| `work_location_id`, `work_location_code` | Dimiliki Assignment & Deployment |
| `bank_code`, `bank_name_fallback`, `bank_branch`, `account_number`, `account_holder_name`, `is_primary` | Bank account service/storage ada, tetapi tidak ada bank master/code maupun policy fallback tenant; seluruh sheet ditahan agar tidak membuat reference ambigu |
| `payroll_group_code`, `salary_structure_code` | Tidak ada master/resolver canonical pada live schema |
| `number_of_dependents` | Owner masih berbeda antara root compatibility, family, dan payroll |
| root `notes` | Berpotensi bersaing dengan `general_notes`; precedence compatibility belum dibekukan |
| `internal_hr_notes`, `special_requirements` | Perlu permission write restricted dan audit redaction yang eksplisit |
| seluruh `Medical_Notes` | Service/storage/validator ada, tetapi permission existing menyatukan view/manage secara terlalu longgar untuk bulk restricted write; aktifkan hanya setelah security contract disetujui pada Phase 9 |
| Payroll `bpjs_health_status`, `bpjs_employment_status` | Storage/validator ada, tetapi status authority dan enum bisnis belum dibekukan untuk create import |
| dictionary `end_year` | Alias lama; runtime canonical adalah `graduation_year` |
| dictionary `position_title` | Alias lama; runtime canonical adalah `position_name` |
| dictionary work experience `employment_type`, `notes` | Tidak ada target pada DTO/schema work experience aktif |
| dictionary `issuer_name`, `issued_year`, `credential_number` | Alias/field lama; runtime memakai `issuing_organization`, `issue_date`, `certificate_number` |
| dictionary finance `bank_branch_name`, `bank_account_number`, `bank_account_name`, `is_primary_payroll_account` | Bila bank contract tersedia, canonical runtime adalah `bank_branch`, `account_number`, `account_holder_name`, `is_primary` |
| dictionary `compliance_number`, `ownership_status`, `verification_status` | Runtime memakai `document_number`; ownership tidak memiliki target; status ditetapkan server |
| dictionary Add On `notes`, `skills`, `languages`, `uniform_size` | Runtime memisahkan `general_notes`, repeatable Skills/Languages, dan ukuran `shirt/pants/jacket/helmet`; alias tidak diterima diam-diam |
| `salary_base` | Dimiliki Payroll, restricted, dan bukan Employee Master import v1 |

### 5.4 Forbidden workbook fields

- database IDs: `employee_id`, `tenant_id`, semua child/master/user/assignment ID;
- reference IDs `department_id`, `organization_unit_id`, `position_id`,
  `job_level_id`, `grade_id`, `reports_to_position_id`, `supervisor_employee_id`,
  `manager_employee_id`, `bank_id`, `payroll_group_id`, `salary_structure_id`, dan
  `document_id`; workbook hanya boleh memakai stable code/key yang sudah supported;
- `is_active`, status lifecycle, approval/verification state, audit timestamp/actor,
  soft-delete, migration source, sequence, registration/reservation fields;
- password, invitation, login/user role, permission, assignment, client, branch,
  project, site, shift, roster, work mode, attendance, payroll run/transaction;
- document path/URL/base64 serta seluruh Document DTO: `document_type`,
  `document_name`, `document_number`, `original_filename`, `storage_key`,
  `mime_type`, `file_size`, `file_sha256`, `issued_date`, `expiry_date`,
  `verification_status`, `is_confidential`, `notes`, `antivirus_status`,
  uploader/verifier metadata;
- formula, hyperlink sebagai value, macro, embedded object, image, atau signature.

Unknown header selalu blocker; deferred dan forbidden field tidak diabaikan diam-diam.

## 6. Permission, Tenant, Audit, dan Storage

- Route create existing menggunakan Employee module dan
  `manage_employees|manage_employees_add`. Phase 1 boleh memakai contract ini untuk
  core draft create.
- `EmployeePermissionChecker.assert_can_manage()` belum mengakui
  `manage_employees_add`, dan tenant check dapat lolos bila actor/employee tenant
  kosong. Coordinator wajib menuntut resolved tenant eksplisit dan tidak hanya
  bergantung pada fallback tersebut.
- `EMPLOYEE_GLOBAL_ROLES` mencakup beberapa role lintas tenant. Support/global access
  pada import harus tetap mengikat satu target tenant eksplisit dan diaudit; tidak
  boleh menghasilkan template tanpa tenant.
- CSRF global sudah aktif untuk non-safe methods. Endpoint validate/commit nanti
  wajib melalui mekanisme tersebut dan negative test 403.
- Restricted read memakai `employee.sensitive.view` atau permission manage existing,
  tetapi belum ada contract khusus bulk restricted write. Karena itu medical,
  internal HR notes, family NIK, dan bank ditunda.
- Audit sanitizer service saat ini belum meredaksi seluruh KTP/NPWP/BPJS, rekening,
  medical, dan emergency field. Import wajib memakai event payload allow-list yang
  hanya berisi batch ID, counts, hash pendek, status, dan safe error code.
- Route Tab 6 existing mengumpulkan audit event selama mutation, melakukan commit,
  lalu menulis audit melalui helper lain. Pola ini bukan audit atomic. Coordinator
  Phase 1 harus menulis audit minimal dalam transaction yang sama atau gagal commit;
  event route high-level tambahan boleh dilakukan setelah commit sebagai telemetry.
- Private employee document storage mempunyai path traversal guard, random key,
  signature/MIME/size/hash checks. Import staging perlu root private terpisah dan
  retention cleanup tenant+batch scoped; jangan memakai public/static upload path.
- Existing workflow retention dapat menjadi pola scheduler/CLI, tetapi tidak
  otomatis berlaku untuk file import. Phase 2/4 harus menentukan retention dan
  cleanup eksplisit.

## 7. Downstream dan UI Boundary

- List/detail/export Employee membaca root dan Tab 6; beberapa repository memakai
  `COALESCE` compatibility mapping. Nilai canonical dan root harus sama setelah
  reload.
- Existing export `GET /dashboard/admin/employees/export.xlsx` adalah directory
  export tujuh kolom dan tetap dipertahankan. Template import memakai endpoint dan
  label `Unduh Template Import` yang berbeda.
- Movement/Rehire memiliki lifecycle dan reference resolver sendiri; import tidak
  menerapkan movement, rehire, activation, atau exit state.
- Assignment menghubungkan `users.id`, sedangkan Employee master memakai
  `employees.id`; import tidak membuat jembatan tersebut.
- Attendance/payroll/reporting masih memiliki lookup berdasarkan email serta
  employee ID. Karena itu email compatibility harus atomic dan globally conflict
  checked.
- Parent binder existing memisahkan Employee List, Add Employee, dan Movement &
  Status. Workflow import multi-step kelak berada pada page/panel sendiri dari
  toolbar list, bukan modal panjang dan bukan bagian filter/create form.

## 8. Scope Final Phase 1

Phase 1 hanya mengerjakan:

1. normalized `DraftEmployeeCreateCommand` untuk field Phase 1 pada matrix;
2. root validator/phone normalizer/conflict guard yang memakai connection caller;
3. `EmployeeCreateCoordinator` atomic untuk root + Personal + satu primary
   registered Address + Employment draft;
4. compatibility mapper satu arah dari canonical input;
5. safe structured error dan transaction-aware allow-list audit;
6. rollback/failure injection, tenant/permission/duplicate, persistence reload, dan
   no-side-effect tests.

Phase 1 secara eksplisit tidak menambah XLSX library, parser, template generator,
manifest, upload, batch schema, route import, UI, JavaScript, repeatable child sheet,
reference resolution, restricted sheet, atau deployment behavior.

## 9. Evidence

### 9.1 Worktree awal yang dipertahankan

```text
 M DOCS_START_HERE.md
 M docs/README_DOCS_MAP.md
?? docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md
?? presensi.db-shm
?? presensi.db-wal
```

`presensi.db-shm` dan `presensi.db-wal` adalah state existing dan tidak dihapus atau
ditambahkan ke scope.

### 9.2 Backup development

```text
File: backups/presensi_employee_import_phase0_20260812.sqlite3
Size: 3,473,408 bytes
Employee rows: 3
PRAGMA integrity_check: ok
SHA-256: 13ac6631ca91784dbbac7bca565b54e3a4cd5cb2c8f9bd97398376dc5e15d21c
Method: sqlite3 .backup (WAL-aware consistent snapshot)
```

Backup hanya baseline development sebelum perubahan schema additive. Restore belum
dilakukan karena Phase 0 tidak mengubah schema/data live.

### 9.3 Verification

Baseline command dan hasil final dicatat setelah suite selesai:

```text
.venv/bin/python -m pytest tests/test_employee_core7_phase*.py \
  tests/test_employee_field_mapping.py tests/test_employee_dashboard_v2.py -q

Result: 80 passed, 11 failed in 942.55s (baseline evidence; no import runtime changes)
```

Hasil aktual: **80 passed, 11 failed dalam 942.55 detik (15:42)**.

Failure baseline yang ditemukan:

| Area | Test/failure | Klasifikasi Phase 0 |
| --- | --- | --- |
| Employee Core Phase 12 | UI tidak lagi memuat label `Export CSV` yang diharapkan test | Existing baseline drift; bukan perubahan import |
| Employee Core Phase 13 | `aria-label="Filter pegawai"` tidak ditemukan | Existing baseline drift; bukan perubahan import |
| Employee Core Phase 13 | binder create tabs tidak ditemukan pada list page | Existing baseline drift; route UI existing telah bergeser |
| Employee Core Phase 13 | create sync menghasilkan employment `inactive`, test mengharapkan `active` | Existing lifecycle/create contract drift; memperkuat larangan reuse route create |
| Employee V2 | dua urutan facility berbeda dari expectation | Pre-existing family of facility-order failures |
| Employee V2 | single-branch fallback memilih Head Office, bukan seeded site | Pre-existing scope/fallback failure |
| Employee V2 | attendance proof berhenti pada roster readiness sebelum method policy | Existing baseline drift di luar Employee import |
| Employee V2 | job-title marker hilang | Pre-existing markup failure |
| Employee V2 | CSS 165,059 byte melebihi budget 145,000 | Pre-existing asset-budget failure |
| Employee V2 | fixed dock CSS expectation hilang | Pre-existing dock CSS failure |

Total tabel di atas adalah 11 test failure karena baris facility mencakup dua test.
Dokumen Phase 13 lama mencatat 66 passed/6 failed; run Phase 0 ini adalah evidence
baseline terbaru dan menunjukkan lima failure tambahan pada current branch. Phase 0
tidak mengubah source runtime, template, CSS, JavaScript, atau test tersebut. Failure
tidak diperbaiki dalam task import agar scope tidak meluas dan baseline tetap jujur.

Audit schema tambahan:

```text
sqlite3 -readonly presensi.db 'PRAGMA integrity_check'
sqlite3 -readonly presensi.db 'PRAGMA foreign_key_check'
sqlite3 presensi.db ".backup ..."
```

Hasil: live integrity `ok`, foreign-key violation `0`, backup integrity `ok`.

## 10. Risiko Tersisa dan Gate Berikutnya

| Prioritas | Risiko/gap | Owner/gate |
| --- | --- | --- |
| blocker Phase 1 | Root create existing bukan transaction-owned dan dapat purge/provision | Phase 1 coordinator + rollback/no-side-effect tests |
| data integrity | Unique policy root global berbeda dari employee-number tenant contract | Ikuti constraint paling ketat; perubahan policy/schema memerlukan keputusan terpisah |
| security | Audit sanitizer dan restricted bulk-write permission belum cukup lengkap | Restricted sheets tetap deferred sampai Phase 8/9 hardening |
| reference | Department/organization-unit overlap dan master bank/payroll tidak tersedia | Jangan terbitkan header aktif sampai owner menyediakan contract/resolver |
| validation | Boolean `bool('no')` menjadi true dan phone/length validation belum canonical | Parser wajib normalize typed value; Phase 1 menambah root/phone validator |
| maintenance | Definisi helper Tab 6 bernama ganda di `app.py` | Task refactor terpisah setelah regression proof; bukan scope import Phase 0 |

Reviewer Phase 0: Codex self-audit; product decision create-only telah disetujui user.
Phase 1 mengubah runtime dan hanya dimulai setelah instruksi lanjutan pengguna.
