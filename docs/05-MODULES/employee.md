---
title: Employee
document_type: canonical
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-10-02
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md
  - docs/90-ARCHIVE/completed-roadmaps/employee/TODO-employee-data-tab6-live.md
  - docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md
code_references:
  - templates/dashboard/base.html
  - templates/dashboard/admin_bulk_operations.html
  - services/employee/core_service.py
  - services/employee/readiness.py
  - services/employee/create_service.py
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - services/employee/import_commit.py
  - services/employee/import_buffer.py
  - services/employee/import_approval.py
  - services/employee/import_operations.py
  - services/employee/bulk_preview.py
  - services/employee/bulk_movement.py
  - services/employee/lifecycle_service.py
  - services/employee/bulk_lifecycle.py
  - services/employee/bulk_operations_workspace.py
  - services/assignment_bulk.py
  - services/account_provisioning.py
  - services/employee/validation.py
  - services/employee/permissions.py
  - templates/dashboard/admin_employee_create.html
  - static/js/employee_create_wizard.js
  - static/css/employee_create_wizard.css
  - tests/test_employee_create_wizard.py
  - templates/dashboard/partials/employee_import_workspace.html
  - static/js/employee_import_modal.js
  - static/js/bulk_operations_workspace.js
  - static/js/bulk_operations_workspace_batch2.js
  - migrations/20260710_employee_core7_phase2.sql
  - migrations/20260822_employee_import_review_buffer.sql
  - migrations/20260824_employee_import_phase15.sql
  - migrations/20260824_employee_import_phase16.sql
  - migrations/20260825_employee_bulk_phase_i.sql
  - migrations/20260825_employee_bulk_phase_j.sql
  - migrations/20260909_certificate_master.sql
  - migrations/20260925_bulk_operations_workspace.sql
  - migrations/20260926_assignment_bulk_workspace.sql
  - tests/test_employee_core7_phase13.py
  - tests/test_employee_import_phase2_secure_parser.py
  - tests/test_employee_import_phase3_template_generator.py
  - tests/test_employee_import_phase10_ui_operations.py
  - tests/test_employee_import_phase10_playwright_e2e.py
  - tests/test_employee_import_review_buffer_phase1.py
  - tests/test_employee_import_phase11_controlled_rollout.py
  - tests/test_employee_import_phase12_forensic_audit.py
  - tests/test_employee_import_phase13_contract.py
  - tests/test_employee_import_phase14_generator_ux.py
  - tests/test_employee_import_phase15_parser_resilience.py
  - tests/test_employee_import_phase16_actionable_error_ux.py
  - tests/test_employee_import_phase17_compatibility_gate.py
  - tests/test_employee_bulk_phase_j.py
  - tests/test_employee_bulk_phase_h.py
  - tests/test_employee_bulk_phase_i.py
  - tests/test_bulk_operations_workspace_batch1.py
  - tests/test_bulk_operations_workspace_batch2.py
  - tests/test_bulk_operations_workspace_matrix.py
  - tests/test_employee_dashboard_v2.py
  - tests/test_admin_employee_v2_connectivity.py
  - scripts/employee_child_fk_recovery.py
  - scripts/employee_child_data_owner_decision_pack.py
  - tests/test_employee_child_fk_recovery.py
---

# Employee

Employee owns canonical person identity, personal profile, address, family/emergency contacts, employment/contracts/history, education/experience/certification, payroll-finance profile, compliance, additional information, documents, movement, rehire, and effective-date processing.

Recruitment remains a separate pre-employment owner. Its accepted action may call the
canonical `EmployeeCreateCoordinator` once to create an inactive Employee Draft and copy
validated applicant values into supported Employee child records. The handoff does not
create a User, credential, Assignment, activation, Attendance, or Payroll fact. The
Recruitment application retains the immutable source link and private source documents.

`services/employee/` is the preferred business boundary. Internal relations use `employee_id`; `employee_number` is the business identifier. Sensitive data requires permission-aware masking and server validation. History/lifecycle rows are additive; a UI status toggle cannot replace movement/rehire ownership.

Assignment is a separate downstream domain. Payroll profile data is not Payroll calculation authority. Core software status is `FUNCTIONAL` after the 2026-09-09 minimum-sufficient certification; historical Employee-child FK debt remains an excluded data-owner concern rather than a functional-flow blocker.

Add Employee dan compatibility root-update Employee menyediakan field `Assignment` sebagai
entry point ke domain Assignment canonical. Browser mengirim `assignment_site_id`,
sementara `site_id` tetap diterima sebagai compatibility alias untuk client lama.
Site/Project yang dipilih menghasilkan Assignment aktif dan kemudian diproyeksikan ke
scope Employee/User untuk consumer legacy; record tersebut langsung tersedia di
Master Assignment. Pada Update, pilihan kosong mempertahankan Assignment saat ini dan
pilihan Site berbeda membuat periode Assignment baru melalui `AssignmentService`.

Field `Divisi Project` tetap kontrak Work Information
`employee_employments.project_or_division_name`, termasuk pada Import Employee. Nilai
tersebut tidak dipakai untuk menebak Site atau membuat Assignment. Karena kedua domain
memiliki tujuan berbeda, label Assignment dan Divisi Project boleh kebetulan sama
tanpa digabung menjadi satu field atau satu persistence owner.

### Add Employee: alternative V2 entry method

`/dashboard/admin/employees/create` defaults to the sequential Add Employee V2
method (`?mode=v2` is also supported). A single **Mode Tab** button above the
stepper is shown only on step 01 and switches to the existing tab method; it becomes **Mode Wizard** for the
return action. `?mode=classic` preserves an explicit tab-mode selection on reload.
The selected mode is rendered on the form by the server so wizard styling hides
the classic tabs before deferred JavaScript initializes the stepper.
Import and mode-switch actions use icons with tooltips and accessible labels.
In classic mode, the Mode Wizard action sits beside Import in the binder toolbar;
in wizard mode, Mode Tab remains above the stepper on step 01 only.
There is no separate method-selection panel. Switching methods reuses the same
live form controls, preserving entered values and selected files. This option does
not apply to Employee List, Import, or the Employee dashboard V2.

### Employee Detail: alternative V2 Executive Dossier & Document Vault method

`/dashboard/admin/employees/<int:employee_id>` defaults to the Modern Executive Dossier
view mode (`?mode=v2` is also supported). A **Mode Tab** switcher button in the header
actions allows toggling to the classic tab binder mode (`?mode=classic`), where it becomes
**Mode Modern** to return. `?mode=classic` preserves an explicit tab-mode selection on reload.
The V2 view splits concerns into three dedicated, uncluttered workspaces:
1. **Biodata & Profil Eksekutif:** 4-column operational KPI cards, read-first structured
   dossier cards (identitas kependudukan, kontak & keluarga/darurat, kepegawaian & site placement,
   finansial & perpajakan, pendidikan & sertifikasi, serta fisik & seragam) dengan quick copy-to-clipboard.
2. **Berkas & Arsip Dokumen:** Ruang arsip dokumen mandiri (first-class view) dengan 4-column KPI
   dokumen (total, terverifikasi, pending review, diterima dari Android), filter kategori,
   dual view switcher (Card Grid View vs Table View), in-page preview modal (PDF/gambar), replace modal,
   dan drag-and-drop upload zone dengan feedback asynchronous.
3. **Formulir Edit Lengkap:** Mode pembaruan data terstruktur yang me-reuse writer form yang sama
   (`admin.employees_update`), lengkap dengan tautan kembali ke Mode Tab Binder jika diinginkan.

The V2 stepper is the sole step heading/navigation: there is no duplicate title,
description or step-counter section below it. The classic binder toolbar (including
its Import button) is hidden in V2 and restored when switching back to Mode Tab.
The V2 input grid uses four columns above 1360px, three at 1081–1360px,
two at 601–1080px, and one at 600px or below. Full-row fields retain their
full-width span; classic tab layouts are unchanged.

The wizard groups the existing fields into three input steps and one review step:

1. **Identitas & Kontak:** personal information, address, family/emergency contacts,
   and Legal identifiers.
2. **Data Kepegawaian:** employment, Organization/reporting, Work Information,
   Assignment selector, bank account and PTKP.
3. **Data Pendukung:** education, experience, certification, physical/uniform data,
   notes/skills/languages and repeatable document uploads.
4. **Tinjau & Simpan:** escaped read-only summaries with links back to each step.

During the requested UAT period, step navigation is unlocked: numbered steps,
Next and Back can be used without completing earlier fields. This temporary UI
setting is `requireSequentialValidation = false` in `employee_create_wizard.js`.
Unvalidated steps are labeled available, not completed. Final Save still validates
all steps and documents before posting; server validation and permissions are
unchanged. Restore the setting to `true` when sequential navigation is accepted.

