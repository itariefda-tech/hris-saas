---
title: Tukar Jaga Duty Coverage Roadmap
document_type: execution
status: ACTIVE
module: shift-work-mode
concern: duty-coverage-tukar-jaga
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/duty_coverage.py
  - migrations/20260816_duty_coverage_phase1.sql
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE2_CANDIDATE_PREVIEW.md
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE3_PLANNED_COORDINATION.md
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE4_CANONICAL_APPLY.md
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE5_EMERGENCY_REVIEW.md
  - templates/dashboard/admin_rosters.html
  - templates/dashboard/owner_console.html
  - tests/test_duty_coverage_phase1_foundation.py
  - tests/test_duty_coverage_phase2_candidates.py
  - tests/test_duty_coverage_phase3_planned.py
  - tests/test_duty_coverage_phase4_apply.py
  - tests/test_duty_coverage_phase5_emergency.py
  - tests/test_shift_rotation_preview_rcr2.py
  - tests/test_attendance_calculation_stage5.py
---

# Roadmap Fitur Tukar Jaga

Tanggal kebutuhan dicatat: 2026-08-16

Status: **PHASE 5 COMPLETE LOCALLY — emergency apply, controlled locked off-day
override, dan retrospective review tersedia; Phase 6 workspace UI belum dimulai**

Domain internal: **Duty Coverage / Penggantian Jaga**

Label UI: **Tukar Jaga**

Scope awal: employee outsource yang tidak dapat menjalankan roster dan harus
digantikan employee lain pada site, tanggal, dan shift yang sama.

## 1. Tujuan

Roadmap ini mengunci urutan kerja untuk membangun fitur Tukar Jaga tanpa membuat
sumber jadwal paralel, tanpa mengubah Assignment permanen secara diam-diam, dan
tanpa merusak authority chain Roster -> Attendance -> Timesheet/Overtime -> Payroll.

Fitur melayani dua kondisi operasional:

1. **Terencana** — employee mengajukan izin/cuti sebelum hari kerja sehingga admin,
   kepala grup, atau koordinator memiliki waktu mencari pengganti.
2. **Darurat** — employee tidak hadir atau memberi kabar menjelang awal check-in,
   sehingga pengganti harus diterapkan segera dengan review retrospektif.

Target user flow:

```text
Roster employee yang tidak dapat hadir
-> Buat kasus Tukar Jaga
-> Pilih Terencana atau Darurat
-> Cari kandidat secara manual
-> Sistem menyaring dan memvalidasi kandidat
-> Catat kesediaan kandidat
-> Preview perubahan roster
-> Approve atau Emergency Apply
-> Tulis roster pengganti ke employee_rosters secara atomik
-> Attendance membaca roster canonical
-> Review, tutup kasus, dan pertahankan audit trail
```

## 2. Masalah Bisnis dan Keputusan Awal

### 2.1 Kebutuhan yang Sudah Dinyatakan Pengguna

- [x] Fitur ditujukan terutama untuk operasional employee outsource.
- [x] Pencarian orang yang bersedia menggantikan masih merupakan koordinasi manual
      oleh kepala grup dan anggota grup.
- [x] Setelah nama ditemukan, admin memerlukan workflow sistem untuk memvalidasi,
      mencatat, menerapkan, dan mengaudit penggantian.
- [x] Flow harus mendukung persiapan dari permohonan izin/cuti.
- [x] Flow juga harus mendukung kejadian last minute menjelang awal check-in.
- [x] Screenshot roster dipakai sebagai contoh konteks operasional, bukan sebagai
      instruksi untuk menyalin spreadsheet atau membuat schedule authority baru.

### 2.2 Interpretasi Produk Versi Pertama

Nama UI tetap `Tukar Jaga`, tetapi behavior versi pertama adalah **penggantian satu
arah**, bukan pertukaran jadwal simetris antara dua employee.

```text
Employee A tidak hadir
Employee B mengambil duty A
```

Roster Employee A tetap disimpan sebagai bukti bahwa A semula dijadwalkan. Sistem
tidak memindahkan roster A ke B dengan menghapus sejarah A.

- jika izin A approved, Attendance menyelesaikan A sebagai approved leave;
- jika A tidak memiliki izin approved, Attendance/correction owner menentukan
  no-show, absent, atau hasil koreksi sesuai bukti;
- B menerima roster canonical untuk duty pengganti;
- Attendance B membaca roster pengganti dari `employee_rosters`.

### 2.3 Working Default yang Harus Dikonfirmasi pada Phase 0

Working default berikut dipakai agar roadmap dapat disusun, tetapi belum menjadi
kebijakan produksi sampai gate Phase 0 disetujui:

1. Versi pertama hanya mengizinkan pengganti dari tenant dan site yang sama.
2. Kandidat wajib memiliki Assignment aktif yang valid pada tanggal duty.
3. Satu employee hanya memiliki satu roster canonical per tanggal.
4. Kandidat dengan shift kerja lain pada tanggal yang sama ditolak pada versi pertama.
5. Kandidat dengan roster off-day dapat diubah menjadi scheduled melalui apply khusus.
6. Koordinator boleh mencatat konfirmasi lisan/telepon/chat atas nama kandidat,
   dengan channel, waktu, dan catatan wajib.
7. Approval izin/cuti tidak harus menunggu pengganti ditemukan.
8. Emergency Apply hanya diberikan kepada permission khusus dan wajib direview.
9. Feature flag Tukar Jaga berdiri sendiri, default off, dan tidak terikat paket.

## 3. Source of Truth dan Urutan Baca Wajib

Setiap agent yang mengerjakan phase roadmap ini wajib membaca ulang:

1. `AGENTS.md`
2. `DOCS_START_HERE.md`
3. `docs/00-CURRENT_STATE.md`
4. `docs/03-MODULE_STATUS.md`
5. `docs/05-MODULES/assignment.md`
6. `docs/05-MODULES/shift-work-mode.md`
7. `docs/05-MODULES/attendance.md`
8. `docs/05-MODULES/leave.md`
9. `docs/05-MODULES/timesheet-overtime.md`
10. `docs/05-MODULES/payroll.md`
11. `docs/04-DECISIONS/ADR-003-assignment-separate-dated-domain.md`
12. `docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md`
13. `docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md`
14. `docs/08-REFERENCE/ui-ux/UI_UX_DEFAULT_ADMIN_DASHBOARD_RULES.md`
15. `docs/06-EXECUTION/active-roadmaps/shift-rotation-crew-outsource.md`

Sebelum coding UI, periksa minimal:

- `templates/dashboard/base.html`;
- `templates/dashboard/admin_rosters.html`;
- `static/css/dashboard.css`;
- route `admin.rosters` dan seluruh tab roster aktif;
- flow approval Leave existing;
- flow correction/manual Attendance existing.

Sebelum coding service/schema, periksa minimal:

- schema dan index `employee_rosters`;
- `_validate_employee_roster_payload_with_conn()`;
- `_upsert_employee_roster()`;
- `_roster_has_attendance_snapshot_with_conn()`;
- `_lock_employee_rosters()`;
- work-plan resolver dan Attendance Calculation;
- `leave_requests`, approval state, dan precedence Leave;
- Timesheet/Overtime/Payroll lock gates;
- permission map dan default roles;
- audit log contract;
- seluruh test roster, Leave, Attendance, Timesheet, Overtime, dan Payroll relevan.

Jika runtime, schema, migration, atau tests berbeda dari roadmap ini, runtime menjadi
authority. Drift wajib dicatat dan contract diperbarui sebelum coding dilanjutkan.

## 4. Baseline Runtime yang Sudah Terverifikasi

### 4.1 Roster Adalah Authority Jadwal Harian

`employee_rosters` adalah canonical dated schedule berdasarkan ADR-004. Rotation &
Crew, bulk shift, copy, import CSV, dan Tukar Jaga hanya boleh menjadi authoring
workflow yang hasil akhirnya diterapkan ke tabel tersebut.

Tukar Jaga dilarang membuat tabel jadwal alternatif yang dibaca langsung oleh
Attendance.

### 4.2 Satu Employee Satu Roster per Tanggal

Runtime memiliki constraint compatibility `UNIQUE(employee_user_id, roster_date)`
dan unique index canonical tenant/employee/date ketika datanya valid. Konsekuensinya:

- satu employee tidak dapat memegang dua shift pada tanggal yang sama di versi pertama;
- roster off-day existing harus diubah secara eksplisit, bukan ditambah baris kedua;
- roster scheduled existing menjadi blocker;
- dukungan dua shift dalam satu tanggal memerlukan keputusan schema dan produk baru.

### 4.3 Roster Locked dan Attendance Snapshot Dilindungi

Generic roster upsert saat ini menolak:

- roster yang sudah `locked_at`;
- overwrite roster yang sudah dipakai dalam Attendance snapshot;
- overwrite non-manual atas roster existing;
- concurrency ketika `expected_updated_at` sudah berubah.

Emergency Tukar Jaga memerlukan jalur override khusus yang tidak membuka generic
edit. Jalur tersebut harus mempertahankan lock, memerlukan alasan dan permission,
serta tetap dilarang setelah Attendance snapshot terbentuk.

### 4.4 Leave dan Attendance Tetap Domain Terpisah

Leave memiliki request dan approval lifecycle sendiri. Hanya approved leave yang
mempengaruhi Attendance. Kasus Tukar Jaga boleh mereferensikan Leave, tetapi tidak
boleh mengubah request pending menjadi approved atau membuat approved leave palsu.

### 4.5 Assignment Tidak Boleh Diubah oleh Tukar Jaga

Assignment memiliki ownership tanggal dan deployment sendiri berdasarkan ADR-003.
Tukar Jaga hanya memakai Assignment aktif milik kandidat untuk membuktikan bahwa
kandidat memang valid pada tenant/site/tanggal tersebut. Apply Tukar Jaga tidak
membuat, memperpanjang, memindahkan, atau mengakhiri Assignment.

### 4.6 Downstream Authority Tidak Boleh Dipintas

Official chain berdasarkan ADR-005 tetap:

```text
employee_rosters
-> attendance_events
-> attendance_calculations
-> approved/locked Timesheet
-> approved Overtime/locked period
-> Payroll
```

Tukar Jaga tidak menulis payroll, timesheet, overtime, atau legacy attendance secara
langsung.

## 5. Glosarium

| Istilah | Arti |
| --- | --- |
| Kasus Tukar Jaga | Record workflow yang menghubungkan duty asal, employee tidak hadir, kandidat/pengganti, keputusan, apply, dan review. |
| Duty asal | Roster canonical milik employee yang tidak dapat hadir. |
| Employee tidak hadir | Employee yang semula dijadwalkan pada duty asal. |
| Pengganti | Employee yang mengambil duty tersebut. |
| Terencana | Penggantian yang disiapkan sebelum batas darurat dan umumnya terhubung ke izin/cuti. |
| Darurat | Penggantian last minute/no-show yang perlu diterapkan sebelum approval normal selesai. |
| Koordinator | Actor yang mencari kandidat dan mencatat kesediaannya. |
| Approver | Actor berpermission yang menyetujui planned coverage. |
| Emergency applier | Actor berpermission khusus yang menerapkan pengganti segera. |
| Reviewer | Actor yang memeriksa Emergency Apply setelah kejadian. |
| Apply | Mutation atomic yang membuat atau mengubah roster canonical pengganti. |
| Review retrospektif | Pemeriksaan wajib atas Emergency Apply setelah operasional aman. |

