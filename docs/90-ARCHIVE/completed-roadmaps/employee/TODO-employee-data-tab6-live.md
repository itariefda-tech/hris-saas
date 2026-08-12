---
title: "TODO - Employee Data Tab 6 Live Resume"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# TODO - Employee Data Tab 6 Live Resume

Last updated: 2026-07-15
Current phase: Phase 14 - Documentation and Handover, complete and scope closed
Main roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`

## Current Goal

Menerapkan Employee Data Tab 6 secara bertahap dari dokumen 82. Phase 0 sampai Phase 14 sudah selesai; rekomendasi berikutnya audit terpisah Assignment & Deployment.

Assignment & Deployment sudah dipisahkan ke `docs/90-ARCHIVE/completed-roadmaps/assignment/TODO-assignment-deployment-live.md`; perubahan lanjutan tidak boleh membuka kembali scope Employee Data Tab 6.

UI correction 2026-07-12: Employee Data Tab 6 sekarang memiliki dedicated Employee Detail route dengan enam primary binder tabs, lazy loading, action form repeatable, document upload/verify/download, dan archive action. Modal Employee Data Tab 6 lama sudah dihapus dari Employee List. Catatan implementasi: `docs/08-REFERENCE/employee/EMPLOYEE_DATA_TAB6_DEDICATED_DETAIL_UI.md`.

UI/domain correction 2026-07-13: binder Employee Data dipadatkan dari 7 menjadi 6 tab. Documents digabung ke Add On; `?tab=documents` dinormalisasi ke `additional-information` untuk compatibility link lama. Label `Information` dihapus dari main binder tab: `Personal`, `Employment`, dan `Add On`.

Personal child tab UI pass 2026-07-13: tab Personal sekarang merender empat child tab sesuai rancangan bertahap: `Basic Information`, `Identity & Address`, `Family Information`, dan `Emergency Contact`. Konten Basic, Identity & Address, dan Emergency memakai endpoint personal existing pada detail route; Family dirender sebagai panel siap isi bila endpoint family belum tersedia. Employee List/Create binder juga sudah menampilkan child tab Personal yang sama agar perubahan terlihat langsung di `/dashboard/admin/employees`.

Child tab style default diperbarui 2026-07-18: gaya child tab Personal dikunci sebagai default untuk child tab Employee berikutnya. Child tab hanya menampilkan label utama 16px bold tanpa teks penjelasan tambahan, dengan tinggi minimum 56px, kartu radius 8px, border tenang, siluet panel/binder halus, active state primary, dan khusus light theme active child tab memakai gradasi calm biru-hijau-kuning lembut. Jangan tampilkan heading parent yang menduplikasi label main tab di area child tab. Spacing dedicated Employee Profile dikunci pada total ruang atas 20px (parent 4px, panel aktif 10px, child shell 6px); message container kosong disembunyikan. Override spacing harus tetap di-scope dengan `.employee-detail-shell` agar tidak mengubah List/Add/Edit Employee atau binder lain.

Outsource client field mapping 2026-07-14: 69 field spreadsheet calon pengguna sudah dipetakan ke Employee Data Tab 6 di `docs/08-REFERENCE/employee/EMPLOYEE_DATA_MAPPING.md`. Keputusan abu-abu dikunci sementara untuk uji manual UI/UX: `NPWP` ke Legal & Compliance dengan referensi lintas payroll/identity, `Divisi_Project` ke Employment > Work Information, `Status_Bekerja` ke Employment Detail, `Gol_Darah` tetap Personal Basic, `No_BPJS_Kesahatan` dinormalisasi ke `No_BPJS_Kesehatan` di Legal & Compliance, `KET` ke Add On > Notes, dan field anak/pasangan menjadi repeatable Family Information.

UI distribution pass 2026-07-14: mapping 69 field outsource sudah didistribusikan ke dashboard admin Employee Data Tab 6. Create binder sekarang memiliki 14 child tab: Personal 4, Employment 3, Education & Experience 3, dan Add On 4. Detail route juga memakai child shell untuk Employment, Education & Experience, dan Add On selain Personal. Payroll & Finance serta Legal & Compliance menampilkan field mapping domainnya langsung pada panel utama. Field yang belum punya persistence service khusus ditampilkan sebagai UI/readiness shell dengan nama target stabil untuk uji manual sebelum backend/schema pass lanjutan.

Field logic and persistence audit 2026-07-14: jalur 69 field sudah diaudit di `docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_FIELD_LOGIC_PERSISTENCE_AUDIT.md`. Kesimpulan: banyak field sudah tampil di UI, tetapi create route masih legacy-subset. Next implementation pass yang direkomendasikan adalah post-create Employee Data Tab 6 sync layer untuk menulis field yang sudah didukung service/table ke personal profile, address, emergency, employment, education/certification, payroll/bank, legal compliance, dan add-on profile. Family members/work experience/detail document refinement bisa menjadi pass berikutnya.

Post-create persistence sync 2026-07-14: admin create Employee sekarang memperluas `_parse_employee_form()` untuk field create Tab 6 yang sudah tampil, lalu setelah root employee dibuat menjalankan sync service-table Employee Data Tab 6. Sync menulis Personal profile, registered address, emergency contact, Employment detail, Education latest row, Certification latest row, Payroll profile, Bank account, Legal compliance KTP/NPWP/BPJS/KTA/SKCK/SIM, dan Add On physical/notes. Compliance types `ktp`, `npwp`, `bpjs_kesehatan`, dan `bpjs_tk` ditambahkan secara additive ke validation dan seed. Test `test_employee_create_syncs_visible_tab6_fields_to_service_tables` menjaga jalur ini.

Family + Work Experience + Medical/Document refinement 2026-07-15: Personal > Family sekarang punya repeatable `employee_family_members` service/table, detail API create/update/archive, legacy family contact backfill, post-create sync, masking `national_id_number`, dan UI form pada child tab Family. Education & Experience > Work Experience UI detail diperluas mengikuti service fields (`industry`, `job_description`, `reason_for_leaving`, `reference_contact`, `document_id`, `sort_order`). Add On > Medical menampilkan `medication_notes`; Add On > Document upload menampilkan `issued_date`, `verification_status`, dan `notes`. Test Phase 2/6/9/10 targeted lulus.

Recommended next step 2026-07-15: lakukan audit kecil Employment display/project persistence khusus field `Departement`, `Jabatan`, `Level_Jabatan`, `Divisi_Project`, dan `Ket_NonAktif`. Putuskan apakah memakai fallback display columns additive di `employee_employments` atau menunggu master/reference/Assignment & Deployment. Jangan melebar ke Assignment & Deployment kecuali user eksplisit membuka scope itu.

Employment fallback display persistence 2026-07-15: keputusan yang dipilih adalah menyimpan dulu sebagai fallback display columns additive di `employee_employments`. Kolom `department_name`, `position_name`, `job_level_name`, `project_or_division_name`, dan `exit_reason` sekarang tersedia di schema Phase 5, validasi/service `EmploymentService`, detail edit API, dan post-create Employee Data Tab 6 sync. Field ini tetap snapshot employee-only sampai master/reference atau Assignment & Deployment dibuka eksplisit.

Recommended next step 2026-07-15 follow-up: lakukan manual UX validation untuk create + detail edit pada Family, Employment fallback fields, Work Experience, Medical, dan Document metadata. Jika oke, jalankan final regression Employee Data Tab 6 dan tutup roadmap employee-specific sebelum pindah modul.

Personal UX correction 2026-07-12: tab Personal sekarang memiliki child tab shell `Basic`, `Identity & Address`, `Family`, dan `Emergency Contact` dengan URL state `section=...`. Pass ini hanya mengunci UI/UX structure; field content detail akan dipetakan setelah struktur disetujui.

## Last Recovered Prompt

Prompt terakhir yang berkaitan dengan implementasi Phase 0-1:

```text
lanjut group employee dengan membaca dan memahami 82, lalu terapkan dari phase 0 sampai phase 1, setelah selesai bantu rekomendasikan apa step selanjutnya, semua output direkam sebagai gi live nya di TODO md karena khawatir sering mati listrik dan mati internet sehingga bisa lanjut proses yang terputus
```

Prompt teknis Phase 1 dari dokumen 82:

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

## Live Progress

- [x] Membaca dokumen 82 bagian tujuan, scope, Employee Data Tab 6, prinsip data, UI/UX, role baseline, validation, audit, API direction, dan roadmap Phase 0-1.
- [x] Menetapkan batas kerja sesi: tidak membuat schema Employee Data Tab 6 baru, tidak refactor besar, tidak mengubah sidebar.
- [x] Phase 0 - audit repo dan safety baseline.
- [x] Membuat backup database development: `backups/presensi_employee_core7_phase0_20260710.db`.
- [x] Membuat `docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md`.
- [x] Membuat `docs/08-REFERENCE/employee/EMPLOYEE_DEPENDENCY_MAP.md`.
- [x] Phase 1 - finalize data contract.
- [x] Membuat `docs/08-REFERENCE/employee/EMPLOYEE_FIELD_DICTIONARY.md`.
- [x] Membuat `docs/08-REFERENCE/employee/EMPLOYEE_DATA_MAPPING.md`.
- [x] Membuat `docs/90-ARCHIVE/legacy-documentation/employee/EMPLOYEE_VALIDATION_RULES.md`.
- [x] Validasi akhir.
- [x] Review kontrak Phase 1 sebelum Phase 2: kontrak layak lanjut dengan guardrail additive, `nik` sebagai `employee_number`, `email` sebagai compatibility key, dan Assignment & Deployment tetap modul terpisah.
- [x] Phase 2 - database foundation additive.
- [x] Membuat schema/migration Employee Data Tab 6 prioritas di `_ensure_employee_core7_phase2_schema(conn)`.
- [x] Membuat repository/query layer ringan:
  - `models/employee/core.py`
  - `repositories/employee/core_repository.py`
- [x] Membuat migration note:
  - `migrations/20260710_employee_core7_phase2.sql`
  - `docs/08-REFERENCE/employee/EMPLOYEE_PHASE2_DATABASE_FOUNDATION.md`
- [x] Membuat migration/regression tests:
  - `tests/test_employee_core7_phase2.py`
- [x] Menerapkan migration additive ke DB lokal via `_init_db()`.
- [x] Validasi akhir Phase 2.
- [x] Review hasil Phase 2: schema additive, rollback note, repository query, dan regression test sudah cukup untuk lanjut Phase 3.
- [x] Phase 3 - Employee Core Service.
- [x] Membuat service layer: EmployeeService, PersonalProfileService, AddressService, EmergencyContactService, dan EmploymentService.
- [x] Membuat DTO/schema serialization dan validation layer.
- [x] Membuat permission checks.
- [x] Membuat audit hook standar yang injectable.
- [x] Membuat standard service errors.
- [x] Membuat regression tests Phase 3.
- [x] Validasi akhir Phase 3.
- [x] Review hasil Phase 3: service layer, validation, permission check, audit hook, dan test sudah cukup untuk mulai Phase 4 terbatas.
- [x] Phase 4 - Personal UI and API terbatas.
- [x] Detail shell dan tab Personal pada Employee admin.
- [x] API detail Personal terhubung ke service layer.
- [x] API update basic/identity/address/emergency terhubung ke service layer.
- [x] Masking sensitive fields untuk identity.
- [x] Regression tests Phase 4.
- [x] Validasi akhir Phase 4.
- [x] User confirm 2026-07-10: review manual tidak wajib dilakukan sebelum lanjut; Phase 4 dianggap cukup untuk lanjut Phase 5.
- [x] Phase 5 - Employment.
- [x] Employment detail API terhubung ke service layer.
- [x] Employment update API untuk status/type/date/reporting/work contact.
- [x] Contract repeatable records minimal.
- [x] Employment tab UI terbatas di admin Employee.
- [x] Date validation untuk probation/permanent/last working/contract.
- [x] Regression tests Phase 5.
- [x] Validasi akhir Phase 5.
- [x] Phase 6 - Education and Experience.
- [x] Additive schema untuk education, work experience, dan certification.
- [x] Service layer repeatable CRUD + soft delete/archive.
- [x] API detail/create/archive terhubung ke service layer.
- [x] Education & Experience tab UI terbatas di admin Employee.
- [x] Expiry/date/year validation dan optional document reference.
- [x] Sorting dan empty state.
- [x] Regression tests Phase 6.
- [x] Validasi akhir Phase 6.
- [x] Phase 7 - Payroll and Finance Profile.
- [x] Additive schema untuk bank accounts dan payroll finance profile.
- [x] Service layer bank account CRUD/profile update.
- [x] API detail/create/archive terhubung ke service layer.
- [x] Masking nomor finansial sensitif.
- [x] Restricted permission untuk reveal sensitive.
- [x] Primary payroll account rule.
- [x] Payroll profile placeholder tanpa payroll engine.
- [x] Regression tests Phase 7.
- [x] Validasi akhir Phase 7.
- [x] Phase 8 - Legal and Compliance.
- [x] Compliance type master/reference.
- [x] Generic repeatable compliance record CRUD.
- [x] KTA/SKCK/SIM/passport/permit/other compliance support.
- [x] Expiry status calculation.
- [x] Expiring-soon filtering.
- [x] Notification hook placeholder tanpa scheduler.
- [x] Legal & Compliance tab UI terbatas di admin Employee.
- [x] Regression tests Phase 8.
- [x] Validasi akhir Phase 8.
- [x] Phase 9 - Add On.
- [x] Additive schema untuk additional profile, medical notes, skills, dan languages.
- [x] Service layer additional profile + repeatable skills/languages.
- [x] Field-level permission untuk medical/internal HR notes.
- [x] API detail/update/create/archive terhubung ke service layer.
- [x] Additional tab UI terbatas di admin Employee.
- [x] Validasi uniform/physical data.
- [x] Regression tests Phase 9.
- [x] Validasi akhir Phase 9.
- [x] Phase 10 - Document Management.
- [x] Additive document metadata table.
- [x] Private upload dengan UUID/storage key.
- [x] Authenticated download endpoint.
- [x] MIME/extension/size validation.
- [x] Verification, expiry, confidential flag.
- [x] Audit upload/download/delete.
- [x] Soft delete/archive.
- [x] Antivirus scan placeholder.
- [x] Documents UI terbatas di admin Employee, sekarang berada di Add On.
- [x] Regression tests Phase 10.
- [x] Validasi akhir Phase 10.
- [x] Phase 11 - Employee Completeness and Summary.
- [x] Phase 12 - Search, Filter, and Export.
- [x] Phase 13 - Testing and Hardening.
- [x] Phase 14 - Documentation and Handover.
- [x] Migration, backup/rollback, changelog, limitations, dan rekomendasi Assignment & Deployment terdokumentasi.
- [x] Post-handover UI cleanup - enam tab binder Employee dipindahkan tuntas ke dedicated detail route.
- [x] Hapus modal Employee Data Tab 6 legacy dari `templates/dashboard/admin_employees.html`.
- [x] Detail binder sekarang memegang repeatable child actions, compliance filters, document upload/verify/download, dan archive actions.
- [x] Personal child tab shell selesai untuk Basic, Identity & Address, Family, dan Emergency.
- [x] Employee Data Tab 6 cutover: enam tab binder, Documents digabung ke Add On, label `Information` dihapus dari tab.
- [x] Personal child tab design pass: Basic Information, Identity & Address, Family Information, dan Emergency Contact tampil di Employee Detail dan Employee List/Create binder.

## Validation Log

- [x] `python3 -m py_compile app.py`
- [x] Flask runtime Jinja load:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase11.py tests/test_employee_core7_phase12.py tests/test_employee_core7_phase13.py -q` -> 7 passed
- [x] Employee Data Tab 6 Phase 2-13 total -> 39 passed
- [x] `python3 -m py_compile app.py`
- [x] `python3 -m py_compile app.py models/employee/core.py repositories/employee/core_repository.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py -q` -> 4 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 5 passed
- [x] `python3 -m py_compile services/employee/core_service.py services/employee/errors.py services/employee/permissions.py services/employee/validation.py tests/test_employee_core7_phase3.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase3.py -q` -> 5 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 10 passed
- [x] `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py tests/test_employee_core7_phase4.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase4.py -q` -> 4 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_employee_core7_phase4.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 14 passed
- [x] Flask runtime Jinja load setelah Phase 4:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py tests/test_employee_core7_phase5.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase5.py -q` -> 4 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_employee_core7_phase4.py tests/test_employee_core7_phase5.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 18 passed
- [x] Flask runtime Jinja load setelah Phase 5:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`
- [x] `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py tests/test_employee_core7_phase6.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase6.py -q` -> 3 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_employee_core7_phase4.py tests/test_employee_core7_phase5.py tests/test_employee_core7_phase6.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 21 passed
- [x] Flask runtime Jinja load setelah Phase 6:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`
- [x] `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py tests/test_employee_core7_phase7.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase7.py -q` -> 3 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_employee_core7_phase4.py tests/test_employee_core7_phase5.py tests/test_employee_core7_phase6.py tests/test_employee_core7_phase7.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 24 passed
- [x] Flask runtime Jinja load setelah Phase 7:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`
- [x] `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py tests/test_employee_core7_phase8.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase8.py -q` -> 3 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_employee_core7_phase4.py tests/test_employee_core7_phase5.py tests/test_employee_core7_phase6.py tests/test_employee_core7_phase7.py tests/test_employee_core7_phase8.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 27 passed
- [x] Flask runtime Jinja load setelah Phase 8:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`
- [x] `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py tests/test_employee_core7_phase9.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase9.py -q` -> 3 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_employee_core7_phase4.py tests/test_employee_core7_phase5.py tests/test_employee_core7_phase6.py tests/test_employee_core7_phase7.py tests/test_employee_core7_phase8.py tests/test_employee_core7_phase9.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 30 passed
- [x] Flask runtime Jinja load setelah Phase 9:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`
- [x] `python3 -m py_compile app.py services/employee/core_service.py services/employee/validation.py tests/test_employee_core7_phase10.py`
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase10.py -q` -> 3 passed
- [x] `.venv/bin/python -m pytest tests/test_employee_core7_phase2.py tests/test_employee_core7_phase3.py tests/test_employee_core7_phase4.py tests/test_employee_core7_phase5.py tests/test_employee_core7_phase6.py tests/test_employee_core7_phase7.py tests/test_employee_core7_phase8.py tests/test_employee_core7_phase9.py tests/test_employee_core7_phase10.py tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q` -> 33 passed
- [x] Flask runtime Jinja load setelah Phase 10:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`

