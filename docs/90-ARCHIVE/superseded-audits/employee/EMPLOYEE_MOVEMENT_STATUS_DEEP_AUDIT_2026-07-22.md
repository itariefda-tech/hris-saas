---
title: "Employee Movement & Status Deep Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Movement & Status Deep Audit

Tanggal audit: 22 Juli 2026  
Scope: Movement, Employment Status Change, Blacklist, dan Rehire  
Metode: penelusuran route, template, JavaScript, service, schema, permission, downstream integration, dan test khusus modul.

## Ringkasan

Route utama Movement dan Rehire tersedia dan service yang digunakan adalah implementasi nyata. Meskipun demikian, modul belum aman dianggap production-ready karena masih terdapat transaction-state loss, lifecycle status yang tidak konsisten, hubungan Movement Type dan field yang terlalu bebas, master organization yang dilewati UI, serta hook Rehire yang baru mencatat permintaan tanpa menjalankan integrasi downstream.

Baseline test saat audit: 23 lulus dan 1 gagal. Kegagalan berada pada kontrak Assignment lama yang masih mengharapkan `shift_id`, sedangkan Assignment/Service terbaru sudah memindahkan kepemilikan shift ke Roster.

## Temuan dan Prioritas

### P0 — Workflow failure tidak persisten

- Apply Movement dan Rehire memakai savepoint untuk menggulung perubahan bisnis.
- Setelah rollback savepoint, service menyimpan `request_status=FAILED` dan `apply_error`, lalu melempar exception.
- Wrapper HTTP sebelumnya menjalankan rollback penuh, sehingga status `FAILED` ikut hilang.
- Dampak: request dapat tetap terlihat `APPROVED`/`SCHEDULED` dan alasan kegagalan tidak tersimpan.

Status: **selesai pada Tahap 1**. Wrapper Apply Movement dan Rehire kini mempertahankan failure state setelah service menggulung perubahan bisnis ke savepoint. Regresi HTTP Movement membuktikan current employment tidak tertimpa, sementara `FAILED`, `apply_error`, dan `applied_at` tersimpan dengan benar.

### P1 — Lifecycle status berhenti kerja tidak konsisten

- `blacklisted` menonaktifkan root Employee, account, assignment, employment period, dan eligibility rehire.
- `inactive`, `resigned`, `terminated`, dan `retired` hanya mengubah current employment.
- Pegawai dapat berstatus berhenti tetapi masih mempunyai account atau assignment aktif.

Status: **selesai pada Tahap 2**. Kelima status menutup Employee root, account, assignment aktif, dan employment period dalam transaksi Apply yang sama. Rehire eligibility tetap tersedia untuk `inactive`, `resigned`, `terminated`, dan `retired`, sedangkan `blacklisted` selalu diblokir.

### P1 — Blacklist mempunyai dua jalur berbeda

- Blacklist melalui Movement menjalankan downstream controls.
- Blacklist melalui create/edit Employee dapat hanya menyimpan status tanpa downstream controls.
- Belum tersedia workflow unblocking yang mengaktifkan kembali root/account atau menentukan ulang eligibility.

Status: **selesai pada Tahap 2**. Direct Employment API menolak transition masuk/keluar status terminal. Form create/edit dan Employee Detail tidak lagi menawarkan perubahan terminal langsung. Route toggle legacy dikembalikan sebagai `410 Gone`. Blacklist release hanya mengizinkan `blacklisted → inactive`, membuka eligibility, dan tidak mengaktifkan root/account/assignment; aktivasi wajib melalui Rehire.

### P1 — Movement Type tidak membatasi field

- Semua movement memakai kumpulan field umum.
- Kombinasi tidak logis dapat dibuat, misalnya Promotion dengan field blacklist atau Contract Extension dengan field department.
- Validasi domain banyak ditunda sampai Apply.

Status: **selesai pada Tahap 3**. Semantic matrix backend membatasi field per Movement Type dan divalidasi kembali pada Create, Update Draft, Submit, serta Apply sebagai defense-in-depth. UI hanya menampilkan field yang relevan dengan Movement Type terpilih.

### P1 — Organization dan Assignment tidak tersambung penuh dari UI

