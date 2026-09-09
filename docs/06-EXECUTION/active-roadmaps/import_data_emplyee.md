---
title: Employee Import XLSX Create-Only Roadmap
document_type: execution
status: ACTIVE
module: employee
concern: employee-import-xlsx
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - services/employee/create_service.py
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - services/employee/import_buffer.py
  - services/employee/import_approval.py
  - migrations/20260822_employee_import_review_buffer.sql
  - migrations/20260824_employee_import_phase15.sql
  - tests/test_employee_import_review_buffer_phase1.py
  - tests/test_employee_import_phase1_create_coordinator.py
  - tests/test_employee_import_phase2_secure_parser.py
  - tests/test_employee_import_phase3_template_generator.py
  - tests/test_employee_import_phase12_forensic_audit.py
  - tests/test_employee_import_phase13_contract.py
  - tests/test_employee_import_phase14_generator_ux.py
  - tests/test_employee_import_phase15_parser_resilience.py
  - docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE13_FIELD_CONTRACT.md
  - docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE14_GENERATOR_UX.md
  - docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE15_PARSER_RESILIENCE.md
  - docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE12_FORENSIC_AUDIT.md
---

# Roadmap Import Data Employee via Template XLSX

> **Current contract amendment (2026-09-09):** the default download is template v5.
> Statements about v1-v4 below are phase history or compatibility behavior, not current
> download instructions. The canonical Employee module and runtime contract override
> stale phase narration.

Tanggal keputusan: 2026-08-12

Status: **Phase 12, Phase 15, and Phase 16 complete; Phase 13 copy review, Phase 14 partial
manual review, and Phase 17 manual editor evidence IN_REVIEW; Phase 18 local rehearsal complete but target UAT IN_REVIEW; external rollout HOLD until mandatory
gates complete**

Scope: Employee Master Data / Employee Data Tab 6

Mode import: **create-only**
Nama file dipertahankan sesuai keputusan pengguna: `import_data_emplyee.md`

## 1. Tujuan

Roadmap ini mengunci rancangan fitur import employee melalui file `.xlsx` yang
wajib berasal dari template yang diunduh dari aplikasi. Fitur ditujukan untuk
mempercepat pembuatan Employee Master Data tanpa membuat jalur domain paralel,
tanpa menimpa employee existing, tanpa membuat akun atau assignment secara diam-diam,
dan tanpa menghasilkan partial data yang sulit dipulihkan.

Target user flow:

```text
Daftar Employee
-> Unduh Template Import
-> Admin mengisi workbook
-> Upload workbook yang sama
-> Validasi dan preview tanpa persistence Employee
-> Perbaiki file jika ada blocker
-> Konfirmasi warning bila ada
-> Simpan kandidat pada review buffer tanpa mutation Employee
-> Admin filter, reject, menghapus seluruh batch buffer yang belum dipromosikan,
   atau menyetujui kandidat secara bulk
-> Revalidasi dan promote kandidat terpilih secara atomik per Employee
-> Tampilkan hasil dan audit trail
-> Employee baru muncul sebagai draft setelah reload
```

## 2. Keputusan yang Sudah Dikunci

Keputusan berikut bukan open question saat implementasi:

1. Import hanya `create-only`.
2. Import tidak mendukung update, overwrite, merge, upsert, atau revive employee
   yang pernah dihapus.
3. Workbook harus memakai contract resmi aplikasi. Pada jalur Review Buffer,
   ketidaksesuaian tenant manifest atau signature aplikasi diperlakukan sebagai warning
   agar kandidat tetap dapat ditinjau; seluruh data tetap diikat dan divalidasi ulang
   terhadap tenant session actor sebelum promotion. Jalur non-buffer tetap mewajibkan
   manifest/signature yang cocok.
4. Tenant selalu berasal dari session actor, tidak pernah dipercaya dari cell XLSX.
5. Semua employee hasil import dibuat sebagai Employee Master berstatus `draft`.
6. Import tidak membuat atau mengaktifkan `users`, password, invitation, assignment,
   deployment, shift, roster, work mode, attendance readiness, maupun payroll run.
7. Import tidak memanggil route create existing secara internal karena route tersebut
   memiliki side effect operational readiness.
8. Keputusan 2026-08-22 menggantikan commit batch langsung: validasi menghasilkan
   kandidat buffer, hanya kandidat `NEEDS_REVIEW` yang dapat disetujui, dan promotion
   bersifat atomic per kandidat agar kegagalan satu kandidat tidak membuat Employee
   parsial maupun menggagalkan kandidat terpilih lainnya.
9. Preview tidak boleh menulis Employee Master atau child records.
10. Commit wajib mengulang validasi yang dapat berubah akibat concurrency.
11. Dokumen/file employee tidak diambil dari path, URL, base64, atau embedded object
    di workbook. Upload dokumen tetap melalui Document Management setelah employee ada.
12. Field Assignment & Deployment bukan bagian import Employee Master.
13. Export daftar employee existing tetap fitur berbeda dari download template import.
14. Implementasi dilakukan bertahap dan setiap fase memiliki go/no-go gate.
15. Reject adalah status auditable, bukan hard delete langsung; retensi default buffer
    adalah 30 hari. Existing committed Employee tidak dipindahkan secara retroaktif.
16. Historical template v4 memakai `email` dan `phone` seperti Add Employee, menghapus kolom
    `personal_email` yang ambigu dari template baru, lalu menormalisasi kedua nama
    tersebut ke owner canonical sebelum validasi/persistence.
17. Field wajib v4 tidak boleh diganti placeholder. Workbook v1-v3 tetap diterima
    melalui compatibility path lama agar file signed yang sudah beredar tidak rusak.
18. Current default download adalah template v5 dengan optional all-or-nothing
    Organization Structure code triple. V1-v4 hanya compatibility untuk signed workbook
    existing.

Amendment 2026-08-22 supersedes references below that describe direct browser commit,
whole-batch all-or-nothing mutation, or preview-to-Employee promotion. Those passages
remain historical Phase 0–11 evidence. Current authority is validation -> review buffer
-> selected per-candidate atomic promotion.

## 3. Source of Truth dan Urutan Baca Wajib

Setiap agent yang mengerjakan fase roadmap ini wajib membaca ulang, bukan hanya
mengandalkan roadmap ini:

1. `AGENTS.md`
2. `DOCS_START_HERE.md`
3. `docs/00-CURRENT-APPLICATION-MAP.md`
4. `docs/00-CURRENT_STATE.md`
5. `docs/03-MODULE_STATUS.md`
6. `docs/05-MODULES/employee.md`
7. `docs/04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md`
8. `docs/04-DECISIONS/ADR-002-employee-identity-lifecycle-owner.md`
9. `docs/08-REFERENCE/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`
10. `docs/08-REFERENCE/employee/EMPLOYEE_FIELD_DICTIONARY.md`
11. `docs/08-REFERENCE/employee/EMPLOYEE_DATA_MAPPING.md`
12. `docs/08-REFERENCE/employee/EMPLOYEE_DEPENDENCY_MAP.md`
13. `docs/08-REFERENCE/employee/EMPLOYEE_PHASE13_TESTING_HARDENING.md`
14. `docs/08-REFERENCE/employee/EMPLOYEE_PHASE12_SEARCH_FILTER_EXPORT.md`
15. `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE0_AUDIT.md`
16. `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE1_DRAFT_CREATE.md`
17. `docs/90-ARCHIVE/legacy-documentation/hr/pkwt/PKWT_IMPORT_SPECIFICATION.md`
    hanya sebagai pembanding historis pola, bukan authority implementasi,
    bukan sebagai parser atau kontrak yang boleh disalin langsung.

Sebelum coding UI, agent juga wajib memeriksa:

- `templates/dashboard/base.html`
- `static/css/dashboard.css`
- `templates/dashboard/admin_employees.html`
- minimal satu flow admin upload/preview yang paling mendekati

Sebelum coding service/route, agent wajib memeriksa:

- `services/employee/core_service.py`
- `services/employee/validation.py`
- `services/employee/permissions.py`
- `repositories/employee/core_repository.py`
- route Employee admin aktif di `app.py`
- seluruh test `tests/test_employee_core7_phase*.py`

Jika implementasi runtime berbeda dari dokumen referensi, runtime, schema, migration,
dan tests menjadi authority; drift harus dicatat sebelum fase dilanjutkan. Fase harus berhenti pada audit dan
memperbarui decision record. Agent tidak boleh memilih salah satunya secara diam-diam.

## 4. Baseline Repository dan Temuan Risiko

### 4.1 Canonical Employee Data

Employee Data Tab 6 sudah menjadi klasifikasi aktif:

1. Personal
2. Employment
3. Education & Experience
4. Payroll & Finance
5. Legal & Compliance
6. Add On

`employees` tetap root compatibility record. Data terstruktur disimpan pada child
tables dan dimutasi melalui service Employee. Import harus menjadi adapter menuju
owner tersebut, bukan owner data baru.

### 4.2 Root Schema Masih Memiliki Compatibility Requirement

Root `employees` saat ini masih memiliki kolom `NOT NULL` untuk:

- `nik`
- `name`
- `email`
- `no_hp`
- `address`
- `gender`
- `status_nikah`

Karena itu versi pertama harus meminta field compatibility yang cukup untuk menulis
root dan child records secara konsisten. Roadmap ini tidak mengizinkan migration
destruktif hanya agar import menjadi lebih mudah.

### 4.3 Route Create Existing Memiliki Side Effect

Flow `POST /dashboard/admin/employees/create` saat ini dapat:

- membuat root employee;
- menyinkronkan Employee Data Tab 6;
- membuat atau memakai user employee;
- menghasilkan password awal;
- membuat assignment aktif;
- mengaktifkan operational scope.

Flow tersebut cocok untuk create interaktif existing, tetapi tidak aman dipakai
sebagai fungsi import bulk. Import membutuhkan canonical create coordinator yang:

- menerima satu koneksi/transaksi milik batch;
- tidak melakukan commit internal;
- tidak melakukan provisioning operasional;
- tidak menghasilkan credential;
- tidak memilih site default;
- tidak membersihkan atau menghapus identity existing;
- mengembalikan hasil/domain error terstruktur.

### 4.4 Identity Lintas Domain

`employees.id` dan `users.id` adalah dua identitas berbeda. Assignment memakai
`users.id`, sementara Employee Master memakai `employees.id`. Email masih menjadi
compatibility lookup untuk beberapa attendance, payroll, assignment, dan reporting
flow. Import tidak boleh menganggap pembuatan employee sama dengan pembuatan login.

### 4.5 Export Existing Bukan Template

Endpoint export XLSX existing hanya mengekspor directory ringkas. Endpoint tersebut
tidak boleh diubah maknanya menjadi template import. Nama aksi dan endpoint harus
tetap berbeda agar admin tidak salah memakai file.

Terminologi canonical untuk seluruh implementation dan UI:

```text
Unduh Template = workbook kosong/versioned untuk diisi lalu di-import
Export Data     = salinan data Employee existing untuk pelaporan/operasional
```

Roadmap ini memakai istilah **template download/generator**, bukan `template export`,
untuk menghindari kesan bahwa hasil export data boleh di-upload kembali. Tombol,
filename, help text, endpoint, audit action, dokumentasi, dan support instruction
wajib mempertahankan perbedaan tersebut.

### 4.6 Parser PKWT Bukan Komponen Reusable

Parser PKWT existing membaca ZIP/XML dan sheet pertama dengan mapping kolom hard-coded.
Parser itu belum memenuhi kebutuhan workbook multi-sheet, manifest signature,
formula rejection, resource limits, type normalization, serta complete validation.
Implementasi Employee Import tidak boleh menyalin parser tersebut.

## 5. Invariant Arsitektur

Invariant berikut harus memiliki regression test:

```text
Import XLSX
-> adapter parsing
-> normalized import contract
-> Employee import validation service
-> canonical Employee create coordinator
-> employees + Employee Data Tab 6 child tables
```

Larangan:

- route melakukan `INSERT INTO employees` langsung;
- parser memanggil database mutation;
- service import menduplikasi seluruh validator Employee;
- template memakai database row ID sebagai referensi user-facing;
- tenant, actor, audit fields, verification status, atau created timestamp dibaca
  dari workbook;
- import memanggil HTTP endpoint Employee per baris;
- import melakukan request internal ke aplikasinya sendiri;
- import membuat tabel master alternatif;
- import memasukkan `site_id`, `client_id`, `branch_id`, `assignment_id`, `shift_id`,
  roster, atau work mode ke Employee Master;
- import menganggap warning sebagai success tersembunyi;
- exception per baris ditelan lalu batch dilaporkan berhasil.

## 6. Scope Fitur

### 6.1 In Scope

- Download template XLSX versioned dan tenant-aware.
- Template multi-sheet untuk root, one-to-one, dan repeatable Employee Data Tab 6.
- Reference sheet yang dibangun dari master aktif tenant.
- Upload `.xlsx` ke private staging storage.
- Security preflight sebelum workbook diparse.
- Normalisasi, validation, preview, warning, blocker, dan error workbook.
- Create-only duplicate detection.
- Transactional commit all-or-nothing.
- Batch status, audit, retention, cleanup, retry preview, dan safe recovery.
- UI admin yang mengikuti `Calm Enterprise Dashboard`.
- Unit, integration, security, concurrency, regression, dan browser E2E test.

### 6.2 Explicitly Out of Scope

- Update/upsert/overwrite employee existing.
- Restore employee yang soft-deleted.
- Hard delete atau rollback dengan menghapus manual employee setelah commit sukses.
- Pembuatan login, invitation, password, atau credential.
- Assignment/deployment ke client, branch, project, atau site.
- Aktivasi employee untuk attendance.
- Import shift, roster, work mode, payroll run, salary transaction, atau attendance.
- Embedded documents, macro, image, signature, formula, dan hyperlink sebagai data.
- CSV, `.xls`, `.xlsm`, `.xlsb`, Google Sheet link, atau workbook pihak ketiga.
- Scheduled/background import besar pada release pertama.
- API publik untuk integrator eksternal.

## 7. Kontrak Status Employee Hasil Import

Semua hasil import versi pertama dikunci menjadi:

```text
employee_employments.employment_status = draft
employees.is_active = 0
employee_contracts.contract_status = draft
employee_contracts.is_active = 0
bank/compliance/document verification = unverified atau pending_verification
```

Workbook tidak menyediakan kolom untuk mengubah nilai sistem di atas. Nilai
`active`, `verified`, `approved`, atau assignment aktif dari workbook harus ditolak,
bukan dinormalisasi diam-diam.

Setelah import, admin melanjutkan review detail Employee, provisioning akun bila
diperlukan, dan Assignment & Deployment melalui flow canonical masing-masing.

## 8. Kontrak Workbook XLSX

### 8.1 Nama dan Manifest

Nama download yang direkomendasikan:

```text
employee_import_template_<tenant_slug>_v1_<YYYYMMDD>.xlsx
```

Workbook memiliki sheet `__Manifest` yang `veryHidden` dan berisi:

- `template_kind=employee_create_only`
- `template_version`
- `schema_contract_version`
- `tenant_id`
- `generated_at`
- `generated_by_user_id`
- `expires_at`
- `reference_snapshot_hash`
- `nonce`
- `signature`

`signature` adalah HMAC server-side atas seluruh metadata contract penting. Hidden
sheet bukan security boundary; signature tetap diverifikasi. Pada jalur non-buffer,
template tenant lain atau signature berubah adalah blocker. Pada jalur Review Buffer,
keduanya menjadi warning terukur: tenant dari workbook tidak pernah dipercaya,
kandidat selalu diikat ke tenant session actor, dan reference/domain data divalidasi
ulang terhadap tenant aktif. Template kedaluwarsa, contract/versi tidak didukung,
struktur rusak, tipe cell tidak aman, dan pelanggaran resource limit tetap blocker.

Template berlaku maksimal 30 hari. Jika reference snapshot berubah, validasi boleh
menampilkan `REFERENCE_SNAPSHOT_STALE` dan meminta download ulang apabila perubahan
tersebut membuat resolusi ambigu atau tidak valid.

### 8.2 Sheet Resmi

| Sheet | Cardinality | Fungsi |
| --- | --- | --- |
| `Instructions` | metadata | Cara isi, kode warna, format, larangan, contoh |
| `Employees` | satu per employee | Root, personal one-to-one, employment one-to-one |
| `Addresses` | banyak | Alamat registered/domicile/other |
| `Family_Members` | banyak | Anggota keluarga |
| `Emergency_Contacts` | banyak | Kontak darurat |
| `Contracts` | banyak | Draft riwayat/kontrak |
| `Educations` | banyak | Pendidikan |
| `Work_Experiences` | banyak | Pengalaman kerja |
| `Certifications` | banyak | Sertifikasi |
| `Bank_Accounts` | banyak | Rekening payroll |
| `Payroll_Finance` | maksimal satu | Profil pajak/payroll non-transaksional |
| `Legal_Compliance` | banyak | KTP, NPWP, BPJS, izin, dan compliance lain |
| `Additional_Profile` | maksimal satu | Ukuran, fisik, dan catatan tambahan |
| `Medical_Notes` | maksimal satu | Data medis restricted |
| `Skills` | banyak | Skill employee |
| `Languages` | banyak | Bahasa employee |
| `References` | metadata | Enum dan reference master tenant |
| `__Manifest` | metadata | Identitas dan signature template |

Nama sheet dan header bersifat contract. Rename, delete, duplicate header, tambahan
unknown header, merged header, atau pergeseran header adalah blocker. Urutan kolom
boleh dikunci pada v1 untuk menyederhanakan support dan error report.

### 8.3 Relasi Antar-Sheet

Semua sheet data memakai `employee_number` sebagai natural import key. Database
`employee_id` tidak pernah dicantumkan di template.

Aturan:

- satu `employee_number` tepat satu kali di `Employees`;
- child row harus menunjuk employee di sheet `Employees` pada workbook yang sama;
- orphan child row adalah blocker;
- employee number dibandingkan setelah trim dan normalisasi yang terdokumentasi;
- case sensitivity employee number harus mengikuti unique contract tenant;
- tidak ada child row yang boleh menunjuk employee existing karena mode create-only.

### 8.4 Stable Reference

Department, organization unit, position, job level, grade, supervisor, manager,
payroll group, salary structure, dan bank tidak boleh memakai raw database ID atau
free-text name sebagai authority.

Template memakai stable code/reference key dari sheet `References`, misalnya:

- `department_code`
- `organization_unit_code`
- `position_code`
- `job_level_code`
- `grade_code`
- `supervisor_employee_number`
- `manager_employee_number`
- `bank_code`
- `payroll_group_code`
- `salary_structure_code`

Jika suatu master belum memiliki stable tenant-scoped code yang tidak ambigu, field
tersebut tidak boleh diaktifkan dalam import sampai owner domain menyediakan resolver
canonical. Agent dilarang fallback ke pencocokan nama pertama.

Runtime update (template v5): `organization_unit_code`, `position_code`, dan
`job_level_code` adalah satu set opsional tetapi harus diisi lengkap bila digunakan.
Ketiganya diselesaikan hanya terhadap master Structure aktif pada tenant yang sama;
Position wajib berada pada Organization Unit dan Job Level yang dipilih. Import tidak
membuat master Structure. Operator membuat/memperbaiki Structure dahulu, lalu
mengunduh template fresh agar snapshot `References` tetap sesuai.

### 8.5 Format Cell