There is one set of field names and one multipart POST writer:
`admin.employees_create`. V2 requests JSON using `employee_create_mode=v2` and
`Accept: application/json`; this changes the response format only. Pre-write
validation failures return HTTP 422 and keep the in-browser values/files available.
Successful writes return the existing Employee Detail destination; existing success
and partial-readiness messages remain server flashes at that destination. CSRF,
module/permission guards, tenant resolution, NIP reservation, document validation,
child synchronization and operational-readiness processing remain shared.

Admin Create retains its existing operational account/Assignment setup behavior.
It is not the Import/Recruitment Draft coordinator, and the V2 method does not
redefine activation or downstream ownership. A lost response is reported as an
uncertain save with instructions to check List Employee before retrying; the browser
does not automatically resend. Unsaved form data stays in memory only, with a leave
warning; refresh preserves the URL-selected method but does not restore a draft.

Assignment Employee Readiness/identity/UI Phase A–D pada 2026-08-24 membuktikan bahwa
editor Employment dapat menampilkan status `active` tanpa menyinkronkan compatibility
`employees.is_active` atau menyediakan User, sementara Assignment masih memilih User.
Shared readiness sekarang menyatukan completeness Summary, critical-field hard gate,
account information, dan explicit activation. Draft -> eligible melalui Save
Employment atau root edit ditolak; activation menyinkronkan Employment/root/history
secara atomic tanpa provisioning. Assignment sekarang memakai Employee ID untuk
selector, Create/Edit, backend eligibility, list, dan reload; Employee tanpa User tetap
didukung. Phase E mengonvergensikan PKWT dan downstream utama; Phase F membuktikan
Draft 100% tetap hidden, explicit activation setelah hard reload, concurrent
single-transition, dan Import Review -> Draft -> activation -> Assignment handoff.
Combined gate 122 passed tanpa auto User/credential/Attendance/Payroll side effect.
Directory incomplete filter dan legacy Admin Create provisioning behavior tetap
menjadi boundary terpisah. Assignment Phase C non-disposable migration/deployment
selesai pada 2026-08-29; permission-aware operator UAT masih diperlukan.

Employee V2 connectivity hardening on 2026-08-29 now projects the active Assignment
of an assisted-account User through the canonical provisioning relation to Employee
ID. Consequently an Employee-first Assignment with no `employee_user_id` supplies the
real job title and Site/Client context after account provisioning. The resolver does
not infer identity from email and does not mutate Assignment. This closes the profile
projection gap. The Employee V2 personal Schedule now reads the dated
`employee_rosters` projection by canonical Employee ID only; `employee_schedules` is
not rendered as an operational schedule. Document Vault displays data completeness
rather than document/biometric verification, while biometric login, device sync, and
asset logistics remain explicitly unavailable until their canonical owners connect.

The Admin/Employee V2 connectivity release and Assignment Phase C schema are online
at runtime `820a6ae0d8c6`. Target postflight preserved 35 Assignment rows, zero
Assignment blocker/FK violation, and the exact historical Employee-child FK baseline.

The 2026-08-30 local interaction closure routes Employee V2, Attendance readiness and
actions, Break, Patrol, and related Employee operational context through the persisted
User-to-Employee link rather than matching `users.email` to `employees.email`.
Provisioning is authoritative when present; invalid, ambiguous, or cross-tenant
provisioning fails closed and cannot fall back to the legacy Assignment User bridge.
That bridge remains compatibility-only when no provisioning relation exists. A
two-session Chromium case proves Admin Assignment -> Employee hard reload and Employee
Attendance -> Admin refresh; operator sign-off remains pending in the
[UAT record](../07-EVIDENCE/regression-reports/20260830-admin-employee-v2-cross-dashboard-local-uat.md).

Personal HR `Administrative Request` now presents its start/end date fields as a
`DD-MM-YYYY` display input with an accessible calendar-picker trigger. Submission
normalizes the value back to backend ISO `YYYY-MM-DD`; the Leave/Attendance API
contract is unchanged.

The 2026-08-29 read-only integrity audit traced that baseline to 811 orphan rows and
two tenant-wipe cycles over the same 32 logical Employees. Sixty-four historical
Employee IDs map two-to-one to 32 current Employees without exposing identity values.
Of 744 non-history rows, 308 are exact duplicates, 359 have the same natural key with
different content, 74 have an orphan-only key, and 3 are ambiguous; 67 Employment
history rows separately violate both Employee and Employment FKs. Because normal
Employee readers scope by current `employee_id`, these rows are hidden from normal UI
but still retain sensitive data. No cleanup has been authorized or executed. The
[audit evidence](../07-EVIDENCE/migration-verification/20260829-employee-child-fk-data-integrity-audit.md)
requires Platform wipe containment before conflict-aware recovery rehearsal.
The fail-closed producer containment is now deployed and verified at `df4637a8616f`;
it does not modify the historical orphan rows. Conflict-aware backup-copy rehearsal is
now complete with deterministic PII-safe manifest, bounded exact-delete commit-copy,
orphan-only deduplicated merge rollback, and history parent/snapshot rewrite rollback.
The 359 modified rows form 212 decision groups; 74 orphan-only rows form 62 groups,
while 3 rows remain ambiguous and all 67 history events are unique. Production mutation
remains HOLD pending class-by-class data-owner approval. See the
[P1 rehearsal evidence](../07-EVIDENCE/migration-verification/20260830-employee-child-fk-recovery-rehearsal.md).

P1-A now provides the controlled handoff for those approvals. The generator reads the
checksum-bound recovery manifest and database with immutable/query-only semantics,
then creates a private mode-`0600` workbook plus a PII-safe companion manifest. The
workbook contains 212 modified decisions, 62 orphan-only decisions, 3 row-level
ambiguous decisions, one history policy decision, and a read-only 67-event history
inventory. Evidence cells, allowed choices, historical variant digests, ambiguous
current-row candidates, rationale, reviewer, and ISO decision date are validated before
a decision manifest can be accepted. The current untouched template is correctly
`IN_REVIEW` with 278 pending inputs. It performs no cleanup and cannot authorize a
production mutation. See the
[P1-A decision-pack evidence](../07-EVIDENCE/migration-verification/20260830-employee-child-data-owner-decision-pack.md).

Compatibility root-update Employee tidak boleh mengubah root `employees.is_active`
ke arah mana pun. Aktivasi tetap hanya melalui readiness/`Aktifkan Employee`, dan
penonaktifan wajib melalui lifecycle Employee yang sesuai. Guard ini mencegah status
Employment yang tampak aktif tetapi root identity nonaktif, yang dapat memblokir
provisioning akun secara tepat namun membingungkan operator.

The Employee sidebar owns top-level navigation to List Employee, Add Employee,
and Transaction (the Movement & Status workspace, headed “Transaction HR Documents”).
Those child links are the only parent navigation;
the List, Add, and Lookup workspaces do not repeat an Employee Management header or
parent tab strip. Internal tabs that organize a single form or workflow remain owned
by that workspace. The Add Employee parent tabs use the shared `hr-binder` shell;
its child tabs remain local to the form section they organize. Import XLSX is a
create-only alternative entry owned by Add Employee: an `Import` action sits at the
right edge of the Add Employee parent-tab row and lazy-loads the existing Upload &
Validasi / Review Buffer parent binder inside an accessible modal. The former import
workspace URL remains a guarded compatibility redirect into that modal; import API,
tenant isolation, feature gate, review buffer, and Employee Draft ownership are unchanged.

Add Employee dan Employee Detail/Edit memakai satu shared form owner:
`templates/dashboard/partials/employee_create_form.html`. Keduanya memiliki enam parent
tab dan child-tab/field yang sama; Detail menghidrasi field dari aggregate Employee
canonical lalu menyimpan melalui endpoint Update Employee. Detail bukan projection
read-only kedua dan tidak boleh memiliki konfigurasi field paralel. Aktivasi, Movement,
Rehire, Assignment history, dan lifecycle lain tetap memakai action/domain owner
masing-masing dan tidak dipindahkan ke submit form edit.
`Tipe Pegawai` pada Detail dihitung ulang dari Site/Client Assignment yang canonical
setelah reload; pilihan Internal Head Office tidak boleh kembali ke default Penempatan
Client. Perubahan nama dari Detail juga memperbarui nama akun login Employee yang
terhubung, bersamaan dengan perubahan email yang valid.
Apabila Superadmin mengubah email melalui Update Employee, email akun login ber-role
`employee` yang terhubung pada tenant dan Assignment canonical ikut diperbarui dalam
transaksi yang sama; password tidak diubah. Jika akun tidak tunggal atau email baru sudah
dipakai akun lain, perubahan diblokir agar tidak mengarah ke akun yang salah.
Khusus Employee Detail, setiap child-tab menampilkan `Data Tersimpan` read-only di bawah
shared input form. Projection ini membaca seluruh record canonical yang relevan,
termasuk koleksi Family, Emergency Contact, Education, Experience, Certification,
Bank Account, Compliance, Skill, Language, dan Document; data sensitif tetap memakai
masking service existing. Add Employee tidak menampilkan projection tersebut.