- UI memakai `position_name`, `department_name`, dan `job_level_name` berupa teks bebas.
- Backend sebenarnya mendukung master ID dan stale-reference guard.
- Mutation/Rotation tidak dapat mengirim `assignment_payload` dari form Movement.
- Perubahan label dapat tidak sinkron dengan master position/department dan penempatan operasional.

Status: **selesai pada Tahap 4**. Form Movement memakai master ID untuk Department, Position, dan Job Level, dengan data aktif yang dibatasi tenant. Backend mengisi nama display/current state dari master ID yang sama. Mutation/Rotation menyediakan Client → Site dan menerapkan placement melalui AssignmentService sebagai assignment period baru.

### P1 — Contract Extension hanya satu field

- Schema request mendukung banyak item.
- Form Movement hanya mengirim satu item.
- Renewal yang membutuhkan nomor, tanggal awal/akhir, tipe, dan status dapat menjadi kontrak parsial.

Status: **selesai pada Tahap 3**. Contract Extension menggunakan form multi-field dan menghasilkan beberapa request item dalam satu workflow. `contract_end_date` wajib, sementara nomor, tipe, status, tanggal awal, dan catatan dapat dikirim bersama.

### P2 — Rehire hooks masih placeholder

- Payroll, benefit, leave, BPJS, dan tax hanya menghasilkan `pending_manual_setup`.
- Account reactivation hanya menghasilkan `pending_policy_review`.
- Tidak ada downstream service yang dijalankan untuk komponen tersebut.

Status: **selesai pada Tahap 5**. Label hook semu dihapus dari UI. Backend menolak payload Payroll, Benefit, Leave, BPJS, dan Tax dengan arahan memakai flow onboarding canonical setelah Rehire applied. Kebijakan account sekarang eksplisit: tetap nonaktif atau direaktivasi secara atomik saat Apply.

### P2 — Assignment Hook Rehire adalah input teknis/raw

- UI meminta format `site_id=1, shift_id=2, work_mode=onsite`.
- `shift_id` dibuang oleh service dan work mode seharusnya mengikuti ownership Roster.
- Payload tanpa site dapat diabaikan dan hanya menjadi status pending.

Status: **selesai pada Tahap 5**. Input raw diganti selector Client → Site. Payload hanya membawa `site_id`; backend menolak shift dan work mode serta mengarahkan pengelolaannya ke Employee Roster.

### P2 — Permission terlalu umum

- Create, submit, approve, reject, cancel, dan apply dapat melewati `manage_employees_actions`.
- Permission khusus tersedia di service, tetapi permission generik mengurangi separation of duties.
- Owner dan HR Superadmin dapat self-approve.

Status: **selesai pada Tahap 6**. Requester, Approver, dan Applier memakai permission berbeda (`employee_movement.create`, `.approve`, dan `.apply`) pada route sekaligus service. `manage_employees_actions` tidak lagi menjadi izin workflow. Self-approval ditolak untuk role operasional; Owner dan HR Superadmin dipertahankan sebagai emergency override yang tercatat audit.

### P2 — UI controller berlapis

- Create Movement mempunyai CSS `:target`, inline fallback, direct event listener, dan delegated listener.
- Rehire error hanya ditampilkan pada message halaman, bukan di modal.
- Create berhasil tidak menambah row list sampai halaman direfresh.

Status: **selesai pada Tahap 6**. Capability pengguna dikirim ke UI sehingga tombol Request, Approve, Apply, dan Cancel hanya tampil sesuai permission. Error Create Rehire tampil di modal, modal tetap terbuka, dan field penyebab diberi `aria-invalid` serta difokuskan. Modal Movement kini hanya memiliki satu controller JavaScript; jalur CSS `:target`, inline fallback, dan direct listener duplikat telah dihapus. Row Movement/Rehire dan total list disinkronkan setelah mutation tanpa refresh.

### P2 — Contract drift Assignment/Roster

- Test Phase 6 masih membaca `assignments.shift_id`.
- Service terbaru menghapus `shift_id/default_shift_id` dari payload Assignment.
- Baseline test gagal dengan `sqlite3.OperationalError: no such column: shift_id`.

Status: **selesai pada Tahap 5/6**. Test Rehire tidak lagi membaca `assignments.shift_id`; payload dan assertion hanya memeriksa placement Site. Ownership Shift/Work Mode tetap berada pada Employee Roster dan seluruh regression terkait lulus.

