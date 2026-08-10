---
title: "EMPLOYEE DATA CLASSIFICATION — EMPLOYEE DATA TAB 6"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# EMPLOYEE DATA CLASSIFICATION — EMPLOYEE DATA TAB 6
## HRIS GMI — Blueprint, Data Rules, and Codex Implementation Roadmap

> Status: Phase 0-14 implemented; Employee Data Tab 6 UI/domain cutover applied; two deferred items remain explicitly open
> Scope: Employee Master Data only  
> Priority: Build the classification and data foundation before advanced workflow, payroll, deployment, or automation  
> Target architecture: Modular, scalable, migration-friendly, and production-oriented

---

# 1. PURPOSE

Dokumen ini menjadi acuan utama untuk membangun klasifikasi data employee pada HRIS GMI.

Tujuan utamanya:

1. Menata seluruh data employee ke dalam enam tab inti yang jelas.
2. Menghindari satu tabel employee yang terlalu besar, sulit dirawat, dan rawan duplikasi.
3. Menyiapkan struktur data yang dapat dikembangkan ke HRIS Enterprise.
4. Menjaga agar UI form employee tetap mudah digunakan.
5. Memisahkan data satu-record, multi-record, dokumen, dan data sensitif.
6. Menjadi instruksi eksekusi bertahap untuk Codex.
7. Mencegah implementasi lompat langsung ke UI tanpa fondasi model, validasi, dan migrasi.

---

# 2. SCOPE

Employee Data Tab 6 terdiri dari enam tab binder:

1. Personal
2. Employment
3. Education & Experience
4. Payroll & Finance
5. Legal & Compliance
6. Add On

Documents tidak lagi menjadi tab berdiri sendiri. Field dan workflow document management digabungkan ke tab Add On agar binder admin employee tetap ringkas.

Untuk tahap ini, `Assignment & Deployment` belum menjadi klasifikasi utama dan akan dikerjakan sebagai modul terpisah setelah Employee Data Tab 6 stabil.

---

# 3. CORE PRINCIPLES

## 3.1 Data employee tidak boleh disimpan sebagai satu tabel raksasa

Tabel `employees` hanya menyimpan identitas utama dan status inti.

Data yang dapat memiliki lebih dari satu record harus dipisah ke tabel child, misalnya:

- pendidikan;
- pengalaman kerja;
- sertifikasi;
- anggota keluarga;
- kontak darurat;
- dokumen;
- riwayat kontrak;
- riwayat jabatan.

## 3.2 Pisahkan master data dan transactional history

Contoh:

- Jabatan aktif boleh direferensikan pada employee.
- Riwayat perubahan jabatan harus disimpan sebagai histori.
- Kontrak aktif boleh ditampilkan sebagai current contract.
- Semua kontrak lama tetap tersimpan.

## 3.3 Jangan menghapus data penting secara permanen

Gunakan pendekatan:

- `is_active`;
- `status`;
- `deleted_at`;
- soft delete;
- audit trail.

Hard delete hanya boleh untuk data demo atau data yang memang belum pernah digunakan oleh transaksi lain.

## 3.4 Data sensitif harus diproteksi

Data berikut tidak boleh ditampilkan bebas:

- NIK/KTP;
- NPWP;
- nomor rekening;
- BPJS;
- informasi medis;
- dokumen identitas;
- alamat lengkap;
- data keluarga.

Akses harus berbasis role dan kebutuhan kerja.

## 3.5 Semua enum harus konsisten

Hindari nilai bebas seperti:

- `L`, `laki`, `Pria`, `Male`;
- `aktif`, `Active`, `AKTIF`.

Gunakan nilai baku, misalnya:

```text
gender:
- male
- female

employee_status:
- draft
- active
- probation
- contract
- permanent
- suspended
- resigned
- terminated
- retired
- inactive
```

## 3.6 Nama field database menggunakan snake_case

Contoh:

```text
full_name
birth_place
birth_date
employee_number
employment_status
contract_start_date
```

Label UI boleh menggunakan Bahasa Indonesia.

---

# 4. HIGH-LEVEL DATA MODEL

```text
employees
├── employee_personal_profiles
├── employee_addresses
├── employee_family_members
├── employee_emergency_contacts
├── employee_employments
├── employee_contracts
├── employee_job_histories
├── employee_educations
├── employee_work_experiences
├── employee_certifications
├── employee_finance_profiles
├── employee_legal_compliances
├── employee_additional_profiles
├── employee_medical_notes
└── employee_documents
```

Tidak semua tabel harus langsung dibuat pada fase pertama. Implementasi harus bertahap sesuai roadmap.

---

# 5. CLASSIFICATION DETAILS

# 5.1 PERSONAL

Personal menyimpan identitas personal, alamat, keluarga, dan kontak darurat.

## 5.1.1 Basic

Field utama:

| Field | Type | Required | Notes |
|---|---|---:|---|
| employee_number | string | yes | ID internal unik |
| full_name | string | yes | Nama sesuai identitas |
| preferred_name | string | no | Nama panggilan |
| profile_photo | file reference | no | Disimpan melalui document/storage service |
| gender | enum | yes | male/female |
| birth_place | string | no | Tempat lahir |
| birth_date | date | no | Tanggal lahir |
| religion | enum/reference | no | Master reference |
| blood_type | enum | no | A/B/AB/O/unknown |
| marital_status | enum | no | single/married/divorced/widowed |
| nationality | string/reference | no | Default Indonesia |
| personal_email | email | no | Email pribadi |
| primary_phone | string | yes | Nomor HP utama |
| secondary_phone | string | no | Nomor alternatif |