Catatan: validasi Jinja standalone tanpa Flask app context gagal untuk `dashboard/client.html` karena filter runtime `ddmmyyyy` tidak tersedia di environment polos. Validasi diulang melalui `create_app().jinja_env` dan berhasil.

## Files Produced

```text
docs/90-ARCHIVE/superseded-audits/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md
docs/08-REFERENCE/employee/EMPLOYEE_DEPENDENCY_MAP.md
docs/08-REFERENCE/employee/EMPLOYEE_FIELD_DICTIONARY.md
docs/08-REFERENCE/employee/EMPLOYEE_DATA_MAPPING.md
docs/90-ARCHIVE/legacy-documentation/employee/EMPLOYEE_VALIDATION_RULES.md
docs/08-REFERENCE/employee/EMPLOYEE_PHASE2_DATABASE_FOUNDATION.md
migrations/20260710_employee_core7_phase2.sql
models/employee/core.py
repositories/employee/core_repository.py
tests/test_employee_core7_phase2.py
services/employee/core_service.py
services/employee/errors.py
services/employee/permissions.py
services/employee/validation.py
tests/test_employee_core7_phase3.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE3_CORE_SERVICE.md
docs/08-REFERENCE/employee/EMPLOYEE_PHASE4_PERSONAL_UI_API.md
tests/test_employee_core7_phase4.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE5_EMPLOYMENT.md
tests/test_employee_core7_phase5.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE6_EDUCATION_EXPERIENCE.md
tests/test_employee_core7_phase6.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE7_PAYROLL_FINANCE_PROFILE.md
tests/test_employee_core7_phase7.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE8_LEGAL_COMPLIANCE.md
tests/test_employee_core7_phase8.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE9_ADD_ON.md
tests/test_employee_core7_phase9.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE10_DOCUMENT_MANAGEMENT.md
tests/test_employee_core7_phase10.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE11_COMPLETENESS_SUMMARY.md
tests/test_employee_core7_phase11.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE12_SEARCH_FILTER_EXPORT.md
tests/test_employee_core7_phase12.py
docs/08-REFERENCE/employee/EMPLOYEE_PHASE13_TESTING_HARDENING.md
tests/test_employee_core7_phase13.py
docs/07-EVIDENCE/completion-records/employee/EMPLOYEE_PHASE14_DOCUMENTATION_HANDOVER.md
```