## Roadmap Implementasi Bertahap

1. **Tahap 1 — Transaction integrity**
   - [x] Pertahankan `FAILED` dan `apply_error` saat Apply HTTP gagal.
   - [x] Pastikan perubahan employment/contract/assignment yang gagal tetap rollback.
   - [x] Tambahkan regresi test HTTP.
2. **Tahap 2 — Employment status lifecycle**
   - [x] Definisikan transition matrix untuk active, inactive, resigned, terminated, retired, dan blacklisted.
   - [x] Sinkronkan Employee root, employment period, account, assignment, dan rehire eligibility secara atomik.
   - [x] Tentukan workflow unblock blacklist terpisah.
3. **Tahap 3 — Movement semantic contract**
   - [x] Buat matrix Movement Type ke field wajib/diizinkan.
   - [x] Validasi saat Create/Update/Submit, bukan menunggu Apply.
   - [x] Dukung multi-item untuk Contract Extension.
4. **Tahap 4 — Organization dan placement integration**
   - [x] Gunakan master Position, Department, Job Level, Client, dan Site pada form Movement.
   - [x] Sambungkan Mutation/Rotation ke AssignmentService sebagai assignment period baru.
   - [x] Sinkronkan ID dan nama organization current state dari referensi master.
   - [x] Pertahankan Roster sebagai source of truth shift/work mode.
5. **Tahap 5 — Rehire hardening**
   - [x] Ganti raw assignment hook dengan selector Client/Site terstruktur.
   - [x] Hapus label integrasi Payroll/Benefit/Leave/BPJS/Tax yang belum nyata dan tolak payload legacy.
   - [x] Terapkan policy account reactivation yang eksplisit dan atomik pada Apply.
   - [x] Gunakan organization master ID dan tolak nama teks bebas.
   - [x] Bersihkan shift/work mode dari Rehire dan pertahankan ownership Employee Roster.
6. **Tahap 6 — RBAC, UI, dan regression**
   - [x] Pisahkan permission requester/approver/applier pada route dan service.
   - [x] Batasi visibilitas tombol aksi berdasarkan capability pengguna.
   - [x] Tampilkan error Rehire langsung di modal dan fokuskan field penyebab.
   - [x] Selesaikan contract drift test Assignment/Roster.
   - [x] Sederhanakan controller Movement dan sinkronkan row list tanpa refresh.

## Definition of Done

- Tidak ada request gagal yang kehilangan `FAILED/apply_error`.
- Semua status employment mempunyai downstream behavior yang eksplisit dan teruji.
- Tidak ada jalur langsung yang menghasilkan status sama dengan side effect berbeda.
- Movement Type tidak dapat dipasangkan dengan field yang tidak relevan.
- Organization/Assignment memakai master dan service canonical.
- Tidak ada field UI yang berlabel integrasi bila hanya berupa mock/manual marker.
- Semua test Movement, Rehire, Blacklist, Assignment, dan Roster lulus.

## Catatan Implementasi

Perubahan harus dilakukan per tahap dan berhenti pada checkpoint verifikasi. Tahap berikutnya dimulai setelah test tahap aktif lulus dan dampak lintas domain telah diperiksa.

## Tahap 2 — Transition Matrix Terimplementasi

| Current | Target | Jalur | Root/Account/Assignment | Rehire Eligibility |
|---|---|---|---|---|
| Active-like | inactive | Movement | Ditutup | Ya |
| Active-like | resigned | Movement/Resignation | Ditutup | Ya |
| Active-like | terminated | Movement | Ditutup | Ya |
| Active-like | retired | Movement | Ditutup | Ya |
| Active-like | blacklisted | Movement | Ditutup | Tidak |
| blacklisted | inactive | Movement review | Tetap tertutup | Dibuka untuk proses Rehire |
| blacklisted | active-like | Ditolak | Tetap tertutup | Tidak |
| Exit status | active-like | Ditolak | Tetap tertutup | Wajib melalui Rehire |

`active-like` mencakup `active`, `probation`, `contract`, `permanent`, dan `suspended`. Direct edit hanya dapat mengubah data employment non-lifecycle atau status active-like. Status keluar harus menggunakan workflow agar seluruh downstream state berubah secara atomik dan tercatat.