## 5.1.2 Identity

| Field | Type | Required | Notes |
|---|---|---:|---|
| national_id_number | string | no | NIK/KTP, harus unik bila tersedia |
| national_id_expiry_date | date | no | Boleh null untuk seumur hidup |
| family_card_number | string | no | Nomor KK |
| tax_number | string | no | NPWP |
| mother_maiden_name | string | no | Data sensitif |

## 5.1.3 Address

Gunakan tabel terpisah karena employee dapat memiliki alamat KTP dan domisili.

| Field | Type |
|---|---|
| address_type | enum: registered/domicile/other |
| address_line | text |
| province | string/reference |
| city | string/reference |
| district | string/reference |
| subdistrict | string/reference |
| postal_code | string |
| is_primary | boolean |
| is_same_as_registered | boolean |

## 5.1.4 Family

Gunakan tabel repeatable.

| Field | Type |
|---|---|
| relationship | enum |
| full_name | string |
| gender | enum |
| birth_place | string |
| birth_date | date |
| national_id_number | string |
| is_dependent | boolean |
| notes | text |

Contoh relationship:

```text
spouse
child
father
mother
sibling
guardian
other
```

## 5.1.5 Emergency Contact

Gunakan tabel repeatable.

| Field | Type |
|---|---|
| full_name | string |
| relationship | string/enum |
| phone_number | string |
| alternate_phone | string |
| address | text |
| priority_order | integer |
| is_primary | boolean |

Minimal satu kontak darurat disarankan untuk employee aktif.

---

# 5.2 EMPLOYMENT

Employment adalah data hubungan kerja employee dengan perusahaan.

## 5.2.1 Employment Core

| Field | Type | Required |
|---|---|---:|
| employee_id | foreign key | yes |
| company_id | foreign key | yes |
| department_id | foreign key | no |
| division_id | foreign key | no |
| position_id | foreign key | no |
| job_level_id | foreign key | no |
| grade_id | foreign key | no |
| supervisor_employee_id | foreign key | no |
| manager_employee_id | foreign key | no |
| employment_type | enum | yes |
| employment_status | enum | yes |
| join_date | date | yes |
| probation_start_date | date | no |
| probation_end_date | date | no |
| permanent_date | date | no |
| work_email | email | no |
| work_phone | string | no |
| work_location_id | foreign key | no |
| default_shift_id | foreign key | no |
| cost_center_id | foreign key | no |

## 5.2.2 Contract Information

Kontrak harus berbentuk tabel repeatable karena employee dapat memiliki banyak kontrak.

| Field | Type |
|---|---|
| contract_number | string |
| contract_type | enum |
| start_date | date |
| end_date | date |
| signed_date | date |
| probation_days | integer |
| status | enum |
| document_id | foreign key |
| notes | text |

Contract status:

```text
draft
active
expired
renewed
terminated
cancelled
```

## 5.2.3 Exit / Non-active Information

| Field | Type |
|---|---|
| non_active_date | date |
| non_active_reason | enum/reference |
| resignation_date | date |
| last_working_date | date |
| exit_note | text |
| eligible_for_rehire | boolean |

## 5.2.4 Employment History

Perubahan penting harus mempunyai histori:

- department;
- division;
- position;
- grade;
- supervisor;
- employment type;
- employment status.

Field minimum histori:

```text
effective_from
effective_to
old_value
new_value
change_reason
changed_by
changed_at
```

---

# 5.3 EDUCATION & EXPERIENCE

Seluruh bagian ini bersifat repeatable.

## 5.3.1 Education

| Field | Type |
|---|---|
| education_level | enum/reference |
| institution_name | string |
| major | string |
| start_year | integer |
| graduation_year | integer |
| gpa | decimal |
| certificate_number | string |
| document_id | foreign key |
| notes | text |

## 5.3.2 Work Experience

| Field | Type |
|---|---|
| company_name | string |
| position_name | string |
| industry | string |
| start_date | date |
| end_date | date |
| is_current | boolean |
| job_description | text |
| reason_for_leaving | text |
| reference_contact | string |
| document_id | foreign key |

## 5.3.3 Certification

| Field | Type |
|---|---|
| certification_name | string |
| issuing_organization | string |
| certificate_number | string |
| issued_date | date |
| expiry_date | date |
| does_not_expire | boolean |
| verification_url | string |
| status | enum |
| document_id | foreign key |

---

# 5.4 PAYROLL & FINANCE

Pada fase Employee Data Tab 6, bagian ini hanya menyimpan profil finansial employee. Perhitungan payroll bukan scope tahap ini.

## 5.4.1 Bank Information

| Field | Type |
|---|---|
| bank_id | foreign key/reference |
| bank_branch | string |
| account_number | string |
| account_holder_name | string |
| is_primary | boolean |
| verification_status | enum |

Satu employee dapat memiliki lebih dari satu rekening, tetapi hanya satu rekening payroll utama.

## 5.4.2 Tax and Social Security

| Field | Type |
|---|---|
| tax_number | string |
| tax_status | string/reference |
| ptkp_status | enum/reference |
| bpjs_health_number | string |
| bpjs_employment_number | string |
| bpjs_health_status | enum |
| bpjs_employment_status | enum |

## 5.4.3 Payroll Profile Placeholder

Field berikut boleh disiapkan, tetapi belum digunakan menghitung payroll:

```text
payroll_group_id
salary_structure_id
payment_method
payroll_effective_date
currency
```