## 6. Invariant Arsitektur

Invariant utama:

```text
UI Tukar Jaga
-> Duty Coverage application service
-> tenant/permission/eligibility/concurrency validation
-> canonical roster mutation
-> employee_rosters
-> Attendance resolver existing
```

Setiap invariant berikut wajib memiliki regression test:

- [ ] `employee_rosters` tetap satu-satunya schedule authority.
- [ ] Duty asal milik employee tidak hadir tidak dihapus atau dipindahkan.
- [ ] Roster pengganti selalu tenant-scoped dan date-scoped.
- [ ] Assignment kandidat hanya dibaca; tidak dimutasi.
- [ ] Leave approval hanya dimutasi oleh owner Leave.
- [ ] Attendance/Timesheet/Overtime/Payroll tidak ditulis langsung.
- [ ] Apply planned maupun emergency bersifat atomic dan idempotent.
- [ ] Attendance snapshot menjadi hard blocker perubahan roster.
- [ ] Setiap override locked roster memiliki permission, alasan, before/after, dan audit.
- [ ] Cross-tenant dan cross-site candidate tidak dapat lolos versi pertama.

Larangan:

- membuat `replacement_schedules` yang dibaca langsung Attendance;
- menghapus roster employee tidak hadir agar tampak tidak dijadwalkan;
- menganggap kasus Tukar Jaga sebagai approved leave;
- membuat Assignment sementara secara diam-diam;
- menulis shift/site/employee dari request tanpa resolver tenant-scoped;
- memakai nama employee sebagai identity persistence;
- menerapkan candidate hanya karena dipilih di UI tanpa validasi ulang transaksi;
- membuka generic unlock roster;
- mengubah data sesudah Attendance snapshot, Timesheet lock, atau Payroll authority;
- mencatat consent, approval, atau review yang tidak pernah terjadi;
- melaporkan apply sukses bila roster canonical gagal ditulis.

## 7. Scope Fitur

### 7.1 In Scope Versi Pertama

- workspace admin `Roster -> Tukar Jaga`;
- pembuatan kasus dari roster atau dari CTA Leave Approval;
- mode terencana dan darurat;
- pencarian kandidat manual dengan filter dan server-side eligibility;
- detail alasan kandidat lolos atau ditolak;
- pencatatan kesediaan kandidat dan channel konfirmasi;
- approval planned coverage;
- Emergency Apply dan review retrospektif;
- preview before/after roster;
- create roster pengganti ketika belum ada roster pada tanggal tersebut;
- transform roster off-day pengganti menjadi scheduled secara terkontrol;
- tenant/site/date/shift/assignment validation;
- canonical roster source dan source reference;
- append-only event/audit history;
- notification in-app jika infrastructure canonical tersedia;
- cancellation/recovery sebelum downstream snapshot;
- unit, domain, database, HTTP/security, regression, browser E2E, dan pilot.

### 7.2 Explicitly Out of Scope Versi Pertama

- auto-matching atau auto-assign candidate;
- marketplace/employee bidding untuk mengambil shift;
- swap simetris dua employee;
- dua shift untuk satu employee pada tanggal yang sama;
- pengganti lintas tenant;
- pengganti lintas site;
- pembuatan atau perubahan Assignment;
- approval Leave otomatis;
- Attendance correction otomatis;
- overtime, allowance, transport, meal, atau payroll calculation khusus;
- perubahan kontrak, position, crew membership, atau deployment permanen;
- edit roster setelah Attendance snapshot;
- rollback setelah Timesheet/Payroll lock;
- pencarian berdasarkan nama bebas tanpa stable employee identity;
- integrasi WhatsApp/SMS/email eksternal tanpa approval terpisah;
- perubahan paket/tier sebagai syarat fitur.

## 8. Alur End-to-End

### 8.1 Flow Terencana dari Leave

```text
Employee submit izin/cuti
-> Leave berada pada workflow canonical
-> Admin melihat badge "Pengganti belum disiapkan"
-> Admin klik "Siapkan Pengganti"
-> Kasus Tukar Jaga draft mereferensikan Leave dan duty asal
-> Koordinator mencari kandidat
-> Kandidat ditemukan dan dikonfirmasi
-> Planned coverage di-approve
-> Apply menunggu/mengecek approved leave sesuai keputusan Phase 0
-> Roster pengganti ditulis canonical
-> Kasus APPLIED
-> Setelah tanggal duty dan evidence aman, kasus CLOSED
```

### 8.2 Flow Terencana dari Roster

```text
Admin membuka roster employee
-> Pilih "Siapkan Tukar Jaga"
-> Pilih alasan dan kaitkan Leave bila tersedia
-> Cari serta konfirmasi kandidat
-> Preview
-> Approve dan Apply
-> Reload membuktikan roster pengganti tetap ada
```

### 8.3 Flow Darurat Last Minute

```text
Employee no-show / memberi kabar menjelang check-in
-> Admin membuka "Tukar Jaga Darurat"
-> Pilih duty asal dan alasan wajib
-> Cari kandidat yang tersedia saat itu
-> Catat kesediaan dan channel konfirmasi
-> Sistem validasi ulang roster/attendance secara real time
-> Emergency Apply
-> Roster canonical pengganti langsung aktif
-> Attendance pengganti memakai roster tersebut
-> Kasus REVIEW_REQUIRED
-> Reviewer memeriksa alasan, consent, waktu, dan audit
-> REVIEWED -> CLOSED
```

Emergency Apply tidak membuat Leave approved untuk employee no-show. Admin
menyelesaikan izin, absence, atau correction melalui owner domain masing-masing.

## 9. Lifecycle dan State Machine

### 9.1 Planned Coverage

```text
DRAFT
-> READY
-> PENDING_APPROVAL
-> APPROVED
-> APPLIED
-> CLOSED
```

### 9.2 Emergency Coverage

```text
DRAFT
-> READY (opsional untuk kasus yang sempat dipersiapkan)
-> EMERGENCY_APPLIED
-> REVIEW_PENDING
-> REVIEWED
-> CLOSED
```

### 9.3 Terminal dan Exception States

- `REJECTED` — planned approval ditolak;
- `CANCELLED` — dibatalkan sebelum atau sesudah apply sesuai recovery guard;
- `EXPIRED` — draft/confirmation melewati waktu duty tanpa apply;
- `APPLY_FAILED` — mutation canonical gagal dan tidak ada partial write;
- `REVIEW_OVERDUE` — Emergency Apply melewati SLA review;
- `RECOVERY_REQUIRED` — state kasus dan roster perlu investigasi operator.

Aturan transisi:

- client tidak boleh mengirim state akhir secara bebas;
- transition ditentukan service berdasarkan current state, actor, dan command;
- invalid transition harus ditolak dengan stable error code;
- terminal state tidak dapat dibuka kembali tanpa command dan audit khusus;
- apply replay dengan idempotency key mengembalikan hasil yang sama;
- hanya satu apply dapat memiliki claim aktif untuk satu kasus.

## 10. Responsibility dan Segregation of Duties

| Aktivitas | Employee | Kepala Grup/Supervisor | Admin/Koordinator | Approver | Emergency Applier | Reviewer |
| --- | --- | --- | --- | --- | --- | --- |
| Mengajukan izin | Ya, melalui Leave | Tidak | Dapat membantu sesuai Leave policy | Tidak | Tidak | Tidak |
| Mencari kandidat | Tidak pada v1 | Ya | Ya | Opsional | Ya | Tidak |
| Mencatat consent | Dapat self-confirm bila UI tersedia | Ya | Ya | Ya | Ya | Tidak |
| Approve planned | Tidak | Sesuai permission | Tidak otomatis | Ya | Jika juga approver | Tidak |
| Apply planned | Tidak | Sesuai permission | Sesuai permission | Ya | Ya | Tidak |
| Emergency Apply | Tidak | Hanya jika diberi permission | Hanya jika diberi permission | Opsional | Ya | Tidak |
| Review emergency | Tidak | Sesuai permission | Tidak boleh self-review | Tidak boleh jika pelaku apply | Tidak boleh self-review | Ya |
| Membatalkan | Tidak | Sesuai state/permission | Sesuai state/permission | Ya | Ya | Sesuai recovery policy |

Final role-to-permission mapping wajib dibekukan pada Phase 0. Nama role tidak boleh
dipakai sebagai satu-satunya authorization bila repository sudah memiliki permission
mapping canonical.

## 11. Rancangan Data

### 11.1 `duty_coverage_cases`

Tabel additive yang direkomendasikan:

| Kolom | Tujuan |
| --- | --- |
| `id` | Internal primary key. |
| `case_key` | Opaque public identifier dan idempotency scope. |
| `tenant_id` | Tenant authority; selalu berasal dari actor/context server. |
| `mode` | `planned` atau `emergency`. |
| `status` | State machine authoritative. |
| `original_roster_id` | Duty asal employee yang tidak hadir. |
| `absent_employee_id` | Snapshot stable Employee identity. |
| `absent_employee_user_id` | Compatibility identity bila masih diperlukan. |
| `leave_request_id` | Nullable link ke Leave canonical. |
| `replacement_employee_id` | Kandidat/pengganti terpilih. |
| `replacement_employee_user_id` | Compatibility identity. |
| `replacement_assignment_id` | Assignment valid milik pengganti pada duty date. |
| `replacement_roster_id` | Roster canonical hasil apply. |
| `tenant/site/client/shift/date snapshots` | Scope duty yang dibekukan saat kasus dibuat. |
| `original_roster_snapshot_json` | Snapshot duty asal untuk audit, bukan authority runtime. |
| `replacement_before_snapshot_json` | Null/no-row atau off-day roster sebelum apply. |
| `replacement_after_snapshot_json` | Roster canonical setelah apply. |
| `reason_code` | Stable reason seperti `approved_leave`, `sick`, `no_show`, `emergency`. |
| `reason_note` | Catatan terbatas dan disanitasi. |
| `confirmation_method` | `self_service`, `in_person`, `phone`, `chat`, atau policy final. |
| `confirmed_by_user_id` | Actor yang mencatat consent. |
| `confirmed_at` | Waktu consent. |
| `approved_by_user_id/approved_at` | Planned approval. |
| `emergency_applied_by_user_id/at` | Emergency action. |
| `reviewed_by_user_id/reviewed_at` | Review retrospektif. |
| `review_note` | Hasil review. |
| `apply_claim_token` | Compare-and-set/concurrency claim. |
| `applied_at` | Waktu roster canonical selesai ditulis. |
| `revision` | Optimistic locking kasus. |
| `created_by/created_at/updated_at` | Audit metadata. |