Header halaman default Employee Detail (`Personal` / `Basic Information`) menampilkan
ringkasan status dengan bahasa operasional: status akun `Registered`/`Unregistered`,
`Kesiapan Pengaktifan`, dan `Kesiapan Assignment`. Nilainya membaca snapshot canonical
`EmployeeReadinessService`; ringkasan serta form pengaktifan tidak diulang pada tab Detail
lain. Ringkasan menyatu dengan header melalui pembatas garis, tanpa judul atau card terpisah.
Istilah internal `eligible` tetap menjadi kontrak service dan tidak dipaparkan sebagai label UI.

Child-tab Documents pada Add Employee menerima beberapa baris dokumen digital dalam
satu submit. Setiap baris memiliki file dan metadata sendiri; file PDF/JPG/PNG/WEBP
maksimal 10 MB per file (dengan batas request global 12 MB) divalidasi sebelum Employee dibuat, disimpan pada private employee
document storage, lalu metadata canonical dicatat di `employee_documents`. Kegagalan
salah satu dokumen membatalkan batch metadata dan membersihkan file baru yang sudah
sempat ditulis.

Update biodata menyinkronkan `employees.name` dan `employees.full_name` dalam
transaksi yang sama agar nama terbaru tampil konsisten setelah reload dan pada
consumer yang membaca nama canonical.

Arsip file dokumen bersifat opsional untuk membuat dan memperbarui Employee.
Biodata dapat disimpan tanpa dokumen terunggah. Form penggantian berkas terpisah
dari form biodata; file wajib hanya saat menjalankan aksi upload/ganti dokumen,
dan validasi keamanan file tetap berlaku.

Pada Employee Detail, Documents memakai Document Hub dari owner Employee yang sama
untuk daftar, preview, upload, penggantian, verifikasi, dan pengarsipan berkas. Aksi
`Upload Dokumen Baru` hanya men-scroll ke formulir upload di halaman yang sama; ia
tidak boleh mengubah URL atau history dashboard. Setelah mutasi yang berhasil, reload
terarah mempertahankan `tab=additional-information&section=documents`.

List Employee menyediakan filter `Status Akun` dengan pilihan `Registered` dan
`Unregistered`. `Registered` berarti terdapat User ber-role `employee` dengan tenant
yang sama dan email persis sama dengan work email canonical Employee; status aktif
atau nonaktif User tidak dicampur ke makna registrasi. User dari tenant berbeda atau
role selain Employee tidak dianggap terdaftar. Filter dipertahankan pada search,
pagination, dan export CSV/XLSX. Tombol Filter menampilkan badge jumlah variabel filter
yang dipilih, kategori terkait diberi penanda, dan filter yang sudah diterapkan diringkas
sebagai chip yang dapat dihapus satu per satu. Search tidak dihitung sebagai filter dan
tetap dipertahankan ketika semua chip filter dihapus. Menu aksi per baris memakai tombol
ikon tiga titik
vertikal dengan accessible name yang menyebut Employee terkait; ikon gear tidak
digunakan karena menu tersebut berisi aksi record, bukan pengaturan.

List Employee memiliki dua mode tampilan lokal yang tidak mengubah kontrak data:
`Ringkas` mempertahankan pasangan NIP/tanggal gabung, nama/email, dan
Department/Jabatan dalam sel dua baris; `Satu Baris` memecah setiap field menjadi
kolom tersendiri dan menjaga nilai tetap satu baris dengan horizontal scroll bila
ruang tidak cukup. Toggle berada bersama action toolbar dan pilihan terakhir disimpan
di browser. Filter, pagination, column visibility, bulk selection, menu aksi, serta
editor Department/Jabatan untuk Employee Draft memakai data dan endpoint yang sama
pada kedua mode. Pada mode `Satu Baris`, tombol aksi berukuran 33 × 33 px dan
sejajar vertikal dengan nilai kolom lain; indikator status tersembunyi tidak mengambil
ruang pada baris. Lebar tabel mengikuti panel desktop seperti mode `Ringkas`, dengan
proporsi kolom tetap; layar yang lebih sempit memakai scroll horizontal. Kolom `Aksi`
dipin di sisi kanan saat tabel digeser horizontal.

List Employee juga menyediakan filter `Sertifikat` berdasarkan
`employee_certifications.certificate_type_id`. Pilihan berasal dari Master Sertifikat
aktif milik tenant yang sama dan filter dipertahankan pada pencarian, pagination, serta
export CSV/XLSX. Add Employee, Update Employee, dan form Certification pada Employee
Detail menggunakan dropdown master yang sama. Nomor sertifikat, tanggal pelaksanaan
aktual, masa berlaku aktual, dokumen, dan catatan tetap dimiliki Employee; nama dan
penyelenggara disalin sebagai snapshot historis. Bila tanggal aktual belum diisi,
tanggal pelaksanaan dan periode bulan dari master menjadi default.
Record legacy yang belum memiliki `certificate_type_id` tetap ditemukan oleh filter
bila snapshot namanya sama persis (case-insensitive) dengan nama master; fallback ini
read-only dan tidak menebak atau memutasi relasi historis.

List Employee juga menyediakan aksi `Editabel posisi` khusus Employee berstatus
`Draft`. Aksi tersebut mengubah hanya sel Department dan Position menjadi dropdown
master tenant aktif dan menyimpan otomatis setiap pilihan melalui endpoint Employee
Employment canonical. Position wajib berada pada Department terpilih; perubahan
menulis employment history dan audit. Endpoint menolak Employee operasional agar
perubahan struktur setelah aktivasi tetap melalui Movement. Flow ini hanya memperbaiki
readiness Draft dan tidak mengaktifkan Employee secara otomatis. Ketika kedua nilai
terisi, aksi `Aktifkan Kesiapan` tersedia pada menu baris Draft. Aksi ini selalu
mengambil readiness terbaru, meminta konfirmasi, lalu memakai activation endpoint
canonical dengan readiness version (CAS); bila ada blocker, Employee tidak dimutasi.
Setelah aktivasi sukses, aksi tersebut dan editor posisi hilang dari baris.

Movement & Status memiliki binder berurutan Create Movement, List Movement,
Reprimand, Employee Exit, dan Rehire. Reprimand adalah transaksi Employee-only untuk SP 1,
SP 2, SP 3, serta Surat Peringatan Awal dan Terakhir. Record tenant-scoped menyimpan
nomor surat tahunan, tanggal kejadian/terbit/berlaku, uraian pelanggaran, tindakan
perbaikan, penandatangan, status Draft/Issued, catatan internal, dan audit create.
Reprimand tidak mengubah lifecycle Employee, Assignment, Attendance, atau Payroll.

`positions.id` adalah identity tunggal Jabatan untuk Employee Employment dan
Assignment aktif. Endpoint canonical
`PUT /dashboard/admin/employees/<employee_id>/position` menerima `position_id` dan
menyinkronkan keduanya secara atomic. Update Employee, inline table,
Movement/Employment service, dan Assignment Create/Edit memakai coordinator yang
sama; write sukses terakhir menjadi nilai current. Assignment yang sudah berakhir
tetap mempertahankan label historis dan tidak ditulis ulang.

Bulk selection Phase H tersedia sebagai current-page `Pilih` mode dengan checkbox,
selected count, collective action menu, mobile fixed action bar, serta tenant/RBAC-safe
preview untuk Movement, Employee Exit, archive, dan assisted account. Phase I menambahkan
batch/version/digest/token-hash/idempotency/audit persistence dan atomic individual
Movement `DRAFT`; Submit/Approve/Apply dan downstream tidak dibypass. Phase J
menambahkan execute Employee Exit dan `Nonaktifkan / Arsipkan` maksimum 20 Employee dengan
typed confirmation, stale/version recheck, replay, reload history, dan all-or-none
rollback. Pada boundary Phase J assisted account masih preview-only; Phase K kemudian
menambahkan execute assisted account yang tetap terpisah dari Employee lifecycle dan
downstream domain.