Data nominal gaji harus mempunyai permission lebih ketat dan sebaiknya berada pada modul payroll terpisah.

---

# 5.5 LEGAL & COMPLIANCE

Bagian ini menyimpan kelengkapan legal yang relevan terhadap pekerjaan.

## 5.5.1 General Compliance Record

Gunakan pola repeatable agar mudah menambah jenis legal baru.

| Field | Type |
|---|---|
| compliance_type | enum/reference |
| document_number | string |
| issued_date | date |
| expiry_date | date |
| issuing_authority | string |
| status | enum |
| document_id | foreign key |
| notes | text |

Contoh `compliance_type`:

```text
kta
skck
sim_a
sim_b1
sim_b2
sim_c
passport
visa
work_permit
security_license
medical_clearance
other
```

## 5.5.2 Expiry Monitoring

Sistem harus dapat menentukan:

```text
valid
expiring_soon
expired
not_required
pending_verification
```

Batas `expiring_soon` dibuat configurable, default 30 hari.

---

# 5.6 ADD ON

Bagian ini menyimpan data tambahan yang berguna untuk operasional tetapi bukan identitas utama.

## 5.6.1 Uniform and Physical Information

| Field | Type |
|---|---|
| shirt_size | string/reference |
| pants_size | string/reference |
| jacket_size | string/reference |
| shoe_size | string/reference |
| helmet_size | string/reference |
| height_cm | decimal |
| weight_kg | decimal |

## 5.6.2 Skills and Languages

Disarankan repeatable.

```text
skill_name
skill_level
language_name
language_level
notes
```

## 5.6.3 Medical Notes

Data medis harus sangat dibatasi.

| Field | Type |
|---|---|
| allergy_notes | text |
| medical_condition_notes | text |
| medication_notes | text |
| work_restriction_notes | text |
| last_medical_check_date | date |
| medical_clearance_status | enum |

Jangan menjadikan data medis sebagai informasi yang dapat dilihat semua admin.

## 5.6.4 HR Notes

```text
general_notes
internal_hr_notes
special_requirements
hobbies
```

`internal_hr_notes` wajib memakai permission khusus.

---

# 5.7 DOCUMENTS

Dokumen harus menjadi satu modul attachment terstruktur, bukan membuat satu kolom file untuk setiap jenis dokumen.

## 5.7.1 Document Entity

| Field | Type |
|---|---|
| employee_id | foreign key |
| document_type | enum/reference |
| document_name | string |
| document_number | string |
| file_path/storage_key | string |
| mime_type | string |
| file_size | integer |
| issued_date | date |
| expiry_date | date |
| verification_status | enum |
| verified_by | foreign key |
| verified_at | datetime |
| uploaded_by | foreign key |
| uploaded_at | datetime |
| is_confidential | boolean |
| notes | text |

Contoh document type:

```text
profile_photo
ktp
kk
npwp
bpjs_health
bpjs_employment
bank_book
diploma
transcript
certificate
skck
kta
sim
contract
cv
medical_document
other
```

## 5.7.2 Storage Rules

1. Jangan simpan file binary langsung di database pada tahap awal.
2. Simpan metadata di database.
3. Simpan file pada storage service/folder terkelola.
4. Nama file fisik tidak boleh menggunakan nama asli mentah.
5. Gunakan UUID atau generated storage key.
6. Validasi:
   - extension;
   - MIME type;
   - ukuran;
   - malware scan pada tahap production;
   - permission download.
7. Download file sensitif harus melalui authenticated endpoint.

---

# 6. REQUIRED VS OPTIONAL STRATEGY

Jangan membuat seluruh field wajib.

## Minimal employee creation

Field wajib pada saat membuat draft employee:

```text
employee_number
full_name
primary_phone
gender
employment_status
join_date
company_id
```

## Wajib sebelum status Active

Sistem dapat menggunakan completeness rules:

```text
national_id_number
birth_date
registered_address
primary_emergency_contact
employment_type
position_id
department_id
bank_account_or_payroll_exception
```

Aturan tersebut harus configurable karena kebutuhan tiap client berbeda.

---

# 7. UI/UX CLASSIFICATION

Halaman Employee Detail menggunakan enam tab utama:

```text
1. Personal
2. Employment
3. Education & Experience
4. Payroll & Finance
5. Legal & Compliance
6. Add On
```

Documents berada di dalam Add On. Route API dokumen tetap ada sebagai action backend upload/download/verify/archive, tetapi bukan tab binder tersendiri.

## Tab Personal

Subsection:

```text
Basic Information
Identity
Registered Address
Domicile Address
Family
Emergency Contact
```

UI pass 2026-07-13 memakai child tab Personal tahap awal:

```text
Basic Information
Identity & Address
Family Information
Emergency Contact
```

Konten child tab boleh memakai endpoint personal existing terlebih dulu. Jika endpoint detail seperti family member belum tersedia, child tab tetap dirender sebagai UI shell siap isi tanpa memaksa schema/API baru.

Default child tab UI/UX style diperbarui 2026-07-18: child tab Employee berikutnya harus mengikuti gaya Personal yang sudah disetujui. Child tab hanya menampilkan label utama 16px bold tanpa teks penjelasan tambahan, dengan tinggi minimum 56px, kartu radius 8px, border tenang, siluet panel/binder halus di kanan bawah, active state primary, dan khusus `html[data-theme="light"]` active child tab memakai gradasi calm biru-hijau-kuning lembut. Jangan menampilkan heading parent yang menduplikasi label main tab di dalam area child tab. Untuk dedicated Employee Profile, total ruang atas child content ditetapkan 20px dari padding parent 4px, padding panel aktif 10px, dan margin child shell 6px. Message container kosong tidak mengambil ruang. Seluruh override spacing ini harus berada di bawah `.employee-detail-shell` agar tidak mengubah halaman dan binder Employee lain.

