---
title: Assignment and Deployment Active Roadmap
document_type: execution
status: ACTIVE
module: assignment
concern: assignment-deployment-canonical-convergence
owner: assignment
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md
  - docs/90-ARCHIVE/completed-roadmaps/assignment/TODO-assignment-deployment-live.md
code_references:
  - services/assignment.py
  - services/assignment_identity_migration.py
  - services/employee/readiness.py
  - services/account_provisioning.py
  - app.py
  - tests/test_assignment_employee_readiness_phase_a.py
  - tests/test_employee_readiness_phase_b.py
  - tests/test_assignment_identity_phase_c.py
  - tests/test_assignment_ui_phase_d.py
  - tests/test_assignment_phase_f_regression.py
  - tests/test_assignment_phase_f_browser_e2e.py
  - tests/test_assignment_data_quality_report.py
  - tests/test_employee_account_phase_k.py
---

# Assignment and Deployment Active Roadmap

> **Current contract amendment (2026-09-09):** Assignment Position is optional; when
> supplied it resolves through active tenant-scoped Organization Structure. Assisted
> Employee credentials are currently 8 characters/72 hours. Older phase-ledger entries
> below preserve checkpoint history and are not current contract authority.

## Scope

Converge the existing assignment service/data path into one tenant-safe, dated deployment authority without changing Employee or Organization ownership.

## Current baseline

- Phase 0 audit and safety baseline: complete.
- Employee readiness Phase A contract/audit dan Phase B activation runtime: complete.
- Canonical Assignment identity Phase C dan disposable migration rehearsal: complete.
- Employee-owned Assignment UI/API integration Phase D: complete.
- PKWT and downstream convergence Phase E: complete.
- Regression, local UAT, dan documentation gate Phase F: complete.
- Active service/repository: `services/assignment.py`.
- Active persistence: `assignments` and compatibility `pending_employee_assignments`.
- Canonical boundary: [Assignment module](../../05-MODULES/assignment.md) and [ADR-003](../../04-DECISIONS/ADR-003-assignment-separate-dated-domain.md).
- Employee Import tetap `create-only` dan `draft-only`; import tidak membuat User,
  credential, invitation, atau Assignment sebagai side effect.

## Historical runtime finding 2026-08-24 — resolved by Phase B–F

Audit read-only setelah Employee hasil import diubah dari `draft` menjadi `active`
menemukan lifecycle dan identity contract yang terputus:

1. Employee Detail menyimpan perubahan `employment_status` ke
   `employee_employments`, tetapi tidak menyinkronkan `employees.is_active` dan tidak
   membuat atau menautkan User.
2. Halaman Assignment mengisi dropdown dari `users` dengan role `employee`, bukan dari
   Employee Master yang eligible.
3. Create Assignment mengirim `employee_user_id`; schema existing masih mewajibkan
   `assignments.employee_user_id`, sedangkan `assignments.employee_id` masih optional.
4. Employee yang terlihat `active` di Employee Directory tetap tidak muncul apabila
   belum mempunyai User. Menyinkronkan `employees.is_active` saja tidak akan
   menyelesaikan defect ini.
5. Header Employee menghitung profile completeness dari enam section, sementara filter
   Employee Directory memakai daftar field incomplete yang berbeda. Belum ada satu
   readiness contract canonical atau threshold 40% pada runtime.

Klasifikasi: **operational blocker untuk handoff Employee -> Assignment**, tetapi bukan
defect pada kontrak draft-only Employee Import. Belum ada runtime, schema, atau data
yang diubah oleh pencatatan ini.

## Frozen planning contract

Kontrak berikut telah dibuktikan dan dibekukan pada Phase A sebelum runtime
implementation:

1. Employee `draft` tidak pernah menjadi kandidat Assignment, termasuk ketika profile
   completeness mencapai 100%.
2. Employee pre-operational dengan completeness di bawah 40% tetap atau otomatis
   menjadi `draft`. HR boleh mempertahankan Employee sebagai `draft` secara manual.
3. Mencapai threshold tidak mengaktifkan Employee secara otomatis. Runtime hanya
   menghitung `READY_FOR_ACTIVATION`; aktivasi tetap aksi eksplisit dan auditable.
4. Employee aktif tidak boleh otomatis kembali menjadi `draft` ketika nilai
   completeness menurun. Penghapusan field kritis ditolak atau menghasilkan
   `NEEDS_ATTENTION`, bukan silent operational deactivation.
5. Status kandidat yang direncanakan adalah `active`, `probation`, `contract`, dan
   `permanent`. `draft`, `suspended`, `inactive`, `resigned`, `terminated`, `retired`,
   dan `blacklisted` tidak boleh dipakai untuk Assignment baru.
6. Account status adalah concern terpisah. Aktivasi Employee maupun Import tidak boleh
   otomatis membuat User, password, invitation, atau Assignment.
7. `employees.id` menjadi identity canonical Assignment. `employee_user_id` adalah
   compatibility/login relation yang ditargetkan optional setelah migration dan
   downstream rehearsal terbukti aman.
8. `pending_employee_assignments` hanya compatibility bridge selama convergence dan
   tidak menjadi domain owner baru.

Threshold 40% tidak boleh diterapkan sebagai asumsi nilai kontinu. Phase A membekukan
kalkulator enam boolean section existing dengan hasil `0, 17, 33, 50, 67, 83, 100`;
threshold 40% secara efektif berarti minimal tiga section atau 50%. Critical-field
hard gate terpisah memastikan Employee tidak dapat lolos hanya dengan section
non-kritis.

Evidence:

- [Assignment Employee Readiness Phase A](../../08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_A.md);
- [Assignment Employee Readiness Phase B](../../08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_B.md).
- [Assignment Identity Phase C](../../08-REFERENCE/assignment/ASSIGNMENT_IDENTITY_PHASE_C.md).
- [Assignment UI/API Phase D](../../08-REFERENCE/assignment/ASSIGNMENT_UI_PHASE_D.md).
- [Assignment Downstream Phase E](../../08-REFERENCE/assignment/ASSIGNMENT_DOWNSTREAM_PHASE_E.md).
- [Assignment completion Phase F](../../08-REFERENCE/assignment/ASSIGNMENT_PHASE_F_COMPLETION.md).

## Target lifecycle and readiness

```text
Employee baru/import
-> DRAFT (auto atau manual)
-> profile dilengkapi
-> READY_FOR_ACTIVATION (computed, tidak disimpan sebagai lifecycle status)
-> aktivasi eksplisit dan validasi ulang
-> ACTIVE / eligible untuk Assignment
-> User provisioning terpisah bila login diperlukan
```