Single dan bulk Employee Exit memakai compatibility-named `ResignationService` yang
sama dengan transaksi dimiliki caller. Klasifikasi canonical adalah Mengundurkan Diri,
Berakhir atas Kesepakatan Bersama, Pensiun, PHK/Termination, Kontrak Berakhir, Mangkir
Tanpa Kabar, Meninggal Dunia, dan Lainnya. Klasifikasi memetakan lifecycle ke `resigned`,
`retired`, `terminated`, atau `inactive`; data lama tanpa klasifikasi disimpan sebagai
`legacy_resignation` agar tidak salah dianggap voluntary resignation. Server menghitung
grid finansial per Employee, menulis exit record `completed` dan Employment history,
mengakhiri Assignment aktif, serta menonaktifkan exact-tenant User Employee. Immediate
Employee Exit tidak menerima tanggal masa depan; gunakan Movement effective-date untuk
perubahan terjadwal. Payroll hanya dihitung sebagai impact review dan tidak dimutasi.
Archive hanya untuk Draft/inactive tanpa active Assignment, account conflict, open
Movement/Employee Exit, Attendance, atau Payroll dependency; root ditandai
archived sedangkan child/history dipertahankan. Admin List Employee tidak menyediakan
hard delete. Legacy Client Dashboard removal belum dikonvergensikan dan tetap menjadi
concern terpisah.

Employee Exit lives as a dedicated parent binder tab in Movement & Status; it is not a
List Employee modal. Rehire remains a separate tab and the only reactivation boundary.
Compatibility route/action/table identifiers may retain `resign` naming so existing
consumers remain valid, while UI and canonical payload use `exit_date` and `exit_type`.

Contract Extension belum ditawarkan pada common-form karena membutuhkan detail kontrak
per Employee. Permission Employee Exit memerlukan dedicated bulk permission plus Employee
action authority; Archive memerlukan dedicated permission; assisted account memakai
dedicated `employee_account.provision` dan tetap default-off untuk role biasa.

Admin-assisted Employee account provisioning sekarang tersedia secara lokal melalui
Platform/Auth owner. Execute membuat exact-tenant User role Employee hanya untuk
lifecycle login-eligible dan canonical work email yang valid, menggunakan password
sementara acak berformat `GMI-` diikuti empat karakter alfanumerik dengan expiry 72 jam.
Plaintext hanya dikembalikan pada
response sukses pertama dengan `no-store`, tidak dipersist, dan ditampilkan lewat
reveal/copy satu Employee per satu Employee. Reissue yang auditable mencabut credential
dan session lama; password existing tidak dapat dibaca. Status Directory membedakan
`Unregistered`, `Registered - Setup pending`, `Registered - Ready`, dan
`Registered - Disabled`.

Superadmin dengan permission `employee_account.provision` dapat menjalankan
`Reset password` dari menu tiga titik List Employee untuk akun aktif `Registered - Ready`
atau `Registered - Setup pending`, termasuk akun registered lama tanpa provisioning.
Menu `Pilih` pada List Employee juga menyediakan reset password bulk hingga 50 Employee:
seluruh target diverifikasi exact-tenant dan login-eligible sebelum transaksi atomic
dimulai; satu target tidak valid membatalkan seluruh cohort. Platform/Auth memvalidasi
mapping satu Employee ke satu User Employee exact-tenant; mapping ambigu, akun nonaktif,
dan lifecycle tidak eligible ditolak. Reset tidak mengirim email: password sementara 72
jam tampil sekali untuk disampaikan privat, password dan sesi lama dicabut, dan status
kembali `Setup pending` sampai Employee mengganti password. Foto referensi existing
dipertahankan. Akun registered lama diikat ke owner provisioning existing secara atomik
tanpa membuat User baru.

Istilah fase implementasi tidak ditampilkan pada UI operator. Copy publik menjelaskan
status akun, masa berlaku password sementara, dan kewajiban login pertama dengan bahasa
operasional yang kontekstual.