Constraint minimum:

- `case_key` unique;
- setiap query dan unique rule relevan membawa `tenant_id`;
- satu kasus aktif per duty asal kecuali case sebelumnya terminal/cancelled;
- replacement tidak sama dengan absent employee;
- mode dan status dibatasi oleh CHECK/service invariant;
- foreign key tidak memakai nama/email sebagai relasi utama;
- payload JSON hanya snapshot sanitized, bukan data yang menjadi owner baru.

### 11.2 `duty_coverage_events`

Append-only event history:

| Kolom | Tujuan |
| --- | --- |
| `id` | Event primary key. |
| `tenant_id` | Tenant scope. |
| `case_id` | Parent case. |
| `event_type` | Stable event taxonomy. |
| `from_status/to_status` | Transition evidence. |
| `actor_user_id/actor_role` | Pelaku. |
| `reason_code` | Alasan command/transition. |
| `details_json` | Sanitized metadata, no unrestricted personal content. |
| `created_at` | Immutable event time. |

Event minimum:

- `CASE_CREATED`;
- `CANDIDATE_SELECTED`;
- `CANDIDATE_REPLACED`;
- `CONFIRMATION_RECORDED`;
- `APPROVED` / `REJECTED`;
- `APPLY_CLAIMED`;
- `ROSTER_CREATED` / `OFF_DAY_ROSTER_REPLACED`;
- `EMERGENCY_APPLIED`;
- `REVIEW_COMPLETED`;
- `APPLY_FAILED`;
- `CANCELLED`;
- `RECOVERY_APPLIED` / `RECOVERY_BLOCKED`;
- `CASE_CLOSED`.

### 11.3 Canonical Roster Traceability

Roster pengganti yang berhasil diterapkan harus memakai:

```text
source = duty_coverage
source_reference = <case_key>
```

Jika roster off-day diubah, before snapshot disimpan di kasus/event. Kolom
`source_reference` pada roster menunjuk kasus aktif yang menghasilkan state saat ini.

## 12. Kontrak Duty Asal

Kasus hanya dapat dibuat dari roster canonical yang:

- tenant-nya sama dengan actor;
- memiliki employee, date, shift, site, dan work-mode snapshot yang valid;
- berstatus scheduled;
- bukan off-day;
- belum dipakai sebagai duty asal oleh kasus aktif lain;
- belum melewati downstream lock yang membuat perubahan operasional tidak sah;
- memiliki Assignment/context yang dapat dijelaskan oleh runtime authority.

Duty asal tetap tidak dimutasi oleh apply Tukar Jaga. Link kasus menjadi evidence
bahwa kebutuhan coverage berasal dari roster tersebut.

## 13. Candidate Search dan Eligibility

Pencarian tetap manual, tetapi daftar hasil wajib disaring server-side.

### 13.1 Filter Operasional

- tenant;
- client/site;
- tanggal duty;
- shift/waktu duty;
- crew/regu bila tersedia sebagai informasi;
- nama, NIP, atau email sebagai query tampilan;
- status availability;
- required position/certification bila contract data tersedia.

### 13.2 Hard Blocker Kandidat

Kandidat ditolak jika:

- bukan employee aktif;
- user/identity compatibility belum valid untuk roster;
- tidak memiliki Assignment aktif yang cocok pada tanggal dan site;
- sama dengan employee tidak hadir;
- sedang approved leave;
- sudah memiliki roster scheduled/cancelled yang tidak eligible pada tanggal tersebut;
- sudah check-in, memiliki Attendance event, atau snapshot duty lain;
- shift target tidak aktif atau berasal dari tenant berbeda; legacy
  `site_shift_availability` tidak dipakai sebagai blocker;
- work-mode policy/version tidak dapat di-resolve;
- tenant atau site berbeda pada v1;
- roster off-day sudah dipakai Attendance snapshot;
- kasus lain sudah memilih/menerapkan kandidat pada duty yang konflik;
- rest window, consecutive day, maximum hour, certification, atau position rule
  gagal **hanya setelah** canonical policy dan owner-nya tersedia. Sampai saat itu
  hasil harus `not_evaluated`, bukan aman atau blocker palsu.

### 13.3 Warning Kandidat

Warning tidak otomatis memblokir kecuali policy tenant menetapkannya sebagai blocker:

- kandidat berasal dari crew/regu berbeda;
- jumlah hari kerja berturut-turut mendekati limit hanya jika canonical policy
  tersedia;
- potensi overtime belum dihitung oleh owner Overtime;
- consent dicatat koordinator, bukan self-service;
- Leave employee asal masih pending;
- Emergency Apply sangat dekat atau sudah melewati start time.

### 13.4 Kontrak Respons Candidate

Setiap candidate row harus menyertakan:

- opaque/stable identity;
- nama/NIP untuk display;
- Assignment dan site yang dipakai;
- current day roster state: none, off-day, scheduled, atau blocked;
- eligibility boolean;
- stable blocker/warning codes;
- human-readable action;
- freshness/revision token untuk revalidation.

## 14. Planned Coverage Contract

Planned flow wajib:

- mengizinkan draft ketika Leave masih pending;
- menampilkan status Leave secara read-only;
- tidak mengubah Leave dari service Tukar Jaga;
- membutuhkan candidate confirmed sebelum approval;
- membutuhkan preview before/after;
- memvalidasi ulang Leave, candidate, roster, Assignment, dan snapshot saat apply;
- menolak apply jika keputusan Phase 0 mensyaratkan approved Leave tetapi statusnya
  belum approved;
- mempertahankan kasus untuk diganti kandidatnya bila kandidat batal sebelum apply;
- mengirim notification sesuai kemampuan platform;
- menghasilkan state reload-safe setelah redirect/refresh.

Rekomendasi: Leave boleh approved walaupun pengganti belum ditemukan. Badge coverage
berfungsi sebagai operational readiness, bukan blocker legal/HR terhadap hak izin.

## 15. Emergency Coverage Contract

Emergency Apply diperlukan karena roster operasional umumnya sudah published/locked
ketika no-show diketahui.

Kontrak wajib:

- permission `emergency_apply` terpisah dari coordinate/approve biasa;
- alasan dan catatan minimum wajib;
- consent/confirmation method wajib;
- time-to-shift-start ditampilkan;
- candidate, Attendance event, dan roster dibaca ulang di dalam transaction;
- locked off-day roster hanya boleh diubah melalui dedicated command;
- lock tidak dilepas; before/after dan actor direkam;
- Attendance snapshot tetap hard blocker;
- hasil langsung masuk `REVIEW_REQUIRED`;
- applier tidak boleh mereview tindakannya sendiri;
- review memiliki SLA dan alert overdue;
- emergency tidak menciptakan approved Leave atau Attendance event palsu.

Jika tidak ada candidate valid, sistem mempertahankan kasus sebagai belum tertangani
dan menampilkan blocker. Sistem tidak boleh memilih pengganti otomatis.

## 16. Consent dan Approval

### 16.1 Consent Pengganti

Working contract:

- `self_service` — kandidat mengonfirmasi sendiri bila employee UI tersedia;
- `in_person` — koordinator bertemu langsung;
- `phone` — konfirmasi melalui telepon;
- `chat` — konfirmasi melalui kanal chat di luar sistem;
- method lain harus ditambah lewat controlled enum/config, bukan free-form source.

Koordinator yang mencatat consent wajib mengisi waktu dan catatan singkat. Sistem
tidak menyimpan screenshot chat/file pada versi pertama.

### 16.2 Planned Approval

Approval Tukar Jaga berbeda dari approval Leave. Approver bertanggung jawab atas
kelayakan jadwal pengganti, bukan atas hak Leave employee asal.

### 16.3 Emergency Review

Reviewer memeriksa:

- alasan emergency;
- waktu kejadian dan start shift;
- siapa yang mengonfirmasi kandidat;
- hasil eligibility saat apply;
- locked roster override;
- before/after roster;
- Attendance event setelah apply;
- indikasi abuse atau pola emergency berulang.

Review tidak mengubah evidence historis. Jika ditemukan kesalahan, recovery memakai
command terkontrol dan event baru.

## 17. Apply Algorithm Canonical

Apply harus memakai satu explicit transaction:

1. claim kasus dengan compare-and-set state/revision;
2. resolve tenant dari actor dan load kasus tenant-scoped;
3. load ulang duty asal dan pastikan tidak berubah secara material;
4. load ulang absent employee, replacement employee, dan Assignment kandidat;
5. validasi role/permission dan site scope actor;
6. validasi candidate eligibility terkini;
7. validasi tidak ada Attendance snapshot/event yang memblokir;
8. load roster kandidat pada tanggal duty;
9. jika tidak ada roster, insert roster canonical scheduled;
10. jika roster off-day, update row yang sama menjadi duty target melalui dedicated
    controlled mutation;
11. jika roster scheduled/cancelled/conflicting, rollback dan tandai apply failed;
12. copy target duty context yang benar: site, client, shift, work-mode policy/version;
13. gunakan Assignment milik replacement, bukan Assignment employee asal;
14. tulis `source=duty_coverage` dan `source_reference=case_key`;
15. simpan before/after snapshot sanitized;
16. tulis event dan ubah status kasus ke applied dalam transaction yang sama;
17. commit sekali;
18. kirim audit/notification setelah commit dengan outbox/retry jika tersedia;
19. replay idempotent mengembalikan roster/result yang sama.

Failure pada tahap mana pun wajib rollback seluruh perubahan roster, case state, dan
event transaksional.

## 18. Locked Roster, Snapshot, dan Concurrency

### 18.1 Locked Roster

Generic roster edit tetap menolak locked row. Tukar Jaga tidak boleh memanggil
generic unlock. Dedicated override hanya berlaku untuk:

- roster kandidat yang merupakan off-day;
- duty date dan target context yang sama dengan kasus;
- actor dengan permission khusus;
- alasan yang tercatat;
- no Attendance snapshot;
- before/after snapshot;
- lock tetap ada setelah update;
- review wajib untuk emergency.

### 18.2 Attendance Snapshot

Jika roster kandidat atau duty terkait sudah dipakai oleh Attendance snapshot/event
yang menjadikan perubahan tidak aman, apply ditolak. Operator diarahkan ke Attendance
Correction owner, bukan memaksa rewrite schedule history.

### 18.3 Optimistic Locking

Minimal token:

- case `revision`;
- original roster `updated_at` atau immutable snapshot checksum;
- replacement roster `updated_at`/absence token;
- candidate search freshness token;
- apply claim token/idempotency key.

Double-click, two tabs, retry network, dua admin memilih kandidat sama, dan roster
berubah setelah preview wajib diuji.

## 19. Integrasi Domain

### 19.1 Leave

- hanya link/read status canonical;
- CTA `Siapkan Pengganti` boleh muncul pada approval/detail Leave;
- Tukar Jaga tidak approve/reject/cancel Leave;
- pembatalan Leave setelah coverage applied menghasilkan alert/review, bukan silent
  roster rollback.

### 19.2 Attendance