## Tab Employment

Subsection:

```text
Employment Detail
Position & Organization
Contract
Reporting Line
Work Configuration
Employment History
Exit
```

## Tab Education & Experience

Subsection:

```text
Education
Work Experience
Certification
```

## Form behavior

1. Gunakan progressive disclosure.
2. Jangan tampilkan 60–100 field dalam satu layar.
3. Gunakan repeatable table + modal/drawer untuk child records.
4. Autosave belum wajib pada fase awal.
5. Tombol Save harus konsisten.
6. Tampilkan validation summary.
7. Gunakan badge kelengkapan data per tab.
8. Tampilkan perubahan belum disimpan.
9. Pisahkan read mode dan edit mode bila halaman mulai kompleks.
10. Semua form harus mobile-friendly, tetapi desktop menjadi prioritas untuk admin HR.

---

# 8. ROLE AND PERMISSION BASELINE

Contoh baseline:

| Data Area | Employee | Supervisor | HR Admin | Client Admin | System Admin |
|---|---:|---:|---:|---:|---:|
| Personal basic | own limited | limited | full | limited | full |
| Identity | own masked | no | full | masked | full |
| Family | own | no | full | no | full |
| Emergency contact | own | limited | full | limited | full |
| Employment | own read | team read | full | scoped read | full |
| Payroll & finance | own masked | no | restricted | no | restricted |
| Legal | own read | limited | full | scoped | full |
| Medical | own limited | no | restricted | no | restricted |
| Documents | own scoped | no | full | scoped | full |

Permission final harus menggunakan policy/permission service, bukan hanya menyembunyikan tombol UI.

---

# 9. VALIDATION RULES

## Global

- Trim whitespace.
- Normalisasi nomor telepon.
- Validasi email.
- Validasi tanggal.
- `end_date` tidak boleh sebelum `start_date`.
- Nomor unik dicek case-insensitive bila relevan.
- Tidak boleh mempercayai validasi frontend saja.

## Examples

```text
birth_date <= today
join_date <= last_working_date
contract_start_date <= contract_end_date
certificate_issued_date <= certificate_expiry_date
height_cm > 0
weight_kg > 0
primary emergency contact max 1
primary payroll account max 1
```

---

# 10. AUDIT REQUIREMENTS

Minimal audit fields pada setiap tabel penting:

```text
created_at
created_by
updated_at
updated_by
deleted_at
deleted_by
```

Audit log perubahan employee menyimpan:

```text
employee_id
entity_type
entity_id
action
field_name
old_value
new_value
actor_user_id
timestamp
request_id
```

Data sensitif pada audit log harus dimasking.

---

# 11. API DIRECTION

Gunakan REST resource yang modular.

Contoh:

```text
GET    /api/employees
POST   /api/employees
GET    /api/employees/{employee_id}
PATCH  /api/employees/{employee_id}

GET    /api/employees/{employee_id}/addresses
POST   /api/employees/{employee_id}/addresses
PATCH  /api/employees/{employee_id}/addresses/{address_id}

GET    /api/employees/{employee_id}/family-members
POST   /api/employees/{employee_id}/family-members

GET    /api/employees/{employee_id}/emergency-contacts
POST   /api/employees/{employee_id}/emergency-contacts

GET    /api/employees/{employee_id}/contracts
POST   /api/employees/{employee_id}/contracts

GET    /api/employees/{employee_id}/educations
POST   /api/employees/{employee_id}/educations

GET    /api/employees/{employee_id}/work-experiences
POST   /api/employees/{employee_id}/work-experiences

GET    /api/employees/{employee_id}/certifications
POST   /api/employees/{employee_id}/certifications

GET    /api/employees/{employee_id}/documents
POST   /api/employees/{employee_id}/documents
```

Jangan membuat satu endpoint yang menerima seluruh Employee Data Tab 6 sekaligus pada fase awal.

---

# 12. IMPLEMENTATION ROADMAP

# PHASE 0 — REPOSITORY AUDIT AND SAFETY BASELINE

## Goal

Memahami struktur project saat ini dan mencegah perubahan merusak fitur lama.

## Tasks

- [x] Baca README, architecture, database design, API spec, roadmap, dan project rules.
- [x] Audit struktur Flask, blueprint, model, service, route, template, CSS, dan JavaScript.
- [x] Identifikasi tabel employee yang sudah ada.
- [x] Identifikasi field employee existing.
- [x] Identifikasi dependency attendance, user/auth, assignment, payroll, dan reporting terhadap employee.
- [x] Catat route dan UI employee yang tidak boleh rusak.
- [x] Buat backup database development.
- [x] Jalankan test/baseline smoke test.
- [x] Dokumentasikan technical debt yang ditemukan.
- [x] Jangan melakukan refactor besar pada fase ini.

## Deliverables

```text
docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md
docs/08-REFERENCE/employee/EMPLOYEE_DEPENDENCY_MAP.md
```

## Acceptance Criteria

- Existing app tetap dapat dijalankan.
- Login tidak berubah.
- Attendance tidak rusak.
- Daftar employee lama tetap dapat dibuka.
- Dependency map tersedia.

---

# PHASE 1 — FINALIZE DATA CONTRACT

## Goal

Mengunci struktur Employee Data Tab 6 sebelum coding database.

