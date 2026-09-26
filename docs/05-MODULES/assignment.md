---
title: Assignment and Deployment
document_type: canonical
status: ACTIVE
module: assignment
owner: assignment
last_verified: 2026-09-22
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/superseded-audits/assignment/ASSIGNMENT_DEPLOYMENT_CURRENT_STATE_AUDIT.md
  - docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md
code_references:
  - services/assignment.py
  - services/assignment_bulk.py
  - services/assignment_identity_migration.py
  - services/employee/readiness.py
  - tests/test_assignment_employee_readiness_phase_a.py
  - tests/test_employee_readiness_phase_b.py
  - tests/test_assignment_identity_phase_c.py
  - tests/test_assignment_ui_phase_d.py
  - tests/test_assignment_phase_f_regression.py
  - tests/test_assignment_phase_f_browser_e2e.py
  - tests/test_bulk_operations_workspace_batch2.py
  - tests/test_assignment_data_quality_report.py
  - tests/test_employee_dashboard_v2.py
  - tests/test_employee_account_phase_k.py
  - tests/test_admin_employee_v2_connectivity.py
---

# Assignment and Deployment

Assignment owns tenant-scoped, dated deployment of an employee to client/site/project/operational context, including readiness and history. `services/assignment.py` contains the active repository/service boundary; `assignments` and `pending_employee_assignments` are the current persistence surfaces.

For this operational placement only, `Site = Branch = Project`. `assignments.site_id`
is the canonical location identity; any `branch_id`, `project`, or `placement` value
is a display/compatibility alias of the same Site and cannot select a second location.
Client remains separate. Legacy branch/project master IDs are not interchangeable with
`sites.id` and are retained only for compatibility until a separately approved data
migration. This does not alter Organization Structure `BRANCH` or Work Information
project/division fields.

HR Management exposes `Assignment` as a permission-aware sidebar child. Its landing
route defaults to the Assignment workspace with the create form first. Within that
workspace, `Assignment` and `PKWT` are parent binder tabs. This is a UI/navigation
grouping only: PKWT remains a separate contract domain, service, permission set,
persistence model, and audit boundary.

Employee owns identity/lifecycle and Organization owns structure. Movement may initiate assignment effects but does not replace the canonical assignment record. Work-plan and Attendance consumers must resolve through the governed assignment/roster contract.

Employee List filters operational placement through the current, tenant-scoped Assignment
record—not the legacy `employees.site_id` field. Its `Assignment` filter exposes only
effective `ACTIVE` assignments and preserves the selected assignment across search,
pagination, and export.

Core software status is `FUNCTIONAL` after the 2026-09-09 certification. Phase A–F,
non-disposable Phase C cutover, recovery backup, deployment, and target HTTP/database
smoke are complete. Further operator acceptance and unrelated historical
Employee-child foreign-key debt remain separate concerns.

Selector Tambah Assignment hanya menampilkan Employee yang memenuhi readiness dan belum
memiliki Assignment `ACTIVE` yang masih berlaku atau terjadwal. Validasi yang sama
diulang saat submit untuk menutup stale form/race. Assignment `ENDED` atau `ARCHIVED`
tetap menjadi history dan tidak mengunci Employee dari Assignment baru.

Kelengkapan profil minimum 3 dari 6 section bukan blocker Assignment. Employee yang
sudah aktif tetap dapat di-Assignment bila seluruh field kritis valid, tidak memiliki
Assignment aktif/terjadwal, dan target Site valid. Kelengkapan profil tetap menjadi
indikator readiness/aktivasi Employee yang perlu ditindaklanjuti, bukan alasan untuk
menolak Assignment. Tombol `!` pada form Tambah Assignment membuka syarat, ketentuan,
dan catatan ini untuk operator.