Assignment eligibility wajib menggabungkan:

- tenant dan Employee identity valid serta tidak deleted/archived;
- employment status eligible;
- canonical completeness minimal 40%;
- critical fields lengkap: tenant, employee number/NIP, nama, email valid dan unik,
  telepon utama, alamat utama, join date, department, dan position;
- Site target aktif dan satu tenant;
- effective date valid dan tidak membuat overlap yang dilarang;
- account status hanya ditampilkan sebagai readiness information, bukan selector owner.

Expected UI matrix:

| Employee state | Assignment candidate |
| --- | --- |
| Draft, completeness 100% | Tidak muncul |
| Active, completeness 33% | Tidak eligible; corrective reason tersedia |
| Active, completeness >= 40%, critical field kurang | Tidak eligible; field blocker tersedia |
| Active dan eligible, User belum ada | Muncul dengan status `Akun belum tersedia` |
| Active dan eligible, User sudah tertaut | Muncul satu kali |
| Suspended/exit/blacklisted | Tidak dapat dipakai untuk Assignment baru |

## Phased remediation plan

### Phase A — Contract freeze and data-quality audit

- [x] **COMPLETE — 2026-08-24.** Contract dan evidence dibekukan pada
      [reference Phase A](../../08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_A.md).
- [x] Bekukan satu completeness calculator shared oleh Header, Directory, activation,
      dan Assignment eligibility.
- [x] Bekukan bobot/rounding threshold 40% serta critical-field hard gate.
- [x] Audit kombinasi `employees.is_active`, `employment_status`, User, pending
      Assignment, dan Assignment per tenant tanpa mutation.
- [x] Klasifikasikan active-visible/root-inactive, active-without-User,
      assignment-without-employee-id, duplicate, dan ambiguous identity rows.
- [x] Bekukan status eligibility, effective-date, overlap, dan behavior active record
      ketika completeness turun.
- [x] Simpan synthetic fixture tanpa PII dan baseline regression yang mereproduksi
      Employee active tetapi tidak muncul di Assignment.

### Phase B — Employee activation readiness

- [x] **COMPLETE — 2026-08-24.** Runtime dan evidence tercatat pada
      [reference Phase B](../../08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_B.md).
- [x] Buat satu readiness service tanpa domain side effect.
- [x] Pisahkan `Simpan Employment` dari aksi `Aktifkan Employee`.
- [x] Aktivasi mengulang status, threshold, critical field, tenant, dan concurrency
      validation di backend.
- [x] Satu transaksi menyinkronkan `employment_status`, compatibility
      `employees.is_active`, history, dan audit.
- [x] Aktivasi tidak membuat User, credential, invitation, Assignment, Attendance,
      atau Payroll state.
- [x] Manual draft hanya boleh pada record pre-operational; record dengan dependency
      aktif wajib memakai lifecycle flow yang sesuai.

### Phase C — Canonical Assignment identity and migration rehearsal

- [x] **COMPLETE — 2026-08-24.** Employee-first service/schema runner dan disposable
      rehearsal tercatat pada [reference Phase C](../../08-REFERENCE/assignment/ASSIGNMENT_IDENTITY_PHASE_C.md).
- [x] Inventarisasi dan konvergensikan legacy Admin Create auto-provisioning agar tidak
      mempertahankan parallel User-owned Assignment path selama identity migration.
- [x] Jadikan `employee_id` input dan identity canonical service/repository.
- [x] Backfill existing Assignment secara tenant-safe; mapping ambigu tidak ditebak dan
      masuk remediation report.
- [x] Rehearse perubahan `employee_id` mandatory dan `employee_user_id` optional pada
      database disposable, termasuk rollback/recovery.
- [x] Tambahkan index, foreign key, overlap guard, dan tenant constraint yang relevan.
- [x] Definisikan convergence atau retirement terukur untuk pending Assignment tanpa
      kehilangan history.

### Phase D — Assignment UI/API integration

- [x] **COMPLETE — 2026-08-24.** Employee-owned selector/API/list/reload tercatat pada
      [reference Phase D](../../08-REFERENCE/assignment/ASSIGNMENT_UI_PHASE_D.md).
- [x] Dropdown/query mengambil eligible Employee Master, bukan daftar User.
- [x] Form dan endpoint mengirim `employee_id`; backend tidak mempercayai eligibility
      dari UI.
- [x] Tampilkan employment status, completeness, account readiness, serta alasan
      exclusion/corrective action yang tidak membocorkan PII.
- [x] Employee tanpa User tetap terlihat sesuai contract dan tidak memicu provisioning
      otomatis.
- [x] Create/update/list/detail/reload memakai contract identity yang sama.

### Phase E — PKWT and downstream convergence

- [x] **COMPLETE — 2026-08-24.** Contract, audit matrix, compatibility boundary,
      dan verification tercatat pada [reference Phase E](../../08-REFERENCE/assignment/ASSIGNMENT_DOWNSTREAM_PHASE_E.md).
- [x] PKWT membuktikan Employee dan Assignment cocok melalui `employee_id`, bukan email.
- [x] Bekukan validasi periode PKWT terhadap Assignment dan employment period.
- [x] Account readiness tetap prerequisite login/Attendance, bukan prerequisite
      legal Employee identity.
- [x] Audit dan migrasikan Movement, Roster, Work Plan, Attendance, Timesheet, Payroll,
      dan reporting consumer yang masih mengasumsikan `employee_user_id` atau email.
- [x] Pertahankan Attendance-to-Payroll chain canonical dan jangan membuat fallback
      identity baru.

### Phase F — Regression, UAT, and documentation gate

- [x] **COMPLETE — 2026-08-24.** Final regression, Chromium hard-reload UAT,
      Import handoff, concurrency, dan documentation gate tercatat pada
      [reference Phase F](../../08-REFERENCE/assignment/ASSIGNMENT_PHASE_F_COMPLETION.md).
- [x] Unit, service, API, database, integration, migration, tenant-isolation, dan
      browser E2E lulus pada disposable resources.
- [x] Draft 100% tetap tersembunyi; eligible Active muncul setelah hard reload.
- [x] Active tanpa User dan Active dengan User mengikuti contract tanpa duplicate.
- [x] Failure/concurrency tidak menghasilkan partial activation atau Assignment.
- [x] Tidak ada auto credential, invitation, Attendance, atau Payroll side effect.
- [x] Existing Assignment dan history tetap terbaca setelah migration.
- [x] Handoff Import Draft -> review -> explicit activation -> Assignment candidate
      dibuktikan sebelum Employee Import Phase 18 melepaskan external rollout.
- [x] Update canonical Employee/Assignment/PKWT documentation setelah runtime terbukti.