- Seluruh header menggunakan canonical `snake_case`.
- Tanggal ditulis `YYYY-MM-DD`.
- Tahun ditulis integer empat digit.
- Decimal menggunakan titik sebagai decimal separator pada kontrak normalized.
- Boolean memakai `yes/no` pada UI dan dinormalisasi menjadi boolean.
- Employee number, telepon, KTP, NPWP, BPJS, postal code, credential number, dan
  rekening diformat sebagai text untuk menjaga leading zero.
- Enum memakai stored value canonical, sementara komentar/dropdown dapat menampilkan
  label Bahasa Indonesia.
- Blank optional dinormalisasi menjadi `null`.
- Whitespace di-trim; perubahan hasil normalisasi yang material menjadi warning.
- Formula cell ditolak pada seluruh sheet data, meskipun memiliki cached value.
- Cell error, rich object, external link, comment sebagai sumber data, dan embedded
  object ditolak.

### 8.6 Data Validation dan Proteksi Template

Template generator wajib:

- memberi style berbeda pada required, optional, restricted, dan system-derived;
- freeze header;
- mengaktifkan filter;
- memberi komentar tipe/format/contoh pada header;
- memberi dropdown enum/reference yang cukup untuk jumlah reference aktual;
- melindungi Instructions, References, dan Manifest dari edit biasa;
- tidak mengandalkan Excel data validation sebagai backend security;
- menyediakan maksimal satu baris contoh yang diberi marker `EXAMPLE_ONLY=yes` dan
  pasti diabaikan parser;
- menjaga workbook usable pada desktop spreadsheet umum tanpa macro.

## 9. Field Matrix Template Versi 1

Matrix ini adalah kandidat contract input v1, bukan cerminan mentah semua kolom
database. Status final setiap field baru menjadi `supported` setelah Audit Phase 0
membuktikan owner service, storage, validator, permission, dan compatibility mapping.

Phase 0 telah selesai. Klasifikasi authoritative berada pada
`docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE0_AUDIT.md` Section 5. Bila kandidat pada bagian
ini berbeda dengan hasil audit (misalnya department/organization unit, bank, payroll
group, salary structure, restricted notes, atau medical), hasil audit berlaku dan
field tetap `deferred` sampai gate-nya dipenuhi.

### 9.1 `Employees`

Required untuk compatibility dan create draft:

- `employee_number`
- `full_name`
- `work_email`
- `primary_phone`
- `gender`
- `marital_status`

Optional personal:

- `preferred_name`
- `birth_place`
- `birth_date`
- `religion`
- `blood_type`
- `nationality`
- `personal_email`
- `secondary_phone`

Optional employment:

- `employment_type`
- `join_date`
- `probation_start_date`
- `probation_end_date`
- `permanent_date`
- `last_working_date`
- `exit_reason`
- `work_phone`
- `department_code`
- `organization_unit_code`
- `position_code`
- `job_level_code`
- `grade_code`
- `project_or_division_name`
- `supervisor_employee_number`
- `manager_employee_number`
- `reports_to_position_code`

System-derived dan tidak ada di template:

- `tenant_id`
- `employee_id`
- `employment_status`
- `employees.is_active`
- seluruh audit/soft-delete field

`employees.email` diisi dari `work_email`, `employees.nik` dari `employee_number`,
`employees.name` dari `full_name`, `employees.no_hp` dari `primary_phone`, dan
gender/marital di-dual-write melalui compatibility mapper yang sama dengan create
canonical. Root `address` diambil dari primary registered address.

### 9.2 `Addresses`

- `employee_number`
- `address_type`
- `address_line`
- `province`
- `city`
- `district`
- `subdistrict`
- `postal_code`
- `is_primary`
- `is_same_as_registered`

Setiap employee wajib memiliki tepat satu alamat `registered` primary pada v1 karena
root compatibility `employees.address` masih `NOT NULL`. Alamat kosong tidak boleh
diganti placeholder seperti `-` atau `N/A`.

### 9.3 `Family_Members`

- `employee_number`
- `relationship`
- `full_name`
- `gender`
- `birth_place`
- `birth_date`
- `birth_notes`
- `national_id_number`
- `phone_number`
- `is_dependent`
- `sort_order`
- `notes`

### 9.4 `Emergency_Contacts`

- `employee_number`
- `full_name`
- `relationship`
- `phone_number`
- `alternate_phone`
- `address`
- `priority_order`
- `is_primary`

### 9.5 `Contracts`

- `employee_number`
- `contract_number`
- `contract_type`
- `start_date`
- `end_date`
- `notes`

`contract_status=draft` dan `is_active=false` ditentukan server. `document_id` tidak
boleh berasal dari XLSX.

### 9.6 `Educations`

- `employee_number`
- `education_level`
- `institution_name`
- `major`
- `start_year`
- `graduation_year`
- `gpa`
- `certificate_number`
- `notes`
- `sort_order`

### 9.7 `Work_Experiences`

- `employee_number`
- `company_name`
- `position_name`
- `industry`
- `start_date`
- `end_date`
- `is_current`
- `job_description`
- `reason_for_leaving`
- `reference_contact`
- `sort_order`

### 9.8 `Certifications`

- `employee_number`
- `certification_name`
- `issuing_organization`
- `certificate_number`
- `issue_date`
- `expiry_date`
- `notes`
- `sort_order`

### 9.9 `Bank_Accounts`

- `employee_number`
- `bank_code`
- `bank_name_fallback`
- `bank_branch`
- `account_number`
- `account_holder_name`
- `is_primary`

Server menetapkan `verification_status=unverified`. `bank_name_fallback` hanya boleh
dipakai bila bank master memang belum tersedia dan policy tenant mengizinkan; fallback
harus menghasilkan warning, bukan membuat bank master baru.

### 9.10 `Payroll_Finance`

- `employee_number`
- `tax_status`
- `ptkp_status`
- `payroll_group_code`
- `salary_structure_code`
- `payment_method`
- `payroll_effective_date`
- `currency`

Nomor NPWP dan BPJS hanya memiliki satu input owner yaitu `Legal_Compliance` agar
tidak ada dua cell berbeda yang mengklaim nilai canonical. Service boleh melakukan
compatibility mirror ke personal/payroll profile setelah satu nilai tervalidasi.

### 9.11 `Legal_Compliance`

- `employee_number`
- `compliance_type`
- `document_number`
- `issued_date`
- `expiry_date`
- `issuing_authority`
- `notes`
- `notification_hook_key`

Server menetapkan status `pending_verification`. Satu employee tidak boleh memiliki
duplicate logical key `compliance_type + document_number` dalam batch. KTP/NPWP/BPJS
dari sheet ini menjadi input tunggal dan dimirror melalui compatibility mapper bila
runtime masih membutuhkannya.

### 9.12 `Additional_Profile`

- `employee_number`
- `shirt_size`
- `pants_size`
- `jacket_size`
- `shoe_size`
- `helmet_size`
- `height_cm`
- `weight_kg`
- `general_notes`
- `internal_hr_notes`
- `special_requirements`
- `hobbies`

### 9.13 `Medical_Notes`

- `employee_number`
- `allergy_notes`
- `medical_condition_notes`
- `medication_notes`
- `work_restriction_notes`
- `last_medical_check_date`
- `medical_clearance_status`

Sheet ini restricted dan hanya dapat di-commit oleh actor dengan permission sensitif.
Preview selalu memasking isi catatan medis.

### 9.14 `Skills`

- `employee_number`
- `skill_name`
- `skill_level`
- `notes`
- `sort_order`

### 9.15 `Languages`

- `employee_number`
- `language_name`
- `language_level`
- `notes`
- `sort_order`

### 9.16 Field Ditunda Sampai Owner/Storage Canonical Siap

Field berikut tetap bagian field dictionary, tetapi tidak boleh dipaksakan ke v1
sebelum audit menemukan service/storage contract yang konsisten:

- `profile_photo_document_id` dan semua `document_id`;
- `national_id_expiry_date` bila belum ada satu storage owner aktif;
- `family_card_number`;
- `mother_maiden_name`;
- `number_of_dependents` bila masih berbeda owner antara legacy/family/payroll;
- `division_id` dan `cost_center_id` bila reference owner belum tenant-safe;
- `work_location_id`/`work_location_code` sampai boundary dengan Assignment &
  Deployment dipastikan tidak ambigu;
- `salary_base` karena dimiliki domain Payroll dan restricted;
- seluruh metadata file/document (`storage_key`, filename, MIME, size, hash,
  antivirus, uploader, verifier);
- field Assignment & Deployment apa pun.

Audit Phase 0 harus menghasilkan tabel final `supported`, `derived`, `deferred`, atau
`forbidden`. Tidak ada field yang boleh hilang tanpa klasifikasi dan alasan.

## 10. UI/UX Admin

### 10.1 Ownership Halaman

Fitur berada di binder/list Employee karena hasil akhirnya menambah daftar Employee.
Form Create individual tetap flow independen.

Toolbar List Employee:

```text
Add Employee | Unduh Template Import | Import XLSX | Export Data
```

`Unduh Template Import` tidak boleh diberi label hanya `Export`. `Export Data`
existing tidak boleh dipindahkan ke dalam form import.

### 10.2 Import Workspace

Import adalah workflow beberapa tahap, sehingga bukan modal panjang. Gunakan page,
panel, atau binder child tab yang mengikuti pola repository:

1. `Upload File`
2. `Validation Result`
3. `Commit Result`

Modal hanya dipakai untuk konfirmasi commit singkat.

### 10.3 Preview

Preview wajib menampilkan:

- nama file dan hash pendek;
- versi template dan waktu berlaku;
- tenant tujuan;
- total employee dan child rows;
- jumlah ready, warning, dan blocker;
- ringkasan per sheet;
- tabel error dengan sheet, row, column, employee number, code, dan message;
- filter severity/sheet/employee;
- sensitive value dalam keadaan masked;
- link `Unduh Laporan Error`;
- tombol `Validasi Ulang` jika file belum berubah;
- tombol `Commit Import` hanya jika status batch `READY`.

Warning memerlukan checkbox konfirmasi yang jelas. Blocker tidak dapat dioverride.

### 10.4 State dan Accessibility

- Loading, empty, error, expired, stale, success, dan retry state wajib tersedia.
- Upload progress tidak boleh mengklaim commit selesai.
- Error terhubung ke input menggunakan accessible description.
- Focus dipindahkan ke summary setelah validation selesai.
- Tabel lebar memakai `.table-wrap` dan tetap usable pada mobile.
- Tombol ganda dicegah selama request berjalan.
- Reload dan hard refresh memulihkan state batch dari server.
- Browser back/forward tidak boleh melakukan commit ulang.
- Tidak ada inline style reusable atau visual system baru.

## 11. Full-Stack Traceability

```text
UI Unduh Template
-> GET template endpoint
-> route guard + module guard + tenant resolution
-> EmployeeImportTemplateService
-> tenant reference resolvers
-> signed XLSX response
-> high-severity audit

UI Upload
-> POST validate endpoint + CSRF
-> stream upload ke private staging
-> file preflight
-> manifest/signature verification
-> EmployeeImportParser
-> normalized workbook payload
-> EmployeeImportValidationService
-> canonical Employee validators + reference resolvers
-> batch metadata/error persistence
-> masked preview response

UI Commit
-> POST commit endpoint + CSRF + Idempotency-Key
-> permission/tenant/batch ownership check
-> hash verification + revalidation
-> EmployeeImportCommitService
-> canonical EmployeeCreateCoordinator pada satu DB transaction
-> root + child records + audit
-> batch COMMITTED
-> redirect/result UI
-> Employee list/detail reads canonical records after reload
```

## 12. Component Boundary

Target additive structure dapat mengikuti repository convention, misalnya:

```text
services/employee/import_template.py
services/employee/import_parser.py
services/employee/import_validation.py
services/employee/import_service.py
repositories/employee/import_repository.py
templates/dashboard/employees/import.html
static/js/employee_import.js
tests/test_employee_import_*.py
```

Nama final mengikuti pattern repository saat fase coding. Tanggung jawab:

- Template service: hanya membentuk workbook dan manifest.
- Parser: hanya file -> neutral typed rows; tidak mengakses DB.
- Validation service: normalisasi, domain validation, references, duplicate, preview.
- Commit service: state machine, transaction, idempotency, audit, cleanup scheduling.
- EmployeeCreateCoordinator: owner create root + Tab 6 menggunakan shared connection.
- Repository import: batch metadata dan error/result rows, selalu tenant-scoped.
- Route: auth/CSRF/HTTP mapping; tidak berisi business mutation.

## 13. Data Model Import Batch

Schema additive yang direkomendasikan:

### 13.1 `employee_import_batches`

- `id` opaque UUID/token, bukan sequential URL authority
- `tenant_id`
- `requested_by_user_id`
- `template_version`
- `schema_contract_version`
- `reference_snapshot_hash`
- `source_filename_sanitized`
- `source_file_sha256`
- `storage_key`
- `status`
- `total_employee_rows`
- `total_child_rows`
- `ready_count`
- `warning_count`
- `blocker_count`
- `idempotency_key_hash`
- `warning_acknowledged_at`
- `validated_at`
- `commit_started_at`
- `committed_at`
- `expires_at`
- `created_at`, `updated_at`
- `failure_code`, `failure_message_safe`

Unique constraints:

- idempotency key unik per tenant + actor + operation selama retention;
- file hash tidak otomatis unique karena admin boleh memvalidasi ulang file yang sama,
  tetapi commit sukses dengan hash yang sama harus menghasilkan duplicate-batch warning
  dan membutuhkan file baru/explicit operator review.

### 13.2 `employee_import_issues`

- `id`
- `batch_id`
- `sheet_name`
- `row_number`
- `column_name`
- `employee_number`
- `severity` (`WARNING`/`BLOCKER`)
- `code`
- `message_safe`
- `created_at`

Jangan menyimpan unrestricted raw cell value di issue table. Nilai restricted hanya
boleh disimpan masked atau fingerprint bila dibutuhkan untuk duplicate diagnosis.

### 13.3 `employee_import_created_records`

- `batch_id`
- `employee_id`
- `employee_number`
- `created_at`

Tabel ini untuk traceability, bukan compensation delete. Karena batch atomic, record
ini ditulis dalam transaksi yang sama dengan employee dan status `COMMITTED`.

### 13.4 File Staging

Raw workbook disimpan pada private, non-web-accessible storage dengan random key.
Nama file user tidak menjadi path. File tidak disimpan sebagai public static asset.
Default retention:

- invalid/expired: maksimal 24 jam;
- ready tetapi belum commit: sampai `expires_at`, maksimal 24 jam setelah validation;
- committed: hapus raw file sesegera mungkin setelah hasil dapat dibuktikan;
- batch metadata/audit: mengikuti retention audit tenant;
- error workbook: generate on demand dan tidak disimpan permanen bila tidak perlu.

Cleanup harus idempotent dan tenant-aware.

## 14. Batch State Machine

```text
UPLOADED
-> VALIDATING
-> INVALID | READY

READY
-> VALIDATING            (manual revalidate)
-> COMMITTING            (compare-and-set + commit token)
-> EXPIRED

COMMITTING
-> COMMITTED
-> FAILED_RETRYABLE
-> FAILED_FINAL

INVALID
-> EXPIRED

FAILED_RETRYABLE
-> READY                 (hanya setelah recovery check/revalidation)
-> EXPIRED
```

Aturan:

- `COMMITTED`, `FAILED_FINAL`, dan `EXPIRED` adalah terminal untuk mutation biasa.
- Commit hanya menerima `READY` yang belum expired.
- Dua request commit paralel: hanya satu boleh menang compare-and-set.
- Replay idempotency key mengembalikan hasil commit yang sama.
- Batch milik actor/tenant lain selalu `404` atau scoped denial sesuai contract,
  tanpa membocorkan keberadaan data.
- Stale `COMMITTING` tidak boleh otomatis dianggap gagal; recovery memeriksa status
  transaksi dan created-record evidence terlebih dahulu.

## 15. HTTP Contract

Endpoint yang direkomendasikan:

```text
GET  /dashboard/admin/employees/import
GET  /dashboard/admin/employees/import/template.xlsx
POST /dashboard/admin/employees/import/validate
GET  /dashboard/admin/employees/import/<batch_id>
POST /dashboard/admin/employees/import/<batch_id>/revalidate
GET  /dashboard/admin/employees/import/<batch_id>/errors.xlsx
POST /dashboard/admin/employees/import/<batch_id>/commit
```

Aturan HTTP:

- GET tidak boleh membuat atau mengubah Employee Master.
- POST wajib CSRF untuk browser session.
- Commit wajib `Idempotency-Key` dan explicit confirmation payload.
- Upload memakai multipart, streaming limit, dan server-side size enforcement.
- Response error API internal memakai stable error code; UI message diterjemahkan
  terpisah.
- Redirect setelah POST mengikuti Post/Redirect/Get agar refresh tidak replay.
- Endpoint mengikuti blueprint Employee admin existing, bukan blueprint baru yang
  menjadi domain owner paralel.

## 16. Permission dan Tenant Isolation

Baseline permission:

- membuka page/template/validate/commit core: `manage_employees_add` atau equivalent
  canonical permission yang sudah dipakai create Employee;
- melihat list/result batch: actor pembuat batch atau HR authority tenant yang
  secara eksplisit diberi permission;
- mengisi/meng-commit Payroll & Finance, Legal & Compliance, dan Medical Notes:
  membutuhkan permission restricted/sensitive tambahan;
- platform/support role tidak boleh import ke tenant melalui fallback biasa;
  support access harus memakai governed impersonation/support session dan audit.

Setiap query batch/reference/employee duplicate wajib memiliki `tenant_id` filter.
`tenant_id` dari manifest hanya dicocokkan dengan tenant actor; nilai target selalu
ditetapkan server dari actor scope.

Jika permission granularity existing belum cukup, Phase 1 harus menghasilkan proposal
permission additive dan default role mapping untuk persetujuan sebelum route dibuka.
Jangan menyelundupkan perubahan security model melalui helper lokal.

## 17. File Security Preflight

Sebelum parser workbook:

1. Pastikan extension tepat `.xlsx` dan MIME/ZIP signature sesuai.
2. Tolak file encrypted/password-protected.
3. Tolak `.xlsm`, macro/VBA, ActiveX, OLE object, embedded package, external link,
   data connection, dan unsupported relationship.
4. Validasi ZIP entry path untuk mencegah traversal.
5. Batasi jumlah ZIP entries, compressed size, total uncompressed size, per-entry
   size, dan compression ratio untuk mencegah zip bomb.
6. Batasi jumlah sheet, row, column, total non-empty cell, dan string length.
7. Parse dengan library XLSX terawat dalam mode read-only dan tanpa evaluasi formula.
8. Tolak formula pada data cell; jangan memakai cached formula result.
9. Batasi waktu parsing dan memory pada deployment target.
10. Jangan menulis isi restricted ke application log atau exception trace.

Limit awal yang harus dibuktikan melalui load test, bukan dianggap final:

- file maksimal 10 MB;
- maksimal 500 employee per batch;
- maksimal 2.500 child rows total;
- maksimal 100.000 non-empty cells;
- maksimal 18 sheet data/metadata sesuai contract;
- maksimal panjang cell text sesuai field contract, hard ceiling 10.000 karakter
  untuk mencegah abuse sebelum field-level validation.

Repository saat ini belum mendeklarasikan library XLSX lengkap. Phase dependency
harus memilih dan mem-pin library yang terawat serta menambahkan security regression.
Agent tidak boleh membangun parser OOXML general-purpose sendiri.

## 18. Validation Pipeline

Validation dijalankan berlapis dan menghasilkan stable code.

### 18.1 File/Template Validation