Panel KPI Create Assignment menampilkan total Employee unik yang tidak tersedia,
serta jumlah per alasan canonical: status Employee belum memenuhi syarat, field utama
belum valid, dan Assignment aktif/terjadwal yang sudah ada. Kategori dapat tumpang
tindih; setiap Employee dihitung sekali per kategori.
KPI mengikuti scope kandidat pengguna, tetap terlihat saat nol, dan menyediakan detail
Employee beserta alasan validasinya. Daftar detail hanya menampilkan Employee dengan
`assignment_eligible=false`; Employee yang eligible tetapi sudah memiliki Assignment
aktif/terjadwal tidak masuk daftar detail. Status akun login bukan blocker Assignment.

Form Tambah Assignment menerima pemilihan bulk Employee dengan checkbox, pilih semua,
dan jumlah pilihan. Site, jabatan, dan periode menjadi satu konteks yang
diterapkan ke setiap Employee terpilih sebagai record Assignment individual. Backend
mendeduplikasi Employee ID lalu mengulang tenant scope dan readiness/availability guard
untuk seluruh pilihan di dalam satu transaksi `BEGIN IMMEDIATE`; satu kegagalan
membatalkan seluruh batch sehingga Assignment parsial tidak terbentuk. Endpoint masih
menerima satu `employee_id` sebagai compatibility input, tetapi form canonical mengirim
`employee_ids`.

Bulk Operations menyediakan entry point kedua untuk create atau replacement Assignment
dengan preview wajib. Selection tetap Employee-owned dan ditandatangani; command membawa
Client, canonical `site_id`, optional `position_id`, serta tanggal efektif. Backend
menurunkan Client authoritative dari Site dan menolak pasangan Client/Site yang tidak
cocok, Site atau Position inactive/cross-tenant, Employee yang belum assignment-eligible,
serta create biasa ketika Assignment aktif/terjadwal masih ada. Operator harus memilih
replacement secara eksplisit untuk menutup periode yang relevan dan membuat row baru.

`AssignmentBulkOperationsCoordinator` menyimpan control/receipt pada tabel additive
`assignment_bulk_*`, lalu tetap memanggil `AssignmentService` untuk setiap row dalam
satu transaksi. Apply memverifikasi ulang Employee, seluruh timeline Assignment, Site,
Position, preview expiry, actor, tenant, digest, dan idempotency key. Satu writer failure
membatalkan seluruh batch. Ended Assignment dan label historisnya tidak disinkronkan ulang;
Assignment baru serta current Employment memakai coordinator Position yang sudah ada.

Form Add/Update Employee juga menjadi entry point ringkas ke owner yang sama. Field
UI `Assignment` mengirim `assignment_site_id` lalu membuat atau mengganti Assignment
aktif melalui `AssignmentService`; hasilnya bukan sekadar teks pada Employee dan
langsung terbaca di Master Assignment. `site_id` pada request Employee masih diterima
sebagai compatibility alias. Field `Divisi Project`
(`employee_employments.project_or_division_name`) tetap Work Information/import yang
terpisah, tidak dipakai untuk melakukan lookup atau inferensi Assignment meskipun
nilainya sama dengan nama Site/Project.

Status pada form Create Assignment dikirim sebagai hidden input dengan nilai
`ACTIVE`, sehingga operator tidak perlu memilih status saat membuat penempatan.
Pilihan `ACTIVE` dan `ENDED` tetap tersedia pada form Edit Assignment.

Setiap baris selector bulk menampilkan nama Employee di kiri, serta `Divisi Project`
dari Work Information (`employee_employments.project_or_division_name`) dan tanggal
gabung (`employee_employments.join_date`) di kanan. Tanggal ditampilkan DD-MM-YYYY;
nilai yang belum tersedia ditampilkan `-`. NIP,
persentase readiness, employment status, dan status akun tidak dirender pada baris
selector; atribut tersebut tetap menjadi input backend untuk eligibility dan guard saat
submit.