## Tasks

- [x] Buat field dictionary.
- [x] Tentukan type setiap field.
- [x] Tentukan required/optional.
- [x] Tentukan enum/reference.
- [x] Tentukan unique constraint.
- [x] Tentukan masking rules.
- [x] Tentukan ownership setiap field.
- [x] Tentukan data yang single-record dan repeatable.
- [x] Tentukan retention dan soft delete.
- [x] Tentukan migration mapping dari field Excel/legacy.

## Deliverables

```text
docs/08-REFERENCE/employee/EMPLOYEE_FIELD_DICTIONARY.md
docs/08-REFERENCE/employee/EMPLOYEE_DATA_MAPPING.md
docs/90-ARCHIVE/legacy-documentation/employee/EMPLOYEE_VALIDATION_RULES.md
```

## Acceptance Criteria

- Tidak ada field tanpa definisi.
- Tidak ada dua field yang maknanya tumpang tindih.
- Field legacy memiliki target mapping atau status deprecated.
- Enum sudah dinormalisasi.

---

# PHASE 2 — DATABASE FOUNDATION

## Goal

Membuat fondasi model dan migration minimal yang aman.

## Priority tables

```text
employees
employee_personal_profiles
employee_addresses
employee_emergency_contacts
employee_employments
```

Family, education, payroll, legal, additional, dan documents belum wajib pada subfase pertama.

## Tasks

- [x] Buat schema/migration.
- [x] Tambahkan foreign key.
- [x] Tambahkan index.
- [x] Tambahkan unique constraint.
- [x] Tambahkan audit fields.
- [x] Tambahkan soft delete.
- [x] Buat repository/query layer.
- [x] Buat migration data existing.
- [x] Pastikan employee ID lama tetap dapat dipakai.
- [x] Jangan menghapus kolom legacy sebelum migrasi tervalidasi.

## Deliverables

```text
migrations/*
models/employee/*
repositories/employee/*
```

## Acceptance Criteria

- Migration up berhasil.
- Migration down/rollback strategy terdokumentasi.
- Data existing tidak hilang.
- Duplicate employee_number ditolak.
- Query list employee tetap bekerja.

---

# PHASE 3 — EMPLOYEE CORE SERVICE

## Goal

Memisahkan business logic dari route/template.

## Tasks

- [x] Buat EmployeeService.
- [x] Buat PersonalProfileService.
- [x] Buat AddressService.
- [x] Buat EmergencyContactService.
- [x] Buat validation layer.
- [x] Buat DTO/schema serialization.
- [x] Buat permission checks.
- [x] Buat audit event hooks.
- [x] Buat error response standard.

## Acceptance Criteria

- Route tidak berisi business logic berat.
- Service dapat dites tanpa render template.
- Validation server-side tersedia.
- Unauthorized update ditolak.

---

# PHASE 4 — PERSONAL UI AND API

## Goal

Menyelesaikan klasifikasi Personal secara end-to-end.

## Tasks

- [x] Employee list.
- [x] Create employee draft.
- [x] Employee detail shell.
- [x] Tab Personal.
- [x] Basic form.
- [x] Identity form.
- [x] Registered address form.
- [x] Domicile address form.
- [x] Checkbox same as registered.
- [ ] Family repeatable records.
  - Deferred: belum ada CRUD family end-to-end; jangan dicentang sampai service, API/UI, dan test tersedia.
- [x] Emergency contact repeatable records.
- [x] Validation messages.
- [x] Data completeness indicator.
- [x] Masking sensitive fields.
- [x] Mobile-responsive basic layout.

## Acceptance Criteria

- Create employee draft berhasil.
- Edit personal data berhasil.
- Address dapat lebih dari satu.
- Family dapat lebih dari satu.
- Emergency contact dapat lebih dari satu.
- Hanya satu primary emergency contact.
- Data sensitif dimasking sesuai role.

---

# PHASE 5 — EMPLOYMENT

## Goal

Menyelesaikan data hubungan kerja dan histori.

## Tasks

- [x] Employment detail.
- [x] Department/division/position references.
- [x] Job level/grade.
- [x] Employment type/status.
- [x] Join date.
- [x] Reporting line.
- [ ] Work location/default shift.
  - Deferred: tetap masuk scope Assignment & Deployment terpisah agar tidak mencampur Employee Data Tab 6 dengan histori penempatan.
- [x] Contract repeatable records.
- [x] Contract active rule.
- [x] Exit/non-active information.
- [x] Employment change history.
- [x] Prevent invalid date range.

## Acceptance Criteria

- Employee memiliki satu current employment.
- Employee dapat memiliki banyak contract records.
- Hanya satu active contract per employment context, kecuali rule bisnis mengizinkan.
- Riwayat perubahan tidak overwrite histori lama.
- Employee nonaktif tetap dapat dilihat.

---

# PHASE 6 — EDUCATION AND EXPERIENCE

## Goal

Membangun repeatable child records.

## Tasks

- [x] Education CRUD.
- [x] Work experience CRUD.
- [x] Certification CRUD.
- [x] Expiry date validation.
- [x] Optional attachment reference.
- [x] Sort records.
- [x] Empty state.
- [x] Pagination bila diperlukan.

## Acceptance Criteria

- Multiple education records didukung.
- Multiple experiences didukung.
- Multiple certifications didukung.
- Record dapat diarsipkan/soft delete.
- Tidak ada fixed field Anak1/Anak2-style pada modul ini.

---

# PHASE 7 — PAYROLL AND FINANCE PROFILE

## Goal