## Resume Notes

- Employee group UI implementation harus mengikuti Employee Data Tab 6, tetapi Phase 0-1 hanya mengunci fondasi dan kontrak.
- Assignment & Deployment tetap modul terpisah sesuai dokumen 82, bukan klasifikasi utama Employee Data Tab 6.
- Data sensitif harus dimasking dan permission-protected pada fase implementasi berikutnya.
- Jangan drop/rename kolom legacy `employees` pada Phase 2. Gunakan migration additive, backfill idempotent, dan fallback read.
- Field `nik` saat ini diperlakukan sebagai `employee_number`, bukan `national_id_number`.
- Field `site_id`, `client_id`, dan `branch_id` tetap compatibility/deployment fallback, bukan Employee Data Tab 6.

## Recommended Next Step

Review dan approve kontrak Phase 1 terlebih dahulu, terutama keputusan:

- `nik` menjadi `employee_number`.
- `email` tetap compatibility key untuk login, assignment, attendance, payroll, dan report.
- Assignment & Deployment tidak masuk Employee Data Tab 6.
- Sensitive fields wajib masking sebelum UI Employee Data Tab 6.

Setelah disetujui, lanjut ke Phase 2 - Database Foundation dengan migration additive, bukan refactor besar.

## Phase 2 Execution Notes