## Tahap 3 — Semantic Matrix Terimplementasi

| Movement Type | Field yang diizinkan | Field wajib |
|---|---|---|
| Promotion | Position, Job Level, Grade, reporting/supervisor/manager | Minimal satu item |
| Demotion | Position, Job Level, Grade, reporting/supervisor/manager | Minimal satu item |
| Mutation | Department/Organization Unit, Position, Project/Division, Work Location, reporting/supervisor/manager | Minimal satu item |
| Rotation | Department/Organization Unit, Position, Project/Division, Work Location, reporting/supervisor/manager | Minimal satu item |
| Employment Status Change | Employment Status, Last Working Date, Exit Reason | Employment Status |
| Contract Extension | Contract Number, Type, Status, Start Date, End Date, Notes | Contract End Date |

Payload dengan field di luar matrix ditolak sebelum draft tersimpan. Draft lama atau data yang dimodifikasi di database juga divalidasi ulang ketika Submit dan Apply.

## Tahap 4 — Organization & Placement Integration

- Selector Department mengirim `department_id`; service sekaligus menyimpan `organization_unit_id` dan `department_name` dari master yang sama.
- Selector Position mengirim `position_id`; service mengambil `position_name` dari master.
- Selector Job Level mengirim `job_level_id`; service mengambil `job_level_name` dari master.
- Master yang tidak aktif, terhapus, tidak ditemukan, atau berasal dari tenant lain ditolak backend.
- Mutation/Rotation memilih Client lalu Site. Payload Movement hanya membawa `assignment_payload.site_id`.
- Apply membuat assignment period baru pada effective date. AssignmentService menutup assignment aktif sebelumnya sehari sebelum effective date sehingga histori placement tidak hilang.
- Root Employee `client_id`, `site_id`, dan `branch_id` disinkronkan setelah Assignment berhasil.
- Movement menolak `shift_id`, `default_shift_id`, `work_mode`, `default_work_mode`, dan `work_mode_policy_id`. Seluruh field jadwal tersebut tetap menjadi tanggung jawab Employee Roster.

## Tahap 5 — Rehire Hardening

- Organization Rehire memakai `department_id`, `position_id`, dan `job_level_id` yang divalidasi terhadap master aktif milik tenant. Nama teks bebas ditolak; nama snapshot selalu diturunkan dari master.
- Placement memakai selector Client → Site. Client membatasi pilihan Site di UI, sedangkan backend menerima `assignment_payload.site_id` dan AssignmentService menurunkan Client/Branch canonical dari Site tersebut.
- Rehire selalu membuat assignment period baru. Shift, default shift, work mode, dan work mode policy tidak diterima karena tetap dimiliki Employee Roster.
- Kebijakan account wajib eksplisit: `KEEP_DISABLED` sebagai default aman, atau `REACTIVATE_ON_APPLY`. Reaktivasi dilakukan hanya di dalam transaksi Apply setelah approval, bukan ketika draft dibuat atau disubmit.
- Jika account Employee tidak ditemukan, pilihan reaktivasi menggagalkan Apply dan seluruh perubahan Rehire di-rollback secara atomik.
- Label Payroll/Benefit/Leave/BPJS/Tax dihapus karena sebelumnya hanya menghasilkan status manual semu. Payload lama untuk hook tersebut ditolak dan diarahkan ke onboarding modul canonical setelah Rehire berhasil diterapkan.
- Status Apply menyimpan snapshot Assignment dan Account aktual sehingga UI tidak lagi menyajikan status integrasi palsu.

## Tahap 6 — RBAC, UI, dan Regression