Membuat profil payroll tanpa membangun engine payroll.

## Tasks

- [x] Bank account CRUD.
- [x] Primary payroll account.
- [x] NPWP/PTKP.
- [x] BPJS Health.
- [x] BPJS Employment.
- [x] Masking nomor finansial.
- [x] Restricted permissions.
- [x] Payroll profile placeholder.
- [x] Verification status.

## Acceptance Criteria

- Maksimal satu primary payroll account.
- Nomor rekening dimasking untuk role non-HR.
- Data dapat disimpan tanpa menghitung payroll.
- Tidak ada formula gaji pada fase ini.

---

# PHASE 8 — LEGAL AND COMPLIANCE

## Goal

Menyelesaikan data legal secara fleksibel.

## Tasks

- [x] Compliance type master/reference.
- [x] Compliance record CRUD.
- [x] KTA.
- [x] SKCK.
- [x] SIM.
- [x] Other compliance.
- [x] Expiry status calculation.
- [x] Expiring-soon badge.
- [x] Expiry filtering.
- [x] Prepare notification hook, tetapi jangan membuat scheduler dulu.

## Acceptance Criteria

- Jenis legal baru dapat ditambah tanpa alter table besar.
- Status expired dihitung konsisten.
- Record tanpa expiry didukung.
- Filter expiring soon bekerja.

---

# PHASE 9 — ADD ON

## Goal

Menyimpan data operasional tambahan tanpa mencemari tabel utama.

## Tasks

- [x] Uniform sizes.
- [x] Height/weight.
- [x] Skills.
- [x] Languages.
- [x] General notes.
- [x] Restricted medical notes.
- [x] Field-level permissions untuk medical/internal HR notes.

## Acceptance Criteria

- Ukuran seragam tersimpan konsisten.
- Nilai fisik tervalidasi.
- Medical notes tidak terlihat oleh role tanpa permission.
- Skills/languages dapat lebih dari satu bila desain repeatable dipilih.

---

# PHASE 10 — DOCUMENT MANAGEMENT

## Goal

Membuat attachment employee yang aman dan terstruktur.

## Tasks

- [x] Document metadata table.
- [x] Upload endpoint.
- [x] Download endpoint.
- [x] Permission check.
- [x] File type validation.
- [x] File size validation.
- [x] UUID/storage key.
- [x] Document type classification.
- [x] Verification workflow basic.
- [x] Expiry date.
- [x] Confidential flag.
- [x] Soft delete.
- [x] Audit upload/download/delete.
- [x] Placeholder for antivirus scan.

## Acceptance Criteria

- File tidak dapat diakses dengan menebak static URL.
- Unauthorized download ditolak.
- File metadata tersimpan.
- Duplicate filename tidak overwrite.
- Dokumen dapat diverifikasi.
- Dokumen sensitif dapat dibatasi.

---

# PHASE 11 — EMPLOYEE COMPLETENESS AND SUMMARY

## Goal

Membuat satu tampilan ringkas tanpa menyatukan seluruh form.

## Tasks

- [x] Employee profile summary.
- [x] Completeness percentage.
- [x] Missing required data list.
- [x] Per-tab completion badge.
- [x] Active contract summary.
- [x] Expiring compliance summary.
- [x] Latest education/certification summary.
- [x] Document status summary.

## Acceptance Criteria

- Summary tidak memuat semua field mentah.
- Completeness dihitung melalui rule service.
- Missing data actionable.
- Query tidak menyebabkan N+1 berlebihan.

---

# PHASE 12 — SEARCH, FILTER, AND EXPORT

## Goal

Mempermudah operasional HR.

## Tasks

- [x] Search employee number/name/phone.
- [x] Filter status.
- [x] Filter department/position.
- [x] Filter contract expiry.
- [x] Filter compliance expiry.
- [x] Pagination.
- [x] Sorting.
- [x] Export CSV/XLSX sesuai permission.
- [x] Masking pada export.
- [x] Audit export.

## Acceptance Criteria

- Search cepat pada data development target.
- Pagination server-side.
- Export tidak membocorkan field restricted.
- Filter dapat dikombinasikan.

---

# PHASE 13 — TESTING AND HARDENING

## Goal

Memastikan modul tidak hanya terlihat selesai, tetapi benar-benar aman dan stabil.

## Tasks

- [x] Unit test service.
- [x] Integration test API.
- [x] Permission test.
- [x] Validation test.
- [x] Migration test.
- [x] Upload security test.
- [x] Sensitive-data masking test.
- [x] N+1 query audit.
- [x] Index review.
- [x] Error handling.
- [x] CSRF review.
- [x] File path traversal test.
- [x] Regression attendance/auth.
- [x] Mobile UI smoke test.
- [x] Accessibility basic check.

## Acceptance Criteria

- Semua test critical lulus.
- Tidak ada regression login dan attendance.
- Tidak ada sensitive field exposure.
- Tidak ada direct unauthenticated file access.
- Migration diuji pada copy database.

---

# PHASE 14 — DOCUMENTATION AND HANDOVER

## Tasks

- [x] Update README.
- [x] Update architecture.
- [x] Update database design.
- [x] Update API spec.
- [x] Update role permission matrix.
- [x] Update changelog.
- [x] Tambahkan setup migration.
- [x] Tambahkan backup/rollback procedure.
- [x] Tambahkan known limitations.
- [x] Tambahkan next-step recommendation untuk Assignment & Deployment.

## Deliverables

```text
README.md
ARCHITECTURE.md
DATABASE_DESIGN.md
API_SPEC.md
SECURITY.md
CHANGELOG.md
docs/employee/*
```