## Planned extension — Employee multi-select and admin-assisted account provisioning

Status: **PHASE_K_COMPLETE / PHASE_L_READY**. Phase G membekukan contract pada
[evidence Phase G](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_G.md)
dan Phase H membuktikan selection serta preview read-only pada
[evidence Phase H](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_H.md).
Phase I membuktikan atomic Movement Draft dan Phase J membuktikan canonical Resign serta
soft Archive pada resource lokal disposable. Belum ada authority untuk membuat User
atau menjalankan migration/deployment pada environment non-disposable.

### Runtime audit and design boundary

- List Employee mempunyai toolbar Filter/Column/Search/Export, menu aksi `⋮` per baris,
  mode `Pilih` current-page, preview, persisted batch history, serta execute untuk
  Movement Draft, Resign, dan soft Archive. Assisted account masih preview read-only.
- Movement memiliki canonical request service, permission, conflict check, dan jalur
  Draft -> Submit -> Approve -> Apply. Bulk Movement harus membuat request Draft dan
  tidak boleh langsung mengubah Employee.
- Single dan bulk Resign memakai canonical `ResignationService` dengan transaction
  dimiliki caller. Bulk coordinator all-or-none menulis resignation/history, menutup
  Assignment aktif, dan menonaktifkan exact-tenant User Employee.
- Admin List Employee memakai `Nonaktifkan / Arsipkan` dan canonical soft Archive untuk
  single maupun bulk. Active/open/dependency state diblokir dan hard delete tidak
  tersedia. Legacy Client Dashboard removal tetap concern terpisah yang belum
  dikonvergensikan pada phase ini.
- Signup existing mewajibkan password dan selfie sebelum User dibuat. User mempunyai
  `must_change_password` dan `selfie_path`, tetapi flag password saat ini hanya menjadi
  banner dan belum membatasi route/API. First-login onboarding gate wajib dibuat
  sebelum assisted provisioning diaktifkan.
- Email User saat ini unik secara global. Backend wajib menolak email kosong/tidak
  valid, duplicate, role non-Employee, atau User tenant lain tanpa menebak/re-parenting.
- Legacy helper yang membuat User dengan shared initial password tidak boleh menjadi
  owner baru atau disalin. Assisted provisioning harus menjadi satu platform-owned
  service dan menjadi convergence target terukur untuk provisioning Employee.

### UX contract

Label entry mode yang dipilih adalah **`Pilih`**, bukan `Bulk`, karena menjelaskan aksi
operator tanpa jargon. Toolbar dan kolom terakhir mempunyai dua state:

```text
Normal
[Filter] [Column] [Search] [Export] [Pilih]
... | Actions: [⋮]

Selection mode
[Filter] [Column] [Search] [Export] [Batal pilih] [3 dipilih] [⋮]
... | Pilih:   [ ]
```

- Klik `Pilih` mengaktifkan selection mode tanpa mutation.
- Menu `⋮` per baris disembunyikan, bukan hanya di-disable, lalu diganti checkbox pada
  sel yang sama. Keluar selection mode mengembalikan menu per baris.
- Header `Actions` berubah menjadi checkbox `Pilih semua di halaman ini`; tidak ada
  `select all filtered results` pada versi pertama.
- Menu kolektif `⋮` tampil di sebelah `Batal pilih`, disabled ketika nol pilihan, dan
  mempunyai accessible name `Aksi untuk N Employee terpilih`.
- Selection dibatasi halaman aktif, maksimum 50 Employee untuk Movement/provisioning
  dan 20 untuk Resign/archive. Search, filter, pagination, atau reload menghapus
  selection; UI meminta konfirmasi bila pilihan belum kosong.
- Desktop dan mobile menampilkan selected-count yang selalu terlihat. Mobile memakai
  sticky action bar agar operator tidak harus kembali ke atas tabel.
- Menu hanya menampilkan action yang diizinkan permission actor. Hidden/disabled UI
  bukan authorization; seluruh eligibility dihitung ulang di backend.

### Bulk action contract

| Option | Canonical behavior | Confirmation and atomicity | Explicit exclusions |
| --- | --- | --- | --- |
| `Buat Movement` | Satu common form untuk type, effective date, reason, dan target values; menghasilkan satu individual Movement **Draft** per Employee melalui canonical service. | Preview semua conflict/field change; create all-or-none dengan batch ID. Submit/Approve/Apply tetap workflow existing. | Tidak auto-submit, approve, apply, membuat Assignment, atau mengubah Employee langsung. |
| `Proses Resign` | Wizard common resign date/reason lalu grid nilai finansial per Employee; memakai resignation/lifecycle owner yang direfactor agar menerima shared transaction. | Preview dampak Assignment/User/payroll, typed confirmation `RESIGN N EMPLOYEE`, all-or-none, maksimum 20. | Tidak boleh memakai nilai finansial satu Employee secara diam-diam untuk semua; tidak boleh partial tanpa result yang auditable. |
| `Nonaktifkan / Arsipkan` | Hanya Employee Draft/inactive yang tidak memiliki dependency operasional yang memblokir; memakai lifecycle/archive service, bukan hard delete. | Preview blocker, typed confirmation `ARSIPKAN N EMPLOYEE`, all-or-none, maksimum 20. | Active Assignment, Attendance/Payroll dependency, open Movement/Resign, dan hard delete diblokir; operator diarahkan ke Movement/Resign. |
| `Daftarkan akun oleh Admin` | Membuat User role `employee` dari exact canonical Employee work email dan tenant melalui platform-owned provisioning service. Account menjadi `Registered - Setup pending`. | Preview eligible/blocker, explicit acknowledgement, all-or-none, idempotent, maksimum 50. Temporary credential ditampilkan sekali per Employee. | Tidak mengaktifkan Draft Employee, membuat Assignment/PKWT, mengubah site, atau menyentuh Attendance/Payroll. Existing User tidak di-reset atau diambil alih. |

Permission minimum:

- Movement: existing `employee_movement.create`;
- Resign: dedicated `employee.resign.bulk` plus existing Employee action authority;
- Archive: dedicated `employee.archive.bulk`;
- assisted account: new `employee_account.provision`;
- preview dan execute memakai permission, tenant, Employee scope, CSRF, dan
  idempotency checks yang sama.

### Assisted account and first-login contract

Modal konfirmasi yang direncanakan:

> Anda akan membuat akun untuk N Employee. Mereka tidak perlu melakukan registrasi
> mandiri. Akun langsung tercatat sebagai Registered, tetapi akses operasional tetap
> dikunci sampai Employee mengambil/mengunggah foto dan mengganti password pada login
> pertama. Assignment dan PKWT tidak dibuat oleh proses ini.