Registrasi mandiri tetap meminta password dan selfie dalam satu request. Assisted User
`Setup pending` yang memakai credential valid sekarang diarahkan ke gate server-side
`/account/setup`; semua route/API operasional tetap ditolak sampai foto referensi dan
forced password change selesai. Foto dapat berasal dari camera atau upload dan dicatat
sebagai referensi profil, bukan biometric verification atau Attendance proof. Completion
mengonsumsi credential aktif, mengubah provisioning menjadi `READY`, mencabut sesi lama,
membuat session record dan CSRF baru, lalu membuka dashboard. Credential expired,
identity/tenant mismatch, disabled User, concurrent session lama, direct bypass, serta
password reset yang belum menyelesaikan gate tetap fail closed. Provisioning tidak
mengaktifkan Employee dan tidak membuat Assignment, PKWT,
Attendance, atau Payroll. Existing single-row Movement memakai request/approval owner
canonical. Single dan bulk Employee Exit kini memakai shared lifecycle owner; single dan bulk
Admin Archive memakai
canonical soft Archive dan tidak menghapus history. Karena itu bulk action tidak
dibangun sebagai loop browser atas endpoint lama. Rancangan bertahap, security decision,
dan acceptance gate tercatat pada [Assignment & Deployment — planned Employee bulk
selection](../06-EXECUTION/active-roadmaps/assignment-deployment.md#planned-extension--employee-multi-select-and-admin-assisted-account-provisioning).
Phase G selesai pada 2026-08-25: unique temporary credential, repeatable audited
reissue tanpa plaintext retrieval, selection/action semantics, first-login gate, serta
legacy provisioning convergence telah dibekukan. Phase H dibuktikan oleh 49 tests dan
Phase I oleh 96 tests. Phase J selesai pada 2026-08-25 dengan final gate 100
service/API/database/dependency/Chromium tests: shared Resign owner, financial/impact
preview, lifecycle/account effect, dependency-safe soft Archive, atomic rollback,
idempotent replay, dan no-hard-delete terbukti. Phase K selesai lokal pada 2026-08-25
dengan final Phase H–K/downstream gate 49 PASS: migration additive, guard tenant/role/
email, atomicity, one-time credential, reissue/session revocation, expiry denial, status
projection, reload tanpa secret, dan Chromium reveal/copy terbukti. External account
mutation/deployment tetap HOLD. Phase L selesai lokal pada 2026-08-25 dengan targeted
Phase K–L/auth/downstream gate 20 PASS: additive event persistence, onboarding-only
allowlist, image-content validation, reference-photo source audit, forced password
change, credential consumption, state completion, session/CSRF regeneration, logout
revocation, concurrent-login latest-session behavior, reset/expiry/disabled/cross-tenant
denial, reissue preservation, dan Chromium mobile upload-to-dashboard terbukti. Phase M
full regression, recovery rehearsal, secret scan, controlled UAT, dan explicit rollout
approval tetap diperlukan. Phase M technical closeout selesai lokal pada 2026-08-26:
83 test unik Phase H–M/Assignment/PKWT/Attendance/Payroll lulus tanpa fail/skip,
termasuk Chromium desktop/mobile + hard reload, disposable pre-migration backup,
repeatable K/L migration, integrity/FK validation, restore rehearsal, race/rollback/
idempotency, dan dynamic password/log retention scan. Code release `main@e521c4d`
dideploy online pada 2026-08-26 melalui guardrail backup/health/integrity/FK-delta;
tidak ada migration/cutover domain atau account mutation dilakukan oleh deployment.
Alur UAT assisted account kini dapat dijalankan oleh operator berwenang dengan data
yang sudah berada pada scope tenant.

Employee Detail owns both the read views and permission-gated update forms pada masing-masing
tab data. Employee List hanya membuka `Detail`; tidak ada halaman, panel, atau parent binder
tab Update ketujuh. Enam parent tabs tetap khusus data Employee. Form ditampilkan sebelum
record tersimpan pada setiap child panel. Endpoint root-update lama tetap compatibility-only,
sedangkan `/edit` menjadi hidden redirect ke Employee Detail; tidak ada active UI link atau
standalone Edit template. Assignment/deployment ownership remains separate and is not
inferred from editable profile fields.

Employee Detail child pages render the persisted values directly in their form fields
or repeatable-record lists. Duplicate snapshot/overview cards, generic `API Ready`
badges, raw-response panels, and the Email Login guidance card are not part of the
canonical UI; readiness information remains only where it controls Employee lifecycle.
Identity and Address fields belong to Personal `Basic Information`; they are not a
separate child tab. Address records appear below the combined forms on Employee Detail.
Medical is not exposed as a separate Employee form/detail child tab. Supporting medical
check files use the existing `Documents` upload with document type `medical_document`;
persisted medical backend data is retained for compatibility and audit.

Generated Employee Import workbooks keep every Employee and child data sheet
unprotected so blank input rows are editable in Excel and compatible editors.
`Instructions`, `References`, and the very-hidden signed `__Manifest` remain protected;
workbook structure, manifest signature, parser limits, and exact-contract validation
remain the integrity boundary. Column-level unlocked styling must not be treated as a
substitute for an editable sheet because new blank cells do not inherit it reliably.

Employee import XLSX remains create-only and template-bound. Phase 0–10 are complete:
the field/storage contract is frozen, draft aggregate creation has one atomic service
owner, the XLSX parser is secure and database-neutral, and the signed tenant-bound
template generator is available through a guarded download endpoint, and upload,
private staging, validation, masked preview, issue persistence, and cleanup are
available without Employee mutation. Atomic/idempotent core batch commit now creates
only draft root, Personal, primary registered Address, and Employment through the
canonical coordinator. Family, emergency contacts, draft/inactive contracts, and
existing/intra-batch supervisor-manager hierarchy now commit in that same atomic
transaction. Additional domicile/other Addresses commit through canonical
`AddressService` in that same transaction without requiring Client, Site, Assignment,
or Deployment. Education, work experience, and certification now use the canonical
EducationExperienceService in the same transaction, with stable sort order and no
document IDs/files. Template v2 adds restricted Bank, non-transactional Payroll
Finance, and Legal Compliance through their canonical services. Restricted values
stay out of preview/result/audit, verification remains inactive, and KTP/NPWP/BPJS
have Legal Compliance as their single workbook owner with compatibility mirrors.
Financial identifiers accept Excel's single leading text-prefix apostrophe and
remove it before canonical validation/storage; unsupported characters remain blockers.
Validation rejects duplicate normalized `work_email` and `primary_phone` identities
inside the workbook before atomic commit starts.
For exact normalized duplicate `full_name` values, import keeps only the row with the
latest `join_date` (a later spreadsheet row breaks an equal-date tie), excludes child
rows for discarded employee numbers, and records an actionable preview warning. This
is intentionally not fuzzy person matching and does not merge existing Employees.
An approved 2026-08-22 workflow amendment introduces a tenant-scoped review buffer.
Validated XLSX rows become review candidates before they may create Employee Drafts.
The runtime upload path stages candidate/child payloads for 30 days and never creates
Employee rows. Exact normalized duplicate names retain the latest `join_date` as
`NEEDS_REVIEW`; older rows remain visible as `SUPERSEDED`. Reviewers can filter,
select, soft-reject, discard an entire unpromoted batch, or approve candidates in bulk.
Whole-batch discard is tenant-scoped and is denied while approval is processing or
after any Employee has been created. It deletes candidate/child payloads, validation
preview/issues, and the private XLSX while retaining a safe batch tombstone; it never
deletes Employee. Approval revalidates and promotes
each selected candidate in its own atomic transaction through the canonical Employee
coordinator; failure isolation, idempotency, audit events, reload persistence, tenant
isolation, and Chrome E2E are covered. Only `NEEDS_REVIEW` is approvable. Created
records remain draft/inactive with no User, Assignment, Attendance, or Payroll side
effect. Existing committed Employee rows are not retroactively moved.
Employee identity collision checks at approval are exact-tenant checks: employee
number/NIK, work email, primary phone, same-tenant auth identity, Employment, and an
assigned NIP reservation block only the tenant that owns them. The Employee identity
indexes and startup deduplication use the same tenant boundary. An identical Employee
record in another tenant must not block Review Buffer approval or be rewritten during
schema initialization; account provisioning remains a later, separate Auth-owned gate.
Discardable batch memakai konfirmasi browser standar yang menyebut dampak permanen
dan jalur Batal. Batch `APPROVING`/`IMPORTED` tetap tidak dapat dihapus dan UI
menjelaskan bahwa riwayatnya dipertahankan untuk audit, sehingga tombol nonaktif tidak
lagi terlihat seperti kegagalan tanpa alasan.
Template v3 adds Additional Profile, Skills, Languages, and restricted Medical Notes
through `AdditionalInfoService` in the same atomic transaction. Medical values are
permission-gated and excluded from preview/result/issues/audit; private staging has
a 24-hour TTL and is deleted after commit/expiry. The dashboard workspace, browser
E2E, 25/100/500 load calibration, timing metrics, cleanup command, and conservative
stale-COMMITTING recovery are complete. Permanent medical purge remains a separate
legal/product decision. Phase 11 now has a default-off global emergency switch, a
package-independent per-tenant feature toggle owned by Owner Console Tool Builder,
read-only history under kill switch, rollout metrics/alerts,
disposable SQLite backup/restore rehearsal, and a 25-Employee local pilot. Real
development tenant `19` has also completed a canonical 25-Employee synthetic pilot
with actual pre-pilot SQLite backup, disposable restore verification, zero alerts,
and no operational provisioning side effect. Staging/production rollout and native
target-environment backup proof remain external gates in
`docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md`.

The default download now uses template v5. Its primary contact columns are `email`
and `phone`, matching Add Employee; the parser maps them to canonical `work_email`
and `primary_phone` before domain validation. `personal_email` is absent from v4
because the Add Employee create flow exposes one required email and the old two-email
workbook was operationally ambiguous. V4 requires email, phone, and marital status
without compatibility placeholders, reports issues using v4 column names, adds
workbook-side entry validation and clearer partial-row instructions, and stores signed
manifest values explicitly as text. V5 adds the optional, all-or-nothing Structure
triple `organization_unit_code`, `position_code`, and `job_level_code`. Each code is
resolved only to an active same-tenant Organization master; Position must belong to
the selected Organization Unit and Job Level. Import never creates Structure masters,
does not match display names, and operators must download a fresh v5 template after
Structure changes. V1-v4 parsing and their legacy behavior remain available only for
existing signed workbooks.

An operationally filled v4 workbook proved a compatibility boundary rather than a
domain-data defect: worksheet dimensions may be absent and spreadsheet/editor
processing may materialize large numbers of blank styled rows/cells. Phase 15 now
normalizes only that safe structural metadata in memory and retains strict
value/security/resource validation. Accepted normalizations are grouped into one
safe operator status rather than listed in repair reports; their audit records remain
available to the API. `EMPLOYEE_ALREADY_EXISTS` remains a create-only blocker within
the active tenant and
explains that an existing Employee must be removed from the create file or changed
through the separate update workflow. External rollout remains HOLD.
The single active Employee Import roadmap now
contains Phase 12–18 for forensic non-PII reproduction, field/wording completeness,
generator workbook UX, physical-versus-effective parser limits, actionable issue UX,
cross-editor/security/performance regression, and controlled tenant UAT. Safe
formatting tolerance must never weaken formula/macro, tenant, permission, signature,
reference, identity, restricted-data, or business-value validation.

Phase 12 forensic audit now has a deterministic non-PII reproduction for missing
worksheet dimensions and materialized blank styled rows. The field/owner/validator
matrix for v1–v4 is frozen; its rejection observations are historical evidence for
the behavior that Phase 15 subsequently replaced. Evidence: [Employee
Import Phase 12 forensic audit](../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE12_FORENSIC_AUDIT.md).

Phase 13 technical contract review now records v4 parity with Add Employee, one
owner/cardinality/validator/permission policy per sheet, exact parent-key and
reference vocabulary, restricted-data wording, and operator-safe Instructions. Header
and semantic v4 contract remain unchanged; Product/HR copy review is still pending
before Phase 13 is marked release-ready. Evidence: [Employee Import Phase 13 field
contract](../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE13_FIELD_CONTRACT.md).

Phase 14 local generator engineering now keeps fresh data sheets bounded to header plus
one synthetic example while exposing the official row-3001 filter/validation range
without materializing blank XML rows or cells. Version/changelog, human-readable header
comments, exact-reference correction, blank-row-aware primary validation, text formats,
and leading-zero guidance are visible without changing the v4 sheet/header/manifest
contract. Blank, 32-Employee, and all-child synthetic fixtures round-trip with zero
Employee mutation; the full Import Phase 1–14 regression is green. Status remains
IN_REVIEW because the user confirmed download/open comfort but skipped manual
validation, and Product/HR wording plus Excel/LibreOffice save/reopen evidence are not
yet signed off. Evidence: [Employee Import Phase 14 generator UX](../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE14_GENERATOR_UX.md).

Phase 15 parser resilience is complete locally. The secure preflight now measures XML
row/cell nodes independently from effective non-empty data, reconstructs absent/wrong
worksheet dimensions only in memory, ignores value-less formatted rows with stable
warnings, and rejects non-empty sparse rows or cells outside the contract. Parser
telemetry records physical/effective/Employee/child counts, normalization, duration,
and rejection class without raw values. Validation issues are bounded and gain an
additive recommended action; source workbook bytes remain unchanged and validation
still performs zero Employee mutation. Formula/macro/link, signature/tenant, type,
reference/identity/permission, domain, and true structural/resource blockers remain
fail-closed. Final Import Phase 1–15 gates are 176 non-browser plus 5 browser tests,
all passing on disposable resources. Evidence: [Employee Import Phase 15 parser
resilience](../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE15_PARSER_RESILIENCE.md).

Phase 16 actionable repair UX is complete locally. The import workspace separates
blocker, warning, and safe-normalization summaries; exposes safe template/reference
telemetry; gives sheet/row/column, human label, stable code, cause, and repair action;
and supplies filtered XLSX/CSV reports guarded against formula injection. Technical
normalization records are excluded from those repair reports and presented once as an
accepted no-value-change notice. Warning
acknowledgement is actor/batch-scoped and survives reload without changing Employee or
candidate data; eligible Review Buffer selection has opaque, bounded URL restoration.
Browser proof covers acknowledgement/reload, warning continuation, blocker/retry,
mobile, and cross-tenant denial. Phase 13 Product/HR copy and Phase 14 manual
cross-editor evidence remain release gates; Phase 17 remains next. Evidence: [Employee
Import Phase 16 actionable error UX](../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE16_ACTIONABLE_ERROR_UX.md).

Phase 17 automated compatibility/security/performance gates are green locally:
generator and openpyxl semantic round-trips for v1–v4, a 32-Employee all-child-sheet
fixture, 20.000 styled blank rows with missing dimensions, existing hostile/resource
corpora, 173 non-browser tests, and four Chromium tests passed on disposable resources.
It is IN_REVIEW rather than complete because Excel macOS, Excel Windows, and
LibreOffice evidence (or an approved unsupported-editor decision) is required before
operator download can claim supported-editor coverage. Evidence: [Employee Import
Phase 17 compatibility gate](../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE17_COMPATIBILITY_GATE.md).

Phase 18 local UAT rehearsal proves the controlled synthetic pilot, feature default-off
and kill switch, SQLite backup/restore, and the separate Import Draft -> explicit
activation -> Assignment handoff. It does not authorize target mutation or external
rollout: a named non-production target, operator/reviewer, change window, backup and
incident owners, target-native recovery evidence, and Product/HR/Operations/Security
sign-off remain mandatory. Evidence: [Employee Import Phase 18 local UAT rehearsal](../08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE18_LOCAL_UAT_REHEARSAL.md).

## Employee self-service entry points (DSBEV1 & V2)

`/dashboard/pegawai` serves **Dashboard Employee V1 (DSBEV1)**, rebuilt as a standalone,
mobile-first HRIS Employee Self-Service (ESS) app frame ready for external mobile theme injection:

- **Isolated CSS/Template/JS surface**: `templates/dashboard/employee.html` + modular mobile partials under `templates/dashboard/dsbev1/`, styled exclusively via `static/css/dsbev1_theme.css` (`@layer reset, tokens, base, layout, components, utilities, skin`) and `static/css/dsbev1_mobile.css` (mobile app shell capped at `480px` centered on desktop, edge-to-edge on mobile, docked bottom tab bar with token-driven `--app-tabbar-*` styling, 2× `38px` duotone SVG icons, sliding circular liquid active orb `.nav-liquid-orb`, touch/safe-area spacing, `scroll-padding-bottom`, and `[hidden]` enforcement), and controlled by `static/js/dsbev1_app.js`, `static/js/dsbev1_comm.js`, and `static/js/dsbev1_ess.js`. The root and tabbar expose stable `data-dsbev1-*` contract markers, `nav.tab_*` i18n keys, and an external skin injection slot after `dsbev1_mobile.css` so paid theme overrides apply without modifying frame layout or duplicating comm initialization. It does not load admin `dashboard.css`, legacy swipe CSS/JS, or `employee_v2` assets, and leaves V2, Android Kotlin Mobile API, and Admin/Superadmin surfaces untouched.
- **Standard HRIS mobile modules**: Hero Clock & Attendance Capture, 2x2 Compact Status Grid, 4-Tile Quick Actions, Leave/Permission & Attendance Regularization (`/api/attendance/regularizations`), Schedule & Attendance Report, Operational Communication & Incidents, and Profile/ESS (read-only Payslip via `/api/payroll/my`, Shift Swap cards, Account Security). Panel `Informasi` juga menampilkan kartu read-only `Registrasi` dan `Logistics` dari checklist Employee melalui `GET /api/onboarding-logistics/me`; kartu ini memakai owner/API onboarding yang sudah ada dan tidak membuat writer baru. Guard Tour (`data-pane="2"`) and Patrol Ops (`data-pane="3"`) are capability-gated field-operations surfaces connected to the canonical patrol APIs; Guard Tour status, scans, setup requests, and employee report share the Admin/Superadmin patrol domain as detailed in [Patrol Ops](patrol-ops.md#dsbev1-guard-tour-surface-2026-12-18).
- **Profil Kepegawaian DSBEV1**: the profile card resolves only the Employee linked to the signed-in user, renders Employee service detail plus non-confidential uploaded-document metadata, masks sensitive identifiers and account data, and initially shows only the identity and personal-data section; the compact summary and all other sections appear after expansion. The icon-only expand/collapse control reveals or hides the remaining profile. Employees can upload their own document types from the Employee Detail catalog; the profile shows completion/status metadata without exposing file links, while files remain in private document storage and are validated by the shared Employee upload rules.
- **Enterprise V2 switcher**: retains the collapsible `Layanan karyawan` (`#legacyServices`) menu linking to existing v2 Attendance, personal/HR, documents, Payroll, and operational pages. `/dashboard/pegawai-enterprise` and its feature routes retain their behavior. Login/onboarding and v2 Home destinations are unchanged.

Only the legacy route adds `legacy_vertical_access`, using the existing effective
policy helper `_employee_v2_vertical_access` and dated Work Plan context. Enterprise
and Payroll access come from the shared Employee dashboard context. Unavailable
services render explanatory text without an active link. Destinations keep their
server guards; refreshing legacy recomputes availability. This menu does not call
the v2 aggregate API, add an endpoint, or create Employee/Attendance/Payroll facts.

Batch B adds the guarded read-only endpoint `/api/employee/legacy-state` for the
legacy page. It composes existing Attendance readiness, Assignment/Site timezone,
open overnight checkout resolution, compatibility read projection, and effective
vertical/communication capability. It does not assemble the Dashboard V2 aggregate,
create a writer, or change the Attendance-to-Payroll authority chain.

Legacy buttons stay disabled until that server state is available. The server owns
the current business date, active check-in/check-out action, allowed method, and
requirements; GPS/selfie/QR in the browser only provide capture evidence. A submitted
action uses the existing proof and writer routes with an idempotency key, then refreshes
the server state before updating the screen. An unknown network result keeps the key
for server reconciliation rather than blindly submitting again. When an overnight
checkout is closed, the adapter returns the live Site date for the next check-in view.

Guard Tour, Patroli Ops, and each communication surface are server-rendered and
runtime-gated by the same effective capability source; denied panels are hidden and
do not initialize or poll their feature endpoints. Leave keeps its existing owner and
routes, while the legacy history now exposes only server-provided draft submit/cancel
actions with duplicate-submit guards.

Employee V2 Attendance consumes the existing capability-gated Communication
Announcement read and acknowledgement endpoints for its header marquee and bell
inbox. It displays only the recipient-scoped active announcements returned by that
owner, records an acknowledgement through the same read endpoint, and does not create
an Attendance writer, notification table, or parallel Communication feed.

The floating legacy navbar respects `hidden` even when button CSS declares an
explicit display mode. Capability refresh hides/shows Guard Tour, Patroli Ops and
Communication buttons together with their panels, recalculates the swipe offset,
and returns focus to an available tab when the current feature is revoked.

Legacy Attendance also exposes Break In/Out when the canonical roster Work Plan
resolves an event-based Break Management policy. The read adapter includes the
shared break readiness decisions and current break state; buttons remain disabled
before check-in, after checkout, or when the requested break transition is blocked.
Actions use the existing break endpoints, proof and per-attempt idempotency keys.
Reload restores the server break state; confirmed results retire an uncertain
attempt key before a later workday. Daily history labels break events separately.
Shared break readiness also blocks a completed daily pair, matching the existing
unique daily action constraint of the compatibility writer rather than offering
a second cycle that would fail to persist.

Required task/client context follows the server readiness `requires` contract.
The legacy form sends `mobile_task_context`, `client_visit_context` and optional
`work_context` to the existing Attendance writers. Mandatory context is checked
before capture/submission and remains subject to backend validation. Context is
kept in the current page only; after reload the employee re-enters required text.
No V2 page, Mobile API contract, schedule owner, writer or schema is replaced.

Batch C completed local certification in the
[execution plan](../06-EXECUTION/active-roadmaps/employee-legacy-dashboard-unification.md).
It adds disposable proof that legacy and V2 expose the same shared check-in result,
that legacy rehydrates the server action after reload, that an initial state-fetch
failure keeps actions disabled until a successful reload, and that an active session
hides revoked vertical capability. Real GPS/camera/QR, native Android, and production
acceptance remain operator-owned UAT gates.

### Employee Capability admin builder (Phase 3)

`/dashboard/admin/employee-capabilities` is the HR Superadmin authoring surface for
the Employee Capability model and is presented as the Employee Capability parent tab
inside Work Rules, not as a separate HR Management sidebar child. On a cutover tenant,
the visible binder order is Shift (01), Break Time (02), Holiday (03), and Employee
Capability (04). Pilihan authoring yang ditampilkan adalah
Semua (`TENANT`), canonical Project/Site, Jabatan (`positions.id`), atau Employee;
scope `CLIENT` tetap dipertahankan sebagai compatibility contract backend tetapi tidak
ditawarkan pada builder Superadmin. Scope Jabatan berlaku bagi Employee dengan
Position canonical tersebut, berada di bawah override Employee, dan tidak menampilkan
field Employee ketika dipilih. Builder membaca effective projection dan menulis
revision-checked settings melalui `/api/admin/employee-capabilities/settings`. Tombol
pemuat status memakai label `Apply`; field lain tetap memakai label di atas input dan
toggle dikelompokkan menurut domain Attendance, Leave, dan Patrol.

Setiap simpanan canonical membuat set/revisi baru, bukan menimpa set canonical yang
sudah pernah berlaku. Apabila set baru beririsan dengan set lama pada scope yang sama
(termasuk yang `Berlaku sampai`-nya belum lewat atau set masa depan yang akan aktif
kembali), set lama ditutup pada hari sebelumnya—atau diarsipkan bila mulai pada/selepas
set baru—dan ditautkan dengan
`superseded_by_setting_id`. Builder menampilkan log simpan perubahan dari
`GET /api/admin/employee-capabilities/history`, dengan status set yang sedang berlaku,
terjadwal, berakhir, atau sudah digantikan. Nilai capability yang tidak dikirim pada
simpan revisi tetap disalin dari set sebelumnya; compatibility writer berbasis source
tetap mempertahankan ownership dan kontraknya sendiri.

Halaman global dan Project Workspace langsung menampilkan kontrol authoring tanpa
panel judul Employee Facility Builder maupun banner UAT/cutover/compatibility.
Panel scope memakai satu baris enam kolom: badge revision, Scope, Jabatan/Employee,
Berlaku mulai, Berlaku sampai, dan Apply. Badge dan Apply lebih sempit daripada field;
panel dapat digeser horizontal pada layar sempit. Filter Project dibatasi 437px
(maksimal selebar container). Field tidak menampilkan teks bantuan; tombol simpan
berlabel `Simpan` dengan teks putih.

Konteks authoring dipisahkan menjadi panel Project yang mandiri dan panel target
Jabatan/Employee. Tanpa target khusus, Project terpilih menghasilkan scope `SITE`,
sedangkan Project kosong menghasilkan `TENANT`. Panel Project memiliki boundary markup
sendiri agar dapat dilepas ketika builder dipakai dari Project Workspace. Jabatan tetap
tenant-wide sesuai kontrak `POSITION`; Project mempersempit pilihan Employee untuk
scope `EMPLOYEE`. Saat panel Project dilepas, konteks Site dapat diinjeksi melalui
`data-project-site-id` pada root builder tanpa membuat writer baru.

Project Workspace exposes the same builder at
`/dashboard/admin/projects/<site_id>/scheduling/employee-capabilities` as the third
Scheduling parent tab beside Roster and Work Rules. The Project selector panel is not
rendered there: canonical `sites.id` comes from the guarded URL context, Employee
options are server-filtered to that Site, and API requests carry `project_site_id` so
SITE/EMPLOYEE payloads cannot escape the selected Project. Scope Jabatan remains
tenant-wide by the existing `POSITION` contract and is labelled as such; no unsupported
Site+Position owner is invented.

This builder owns facility availability only. Attendance Policy, Leave Policy, and
Break Schedule remain regulation owners. Before cutover, compatibility screens and
writers remain available; after a tenant marker is active, legacy availability UI is
hidden and server enforcement follows Employee Capability. Tier-gated facilities
expose requested and effective states separately because package entitlement remains
the final boundary.

Phase 4 menambahkan observability khusus jalur konfigurasi ke `audit_logs`, laporan
deprecation fail-closed, rollback fingerprint tanpa PII, dan rehearsal savepoint yang
hanya boleh dijalankan pada database disposable. Endpoint Android Attendance,
check-in/out, dan response mobile tidak dimasukkan ke route telemetry synchronous.
Nol event lokal hanya merupakan kandidat zero-use; penghapusan legacy tetap dilarang
tanpa access-log eksternal dan keputusan cutover terpisah.


### Legacy functional parity (2026-09-15)

Legacy and V2 are alternative dashboard presentations for the same Employee services.
For the same account, shared service routes retain the same entitlement and permission
guards. Layout differences do not introduce a separate business process or data owner.

The native legacy Leave form uses `_leave_type_option_payload` from the effective
Leave Policy (annual, sick, permission, special, unpaid when enabled). It sends
`permission_type`, compatible base `type`, and `request_action=draft|submit` to the
existing Leave endpoint. Both buttons lock while submitting; history retains shared
submit/cancel actions. Backend policy and validation for the requested dates remain
authoritative; disabled types are not offered as unconditional options.

The legacy Work Plan details use the active Attendance readiness summary. Upcoming
schedule uses `_employee_dashboard_v2_schedule_rows` over canonical employee rosters.
The native report is loaded on demand with `report=1` and the same week/month/custom
report helper as V2, including IN/OUT, duration, risk, total hours and absence summary.
It retains the shared report's 45-row display limit. Dashboard shortcuts expose Leave,
schedule and report directly; applying filters restores the report panel.

Profile, document completeness, payroll, regularization and selfie services reuse
existing guarded detail pages. The common detail-page header includes an explicit
return link to legacy; V2 Home and login routing remain unchanged. Personal HR's
unconnected bank/address choices and placeholder features are not copied into legacy.

### Employee Capability full migration contract (Phase 5)

Full migration is tenant-scoped and recorded in `employee_capability_cutovers`.
Before the marker becomes active, runtime behavior remains compatible with the legacy
policy-derived availability projection. After cutover, Employee Capability becomes the
only availability authority and server enforcement is automatically active for that
tenant; the environment rollout switch is no longer required for the migrated tenant.

Migration backfills a tenant baseline and scoped values from Attendance Policy, Leave
Policy, and Break Schedule. It does not change or delete Attendance facts, Leave
requests, policy regulations, or break history. `employee_capability_attendance_rules`
retains Attendance regulations and `break_schedules` retains Break regulations.
`employee_capability_leave_rules` preserves pre-cutover Leave configuration/history.
Migrated Leave availability is resolved directly from Capability. Compatibility policy fields returned to web/mobile are
projected from Employee Capability, preserving the existing Android contract.

After a tenant cutover, the combined Policies/Leave Policy authoring surface is hidden
and its legacy URL redirects HR Superadmin to Employee Capability. Old admin and Client
Portal mutation endpoints reject requests after cutover, including when the temporary
write switch is restored. They return HTTP 409 `LEGACY_EMPLOYEE_POLICY_RETIRED`
(or the UAT freeze code when the global freeze is active). Facility availability is
authored exclusively from Employee Capability. Break Time, Shift, Holiday, and Employee
Capability remain grouped in Work Rules.

V2 and legacy method selection, Leave choices, Home facilities, full-page guards,
partial-page guards, and employee Patrol APIs consume the effective Capability decision.
Patrol additionally preserves the tenant's product entitlement. New dated Work Plan
snapshots project Capability into Attendance fields, including Auto Checkout; existing
event snapshots and approved Attendance-to-Payroll facts are not rewritten.

Physical storage migration is a separate, global maintenance step before starting this
code on an older database. `scripts/migrate_employee_capability_storage.py` copies all
rows from `attendance_policies`/`leave_policies` to the two canonical rule tables, preserving
IDs, schemas, indexes, extension columns and AUTOINCREMENT sequence values. No tenant
facility cutover marker is changed by this storage operation. Startup rejects an unmigrated
legacy store rather than creating empty replacements. Fresh databases create only the new
tables. The explicit migration verifies a matching backup and checksum, runs atomically,
and freezes old-table writers. `prepare-drop` verifies parity and database dependencies
and outputs guarded SQL; it never executes a deletion. See the
[maintenance runbook](../08-REFERENCE/employee-capability-storage-migration.md).

Apply is checksum- and backup-gated. The transaction fingerprints `attendance`,
`attendance_events`, and `attendance_calculations` before and after backfill and rolls
back on any difference. Conflicting Shift-specific availability blocks migration because
Employee Capability intentionally has no `shift_id` dimension.

Each tenant remains governed by its own `employee_capability_cutovers` marker.
The September 28 audit exposed V2 projection/guard gaps after the initial cutover;
local regression evidence and deployed/UAT status must be tracked separately.

### Reversible Policies / Leave Policy UAT freeze

`LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED=0` freezes the five admin Policies/Leave
Policy mutation endpoints and three Client Portal policy mutation endpoints.
Authorized POST requests return HTTP 409 with
`LEGACY_EMPLOYEE_POLICY_WRITES_DISABLED`; existing authentication, role, and CSRF
guards remain in force. Old open forms cannot save through these endpoints.
The Policies binder is hidden, its authoring URL redirects to Shift, and Client
Portal policy forms are replaced by a freeze notice. Employee Capability remains
writable without a freeze banner; Shift, Break Time, and Holiday remain usable.

The switch defaults to `1`; restoring it to `1` and recreating the application
container restores those endpoints only for tenants that have not cut over. It does not alter
policy records, regulation reads, Attendance/Leave facts, tenant cutover markers,
or entitlement gates. Tenant cutover is still required for Capability to be the
runtime availability authority. Internal schema/bootstrap repair and domain
regulation helpers are not disabled by this HTTP authoring freeze.

### Bulk Operations as an independent working method

Bulk Operations is an independent HRIS entry point alongside Global module pages and
Project Workspace. Its sidebar display label is `Matriks sheet`, and the workspace
header is `Matriks Sheet`; the underlying working method remains Bulk Operations. Its
sidebar entry is a child of Features alongside Calendar and Reports,
uses `active=bulk_operations`, and is absent from Employee and HR Management submenus.
List Employee retains its contextual shortcut with current filters. Project Workspace
must not embed Bulk or expose a contextual menu/tab/shortcut to it; the common application
sidebar still provides navigation between working methods. Bulk's optional Site filter
only limits the authorized Employee cohort through canonical Assignment.

Employee owns profile/identity/lifecycle data used by Bulk, while Assignment, Movement
and Roster retain their own command services. Navigation independence preserves current
Employee entitlement, role/view checks and each command's mutation permission. The
[Bulk contract and field readiness matrix](../06-EXECUTION/active-roadmaps/bulk-operations-workspace.md#current-field-readiness-and-expansion-boundary)
distinguish available editable fields, workflow inputs and expansion candidates. Moving
the menu does not make additional profile or transactional fields writable.

### Bulk Operations workspace — Employee Batch 1

`/dashboard/admin/bulk-operations` is a permission-aware orchestration workspace opened
from its Features submenu or the contextual List Employee shortcut. List Employee remains
the canonical directory and retains its existing display modes and actions. The Batch 1 workspace exposes Employee
only; Assignment, Position, Employment, Roster, Attendance, Timesheet, Overtime, and
Payroll are not generic editable domains.

The supported operation is `employee.uniform.update` over `shirt_size`, `pants_size`,
`jacket_size`, `shoe_size`, and `helmet_size`. Grid edits, multi-cell paste, fill-down,
selection, and discard live only in browser memory. Preview stores control/evidence but
does not write the Employee profile. Explicit `null` clears a permitted field; an absent
key leaves it unchanged.

Apply rechecks the actor, explicit tenant, signed 30-minute selection, current filter
scope, preview expiry, and a content fingerprint covering the complete additional
profile. The server loads the raw profile, merges only the permitted patch, and calls
`AdditionalInfoService.update_profile`, preserving physical values and restricted notes
without returning those values to the browser. At most 1,000 Employee IDs and 5,000
changed cells are accepted. All Employee writes, batch receipt, and PII-safe
`source=bulk_workspace` audit events commit atomically; stale data or any writer failure
prevents partial success. Workspace batch tables are orchestration evidence and do not
become a second Employee owner.

The current workspace uses a shared compact Employee matrix across all five domain
tabs. Checkbox and Employee name remain frozen horizontally on desktop and mobile;
NIP follows Employee in the column order and scrolls with the remaining context
columns. Every matrix cell is a single non-wrapping line, with content-sized columns,
36px rows, sticky headers, and local horizontal scrolling. Hold Shift and left-drag
to pan horizontally, or Ctrl and left-drag to pan vertically. The `grabbing` cursor
appears only while either drag gesture is active. Department and Position labels are read-only projections from the existing
Employee directory, alongside its effective Assignment label. No placement is read
from legacy Employee Site fields.
The first column header contains two checkboxes separated by `|`: left selects the
current page, right selects all filtered Employees across pages. Accessible labels
and tooltips distinguish their scope; these controls are not duplicated above the table.

The matrix uses [Side Filter Panel V1](../08-REFERENCE/ui-ux/SIDE_FILTER_PANEL_V1.md)
(`ui.side-filter-panel.v1.bulk-operations`), with search beside an icon-only filter
trigger. Status, Site, Department, Position, and ordering controls share a compact,
scrollable panel: left of the trigger on desktop, below it on mobile. Page scrolling
preserves panel height and field spacing; opening or viewport resize adapts its height.
Panel edits and Reset remain local until Apply; Reset also clears inherited filters without closing
the panel or discarding staged Employee edits. Apply preserves the existing confirmation
before discarding unsaved Employee changes. Search uses the applied filter scope and
does not submit pending panel edits. Applied filters appear as removable scope chips
and persist in the URL for reload; removing a scope chip still applies immediately.
Pagination offers 25/50/100 rows. Selection remains visible while configuring Assignment, Position,
Employment/Status, or Roster; only the active command panel appears. Uniform editing
controls and columns appear only on the Employee tab.

Deselection discards that Employee's staged patch after confirmation. All-filtered
selection captures the checkbox value before resetting local state. A staged fill
over all filtered Employees remains a bulk command: individual inputs become read-only
until it is discarded, preventing silent loss of off-page edits. Multi-cell paste is
atomic in browser staging and rejects ranges that exceed the current page, editable
columns, or 50 characters per cell. Unsaved patches retain their original row version
across pagination, allowing the server to detect concurrent changes. Domain commands
require pending uniform edits to be applied or discarded first. Preview/apply guard
against duplicate clicks and retain the same idempotency key when retrying a lost
response. Loading failure disables selection until refresh succeeds; interrupted older
loads cannot overwrite a newer filter response.

### Bulk Operations workspace — Outsourcing Operations Batch 2

The same workspace now exposes contextual Assignment, Position, and Employment/Status
commands over the frozen Employee selection. These domains remain locked command forms;
they are not added to the generic Employee spreadsheet field whitelist.

Assignment preview validates Employee readiness, exact tenant, Client-to-Site ownership,
active Position references, effective dates, existing active or scheduled Assignment,
and a content fingerprint over the Employee, Assignment timeline, Site, and Position.
Apply is limited to 100 Employee per logical command, rechecks the fingerprint and runs
all creates or replacements through `AssignmentService` in one caller-owned transaction.
Replacement closes the applicable active period, retains ended rows and their historical
labels, creates a new canonical `assignments.employee_id` + `assignments.site_id` row,
and lets the existing Position coordinator synchronize current Employment. Additive
`assignment_bulk_*` tables contain preview, idempotency, row outcome, and receipt evidence
only; they do not project current placement.

Position and Employment/Status commands reuse `EmployeeBulkMovementCoordinator` with
`source=bulk_workspace`. Position accepts active same-tenant `positions.id`, validates
its Department relation when provided, and creates individual Movement `DRAFT` records
atomically for operational Employee. Draft Employee correction remains the existing
List Employee inline flow. Employment/Status supports only the Movement-owned active
status set; Employee Exit, blacklist, initial activation, Archive, Rehire, Submit,
Approval, effective-date Apply, and account provisioning remain their dedicated flows.
Creating these drafts does not change current Employment, Assignment, Attendance, or
Payroll state.