- Requester menggunakan `employee_movement.create` untuk Create, Update Draft, dan Submit Movement/Rehire.
- Approver menggunakan `employee_movement.approve` untuk Approve dan Reject.
- Applier menggunakan `employee_movement.apply` untuk Apply dan Retry Apply.
- Cancel dapat dilakukan requester atau pemegang `employee_movement.cancel`; request final tetap tidak dapat dibatalkan.
- Route guard dan service guard memakai permission workflow yang sama. Permission generik `manage_employees_actions` saja tidak cukup untuk menjalankan workflow.
- Requester operasional tidak dapat menyetujui request sendiri. Owner dan HR Superadmin tetap memiliki emergency override untuk scheduler/operasi darurat dan seluruh aksinya masuk audit.
- UI membaca capability server dan menyembunyikan tombol yang tidak dapat dijalankan pengguna.
- Validasi Create Rehire ditampilkan di dalam modal. Detail `field` dari backend dipetakan ke input UI, diberi status invalid, difokuskan, dan modal tidak ditutup.
- Regression khusus memastikan employee manager generik tidak dapat Create, Approve, atau Apply tanpa permission workflow terkait.
- Modal Movement dibuka dan ditutup hanya oleh controller utama `employee_movement_status.js`; template tidak lagi memiliki state hash atau script controller kedua.
- Response Create/Update/Submit/Approve/Reject/Cancel/Apply langsung di-upsert ke row terkait. Jika status baru tidak cocok dengan filter aktif, row dikeluarkan dari tampilan.
- Empty state dan total Movement/Rehire ikut diperbarui, sehingga pengguna tidak perlu reload halaman setelah mutation.

## Tahap 7 — Workflow UX & Operational Readiness

- Seluruh `prompt()` dan `confirm()` native pada action Movement/Rehire diganti satu dialog workflow terstruktur dan accessible.
- Submit, Approve, Apply, dan Retry menampilkan penjelasan dampak sebelum diproses. Reject dan Cancel mewajibkan alasan yang dikirim ke backend serta tersimpan pada request.
- Action memakai in-flight key per domain/request/action. Tombol dialog dan tombol sumber diberi `disabled` serta `aria-busy` sehingga double-click tidak membuat request ganda.
- Error API tetap tampil di dialog dan pengguna dapat memperbaiki alasan atau mencoba kembali tanpa kehilangan context detail.
- Detail Movement dan Rehire menampilkan timeline Draft, Requester, Approver/Rejecter, Canceller, Applier, timestamp, ID aktor, dan alasan atau error terkait.
- Status `FAILED` mempunyai operational alert yang jelas dan tetap menyediakan `Retry Apply` hanya kepada Applier.
- Semantik timestamp diperbaiki: draft hanya mengisi `created_by_user_id/created_at`; `requested_by_user_id/requested_at` baru diisi ketika Submit benar-benar dilakukan.
- Regression memastikan dialog terpasang, API native prompt sudah hilang, double-submit guard aktif, timeline tersedia, dan semantik Draft/Submit berlaku pada Movement maupun Rehire.

## Tahap 8 — Approval Inbox, Notification & SLA

- Halaman Approvals canonical diperluas dengan child tab `Movement & Rehire`; tidak dibuat halaman approval paralel.
- Inbox hanya menampilkan `PENDING_APPROVAL`, dibatasi tenant, diurutkan berdasarkan deadline SLA, dan menyediakan link Review ke detail workflow.
- Submit menetapkan `approval_due_at` 24 jam setelah pengajuan dan mengirim notification canonical kepada user aktif yang memiliki permission Approver.
- Approve, Reject, Cancel, Apply, dan kegagalan Apply mengirim hasil kepada Requester melalui tabel `notifications` existing.
- Processor `employee-approval-sla-process` membuat reminder dalam jendela empat jam serta escalation saat overdue. Marker reminder/escalation membuat proses aman dijalankan berulang dan tidak pernah melakukan auto-approve.
- Inbox menampilkan status `On Track`, `Due Soon`, atau `Overdue`, sisa jam SLA, dan escalation level.
- Endpoint action Submit/Approve/Reject/Cancel/Apply menerima header `Idempotency-Key`. Response pertama disimpan per user/action/request; pengulangan key yang sama mengembalikan response dengan `idempotent_replay=true` tanpa menjalankan mutation kedua.
- Dialog workflow menghasilkan UUID idempotency untuk setiap keputusan pengguna sehingga double-submit juga terlindungi lintas tab/perangkat pada backend.
- Regression mencakup assignment SLA, notification Approver/Requester, escalation idempoten tanpa auto-approve, HTTP replay, dan wiring Approval Inbox.

## Tahap 9 — Workflow Reporting, Audit Export & SLA Analytics