- employee asal tetap dinilai berdasarkan roster asal dan approved Leave/Attendance
  evidence;
- employee pengganti dinilai berdasarkan roster canonical hasil apply;
- check-in readiness harus membaca roster baru setelah reload;
- correction tetap melalui workflow Attendance.

### 19.3 Timesheet dan Overtime

- Tukar Jaga tidak menentukan kompensasi atau overtime;
- downstream menghitung dari Attendance canonical;
- apply/recovery setelah Timesheet lock wajib diblokir;
- emergency case yang belum direview harus terlihat sebelum lock jika policy final
  menetapkannya sebagai readiness blocker.

### 19.4 Payroll

- tidak ada direct payroll write;
- tidak ada allowance otomatis pada v1;
- Payroll tetap memakai approved Timesheet dan Overtime;
- perubahan setelah Payroll authority menjadi incident/recovery terpisah.

### 19.5 Assignment dan Rotation/Crew

- Assignment hanya untuk eligibility dan context replacement;
- Rotation/Crew membership tidak berubah;
- apply Tukar Jaga mengubah satu daily roster, bukan template rotasi;
- regenerate Rotation/Crew harus tetap mempertahankan roster existing hasil Tukar Jaga.

## 20. UI/UX Admin

### 20.1 Lokasi

```text
HR Management
-> Roster
-> Tukar Jaga
```

Tukar Jaga direkomendasikan sebagai parent responsibility/tab tersendiri pada halaman
Roster, tidak dicampur ke form Daily Create atau filter List.

### 20.2 Binder Tabs

```text
Tukar Jaga
├── Perlu Ditangani
├── Sedang Diproses
└── Riwayat
```

- `Perlu Ditangani`: Leave/duty yang membutuhkan coverage dan emergency open;
- `Sedang Diproses`: draft, candidate selected, confirmed, approved, review required;
- `Riwayat`: applied, reviewed, closed, rejected, cancelled, expired, failed.

### 20.3 Form Kasus

Field minimum:

- mode terencana/darurat;
- duty asal read-only;
- employee tidak hadir read-only;
- alasan;
- Leave link/status bila ada;
- candidate search;
- selected candidate detail;
- consent method/time/note;
- preview before/after;
- warning dan blocker summary;
- explicit confirmation untuk approve/apply.

### 20.4 State UI

- loading;
- empty candidate;
- no eligible candidate;
- candidate selected;
- stale candidate/reload required;
- validation blocker;
- warning acknowledgement;
- approving/applying;
- applied success;
- apply failed retry-safe;
- review required/overdue;
- cancelled/expired;
- permission denied;
- feature disabled.

### 20.5 Accessibility dan Responsive

- gunakan komponen `Calm Enterprise Dashboard` existing;
- table dibungkus `.table-wrap`;
- status memakai badge existing;
- dialog konfirmasi memiliki focus management dan keyboard support;
- error summary dapat dibaca screen reader;
- mobile tidak menyembunyikan duty date, shift, site, employee, dan status;
- tidak ada duplicate script initialization setelah reload/back-forward.

## 21. HTTP dan Application Service Contract

Endpoint final ditentukan setelah audit route pattern, tetapi boundary yang
direkomendasikan:

```text
GET  /dashboard/admin/rosters/duty-coverage
POST /dashboard/admin/rosters/duty-coverage/cases
GET  /dashboard/admin/rosters/duty-coverage/cases/<case_key>
GET  /dashboard/admin/rosters/duty-coverage/cases/<case_key>/candidates
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/candidate
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/confirm
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/approve
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/apply
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/emergency-apply
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/review
POST /dashboard/admin/rosters/duty-coverage/cases/<case_key>/cancel
```

Aturan:

- mutation hanya POST dengan CSRF;
- tenant tidak dipercaya dari URL/form;
- public identifier memakai opaque `case_key`, bukan sequential ID saja;
- response memiliki stable error code dan state/revision terbaru;
- PRG digunakan untuk form page;
- JSON API hanya jika UI pattern existing membutuhkannya;
- route tidak melakukan SQL mutation langsung;
- application service memiliki caller-owned transaction pada apply;
- endpoint GET tidak memiliki side effect.

## 22. Permission dan Tenant Isolation

Permission additive yang direkomendasikan:

```text
duty_coverage.view
duty_coverage.coordinate
duty_coverage.approve
duty_coverage.apply
duty_coverage.emergency_apply
duty_coverage.emergency_review
duty_coverage.cancel
```

Gate minimum:

- auth/session valid;
- module/feature flag aktif;
- permission action;
- tenant dari actor;
- client/site scope untuk client-scoped actor;
- case, roster, employee, Assignment, Leave, shift, dan policy berada di scope sama;
- no support/owner cross-tenant mutation tanpa audited impersonation policy existing;
- emergency reviewer berbeda dari emergency applier;
- history tetap read-only ketika emergency kill switch menutup mutation.

Role defaults dan apakah `client_admin` dapat memakai fitur ini adalah open decision
Phase 0. Jangan otomatis memberikan seluruh permission hanya karena actor memiliki
`manage_schedule`.

## 23. Validation dan Stable Error Codes

Minimum stable codes:

| Code | Kondisi |
| --- | --- |
| `coverage_feature_disabled` | Feature flag/kill switch menutup action. |
| `coverage_case_not_found` | Case tidak ada dalam tenant scope. |
| `coverage_invalid_transition` | Command tidak valid untuk current state. |
| `coverage_original_roster_changed` | Duty asal berubah setelah kasus dibuat. |
| `coverage_candidate_same_employee` | Kandidat sama dengan employee tidak hadir. |
| `coverage_candidate_assignment_invalid` | Assignment kandidat tidak valid untuk site/date. |
| `coverage_candidate_leave_conflict` | Kandidat sedang approved leave. |
| `coverage_candidate_roster_conflict` | Kandidat memiliki roster yang tidak eligible. |
| `coverage_candidate_attendance_conflict` | Candidate sudah memiliki Attendance evidence. |
| `coverage_candidate_policy_conflict` | Rest/hour/certification rule gagal. |
| `coverage_confirmation_required` | Consent belum dicatat. |
| `coverage_leave_not_ready` | Planned apply mensyaratkan Leave approved. |
| `coverage_roster_locked_permission_required` | Override locked off-day tidak diizinkan. |
| `coverage_attendance_snapshot_locked` | Roster sudah dipakai Attendance snapshot. |
| `coverage_timesheet_locked` | Downstream Timesheet mengunci recovery/apply. |
| `coverage_stale_revision` | Case/roster berubah sejak preview. |
| `coverage_apply_in_progress` | Claim apply sedang dimiliki request lain. |
| `coverage_review_self_denied` | Applier mencoba mereview tindakannya sendiri. |
| `coverage_recovery_blocked` | Safe recovery tidak lagi mungkin. |

Pesan UI harus menjelaskan tindakan berikutnya, bukan hanya menampilkan code.

## 24. Audit, Observability, dan Notification

### 24.1 Audit

Audit minimum:

- case create;
- candidate search summary tanpa membocorkan kandidat tenant lain;
- candidate select/change;
- confirmation method dan actor;
- approve/reject;
- apply claim/result;
- roster create atau off-day override before/after;
- emergency reason;
- review result;
- cancel/recovery/blocked recovery;
- feature flag dan kill switch change.

### 24.2 Metrics

- kasus dibuat per planned/emergency;
- time from case create to candidate selected;
- time to confirmed/applied;
- no-candidate rate;
- blocker code distribution;
- apply success/failure/replay;
- emergency count dan review overdue;
- locked roster override count;
- cancellation/recovery count;
- cross-tenant/security denial count.

### 24.3 Alert

- emergency case belum direview melewati SLA;
- apply failed setelah claim;
- case applied tetapi roster canonical tidak ditemukan;
- roster source reference tidak cocok dengan case;
- repeated emergency oleh employee/site yang sama;
- permission/security denial spike;
- notification delivery gagal berulang.

### 24.4 Notification

Audience minimum jika notification infrastructure canonical tersedia:

- pengganti saat dipilih/dikonfirmasi/applied/cancelled;
- koordinator saat candidate membatalkan atau apply gagal;
- approver saat planned case siap approve;
- reviewer saat emergency review required/overdue;
- employee asal sebagai informasi, sesuai privacy policy.

Kegagalan notification tidak boleh membuat roster transaction rollback setelah
commit. Gunakan retry/outbox pattern existing bila tersedia.

## 25. Cancellation dan Recovery

### 25.1 Sebelum Apply

Kasus dapat dibatalkan tanpa mutation roster. Event dan alasan tetap disimpan.

### 25.2 Sesudah Apply, Sebelum Attendance Snapshot

Safe recovery hanya jika seluruh guard lulus:

- roster masih memiliki `source_reference=case_key`;
- roster tidak berubah setelah apply;
- belum ada Attendance event/snapshot;
- belum ada Timesheet/Overtime/Payroll lock;
- actor memiliki cancel/recovery permission;
- alasan wajib;
- transaction atomic.

Recovery:

- jika apply membuat roster baru, hapus hanya row yang masih identik dan belum dipakai;
- jika apply mengganti off-day, restore exact before snapshot;
- tulis event recovery dan audit;
- jangan menghapus case/event history.

### 25.3 Sesudah Downstream Evidence

Jangan rollback roster history. Arahkan ke incident review dan workflow correction
canonical. Tidak ada tombol force delete.

## 26. Non-Functional Requirements

- tenant isolation pada setiap query dan cache key;
- deterministic eligibility untuk input/snapshot yang sama;
- apply atomic dan idempotent;
- candidate search tetap responsif pada skala employee tenant;
- pagination dan indexed lookup;
- no N+1 query pada candidate table;
- time zone dan overnight shift diuji;
- semua timestamp disimpan konsisten dengan convention runtime;
- reason/note dibatasi panjang dan disanitasi;
- tidak ada raw sensitive data di log;
- migration additive dan rollback plan terdokumentasi;
- state tetap benar setelah reload, hard refresh, back/forward, dan retry;
- compatible dengan SQLite local dan target database yang disetujui;
- feature flag default off dan history read-only tetap dapat diakses saat mutation off.

## 27. Roadmap Implementasi Bertahap

### 27.1 Legenda dan Aturan Status

- `[ ]` belum dikerjakan atau belum memiliki evidence;
- `[-]` sedang dikerjakan; hanya satu phase aktif;
- `[x]` selesai dan evidence sudah dicatat;
- `[!]` blocked; alasan, owner, dan langkah unblock wajib dicatat.

Checkbox tidak boleh ditandai selesai hanya karena kode ditulis. Item baru `[x]`
setelah behavior, persistence, permission, tenant scope, test, dan evidence relevan
terbukti.

Status saat roadmap dibuat:

- [x] Kebutuhan planned dan emergency dicatat.
- [x] Boundary awal Roster, Leave, Assignment, Attendance, dan Payroll dicatat.
- [x] Roadmap phase-by-phase dibuat.
- [x] Working default Phase 0 disetujui melalui instruksi pengguna melanjutkan
      Phase 1 dan sudah menjadi contract freeze.