Field Jabatan pada Create dan Edit Assignment bersifat opsional. Jika dipilih, form
mengirim `position_id`; backend tidak mempercayai label browser dan menolak Position
inactive/archived/cross-tenant. Jika dikosongkan pada bulk Create, setiap Assignment
mengambil Position canonical Employee masing-masing; Employee tanpa Position tetap
dapat dibuatkan Assignment tanpa menulis nilai kosong ke source of truth. Jika
dikosongkan pada Edit, Position current dipertahankan dan tidak ditimpa. `positions.id`
tetap identity tunggal untuk Employee Employment dan Assignment aktif. Write dengan
Position eksplisit menyinkronkan kedua referensi secara atomic, sedangkan
`assignments.job_title` tetap label kompatibilitas dan Assignment berakhir
mempertahankan label historisnya.

Tanggal mulai penempatan pada Create dan Edit Assignment bersifat opsional. Create
tanpa tanggal memakai `employee_employments.join_date` canonical untuk setiap Employee,
sehingga satu bulk batch dapat menghasilkan tanggal mulai berbeda. Seluruh batch gagal
secara atomic bila salah satu Employee belum mempunyai tanggal gabung. Edit tanpa
tanggal mempertahankan tanggal mulai Assignment saat Employee tidak berubah; jika
Employee diganti, fallback memakai tanggal gabung Employee baru. Tanggal selesai tetap
opsional dan kontraknya tidak berubah.

Edit Assignment yang mengubah Employee, Site, atau tanggal mulai membuat record
Assignment pengganti untuk menjaga history. Penutupan record lama dan pembuatan record
baru berlangsung dalam satu transaksi; kegagalan validasi mengembalikan record lama
dan ditampilkan sebagai business error, bukan HTTP 500. Replacement dengan tanggal
mulai yang sama diperbolehkan karena record lama sudah berstatus `ENDED` di dalam
transaksi sebelum overlap guard mengevaluasi record baru.

Tab Daftar Assignment memakai filter server-side tenant-safe.
Default scope `Semua` menampilkan seluruh status Assignment dalam tenant/scope akses
pengguna tanpa filter periode, dengan 10 item per halaman. Navigasi Sebelumnya/Berikutnya
mempertahankan filter; Apply dan Reset kembali ke halaman pertama. Urutan terbaru
memakai `created_at DESC, id DESC` agar pagination deterministik.

Scope `Client` mewajibkan
Client dan mengunci Site sehingga seluruh Assignment pada site milik Client tersebut
ditampilkan. Scope `Site` mewajibkan Client terlebih dahulu, lalu hanya menerima Site
yang benar-benar dimiliki Client terpilih. Filter periode Tanggal, Bulan, dan Tahun
memakai overlap periode efektif `start_date` sampai `end_date`, bukan `created_at`;
Assignment tanpa `end_date` diperlakukan masih terbuka untuk evaluasi periode.

Employee Readiness Phase A–B, canonical identity Phase C, Employee-owned UI/API
Phase D, downstream convergence Phase E, serta regression/local UAT Phase F selesai lokal pada
2026-08-24. Audit awal menemukan Employee dapat terlihat `active` melalui Employment
tetapi tetap tidak muncul di Assignment karena selector dan create contract saat itu
masih User-owned. Contract canonical sekarang membekukan
Draft/ineligible exclusion, profile completeness v1 enam section sebagai indikator
readiness, critical-field hard gate, explicit activation tanpa provisioning, `employee_id`
sebagai Assignment identity canonical, serta account User sebagai compatibility
relation terpisah. Phase B telah membuat readiness runtime, aksi aktivasi atomic,
history, concurrency guard, dan UI blocker tanpa User/Assignment side effect. Phase C
membuat service/repository Employee-first, menyediakan tenant-safe migration runner,
merehearse `employee_id` mandatory/`employee_user_id` optional, serta membekukan
pending bridge retirement metrics tanpa mutation non-disposable. Phase D mengganti
selector/form/create/update/list/reload menjadi Employee ID contract, menampilkan
readiness serta corrective reasons, dan mempertahankan Employee tanpa User tanpa
provisioning otomatis. Phase E menghapus fallback email PKWT, membekukan containment
periode, mengubah Organization/Approval Routing/Attendance/Work Plan consumer menjadi
Employee-first, dan membuktikan Timesheet/Overtime/Payroll tetap memakai authority
chain ADR-005. Phase F kemudian membuktikan Draft 100% tetap tersembunyi,
activation muncul setelah hard reload, Employee dengan/tanpa User tidak duplicate,
concurrent activation tetap single-transition, serta Import Review -> Draft ->
activation -> Assignment handoff. Final combined gate adalah 122 passed, 0 failed,
0 skipped. Cutover database non-disposable dan deployment tetap operasi terpisah.
Evidence:
[Phase A](../08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_A.md),
[Phase B](../08-REFERENCE/assignment/ASSIGNMENT_EMPLOYEE_READINESS_PHASE_B.md), dan
[Phase C](../08-REFERENCE/assignment/ASSIGNMENT_IDENTITY_PHASE_C.md), serta
[Phase D](../08-REFERENCE/assignment/ASSIGNMENT_UI_PHASE_D.md), dan
[Phase E](../08-REFERENCE/assignment/ASSIGNMENT_DOWNSTREAM_PHASE_E.md), dan
[Phase F](../08-REFERENCE/assignment/ASSIGNMENT_PHASE_F_COMPLETION.md).