Operator wajib mencentang `Saya akan menyampaikan kredensial melalui jalur privat`
sebelum tombol `Daftarkan akun` aktif.

Credential policy yang direkomendasikan dan menjadi security gate:

- shared password `test1234` **ditolak untuk production design** karena predictable,
  dapat dipakai lintas akun, dan memungkinkan account takeover sebelum Employee login;
- setiap Employee memperoleh random temporary password minimal 12 karakter atau
  one-time setup credential yang unik, berlaku maksimum 72 jam, dan dapat diregenerate;
- plaintext hanya tersedia pada response sukses satu kali untuk copy individual,
  tidak disimpan di database, log, audit, CSV/XLSX, atau dokumentasi;
- password disimpan sebagai hash, `must_change_password=1`, login tetap rate-limited,
  dan reset/reissue merevoke credential sebelumnya;
- kehilangan response tidak memerlukan membaca password lama; admin memakai action
  `Reset password` yang auditable.

State account yang tampil pada Directory:

| State | Meaning |
| --- | --- |
| `Unregistered` | Tidak ada User employee tenant-safe. |
| `Registered - Setup pending` | User sudah dibuat, tetapi photo/password onboarding belum lengkap. |
| `Registered - Ready` | Password awal sudah diganti dan reference photo tersedia. |
| `Registered - Disabled` | User ada tetapi nonaktif; tidak dicampur dengan Unregistered. |

First-login flow untuk assisted account:

1. Employee login menggunakan email dan temporary credential unik.
2. Session masuk onboarding-only mode. Semua dashboard/operational API selain
   onboarding, password update, profile-photo upload, dan logout ditolak server-side.
3. Landing pertama menampilkan `Ambil Selfie` pada mobile dan `Ambil / Unggah Foto`
   pada desktop. Account tetap Registered walaupun foto belum tersedia.
4. File melewati existing image validation; source/capture mode dan actor/time dicatat.
   Upload desktop belum berarti biometric verification dan harus ditandai demikian.
5. Employee mengganti temporary password. Completion memerlukan photo tersedia dan
   `must_change_password=0`.
6. Setelah state menjadi `Registered - Ready`, session diregenerate dan Employee baru
   diarahkan ke dashboard normal.

### Backend, persistence, and audit contract

- Platform/Auth menjadi owner credential dan onboarding; Employee service hanya
  menyediakan tenant-scoped identity/readiness snapshot. Relasi memakai `employee_id`,
  bukan email sebagai identity internal.
- Tambahkan additive provisioning/batch persistence yang menyimpan batch ID, action,
  actor, tenant, selected Employee IDs, preview digest, row version, child status,
  expiry, dan audit timestamps; tidak pernah menyimpan plaintext credential.
- API dipisahkan menjadi `preview` dan `execute`. Execute membawa opaque preview token,
  idempotency key, CSRF, serta expected version dan selalu mengulang authorization,
  tenant scope, eligibility, dan concurrency check.
- Semua command memakai bounded transaction sesuai matrix. Response membedakan
  `eligible`, `blocked`, `created`, `unchanged/idempotent`, dan `failed` tanpa fake
  success atau hidden partial mutation.
- Audit mencatat actor, tenant, batch, Employee/User ID, action, before/after state,
  reason, result, dan credential expiry; password/selfie bytes tidak masuk audit.
- Rollback/recovery, migration rehearsal, dan target backup proof wajib selesai pada
  disposable database sebelum external deployment.

### Phased execution checklist

#### Phase G — Contract freeze and security decision

- [x] **COMPLETE — 2026-08-25.** Runtime audit, security/account decision, legacy
      convergence, dan frozen contract tercatat pada
      [evidence Phase G](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_G.md).
- [x] Rekam runtime audit, proposed selection UX, action owner, dan first-login gap.
- [x] Unique temporary credential dan larangan shared `test1234` disetujui. Admin dapat
      selalu memperoleh kode usable melalui audited reissue yang merevoke kode lama;
      plaintext password existing tidak dapat dibaca kembali.
- [x] Bekukan batch limits, all-or-none semantics, state labels, permissions, modal,
      dan first-login gate sebagai technical contract. External Product/HR/Security
      rollout sign-off tetap gate Phase M.
- [x] Inventarisasi legacy auto-provisioning consumer dan tentukan convergence path;
      jangan membuat provisioning owner paralel.

#### Phase H — Selection UI and read-only preview foundation

- [x] **COMPLETE — 2026-08-25.** Runtime, security, no-mutation, dan Chromium evidence
      tercatat pada
      [evidence Phase H](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_H.md).
- [x] Implement `Pilih`/`Batal pilih`, row/header checkbox, selected count, collective
      menu, keyboard/focus behavior, mobile sticky bar, dan selection reset warning.
- [x] Implement tenant-safe preview contracts tanpa mutation untuk empat action.
- [x] Tambahkan RBAC/tenant/eligibility tests dan Chromium desktop/mobile coverage.

#### Phase I — Batch coordinator and Movement

- [x] **COMPLETE — 2026-08-25.** Runtime, migration, atomicity, security, reload,
      history, dan Chromium evidence tercatat pada
      [evidence Phase I](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_I.md).
- [x] Tambahkan additive batch/idempotency/audit persistence dan migration rehearsal.
- [x] Buat Movement preview dan atomic individual Draft creation melalui canonical
      Movement service; approval/apply existing tidak dibypass.
- [x] Buktikan conflict, stale preview, duplicate request, rollback, reload, dan history.

#### Phase J — Resign and archive safety

- [x] **COMPLETE — 2026-08-25.** Canonical owner, migration, atomicity, security,
      privacy, reload, dan Chromium evidence tercatat pada
      [evidence Phase J](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_J.md).
- [x] Refactor resignation owner agar single dan batch memakai shared transaction dan
      contract yang sama.
- [x] Implement financial grid, impact preview, typed confirmation, account disable,
      lifecycle/history/audit, dan atomic rollback.
- [x] Ganti ambiguous Delete bulk label dengan `Nonaktifkan / Arsipkan`; blokir active
      dependencies dan jangan expose hard delete.

#### Phase K — Assisted account provisioning

- [x] **COMPLETE — 2026-08-25.** Platform/Auth owner, additive persistence,
      one-time credential UX, fail-closed pre-Phase-L login lock, dan verification
      tercatat pada
      [evidence Phase K](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_K.md).
- [x] Implement platform-owned provisioning service, exact tenant/role/email guards,
      random expiring credential, one-time result, reset/reissue, dan status projection.