- `FILE_TYPE_UNSUPPORTED`
- `FILE_TOO_LARGE`
- `XLSX_CORRUPT`
- `XLSX_ENCRYPTED`
- `XLSX_UNSAFE_CONTENT`
- `XLSX_RESOURCE_LIMIT_EXCEEDED`
- `TEMPLATE_MANIFEST_MISSING`
- `TEMPLATE_SIGNATURE_INVALID`
- `TEMPLATE_TENANT_MISMATCH`
- `TEMPLATE_VERSION_UNSUPPORTED`
- `TEMPLATE_EXPIRED`
- `SHEET_MISSING`
- `SHEET_UNEXPECTED`
- `HEADER_MISMATCH`
- `FORMULA_NOT_ALLOWED`

### 18.2 Structural Validation

- `EMPLOYEE_ROW_EMPTY`
- `EMPLOYEE_NUMBER_DUPLICATE_IN_FILE`
- `CHILD_EMPLOYEE_NOT_FOUND_IN_FILE`
- `ONE_TO_ONE_DUPLICATE`
- `PRIMARY_ADDRESS_INVALID`
- `PRIMARY_EMERGENCY_DUPLICATE`
- `PRIMARY_BANK_DUPLICATE`
- `ACTIVE_CONTRACT_NOT_ALLOWED`
- `REFERENCE_CYCLE`
- `REFERENCE_SELF`

### 18.3 Field/Domain Validation

Reuse canonical validator untuk:

- required field;
- enum;
- email dan phone;
- date and date range;
- KTP/NPWP/BPJS policy;
- employee number;
- employment/contract rules;
- finance/legal/medical permission;
- repeatable child requirements;
- size/range/string length.

Error harus menunjuk sheet, row, column, code, dan message yang actionable.

### 18.4 Reference Validation

- reference code ada;
- aktif;
- berada pada tenant actor;
- kombinasi department/position/job level valid;
- supervisor/manager existing atau berada pada batch yang sama;
- tidak self-reference;
- tidak membentuk cycle pada hierarchy gabungan existing + batch;
- reference snapshot stale ditangani eksplisit.

### 18.5 Duplicate Validation

Blocker create-only:

- employee number sudah ada pada tenant, termasuk soft-deleted row;
- work email sudah ada pada employee tenant;
- work email bentrok dengan auth identity pada tenant aktif; cross-tenant auth records
  tidak memblokir pembuatan Employee Draft karena import tidak memprovision User;
- verified KTP/NPWP sudah dipakai employee tenant;
- duplicate employee number/email/KTP/NPWP dalam workbook;
- batch/hash yang sama sudah pernah committed;
- identity conflict yang terdeteksi oleh compatibility lookup.

Primary phone duplicate adalah warning atau blocker sesuai tenant policy yang sudah
ada; import tidak boleh membuat policy baru sendiri.

Duplicate check saat preview hanya advisory terhadap snapshot saat itu. Seluruh
constraint yang berubah harus diperiksa ulang di dalam commit transaction.

### 18.6 Warning

Contoh warning non-blocking:

- normalisasi whitespace/phone mengubah tampilan;
- KTP legacy tidak memenuhi panjang ideal tetapi policy mengizinkan;
- employee draft tidak memiliki emergency contact;
- compliance sudah expired;
- bank memakai allowed fallback name;
- template reference snapshot berubah tetapi seluruh key masih resolvable;
- tanggal lahir membutuhkan review usia kerja;
- contract date ada tetapi employee masih draft.

Warning tidak boleh mengubah nilai secara tersembunyi. Preview menunjukkan nilai
normalized yang aman dan commit mencatat warning acknowledgement.

## 19. Commit Algorithm

Commit v1 adalah synchronous dan all-or-nothing karena dibatasi maksimal 500 employee.
Algorithm:

1. Resolve actor, tenant, permission, module access, CSRF, dan idempotency key.
2. Load batch tenant-scoped; pastikan status `READY` dan belum expired.
3. Compare-and-set menjadi `COMMITTING` dengan claim token.
4. Buka satu database connection dan satu explicit transaction.
5. Baca ulang file private staging; verifikasi SHA-256 dan manifest signature.
6. Parse dan validasi ulang header, references, duplicate, permission, dan constraints.
7. Abort seluruh transaction jika satu blocker muncul.
8. Create seluruh root Employee draft melalui `EmployeeCreateCoordinator`.
9. Simpan map `employee_number -> employee_id` hanya di dalam operation context.
10. Create one-to-one dan repeatable child records melalui service canonical.
11. Resolve supervisor/manager dalam second pass setelah seluruh root ID tersedia.
12. Dual-write compatibility fields hanya melalui mapper yang diuji dan punya satu
    source input.
13. Tulis individual `employee_create` audit event yang sudah disanitasi.
14. Tulis batch audit summary dan `employee_import_created_records`.
15. Set batch `COMMITTED` dalam transaksi yang sama.
16. Commit database.
17. Hapus/queue cleanup raw file secara idempotent setelah commit.
18. Redirect ke result page; reload membaca hasil dari database.

Jika step 8-15 gagal, rollback penuh. Tidak ada employee atau child record dari batch
yang boleh tertinggal. File dan batch metadata dipertahankan cukup lama untuk safe
diagnosis tanpa mengekspos isi restricted.

`EmployeeCreateCoordinator` tidak boleh:

- commit/close connection milik caller;
- membuat user atau password;
- memanggil `_ensure_admin_employee_operational_ready`;
- memanggil `_purge_stale_employee_identity_for_tenant`;
- membuat assignment/site/client/branch;
- mengirim notifikasi employee;
- mengaktifkan root/status;
- menangkap database error lalu melanjutkan employee berikutnya.

## 20. Audit dan Observability

Event minimum:

- `EMPLOYEE_IMPORT_TEMPLATE_DOWNLOADED`
- `EMPLOYEE_IMPORT_UPLOADED`
- `EMPLOYEE_IMPORT_VALIDATED`
- `EMPLOYEE_IMPORT_VALIDATION_FAILED`
- `EMPLOYEE_IMPORT_COMMIT_STARTED`
- `EMPLOYEE_IMPORT_COMMITTED`
- `EMPLOYEE_IMPORT_COMMIT_FAILED`
- `EMPLOYEE_IMPORT_EXPIRED`
- `EMPLOYEE_IMPORT_STAGING_CLEANED`

Audit memuat:

- tenant, actor user/role, batch id;
- template/schema version;
- file hash, bukan raw content;
- row counts dan result counts;
- warning acknowledgement;
- created employee IDs/numbers pada traceability record;
- IP, user agent, timestamp, severity;
- failure code yang aman.

Audit/log tidak memuat full KTP, NPWP, BPJS, bank account, medical notes, alamat
lengkap, atau workbook payload. Metrics minimum:

- validation duration;
- commit duration;
- batch size;
- ready/warning/blocker count;
- failure rate per stable code;
- stale/expired batch count;
- cleanup backlog;
- database lock/timeout pada commit.

## 21. Error Workbook

`errors.xlsx` dibuat oleh aplikasi dan berisi:

- `Summary`;
- `Issues` dengan sheet/row/column/employee_number/severity/code/message;
- optional `Corrected_Guidance`, bukan salinan unrestricted raw row.

Aturan keamanan:

- restricted values dimasking;
- semua string yang dimulai `=`, `+`, `-`, atau `@` di-escape untuk mencegah
  spreadsheet formula injection;
- tidak ada hyperlink aktif dari input user;
- download memakai permission, tenant scope, private response, dan audit;
- error workbook bukan template valid untuk re-import. Admin memperbaiki source
  template asli.

## 22. Performance dan Concurrency

- Parsing/validation menggunakan read-only streaming workbook mode.
- Hindari query per cell dan N+1 per row; preload tenant references dan duplicate keys.
- Commit melakukan bulk lookup, tetapi mutation tetap melalui coordinator/service
  dengan audit yang konsisten.
- SQLite write lock diukur dengan 500 employee + 2.500 child rows.
- Jika transaction duration tidak memenuhi target, limit diturunkan. Jangan mengubah
  menjadi partial chunk commit tanpa keputusan arsitektur baru.
- Upload/validate request memiliki timeout dan resource limit.
- Double-click, two-tab commit, retry network, dan request replay diuji.
- Reference/duplicate race antara preview dan commit diuji.

Target awal yang harus dikalibrasi pada CI/perangkat deployment:

- template generation 95th percentile < 5 detik;
- validation 500 employee < 30 detik;
- commit 500 employee < 30 detik atau limit diturunkan;
- peak memory terukur dan tidak meningkat linear tanpa batas;
- kegagalan/timeout tidak meninggalkan Employee partial.

## 23. Roadmap Implementasi Bertahap

### 23.1 Legenda dan Aturan Status

Gunakan status berikut secara konsisten:

- `[ ]` belum dikerjakan atau belum memiliki evidence;
- `[-]` sedang dikerjakan, hanya boleh dipakai pada satu phase aktif;
- `[x]` selesai dan sudah memiliki evidence yang dicatat;
- `[!]` blocked, wajib disertai alasan, owner keputusan, dan langkah unblock.

Checkbox tidak boleh ditandai selesai hanya karena kode sudah ditulis. Item baru
boleh `[x]` setelah implementasi, test, dan bukti persistence/behavior yang relevan
tersedia. Jika Markdown renderer tidak menampilkan `[-]` atau `[!]` sebagai checkbox,
nilai tersebut tetap menjadi marker teks status yang sah.

Status roadmap saat dokumen ini dibuat:

- [x] Keputusan bisnis `create-only` disetujui.
- [x] Boundary awal, risk register, dan roadmap implementasi ditulis.
- [x] Phase 0 dimulai.
- [x] Phase 0 selesai dan contract Phase 1 dibekukan.
- [x] Implementasi runtime dimulai pada Phase 1.
- [x] Phase 1 selesai dan canonical draft create coordinator terbukti atomic.
- [x] Phase 2 selesai dan secure XLSX parser terbukti database-neutral.
- [x] Phase 3 selesai dan template resmi terbukti round-trip serta tenant-safe.
- [x] Phase 4 selesai dan validation/preview terbukti tenant-safe tanpa Employee mutation.
- [x] Phase 5 selesai dan core batch commit terbukti atomic, idempotent, draft-only.
- [x] Phase 6 selesai dan repeatable/hierarchy terbukti atomic serta tenant-safe.
- [x] Phase 7 selesai dan education/experience/certification terbukti atomic tanpa document ID/file.
- [x] Phase 8 selesai dan restricted Bank/Payroll Finance/Legal terbukti atomic, redacted, dan non-transaksional.
- [x] Phase 9–10 selesai lokal dan Phase 11 local controlled pilot mempunyai evidence.
- [!] External rollout Phase 11 ditahan sampai template/validator hardening selesai.
- [x] Phase 12 audit selesai; Phase 13–18 direncanakan untuk kelengkapan, usability, resilience,
      compatibility, security regression, dan tenant UAT.

### 23.2 Master Phase Tracker

- [x] **Phase 0 — Re-Audit dan Contract Freeze**
- [x] **Phase 1 — Canonical Draft Create Coordinator**
- [x] **Phase 2 — XLSX Dependency dan Secure Parser Foundation**
- [x] **Phase 3 — Template Generator v1**
- [x] **Phase 4 — Validation dan Preview Tanpa Commit**
- [x] **Phase 5 — Core Batch Commit**
- [x] **Phase 6 — Repeatable Personal dan Employment**
- [x] **Phase 7 — Education & Experience**
- [x] **Phase 8 — Payroll, Finance, Legal, dan Restricted Data**
- [x] **Phase 9 — Add On dan Medical**
- [x] **Phase 10 — UI/E2E dan Operational Hardening**
- [!] **Phase 11 — Controlled Rollout dan Handover (HOLD; external evidence required)**
- [x] **Phase 12 — Template and Validator Forensic Audit / Contract Freeze** — COMPLETE 2026-08-24
- [-] **Phase 13 — Field Completeness, Vocabulary, and Instruction Contract** — IN_REVIEW 2026-08-24
- [-] **Phase 14 — Template Generator Engineering and Workbook UX** — IN_REVIEW 2026-08-24
- [x] **Phase 15 — Parser/Validator Resilience and Error Taxonomy** — COMPLETE 2026-08-24
- [x] **Phase 16 — Actionable Error UX and Repair Guidance** — COMPLETE 2026-08-24
- [-] **Phase 17 — Compatibility, Security, Performance, and Regression Gate** — IN_REVIEW 2026-08-24
- [-] **Phase 18 — Tenant UAT and Controlled Release Resumption** — IN_REVIEW (local rehearsal complete; target UAT HOLD)

Phase berikutnya tidak boleh dimulai sebelum seluruh mandatory gate phase sebelumnya
`[x]`, kecuali dokumen ini mencatat dependency yang benar-benar independen, alasan
parallel work, dan konfirmasi bahwa tidak ada contract yang belum freeze. Phase 12–18
adalah hardening dependency yang ditemukan setelah Phase 11 local pilot; karena itu
work tersebut boleh berjalan sementara external rollout Phase 11 tetap HOLD. External
rollout tidak boleh dilanjutkan sebelum Phase 12–18 selesai.

Perbaikan handoff Employee -> Assignment dimiliki oleh
[Assignment and Deployment roadmap](assignment-deployment.md). Phase 12–17 template
dan validator boleh berjalan independen karena tetap berakhir pada exact Employee
Draft tanpa provisioning. Assignment Phase A–F sudah selesai lokal dan handoff
Import Review -> Draft -> explicit activation -> Assignment candidate terbukti.
Cross-module gate ini selesai, tetapi tidak menggantikan Phase 12–17 maupun target
tenant UAT/sign-off sebelum Phase 18 menyatakan external rollout siap.

### Phase 0 — Re-Audit dan Contract Freeze

Status: `[x] COMPLETE`

Tujuan: membuktikan kondisi codebase aktual dan membekukan contract sebelum ada
schema, dependency, UI, atau mutation baru.

Execution record: `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE0_AUDIT.md`.

Checklist pekerjaan:

- [x] Baca ulang seluruh source of truth pada Section 3.
- [x] Catat `git status` dan pisahkan perubahan user dari scope fase.
- [x] Trace create Employee existing dari UI, JavaScript, route, helper, service,
      repository, table, response, reload, hingga downstream.
- [x] Inventaris seluruh field Employee menjadi `supported`, `derived`, `deferred`,
      atau `forbidden`.
- [x] Petakan setiap supported field ke sheet, column, type, required rule, owner
      service, target table/column, sensitivity, dan validator.
- [x] Audit seluruh Employee service mutation dan cari commit/close connection atau
      side effect yang tidak kompatibel dengan batch transaction.
- [x] Audit root compatibility mapping untuk `nik`, `name`, `email`, `no_hp`,
      `address`, `gender`, `status_nikah`, dan `is_active`.
- [x] Audit unique constraints, indexes, foreign keys, soft-delete behavior, dan
      tenant columns pada root dan seluruh child table.
- [x] Audit konflik employee number, email, phone, KTP, NPWP, BPJS, dan soft-deleted
      identity menggunakan policy runtime aktual.
- [x] Audit stable reference codes dan resolver untuk department, organization unit,
      position, job level, grade, supervisor, manager, bank, payroll group, dan
      salary structure.
- [x] Tandai reference yang masih memakai nama ambigu sebagai `deferred`.
- [x] Audit permission, restricted field permission, module gate, role defaults,
      CSRF, tenant scope, dan support access.
- [x] Audit storage private, audit taxonomy, retention, dan cleanup pattern existing.
- [x] Audit create individual, Employee Data Tab 6, export, movement/rehire,
      assignment, attendance, payroll, dan Employee V2 downstream.
- [x] Jalankan dan catat baseline targeted/regression tests beserta pre-existing
      failure yang bukan scope import.
- [x] Buat backup database development sebelum schema additive pada phase berikutnya.
- [x] Tulis hasil audit sebagai execution record atau update bagian contract roadmap.

Mandatory gate:

- [x] Tidak ada field `supported` tanpa owner service, storage, validator, dan test
      plan.
- [x] Tidak ada reference supported yang memakai first-name match atau nama ambigu.
- [x] Root compatibility dan downstream identity mapping telah ditinjau.
- [x] Side effect create existing sudah teridentifikasi dan dilarang pada import.
- [x] Known failure memiliki evidence baseline dan tidak disalahklaim sebagai regresi
      baru.
- [x] Scope Phase 1 final dan tidak mengandung parser/template/UI.

Evidence penyelesaian:

- [x] Tanggal selesai, commit/branch, file audit, command test, hasil test, risiko
      tersisa, dan reviewer dicatat pada Section 23.3.

### Phase 1 — Canonical Draft Create Coordinator

Status: `[x] COMPLETE`

Execution record: `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE1_DRAFT_CREATE.md`.

Tujuan: menyediakan satu owner create Employee draft yang atomic, tenant-safe, dapat
memakai caller-owned transaction, dan bebas provisioning operasional.

Checklist pekerjaan:

- [x] Rancang normalized draft-create command hasil contract Phase 0.
- [x] Implementasikan `EmployeeCreateCoordinator` pada boundary service canonical.
- [x] Pastikan coordinator menerima connection/transaction milik caller.
- [x] Pastikan coordinator tidak melakukan commit, rollback, atau close sendiri.
- [x] Implementasikan root Employee draft create dengan tenant dari actor.
- [x] Implementasikan Personal one-to-one melalui validator/service canonical.
- [x] Implementasikan tepat satu primary registered Address.
- [x] Implementasikan Employment one-to-one dengan status server-forced `draft`.
- [x] Implementasikan compatibility dual-write mapper dengan satu source per nilai.
- [x] Implementasikan structured domain error tanpa raw restricted value.
- [x] Implementasikan tenant-scoped duplicate/conflict guard.
- [x] Pastikan soft-deleted identity ditolak, bukan dipurge atau direvive.
- [x] Tambahkan audit create yang disanitasi dan transaction-aware.
- [x] Adaptasikan create individual hanya jika diperlukan dan terbukti tidak mengubah
      behavior existing; jika tidak, biarkan flow existing tetap stabil.
- [x] Tambahkan failure injection pada setiap tahap root/personal/address/employment.
- [x] Tambahkan test eksplisit bahwa user, password, invitation, assignment, site,
      attendance readiness, payroll, dan notification tidak dibuat.

Mandatory gate:

- [x] Forced failure pada setiap mutation step menghasilkan rollback penuh.
- [x] Employee hasil coordinator selalu `employees.is_active=0` dan employment
      `draft`.
- [x] Create individual existing dan response/redirect existing tidak rusak.
- [x] List/detail setelah reload menampilkan root dan Tab 6 yang konsisten.
- [x] Jumlah users, assignments, attendance, payroll, dan notifications tidak berubah.
- [x] Cross-tenant dan permission negative tests lulus.

Evidence penyelesaian:

- [x] File berubah, migration bila ada, command test, hasil test, transaction evidence,
      risiko tersisa, dan reviewer dicatat pada Section 23.3.

### Phase 2 — XLSX Dependency dan Secure Parser Foundation

Status: `[x] COMPLETE`

Execution record:
`docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE2_SECURE_PARSER.md`.

Tujuan: menghasilkan parser netral dan aman yang tidak mengetahui database atau
business mutation.

Checklist pekerjaan:

- [x] Evaluasi library XLSX terawat yang mendukung read-only parsing dan workbook
      generation tanpa macro.
- [x] Catat dependency/security decision dan pin versi library.
- [x] Tambahkan upload/ZIP preflight dengan MIME, signature, extension, dan encrypted
      workbook detection.