- Scope Phase 2 hanya:
  - `employees`
  - `employee_personal_profiles`
  - `employee_addresses`
  - `employee_emergency_contacts`
  - `employee_employments`
- Tidak membuat UI besar.
- Tidak menghapus atau rename kolom legacy.
- Migration harus idempotent dan aman dijalankan ulang.
- DB lokal `presensi.db` sudah memiliki tabel:
  - `employee_personal_profiles`
  - `employee_addresses`
  - `employee_emergency_contacts`
  - `employee_employments`
- DB lokal memiliki 0 row pada `employees` saat migration dijalankan, sehingga backfill lokal menghasilkan 0 child record. Test regresi membuktikan backfill berjalan pada data legacy.

## Recommended Next Step After Phase 2

Lanjut Phase 3 - Employee Core Service hanya setelah review hasil Phase 2. Fokus Phase 3:

- `EmployeeService`
- `PersonalProfileService`
- `AddressService`
- `EmergencyContactService`
- DTO/schema serialization
- validation layer
- permission checks
- audit hooks

Belum masuk full UI Personal tab sampai Phase 4.

## Phase 3 Execution Notes

- Tidak membuat full UI.
- Tidak mengubah route admin/client Employee sebagai sumber kebenaran baru dulu.
- Service harus bisa dites tanpa render template.
- Unauthorized update harus ditolak oleh permission layer.
- Audit hook harus injectable agar tidak mengunci service ke Flask request context.
- Phase 3 service layer sudah tersedia tanpa Flask render context.
- Existing legacy admin/client Employee routes belum dipindahkan ke service layer; itu sebaiknya dilakukan bertahap setelah UI/API Phase 4 jelas.

