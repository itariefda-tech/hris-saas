---
title: Employee Bulk Actions and Assisted Account Phase G Contract
document_type: reference
status: ACTIVE
module: employee
concern: employee-bulk-assisted-account
owner: employee-platform
last_verified: 2026-08-25
verified_against_commit: worktree
supersedes: []
code_references:
  - templates/dashboard/admin_employees.html
  - repositories/employee/core_repository.py
  - services/employee/core_service.py
  - services/employee/readiness.py
  - app.py
  - static/js/change_password.js
  - static/js/profile_photo.js
---

# Employee Bulk Actions and Assisted Account — Phase G

Status: **COMPLETE — contract frozen, runtime audit only**

Phase G tidak mengubah template/runtime, route, service, schema, migration, permission,
User, password, selfie, Employee, Assignment, PKWT, Attendance, atau Payroll. Evidence
ini membekukan contract sebelum Phase H membuat selection UI dan read-only preview.

## 1. Outcome

Product owner menyetujui unique temporary credential dan menolak shared credential
untuk assisted Employee account. Kebutuhan agar admin dapat memperoleh credential
setelah tampilan awal dipenuhi melalui **audited credential reissue**, bukan dengan
menyimpan atau membaca kembali plaintext password.

Kontrak UI dan domain yang dibekukan:

- tombol entry bernama `Pilih`;
- selection mengganti row `⋮` dengan checkbox pada kolom yang sama;
- collective `⋮` berada di toolbar bersama selected count;
- selection versi pertama hanya current page;
- Movement membuat individual Draft melalui owner canonical;
- Resign dan archive memakai preview, typed confirmation, dan atomic coordinator;
- assisted account tidak mengaktifkan Employee atau membuat Assignment/PKWT;
- Employee assisted account masuk `Registered - Setup pending` lalu mengikuti gated
  photo/password onboarding pada login pertama;
- bulk hard delete dan plaintext credential retrieval dilarang.

## 2. Runtime audit

| Runtime path | Current behavior | Phase G classification |
| --- | --- | --- |
| `POST /api/auth/signup` | Self-service Employee registration memvalidasi company/invite/Employee, meminta password dan selfie, lalu membuat/memperbarui User. | Tetap self-service owner. Dapat memakai shared account-state projection, tetapi bukan assisted admin command. |
| Admin Add Employee `_ensure_admin_employee_operational_ready` | Dapat membuat User Employee dan Assignment otomatis, mengaktifkan operational scope, memakai shared initial password, lalu menampilkan password pada flash. | Legacy convergence target. Jangan dipakai oleh bulk service dan jangan dipertahankan sebagai parallel owner. |
| Internal HO edit `_assign_employee_user_to_site_for_scope` | Dapat membuat/mengaktifkan User dan membuat Assignment sebagai side effect perubahan scope dengan shared initial password. | Legacy convergence target. Account dan Assignment harus menjadi explicit workflow terpisah. |
| `must_change_password` | Tersimpan pada User dan ditampilkan sebagai banner; change-password endpoint tersedia. | Belum merupakan security gate. Assisted provisioning tidak boleh aktif sebelum route/API onboarding gate selesai. |
| `selfie_path` / profile-photo endpoint | User dapat mengunggah profile/reference photo setelah login. | Reuse validation/storage owner, tetapi tambahkan onboarding state, capture-source audit, dan operational access gate. |
| Directory account filter | `Registered` berasal dari exact Employee work email, role Employee, dan tenant yang sama. | Pertahankan makna; tambahkan substate Setup pending/Ready/Disabled tanpa menjadikan email identity internal. |
| Movement service | Membuat request Draft dengan permission, semantic validation, field conflict, history, dan approval/apply stages. | Canonical owner bulk Movement; batch hanya mengoordinasikan individual Draft. |
| Resign route/helper | Langsung menulis resignation/employment lifecycle, root inactive, dan User inactive. | Refactor menjadi connection-owned service sebelum batch; browser loop dilarang. |
| Delete route/helper | Hanya mengubah root `employees.is_active=0`; hard-delete endpoint terpisah. | Tidak cukup sebagai bulk owner. Ganti product label menjadi archive/deactivate dan blokir dependency aktif. |