---

# 13. IMPLEMENTATION ORDER — DO NOT SKIP

Codex wajib mengikuti urutan:

```text
Audit
→ Data Contract
→ Database Foundation
→ Service Layer
→ Personal
→ Employment
→ Education & Experience
→ Payroll & Finance
→ Legal & Compliance
→ Add On
→ Documents
→ Summary
→ Search/Export
→ Testing/Hardening
→ Documentation
```

Dilarang mengerjakan semua tab sekaligus.

---

# 14. CODEX EXECUTION PROMPT

Salin prompt berikut ke Codex.

---

## MASTER PROMPT FOR CODEX

You are implementing the Employee Data Tab 6 classification for the HRIS GMI repository.

Read this document completely before changing code:

```text
docs/employee/EMPLOYEE_CORE_7_IMPLEMENTATION_ROADMAP.md
```

Also read all existing project foundation documents, especially:

```text
README.md
ARCHITECTURE.md
DATABASE_DESIGN.md
API_SPEC.md
FEATURE_MATRIX.md
UI_FLOW.md
ROADMAP.md
CHANGELOG.md
GIT_WORKFLOW.md
```

If any listed file does not exist, record it in the audit. Do not invent its contents.

## Main objective

Build a modular and scalable employee master data foundation using these six binder tabs:

```text
1. Personal
2. Employment
3. Education & Experience
4. Payroll & Finance
5. Legal & Compliance
6. Add On
```

Document fields and actions belong inside Add On; do not expose Documents as a separate binder tab.

## Critical constraints

1. Do not implement all phases at once.
2. Start from Phase 0 only.
3. Do not modify login UI, login slider, login CSS, or login JavaScript unless a verified employee dependency requires it.
4. Do not break attendance, leave, manual attendance, authentication, current dashboard routing, or existing employee references.
5. Do not delete legacy employee fields before migration and verification.
6. Do not create one giant employee table.
7. Repeatable data must use child tables.
8. Business logic must not be placed directly inside route handlers.
9. Server-side validation is mandatory.
10. Sensitive data must be masked and permission-protected.
11. File documents must not be publicly exposed through predictable static URLs.
12. Use migrations. Do not alter a production-like database manually.
13. Keep backward compatibility during the transition.
14. Use snake_case for database fields.
15. Avoid unrelated refactors.
16. Every phase must include tests and documentation updates.
17. Stop after completing the requested phase and report the result.
18. Do not continue automatically to the next phase.

## Working method

For each phase:

1. Inspect existing code.
2. Write a concise implementation plan.
3. List files to create or modify.
4. Implement only the current phase.
5. Add or update tests.
6. Run relevant tests.
7. Run regression smoke checks.
8. Update documentation.
9. Report:
   - what changed;
   - files changed;
   - database impact;
   - tests executed;
   - results;
   - risks;
   - remaining technical debt;
   - recommended next phase.
10. Stop.

## Current execution request

Execute:

```text
PHASE 0 — REPOSITORY AUDIT AND SAFETY BASELINE
```

Required deliverables:

```text
docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md
docs/08-REFERENCE/employee/EMPLOYEE_DEPENDENCY_MAP.md
```

The audit must cover:

- current employee model/table/schema;
- all employee fields found;
- employee-related routes;
- templates and JavaScript;
- dependencies from attendance;
- dependencies from auth/users;
- dependencies from assignment/client/site;
- dependencies from payroll/reporting if present;
- database type and migration mechanism;
- current test coverage;
- risk of changing employee identifiers;
- risk of moving existing columns;
- recommended backward-compatible migration strategy;
- files that must not be changed during initial implementation.

Do not create the new Employee Data Tab 6 schema yet during Phase 0.

At the end, provide a readiness verdict:

```text
READY FOR PHASE 1
READY WITH BLOCKERS
NOT READY
```

Explain the verdict with evidence from the repository.

---

# 15. PHASE-SPECIFIC CODEX PROMPTS

Gunakan prompt berikut setelah fase sebelumnya selesai dan direview.

## Prompt Phase 1

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 1 — FINALIZE DATA CONTRACT only.

Read:
- EMPLOYEE_CORE_7_IMPLEMENTATION_ROADMAP.md
- EMPLOYEE_CURRENT_STATE_AUDIT.md
- EMPLOYEE_DEPENDENCY_MAP.md

Produce:
- EMPLOYEE_FIELD_DICTIONARY.md
- EMPLOYEE_DATA_MAPPING.md
- EMPLOYEE_VALIDATION_RULES.md

Do not create migrations or modify runtime code yet.

Map every legacy employee field to:
- target entity;
- target field;
- data type;
- required/optional;
- uniqueness;
- sensitivity;
- masking rule;
- migration transformation;
- deprecated status if applicable.

Stop after Phase 1 and report readiness for Phase 2.
```

## Prompt Phase 2

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 2 — DATABASE FOUNDATION only.

Implement only:
- employees
- employee_personal_profiles
- employee_addresses
- employee_emergency_contacts
- employee_employments

Requirements:
- migrations;
- audit fields;
- soft delete;
- foreign keys;
- indexes;
- unique employee_number;
- backward-compatible migration;
- no legacy column deletion;
- repository/query layer;
- migration and regression tests.

Do not build the full UI.
Stop after Phase 2.
```

## Prompt Phase 3

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 3 — EMPLOYEE CORE SERVICE only.

Build:
- EmployeeService
- PersonalProfileService
- AddressService
- EmergencyContactService
- validation schemas/DTOs
- permission checks
- standard service errors
- audit hooks