- [x] Schema, repository/state service, list/create/detail foundation routes,
      permission, feature flag, migration, dan test Phase 1 tersedia.
- [x] Read-only candidate search/eligibility preview Phase 2 tersedia dengan
      opaque identity, deterministic freshness, batched conflict checks, dan
      no-mutation proof.
- [x] Planned coordination Phase 3 tersedia melalui roster/Leave CTA, candidate
      select/change, consent, approval/reject/cancel, Leave readiness read-only,
      idempotency, dan audit event; Roster apply dan workspace UI belum dibuat.
- [x] Planned canonical apply Phase 4 tersedia dengan transactional revalidation,
      CAS claim, idempotent replay, insert/unlocked off-day transform, before/after
      evidence, Attendance resolver regression, dan full rollback proof; UI dan
      emergency/locked override belum dibuat.
- [x] Emergency Apply Phase 5 tersedia melalui dedicated permission, explicit
      consent/reason, locked off-day override dengan retained lock, Attendance
      hard blocker, mandatory review, separation-of-duty, SLA/overdue/anomaly
      visibility, replay, race, dan rollback proof; workspace UI belum dibuat.

### 27.2 Master Phase Tracker

- [x] **Phase 0 — Re-Audit, Product Decision, dan Contract Freeze**
- [x] **Phase 1 — Schema, Repository, State Machine, dan Permission Foundation**
- [x] **Phase 2 — Candidate Search dan Eligibility Preview**
- [x] **Phase 3 — Planned Coverage dan Integrasi Leave**
- [x] **Phase 4 — Canonical Apply untuk Roster Pengganti**
- [x] **Phase 5 — Emergency Apply dan Controlled Locked-Roster Override**
- [ ] **Phase 6 — UI Workspace, Consent, Approval, dan Notification**
- [ ] **Phase 7 — Attendance/Timesheet Integration dan Safe Recovery**
- [ ] **Phase 8 — Security, Concurrency, Audit, dan Observability Hardening**
- [ ] **Phase 9 — Browser E2E, Performance, dan Operational Readiness**
- [ ] **Phase 10 — Controlled Rollout dan Handover**

Phase berikutnya tidak boleh dimulai sebelum seluruh mandatory gate phase sebelumnya
`[x]`, kecuali dependency benar-benar independen dan alasannya dicatat.

### Phase 0 — Re-Audit, Product Decision, dan Contract Freeze

Status: `[x] COMPLETE — APPROVED BY USER INSTRUCTION TO CONTINUE PHASE 1`

Tujuan: membuktikan runtime aktual dan mengubah working default menjadi keputusan
produk yang eksplisit sebelum schema atau UI dibuat.

Checklist pekerjaan:

- [x] Baca ulang seluruh source of truth Section 3.
- [x] Catat `git status` dan pisahkan perubahan user dari scope Tukar Jaga.
- [x] Trace Roster UI -> route -> validation -> mutation -> audit -> reload.
- [x] Trace Leave submit/approve/reject/cancel dan Attendance precedence.
- [x] Trace Attendance readiness/check-in/snapshot/correction.
- [x] Trace Timesheet, Overtime, dan Payroll lock boundary.
- [x] Audit schema/index/constraint `employee_rosters` aktual.
- [x] Audit locked roster dan Attendance snapshot protection.
- [x] Audit Assignment resolver untuk employee/site/date.
- [x] Audit role, permission, module gate, tenant, client, dan site scope.
- [x] Audit notification/outbox pattern existing.
- [x] Audit audit log taxonomy, retention, dan redaction.
- [x] Audit overnight shift, off-day, holiday, leave, dan roster conflict behavior.
- [x] Audit fitur independen Tool Builder bila feature flag dipilih.
- [x] Petakan field case/event ke owner, required rule, dan sensitivity pada audit
      record; detail DDL tetap scope Phase 1 setelah contract freeze.
- [x] Jalankan baseline tests relevan dan catat known failure.
- [x] Putuskan same-site v1 atau cross-site.
- [x] Putuskan siapa yang boleh mencatat consent dan accepted channel.
- [x] Putuskan role defaults coordinate/approve/emergency/review.
- [x] Putuskan Leave approval independent dari coverage readiness.
- [x] Putuskan emergency review SLA dan consequence overdue.
- [x] Putuskan controlled override atas locked off-day roster.
- [x] Putuskan feature flag package-independent default off.
- [x] Tulis execution record Phase 0.

Mandatory gate:

- [x] Tidak ada keputusan bisnis material Phase 0 yang masih diasumsikan.
- [x] Tidak ada parallel schedule/Leave/Attendance authority pada kontrak yang
      direkomendasikan.
- [x] State machine, role matrix, data contract, dan error taxonomy dibekukan.
- [x] Controlled locked off-day override disetujui untuk Phase 5 dengan snapshot,
      permission, reason, retained lock, dan review guards.
- [x] Baseline 149 PASS, 0 FAIL, 0 SKIP dicatat dan tidak disalahklaim sebagai
      bukti fitur Tukar Jaga.
- [x] Scope Phase 1 hanya foundation, tanpa apply production.

Evidence penyelesaian:

- [x] Audit record, keputusan pengguna/Product/HR, test baseline, schema map, risk
      register, tanggal, actor, dan reviewer dicatat pada Section 27.3.

### Phase 1 — Schema, Repository, State Machine, dan Permission Foundation

Status: `[x] COMPLETE LOCALLY`

Tujuan: menyediakan persistence tenant-safe tanpa mutation roster.

Checklist pekerjaan:

- [x] Buat migration additive case dan event tables.
- [x] Tambahkan indexes tenant/status/site/date/review SLA/source link.
- [x] Implementasikan opaque case key.
- [x] Implementasikan repository tenant-scoped.
- [x] Implementasikan state transition service tanpa roster mutation.
- [x] Implementasikan optimistic revision dan apply claim fields.
- [x] Implementasikan event append dalam caller-owned transaction.
- [x] Tambahkan permission additive dan route mapping.
- [x] Tambahkan feature flag package-independent default off.
- [x] Pastikan history read-only dapat dibaca ketika mutation kill switch off.
- [x] Tambahkan create/detail/list case service dan HTTP tests.
- [x] Tambahkan cross-tenant, cross-site, permission, invalid transition, dan replay tests.
- [x] Tambahkan migration re-run, schema compatibility, dan rollback rehearsal tests.

Mandatory gate:

- [x] Tidak ada write ke `employee_rosters`, Leave, Attendance, atau Assignment.
- [x] Cross-tenant access ditolak pada repository dan HTTP layer.
- [x] State transition invalid tidak dapat dipaksa client; endpoint Phase 1 tidak
      mengekspos transition/apply generik.
- [x] Events immutable dan transaction-aware.
- [x] Feature off menutup mutation tanpa menghilangkan history.
- [x] Migration aman pada copy database disposable.

Evidence penyelesaian:

- [x] Migration, schema diff, permission matrix, commands/results, row counts, risiko,
      dan reviewer dicatat pada Section 27.3.

### Phase 2 — Candidate Search dan Eligibility Preview

Status: `[x] COMPLETE LOCALLY — READ-ONLY PREVIEW, NO ROSTER/CASE MUTATION`

Tujuan: memberi admin daftar kandidat valid tanpa mutation case apply atau roster.

Checklist pekerjaan:

- [x] Implementasikan duty-origin resolver tenant/site scoped.
- [x] Implementasikan replacement Assignment resolver untuk duty date.
- [x] Implementasikan candidate search dengan pagination dan stable identity.
- [x] Implementasikan leave/roster/attendance conflict checks.
- [x] Implementasikan off-day eligibility.
- [x] Implementasikan active Shift/tenant dan explicit Work Mode checks tanpa
      menghidupkan kembali legacy Site Shift availability.
- [x] Implementasikan overnight interval overlap checks.
- [x] Laporkan rest/consecutive-day/hour sebagai `not_evaluated` sampai runtime
      policy owner tersedia; implementasikan blocker hanya bila contract baru
      disetujui.
- [x] Laporkan certification/position sebagai `not_evaluated` sampai mapping
      requirement canonical tersedia; jangan infer dari data Employee saja.
- [x] Pisahkan hard blockers dan warnings.
- [x] Implementasikan freshness token dan deterministic preview.
- [x] Pastikan nama/email hanya display, bukan identity resolver.
- [x] Tambahkan scale query test dan N+1 guard.
- [x] Tambahkan no-mutation assertion untuk valid/invalid preview.

Mandatory gate:

- [x] Search/preview tidak mengubah case state operasional atau roster.
- [x] Candidate tenant/site/date/Assignment isolation lulus.
- [x] Candidate dengan leave/roster/attendance conflict ditolak.
- [x] Off-day candidate ditandai eligible tanpa langsung mengubah roster.
- [x] Stable code dan actionable message tersedia untuk seluruh blocker.
- [x] Query performance memenuhi target yang dikalibrasi.

Evidence penyelesaian:

- [x] Query plan, fixtures, benchmark, before/after row counts, test results, risiko,
      dan reviewer dicatat pada Section 27.3.

### Phase 3 — Planned Coverage dan Integrasi Leave

Status: `[x] COMPLETE LOCALLY — PLANNED APPROVAL, NO ROSTER APPLY`

Tujuan: menyelesaikan koordinasi planned case sampai approved tanpa menulis roster.

Checklist pekerjaan:

- [x] Implementasikan create case dari roster.
- [x] Implementasikan create case dari CTA Leave.
- [x] Link Leave secara read-only dan tenant-safe.
- [x] Implementasikan candidate select/change.
- [x] Implementasikan consent record dan allowed method.
- [x] Implementasikan planned approve/reject/cancel.
- [x] Implementasikan rule Leave readiness hasil keputusan Phase 0.
- [x] Implementasikan stale duty/candidate revalidation.
- [x] Implementasikan PRG/reload-safe detail melalui API idempotency + canonical
      detail URL; HTML form redirect tetap scope UI Phase 6.
- [x] Implementasikan audit dan notification intent.
- [x] Tambahkan test Leave pending/approved/rejected/cancelled setelah case dibuat.
- [x] Tambahkan no-Leave-mutation dan no-roster-mutation assertions.

Mandatory gate:

- [x] Planned case mencapai `APPROVED` dengan audit lengkap.
- [x] Leave tidak pernah dimutasi oleh service Tukar Jaga.
- [x] Duplicate active case untuk duty sama ditolak.
- [x] Candidate change mempertahankan history, bukan overwrite evidence.
- [x] Refresh/back-forward tidak menduplikasi command.
- [x] Belum ada roster mutation pada Phase 3.

Evidence penyelesaian:

- [x] State/event trace, Leave row counts, HTTP/service tests, persistence reload,
      risiko, dan reviewer dicatat pada Section 27.3.

### Phase 4 — Canonical Apply untuk Roster Pengganti

Status: `[x] COMPLETE LOCALLY — ATOMIC PLANNED APPLY TO CANONICAL ROSTER`

Tujuan: menerapkan planned coverage secara atomic ke schedule authority.