`users.email` mempunyai global unique constraint. Assisted provisioning wajib melakukan
tenant/role/Employee lookup sebelum insert dan tetap menangani database unique conflict
secara fail-closed pada execute.

## 3. Frozen selection contract

| Concern | Decision |
| --- | --- |
| Entry label | `Pilih`; `Bulk` tidak digunakan pada copy utama. |
| Row state | Normal menampilkan `⋮`; selection mode menyembunyikan menu dan menampilkan checkbox. |
| Header | Checkbox memilih seluruh Employee yang rendered pada current page. |
| Scope | Current page only; filter/search/pagination/reload menghapus selection dengan warning jika belum kosong. |
| Collective action | `⋮` toolbar disabled pada 0 pilihan, accessible name menyebut selected count. |
| Limits | Movement/account maksimal 50; Resign/archive maksimal 20. |
| Mobile | Sticky selected-count/action bar dan target klik minimal 44x44 px. |
| Authorization | Menu berdasarkan permission; backend selalu mengulang tenant, scope, permission, eligibility, dan version checks. |

Phase H hanya boleh membuat selection state dan read-only preview. Mutation tetap HOLD
sampai batch coordinator serta action owner terkait tersedia pada Phase I–L.

## 4. Frozen action semantics

### Movement

- common movement type, effective date, reason, target fields, dan optional notes;
- preview menampilkan before/after dan conflict per Employee;
- execute membuat seluruh individual request sebagai Draft dalam satu bounded
  transaction dan satu batch ID;
- satu blocker/race menggagalkan seluruh create cohort;
- submit/approve/apply tetap individual canonical workflow dan tidak dipercepat oleh
  bulk selection.

### Resign

- common resign date/reason dengan financial grid per Employee;
- preview menghitung lifecycle, User, Assignment, serta downstream impact;
- typed confirmation `RESIGN N EMPLOYEE`;
- maksimum 20 dan all-or-none;
- tidak ada silent zero/default reuse untuk nilai finansial yang wajib direview;
- service refactor harus menjaga single-row behavior tetap memakai owner yang sama.

### Nonaktifkan / Arsipkan

- nama menu `Delete` tidak digunakan karena runtime normal bukan hard delete;
- hanya Draft/inactive tanpa active operational dependency yang eligible;
- Active Assignment, Attendance/Payroll dependency, open Movement/Resign, serta
  employed lifecycle mengarahkan operator ke Movement atau Resign;
- typed confirmation `ARSIPKAN N EMPLOYEE`, maksimum 20, all-or-none;
- hard delete tidak pernah tersedia pada collective menu.

### Daftarkan akun oleh Admin

Eligibility wajib seluruhnya benar:

- Employee exact tenant, tidak deleted, dan mempunyai canonical ID;
- root/lifecycle login-eligible (`active`, `probation`, `contract`, atau `permanent`);
- canonical work email valid dan tidak ambigu;
- tidak ada User existing dengan email tersebut; same-tenant Employee User existing
  menghasilkan `unchanged/registered`, bukan password reset;
- User role lain, tenant lain, suspended/exit/Draft/inactive Employee, duplicate
  identity, atau subscription denial menjadi blocker;
- Assignment dan PKWT tidak menjadi prerequisite dan tidak dibuat sebagai side effect.

Execute membuat User role `employee`, tenant exact, `must_change_password=1`, tanpa
selfie, serta provisioning state `Registered - Setup pending`. Batch maksimal 50,
idempotent, dan all-or-none.

## 5. Credential retrieval and reissue contract

Sistem tidak menyediakan `Lihat password`. Admin memperoleh hasil operasional yang
setara melalui flow berikut:

1. Provision/reissue menghasilkan random temporary password minimal 12 karakter yang
   mudah diketik dan menghindari karakter ambigu.
2. Plaintext dikembalikan satu kali **per generation**. Database hanya menyimpan hash,
   expiry, revision, actor, dan audit metadata.
3. Bila admin lupa/kehilangan kode, action `Buat ulang kode sementara` selalu tersedia
   untuk account `Setup pending` dengan permission `employee_account.provision`.
