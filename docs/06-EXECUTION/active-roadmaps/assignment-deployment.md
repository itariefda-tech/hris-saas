---
title: Assignment and Deployment Active Roadmap
document_type: execution
status: ACTIVE
module: assignment
concern: assignment-deployment-canonical-convergence
owner: assignment
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/assignment/ASSIGNMENT_DEPLOYMENT_ROADMAP.md
  - docs/90-ARCHIVE/completed-roadmaps/assignment/TODO-assignment-deployment-live.md
code_references:
  - services/assignment.py
  - services/assignment_identity_migration.py
  - services/employee/readiness.py
  - app.py
  - tests/test_assignment_employee_readiness_phase_a.py
  - tests/test_employee_readiness_phase_b.py
  - tests/test_assignment_identity_phase_c.py
  - tests/test_assignment_ui_phase_d.py
  - tests/test_assignment_phase_f_regression.py
  - tests/test_assignment_phase_f_browser_e2e.py
  - tests/test_assignment_data_quality_report.py
---

# Assignment and Deployment Active Roadmap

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

## Remaining work

- [ ] Rehearse dan jalankan cutover migration pada target non-disposable hanya setelah
      backup terverifikasi, preview inventory bersih, change window, recovery owner,
      dan persetujuan eksplisit tersedia.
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
- Employee activation, Employee-first service/schema, dan selector/create/list/reload
  sudah satu contract lokal; cutover database non-disposable belum dilakukan.
- Legacy Admin Create meneruskan Employee ID canonical, tetapi behavior auto-provision
  existing belum dihapus karena itu merupakan lifecycle/product change terpisah.
- Migration `employee_user_id` mandatory -> optional sudah lulus rehearsal disposable,
  tetapi belum diterapkan ke database non-disposable dan tetap memerlukan backup,
  preview, change window, serta persetujuan.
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