Checklist pekerjaan:

- [x] Implementasikan caller-owned transaction apply service.
- [x] Implementasikan compare-and-set claim dan idempotent replay.
- [x] Revalidate case, duty, candidate, Assignment, Leave, roster, dan Attendance.
- [x] Implementasikan insert roster ketika replacement belum memiliki row.
- [x] Implementasikan transform unlocked off-day roster dengan before snapshot.
- [x] Copy target duty shift/site/client/work-mode context secara canonical.
- [x] Gunakan replacement Assignment, bukan original Assignment.
- [x] Set source/source_reference duty coverage.
- [x] Tulis roster, event, after snapshot, dan case APPLIED dalam transaction sama.
- [x] Tambahkan failure injection pada setiap mutation step.
- [x] Tambahkan double-click/two-tabs/race tests.
- [x] Tambahkan Attendance resolver regression setelah reload.
- [x] Pastikan Rotation/Bulk existing tidak menimpa roster hasil Tukar Jaga.

Mandatory gate:

- [x] Apply gagal menghasilkan rollback penuh.
- [x] Replay tidak membuat roster/event apply ganda.
- [x] Duty asal tetap unchanged.
- [x] Replacement roster terbaca setelah reload.
- [x] Attendance readiness memakai replacement roster canonical.
- [x] Assignment, Leave, Attendance event, Timesheet, Overtime, dan Payroll tidak ditulis.
- [x] Cross-tenant/site dan stale preview negative tests lulus.

Evidence penyelesaian:

- [x] Transaction trace, before/after rows, idempotency result, downstream resolver,
      tests, risiko, dan reviewer dicatat pada Section 27.3.

### Phase 5 — Emergency Apply dan Controlled Locked-Roster Override

Status: `[x] COMPLETE LOCALLY — EMERGENCY APPLY AND RETROSPECTIVE REVIEW`

Tujuan: mendukung last-minute replacement tanpa membuka generic roster unlock.

Checklist pekerjaan:

- [x] Implementasikan emergency permission dan explicit confirmation.
- [x] Implementasikan mandatory reason/consent/time-to-shift-start.
- [x] Implementasikan dedicated locked off-day override command.
- [x] Pertahankan lock dan seluruh required work-mode snapshot.
- [x] Enforce Attendance snapshot/event hard blocker.
- [x] Implementasikan emergency state dan REVIEW_REQUIRED.
- [x] Implementasikan reviewer separation-of-duty.
- [x] Implementasikan review result dan overdue SLA.
- [x] Implementasikan alert overdue dan apply anomaly.
- [x] Tambahkan race test check-in bersamaan dengan Emergency Apply.
- [x] Tambahkan test actor mencoba self-review.
- [x] Tambahkan test no fake Leave/no fake Attendance.
- [x] Rehearsal kegagalan pada locked roster disposable.

Mandatory gate:

- [x] Generic roster edit tetap tidak dapat mengubah locked row.
- [x] Hanya dedicated command + permission khusus dapat override eligible off-day.
- [x] Lock tidak dilepas dan before/after audit lengkap.
- [x] Attendance snapshot selalu menang sebagai blocker.
- [x] Emergency Apply menghasilkan review wajib.
- [x] Applier tidak dapat self-review.
- [x] Failure/race tidak menghasilkan partial or contradictory state.

Evidence penyelesaian:

- [x] Locked roster proof, permission denial, race result, review trail, test commands,
      risiko, dan reviewer dicatat pada Section 27.3.

### Phase 6 — UI Workspace, Consent, Approval, dan Notification

Status: `[ ] NOT STARTED`

Tujuan: menyediakan workflow admin lengkap mengikuti pola dashboard canonical.

Checklist pekerjaan:

- [ ] Tambahkan entry Roster -> Tukar Jaga.
- [ ] Implementasikan binder Perlu Ditangani/Sedang Diproses/Riwayat.
- [ ] Implementasikan create planned/emergency form.
- [ ] Implementasikan candidate search/filter/result reasons.
- [ ] Implementasikan consent form.
- [ ] Implementasikan preview before/after.
- [ ] Implementasikan modal approve/apply/emergency/review/cancel.
- [ ] Implementasikan loading/empty/blocker/warning/success/failure/retry states.
- [ ] Tambahkan CTA/badge dari Leave tanpa mencampur ownership.
- [ ] Implementasikan in-app notification/outbox integration jika tersedia.
- [ ] Verifikasi desktop/tablet/mobile, light/dark, overflow, focus, keyboard, ARIA.
- [ ] Pastikan script tidak terinisialisasi ganda setelah reload/navigation.

Mandatory gate:

- [ ] User dapat menyelesaikan planned dan emergency flow melalui UI.
- [ ] UI tidak menawarkan action yang backend akan izinkan berbeda.
- [ ] Blocker dan next action terlihat jelas.
- [ ] Reload/hard refresh/back-forward mempertahankan state.
- [ ] Mobile/accessibility tidak memiliki blocker.
- [ ] Notification failure tidak memalsukan apply failure atau success.

Evidence penyelesaian:

- [ ] Screenshot/video, accessibility result, notification evidence, UI tests,
      risiko, dan reviewer dicatat pada Section 27.3.

### Phase 7 — Attendance/Timesheet Integration dan Safe Recovery

Status: `[ ] NOT STARTED`

Tujuan: membuktikan downstream memakai roster pengganti dan recovery tidak merusak
authority chain.

Checklist pekerjaan:

- [ ] Test check-in readiness replacement setelah apply.
- [ ] Test absent employee dengan approved Leave.
- [ ] Test absent employee tanpa approved Leave/no-show.
- [ ] Test overnight shift dan date boundary.
- [ ] Test Attendance snapshot blocking apply/recovery.
- [ ] Implementasikan pre-apply cancel.
- [ ] Implementasikan safe recovery untuk inserted roster.
- [ ] Implementasikan safe restore untuk replaced off-day roster.
- [ ] Enforce Timesheet/Overtime/Payroll lock blockers.
- [ ] Tambahkan incident guidance untuk post-snapshot correction.
- [ ] Verifikasi official calculation source tidak berubah.
- [ ] Verifikasi Rotation regenerate mempertahankan roster existing.

Mandatory gate:

- [ ] Attendance replacement resolved dari `employee_rosters`.
- [ ] Approved Leave precedence employee asal tetap benar.
- [ ] Safe recovery hanya bekerja sebelum downstream evidence.
- [ ] Recovery mengembalikan exact before state dan mempertahankan event history.
- [ ] Post-lock recovery ditolak dengan actionable message.
- [ ] Timesheet/Overtime/Payroll authority chain tetap utuh.

Evidence penyelesaian:

- [ ] Attendance snapshots/calculations, recovery before/after, lock denial, full
      downstream tests, risiko, dan reviewer dicatat pada Section 27.3.

### Phase 8 — Security, Concurrency, Audit, dan Observability Hardening

Status: `[ ] NOT STARTED`

Tujuan: menutup abuse, race, audit gap, dan operational blind spot.

Checklist pekerjaan:

- [ ] Review tenant/client/site isolation seluruh query dan endpoint.
- [ ] Review CSRF, session, route permission, and IDOR.
- [ ] Review reason/note redaction dan log safety.
- [ ] Jalankan concurrency matrix dua case/duty/candidate/admin/tab.
- [ ] Jalankan idempotency/replay/network-timeout matrix.
- [ ] Verifikasi event immutability dan audit before/after.
- [ ] Implementasikan metrics dan alert Section 24.
- [ ] Implementasikan consistency checker case <-> roster source reference.
- [ ] Implementasikan safe stale APPLYING recovery.
- [ ] Verifikasi kill switch mutation/history behavior.
- [ ] Tambahkan abuse tests untuk self-review dan privilege escalation.
- [ ] Jalankan dependency/static/security checks relevan.

Mandatory gate:

- [ ] Tidak ada cross-tenant/site IDOR.
- [ ] Tidak ada race yang membuat double roster atau double apply.
- [ ] Audit cukup untuk merekonstruksi siapa, kapan, mengapa, dan before/after.
- [ ] Alert dapat mendeteksi review overdue dan inconsistent apply.
- [ ] Stale recovery tidak mengubah roster tanpa proof.
- [ ] Kill switch teruji.

Evidence penyelesaian:

- [ ] Security matrix, concurrency logs, audit sample, metrics/alert output, test
      results, risiko, dan reviewer dicatat pada Section 27.3.

### Phase 9 — Browser E2E, Performance, dan Operational Readiness

Status: `[ ] NOT STARTED`

Tujuan: membuktikan flow nyata, persistence, scale, dan kesiapan operator.

Checklist pekerjaan:

- [ ] Browser E2E planned Leave -> candidate -> approve -> apply -> reload.
- [ ] Browser E2E emergency -> locked off-day -> apply -> review -> reload.
- [ ] Browser E2E blocker no candidate/roster/leave/attendance.
- [ ] Browser E2E double-click/two-tabs/back-forward/network retry.
- [ ] Browser E2E permission/cross-tenant denial.
- [ ] Browser E2E cancellation dan safe recovery.
- [ ] Load test candidate search pada skala tenant representatif.
- [ ] Ukur apply transaction dan SQLite lock duration.
- [ ] Uji notification retry dan alert.
- [ ] Tulis operator runbook, incident, recovery, kill switch, audit lookup.
- [ ] Jalankan full relevant local regression bertahap sesuai AGENTS.md.
- [ ] Rehearsal migration/backup/restore pada database disposable.

Mandatory gate:

- [ ] Browser E2E membuktikan persistence setelah reload.
- [ ] Planned dan emergency happy path lulus.
- [ ] Blocker/race/retry tidak membuat partial write.
- [ ] Performance target dikalibrasi dan terdokumentasi.
- [ ] Full relevant regression 0 unexplained failure.
- [ ] Operator dapat menjalankan recovery/kill switch dari runbook.

Evidence penyelesaian:

- [ ] Video/screenshot/log, PASS/FAIL/SKIP, benchmark, backup/restore, runbook, risiko,
      dan reviewer dicatat pada Section 27.3.

### Phase 10 — Controlled Rollout dan Handover

Status: `[ ] NOT STARTED`

Tujuan: mengaktifkan fitur secara bertahap tanpa menganggap local tests sebagai bukti
production.

Checklist pekerjaan:

- [ ] Feature default off dan package-independent.
- [ ] Enable internal development tenant/site.
- [ ] Jalankan pilot planned case dengan data sintetis/disposable.
- [ ] Jalankan pilot emergency case dengan data sintetis/disposable.
- [ ] Review metrics, audit, alert, notification, kill switch, dan recovery.
- [ ] Enable staging/demo setelah target, credentials, dan change window disetujui.
- [ ] Rehearsal native backup/restore target environment.
- [ ] Pilot production dengan jumlah/site terbatas dan owner operasional.
- [ ] Review feedback admin, kepala grup, approver, dan reviewer.
- [ ] Dokumentasikan known limitation dan incident ownership.
- [ ] Update canonical docs, module status, roadmap, dan evidence index.
- [ ] Dapatkan Product/HR/Operations sign-off.