Employee Dashboard V2 convergence on 2026-08-29 closes the Employee-first account
boundary after assisted provisioning. Active Assignment lookup first accepts the
canonical link from `employee_account_provisionings.user_id` to `employee_id`, then
reads `assignments.employee_id`; direct `employee_user_id` remains a compatibility
path only when that User has no canonical provisioning relation. The resolver enforces
tenant equality, does not use email as identity, and does not back-write
`employee_user_id` into Assignment history. Production Phase C activated this schema
on 2026-08-29 with 35 unchanged Assignment rows, zero blocker, zero Assignment FK
violation, and the exact pre-existing 878-violation Employee-child baseline preserved.
Evidence: [production cutover](../07-EVIDENCE/migration-verification/20260829-assignment-identity-phase-c-production-cutover.md).

The 2026-08-30 cross-dashboard closure also enforces effective dates in the active
Assignment resolver: an `ACTIVE` row is not current before `start_date` or after
`end_date`, and the resolver no longer returns the first future/expired row as a
fallback. A real Admin Assignment Edit now has two-session Chromium proof that its
persisted job title reaches Employee V2 after a cache-disabled hard reload. See the
[local closure and operator UAT](../07-EVIDENCE/regression-reports/20260830-admin-employee-v2-cross-dashboard-local-uat.md).

### Project-scoped entrypoint

`/dashboard/admin/projects/<site_id>/assignments` reuses the canonical Assignment
form and create/update/end/archive handlers. The Site is fixed by validated URL
context; list filters and pagination cannot broaden it. Project actions carry a
validated `project_site_id`, reject resource/target Site mismatches, and return to
that Project on success or validation errors. Employee candidate eligibility,
bulk atomicity, Position synchronization, and dated ownership remain unchanged.
The global Assignment entrypoint remains available. This local entrypoint does
not make Project Workspace a canonical domain owner.

Project Workspace Assignment memakai visual shell Project yang sama dengan modul
operasional lain: header konteks, panel form dengan field seragam, kartu readiness,
toolbar filter, dan tabel dalam container horizontal. Project mengunci `site_id`
sehingga selector Site tidak dirender pada entry point ini; perubahan ini hanya
menata presentasi dan tidak mengubah Assignment service, scope, atau endpoint.


## Payroll diagnostic list context

Assignment list accepts an optional canonical `employee_id` and `date_mode=range`
with explicit `period_start`/`period_end`. These narrow the existing actor/tenant/
Client/Site query before pagination. Invalid new context parameters return 400.
Pagination and filter submission retain the Employee; Reset explicitly clears the
context. The Create form is independent of list context. Payroll navigation does
not write Assignment, infer current placement, or introduce another Site identity.