- [x] Pastikan provisioning tidak mengaktifkan Employee atau membuat Assignment/PKWT,
      Attendance, maupun Payroll data.
- [x] Implement account modal, blocker preview, acknowledgement, result summary, dan
      private one-by-one copy UX.

#### Phase L — First-login onboarding gate

- [x] **COMPLETE — 2026-08-25.** Onboarding allowlist, reference-photo/password
      completion, session rotation, fail-closed security cases, dan Chromium evidence
      tercatat pada
      [evidence Phase L](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_L.md).
- [x] Implement onboarding-only server gate, selfie/camera-or-upload first landing,
      forced password change, completion state, session regeneration, dan logout.
- [x] Pastikan direct URL/API bypass, expired credential, missing/invalid photo,
      cross-tenant access, concurrent login, reset, dan disabled User fail closed.
- [x] Bedakan uploaded profile reference dari biometric verification/attendance proof.

#### Phase M — Regression, UAT, rollout, and documentation

- [x] **TECHNICAL CLOSEOUT COMPLETE LOCAL — 2026-08-26.** Full regression,
      recovery rehearsal, secret-retention scan, dan documentation evidence tercatat
      pada [evidence Phase M](../../08-REFERENCE/employee/EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_M.md).
- [x] Jalankan unit/service/API/database/integration/security/downstream regression,
      Chromium desktop/mobile, migration/backup/restore rehearsal, dan password-log scan.
- [x] Buktikan reload, idempotency, race, rollback, Assignment/PKWT independence,
      Attendance/Payroll non-side-effect, serta no plaintext secret retention.
- [x] Update canonical Employee/SaaS Platform docs dan evidence technical closeout.
- [ ] Jalankan controlled UAT pada target yang disetujui, lalu deploy hanya dengan
      explicit approval dan target-native recovery evidence. Tidak termasuk dalam
      local technical closeout ini.

## Remaining work

- [x] Rehearse dan jalankan cutover migration pada target non-disposable hanya setelah
      backup terverifikasi, preview inventory bersih, change window, recovery owner,
      dan persetujuan eksplisit tersedia. Selesai 2026-08-29 dengan exact FK-baseline
      preservation dan evidence target.
- [x] Code deployment dan HTTP/database smoke pada target online selesai untuk commit
      `04f2401`; operator sign-off tetap terpisah.
- [ ] Tutup dead-end remediation aktivasi Employee Draft yang dikonfirmasi pada target
      online: Employment Detail harus menyediakan pilihan Organization Unit/Department
      dan Position tenant-scoped, memvalidasi relasi/status referensi di backend, serta
      memberi tautan tindakan ke Organization Structure ketika master belum tersedia.
- [ ] Setelah master Organization dibuat oleh owner tenant, petakan Department dan
      Position ke Draft secara terukur; jangan menganggap registrasi User sebagai
      pengganti Employee activation readiness.

## Dependencies