## Recommended Next Step After Phase 3

Lanjut Phase 4 - Personal UI and API secara terbatas:

- create employee draft/detail shell;
- Personal tab end-to-end;
- basic;
- identity;
- registered/domicile address;
- emergency contact repeatable;
- masking sensitive fields;
- connect route/API ke service layer Phase 3.

Tetap belum masuk Employment UI penuh, Education, Payroll/Finance, Legal/Compliance, Additional, atau Documents sebelum fase masing-masing.

## Phase 4 Execution Notes

- Scope terbatas pada Personal.
- Tidak membangun Employment UI penuh.
- Tidak membangun Education, Payroll/Finance, Legal/Compliance, Additional, atau Documents.
- API harus memakai service layer Phase 3.
- Data identity sensitif wajib dimasking di response default.
- Admin Employee list memiliki aksi `Personal` yang membuka shell Employee Data Tab 6 terbatas.
- Endpoint Phase 4:
  - `GET /dashboard/admin/employees/<employee_id>/personal`
  - `POST /dashboard/admin/employees/<employee_id>/personal/basic`
  - `POST /dashboard/admin/employees/<employee_id>/personal/identity`
  - `POST /dashboard/admin/employees/<employee_id>/personal/address`
  - `POST /dashboard/admin/employees/<employee_id>/personal/emergency`