- Child tab `Workflow Analytics` ditambahkan pada halaman Approvals canonical dan seluruh perhitungannya bersifat read-only.
- Periode default 30 hari dapat difilter menggunakan tanggal awal/akhir tanpa mengubah transaksi workflow.
- KPI mencakup total request, pending approval, applied, failed, jumlah/rate SLA breach, rata-rata durasi approval, dan rata-rata durasi Approve-to-Apply.
- SLA breach dihitung dari deadline terhadap waktu keputusan Approve/Reject; request yang masih pending juga dianggap breach ketika deadline telah lewat.
- Tren harian menampilkan request diajukan, diputuskan, applied, serta breach. Performa Approver menampilkan jumlah keputusan, rasio approve/reject, rata-rata jam keputusan, dan breach rate.
- Endpoint JSON `/dashboard/admin/employees/workflow-analytics` mengembalikan agregat tenant-scoped tanpa row audit mentah.
- Endpoint CSV `/dashboard/admin/employees/workflow-analytics/export.csv` mengekspor jejak request, timestamp, aktor, alasan reject/cancel, error apply, SLA, dan durasi untuk kebutuhan audit.
- Owner dapat melihat scope global; role tenant selalu dibatasi `tenant_id` yang aktif.
- Regression memastikan rumus durasi/breach, isolasi tenant, kontrak JSON, isi/header CSV, dan render dashboard analytics.

## Tahap 10 — Production Governance, Performance & Data Retention

- Index reporting ditambahkan untuk tenant/requested/status, pending SLA, dan keputusan Approver agar query inbox serta analytics tidak bergantung full table scan.
- Permission khusus `employee_workflow.export` memisahkan hak melihat analytics dari hak mengunduh audit CSV. Tombol export mengikuti permission yang sama.
- Setiap export audit dicatat ke audit log dengan aktor, tenant, periode, format, dan jumlah row. Export dibatasi 50.000 row serta periode report maksimum 366 hari.
- Endpoint `/dashboard/admin/employees/workflow-analytics/audit` menyediakan audit row tenant-scoped dengan pagination, default 50 dan maksimum 200 row per halaman.
- Job SLA menyimpan setiap run pada `employee_workflow_job_runs`, termasuk status, waktu mulai/selesai, jumlah pemeriksaan, reminder, escalation, notification, dan error.
- Endpoint `/dashboard/admin/employees/workflow-jobs/health` melaporkan latest run, stale job, dan jumlah overdue yang belum dieskalasi. Scope overdue tetap dibatasi tenant untuk user tenant.
- Command `employee-workflow-retention` membersihkan idempotency key lama, notification workflow yang sudah dibaca, serta histori job lama. Request Movement/Rehire dan audit bisnis tidak pernah dihapus oleh retention ini.
- Default retention: idempotency 30 hari, notification terbaca 180 hari, dan job run 365 hari; semuanya dapat dioverride melalui opsi CLI.
- Regression memastikan index/schema, pagination cap, permission export, audit logging, retention aman, observability job, health status, dan pembatasan periode.

## Tahap 11 — Deployment Readiness & Operations Runbook

- Command `employee-workflow-migrate` menyediakan dry-run sebagai default dan baru menerapkan schema additive ketika operator memberi flag `--apply`. Operasi ini tidak melakukan drop atau rename data bisnis.
- Command read-only `employee-workflow-readiness-check` memeriksa table, column SLA, index operasional, dan permission export. Kekurangan schema menjadi blocker dan menutup izin uji manual.
- Kondisi operasional seperti SLA processor belum pernah dijalankan, latest job gagal, request gagal, atau approval overdue dilaporkan sebagai warning untuk ditindaklanjuti tanpa menyamarkannya sebagai kerusakan schema.
- Runbook deployment, scheduler, monitoring, backup–restore drill, rollback, dan Go/No-Go direkam pada `docs/08-REFERENCE/employee/EMPLOYEE_WORKFLOW_STAGE11_RUNBOOK.md`.
- Regression Stage 11 memastikan readiness bersifat read-only, migrasi additive idempoten, SLA run menghapus warning deployment pertama, dan command CLI menghasilkan kontrak yang dapat dibaca automation.
- Roadmap implementasi dihentikan pada checkpoint ini. Perubahan feature berikutnya ditunda sampai uji manual terarah selesai dan temuan aktual tersedia.