- [x] Tolak macro/VBA, ActiveX, OLE, embedded package, external link, data connection,
      unsupported relationship, dan formula cell.
- [x] Lindungi ZIP traversal, entry count, compressed/uncompressed size, compression
      ratio, sheet/row/column/cell/string limits.
- [x] Implementasikan typed neutral parser per exact sheet/header contract.
- [x] Implementasikan manifest reader dan HMAC verifier tanpa DB mutation.
- [x] Implementasikan safe cell normalization tanpa formula evaluation.
- [x] Buat corpus valid, corrupt, encrypted, tampered, formula, macro, external-link,
      zip-bomb-like, malformed XML, oversized, dan Unicode edge case.
- [x] Tambahkan fuzz/property test yang proporsional terhadap parser boundary.
- [x] Ukur parsing time dan peak memory pada maximum fixture.

Mandatory gate:

- [x] Parser tidak mengimpor repository/service/database module.
- [x] Parser valid menghasilkan deterministic neutral payload.
- [x] Unsafe workbook ditolak sebelum domain validation.
- [x] Tidak ada raw restricted cell di log/error trace.
- [x] Limit waktu dan memory memiliki evidence dan nilai final terdokumentasi.
- [x] Dependency scan/review tidak memiliki blocker yang belum ditangani.

Evidence penyelesaian:

- [x] Dependency, fixtures, security tests, benchmark, command/result, risiko tersisa,
      dan reviewer dicatat pada Section 23.3.

### Phase 3 — Template Generator v1

Status: `[x] COMPLETE`

Execution record:
`docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE3_TEMPLATE_GENERATOR.md`.

Tujuan: menghasilkan satu-satunya workbook yang diterima import v1.

Checklist pekerjaan:

- [x] Implementasikan template service terpisah dari export directory existing.
- [x] Implementasikan seluruh sheet resmi sesuai contract Phase 0.
- [x] Implementasikan Instructions, References, dan `__Manifest` veryHidden.
- [x] Implementasikan tenant/schema/template version, nonce, expiry, reference hash,
      dan HMAC signature.
- [x] Isi References hanya dari resolver tenant-scoped dan active records.
- [x] Implementasikan required/optional/restricted style, freeze header, filter,
      comments, dropdown, protection, dan text/date formats.
- [x] Pastikan leading zero pada identity, phone, postal code, dan rekening bertahan.
- [x] Implementasikan safe filename dan Content-Disposition.
- [x] Tambahkan permission/module/tenant guard pada endpoint download.
- [x] Tambahkan high-severity template download audit tanpa restricted payload.
- [x] Tambahkan golden contract test dan round-trip melalui parser Phase 2.
- [x] Verifikasi workbook pada spreadsheet desktop yang menjadi support target.

Mandatory gate:

- [x] Template hasil aplikasi dapat dibuka dan diparse kembali secara deterministic.
- [x] Template tenant lain, expired, tampered, dan unsupported version ditolak.
- [x] Unknown/renamed/missing sheet atau header ditolak.
- [x] Tidak ada restricted tenant data yang bocor tanpa permission.
- [x] Export Data existing tetap menghasilkan behavior dan file yang sama.

Evidence penyelesaian:

- [x] Sample/golden hash, screenshots/manual compatibility, test command/result,
      audit evidence, risiko tersisa, dan reviewer dicatat pada Section 23.3.

### Phase 4 — Validation dan Preview Tanpa Commit

Status: `[x] COMPLETE`

Tujuan: menyediakan upload, staging, validation, dan preview yang secara arsitektur
tidak dapat membuat Employee.

Checklist pekerjaan:

- [x] Tambahkan additive schema `employee_import_batches`.
- [x] Tambahkan additive schema `employee_import_issues` dan index tenant/batch/status.
- [x] Implementasikan opaque batch ID dan tenant/actor-scoped repository.
- [x] Implementasikan private staging dengan random storage key dan safe filename.
- [x] Implementasikan upload streaming limit, CSRF, permission, dan module guard.
- [x] Implementasikan batch state `UPLOADED -> VALIDATING -> INVALID|READY`.
- [x] Implementasikan structural, field, reference, duplicate, hierarchy, dan
      permission validation pipeline.
- [x] Reuse canonical Employee validators; catat setiap gap validator yang perlu
      additive fix.
- [x] Implementasikan stable error code dan location per sheet/row/column.
- [x] Implementasikan masking preview dan safe error persistence.
- [x] Implementasikan summary/filter/pagination issue tanpa N+1 query.
- [x] Implementasikan error workbook dengan formula-injection escaping.
- [x] Implementasikan expiry dan cleanup idempotent tenant-aware.
- [x] Implementasikan PRG/reload recovery pada preview state.
- [x] Tambahkan invariant test bahwa validate valid/invalid tidak menulis root atau
      child Employee.

Mandatory gate:

- [x] Preview valid maupun invalid tidak mengubah jumlah Employee/child/domain lain.
- [x] Seluruh issue memiliki stable code, lokasi, dan actionable safe message.
- [x] Cross-tenant batch, file, reference, dan error report denial lulus.
- [x] Restricted sheet tanpa permission menjadi blocker.
- [x] Refresh/hard refresh memulihkan state batch yang sama.
- [x] Expired batch dan cleanup tidak menghapus file/batch tenant lain.

Evidence penyelesaian:

- [x] Migration/schema, UI state evidence, test command/result, no-mutation row count,
      cleanup evidence, risiko tersisa, dan reviewer dicatat pada Section 23.3.

### Phase 5 — Core Batch Commit

Status: `[x] COMPLETE`

Scope awal yang wajib tetap sempit:

- [x] `Employees` root/one-to-one fields yang berstatus supported.
- [x] Required primary registered `Addresses`.
- [x] Personal dan Employment one-to-one.
- [x] Status draft only.

Checklist pekerjaan:

- [x] Implementasikan remaining batch states dan compare-and-set claim token.
- [x] Implementasikan commit endpoint dengan CSRF, explicit confirmation, warning
      acknowledgement, dan `Idempotency-Key`.
- [x] Verifikasi ulang actor, tenant, permission, batch owner, expiry, file hash,
      manifest, references, dan duplicates sebelum mutation.
- [x] Buka satu connection dan satu explicit transaction untuk seluruh batch.
- [x] Panggil coordinator Phase 1 untuk setiap normalized Employee.
- [x] Simpan batch-to-created-record traceability dalam transaksi yang sama.
- [x] Tulis individual sanitized create audit dan batch summary audit.
- [x] Set `COMMITTED` dalam transaksi yang sama dengan seluruh Employee.
- [x] Implementasikan replay response yang mengembalikan hasil commit sama.
- [x] Implementasikan FAILED_RETRYABLE/FAILED_FINAL dan safe recovery check.
- [x] Implementasikan result page dan reload-safe PRG flow.
- [x] Cleanup raw file sesudah commit secara idempotent.
- [x] Tambahkan concurrency test double-click, two tabs, retry, dan stale preview.
- [x] Tambahkan failure injection pada employee pertama, tengah, terakhir, child,
      audit, dan batch finalization.

Mandatory gate:

- [x] Duplicate/race/double-submit tidak membuat Employee ganda.
- [x] Failure pada baris/step mana pun rollback seluruh Employee, child, traceability,
      audit mutation, dan status commit terkait.
- [x] Tidak ada login, password, invitation, assignment, active status, attendance,
      payroll, atau notification baru.
- [x] Seluruh Employee hasil import berstatus draft setelah reload.
- [x] Result count, created-record trace, list, dan detail konsisten setelah reload.
- [x] Cross-tenant/permission/idempotency negative tests lulus.

Evidence penyelesaian:

- [x] Transaction/concurrency evidence, before/after row counts, audit evidence, test
      command/result, risiko tersisa, dan reviewer dicatat pada Section 23.3.

### Phase 6 — Repeatable Personal dan Employment

Status: `[x] COMPLETE`

Checklist pekerjaan:

- [x] Tambahkan parser/validator/commit Family Members.
- [x] Tambahkan parser/validator/commit Emergency Contacts.
- [x] Enforcement tepat maksimal satu primary emergency contact.
- [x] Tambahkan parser/validator/commit Contracts dengan server-forced draft/inactive.
- [x] Tambahkan contract date range dan duplicate logical row validation.
- [x] Tambahkan supervisor/manager existing reference resolver.
- [x] Tambahkan supervisor/manager intra-batch second-pass resolution.
- [x] Tambahkan self-reference dan combined existing+batch cycle detection.
- [x] Tambahkan rollback, tenant isolation, audit, reload, dan no-side-effect tests
      untuk setiap subdomain.

Mandatory gate:

- [x] Seluruh owner service subdomain lulus targeted regression.
- [x] Tidak ada child orphan atau duplicate primary.
- [x] Kontrak selalu draft/inactive dan tidak memicu PKWT lifecycle.
- [x] Hierarchy reference tidak dapat lintas tenant, self, atau cycle.
- [x] Failure repeatable row terakhir rollback seluruh batch.

Evidence penyelesaian:

- [x] Subdomain/file/test/result/row count/risiko/reviewer dicatat pada Section 23.3.

### Phase 7 — Education & Experience

Status: `[x] COMPLETE`

Checklist pekerjaan:

- [x] Tambahkan parser/validator/commit Educations tanpa document ID.
- [x] Tambahkan parser/validator/commit Work Experiences tanpa document ID.
- [x] Tambahkan parser/validator/commit Certifications tanpa document ID.
- [x] Validasi required fields, year/date ranges, GPA, current employment, expiry,
      sort order, dan duplicate logical rows.
- [x] Tambahkan tenant, rollback, audit, masking, reload, dan error-location tests.

Mandatory gate:

- [x] Education & Experience service regression lulus.
- [x] Tidak ada document record/file yang dibuat.
- [x] Repeatable order konsisten setelah reload.
- [x] Invalid row pada sheet mana pun rollback seluruh batch.

Evidence penyelesaian:

- [x] File/test/result/row count/risiko/reviewer dicatat pada Section 23.3.

### Phase 8 — Payroll, Finance, Legal, dan Restricted Data

Status: `[x] COMPLETE`

Checklist pekerjaan:

- [x] Finalisasi dan setujui restricted permission matrix.
- [x] Tambahkan parser/validator/commit Bank Accounts.
- [x] Tambahkan parser/validator/commit Payroll Finance non-transaksional.
- [x] Tambahkan parser/validator/commit Legal Compliance.
- [x] Terapkan one-source rule KTP/NPWP/BPJS dari Legal Compliance.
- [x] Terapkan compatibility mirror tanpa conflicting input cell.
- [x] Enforcement tepat maksimal satu primary bank account.
- [x] Server menetapkan bank `unverified` dan compliance `pending_verification`.
- [x] Mask account/KTP/NPWP/BPJS pada preview, issue, audit, result, dan error workbook.
- [x] Tolak salary/base pay, payroll transaction, active payroll, dan document ID.
- [x] Tambahkan permission, tenant, duplicate, rollback, audit-redaction, reload,
      Payroll regression, dan sensitive export tests.

Mandatory gate:

- [x] Restricted permission dan default role behavior disetujui.
- [x] Unauthorized actor tidak dapat validate/preview/commit restricted sheets.
- [x] Audit/log/error tidak menyimpan full restricted value.
- [x] Tidak ada payroll run, salary transaction, atau verification activation.
- [x] Payroll dan Legal/Finance existing regression lulus.
- [x] Failure restricted row terakhir rollback seluruh batch.

Evidence penyelesaian:

- [x] Security review, redaction evidence, file/test/result/risiko/reviewer dicatat
      pada Section 23.3.

### Phase 9 — Add On dan Medical

Status: `[x] COMPLETE`

Checklist pekerjaan:

- [x] Finalisasi permission dan retention Medical Notes.
- [x] Tambahkan parser/validator/commit Additional Profile.
- [x] Tambahkan parser/validator/commit Skills.
- [x] Tambahkan parser/validator/commit Languages.
- [x] Tambahkan parser/validator/commit Medical Notes.
- [x] Mask Medical Notes pada preview, issues, result, audit, dan error workbook.
- [x] Validasi size/range/enum/repeatable order/duplicate logical rows.
- [x] Tolak document/file input pada seluruh Add On sheet.
- [x] Tambahkan permission, tenant, retention, rollback, audit-redaction, reload,
      dan service regression tests.

Mandatory gate:

- [x] Unauthorized actor tidak dapat melihat atau commit Medical Notes.
- [x] Raw medical content tidak masuk log/audit/issue table.
- [x] Tidak ada document record/file yang dibuat.
- [x] Add On/Medical existing regression lulus.
- [x] Failure row terakhir rollback seluruh batch.

Evidence penyelesaian:

- [x] Privacy review, file/test/result/risiko/reviewer dicatat pada Section 23.3.

### Phase 10 — UI/E2E dan Operational Hardening

Status: `[x] COMPLETE`

Checklist pekerjaan:

- [x] Implementasikan action toolbar List Employee tanpa mencampur Create/filter.
- [x] Implementasikan upload, validation result, commit confirmation, dan result
      workspace memakai komponen dashboard existing.
- [x] Implementasikan loading, empty, invalid, warning, ready, committing, success,
      failed, expired, stale, cleanup, dan retry states.
- [x] Implementasikan issue filter/pagination dan responsive `.table-wrap`.
- [x] Verifikasi light/dark theme, desktop, tablet, mobile, overflow, focus, keyboard,
      labels, live status, dan accessible error summary.
- [x] Pastikan tidak ada duplicate script initialization setelah reload/navigation.
- [x] Jalankan browser E2E download -> fill fixture -> upload -> preview -> commit ->
      reload -> detail.
- [x] Jalankan browser E2E blocker, warning acknowledgement, back/forward,
      double-click, two-tab, network retry, expired batch, dan cross-tenant denial.
- [x] Jalankan load test 25/100/500 employee dan calibrated child rows.
- [x] Ukur SQLite lock, transaction duration, validation duration, dan peak memory.
- [x] Kalibrasi hard limit berdasarkan evidence tanpa mengubah atomicity.
- [x] Tulis operator runbook untuk cleanup, stale COMMITTING, kill switch, audit lookup,
      dan safe incident response.

Mandatory gate:

- [x] Browser E2E membuktikan persistence setelah reload.
- [x] Back/forward/retry tidak replay commit.
- [x] Mobile dan accessibility tidak memiliki blocker.
- [x] Maximum supported batch memenuhi target atau hard limit sudah diturunkan.
- [x] Full relevant regression dan Jinja integrity lulus.
- [x] Operator dapat menjalankan cleanup/recovery dari runbook.

Evidence penyelesaian:

- [x] Screenshot/video/log E2E, accessibility result, benchmark, command/result,
      final limits, risiko tersisa, dan reviewer dicatat pada Section 23.3.

### Phase 11 — Controlled Rollout dan Handover

Status: `[!] LOCAL GATES COMPLETE; EXTERNAL ROLLOUT HOLD PENDING PHASE 12–18`

Checklist pekerjaan:

- [x] Tambahkan feature flag `employee_import_xlsx_create_only` default off.
- [x] Pindahkan entitlement tenant dari allowlist environment ke toggle database
      package-independent di Owner Console Tool Builder, default off per tenant,
      dengan audit perubahan dan global emergency switch tetap terpisah.
- [x] Verifikasi kill switch menutup template/upload/commit baru tetapi history tetap
      dapat dibaca authority.
- [x] Enable pada internal development tenant `19` melalui toggle Fitur Independen;
      staging dan production tetap belum diaktifkan.
- [x] Jalankan pilot non-production maksimal 25 employee pada tenant disposable lokal
      dan development tenant nyata `19`.
- [x] Review audit, metrics, cleanup, error rate, idempotent replay, kill switch, dan
      no-side-effect untuk development tenant `19` sudah lulus.
- [!] Enable staging/demo menunggu Phase 12–18, target environment, credentials, dan
      change window.
- [!] Rehearsal backup/restore SQLite disposable sudah lulus; mekanisme backup native
      environment target belum dijalankan.
- [!] Pilot production menunggu Phase 12–18, target, approval change window, dan
      sign-off authority.
- [x] Pertahankan limit Phase 10; tidak ada kenaikan limit tanpa evidence target baru.
- [x] Dokumentasikan handover, deployment, rollback, recovery, retention, feature flag,
      known limitations, dan ownership operasional.
- [x] Update roadmap status, execution record, dan canonical docs; repository tidak
      memiliki changelog aktif terpisah.

Mandatory go-live gate:

- [!] Phase 0-10 lengkap; Definition of Done rollout masih menunggu evidence eksternal.
- [!] Kill switch dan restore SQLite lokal lulus; restore native target belum terbukti.
- [x] Audit/metrics/alerts lokal tersedia untuk operator.
- [!] Tidak ada blocker pada evidence lokal; target environment belum diverifikasi.
- [!] Product/HR authority belum memberi sign-off eksplisit atas create-only, draft-only, dan no-provisioning
      behavior.
- [!] Known limitations terdokumentasi; incident owner target belum ditetapkan.

Evidence penyelesaian:

- [!] Evidence lokal dicatat; rollout tenant nyata, sign-off, dan evidence environment
      masih diperlukan. Rollout tenant/tanggal/batch size, rehearsal result, metrics,
      sign-off, risiko
      residual, dan link handover dicatat pada Section 23.3.

Go-live hanya setelah seluruh gate mandatory hijau. Fase tidak boleh digabung hanya
untuk mempercepat delivery jika evidence belum tersedia.

### Phase 12 — Template and Validator Forensic Audit / Contract Freeze

Status: `[x] COMPLETE — 2026-08-24`

Tujuan: membuktikan seluruh sumber false rejection dan ambiguity dari generator,
workbook yang telah diisi, parser, validator, reference resolution, serta UI issue
sebelum behavior diubah. Phase ini documentation/test-fixture first dan tidak
melakukan mutation Employee.

Checklist audit:

- [x] Trace penuh `Unduh Template -> generator -> XLSX -> spreadsheet editor ->
      upload -> parser -> validator -> issue report -> Review Buffer`.
- [x] Audit workbook hasil generator langsung dan workbook setelah round-trip editor,
      tanpa menganggap file dapat dibuka sebagai bukti bahwa file importable.
- [x] Reproduksi temuan workbook operasional: worksheet dimension hilang, blank styled
      rows/cells termaterialisasi, parser menerima `max_row/max_column=None`, lalu
      false reject terjadi sebelum domain validation.
- [x] Buat fixture sintetis yang mereproduksi struktur temuan tanpa menyalin nama,
      email, telepon, bank, legal, medical, atau PII user ke repository.
- [x] Catat baseline physical row/cell, effective row/cell, ZIP size, XML size,
      parse duration, memory, error code, dan UI message.
- [x] Inventaris semua sheet/header v1–v4 dan klasifikasikan `supported`, `required`,
      `optional`, `system-derived`, `restricted`, `deferred`, dan `forbidden`.
- [x] Cross-check setiap supported field terhadap Add Employee, Employee Detail/Edit,
      canonical service, table/column, validator, permission, masking, dan commit owner.
- [x] Audit kolom yang namanya mirip tetapi owner/maknanya berbeda, termasuk contact,
      employment, legal, finance, organization, dan Assignment/Deployment fields.
- [x] Audit example row, partial row, blank row, copied formula, leading zero, locale
      date/decimal, boolean, dropdown/reference, dan paste-from-web behavior.
- [x] Audit terminology UI, endpoint, filename, audit action, docs, dan help text agar
      `Unduh Template` tidak pernah disamakan dengan `Export Data`.