- Audit event service dikumpulkan dan ditulis setelah commit untuk menghindari lock SQLite.

## Recommended Next Step After Phase 4

Review hasil Phase 4 terlebih dahulu, khususnya UX modal Personal dan API payload. Setelah itu lanjut Phase 5 - Employment:

- employment detail;
- employment type/status;
- join date/probation/permanent/last working date;
- reporting line;
- work email/phone;
- contract repeatable records bila diperlukan roadmap Phase 5;
- prevent invalid date range;
- tetap tidak menyentuh Education, Payroll/Finance, Legal/Compliance, Additional, atau Documents sebelum fase masing-masing.

## Phase 5 Execution Notes

- Scope terbatas pada Employment.
- Schema Phase 5 tetap additive:
  - menambah kolom employment Phase 5 bila belum ada;
  - menambah `employee_contracts`;
  - menambah `employee_employment_histories`.
- Endpoint Phase 5:
  - `GET /dashboard/admin/employees/<employee_id>/employment`
  - `POST /dashboard/admin/employees/<employee_id>/employment`
  - `POST /dashboard/admin/employees/<employee_id>/employment/contracts`
- UI Phase 5 berada di tab `Employment` dalam modal Employee Data Tab 6 existing.
- Kontrak bersifat repeatable. Saat kontrak baru ditandai aktif, kontrak aktif sebelumnya untuk employee yang sama dinonaktifkan.
- Employment update dan contract create mencatat `employee_employment_histories`.
- Validasi Phase 5 meliputi status/type, email kerja, probation range, permanent date, last working date, dan contract date range.