Mandatory go-live gate:

- [ ] Phase 0-9 lengkap.
- [ ] Kill switch dan native restore terbukti.
- [ ] Permission/tenant/site isolation lulus pada target.
- [ ] Planned dan emergency operator rehearsal lulus.
- [ ] Review overdue monitoring aktif.
- [ ] Tidak ada unexplained failure atau unresolved data integrity blocker.
- [ ] Product/HR/Operations sign-off tersedia.

Evidence penyelesaian:

- [ ] Tenant/site/date/case scope, metrics, audit sample, backup/restore, incident
      owner, sign-off, risiko residual, dan handover link dicatat pada Section 27.3.

### 27.3 Execution Log

Tambahkan baris setiap phase mulai, blocked, dilanjutkan, atau selesai. Jangan hapus
history; koreksi ditambahkan sebagai baris baru.

| Tanggal | Phase | Status | Scope/hasil | File atau migration | Verification | Risiko/gap | Actor/reviewer |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2026-08-16 | Roadmap | COMPLETE | Kebutuhan planned/emergency, boundary canonical, data/flow proposal, phase tracker, test matrix, rollout, dan risk register disusun; tidak ada runtime implementation. | `docs/06-EXECUTION/active-roadmaps/tukar-jaga.md` | Struktur Markdown, references, dan checkbox diperiksa | Working default dan permission/override policy menunggu Phase 0 contract freeze | Codex / arahan pengguna |
| 2026-08-16 | Phase 0 | STARTED | Re-audit runtime, schema, permission, tenant/site scope, downstream chain, feature flag, notification, dan baseline dimulai tanpa runtime mutation. | Roadmap dan source runtime terkait | Read-only trace dan disposable test plan | Worktree Employee Import existing dipertahankan | Codex / instruksi pengguna |
| 2026-08-16 | Phase 0 | TECHNICAL_AUDIT_COMPLETE_AWAITING_APPROVAL | Authority map, drift, eligibility boundary, state/error/role proposal, retention, dan Phase 1 boundary dicatat. | `docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE0_AUDIT.md` | 149 PASS, 0 FAIL, 0 SKIP; SQLite integrity `ok`, FK finding 0 | Product/HR decision bundle dan locked off-day override belum disetujui; tidak ada runtime Tukar Jaga | Codex / reviewer pengguna pending |
| 2026-08-16 | Phase 0 | APPROVED_COMPLETE | Pengguna menginstruksikan lanjut Phase 1; recommendation bundle Section 6 dibekukan sebagai kontrak V1. | Phase 0 audit dan roadmap | Approval instruction tercatat; seluruh Phase 0 gate ditutup | Perubahan kebijakan baru tetap memerlukan approval terpisah | Pengguna / Codex |
| 2026-08-16 | Phase 1 | STARTED | Additive schema, tenant repository, safe state commands, permission, feature control, dan tests dikerjakan tanpa roster mutation. | Runtime/migration/test Phase 1 | Targeted test selama implementasi | Worktree Employee Import existing dipertahankan | Codex / instruksi pengguna |
| 2026-08-16 | Phase 1 | COMPLETE_LOCAL | Case/event foundation, immutable event, revision/claim, tenant/site-safe HTTP list/create/detail, dedicated permissions, dan independent feature card selesai. | `services/duty_coverage.py`; `migrations/20260816_duty_coverage_phase1.sql`; `docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE1_FOUNDATION.md` | 173 PASS, 0 FAIL, 0 SKIP in 707.37s; migration copy integrity `ok`, FK 0; scoped docs validation PASS | PostgreSQL/hosted migration, candidate search, Tukar UI, apply, emergency, notification belum diuji/dibuat; global docs test tetap merah hanya karena 5 metadata Employee Import lama yang tidak diubah | Codex / user authorization |
| 2026-08-16 | Phase 2 | STARTED | Read-only candidate search, Assignment eligibility, conflict classification, freshness, security, dan scale guard dikerjakan tanpa menyimpan selection atau mengubah Roster/case. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase2_candidates.py` | Targeted tests dan query trace selama implementasi | Worktree Employee Import/Phase 1 existing dipertahankan | Codex / instruksi pengguna |
| 2026-08-16 | Phase 2 | COMPLETE_LOCAL | Tenant/site/date-derived candidate preview, opaque identity, active Shift/Work Mode fail-closed validation, Leave/Roster/Attendance/overnight blockers, off-day/pending-Leave warnings, explicit `not_evaluated`, deterministic freshness, dan bounded batch queries selesai. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase2_candidates.py`; `docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE2_CANDIDATE_PREVIEW.md` | Targeted Phase 1+2: 9 PASS in 26.33s; expanded 35-suite dependency/downstream gate: 262 PASS, 0 FAIL, 0 SKIP in 581.40s; final affected-scope gate setelah hardening: 42 PASS in 81.16s; 120-candidate query count tetap <=9 dan preview <1.5s; syntax + scoped docs validation PASS | Belum ada stored selection/consent/Leave readiness/apply/UI; PostgreSQL dan production-scale plan belum terbukti; lima policy tetap `not_evaluated`; global docs validator tetap merah hanya karena 5 metadata Employee Import lama yang tidak diubah | Codex / user authorization |
| 2026-08-16 | Phase 3 | STARTED | Planned coordination dari roster/Leave CTA, candidate selection/change, consent, approval, idempotency, audit, dan Leave readiness dikerjakan tanpa Roster/Leave mutation. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase3_planned.py` | Targeted tests selama implementasi | Tidak menambah schema atau notification delivery; worktree existing dipertahankan | Codex / instruksi pengguna |
| 2026-08-16 | Phase 3 | COMPLETE_LOCAL | Planned case mencapai APPROVED/REJECTED/CANCELLED; candidate change reset DRAFT dan mempertahankan history; consent coordinator dibatasi dan note sensitif disanitasi; Leave canonical dibaca dinamis; CAS/request-key replay/detail reload-safe/audit notification intent selesai. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase3_planned.py`; `docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE3_PLANNED_COORDINATION.md` | Final targeted Phase 1–3: 14 PASS in 46.75s; expanded 36-suite dependency/downstream gate: 267 PASS, 0 FAIL, 0 SKIP in 616.44s sebelum isolated note-redaction hardening; failure injection rollback penuh; protected-owner rows unchanged; syntax + scoped docs validation PASS | Belum ada Roster apply/UI/notification delivery; candidate/request replay scans perlu kalibrasi production; PostgreSQL belum terbukti; lima policy tetap `not_evaluated`; global docs validator tetap merah hanya karena 5 metadata Employee Import lama yang tidak diubah | Codex / user authorization |
| 2026-08-16 | Phase 4 | STARTED | Atomic planned apply, transactional revalidation, canonical Roster insert/off-day transform, replay, rollback, tenant isolation, dan Attendance resolver regression dikerjakan tanpa emergency/UI. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase4_apply.py` | Targeted tests selama implementasi | Locked off-day tetap fail closed untuk Phase 5; worktree existing dipertahankan | Codex / instruksi pengguna |
| 2026-08-16 | Phase 4 | COMPLETE_LOCAL | APPROVED planned case sekarang dapat menghasilkan satu replacement `employee_rosters` canonical dengan replacement Assignment, target duty context, Work Mode snapshot, source provenance, before/after evidence, CAS claim, immutable events, dan replay-safe APPLIED state dalam satu transaction. Original roster serta Assignment/Leave/Attendance/Timesheet/Overtime/Payroll tetap unchanged. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase4_apply.py`; `docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE4_CANONICAL_APPLY.md` | Final Phase 4: 6 PASS; expanded 43-suite dependency/downstream gate: 295 PASS, 0 FAIL, 1 SKIP in 940.70s; five-step failure injection rollback; reload Attendance resolver and Rotation/Bulk precedence proven | UI/browser flow baru Phase 6; satu local HTTPS rehearsal existing skip karena optional cryptography tooling tidak tersedia; emergency/locked override Phase 5, PostgreSQL, notification delivery, dan target rollout belum terbukti | Codex / user authorization |
| 2026-08-16 | Phase 5 | STARTED | Dedicated Emergency Apply, locked off-day retained-lock override, Attendance race guard, retrospective review, SLA/alerts, replay, dan rollback dikerjakan tanpa UI/recovery. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase5_emergency.py` | Targeted tests selama implementasi | Schema Phase 1 sudah memadai; worktree existing dipertahankan | Codex / instruksi pengguna |
| 2026-08-16 | Phase 5 | COMPLETE_LOCAL | Emergency case dapat insert atau controlled-transform replacement roster canonical; locked off-day hanya lewat permission khusus, lock tetap identik, reason/consent/time-to-shift-start tersimpan, Attendance menang pada race, hasil langsung REVIEW_PENDING dengan SLA 24 jam, dan review approve/reject menolak self-review. Overdue/anomaly tersedia sebagai alert read-only dan event review. | `services/duty_coverage.py`; `app.py`; `tests/test_duty_coverage_phase5_emergency.py`; `docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE5_EMERGENCY_REVIEW.md` | Final Phase 5: 5 PASS in 17.04s; combined Phase 1–5: 25 PASS in 83.21s sebelum isolated kill-switch assertion; expanded 44-suite gate: 300 PASS, 0 FAIL, 1 SKIP in 957.46s; seven-boundary rollback and two-connection Attendance race proven | UI/browser E2E dan notification delivery Phase 6; recovery/Timesheet overdue enforcement Phase 7; one existing HTTPS rehearsal skip karena optional cryptography tooling; PostgreSQL/target rollout belum terbukti | Codex / user authorization |

### 27.4 Aturan Memperbarui Tracker

1. Hanya satu phase boleh `[-]`.
2. Tulis `STARTED` sebelum coding phase.
3. Centang item segera setelah behavior dan test spesifik terbukti.
4. Jika blocked, gunakan `[!]` dan catat owner/aksi unblock.
5. Jangan mencentang browser/manual test dari static selector assertion.
6. Catat command dan jumlah PASS/FAIL/SKIP.
7. Phase hanya `[x]` setelah checklist, mandatory gate, dan evidence lengkap.
8. Update desain dahulu bila contract berubah.
9. Jangan menghapus history keputusan atau failure.
10. Jangan memulai phase berikutnya untuk menyembunyikan gate yang belum lulus.

## 28. Test Matrix Wajib

### 28.1 Unit

- state transition valid/invalid;
- stable error codes;
- reason/note normalization;
- consent method;
- permission action mapping;
- date/time/overnight interval;
- roster none/off-day/scheduled classification;
- Leave/Attendance conflict classification;
- work-rest/consecutive-day policy;
- snapshot checksum dan revision;
- idempotency key;
- safe redaction.

### 28.2 Domain/Service

- create/select/confirm/approve/reject/cancel;
- planned Leave status matrix;
- emergency apply/review separation;
- candidate Assignment/site/date resolution;
- roster insert dan off-day transform;
- original roster unchanged;
- atomic rollback pada setiap step;
- idempotent replay;
- stale revision;
- safe recovery inserted/off-day;
- post-snapshot/lock denial.

### 28.3 Database/Integration

- migration fresh/upgrade/re-run;
- FK/index/unique/check constraints;
- transaction rollback;
- two case same duty;
- two candidates same employee/date;
- two admins same case;
- event immutability;
- source/source_reference consistency;
- feature flag persistence;
- disposable backup/restore.

### 28.4 HTTP/Security

- anonymous/auth denial;
- permission per action;
- CSRF mutation;
- cross-tenant/cross-client/cross-site IDOR;
- opaque case key;
- request tenant tampering;
- employee/roster/Leave/Assignment ID tampering;
- self-review denial;
- feature off/kill switch;
- stale/double submit;
- log/audit sanitization.

### 28.5 Regression

- daily roster create/edit/list/filter/lock;
- bulk shift/copy/import CSV;
- Rotation & Crew preview/apply/existing precedence;
- Leave submit/approve/reject/cancel;
- Attendance readiness/check-in/calculation/correction;
- Timesheet approve/lock;
- Overtime approval/period lock;
- Payroll official source;
- Employee/Assignment identity resolution;
- Jinja route/template integrity;
- Owner Console feature builder jika dipakai.

### 28.6 Browser E2E

Minimal browser E2E nyata:

1. login sebagai coordinator;
2. buat planned case dari roster/Leave;
3. cari candidate dan lihat blocker/warning;
4. catat consent;
5. approve dan apply;
6. reload membuktikan roster replacement;
7. check Attendance readiness;
8. buat emergency case pada locked off-day;
9. Emergency Apply;
10. login sebagai reviewer berbeda dan review;
11. safe cancel/recovery sebelum snapshot;
12. post-snapshot recovery ditolak;
13. cross-tenant actor tidak dapat melihat/mengubah case;
14. back/forward/double-click/retry tidak replay mutation.

Static assertion bukan pengganti browser E2E.

## 29. Rollout, Feature Flag, dan Recovery

Feature flag yang direkomendasikan:

```text
duty_coverage_tukar_jaga
```

Rollout:

1. default off;
2. internal development tenant/site;
3. non-production planned pilot;
4. non-production emergency drill;
5. staging/demo operator rehearsal;
6. satu production site dengan incident owner;
7. evaluasi sebelum tenant/site berikutnya.

Feature flag direkomendasikan package-independent melalui Tool Builder `Fitur
Independen`, mengikuti pola Employee Import, tetapi keputusan final dibuat Phase 0.

Kill switch:

- menutup create/select/approve/apply/emergency/review mutation baru sesuai incident
  mode;
- history, audit, dan already-applied roster tetap readable;
- tidak menghapus case atau roster;
- tidak mengubah Leave/Attendance/Payroll;
- memiliki audit siapa/kapan/mengapa.

Recovery selalu mengikuti Section 25 dan tidak menggunakan hard-delete script ad hoc.

## 30. Risk Register

| Risiko | Dampak | Mitigasi/Gate |
| --- | --- | --- |
| Membuat schedule authority kedua | Attendance berbeda dari UI Tukar Jaga | Hasil apply wajib `employee_rosters`; ADR-004 regression |
| Menghapus roster employee asal | Sejarah no-show/Leave hilang | Original roster immutable oleh coverage apply |
| Kandidat sudah bekerja shift lain | Double duty dan pelanggaran jam kerja | One roster/date v1 + interval/policy validation |
| Roster off-day locked tidak dapat diganti | Emergency flow tidak berguna | Dedicated permissioned override, lock retained, no snapshot |
| Override locked terlalu longgar | Fraud/perubahan jadwal tanpa kontrol | Separate permission, reason, audit, review, self-review denial |
| Attendance snapshot sudah terbentuk | Historical calculation berubah | Hard blocker; correction owner menangani |
| Leave pending dianggap approved | Absence employee asal salah | Link read-only; only approved Leave affects Attendance |
| Coverage menjadi blocker hak Leave | Kebijakan HR salah dan operasional macet | Leave approval independent sebagai working recommendation |
| Assignment employee berubah diam-diam | Deployment/history rusak | Assignment read-only eligibility only |
| Cross-tenant/site candidate | Data leak dan salah penempatan | Actor-derived tenant, same-site v1, negative tests |
| Candidate consent tidak nyata | Sengketa operasional | Method/time/actor/note + optional self-service future |
| Dua admin apply bersamaan | Duplicate/contradictory roster | CAS claim, revision, unique constraints, idempotency |
| Candidate check-in bersamaan apply | Salah work plan snapshot | Transactional revalidation + Attendance event blocker |
| Emergency tidak direview | Abuse tidak terdeteksi | REVIEW_REQUIRED, SLA, alert, segregation of duties |
| Recovery menghapus evidence | Audit dan Payroll dispute | Guarded restore, append-only events, no post-snapshot rollback |
| Notification gagal | Employee tidak tahu perubahan | Retry/outbox; UI status authority; alert delivery failure |
| Regenerate Rotation menimpa coverage | Roster replacement hilang | Existing roster precedence regression |
| Dua shift per tanggal diminta | Schema v1 tidak mendukung | Explicit out-of-scope dan product/schema decision baru |
| Scope melebar ke overtime/payroll | Duplicate authority | Downstream owner consumes Attendance only |
| Feature langsung aktif semua tenant | Operasional belum siap | Independent flag default off + staged rollout |

## 31. Definition of Done

Fitur belum Done hanya karena tombol dan form tersedia. Done apabila:

- [x] Product decisions Phase 0 disetujui dan terdokumentasi.
- [x] `employee_rosters` tetap schedule authority tunggal.
- [ ] Planned dan emergency flow tersambung end-to-end.
- [ ] Duty asal tidak dihapus atau dipindahkan.
- [x] Replacement Assignment valid dan tidak dimutasi.
- [x] Leave tidak dimutasi oleh Tukar Jaga.
- [x] Candidate validation tenant/site/date/shift/leave/attendance lulus.
- [x] Roster insert/off-day transform atomic dan idempotent.
- [x] Locked override hanya melalui permission khusus dan no snapshot.
- [ ] Emergency Apply selalu direview actor berbeda.
- [x] Attendance replacement membaca roster canonical setelah reload.
- [ ] Attendance snapshot dan downstream lock memblokir unsafe change.
- [ ] Safe recovery terbukti sebelum snapshot dan ditolak sesudahnya.
- [ ] Audit/event dapat merekonstruksi seluruh keputusan.
- [ ] Tenant/permission/CSRF/IDOR negative tests lulus.
- [x] Concurrency/replay/failure injection lulus tanpa partial write.
- [ ] Desktop/mobile/theme/accessibility tidak memiliki blocker.
- [ ] Unit/domain/API/database/regression/smoke/browser E2E lulus.
- [ ] PASS/FAIL/SKIP dan batas verifikasi dilaporkan.
- [ ] Feature flag, kill switch, backup/restore, dan runbook direhearsal.
- [ ] Controlled pilot dan Product/HR/Operations sign-off tersedia.
- [ ] Canonical docs, module status, evidence, dan handover diperbarui.

## 32. Checklist Agent per Phase

Sebelum coding:

- [ ] Baca ulang source of truth Section 3.
- [ ] Periksa `git status` dan jangan menimpa perubahan user.
- [ ] Trace flow lintas layer.
- [ ] Konfirmasi canonical owner setiap data/mutation.
- [ ] Tetapkan scope/non-scope phase.
- [ ] Catat baseline tests dan known failures.
- [ ] Pastikan keputusan bisnis phase sudah disetujui.

Saat coding:

- [ ] Gunakan service/repository boundary.
- [ ] Jaga tenant/client/site filter setiap query.
- [ ] Gunakan stable Employee/roster/case identity.
- [ ] Jangan membuat parallel schedule authority.
- [ ] Jangan mengubah Leave, Assignment, Attendance, atau Payroll owner.
- [ ] Tambahkan test failure, concurrency, security bersama behavior.
- [ ] Jangan log raw personal/sensitive note.
- [ ] Jangan memperluas modul lain tanpa approval.

Sebelum menyatakan phase selesai:

- [ ] Jalankan targeted tests.
- [ ] Jalankan dependency/downstream regression relevan.
- [ ] Buktikan no partial write dan no unauthorized side effect.
- [ ] Buktikan state setelah reload.
- [ ] Catat PASS/FAIL/SKIP dan command.
- [ ] Update tracker, execution log, dan execution record.
- [ ] Laporkan risiko/gap dan rekomendasi prioritas berikutnya.

## 33. Keputusan Phase 0 yang Sudah Disetujui

Pengguna menyetujui recommendation bundle melalui instruksi melanjutkan Phase 1.
Kontrak V1 yang dibekukan adalah:

1. V1 same-tenant/same-site dan satu arah; cross-site, symmetric swap, serta
   multi-shift/day ditunda.
2. Kandidat wajib memiliki Assignment aktif dan efektif pada site/tanggal target.
3. Koordinator dapat mencatat consent in-person, telepon, atau chat; self-service
   ditunda.
4. Planned case boleh disiapkan saat Leave pending, tetapi apply menunggu Leave
   approved. Leave tetap boleh approved tanpa pengganti.
5. Role default mengikuti permission matrix audit/Phase 1; `client_admin` tidak
   memiliki akses V1.
6. Emergency locked off-day override disetujui hanya dengan permission, reason,
   retained lock, snapshot guard, dan review. Scheduled locked roster tetap blocker.
7. Emergency review SLA 24 jam; overdue/unresolved review memblokir Timesheet
   affected Employee/date, bukan seluruh tenant.
8. Rest/hour/consecutive-day/certification/position menghasilkan `not_evaluated`
   sampai canonical policy owner tersedia.
9. Feature package-independent, global plus tenant toggle, default off; history
   tetap readable saat mutation off.
10. Case/event retention 1.825 hari; notification delivery record 180 hari; note
    diminimalkan dan disanitasi.
11. V1 notification in-app untuk actor operasional relevan; channel eksternal
    ditunda.
12. Server menentukan planned menjadi emergency dari operational check-in boundary.
13. Recovery pre-Attendance memerlukan approval setara apply dan reason; sesudah
    Attendance evidence wajib memakai correction/downstream owner.
14. Approved Leave cancellation di masa depan tidak boleh silent-reverse coverage.

## 34. Prioritas Eksekusi Berikutnya

Prioritas tertinggi berikutnya adalah **Phase 6 — UI Workspace, Consent, Approval,
dan Notification**. Phase 5 selesai secara lokal dan backend/API planned serta
emergency kini tersedia melalui canonical Roster dengan review retrospektif.

Phase 6 memerlukan instruksi pengguna berikutnya karena mulai membangun surface UI
operator, binder state, modal mutation, responsive/accessibility behavior, dan
notification delivery. UI wajib hanya mengekspos action sesuai permission/state
backend dan harus mempertahankan reload/back-forward/idempotency behavior yang sudah
terbukti pada Phase 3–5.