- [x] Bekukan principle `formatting-tolerant, data-strict, security-strict`: noise
      kosmetik yang aman boleh dinormalisasi; nilai bisnis tidak boleh diperbaiki
      diam-diam.
- [x] Tetapkan daftar behavior yang auto-normalized, warning-only, row blocker, batch
      blocker, dan security blocker.
- [x] Laporkan documentation drift antara generator/parser/test/runtime sebelum coding.

Mandatory gate Phase 12:

- [x] Synthetic fixture mereproduksi false rejection secara deterministik.
- [x] Tidak ada PII atau workbook user yang masuk Git, log, screenshot, atau fixture.
- [x] Field/owner/validator matrix tidak memiliki status `UNKNOWN` untuk kolom aktif.
- [x] Istilah `Template Download` dan `Employee Export` mempunyai contract terpisah.
- [x] Security limit yang akan dipertahankan dan noise yang boleh diabaikan sudah freeze.
- [x] Scope Phase 13–18 dan non-scope disetujui tanpa mengubah create-only/draft-only.

Evidence penyelesaian:

- [x] Tambahkan reference audit khusus Phase 12, synthetic fixtures, command/result,
      baseline metrics, drift list, keputusan contract, reviewer, dan risiko tersisa.

### Phase 13 — Field Completeness, Vocabulary, and Instruction Contract

Status: `[-] IN_REVIEW — 2026-08-24`

Tujuan: membuat template lengkap, mudah dipahami, tidak menyesatkan, dan memiliki satu
makna untuk setiap kolom sebelum generator/validator diubah.

Checklist contract dan kelengkapan:

- [x] Bandingkan field template dengan Add Employee field-by-field; perbedaan wajib
      mempunyai alasan canonical, bukan karena field terlupa atau nama legacy.
- [x] Pastikan satu data concept hanya memiliki satu workbook owner; jangan hadirkan
      dua kolom email/telepon/legal identifier yang membuat operator memilih secara
      ambigu.
- [x] Pastikan field Employee tidak menyerap Client, Site, Branch, Assignment,
      Deployment, Shift, Roster, Attendance, Payroll run, atau status operasional.
- [x] Pastikan required template sama dengan required create/commit contract, termasuk
      conditional requirement yang benar-benar dapat dijelaskan kepada operator.
- [x] Definisikan header canonical, label Bahasa Indonesia, deskripsi, format, panjang,
      contoh valid, allowed values, sensitivity, dan corrective action setiap kolom.
- [x] Definisikan sheet purpose, cardinality, parent key, duplicate rule, ordering,
      permission, serta kapan sheet boleh seluruhnya kosong.
- [x] Instruksi wajib menjelaskan `employee_number` sebagai parent key semua child
      sheet dan melarang penggunaan database ID.
- [x] Instruksi wajib membedakan: kosongkan seluruh row yang tidak dipakai, jangan
      membuat partial row, jangan rename/reorder sheet/header, dan jangan paste formula.
- [x] Instruksi wajib menjelaskan preservation leading zero untuk NIP, telepon,
      KTP/NPWP/BPJS, postal code, certificate, dan rekening.
- [x] Gunakan contoh sintetis tunggal dengan `example_only=yes`; jelaskan bahwa row
      tersebut otomatis diabaikan dan tidak perlu dihapus.
- [x] Jelaskan kode warna `required`, `optional`, `restricted`, dan `system`, termasuk
      arti bahwa optional bukan berarti bebas format.
- [x] `References` menampilkan code exact dan label manusia; input tetap code, bukan
      pencocokan nama bebas.
- [x] Restricted sheet mempunyai privacy notice dan permission prerequisite tanpa
      menampilkan nilai restricted pada preview/error report.
- [x] Manifest/version/changelog template dapat diidentifikasi operator tanpa membuka
      atau mengedit `__Manifest`.
- [x] Filename selalu menyertakan tenant slug, versi, dan tanggal sehingga template
      lama tidak mudah tertukar.
- [x] Susun quick-start pada `Instructions`: download fresh -> isi Employees -> isi
      child dengan NIP sama -> validate locally via Excel rules -> upload -> review.
- [!] Review wording bersama perspektif HR operator non-teknis; hapus istilah teknis
      yang tidak dibutuhkan untuk mengisi data.

Mandatory gate Phase 13:

- [x] Semua kolom aktif mempunyai owner, label, definisi, format, contoh, validator,
      storage/commit mapping, permission, dan test expectation.
- [x] Tidak ada label, contoh, atau instruksi yang dapat ditafsirkan sebagai update,
      activation, provisioning, Assignment, atau Payroll transaction.
- [x] Add Employee parity dan intentional differences terdokumentasi eksplisit.
- [!] Product/HR reviewer dapat menjelaskan alur pengisian tanpa membaca source code.
- [x] Contract change/versioning decision selesai sebelum generator implementation.

Evidence penyelesaian:

- [x] Simpan field matrix final, draft copy review, ambiguity register, dan decision
      log pada reference document Phase 13; sign-off Product/HR masih pending.

### Phase 14 — Template Generator Engineering and Workbook UX

Status: `[-] IN_REVIEW — 2026-08-24`

Phase ini dijalankan atas instruksi pengguna setelah technical field contract Phase 13
freeze. Pekerjaan generator independen dari wording sign-off: tidak ada header,
storage owner, validator authority, atau business policy yang belum diputuskan. Review
Product/HR Phase 13 tetap mandatory sebelum release dan tidak dianggap selesai hanya
karena automated generator gate Phase 14 hijau.

Tujuan: menghasilkan workbook yang tepat secara machine contract sekaligus nyaman
diisi manusia, stabil setelah save ulang, dan tidak menciptakan struktur kosong yang
memicu false resource-limit rejection.

Checklist generator dan workbook:

- [x] Generator menulis worksheet dimension valid dan deterministik untuk output awal.
- [x] Jangan materialisasi ribuan blank cell/row hanya untuk style, protection, number
      format, atau data validation; gunakan range/column metadata yang tidak membuat
      effective data palsu.
- [x] Pertahankan maksimal row entry resmi tanpa menghasilkan workbook bengkak atau
      membuat parser menghitung semua blank formatted rows sebagai data.
- [x] Header freeze, filter, width, wrap, contrast, comments, required marker, dan
      restricted marker usable pada desktop serta tidak menutupi nilai.
- [x] Number format text diterapkan pada identifier yang memerlukan leading zero;
      date/integer/decimal/boolean memakai format yang konsisten dengan parser.
- [x] Data validation dropdown dibangun dari exact tenant References dan menampilkan
      pesan koreksi yang spesifik.
- [x] V4 primary-field rules mencegah email/phone/marital-status kosong dan memberi
      instruksi perbaikan sebelum upload.
- [x] Required/optional validation hanya diterapkan pada row yang sedang dipakai;
      blank unused rows tidak memunculkan alert menyesatkan saat workbook dibuka.
- [x] Sheet `Instructions`, `References`, dan `__Manifest` tetap protected sesuai
      boundary; data sheet tetap dapat diisi tanpa membuka protection secara global.
- [x] Manifest HMAC, tenant binding, expiry, reference snapshot, no-store response,
      safe filename, dan audit download dipertahankan.
- [x] Template tidak memakai macro, external link, embedded object, hidden source data,
      formula authority, atau database ID.
- [x] Generator menyediakan satu synthetic example row per contract yang parser skip
      secara deterministik.
- [x] Tambahkan generation self-check pada automated test: output langsung harus
      round-trip melalui parser dan menghasilkan zero domain error untuk fixture valid.
- [x] Ukur ukuran file, generation time, peak memory, XML entries, physical/effective
      dimensions, validation count, dan reference scaling.
- [x] Buktikan perubahan visual tidak mengubah header order, manifest payload,
      signature input, atau semantic cell values.

Mandatory gate Phase 14:

- [x] Fresh template dari endpoint dapat dibuka, diisi, disimpan, dan diparse ulang.
- [x] Blank template serta fixture 32 Employee sintetis lolos parser sesuai contract.
- [x] Template tidak materialize blank data melebihi design budget.
- [!] Data validation, protection, comments, formatting, and leading-zero behavior
      terbukti melalui assertions dan manual spreadsheet inspection.
- [x] Existing Employee Export endpoint/output tidak berubah.

Evidence penyelesaian:

- [!] Golden contract, workbook metrics, automated test result, dan known limitation
      sudah dicatat. Pengguna mengonfirmasi download dan kenyamanan membuka workbook
      `PASS`; validasi manual `SKIPPED`, sedangkan screenshot, editor/version,
      leading-zero save/reopen, dan LibreOffice masih pending.

### Phase 15 — Parser/Validator Resilience and Error Taxonomy

Status: `[x] COMPLETE — 2026-08-24`

Phase ini dijalankan atas instruksi eksplisit pengguna setelah pengguna mengonfirmasi
download/open workbook nyaman dan memilih menunda validasi manual Phase 14. Parser
hardening independen karena sheet/header/value contract sudah freeze; keputusan ini
tidak menutup Product/HR atau manual release gate Phase 13–14.

Tujuan: menghilangkan false rejection akibat metadata/formatting aman tanpa melemahkan
formula, macro, tenant, permission, signature, reference, identity, dan resource
security controls.

Checklist parser/validator:

- [x] Tangani `worksheet.max_row/max_column=None` secara eksplisit; jangan mengubahnya
      menjadi generic `XLSX_CORRUPT` melalui `TypeError` internal.
- [x] Pisahkan `physical_rows/cells`, `effective_rows/cells`, `employee_rows`, dan
      `child_rows` pada statistik dan limit enforcement.
- [x] Terapkan total import limit pada effective non-empty rows; blank styled rows/cells
      tidak dihitung sebagai business data.
- [x] Tambahkan structural node/ZIP/XML/time limits terpisah agar blank styled noise
      tidak menjadi jalan bypass DoS.
- [x] Enforce maksimal row index dan kolom kontrak berdasarkan sel berisi, termasuk
      ketika worksheet dimension hilang atau salah.
- [x] Tolak non-empty cell di luar header/column contract; jangan silently ignore
      trailing data ketika dimension tidak tersedia.
- [x] Auto-normalize hanya metadata aman di memory; uploaded source dan manifest
      signature tidak ditulis ulang oleh validator.
- [x] Tambahkan warning stabil `WORKSHEET_DIMENSION_RECONSTRUCTED` dan
      `EMPTY_FORMATTED_ROWS_IGNORED` dengan physical/effective count yang tidak memuat
      PII.
- [x] Pertahankan batch blocker untuk sheet/header/version/expiry/type yang salah,
      formula, macro, unsafe relationship, tenant/security boundary, dan true resource
      excess.
- [x] Pertahankan row/domain blocker untuk required field, invalid type/value,
      duplicate identity, orphan child, invalid reference, hierarchy self/cycle, dan
      restricted permission.
- [x] Validator tidak membuat placeholder v4 dan tidak mengubah email, phone, marital
      status, NIP, reference, date, bank, legal, atau medical value.
- [x] Kumpulkan row-level issue secara bounded agar operator dapat memperbaiki banyak
      error dalam satu siklus; security/structure blocker tetap fail-fast.
- [x] Setiap issue mempunyai stable code, severity, sheet, row, column, safe message,
      dan recommended action.
- [x] Current tenant reference dan identity tetap direvalidasi saat upload/approval;
      toleransi formatting tidak menjadi toleransi business data.
- [x] Preserve signed v1–v3 compatibility dan exact v4 behavior; perubahan semantic
      contract memerlukan version bump, bukan fallback tersembunyi.
- [x] Tambahkan parser telemetry untuk safe normalization count, duration, effective
      dimensions, dan rejection class tanpa raw values.

Mandatory gate Phase 15:

- [x] Reproduction fixture yang sebelumnya false-reject menjadi READY atau warning-only.
- [x] Malicious/unsupported corpus tetap menghasilkan blocker yang sama atau lebih kuat.
- [x] True row/cell/batch limit tidak dapat dibypass dengan sparse dimension atau style.
- [x] Zero mutation Employee pada parser/validation dan zero rewrite uploaded workbook.
- [x] Error taxonomy/API contract backward-compatible atau migration/versioning-nya jelas.

Evidence penyelesaian:

- [x] Catat parser stats before/after, security diff, issue-code contract, targeted and
      hostile-corpus results, performance, reviewer, dan residual risk.

### Phase 16 — Actionable Error UX and Repair Guidance

Status: `[x] COMPLETE`

Tujuan: membuat operator memahami apa yang salah, di mana lokasinya, cara memperbaiki,
dan kapan harus download template baru tanpa melihat PII restricted atau pesan teknis
yang tidak actionable.

Checklist UI/error report:

- [x] Pisahkan summary `Error wajib diperbaiki`, `Warning dapat ditinjau`, dan
      `Normalisasi teknis aman`.
- [x] Tampilkan detected template version, employee/child count, error/warning count,
      dan status reference tanpa membuka `__Manifest`.
- [x] Issue table/card memuat sheet, row, column, label manusia, code, penyebab, dan
      langkah perbaikan; nilai sensitive tidak ditampilkan.
- [x] Generic `XLSX_CORRUPT` hanya dipakai untuk kerusakan yang benar-benar tidak dapat
      dibaca; dimension/blank-style case mempunyai pesan khusus.
- [x] Mapping tindakan minimum: edit cell, hapus partial row, pilih reference aktif,
      perbaiki duplicate, minta permission, atau download template fresh.
- [x] Error report XLSX/CSV aman dari formula injection dan tidak menyalin restricted
      value; report dapat difilter menurut sheet/severity/code.
- [x] Tombol approval/commit disabled bila blocker ada dan tidak memberi fake success.
- [x] Warning acknowledgement eksplisit tetapi tidak berulang setelah reload.
- [x] Flow discard/re-upload/retry menjelaskan bahwa Employee existing tidak dihapus
      dan batch yang sudah dipromosikan tidak dapat dibuang.
- [x] Expired/stale/unsupported template menawarkan `Unduh Template Baru`; wording
      tidak menyarankan edit manifest atau copy seluruh sheet lama secara buta.
- [x] Empty/loading/validating/invalid/ready/retry/offline/stale states konsisten pada
      desktop/mobile dan dapat dinavigasi keyboard/screen reader.
- [x] Dukungan operasional memiliki troubleshooting matrix berdasarkan stable code,
      bukan berdasarkan screenshot PII.

Mandatory gate Phase 16:

- [x] Operator dapat menemukan dan memperbaiki synthetic issue tanpa membaca log/server.
- [x] Browser E2E membuktikan warning-only batch dapat lanjut dan blocker tidak dapat
      dilanjutkan.
- [x] Reload/back/forward mempertahankan issue, acknowledgement, dan selection state.
- [x] Restricted/cross-tenant data tidak bocor melalui UI, report, telemetry, atau audit.
- [x] Label template/export tidak ambigu pada sidebar, workspace, dialog, dan help.

Evidence penyelesaian:

- [x] Catat Playwright result, accessibility checks, screenshots/video non-PII,
      redaction proof, operator walkthrough, dan residual usability gap.

### Phase 17 — Compatibility, Security, Performance, and Regression Gate

Status: `[-] IN_REVIEW — automated local gates complete; Excel/LibreOffice evidence pending`

Tujuan: membuktikan template dan validator bekerja sebagai satu contract pada variasi
editor dan workload nyata tanpa regression pada Employee/import/downstream.

Checklist verification:

- [x] Golden direct-generator template v1–v4 round-trip parser/validator.
- [x] Round-trip openpyxl tanpa semantic value, manifest, validation, atau protection
      drift.
- [!] Excel macOS manual save/reopen/upload evidence.
- [!] Excel Windows manual save/reopen/upload evidence.
- [!] LibreOffice compatibility evidence atau known-incompatible decision dengan pesan
      yang jelas sebelum operator mengisi data.
- [x] Synthetic reproduction: missing dimension + puluhan ribu blank styled rows/cells
      tetap bounded, warning-only, dan menghasilkan exact imported row count.
- [x] Synthetic 32-Employee multi-sheet fixture mengikuti shape operasional tetapi tidak
      membawa PII user.
- [x] Boundary 500 Employee, 2.500 child, 10 MiB, 100.000 non-empty cells, column/text,
      ZIP/XML, compression, memory, dan parse timeout diuji.
- [x] Over-limit 501 Employee, 2.501 child, non-empty row di luar range, trailing unknown
      cell, sparse dimension, serta oversized styled-node corpus ditolak.
- [x] Hostile corpus formula/macro/external link/encryption/path traversal/ZIP bomb/
      malformed XML/duplicate header/manifest tamper tetap ditolak.
- [x] Tenant/signature/expiry/reference/restricted-permission/duplicate/hierarchy tests
      lulus tanpa assertion yang dilemahkan.
- [x] Nilai workbook sebelum/sesudah safe normalization dibuktikan semantic-identical;
      tidak perlu binary-identical.
- [x] Targeted unit, service, API, database, Review Buffer, commit, regression,
      downstream, browser E2E, docs, compile, dan diff checks lulus.
- [x] Benchmark mencatat PASS/FAIL/SKIP, duration, peak memory, physical/effective count,
      dan variance; threshold tidak dinaikkan hanya agar test hijau.

Mandatory gate Phase 17:

- [x] Zero unexplained failure/skip pada mandatory automated suite.
- [x] Security boundary dan data-integrity assertion tetap sama atau lebih kuat.
- [!] Semua supported editor memiliki evidence; unsupported editor diumumkan sebelum
      download/pengisian, bukan setelah upload gagal.
- [x] 32-Employee and maximum-load fixtures menghasilkan count/persistence exact.
- [x] Canonical docs, runbook, issue catalog, and release notes sinkron dengan runtime.

Evidence penyelesaian:

- [x] Simpan compatibility matrix, command/result lengkap, benchmark, hostile-corpus
      result, screenshots non-PII, known limitations, dan go/no-go recommendation.

### Phase 18 — Tenant UAT and Controlled Release Resumption

Status: `[-] IN_REVIEW — local synthetic rehearsal complete; target UAT HOLD`

Tujuan: membuktikan operator HR dapat memakai fresh template secara benar pada target
tenant yang terkontrol sebelum external rollout Phase 11 dilanjutkan.

Checklist UAT/release:

- [ ] Tetapkan exact non-production/staging tenant, operator, reviewer, change window,
      backup owner, incident owner, dan rollback/kill-switch authority.
- [ ] Download fresh template dari deployment target; jangan memakai artifact lokal
      atau template yang melewati expiry/reference window.
- [ ] UAT minimum mencakup blank template guidance, 1 Employee, 32 Employee multi-sheet,
      duplicate/invalid reference, restricted permission, warning-only normalization,
      discard/re-upload, approval, reload, dan exact Employee Draft result.
- [ ] Gunakan synthetic/non-production data; real employee/payroll/attendance data tidak
      dipakai hanya untuk membuktikan validator.
- [ ] Operator menjalankan alur dengan panduan template, bukan bantuan langsung dari
      developer pada setiap field; catat pertanyaan dan titik ambiguity aktual.
- [ ] Verifikasi template filename/version, reference freshness, issue guidance,
      no-provisioning, no-assignment, no-attendance, no-payroll, dan no partial write.
- [ ] Setelah exact Employee Draft result dibuktikan, jalankan handoff sebagai aksi
      terpisah: lengkapi synthetic Employee sampai readiness canonical, lakukan
      aktivasi eksplisit, lalu buktikan Employee eligible muncul di Assignment setelah
      reload tanpa Import membuat User atau Assignment secara diam-diam.
- [ ] Buktikan Employee `draft` tetap tidak menjadi kandidat Assignment walaupun
      completeness tinggi, dan Employee di bawah threshold/critical-field gate
      memperoleh corrective reason yang jelas.