## Recommended Next Step After Phase 5

Lanjut Phase 6 - Education and Experience:

- Education CRUD repeatable.
- Work experience CRUD repeatable.
- Certification CRUD repeatable.
- Expiry date validation.
- Optional attachment/document reference.
- Sorting, empty state, dan pagination bila diperlukan.
- Soft delete/archive record.

Tetap jangan masuk Payroll/Finance, Legal/Compliance, Add On, atau Documents penuh sebelum fase masing-masing.

## Phase 6 Execution Notes

- Scope terbatas pada Education & Experience.
- Schema Phase 6 tetap additive:
  - `employee_educations`
  - `employee_work_experiences`
  - `employee_certifications`
- Endpoint Phase 6:
  - `GET /dashboard/admin/employees/<employee_id>/education-experience`
  - `POST /dashboard/admin/employees/<employee_id>/education-experience/<record_type>`
  - `POST /dashboard/admin/employees/<employee_id>/education-experience/<record_type>/<record_id>`
  - `POST /dashboard/admin/employees/<employee_id>/education-experience/<record_type>/<record_id>/archive`
- UI Phase 6 berada di tab `Education` dalam modal Employee Data Tab 6 existing.
- Record bersifat repeatable dan dapat diarsipkan via soft delete.
- `document_id` sudah tersedia sebagai optional document reference, tetapi belum membuat full document manager.
- Validasi Phase 6 meliputi required minimal, year/date range, GPA, dan positive `document_id`.

## Recommended Next Step After Phase 6

Lanjut Phase 7 - Payroll and Finance Profile:

- payroll profile data;
- bank account/payment profile;
- tax profile;
- BPJS/insurance reference jika ada di roadmap;
- validation dan masking untuk data finansial sensitif;
- service layer dan API terbatas.

Tetap jangan membangun payroll engine, salary calculation, atau full payroll run pada Phase 7 bila roadmap hanya meminta profile data.

## Phase 7 Execution Notes

- Scope terbatas pada Payroll & Finance Profile.
- Schema Phase 7 tetap additive:
  - `employee_bank_accounts`
  - `employee_payroll_finance_profiles`
- Endpoint Phase 7:
  - `GET /dashboard/admin/employees/<employee_id>/payroll-finance`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/profile`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/bank-accounts`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/bank-accounts/<account_id>`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/bank-accounts/<account_id>/archive`
- UI Phase 7 berada di tab `Finance` dalam modal Employee Data Tab 6 existing.
- Detail API memasking nomor finansial secara default.
- `reveal_sensitive=1` memakai restricted permission checks.
- Satu employee hanya memiliki satu active primary payroll bank account.
- Payroll profile hanya placeholder data, tidak menghitung gaji.

## Recommended Next Step After Phase 7