Employee identity dan lifecycle, canonical completeness/readiness, Organization
structure, client/site scope, PKWT, Shift & Work Mode consumer contract, permission
governance, serta [Employee Import Phase 18](import_data_emplyee.md#phase-18--tenant-uat-and-controlled-release-resumption).

## Acceptance and exit criteria

- One dated assignment authority with no overlapping active assignment unless explicitly allowed.
- Draft dan ineligible Employee tidak muncul; eligible Employee tidak bergantung pada
  keberadaan User untuk ditemukan.
- Employee activation mempunyai satu atomic, auditable state transition tanpa
  provisioning side effect.
- `employee_id` menjadi identity canonical dan seluruh compatibility mapping terukur.
- Tenant/resource scope proven on reads and writes.
- Pending compatibility has a measured convergence path.
- UI → route → service → database → reload is automated for the critical flow.
- Downstream consumers use the canonical contract.
- Remaining deployment/manual evidence is explicitly separated.

## Blockers

- Target online tenant terkait belum mempunyai master Department maupun Position.
  Seluruh 28 Employee Draft tidak memiliki `department_id` dan `position_id`; 24 Draft
  hanya terhalang dua referensi tersebut, sedangkan 4 juga masih di bawah completeness
  40%. Satu Draft sudah mempunyai User account aktif tetapi tetap benar diblokir karena
  account bersifat informasional dan bukan activation gate. UI Employment saat ini
  meminta raw numeric ID tanpa master selector/link remediation, sehingga workflow
  operator menjadi dead-end walaupun backend readiness bekerja sesuai policy.
- Employee activation, Employee-first service/schema, selector/create/list/reload,
  dan production Phase C cutover sudah satu contract; permission-aware operator UAT
  Employee tanpa User tetap perlu dicatat.
- Legacy Admin Create meneruskan Employee ID canonical, tetapi behavior auto-provision
  existing belum dihapus karena itu merupakan lifecycle/product change terpisah.
- Historical 878 Employee-child foreign-key violations tetap menjadi data-quality debt
  terpisah. Phase C hanya membuktikan zero Assignment FK violation dan mempertahankan
  exact baseline fingerprint; tidak memperbaiki atau menyembunyikan debt tersebut.
  Follow-up read-only audit pada 2026-08-29 mengonfirmasi 811 orphan rows dari dua
  tenant-wipe cycle atas 32 logical Employees dan menemukan producer defect masih aktif.
  P0 containment serta conflict-aware recovery kini dimiliki sebagai concern Employee /
  SaaS Platform terpisah; lihat
  [audit evidence](../../07-EVIDENCE/migration-verification/20260829-employee-child-fk-data-integrity-audit.md).
  Fail-closed containment is deployed at `df4637a8616f` with 14 targeted PASS, 3
  deployment-contract PASS, no destructive form, and unchanged target FK fingerprint.
  Conflict-aware backup-copy recovery rehearsal completed on 2026-08-30: exact cleanup,
  deduplicated 62-group orphan restore, and 67-history rewrite are technically proven
  with rollback; 212 modified-key decisions and 3 ambiguous cases remain data-owner
  gates. P1-A now supplies a private digest-bound workbook for those 212 modified
  groups, 62 orphan-only groups, 3 manual cases, and one policy over 67 history rows;
  its blank template correctly remains `IN_REVIEW` with 278 pending inputs and no
  production-mutation authority. See the
  [P1 recovery evidence](../../07-EVIDENCE/migration-verification/20260830-employee-child-fk-recovery-rehearsal.md)
  and [P1-A decision-pack evidence](../../07-EVIDENCE/migration-verification/20260830-employee-child-data-owner-decision-pack.md).
- Roster read consumer sudah Employee-first, tetapi persistence schema existing masih
  mempunyai account compatibility constraint. Rebuild constraint tidak dilakukan
  pada Phase E dan memerlukan keputusan product serta migration rehearsal terpisah
  bila Roster harus dapat dibuat sebelum User tersedia.
- Business-policy changes di luar kontrak di atas, termasuk approval, transfer, dan
  overlap exception, tetap memerlukan persetujuan owner.

## Decision log

| Date | Status | Decision/evidence | Runtime impact |
| --- | --- | --- | --- |
| 2026-08-24 | PLAN_RECORDED | User mengonfirmasi Draft tidak eligible, pre-operational completeness di bawah 40% tetap/auto Draft, dan meminta remediation plan dimatangkan sebelum coding. Audit menunjukkan activation status, root active flag, User identity, dan Assignment selector belum mempunyai satu contract. | Documentation only; no code, schema, migration, or data mutation. |
| 2026-08-24 | PHASE_A_COMPLETE | Completeness v1 enam section, threshold 40% dengan first passing discrete score 50%, critical-field hard gate, lifecycle/status eligibility, Employee-owned Assignment identity, explicit overlap transition, dan no-provisioning boundary dibekukan. Read-only development audit menemukan satu Draft/root-active/assigned drift tanpa duplicate identity, orphan, tenant mismatch, atau overlap. Synthetic characterization dan dependency regression 23 passed; 326 Markdown dan documentation test lulus. | Fixture/test/reference documentation only; production runtime, schema, migration, permission, and tenant data unchanged. |
| 2026-08-24 | PHASE_B_COMPLETE | Shared readiness dipakai Employee Summary dan Employment activation; Draft activation dipisahkan dari Save Employment, root edit bypass ditolak, readiness-version conflict menghasilkan 409, serta Employment/root/history berada dalam satu transaction. Targeted/dependency/lifecycle regression final 79 passed, 0 failed, 0 skipped; 327 Markdown dan documentation test lulus. | Local runtime, UI/API, service, and test implementation; no schema/migration, production mutation, User/credential/Assignment/Attendance/Payroll side effect, or deployment. |
| 2026-08-24 | PHASE_C_COMPLETE | Assignment service/repository menjadi Employee-first; legacy User input menjadi compatibility adapter, Admin Create meneruskan exact canonical Employee ID, dan migration runner memblokir mapping ambigu. Rehearsal disposable membuktikan Employee ID mandatory, User optional, history preservation, atomic rollback, FK/tenant/overlap guards, serta measured pending convergence. Final dependency gate 39 passed; 328 Markdown dan documentation test lulus. | Local service, migration runner, tests, and documentation only; no development/production database migration, external mutation, or deployment. |
| 2026-08-24 | PHASE_D_COMPLETE | Assignment workspace mengambil Employee readiness tenant-safe, Create/Edit mengirim Employee ID, backend menolak tampered ineligible identity, list memakai Employee dengan optional User relation, dan exclusion/account state ditampilkan tanpa raw critical PII. Final Phase A–D/downstream regression 61 passed; 329 Markdown dan documentation test lulus. | Local UI, route/API, query, test, and documentation implementation; no non-disposable migration, external mutation, or deployment. |
| 2026-08-24 | PHASE_E_COMPLETE | PKWT memakai exact Employee ID dan period containment; Organization/Approval/Attendance/Work Plan consumer Employee-first; Timesheet/Overtime/Payroll authority chain tetap canonical tanpa email identity fallback. Combined Phase A–E/domain/downstream gate 112 passed, 0 failed, 0 skipped; 330 Markdown dan documentation test lulus. | Local service/runtime/test/documentation changes on disposable data only; no non-disposable migration, external mutation, or deployment. |
| 2026-08-24 | PHASE_F_COMPLETE | Chromium membuktikan Draft 100% tetap hidden, explicit activation muncul setelah hard reload, serta Assignment Employee dengan/tanpa User tidak duplicate. Concurrent activation menghasilkan tepat satu transition; Import Review -> Draft -> activation -> candidate -> Assignment terbukti end-to-end. Combined Phase A–F/dependency/downstream gate 122 passed, 0 failed, 0 skipped. | Local test/documentation completion on disposable SQLite only; no non-disposable migration, commit, push, external mutation, or deployment. |
| 2026-08-24 | CODE_DEPLOYED_MIGRATION_HOLD | Commit `04f2401` dideploy ke target online setelah backup SQLite konsisten, image rehearsal pada salinan database, dan health smoke. Local/public HTTP 200, runtime error marker 0, integrity `ok`, count Employee 32/Assignment 0/pending 0/User 3 tidak berubah, serta Import Phase 15/16 additive schema tersedia. Production memiliki 430 FK violation existing pada child Employee; rehearsal tidak menambah violation. | Code online pada `main@04f2401`. Assignment identity migration tidak diterapkan karena global FK validation akan gagal; `employee_user_id` production masih mandatory sehingga Employee tanpa User belum boleh dianggap Assignment-ready pada target. |
| 2026-08-24 | DEPLOY_SCRIPT_HARDENED | `deploy.sh` dipastikan versioned executable (`100755`) sehingga tidak memerlukan `chmod` berulang. Deploy guardrail memakai checkout bersih/lock, immutable image tag, SQLite native backup plus integrity/FK-delta gate, bounded health retry, dan automatic application-image rollback. | Deployment script only; tidak menjalankan Assignment migration, restore database, atau mutation Employee/Assignment. |
| 2026-08-24 | DEPLOY_DATA_BOUNDARY_HARDENED | `.gitignore` kini mengecualikan seluruh backup/runtime data, backup SQLite lama yang terlacak dilepas dari index tanpa menghapus file lokal, dan `.dockerignore` mencegah `.env`, database, upload, backup, test, serta docs masuk build context/image. | Deployment/data-boundary only; data produksi tetap di `/opt/hris-saas-data` dan tidak disentuh `git pull` atau `docker build`. |
| 2026-08-24 | PRODUCTION_DRAFT_ACTIVATION_DEAD_END_CONFIRMED | Read-only target audit menemukan 28 Draft seluruhnya kehilangan `department_id` dan `position_id`, sementara master Department/Position berjumlah nol. Sebanyak 24 Draft hanya terhalang dua referensi itu, 4 juga di bawah completeness 40%, dan satu Draft dengan User aktif tetap diblokir sesuai contract. Root cause operasional adalah prerequisite Organization belum tersedia ditambah Employment UI memakai raw ID tanpa tenant-scoped selector/remediation link; bukan kegagalan activation transaction atau kebutuhan registrasi User. | Evidence/documentation only; tidak ada mutation Employee/User/Organization, migration, activation, Assignment, atau deploy. |
| 2026-08-25 | ACCOUNT_REGISTRATION_FILTER_COMPLETE_LOCAL | List Employee memperoleh filter `Status Akun` (`Registered`/`Unregistered`) untuk remediation sebelum Assignment/Roster. Registrasi dibuktikan melalui exact canonical work email, role `employee`, dan tenant yang sama; status aktif akun tetap concern terpisah. Filter bertahan pada search, pagination, serta export CSV/XLSX. | Local repository/query, route, UI, test, dan canonical documentation only; tidak membuat User/credential/Assignment dan belum dideploy. Sebanyak 15 non-browser dan 1 Chromium scenario passed pada resource disposable. |
| 2026-08-25 | ACCOUNT_REGISTRATION_FILTER_DEPLOYED_ONLINE | Commit aplikasi `f108dd4aa79e` dipromosikan `dev` -> `main` dan dideploy sebagai immutable image `hris-saas-app:f108dd4aa79e`. Source runtime memuat filter `account_registration` dan UI `Status Akun`; HTTP container/lokal/publik masing-masing merespons 200 serta log 10 menit terakhir tidak mempunyai marker traceback/exception/critical/fatal. | Deployment code-only selesai tanpa migration/cutover atau mutation data. Count sesudah deploy tetap Employee 32, User 8, Assignment 4, dan Roster 0; SQLite integrity `ok`, sedangkan 878 foreign-key violation existing tidak bertambah dari baseline deploy. Siap untuk UAT browser pada List Employee. |
| 2026-08-25 | EMPLOYEE_ROW_ACTION_MENU_ICON_COMPLETE_LOCAL | Tombol teks `Actions` pada setiap baris List Employee diganti menjadi simbol tiga titik vertikal `⋮`, dengan target klik 34x34 px, `aria-haspopup=menu`, relasi `aria-controls`, dan accessible name tenant-safe yang menyebut Employee terkait. Isi menu dan seluruh action endpoint tetap tidak berubah. | Local template/test/documentation only; belum dipromosikan ke `main` atau dideploy. Regression Employee dan Chromium menu interaction 12 passed, 0 failed, 0 skipped. |
| 2026-08-25 | EMPLOYEE_ROW_ACTION_MENU_ICON_DEPLOYED_ONLINE | Commit `4f50c9a00636` dipromosikan `dev` -> `main` dan dideploy sebagai immutable image `hris-saas-app:4f50c9a00636`. Runtime template memuat ikon `⋮`, accessible name `Buka opsi untuk ...`, serta `aria-haspopup=menu`; HTTP lokal dan publik merespons 200 dengan nol marker traceback/exception/critical/fatal pada log pascadeploy. | Deployment code-only selesai tanpa migration/cutover atau mutation data. Count sebelum/sesudah tetap Employee 48, User 8, Assignment 4, dan Roster 0; SQLite integrity `ok` serta 878 foreign-key violation existing tidak bertambah. Siap untuk UAT browser online. |
| 2026-08-25 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PLAN_RECORDED | Rancangan `Pilih` mode, checkbox pengganti row menu, collective `⋮`, bounded preview/execute untuk Movement/Resign/archive/account provisioning, serta first-login photo/password gate direkam sebagai Phase G–M. Audit membuktikan endpoint lama tidak aman untuk di-loop: Movement adalah request workflow, Resign langsung mutasi lifecycle/User, Delete hanya root deactivation, dan `must_change_password` belum menjadi access gate. | Documentation/design only; tidak ada runtime/schema/User/credential/Employee mutation atau deployment. Implementation HOLD sampai unique temporary credential disetujui; shared `test1234` ditolak dari production design. |
| 2026-08-25 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_G_COMPLETE | Product owner menyetujui unique temporary credential. Kebutuhan admin untuk memperoleh kode setelah tampilan awal dibekukan sebagai repeatable audited reissue: setiap reissue menghasilkan kode baru, merevoke kode/session lama, dan tidak pernah membaca plaintext password existing. Batch limits, atomic semantics, permissions, account states, first-login photo/password gate, serta convergence dua legacy auto-provisioning path dibekukan pada evidence Phase G. | Documentation/audit only; tidak ada runtime/schema/permission/User/credential/Employee/Assignment mutation atau deployment. Phase H selection UI dan read-only preview siap menjadi langkah berikutnya; mutation tetap HOLD. |
| 2026-08-25 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_H_COMPLETE | List Employee memperoleh mode `Pilih` current-page, checkbox pengganti row menu, collective `⋮`, selected count, mobile fixed action bar, reset warning, serta preview tenant-safe untuk Movement/Resign/archive/account provisioning. Endpoint mengembalikan `read_only=true` dan `execute_available=false`; permission sensitif default-off dan Resign memerlukan dual authority. Service/API/Chromium serta dependency regression final 49 passed. | Local UI/route/service/permission/test/documentation only pada resource disposable. Tidak ada schema/migration, execute endpoint, User/credential/Employee/Assignment/PKWT/Attendance/Payroll mutation, push `main`, atau deployment. Phase I batch coordinator + Movement Draft menjadi rekomendasi berikutnya. |
| 2026-08-25 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_I_COMPLETE | Additive batch/item/event persistence, hashed preview token, digest/version/expiry, actor-bound idempotent execute, reload history, dan common Movement form terhubung ke canonical `MovementService`. Dua Employee menghasilkan dua individual `DRAFT` secara atomic; stale/conflict/tamper/duplicate/second-row failure ditolak tanpa partial Draft. Final service/API/dependency/Chromium gate 96 passed. | Local runtime/schema migration file/test/documentation pada SQLite disposable saja. Submit/Approve/Apply, Employee/Assignment/PKWT/User/credential/Attendance/Payroll tidak dimutasi; tidak ada migration non-disposable, push `main`, atau deployment. Phase J Resign/archive owner refactor menjadi rekomendasi berikutnya. |
| 2026-08-25 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_J_COMPLETE | Single dan bulk Resign memakai shared canonical transaction owner; grid finansial per Employee, server total, Assignment/account/lifecycle impact, typed confirmation, idempotency, reload history, dan all-or-none rollback tersedia. Archive hanya soft-delete Employee Draft/inactive yang bebas dependency, menyimpan lifecycle event, mempertahankan child/history, dan tidak mengekspos hard delete. Final Phase J/dependency/Chromium gate 100 passed. | Local runtime/additive migration file/test/documentation pada SQLite disposable saja. Tidak ada non-disposable migration, assisted-account/User credential creation, first-login gate, push `main`, atau deployment. Legacy Client Dashboard removal dicatat sebagai convergence concern terpisah; Phase K provisioning menjadi rekomendasi berikutnya. |
| 2026-08-25 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_K_COMPLETE | Platform/Auth assisted provisioning membuat exact-tenant User Employee secara atomic dengan random password unik 16 karakter/72 jam, hashed one-time result, actor-bound preview/idempotency, audited reissue, session revocation, empat status Directory, serta private reveal/copy UX. Login assisted account tetap fail-closed sampai Phase L. Final Phase H–K dan downstream gate 49 passed, 0 failed, 0 skipped. | Local runtime/additive migration/test/documentation pada SQLite disposable saja. Tidak ada Employee lifecycle, Assignment/PKWT, Attendance/Payroll mutation, non-disposable migration, push, deployment, atau external account mutation. Phase L onboarding-only photo/password gate menjadi blocker berikutnya sebelum rollout. |
| 2026-08-25 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_L_COMPLETE | Assisted `SETUP_PENDING` login diarahkan ke onboarding-only server allowlist. Camera/upload reference photo wajib sebelum forced password change; completion mengonsumsi credential, menandai `READY`, mencabut sesi aktif, meregenerasi session record/CSRF, lalu membuka dashboard. Direct URL/API, invalid photo/source, expiry, tenant/identity mismatch, disabled User, concurrent stale session, reset tanpa completion, dan reissue terbukti fail closed. Foto tidak diklaim sebagai biometric verification atau Attendance proof. Targeted Phase K–L/auth/downstream gate 20 passed, 0 failed, 0 skipped. | Local runtime/additive migration/test/documentation pada SQLite dan upload root disposable saja. Tidak ada Employee lifecycle, Assignment/PKWT/Attendance/Payroll side effect, non-disposable migration, external account mutation, push `main`, atau deployment. Phase M full regression/recovery/UAT menjadi gate berikutnya. |
| 2026-08-26 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_PHASE_M_TECHNICAL_CLOSEOUT_LOCAL | Satu run unik Phase H–M + Assignment Phase F + PKWT + Attendance downstream + Attendance/Payroll integration + Payroll source menghasilkan 83 PASS, 0 FAIL, 0 SKIP. Chromium desktop/mobile membuktikan upload, hard reload, forced password, session rotation, dan dashboard handoff. Disposable rehearsal membuktikan pre-migration backup, migration K/L repeatable, unchanged operational snapshot, integrity/FK bersih, dan restore. Dynamic scan membuktikan temporary/final password tidak masuk dump, audit/event, atau log. | Technical local closeout only. Tidak ada non-disposable migration, external User/account mutation, controlled target UAT, push `main`, deployment, atau infrastructure change. UAT/rollout tetap HOLD sampai target, recovery owner, Product/HR/Security/Operations sign-off, dan explicit approval tersedia. |
| 2026-08-26 | EMPLOYEE_BULK_ASSISTED_ACCOUNT_DEPLOYED_ONLINE | Commit `c03bfe0` dipromosikan fast-forward `dev -> main` lalu dideploy sebagai immutable image `hris-saas-app:c03bfe073df8`. `deploy.sh` membuat backup SQLite konsisten `presensi-c03bfe073df8-20260826-051738.db`, health lokal/publik 200, source server/origin main sama, integrity `ok`, dan FK violation tetap baseline 878. Log pascadeploy tidak mempunyai marker traceback/exception/critical/fatal. | Code deployment only; script tidak menjalankan migration/cutover atau restore database. Tabel Phase K/L belum dibuat sebelum first use sesuai additive/lazy design. Tidak ada User/Employee/Assignment/PKWT/Attendance/Payroll mutation. Controlled operator UAT onboarding menjadi langkah berikutnya. |
| 2026-08-26 | EMPLOYEE_BULK_UI_LABELS_DEPLOYED_ONLINE | Follow-up commit `e521c4d` dipromosikan fast-forward `dev -> main` dan dideploy sebagai immutable image `hris-saas-app:e521c4d477ef`. `deploy.sh` membuat backup SQLite konsisten `presensi-e521c4d477ef-20260826-054119.db`; health lokal/publik 200, integrity `ok`, FK violation tetap baseline 878, dan log pascadeploy tidak mempunyai marker traceback/exception/critical/fatal. | UI copy-only deployment: `Tanggal Bergabung` → `Tgl gabung`, `Pilih semua` → `Semua`, serta penghilangan kata `Preview` dari item menu bulk. Tidak ada mutation data bisnis. |
| 2026-08-29 | ASSIGNMENT_PHASE_C_PRODUCTION_CUTOVER | Release `e66809e0f49e` membawa Admin–Employee V2 connectivity dan guarded Phase C utility. Read-only preview menemukan 35 canonical Assignment, zero blocker/pending/Assignment FK violation, serta 878 violation historis pada 12 Employee-child groups. Rehearsal backup-copy, dedicated `0600` backup, checksum-bound application-stop apply, and postflight all passed. Final runtime/hotfix image is `820a6ae0d8c6`. | Production schema now requires `assignments.employee_id` and `tenant_id`, allows null `employee_user_id`, and has Phase C tenant/overlap triggers. Assignment/operational row counts and exact historical FK fingerprint stayed unchanged; local/public HTTP 200, unauth boundaries 302/403, and recent error markers zero. |
| 2026-08-30 | EMPLOYEE_CHILD_P1A_DECISION_PACK_COMPLETE_LOCAL | Fresh repository mirror preview reproduced the exact 878-FK fingerprint and 359/212 modified, 74/62 orphan-only, 3 ambiguous, and 67-history baseline. A private `0600` workbook, PII-safe digest manifest, row-evidence tamper checks, bounded candidate validation, reviewer/rationale/date gates, and strict completeness mode are implemented. The untouched pack validates as `IN_REVIEW` with 278 pending decisions. | Local read-only generation and private ignored artifacts only. No Employee/child/history/database mutation, owner decision, production authorization, deployment, or VPS access occurred. |
| 2026-08-30 | ADMIN_EMPLOYEE_V2_CROSS_DASHBOARD_DEPLOYED_ONLINE | Commit `792bdbf` was promoted fast-forward from `dev` to `main` and deployed via guarded `deploy.sh` as immutable image `hris-saas-app:792bdbf081d7`. The release included canonical Employee identity resolution, dated Assignment active-row enforcement, two-session Admin Assignment -> Employee hard-reload proof, and Employee Attendance -> Admin refresh proof. | Target `/opt/hris-saas` clean at `main@792bdbf`; backup `/opt/hris-saas-data/backups/presensi-792bdbf081d7-20260830-091954.db` mode `0600`; local/public HTTP 200; SQLite integrity `ok`; FK baseline 878 unchanged; recent fatal/exception markers 0. No migration/cutover or business-data mutation. Operator two-session UAT remains pending. |