Keep route handlers thin.
Do not build remaining Employee Data Tab 6 modules.
Stop after Phase 3.
```

## Prompt Phase 4

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 4 — PERSONAL UI AND API only.

Build the Personal tab end-to-end:
- basic;
- identity;
- registered address;
- domicile address;
- family members;
- emergency contacts;
- validation;
- masking;
- completeness indicator.

Use repeatable records for family and emergency contacts.
Do not start Employment UI.
Stop after Phase 4.
```

## Prompt Phase 5

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 5 — EMPLOYMENT only.

Build:
- employment detail;
- organization references;
- reporting line;
- work configuration;
- repeatable contracts;
- exit information;
- employment history.

Preserve historical records.
Do not overwrite old contracts or job history.
Stop after Phase 5.
```

## Prompt Phase 6

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 6 — EDUCATION AND EXPERIENCE only.

Build repeatable CRUD for:
- education;
- work experience;
- certification.

Include validation, sorting, soft delete, and optional document references.
Stop after Phase 6.
```

## Prompt Phase 7

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 7 — PAYROLL AND FINANCE PROFILE only.

Build:
- bank accounts;
- one primary payroll account;
- NPWP/PTKP;
- BPJS Health;
- BPJS Employment;
- restricted permissions;
- masked output;
- payroll profile placeholders.

Do not implement salary calculation or payroll engine.
Stop after Phase 7.
```

## Prompt Phase 8

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 8 — LEGAL AND COMPLIANCE only.

Use a generic repeatable compliance model supporting:
- KTA;
- SKCK;
- SIM;
- passports/permits;
- other compliance types.

Implement expiry status and expiring-soon filtering.
Do not implement background notifications yet.
Stop after Phase 8.
```

## Prompt Phase 9

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 9 — ADD ON only.

Build:
- uniform sizes;
- physical data;
- skills;
- languages;
- general HR notes;
- restricted medical notes.

Apply field-level permissions for sensitive notes.
Stop after Phase 9.
```

## Prompt Phase 10

```text
Continue the Employee Data Tab 6 roadmap.

Execute PHASE 10 — DOCUMENT MANAGEMENT only.

Build secure employee document management:
- metadata;
- private upload;
- authenticated download;
- UUID storage key;
- MIME and size validation;
- verification;
- expiry;
- confidential flag;
- audit logging;
- soft delete.

Files must not be directly public through predictable static URLs.
Stop after Phase 10.
```

## Prompt Phase 11–14

```text
Continue the Employee Data Tab 6 roadmap.

Execute only the next incomplete phase.

Do not combine phases.
Follow all acceptance criteria.
Run tests and regression checks.
Update documentation.
Stop and report before proceeding.
```

---

# 16. DEFINITION OF DONE

Employee Data Tab 6 dianggap selesai apabila:

- [x] Semua enam tab tersedia.
- [x] Documents digabung ke Add On dan tidak tampil sebagai tab binder terpisah.
- [x] Data repeatable memakai child tables.
- [x] Employee existing berhasil dimigrasi.
- [x] Attendance dan auth tetap berjalan.
- [x] Data sensitif memiliki permission dan masking.
- [x] Dokumen tidak publik.
- [x] Audit trail tersedia.
- [x] Validation server-side lengkap.
- [x] Search dan filter tersedia.
- [x] Regression tests lulus.
- [x] Dokumentasi sinkron.
- [x] Tidak ada tabel employee raksasa tanpa struktur.
- [x] Tidak ada fixed columns untuk data yang seharusnya repeatable.
- [x] Tidak ada hard delete sembarangan.
- [x] Tidak ada business logic berat dalam route.
- [x] Tidak ada perubahan scope menuju Assignment & Deployment sebelum Employee Data Tab 6 stabil.

Refinement note 2026-07-15: Family Members gap ditutup dengan repeatable `employee_family_members` service/table, detail API create/update/archive, legacy family contact backfill, post-create sync, dan masking sensitive national ID. Work Experience, Medical, dan Document child tabs sudah diperluas mengikuti service fields yang ada. Employment display/project fallback persistence juga ditutup secara additive di `employee_employments` untuk `department_name`, `position_name`, `job_level_name`, `project_or_division_name`, dan `exit_reason`. Field tersebut tetap employee-only snapshot sampai master/reference atau Assignment & Deployment dibuka eksplisit.

---

# 17. NEXT MODULE AFTER EMPLOYEE DATA TAB 6

Setelah Employee Data Tab 6 stabil, modul berikutnya yang direkomendasikan:

```text
Assignment & Deployment
```

Scope awal:

- client;
- site;
- project;
- placement;
- position at site;
- shift assignment;
- supervisor assignment;
- placement start/end;
- transfer/mutation history;
- deployment status.

Modul tersebut harus mereferensikan employee, bukan mencampur field penempatan ke profil personal employee.

---

# 18. FINAL ARCHITECTURE DIRECTION

```text
Employee Core
├── Personal
├── Employment
├── Education & Experience
├── Payroll & Finance
├── Legal & Compliance
└── Add On
    └── Documents

Operational Modules
├── Assignment & Deployment
├── Attendance
├── Leave
├── Scheduling
├── Payroll
├── Performance
└── Reporting
```

Employee Core adalah fondasi identitas dan hubungan kerja.

Assignment, Attendance, Payroll, dan modul operasional lainnya menggunakan employee sebagai referensi. Jangan membalik arsitektur dengan menaruh seluruh proses operasional di tabel employee.