4. Reissue membuat kode baru berlaku maksimum 72 jam, meningkatkan credential
   revision, merevoke kode dan session sebelumnya, serta tetap mempertahankan photo
   yang sudah valid bila ada.
5. Admin dapat mengulangi reissue secara auditable, tetapi tidak dapat memperoleh
   plaintext kode lama.
6. Account `Ready` tidak menawarkan reissue assisted credential; gunakan canonical
   forgot/reset-password flow. Admin tidak boleh mengetahui password Employee.

Shared `test1234`, tenant-wide password, encrypted-reversible password storage,
plaintext audit/log/export, dan API untuk membaca password existing dilarang.

## 6. Account state and first-login gate

| State | Entry condition | Access |
| --- | --- | --- |
| `Unregistered` | Tidak ada same-tenant User Employee. | Tidak dapat login. |
| `Registered - Setup pending` | User ada; provisioning belum menyelesaikan photo dan/atau password change. | Onboarding endpoints + logout only. |
| `Registered - Ready` | Reference photo tersedia, temporary password sudah diganti, onboarding completion tercatat. | Normal Employee access. |
| `Registered - Disabled` | User ada tetapi inactive. | Login ditolak. |

Landing pertama assisted account adalah photo step: mobile menawarkan live selfie;
desktop menawarkan camera bila tersedia dan upload file. Sesudah photo valid, Employee
wajib mengganti temporary password. Direct dashboard/API access ditolak server-side
sampai keduanya complete; menu/redirect saja tidak cukup. Completion meregenerasi
session sebelum redirect ke dashboard.

Uploaded profile/reference photo belum otomatis menjadi biometric verification atau
Attendance proof. Capture mode/source dan timestamp harus tersimpan terpisah.

## 7. Permission, transaction, and audit freeze

| Action | Permission | Transaction |
| --- | --- | --- |
| Movement | `employee_movement.create` | Atomic create of individual Draft requests. |
| Resign | `employee.resign.bulk` plus existing Employee action authority | Atomic lifecycle/User cohort. |
| Archive | `employee.archive.bulk` | Atomic eligible archive cohort. |
| Assisted provision/reissue | `employee_account.provision` | Atomic account batch; each reissue is a separate audited command. |

Preview dan execute wajib membawa CSRF, tenant derived from actor, selected canonical
Employee IDs, expected versions, opaque preview digest, dan idempotency key. Execute
selalu menghitung ulang authorization/eligibility; client preview bukan authority.

Audit menyimpan actor, tenant, batch, action, Employee/User ID, before/after state,
reason, expiry, credential revision, result, serta timestamp. Password, selfie bytes,
dan raw secret tidak pernah masuk audit.

## 8. Legacy convergence path

1. Phase K memperkenalkan satu Platform/Auth assisted provisioning service.
2. Admin Add Employee berhenti membuat User/Assignment otomatis; hasil Create memberi
   explicit next action menuju account provisioning dan Assignment.
3. Internal HO Employee edit berhenti membuat/mengaktifkan User atau Assignment sebagai
   side effect; scope, account, dan Assignment memakai owner masing-masing.
4. Shared `EMPLOYEE_INITIAL_PASSWORD` compatibility dibuktikan zero-consumer lalu
   diretire secara terpisah; tidak dihapus sebelum audit/tests selesai.
5. Self-service signup tetap tersedia dan berbagi tenant/account-state validation,
   bukan admin credential command.
6. Existing User tidak direparent, di-reset, atau diambil alih oleh bulk provisioning.

## 9. Phase G exit evidence

- Product decision unique temporary credential: approved 2026-08-25.
- Admin later-access requirement: frozen as repeatable audited reissue, not plaintext
  password retrieval.
- Selection limits, atomicity, state labels, permissions, modal meaning, first-login
  sequence, and forbidden paths: frozen.
- Legacy employee auto-provisioning consumers: inventoried with convergence path.
- Runtime/schema/data mutation: none.
- External Product/HR/Security rollout sign-off remains Phase M; Phase G technical
  contract completion does not authorize deployment.

Next phase: **Phase H — selection UI and read-only preview foundation**.