- [ ] Review metrics error rate, warning rate, normalization rate, duration, retry,
      discard, candidate approval, audit, cleanup, and alerts.
- [ ] Jalankan kill switch, backup/restore rehearsal pada resource disposable/target
      yang berwenang, dan rollback application plan tanpa destructive data cleanup.
- [ ] Product/HR/Operations/Security menerima behavior, instructions, limitations, dan
      support owner secara eksplisit.
- [ ] Update Phase 11 handover dan putuskan GO, HOLD, atau ROLLBACK berdasarkan evidence.

Mandatory gate Phase 18:

- [ ] Semua Phase 12–17 `[x]` dan evidence dapat ditelusuri.
- [x] Assignment remediation Phase A–F pada
      [roadmap canonical](assignment-deployment.md#phased-remediation-plan) lulus untuk
      handoff Draft -> explicit activation -> Assignment candidate.
- [ ] UAT fresh template lulus tanpa manual workbook repair di luar instruksi resmi.
- [ ] Tidak ada false rejection, silent normalization nilai bisnis, PII leak, partial
      write, atau side effect operasional.
- [ ] Backup/kill switch/incident owner dan support runbook target siap.
- [ ] Sign-off Product/HR/Operations/Security tercatat sebelum Phase 11 rollout resume.

Evidence penyelesaian:

- [ ] Catat target/commit/template version, anonymized scenario/result, batch size,
      metrics, operator feedback, backup/kill-switch result, sign-off, residual risk,
      dan final GO/HOLD/ROLLBACK decision.

Local rehearsal evidence: [Employee Import Phase 18 local UAT rehearsal](../../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE18_LOCAL_UAT_REHEARSAL.md).
Arahan pengguna untuk melanjutkan Phase 18 hanya melewati urutan kerja manual secara
sementara; arahan tersebut tidak mengubah checklist target di atas menjadi lulus dan
tidak mengizinkan rollout eksternal.

### 23.3 Execution Log

Tambahkan satu baris setiap phase mulai, blocked, dilanjutkan, atau selesai. Jangan
menghapus history lama; koreksi ditambahkan sebagai baris baru.

| Tanggal | Phase | Status | Scope/hasil | File atau migration | Verification | Risiko/gap | Actor/reviewer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-08-12 | Roadmap | COMPLETE | Keputusan create-only dan roadmap awal dikunci; belum ada runtime implementation. | `docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md` | Documentation structure dan reference check | Phase 0 belum dimulai | Codex / user approval create-only |
| 2026-08-12 | Phase 0 | STARTED | Re-audit runtime, contract freeze, baseline regression, dan backup development dimulai; tidak ada runtime implementation. | Pending execution record | Pending | Worktree awal memiliki docs roadmap/map serta SQLite WAL/SHM yang dipertahankan | Codex |
| 2026-08-12 | Phase 0 | COMPLETE | Create flow, transaction, schema, identity, reference, permission, storage, audit, downstream, dan seluruh field diklasifikasi; scope Phase 1 dibekukan tanpa runtime change. | `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE0_AUDIT.md`; backup `backups/presensi_employee_import_phase0_20260812.sqlite3` (gitignored) | SQLite integrity `ok`; FK check 0; backup SHA-256 `13ac6631ca91784dbbac7bca565b54e3a4cd5cb2c8f9bd97398376dc5e15d21c`; pytest 80 passed/11 baseline failed in 942.55s | Baseline drift existing; global identity constraints; restricted permission/audit dan beberapa reference tetap deferred | Codex; keputusan create-only oleh user |
| 2026-08-12 | Phase 1 | STARTED | Implementasi canonical draft create coordinator atomic dimulai; hanya root, Personal, primary registered Address, Employment draft, compatibility, safe audit, dan regression tests. | Pending | Pending | Parser/template/route import/UI/repeatable/restricted/reference tetap di luar scope | Codex / user instruction |
| 2026-08-12 | Phase 1 | COMPLETE | Caller-owned canonical coordinator membuat root + Personal + primary registered Address + Employment draft secara atomic, tenant-safe, create-only, tanpa provisioning, serta menulis allow-list audit dalam transaksi yang sama. | `services/employee/create_service.py`; `services/employee/errors.py`; `services/employee/__init__.py`; `tests/test_employee_import_phase1_create_coordinator.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE1_DRAFT_CREATE.md`; tanpa migration | Phase 1 targeted 25 passed/7.21s; Phase 1 + Core Phase 2/3 35 passed/67.49s; Employee Core regression 74 passed/4 baseline failed/418.85s; py_compile dan diff-check lulus | Caller batch wajib `BEGIN IMMEDIATE`; 4 baseline Phase 12/13 tetap; parser/template/route/UI dan restricted/reference masih phase berikutnya | Codex self-review |
| 2026-08-14 | Phase 2 | STARTED | Dependency XLSX, ZIP/OOXML security preflight, manifest HMAC, typed neutral parser, hostile corpus, fuzz/property checks, dan resource benchmark dimulai tanpa route, UI, database, atau Employee mutation. | Pending | Pending | Kontrak parser wajib mengikuti matrix Phase 0; field dan sheet deferred tidak boleh aktif diam-diam | Codex / user instruction |
| 2026-08-14 | Phase 2 | COMPLETE | Secure file boundary memverifikasi XLSX/ZIP/OOXML, exact 16-sheet contract, typed neutral payload, manifest HMAC, dan hard resource limits tanpa route, UI, database, atau mutation Employee. | `requirements.txt`; `services/employee/import_parser.py`; `services/employee/__init__.py`; `tests/test_employee_import_phase2_secure_parser.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE2_SECURE_PARSER.md`; tanpa migration | Phase 2 targeted 32 passed/14.27s; combined Employee/PKWT regression 79 passed/102.30s; maximum fixture 500 employee + 2.500 child: 5,6027s dan 5,94 MiB; dependency baru 0 advisory; py_compile lulus | Repo-wide audit tetap menemukan advisory pre-existing Flask/pytest/click/Pillow; reference staleness milik Phase 4; template/manual compatibility milik Phase 3 | Codex self-review |
| 2026-08-14 | Phase 3 | STARTED | Template generator v1, tenant-scoped active References, manifest signing, protected workbook UX, endpoint download, audit, golden round-trip, dan spreadsheet compatibility verification dimulai. | Pending | Pending | Upload/preview/staging/persistence/commit/UI import tetap di luar Phase 3 | Codex / user instruction |
| 2026-08-14 | Phase 3 | COMPLETE | Canonical 16-sheet generator, active exact-tenant References, domain-separated HMAC manifest, protected workbook UX, no-store download endpoint, dan high-severity allow-list audit selesai tanpa schema atau Employee mutation. | `services/employee/import_template.py`; `services/employee/__init__.py`; `app.py`; `tests/test_employee_import_phase3_template_generator.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE3_TEMPLATE_GENERATOR.md`; tanpa migration | Phase 3 targeted 12 passed/26.24s; Phase 2–3 44 passed/42.28s; combined Employee/PKWT regression 91 passed/109.78s; 5-run max generation 0.7498s/1.42 MiB; Excel macOS membuka 16 sheet dan membaca Manifest veryHidden; compile/pip/docs checks lulus | Excel Windows/LibreOffice belum environment-tested; snapshot staleness milik Phase 4; UI import tetap Phase 10 | Codex self-review |
| 2026-08-14 | Phase 4 | STARTED | Private staging, upload guard, validation pipeline, masked preview, issue persistence/report, expiry cleanup, dan no-mutation regression dimulai. | Pending | Pending | Commit Employee dan UI import penuh tetap di luar Phase 4 | Codex / user instruction |
| 2026-08-14 | Phase 4 | COMPLETE | Actor/tenant-scoped upload dan opaque batch menjalankan state `UPLOADED -> VALIDATING -> INVALID|READY`, canonical validation, masked reload preview, paginated issue, safe XLSX report, dan idempotent cleanup tanpa Employee mutation. | `migrations/20260814_employee_import_phase4.sql`; `services/employee/import_validation.py`; `services/employee/__init__.py`; `app.py`; `tests/test_employee_import_phase4_validation_preview.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE4_VALIDATION_PREVIEW.md` | Phase 4 targeted 6 passed termasuk route/CSRF dan maximum 500 employee <30s/<80 MiB; Phase 2–4 50 passed/66.63s; import Phase 1–4 74 passed/57.29s; combined Employee/PKWT regression 146 passed/484.64s; compile/pip/diff/docs checks lulus | Browser UI penuh tetap Phase 10; commit Employee tetap Phase 5 dan memerlukan instruksi pengguna | Codex self-review |
| 2026-08-15 | Phase 5 | STARTED | Atomic core batch commit, CAS claim, idempotency, traceability, sanitized audit, failure recovery, dan no-side-effect verification dimulai. | Pending | Pending | Repeatable child, hierarchy second pass, restricted data, dan UI penuh tetap di luar Phase 5 | Codex / user instruction |
| 2026-08-15 | Phase 5 | COMPLETE | Batch READY di-commit melalui satu `BEGIN IMMEDIATE` dan coordinator Phase 1; CAS, replay, persisted result, trace, failure state, cleanup, serta draft-only invariant terbukti tanpa side effect operasional. | `migrations/20260815_employee_import_phase5.sql`; `services/employee/import_commit.py`; `services/employee/import_validation.py`; `services/employee/__init__.py`; `app.py`; `tests/test_employee_import_phase5_core_batch_commit.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE5_CORE_BATCH_COMMIT.md` | Phase 5 targeted 12 passed termasuk maximum 500 Employee <30s/<80 MiB; Phase 4–5 18 passed/139.88s; import Phase 1–5 87 passed/159.83s; combined Employee/PKWT 159 passed/582.20s; compile/pip/schema/diff/docs checks lulus | Repeatable child dan hierarchy milik Phase 6; browser UI penuh tetap Phase 10 | Codex self-review |
| 2026-08-15 | Phase 6 | STARTED | Family, Emergency, draft Contract, hierarchy resolver/second pass, combined cycle validation, rollback, dan no-side-effect verification dimulai. | Pending | Pending | Education/Experience, restricted data, position/job/grade, dan UI penuh tetap di luar Phase 6 | Codex / user instruction |
| 2026-08-15 | Phase 6 | COMPLETE | Repeatable Family/Emergency/Contract memakai service canonical dalam transaksi Phase 5; existing/intra-batch supervisor-manager diselesaikan second-pass dengan exact tenant dan combined cycle guard. | `services/employee/import_validation.py`; `services/employee/import_commit.py`; `tests/test_employee_import_phase6_repeatable_hierarchy.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE6_REPEATABLE_HIERARCHY.md`; tanpa migration | Phase 6 targeted 7 passed/65.98s; Phase 4–6 25 passed; import Phase 1–6 94 passed pada full gate; combined Employee/PKWT 166 passed/622.93s; compile/pip/diff/docs checks lulus | Education/Experience milik Phase 7; browser UI penuh tetap Phase 10 | Codex self-review |
| 2026-08-15 | Phase 7 | STARTED | Educations, Work Experiences, Certifications, logical duplicate guard, no-document boundary, atomic rollback, reload order, dan redacted audit verification dimulai. | Pending | Pending | Restricted Payroll/Legal, Add On/Medical, dan UI penuh tetap di luar Phase 7 | Codex / user instruction |
| 2026-08-15 | Phase 7 | COMPLETE | Tiga repeatable Education/Experience memakai `EducationExperienceService` dalam transaksi import canonical; document ID dipaksa kosong, hasil/audit hanya count/action allow-list, dan invalid/failure child tidak meninggalkan mutation. | `services/employee/import_validation.py`; `services/employee/import_commit.py`; `tests/test_employee_import_phase7_education_experience.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE7_EDUCATION_EXPERIENCE.md`; tanpa migration | Targeted + owner service 12 passed/61.42s; full Employee import/core/PKWT 152 passed/384.23s setelah satu audit compatibility regression diperbaiki dan full gate diulang; 0 failed/0 skipped; py_compile/diff/docs checks lulus | Restricted Phase 8 wajib security review dan instruksi eksplisit; browser UI penuh tetap Phase 10 | Codex self-review |
| 2026-08-15 | Phase 8 | STARTED | Security matrix, template v2 Bank Accounts policy, restricted validation/commit, one-source compatibility, redaction, rollback, dan Payroll no-side-effect review dimulai. | Pending | Pending | Add On/Medical dan UI penuh tetap di luar Phase 8 | Codex / user selected template v2 |
| 2026-08-15 | Phase 8 | COMPLETE | Template v2 menambah Bank Accounts fallback tanpa master; Bank, Payroll Finance, dan Legal Compliance memakai service canonical dalam transaksi import, dengan restricted permission, forced inactive verification, redaction, dan one-source KTP/NPWP/BPJS. | `services/employee/import_parser.py`; `services/employee/import_template.py`; `services/employee/import_validation.py`; `services/employee/import_commit.py`; `app.py`; `tests/test_employee_import_phase8_restricted_v2.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE8_RESTRICTED_V2.md`; tanpa migration | Targeted service 10 passed/54.11s lalu 10 passed/54.83s setelah no-payroll assertion; import Phase 1–8 107 passed/216.27s; full Employee import/core/PKWT 156 passed/395.16s; 0 failed/0 skipped; py_compile/diff checks lulus | Medical privacy/retention review wajib sebelum Phase 9; browser UI penuh tetap Phase 10 | Codex self-review |
| 2026-08-16 | Phase 9 | STARTED | Privacy/retention review, template v3, Add On/Medical validation/commit, redaction, atomic rollback, dan compatibility v1/v2 dimulai setelah instruksi pengguna. | Pending | Pending | Purge medis permanen tetap memerlukan keputusan produk/legal; UI penuh tetap Phase 10 | Codex / user instruction |
| 2026-08-16 | Phase 9 | COMPLETE | Template v3 menambah Medical Notes restricted; Additional Profile, Skills, Languages, dan Medical memakai `AdditionalInfoService` dalam transaksi atomic dengan tenant/permission gate, redaction, staging cleanup, deterministic reload, dan no-document invariant. | `services/employee/import_parser.py`; `services/employee/import_template.py`; `services/employee/import_validation.py`; `services/employee/import_commit.py`; `services/employee/core_service.py`; `services/employee/__init__.py`; `app.py`; `tests/test_employee_import_phase9_add_on_medical_v3.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE9_ADD_ON_MEDICAL_V3.md`; tanpa migration | Targeted Phase 9/compatibility 25 passed/134.70s; full Employee import Phase 1–9 + Add On owner + PKWT 126 passed/486.60s; retention re-check 1 passed/12.27s; 0 failed/0 skipped; compile, diff, dan pip check lulus | Permanent medical purge policy belum diputuskan; browser UI/operational hardening tetap Phase 10 | Codex self-review |
| 2026-08-16 | Phase 10 | STARTED | Workspace UI, browser E2E, metrics/benchmark, cleanup dan safe stale recovery dilanjutkan dari worktree yang sempat terhenti. | Pending final evidence | Targeted Phase 10 awal 9 passed/150.48s; syntax JS dan diff check lulus | Bukti keyboard/focus eksplisit, full relevant regression, dan sinkronisasi canonical docs masih berjalan | Codex / user instruction |
| 2026-08-16 | Phase 10 | COMPLETE | Toolbar List terpisah, workspace upload/preview/issues/confirmation/result reload-safe, responsive theme/accessibility states, idempotent browser flow, operational metrics, cleanup, safe stale recovery, dan runbook selesai. Hard limit tetap 500 Employee/2.500 child/10 MiB dengan atomic commit. | `app.py`; `services/employee/import_operations.py`; `services/employee/import_validation.py`; `services/employee/import_commit.py`; `templates/dashboard/admin_employee_import.html`; `templates/dashboard/admin_employees.html`; `templates/dashboard/base.html`; `static/css/employee_import_phase10.css`; `static/js/employee_import_phase10.js`; `static/js/dashboard_back_guard.js`; `migrations/20260816_employee_import_phase10.sql`; `tests/test_employee_import_phase10_ui_operations.py`; `tests/test_employee_import_phase10_playwright_e2e.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE10_OPERATOR_RUNBOOK.md` | Final Phase 10 9 passed/158.08s; full Employee import Phase 1–10 + Employee Core Phase 2–13 + PKWT 177 passed/578.59s, 0 failed/0 skipped. Benchmark 25/100/500 passed/43.02s; maksimum: validation 5.960s/8.376 MiB, commit 13.106s/7.996 MiB, SQLite transaction 12.230s. JS syntax, Python compile, Jinja render, pip, diff, dan docs checks lulus. | Belum ada manual screen-reader/WCAG scanner atau external PostgreSQL/Windows browser proof; Phase 11 feature flag, pilot, backup/restore, dan production-like rollout memerlukan approval | Codex self-review |
| 2026-08-16 | Phase 11 | STARTED | Feature flag default-off, tenant allowlist, kill switch, disposable internal pilot, readiness metrics, backup/restore rehearsal, dan handover lokal dimulai setelah persetujuan pengguna. | Pending | Pending | Staging/production nyata tetap memerlukan target environment, credentials, change window, dan evidence eksternal | Codex / user approval |
| 2026-08-16 | Phase 11 | LOCAL_GATES_COMPLETE | Flag global + exact tenant allowlist default-off, mutation kill switch dengan history read-only, metrics/alerts CLI, pilot disposable 25 Employee/125 child, cleanup, dan online backup→restore SQLite disposable lulus. Limit tetap 500/2.500/10 MiB. | `app.py`; `services/employee/import_operations.py`; `templates/dashboard/admin_employee_import.html`; `templates/dashboard/admin_employees.html`; `templates/dashboard/base.html`; `static/js/employee_import_phase10.js`; `tests/test_employee_import_phase11_controlled_rollout.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE10_OPERATOR_RUNBOOK.md`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE11_ROLLOUT_HANDOVER.md` | Phase 11 targeted 3 passed/24.62s; import Phase 1–11 128 passed/426.44s; full import + Employee Core + PKWT 180 passed/696.89s; 0 failed/0 skipped. Pilot: 25 draft/inactive, 1 commit audit, error rate 0, alerts 0, stale 0, no user/assignment side effect; restore integrity `ok`, FK 0, counts match. | Belum mengaktifkan tenant nyata; development/staging/production target, credentials, native backup/restore, change window, operator feedback, incident owner, dan Product/HR sign-off diperlukan | Codex self-review; rollout approval umum dari user |
| 2026-08-16 | Phase 11 | DEVELOPMENT_TENANT_ENABLED | Tenant development nyata `19` (PT. GOTONG ROYONG) diaktifkan setelah ditemukan launcher Mac/Windows hanya memuat `FLASK_SECRET` dan mengabaikan flag import dari `.env`. Loader startup diperbaiki untuk dua key allow-list, tanpa memuat seluruh secret file. | `.env` lokal gitignored; `scripts/run-flask.sh`; `scripts/run-dev.sh`; `scripts/run-flask.cmd`; `scripts/run-dev.cmd` | Proses Flask membawa global flag `1` dan allowlist `19`; render read-only Employee List sebagai actor tenant 19 HTTP 200 dan memuat tombol `Unduh Template Import` serta `Import XLSX`; shell syntax dan diff check lulus | Aktivasi ini hanya development tenant 19; belum merupakan staging/production rollout atau pilot commit data nyata | Codex / user instruction |
| 2026-08-16 | Phase 11 | UI_REFINED | Sesuai arahan pengguna, action template/import dihapus dari toolbar Employee List karena sidebar menjadi satu-satunya entry ke workspace. Hero workspace disederhanakan dengan menghapus judul besar dan tombol kembali; label download menjadi `Unduh Template` tanpa versi UI. | `templates/dashboard/admin_employees.html`; `templates/dashboard/admin_employee_import.html`; `static/css/employee_import_phase10.css`; `tests/test_employee_import_phase10_ui_operations.py`; `tests/test_employee_import_phase11_controlled_rollout.py` | Phase 10 UI/service/browser + Phase 11 rollout 12 passed/199.46s, 0 failed/0 skipped | Endpoint dan workbook contract tetap v3; hanya label presentasi yang tidak menampilkan versi | Codex / user instruction |
| 2026-08-16 | Phase 11 | TENANT_FEATURE_BUILDER_COMPLETE | Exact tenant allowlist environment diganti dengan toggle database package-independent di `Owner Console -> Tool Builder -> Fitur Independen`. Penyimpanan fitur memakai tombol dan payload terpisah dari paket/add-on, default tenant off, global emergency switch tetap berlaku, perubahan diaudit, dan tenant development `19` dimigrasikan aktif. | `app.py`; `templates/dashboard/owner_console.html`; `static/js/owner_console.js`; launcher Mac/Windows; `tests/test_employee_import_feature_builder.py`; seluruh fixture import Phase 3–11; canonical Employee dan runbook Phase 10/11 | Targeted feature/rollout 8 passed/47.93s termasuk browser reload; final Employee Import + Employee Core Phase 2–13 + PKWT + Owner settings + API access 212 passed/768.37s, 0 failed/0 skipped; Python/JS syntax, shell syntax, diff check, tenant 19 workspace/template smoke lulus | Global switch masih wajib dikelola per environment; staging/production, native backup/restore, operator feedback, incident owner, dan Product/HR sign-off tetap external gate | Codex self-review / user approval |
| 2026-08-16 | Phase 11 | DEVELOPMENT_CONTROLLED_PILOT_COMPLETE | Tenant development `19` menjalankan batch canonical `0S7dcgAL1bJNhGzm5CvcPbuPnljTx9yo`: 25 Employee sintetis, 125 child, seluruh root inactive dan Employment draft, tanpa partial write atau provisioning operasional. Backup aktual diambil sebelum mutation. | Database development lokal; backup gitignored `backups/presensi_employee_import_phase11_tenant19_pre_pilot_20260816T0046Z.sqlite3`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE11_ROLLOUT_HANDOVER.md` | Upload 201, commit 200/COMMITTED; validation 199.098 ms, commit 289.854 ms, transaction 288.716 ms; issue/error/warning/alert/stale/cleanup due 0; trace 25; commit audit 1; replay tetap 25; kill switch mutation 404 dan history/result 200; user/pending assignment/assignment/attendance/payroll side effect 0; backup integrity `ok`; restore disposable integrity `ok`, FK 0, counts match | Controlled pilot development selesai. Staging/production nyata, native target backup/restore, incident owner, operator target, dan Product/HR sign-off pascapilot masih mandatory sebelum Phase 11 full go-live dinyatakan COMPLETE | Codex self-review / user approval menjalankan tenant 19 |
| 2026-08-24 | Phase 12–18 | ROADMAP_DEFINED | Hardening template download/generator dan validator ditambahkan setelah workbook operasional membuktikan false rejection pada missing worksheet dimension serta blank styled rows/cells, sementara semantic data v4 lolos domain validation. External rollout Phase 11 ditempatkan HOLD. Belum ada runtime implementation. | `docs/00-CURRENT_STATE.md`; `docs/03-MODULE_STATUS.md`; `docs/05-MODULES/employee.md`; `docs/06-EXECUTION/README.md`; `docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md` | Documentation validator: 325 Markdown passed; broken links 0; duplicate authority/roadmap 0; metadata/stale-reference violations 0; `git diff --check` passed. Runtime/test checkbox tetap `[ ]`. | Synthetic non-PII reproduction, implementation, cross-editor evidence, regression, dan tenant UAT masih pending | Codex / user instruction |
| 2026-08-24 | Phase 12 | COMPLETE | Forensic trace, v1–v4 sheet/field inventory, owner/validator matrix, Template Download vs Employee Export boundary, security/resource limit freeze, behavior classification, documentation drift, dan synthetic missing-dimension/blank-styled-row reproduction selesai. Tidak ada parser/generator behavior change pada Phase 12. | `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE12_FORENSIC_AUDIT.md`; `tests/test_employee_import_phase12_forensic_audit.py`; `tests/fixtures/employee_import/phase12_forensic_cases.json`; `services/employee/import_parser.py`; `services/employee/import_template.py`; `services/employee/import_validation.py`; `app.py` | Targeted Phase 12 forensic gate 5 passed, 0 failed, 0 skipped; Import Phase 1–12 regression gate 156 passed, 0 failed, 0 skipped; valid v4 baseline 55,453 bytes/80 ZIP entries/242,938 uncompressed/488 non-empty cells; AST/diff/docs static gate lulus dengan 332 Markdown dan documentation test 1 passed | Phase 13 field completeness/vocabulary/instruction contract menjadi langkah berikutnya; external rollout tetap HOLD dan structural tolerance tetap deferred ke Phase 15 | Codex / user instruction to execute Phase 12 |
| 2026-08-24 | Phase 13 | IN_REVIEW | Field/owner/cardinality/validator/permission matrix v4 disusun; Add Employee parity dan intentional differences dibuktikan; Instructions diperjelas untuk parent key, blank/partial row, leading zero, exact references, warna, restricted data, create-only, dan Template vs Export. Header/semantic contract v4 tidak berubah; Product/HR copy review masih pending. | `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE13_FIELD_CONTRACT.md`; `services/employee/import_template.py`; `tests/test_employee_import_phase13_contract.py`; `templates/dashboard/partials/employee_create_form.html` | Phase 13 contract gate 4 passed, 0 failed, 0 skipped; Import Phase 1–13 regression gate 160 passed, 0 failed, 0 skipped; schema contract hash v4 tetap; AST/docs static gate lulus dengan 333 Markdown, documentation test 1 passed, dan diff check lulus | Selesaikan review Product/HR copy; setelah disetujui lanjut Phase 14 generator UX. External rollout tetap HOLD | Codex / user instruction to execute Phase 13 |
| 2026-08-24 | Phase 14 | IN_REVIEW | Generator v4 mempertahankan contract hash, menampilkan version/changelog dan corrective header comments, menjaga identifier sebagai text, menerapkan blank-row-aware validation, serta mencakup filter/validation sampai row 3001 tanpa materialisasi blank XML. Blank workbook, 32 Employee + Address, dan semua child example sintetis round-trip tanpa mutation Employee. | `services/employee/import_template.py`; `tests/test_employee_import_phase14_generator_ux.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE14_GENERATOR_UX.md` | Phase 14 targeted 5 passed; generator/contract/forensic focused gate 27 passed; Import Phase 1–14 regression 165 passed; seluruhnya 0 failed/0 skipped. Fresh v4 62,751 bytes, 80 ZIP entries, 276,723 uncompressed bytes, 82,818 worksheet XML bytes, physical data row maksimum 2, generation observation 1.268419s/1,639,937 peak bytes | Product/HR copy sign-off dan manual validation/save-reopen lintas editor tetap pending; external rollout HOLD | Codex / user instruction to execute Phase 14 |
| 2026-08-24 | Phase 14 manual review | PARTIAL_PASS | Pengguna mengonfirmasi template dapat diunduh dan dibuka dengan nyaman, lalu secara eksplisit memilih menunda validasi manual sebelum melanjutkan Phase 15. | `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE14_GENERATOR_UX.md`; tanpa code/data change | Download `PASS`; kenyamanan membuka workbook `PASS`; manual validation `SKIPPED` | Editor/version, screenshot, dropdown/error validation, protection, leading-zero save/reopen, Product/HR copy, dan LibreOffice belum dibuktikan; Phase 14 tetap IN_REVIEW | User manual report / Codex recording |
| 2026-08-24 | Phase 15 | COMPLETE | Parser memisahkan physical/effective accounting, merekonstruksi dimension hanya di memory, mengabaikan blank formatted noise dengan warning, menolak sparse/out-of-contract data, mempertahankan security/domain blockers, membatasi issue, serta menambah rejection taxonomy, corrective action, dan telemetry batch secara additive. | `services/employee/import_parser.py`; `services/employee/import_validation.py`; `services/employee/__init__.py`; `migrations/20260824_employee_import_phase15.sql`; `tests/test_employee_import_phase12_forensic_audit.py`; `tests/test_employee_import_phase15_parser_resilience.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE15_PARSER_RESILIENCE.md` | Phase 15 targeted 7 passed; focused parser/validation/forensic 58 passed; final non-browser Import Phase 1–15 176 passed/1 browser deselected; browser gate terpisah 5 passed; total disjoint 181 passed, 0 failed, 0 skipped. Browser attempt awal terblokir permission localhost lalu rerun hijau. Migration direhearse pada SQLite disposable; source bytes dan zero Employee mutation terbukti; 335 Markdown/documentation test lulus | Phase 13 Product/HR dan Phase 14 manual validation/cross-editor tetap open; Phase 16 actionable UX dan Phase 17 compatibility/security/performance masih pending; external rollout HOLD | Codex / user instruction to skip manual validation and execute Phase 15 |
| 2026-08-24 | Phase 16 | COMPLETE | UI memperlihatkan summary error/warning/normalisasi, telemetry batch aman, lokasi dan label issue, stable code, penyebab/action redacted, filter issue/report, XLSX/CSV formula-safe, fresh-template guidance, acknowledgement warning persisten, dan selection URL history terbatas. Tidak ada mutation Employee/candidate dari acknowledgement. | `services/employee/import_validation.py`; `app.py`; `templates/dashboard/admin_employee_import.html`; `static/js/employee_import_phase10.js`; `static/css/employee_import_phase10.css`; `migrations/20260824_employee_import_phase16.sql`; `tests/test_employee_import_phase16_actionable_error_ux.py`; `tests/test_employee_import_phase10_playwright_e2e.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE16_ACTIONABLE_ERROR_UX.md` | Service/API/static focused 11 passed, Chromium warning+blocker/retry/reload/mobile/cross-tenant 2 passed/125.92s, 0 fail/skip; SQLite migration rehearsal, zero Employee mutation, report redaction/formula escape, acknowledgement/selection reload, screenshot synthetic, syntax/compile/diff checks lulus | Phase 13 Product/HR dan Phase 14 manual/cross-editor masih release gate; Phase 17 compatibility/security/performance dan Phase 18 UAT tetap pending; external rollout HOLD | Codex / user instruction to execute Phase 16 |
| 2026-08-24 | Phase 17 | IN_REVIEW | v1–v4 generator/openpyxl/parser semantic round-trip, 32 Employee + seluruh 14 child sheet, missing dimension + 20.000 blank styled rows, hostile/resource/identity/reference/review-buffer regression, dan Chromium suite dibuktikan pada disposable resources. Tidak ada runtime policy/deploy change. | `tests/test_employee_import_phase17_compatibility_gate.py`; existing Phase 2/4/5/10/12/14/15/16 tests; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE17_COMPATIBILITY_GATE.md` | Focused 6 passed/16.91s; full non-browser 173 passed, 4 deselected/500.75s; Chromium 4 passed/172.27s; disjoint 177 passed, 0 fail/skip | Excel macOS, Excel Windows, LibreOffice compatibility/unsupported decision, Phase 13 Product/HR and Phase 14 manual evidence belum tersedia; Phase 17 belum COMPLETE dan Phase 18/external rollout HOLD | Codex / user instruction to execute Phase 17 |
| 2026-08-24 | Import operator remediation | COMPLETE_LOCAL | Temuan Papertech v4 diterapkan tanpa mengubah policy create-only atau workbook input: `WORKSHEET_DIMENSION_RECONSTRUCTED`/`EMPTY_FORMATTED_ROWS_IGNORED` tetap diaudit tetapi dikelompokkan menjadi satu normalisasi aman dan dikeluarkan dari daftar/laporan perbaikan default. `EMPLOYEE_ALREADY_EXISTS` kini menerangkan konflik tenant aktif, tindakan remove-from-create-file, dan jalur update terpisah tanpa membuka identifier existing. | `services/employee/import_validation.py`; `app.py`; `templates/dashboard/admin_employee_import.html`; `static/js/employee_import_phase10.js`; `tests/test_employee_import_phase15_parser_resilience.py`; `tests/test_employee_import_phase16_actionable_error_ux.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE17_COMPATIBILITY_GATE.md` | Focused Phase 15–17 remediation 17 passed, 0 failed; syntax Python dan `git diff --check` lulus. | UAT file Papertech tetap perlu diunggah ulang secara manual; Phase 13/14/17 manual evidence tetap release gate dan external rollout HOLD. | Codex / user instruction to implement module remediation |
| 2026-08-24 | Papertech create-only file remediation | COMPLETE_LOCAL | Berdasarkan laporan empat `EMPLOYEE_ALREADY_EXISTS`, salinan workbook create-only dibuat tanpa menyentuh workbook sumber atau data tenant. Empat Employee kandidat pada baris 4–7 dan 40 child-row terkait pada sembilan sheet dikeluarkan secara konsisten; hasil memuat 28 Employee dan 300 child-row. | Artefak lokal user `32_papertech_v4-ujicoba01_create_only_ready.xlsx`; laporan error `employee_import_errors_EPmKQ_3KqkwK.xlsx` | Source checksum tetap identik; tidak ada identifier kandidat tersisa pada Employee maupun child sheet; parser v4 structural verification `accepted`, tanpa warning, dan tidak memutasi database. | Upload ulang tetap wajib untuk validasi domain terhadap tenant aktif pada saat itu; jangan gunakan file create-only ini untuk mengubah empat Employee existing. | Codex / user instruction to fix four reported errors |
| 2026-08-24 | Phase 18 | LOCAL_REHEARSAL_COMPLETE / IN_REVIEW | Pengguna mengizinkan kelanjutan meski review manual terdahulu sementara dianggap cukup. Rehearsal disposable membuktikan default-off/exact tenant, kill switch, pilot fresh-template 25 Employee synthetic + backup/restore, serta handoff Import Draft -> explicit activation -> Assignment. | `tests/test_employee_import_phase11_controlled_rollout.py`; `tests/test_assignment_phase_f_regression.py`; `docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE18_LOCAL_UAT_REHEARSAL.md` | Pilot/backup-restore 1 passed/22.95s; handoff end-to-end 1 passed/23.16s; mutation hanya pada SQLite sementara, tanpa target/deploy/data operasional. | Target non-production, operator/reviewer, change window, backup/incident owner, recovery target-native, walkthrough, dan Product/HR/Operations/Security sign-off belum diberikan; keputusan wajib HOLD dan Phase 18 belum COMPLETE. | Codex / user instruction to continue Phase 18 |
| 2026-08-24 | Online code deployment | DEPLOYED_WITH_DATA_HOLD | Commit `04f2401` dipromosikan ke `dev`/`main`, lalu code dideploy menggunakan `/opt/hris-saas/deploy.sh`. Backup SQLite konsisten berpermission `600` dibuat sebelum restart; candidate image lebih dahulu lulus rehearsal pada salinan database. | Target online `main@04f2401`; backup `presensi-predeploy-04f2401-20260824-120428.db` | 256 non-browser + 5 browser E2E + docs gate lulus sebelum rilis; post-deploy local/public HTTP 200, integrity `ok`, error log marker 0, Import Phase 15/16 schema tersedia, dan row count utama tidak berubah. | Terdapat 430 FK violation Employee-child yang sudah ada sebelum deploy. Assignment migration ditahan; Phase 18 target UAT/sign-off serta remediation data tetap HOLD. | Codex / explicit user deployment request |
| 2026-08-24 | Phase 18 dependency | CROSS_MODULE_GATE_DEFINED | Handoff Employee Draft hasil import ke Assignment dipisahkan dari import mutation: Draft tetap tidak eligible; readiness >=40% plus critical fields dan explicit activation diperlukan; Assignment remediation dimiliki roadmap Assignment. | `docs/06-EXECUTION/active-roadmaps/assignment-deployment.md`; `docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md` | Read-only trace membuktikan Employment Active hanya mengubah employment row sementara selector Assignment masih membaca User; documentation validator 325 Markdown passed, broken links/duplicate authority/duplicate roadmap/metadata/stale-reference violations 0; targeted pytest 1 passed; `git diff --check` passed | Runtime/schema/data belum diubah; Assignment Phase A–F dan downstream regression wajib selesai sebelum Phase 18 GO | Codex / user approval to record plan |
| 2026-08-24 | Phase 18 dependency | ASSIGNMENT_PHASE_A_COMPLETE | Cross-module readiness contract dibekukan: Draft tidak eligible; canonical completeness memakai enam section existing dengan threshold 40%/first passing score 50% plus critical-field gate; activation eksplisit tanpa provisioning; `employee_id` menjadi target Assignment identity. | `docs/08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_A.md`; `tests/fixtures/assignment/employee_readiness_phase_a.json`; `tests/test_assignment_employee_readiness_phase_a.py`; `docs/06-EXECUTION/active-roadmaps/assignment-deployment.md` | Read-only data audit dan SQLite integrity/FK check lulus; synthetic characterization + Assignment/Employee dependency regression 23 passed in 172.70s; documentation validator 326 Markdown dan documentation test 1 passed | Runtime belum berubah; Phase B–F tetap mandatory sebelum Phase 18 GO | Codex / user instruction to execute and record Phase A |
| 2026-08-24 | Phase 18 dependency | ASSIGNMENT_PHASE_B_COMPLETE | Shared Employee readiness dan explicit atomic activation diimplementasikan. Save Employment/root edit tidak dapat mengaktifkan Draft; Employment/root/history disinkronkan tanpa User, credential, Assignment, Attendance, atau Payroll side effect. | `services/employee/readiness.py`; `app.py`; `static/js/employee_data_tab6_detail.js`; `tests/test_employee_readiness_phase_b.py`; `docs/08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_B.md` | Targeted/dependency/lifecycle/import regression 79 passed, 0 failed, 0 skipped; Python compile, JavaScript syntax, diff check, 327 Markdown, dan documentation test lulus | Assignment selector/create, legacy Admin Create provisioning, identity migration, downstream convergence, dan Phase C–F tetap mandatory sebelum Phase 18 GO | Codex / user instruction to execute Phase B |
| 2026-08-24 | Phase 18 dependency | ASSIGNMENT_PHASE_C_COMPLETE | Assignment service/repository dikonvergensikan ke Employee-first dan migration runner tenant-safe direhearse pada SQLite disposable. Mapping ambigu memblokir/rollback, User relation menjadi optional, history/pending bridge dipertahankan, serta FK/tenant/overlap guard terbukti. | `services/assignment.py`; `services/assignment_identity_migration.py`; `migrations/20260824_assignment_employee_identity_phase_c.sql`; `tests/test_assignment_identity_phase_c.py`; `docs/08-REFERENCE/assignment/ASSIGNMENT_IDENTITY_PHASE_C.md` | Final Phase A–C/Assignment/SHIFT-R1H/PKWT/Organization/Movement dependency gate 39 passed, 0 failed, 0 skipped; 328 Markdown dan documentation test lulus; tidak ada database non-disposable atau deployment yang dimutasi | Selector/API Phase D, downstream Phase E, dan final regression/UAT Phase F tetap mandatory sebelum Phase 18 GO | Codex / user instruction to execute and record Phase C |
| 2026-08-24 | Phase 18 dependency | ASSIGNMENT_PHASE_D_COMPLETE | Assignment selector, candidate API, Create/Edit input, backend eligibility, list, dan reload dikonvergensikan ke Employee ID. Employee eligible tanpa User tampil dan dapat disimpan tanpa provisioning; Draft/incomplete mendapat corrective reason dan tampered input ditolak. | `services/employee/readiness.py`; `app.py`; `templates/dashboard/admin_assignments.html`; `tests/test_assignment_ui_phase_d.py`; `docs/08-REFERENCE/assignment/ASSIGNMENT_UI_PHASE_D.md` | Final Phase A–D/tenant/schema/PKWT/Organization/Movement/UI dependency gate 61 passed, 0 failed, 0 skipped; 329 Markdown dan documentation test lulus; tidak ada database non-disposable atau deployment yang dimutasi | PKWT/downstream Phase E dan final regression/UAT/browser Phase F tetap mandatory sebelum Phase 18 GO | Codex / user instruction to execute and record Phase D |
| 2026-08-24 | Phase 18 dependency | ASSIGNMENT_PHASE_E_COMPLETE | PKWT exact Employee ID + period containment, downstream Organization/Approval/Attendance/Work Plan Employee-first, dan Timesheet/Overtime/Payroll authority ADR-005 dibuktikan tanpa email identity fallback baru. | `services/pkwt.py`; `services/organization.py`; `services/approval_routing/absence_coverage.py`; `app.py`; affected tests; `docs/08-REFERENCE/assignment/ASSIGNMENT_DOWNSTREAM_PHASE_E.md` | Combined Phase A–E/domain/downstream 112 passed, 0 failed, 0 skipped; 330 Markdown/documentation test lulus; seluruh mutation test memakai SQLite disposable dan tidak ada migration/deployment non-disposable | Final regression/UAT/browser Phase F tetap mandatory sebelum Phase 18 GO | Codex / user instruction to execute and record Phase E |
| 2026-08-24 | Phase 18 dependency | ASSIGNMENT_PHASE_F_COMPLETE | Final Chromium hard-reload, concurrency, migration/history, optional User, no-side-effect, dan Import Review -> Draft -> explicit activation -> Assignment candidate handoff terbukti. | `tests/test_assignment_phase_f_regression.py`; `tests/test_assignment_phase_f_browser_e2e.py`; `docs/08-REFERENCE/assignment/ASSIGNMENT_PHASE_F_COMPLETION.md`; `docs/06-EXECUTION/active-roadmaps/assignment-deployment.md` | Combined Phase A–F/dependency/downstream 122 passed, 0 failed, 0 skipped; 331 Markdown/documentation gate lulus; seluruh mutation memakai disposable SQLite | Cross-module Assignment gate Phase 18 selesai; Phase 12–17, target tenant UAT, backup/incident owner, dan sign-off tetap mandatory sebelum rollout | Codex / user instruction to execute and record Phase F |

| 2026-08-25 | Review Buffer production UX correction | COMPLETE_LOCAL | Target online memiliki satu batch `COMPLETED` dengan 28 kandidat `IMPORTED`; discard memang ditolak sesuai audit contract, tetapi UI sebelumnya hanya menonaktifkan tombol tanpa alasan yang cukup terlihat. Batch unpromoted kini memakai konfirmasi browser standar dengan copy dampak/cancel yang jelas, sedangkan batch yang sudah menghasilkan Employee menampilkan alasan audit eksplisit dan tetap tidak dapat dihapus. | `templates/dashboard/admin_employee_import.html`; `static/js/employee_import_phase10.js`; `tests/test_employee_import_phase10_ui_operations.py`; `tests/test_employee_import_phase10_playwright_e2e.py` | Read-only target audit; 20 non-browser dan 2 Chromium scenarios lulus, 0 failed/skip pada data disposable. Cancel terbukti zero mutation, OK menghapus hanya batch unpromoted, dan batch `IMPORTED` tetap disabled dengan alasan audit. Tidak ada batch/Employee produksi yang dihapus atau dimutasi. | Deploy code setelah Git gate; purge batch `IMPORTED` tetap bukan bagian discard dan memerlukan retention/legal policy terpisah. | Codex / explicit user bug-fix request |
| 2026-08-25 | Review Buffer production UX correction | DEPLOYED_ONLINE | Commit `22a6add` dipromosikan `dev -> main` dan dideploy melalui guardrail `deploy.sh`; source runtime memuat konfirmasi standar dan penjelasan audit pada tombol discard. | VPS `/opt/hris-saas`; image `hris-saas-app:22a6add867ea`; `static/js/employee_import_phase10.js`; `templates/dashboard/admin_employee_import.html` | Backup SQLite konsisten dan health gate lulus; local/public HTTP 200; runtime log tanpa error; database `integrity=ok`; state tetap 28 Employee, satu batch `COMPLETED`, dan 28 kandidat `IMPORTED`. Tidak ada mutation batch/Employee selama verifikasi. | Operator dapat UAT pada batch baru yang belum diimport. Batch yang sudah `IMPORTED` tetap dipertahankan sebagai audit; kebutuhan menyembunyikan history sebaiknya memakai archive/filter non-destruktif. | Codex / deploy verification |

### 23.4 Aturan Memperbarui Tracker

Pada setiap sesi implementasi:

1. Ubah hanya phase aktif menjadi `[-]` dan tulis baris `STARTED` pada Execution Log.
2. Centang task segera setelah task dan test spesifiknya terbukti, bukan sekaligus di
   akhir tanpa evidence.
3. Jika blocked, tandai item `[!]`, catat blocker dan approval/owner yang dibutuhkan,
   lalu jangan melompati mandatory gate.
4. Catat command test dan hasil numeriknya pada Execution Log atau execution record
   terhubung; jangan hanya menulis "tests passed".
5. Phase menjadi `[x]` hanya setelah semua mandatory gate dan evidence penyelesaian
   phase tersebut `[x]`.
6. Perbarui Master Phase Tracker dan status heading phase pada commit yang sama.
7. Jika behavior/contract berubah, perbarui section desain terkait sebelum melanjutkan
   phase berikutnya.
8. Jangan mencentang test manual/browser jika hanya static assertion yang dijalankan.

## 24. Test Matrix Wajib

### 24.1 Unit

- manifest sign/verify/tamper/expiry;
- header/sheet contract;
- cell type/date/decimal/boolean normalization;
- every enum and field validator;
- masked preview;
- stable error codes;
- formula injection escape;
- duplicate keys and child relation;
- hierarchy cycle/self-reference;
- file resource limits;
- missing/invalid worksheet dimension dan `max_row/max_column=None`;
- physical-versus-effective row/cell accounting;
- blank styled rows/cells warning-only normalization;
- non-empty cell di luar contract dan sparse/oversized dimensions;
- issue severity/code/recommended-action mapping.

### 24.2 Service/Repository Integration

- tenant-scoped template references;
- batch CRUD state transition;
- cross-tenant batch denial;
- root + child transaction;
- rollback at every mutation step;
- duplicate existing/soft-deleted/concurrent insert;
- idempotent replay;
- stale COMMITTING recovery;
- cleanup idempotency;
- no user/assignment/attendance/payroll side effects;
- generated template -> editor round-trip -> parser -> validator parity;
- semantic cell/manifest/reference equality after safe normalization;
- 32-Employee synthetic multi-sheet reproduction tanpa PII;
- current-reference revalidation setelah formatting normalization.

### 24.3 HTTP/Security

- auth and role denial;
- module/permission denial;
- CSRF upload/revalidate/commit;
- upload size/MIME/signature;
- filename/path traversal;
- macro/external relationship/zip bomb/formula rejection;
- tenant mismatch;
- restricted sheet without permission;
- audit log redaction;
- Content-Disposition safe filename;
- replay/double submit;
- hostile styled-node/sparse-dimension corpus tetap bounded;
- normalization telemetry dan issue report tidak membocorkan raw value.

### 24.4 Regression

- Employee create individual;
- Employee list/filter/pagination/export;
- Employee detail enam tab;
- document private access;
- soft delete and movement/rehire;
- login/user provisioning existing;
- assignment readiness;
- attendance identity lookup;
- payroll employee lookup;
- Jinja endpoint/template integrity;
- Employee V2 critical smoke;
- template v1–v4 backward compatibility;
- Employee Export endpoint/output tetap terpisah dan tidak berubah;
- openpyxl, Excel macOS/Windows, dan LibreOffice compatibility sesuai matrix Phase 17.

### 24.5 Browser E2E

Minimal E2E nyata:

1. login sebagai HR authority tenant;
2. download template;
3. isi/attach fixture template valid;
4. upload dan melihat preview;
5. blocker membuat commit disabled;
6. upload file valid;
7. acknowledge warning bila ada;
8. commit sekali;
9. reload/back/forward tidak replay;
10. Employee muncul sebagai draft;
11. tidak ada user/assignment baru;
12. tenant lain tidak melihat batch/employee;
13. missing dimension/blank styled rows menghasilkan warning actionable, bukan false rejection;
14. issue report menunjukkan sheet/row/column/action tanpa restricted value;
15. expired/stale template menawarkan download fresh template;
16. Template Download dan Employee Export tidak ambigu pada seluruh UI.

Static selector assertion bukan pengganti E2E.

## 25. Rollout, Feature Flag, dan Recovery

Feature flag direkomendasikan:

```text
employee_import_xlsx_create_only
```

Rollout:

1. off secara default;
2. internal development tenant;
3. demo/staging tenant dengan data non-production;
4. pilot tenant dengan maksimal 25 employee;
5. naik ke 100 setelah evidence;
6. naik ke hard limit hasil load test, maksimal proposal awal 500.

Kill switch harus menutup template/upload/commit baru tanpa membuat batch committed
menjadi tidak terbaca. Result/audit history tetap dapat dilihat oleh authority.

Recovery:

- sebelum commit production pertama, backup/restore rehearsal wajib;
- rollback aplikasi tidak menghapus additive batch tables;
- transaction failure tidak memerlukan compensation delete;
- batch committed tidak di-undo massal oleh tombol import;
- koreksi data pasca-commit dilakukan melalui canonical Employee flow;
- jika ditemukan defect sistemik setelah commit, lakukan incident review dan gunakan
  restore/repair plan yang disetujui, bukan hard-delete script ad hoc.

## 26. Risk Register

| Risiko | Dampak | Mitigasi/Gate |
| --- | --- | --- |
| Import memakai create route existing | User/password/assignment dibuat massal | Coordinator draft tanpa operational side effect |
| Partial batch | Root/child tidak lengkap | Satu transaction, all-or-nothing, failure injection tests |
| Duplicate akibat race | Identity ganda | Revalidate in transaction, unique guards, idempotency |
| Cross-tenant reference | Data leak/integrity | Tenant-derived scope, scoped resolver, negative tests |
| Template pihak ketiga diterima | Mapping tidak terkontrol | Signed manifest, exact sheet/header/version |
| XLSX berbahaya/zip bomb | DoS/security incident | Preflight, resource limit, vetted parser, timeout |
| Formula injection | Code/action saat report dibuka | Reject formula input, escape error workbook |
| Restricted data bocor di log/preview | Privacy incident | Masking, structured safe errors, audit redaction |
| Free-text reference salah resolve | Employee salah department/manager | Stable tenant code, no first-name fallback |
| Reference berubah setelah preview | Commit berbeda dari preview | Snapshot hash + transactional revalidation |
| Template terlalu kompleks | Human input error | Instructions, dropdown, staged rollout, actionable errors |
| Template tidak lengkap atau vocabulary ambigu | Data salah ditempatkan atau operator menebak | Phase 12–13 field/owner matrix, Add Employee parity, HR copy review |
| Template Download disamakan dengan Employee Export | File export di-upload sebagai template | Terminologi, endpoint, filename, help, dan regression terpisah |
| Worksheet dimension hilang | Workbook valid ditolak sebelum domain validation | Safe dimension reconstruction, warning, synthetic regression |
| Blank styled rows dihitung sebagai data | False resource-limit rejection | Physical/effective metrics terpisah dan structural DoS cap |
| Validator terlalu toleran | Formula/data asing melewati contract | Toleransi hanya metadata kosmetik aman; data/security tetap strict |
| Auto-repair mengubah nilai bisnis | Silent data corruption | No value rewrite; hanya in-memory structural normalization |
| Spreadsheet editor mengubah workbook | Template gagal setelah save ulang | Phase 17 cross-editor compatibility matrix dan declared support |
| Status active tanpa readiness | Attendance/assignment inconsistency | Server-forced draft, activation flow terpisah |
| Email conflict dengan auth | Provisioning berikutnya gagal | Check employee + global auth policy before commit |
| Parser kustom OOXML | Edge case dan security tidak terukur | Pin maintained library; do not build general parser |
| SQLite lock terlalu lama | Admin operation timeout | Hard batch limits, load test, synchronous threshold |
| Cleanup menghapus file salah | Evidence hilang/cross-tenant | Random storage key, scoped cleanup, retention tests |
| Agent memperluas ke deployment/payroll | Scope dan ownership kacau | Explicit non-scope + phase gate + doc read checklist |

## 27. Definition of Done

Fitur belum selesai hanya karena file dapat di-upload. Done apabila:

- [x] Template wajib dari aplikasi benar-benar enforced.
- [x] Create-only enforced di UI, service, dan DB checks.
- [x] Seluruh supported field punya owner, mapping, validator, dan test.
- [x] Deferred/forbidden field terdokumentasi dan ditolak jelas.
- [x] Tenant isolation dan permission restricted lulus.
- [x] Preview tidak melakukan Employee mutation.
- [x] Commit atomic dan idempotent.
- [x] Employee hasil import selalu draft.
- [x] Tidak ada user/password/assignment/attendance/payroll side effect.
- [x] Error/warning actionable dan restricted value masked.
- [x] Reload, hard refresh, dan back/forward aman.
- [x] Export existing tidak berubah makna.
- [x] Targeted, regression, security, concurrency, load, dan browser E2E lulus.
- [ ] Backup/restore dan kill switch direhearsal.
- [x] Audit/metrics dapat dipakai investigasi.
- [x] Upload menghasilkan candidate buffer tanpa mutation Employee.
- [x] Hanya kandidat `NEEDS_REVIEW` yang dapat dipilih untuk approval.
- [x] Bulk approval atomic per kandidat, idempotent, dan failure-isolated.
- [x] Bulk reject bersifat soft/auditable dan memperbarui lifecycle batch.
- [x] Whole-batch discard membersihkan kandidat/child/issue/preview/file privat,
  mempertahankan tombstone audit aman, dan menolak batch `APPROVING`/`IMPORTED`.
- [x] Review Buffer filter/checkbox/reload/browser persistence lulus lokal.
- [x] Dokumentasi handover dan known limitation diperbarui.
- [x] Phase 12 forensic audit dan non-PII reproduction fixture selesai.
- [!] Seluruh field template aktif memiliki technical owner/contract; Product/HR wording
  sign-off masih pending.
- [!] Template generator ringan dan automated round-trip safe; manual validation dan
  cross-editor evidence masih pending.
- [x] Missing dimension/blank styled noise tidak menyebabkan false rejection.
- [x] Physical/effective limit terpisah tanpa melemahkan DoS/security boundary.
- [x] Error/warning/normalization mempunyai backend action yang redacted dan presentasi
  operator actionable, filter/report aman, acknowledgement/reload, serta browser proof.
- [ ] Cross-editor, hostile corpus, maximum load, downstream, dan browser gate lulus.
- [ ] Tenant UAT fresh template selesai tanpa manual repair di luar instruksi resmi.
- [ ] Phase 11 external rollout hanya resume setelah Phase 12–18 dan sign-off selesai.

## 28. Checklist Agent per Fase

Sebelum coding:

- [ ] Baca ulang source of truth pada Section 3.
- [ ] Periksa `git status` dan jangan menimpa perubahan user.
- [ ] Trace flow lintas layer dan catat canonical owner.
- [ ] Tetapkan scope fase dan non-scope.
- [ ] Catat baseline test dan known failures.
- [ ] Pastikan tidak ada keputusan bisnis baru yang diasumsikan.

Saat coding:

- [ ] Gunakan service/repository boundary.
- [ ] Jaga tenant filter di setiap query.
- [ ] Jangan log raw restricted value.
- [ ] Jangan menambah side effect operasional.
- [ ] Tambahkan failure/concurrency/security tests bersama behavior.
- [ ] Jangan memperbaiki modul lain kecuali dependency langsung dan reversible.

Sebelum menyatakan selesai:

- [ ] Jalankan targeted tests fase.
- [ ] Jalankan Employee regression relevan.
- [ ] Buktikan no partial write dan no side effect.
- [ ] Buktikan state setelah reload.
- [ ] Update roadmap execution status dan doc map bila perlu.
- [ ] Laporkan risiko/gap serta satu rekomendasi prioritas berikutnya.

## 29. Open Decision yang Tetap Memerlukan Persetujuan

Hal berikut tidak menghalangi Phase 0-10, tetapi tidak boleh diputuskan agent
secara sepihak:

- membuka update/upsert pada masa depan;
- mengaktifkan employee otomatis setelah import;
- membuat user/invitation/assignment dari batch;
- mengimpor salary/base pay;
- menerima document binaries atau link dari workbook;
- menaikkan hard limit di atas hasil load test;
- mengubah promotion atomic per kandidat menjadi background/chunked processing;
- menerima workbook pihak ketiga, contract/versi lama, atau struktur arbitrer;
  toleransi metadata kosmetik aman pada contract resmi tidak berarti menerima sheet,
  header, formula, value type, tenant, permission, atau business data arbitrer;
- memperluas import kepada client admin/site admin;
- mengubah permission/security model di luar permission additive fitur;
- melakukan schema cleanup/destructive migration pada root employee legacy.

## 30. Prioritas Eksekusi Berikutnya

Phase 0–12 dan Review Buffer Phase 1–5 memiliki evidence development lokal. Phase 13
technical field/instruction contract serta Phase 14 automated generator/UX gate juga
sudah hijau secara lokal, tetapi keduanya tetap IN_REVIEW karena Product/HR copy dan
manual validation/save-reopen lintas editor belum lengkap. Pengguna telah
mengonfirmasi download dan kenyamanan membuka workbook, tetapi menandai validasi
manual `SKIPPED` sebelum menginstruksikan Phase 15.

Phase 15 parser/validator resilience dan Phase 16 actionable repair UX selesai: missing
dimension/blank formatting menjadi accepted normalisasi teknis yang dikelompokkan satu
kali dan dikeluarkan dari laporan perbaikan operator, sedangkan sparse/out-of-contract value,
formula, security boundary, dan true resource excess tetap blocker. Operator kini dapat
memfilter issue, memakai report aman, dan menyimpan acknowledgement tanpa membuka
manifest atau log server. Konflik `EMPLOYEE_ALREADY_EXISTS` tetap create-only dan
mengarahkan perubahan Employee existing ke workflow update terpisah. Prioritas `data-integrity / operational quality` berikutnya
adalah penutupan manual Phase 17: Excel macOS, Excel Windows, serta LibreOffice atau
keputusan explicit unsupported. Review Product/HR/manual spreadsheet Phase 13–14 tetap
release gate dan tidak tertutup oleh progres teknis ini. Phase 17 harus COMPLETE
sebelum Phase 18 tenant UAT.
External rollout Phase 11 tetap HOLD sampai seluruh mandatory gate Phase 12–18,
backup/incident owner, change window, dan Product/HR/Operations/Security sign-off
selesai. Existing committed Employee tidak dibersihkan atau dipindahkan oleh hardening
ini. Purge permanen Medical Notes tetap keputusan produk/legal terpisah.