Lanjut Phase 8 - Legal and Compliance:

- compliance type/reference;
- compliance record CRUD;
- KTA/SKCK/SIM/other compliance;
- expiry status calculation;
- expiring-soon badge;
- expiry filtering;
- prepare notification hook tanpa scheduler/delivery dulu.

Tetap jangan membangun scheduler notifikasi atau full legal workflow sebelum fase berikutnya.

## Phase 8 Execution Notes

- Scope terbatas pada Legal & Compliance.
- Schema Phase 8 tetap additive:
  - `employee_compliance_types`
  - `employee_compliance_records`
- Endpoint Phase 8:
  - `GET /dashboard/admin/employees/<employee_id>/legal-compliance`
  - `POST /dashboard/admin/employees/<employee_id>/legal-compliance/records`
  - `POST /dashboard/admin/employees/<employee_id>/legal-compliance/records/<record_id>`
  - `POST /dashboard/admin/employees/<employee_id>/legal-compliance/records/<record_id>/archive`
- UI Phase 8 berada di tab `Legal` dalam modal Employee Data Tab 6 existing.
- Compliance type dibuat generik agar jenis baru tidak perlu alter table besar.
- Expiry status dihitung di service:
  - `valid`
  - `expiring_soon`
  - `expired`
  - `not_required`
  - `pending_verification`
- Detail API mendukung `expiry_filter` dan `expiring_days`.
- Notification hook hanya placeholder via audit event, tanpa scheduler/delivery.

## Recommended Next Step After Phase 8

Lanjut Phase 9 - Add On:

- uniform sizes;
- height/weight;
- skills;
- languages;
- general notes;
- restricted medical/internal HR notes;
- field-level permission untuk medical/internal HR notes.

Tetap jangan mencampur Add On ke tabel identity, payroll, atau compliance.

## Phase 9 Execution Notes

- Scope terbatas pada Add On.
- Schema Phase 9 tetap additive:
  - `employee_additional_profiles`
  - `employee_medical_notes`
  - `employee_skills`
  - `employee_languages`
- Endpoint Phase 9:
  - `GET /dashboard/admin/employees/<employee_id>/additional-info`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/profile`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/medical`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/<record_type>`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/<record_type>/<record_id>`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/<record_type>/<record_id>/archive`
- UI Phase 9 berada di tab `Additional` dalam modal Employee Data Tab 6 existing.
- Medical notes dan internal HR notes disembunyikan secara default.
- `reveal_sensitive=1` memakai restricted permission checks.
- Skills dan languages bersifat repeatable dan soft-delete/archive.

## Recommended Next Step After Phase 9

Lanjut Phase 10 - Document Management:

- document metadata table;
- private upload;
- authenticated download;
- UUID/storage key;
- MIME and size validation;
- verification;
- expiry;
- confidential flag;
- audit logging;
- soft delete.

Tetap jangan membuat public static URL untuk dokumen employee.

## Phase 10 Execution Notes

- Scope terbatas pada Document Management.
- Schema Phase 10 tetap additive:
  - `employee_document_types`
  - `employee_documents`
- Endpoint Phase 10:
  - `GET /dashboard/admin/employees/<employee_id>/documents`
  - `POST /dashboard/admin/employees/<employee_id>/documents/upload`
  - `GET /dashboard/admin/employees/<employee_id>/documents/<document_id>/download`
  - `POST /dashboard/admin/employees/<employee_id>/documents/<document_id>/verify`
  - `POST /dashboard/admin/employees/<employee_id>/documents/<document_id>/archive`
- UI Phase 10 berada di area `Documents` dalam tab Add On Employee Data Tab 6.
- File disimpan di private storage root, bukan URL static publik.
- `storage_key` memakai generated key dan tidak dikirim di response metadata.
- Confidential document disembunyikan dari list default.
- `include_confidential=1` memakai restricted permission checks.
- Antivirus hanya placeholder `pending`, tanpa scan/scheduler.

## Recommended Next Step After Phase 10

Lanjut Phase 11 - Employee Completeness and Summary:

- employee profile summary;
- completeness percentage;
- missing required data list;
- per-tab completion badge;
- active contract summary;
- expiring compliance summary;
- latest education/certification summary;
- document status summary.

Tetap jangan membuat satu view yang memuat semua raw fields.
