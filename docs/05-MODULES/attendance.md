---
title: Attendance
document_type: canonical
status: ACTIVE
module: attendance
owner: attendance
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/attendance-payroll/ATTENDANCE_ARCHITECTURE.md
  - docs/90-ARCHIVE/superseded-audits/attendance-payroll/ATTENDANCE_CORE_ENTERPRISE_ALIGNMENT_AUDIT_2026-08-02.md
code_references:
  - app.py
  - tests/test_attendance_payroll_playwright_e2e.py
  - tests/test_attendance_auto_checkout.py
  - services/attendance_bulk.py
  - tests/test_attendance_bulk.py
  - tests/test_attendance_bulk_browser.py
---

# Attendance

Attendance owns proof/readiness, check-in/out and breaks, immutable `attendance_events`, derived `attendance_calculations`, policies/devices, correction/manual-request history, auto-checkout processing, and audit evidence.

## Koreksi individual Android

Error-In/Out memakai `missing_checkin`/`missing_checkout`; Correct-In/Out memakai
`update_checkin`/`update_checkout`. Adapter Mobile V1 tetap menulis melalui domain
correction canonical (`attendance_correction_requests`). Receipt dan history menyertakan
`regularization_type`, `action`, dan `time` tanpa membuka raw JSON/lampiran; `correction_type`
existing tetap tersedia.

### Kontrak dan Validasi Prasyarat:
- **Error-In (`missing_checkin`)**: Digunakan ketika pegawai **belum melakukan check-in** pada
  tanggal kerja tersebut (karena kendala perangkat/aplikasi atau lupa check-in). Pegawai langsung
  mengajukan tanpa check-in terlebih dahulu. Sistem menolak jika sudah ada catatan check-in pada
  tanggal tersebut (`422 Unprocessable Entity`).
- **Correct-In (`update_checkin`)**: Digunakan ketika pegawai **sudah terlanjur check-in** (misalnya
  terlambat akibat kendala HP/aplikasi lalu berhasil check-in di jam berikutnya) dan ingin
  mengajukan koreksi jam masuk sebenarnya. Sistem menolak jika belum ada catatan check-in pada
  tanggal tersebut (`422 Unprocessable Entity`), dan secara otomatis menyimpan jam awal ke `before_json`.
- **Error-Out (`missing_checkout`)**: Simetris untuk jam pulang yang belum pernah tercatat check-out.
  Ditolak jika sudah ada catatan check-out.
- **Correct-Out (`update_checkout`)**: Simetris untuk mengoreksi jam pulang yang sudah tercatat.
  Ditolak jika belum ada catatan check-out, dan secara otomatis menyimpan jam awal ke `before_json`.
- **Anti-Duplikasi**: Pengajuan ditolak jika sudah terdapat pengajuan sejenis dengan status
  `PENDING` atau `DRAFT` pada tanggal kerja yang sama.

### Integrasi Approval Superadmin:
Pengajuan regularisasi individual mobile muncul di feed pending approval Superadmin
(`/dashboard/admin/approvals` melalui `GET /api/attendance/pending`) dengan label `Error-In`,
`Error-Out`, `Correct-In`, atau `Correct-Out` dan tag `request_kind: "correction"`.
Superadmin dapat melakukan Approve atau Reject langsung melalui dashboard web (`POST /api/attendance/approve`
dan `POST /api/attendance/reject`) maupun melalui Approval Routing Service jika diaktifkan.
Saat approval, shift malam menggunakan tanggal kerja roster sebagai `work_date`,
tetapi punch setelah tengah malam memakai tanggal kalender berikutnya pada `event_time`.
Setelah disetujui, event presensi secara otomatis dimaterialisasi ke tabel canonical `attendance_events`.

## Project read permission dan konfigurasi scoped

Overview dan Reports Project tidak memberi izin pembacaan Attendance tambahan:
query, KPI, activity feed, dan Work Time mengikuti permission domain yang sama dengan
halaman detail. Attendance CSV Project membutuhkan `view_reports` dan
`view_attendance`.

Header Hadir Live memakai read-only Site-scoped presence dengan refresh 60 detik
dan timeout 15 detik. Kegagalan menampilkan unavailable dan retry, bukan angka nol.
Polling tidak bergantung pada keberadaan elemen teks status; late response setelah
pagehide tidak boleh menimpa hasil halaman yang dipulihkan. Header tanpa izin
Attendance tidak memasang URL/script polling. Ini tidak mengubah makna not_arrived
menjadi keputusan absence/Alpa.

Overview menamai metrik tersebut **Belum Hadir**: Employee terjadwal yang belum
check-in, bukan keputusan Alpa final dan bukan input pemotongan Payroll.
Tanggal ringkasan mengikuti tanggal aktual zona Site, terpisah dari filter Reports.
Kesalahan query pada ringkasan ditandai unavailable, bukan nol; API presence
mengembalikan HTTP 503 agar poller menampilkan error dan mencoba lagi.
Pagination/ekspor Attendance Project mengikuti
[kontrak Reporting](reporting.md#project-reporting-contract).

Break/Holiday pada Project memakai adapter API
`/api/projects/<site_id>/break-schedules` dan `/api/projects/<site_id>/holidays`,
tetap melalui writer canonical yang sama dengan editor global.
Scope list/detail/create/update/archive terkunci pada exact tenant dan `sites.id`.
Project tidak boleh memindahkan resource atau menulis aturan Client/Tenant-wide.
Break EMPLOYEE tetap memerlukan employee aktif pada Site tersebut; pilihan Shift
Project adalah SITE-owned. Daftar Project hanya konfigurasi milik Site, bukan
inventaris seluruh effective rules inherited. Editor global dan precedence rule
tidak berubah.

## Pengajuan presensi susulan beberapa hari

Employee dapat membuka **Pengajuan beberapa hari** dari Izin dan cuti pada dashboard
legacy atau halaman Permission pada Employee V2. Halaman
`/dashboard/employee/attendance-bulk` memisahkan tab Presensi susulan, Izin sakit,
dan Riwayat. Approver membuka **Approval presensi beberapa hari** dari Manual
Approval (`/dashboard/approvals/attendance-bulk`).

- Presensi susulan mendukung check-in yang hilang, atau check-in dan check-out
  yang sama-sama belum tercatat. Rentang 1–31 hari kalender merupakan batas satu
  kiriman, bukan batas maksimal keterlambatan pengajuan. Tanggal harus sebelum
  business date hari ini pada timezone Site.
- Preview membaca Assignment dan `employee_rosters` setiap tanggal. Hari OFF
  dilewati; missing roster/publication tetap blocker. Jam dari roster adalah isian
  awal yang wajib diperiksa Employee dan dapat disesuaikan dengan kehadiran nyata.
  Shift lintas hari mempertahankan business date dan timestamp checkout hari berikutnya.
- Alasan dan satu bukti foto JPG/PNG/WebP maksimal 2 MB wajib untuk seluruh kiriman.
  File divalidasi dari isinya, disimpan privat, dan hash diikat pada pengajuan.
  Foto yang hilang atau berubah memblokir approval.
- Preview dan submit menolak event yang sudah ada, koreksi aktif yang bertabrakan,
  izin pending/approved, Attendance terkunci, Timesheet approved/locked, dan Payroll
  approved/paid. Approval mengulang validasi bukti, konflik, lock, dan hash jadwal.
  Reopen mengikuti pemilik modul terkait; bulk tidak membuka periode secara otomatis.

`services/attendance_bulk.py` adalah adapter batch atas owner Attendance yang sama.
Satu hari menghasilkan satu `attendance_correction_requests`, dengan `bulk:` key
dan metadata pengelompokan/bukti di `after_json`. Tidak ada tabel parent baru,
migration, owner jadwal, atau writer Payroll baru. Create memakai satu transaksi;
retry request UUID dengan isi dan foto yang sama mengembalikan pengajuan yang
sudah ada, sedangkan isi berbeda ditolak. Koreksi berkelompok ditampilkan pada
riwayat bulk dan memakai lifecycle bulk, bukan dipecah pada form regularization tunggal.

Keputusan mempertahankan tenant dan scope Client/Site, permission Attendance dan
Approval, larangan self-approval, serta revision check. Jika Approval Routing aktif,
keputusan masuk melalui `AttendanceRegularizationApprovalAdapter` dan memerlukan
approver yang benar-benar ditugaskan serta permission routing. Registry saat ini
hanya mendukung `admin_direct` untuk `attendance_regularization`; bulk tidak menambah
jalur Supervisor berjenjang. Tanpa routing aktif, approver memakai scope legacy
yang sama dengan Manual Attendance. Approver harus berwenang atas seluruh Site
dalam satu kiriman.

Approval/rejection memproses seluruh hari yang masih pending secara atomik. Bila
ada keputusan per hari melalui adapter existing, revision lama ditolak; setelah
reload, keputusan bulk hanya memproses sisa pending. Status gabungan `PARTIAL`
menampilkan keputusan masing-masing hari. Employee dapat membatalkan hari pending
secara atomik; task routing ikut diinvalidasi. Approval mencatat history dan event
`event_source=correction`, lalu menghitung ulang draft Attendance memakai identitas
Employee seperti jalur finalisasi. Finalisasi Attendance, approval/lock Timesheet,
dan lock Overtime tetap diperlukan sebelum Payroll dapat mengonsumsi hasilnya.

API: `POST /api/attendance/bulk/preview`, `POST/GET /api/attendance/bulk`,
`POST /api/attendance/bulk/<key>/decision`, `POST .../<key>/cancel`, dan
`GET .../<key>/evidence`. Inbox approver memakai `GET /api/attendance/bulk?review=1`.
Semua mutation memakai session dan CSRF existing. Endpoint evidence memeriksa
pemilik atau approver tenant/Client/Site; file tidak dilayani oleh `/static` atau
`/uploads`. Default storage adalah `instance/private/attendance-bulk`; environment
`ATTENDANCE_BULK_EVIDENCE_ROOT` dapat menunjuk private persistent directory.
Backup/restore deployment wajib mencakup database dan direktori bukti tersebut
bersama-sama. Aktivasi storage pada host production memerlukan pekerjaan deployment
terpisah; implementasi ini hanya diverifikasi memakai resource lokal disposable.

Izin sakit rentang tanggal tetap memakai [Leave](leave.md), termasuk tanggal lampau
dan lampiran, tanpa dibuat menjadi presensi hadir.

## Existing Attendance contracts

Daily schedule/work-mode context is consumed from the Shift & Work Mode owner. Approved leave/corrections affect eligibility or calculation through their own workflow. The legacy `attendance` table may remain for compatibility but is not Payroll authority.

Employee legacy self-service consumes the shared break readiness and event-based
Break Management contract through `/api/employee/legacy-state`. Break In/Out posts
to `/api/attendance/break-start` and `/api/attendance/break-end`, using the existing
proof, validation, canonical event writer and server-owned business date. Its
Remote/Client Visit context inputs follow readiness requirements and submit the
same task/client/work context fields accepted by the existing check-in/out and
break writers. UI visibility does not replace policy, tenant or lifecycle guards.
The shared break readiness guard rejects a second pair after a completed daily
Break In/Out, matching the existing compatibility table's unique daily action
constraint. Supporting multiple pairs requires a separate persistence decision;
this UI alignment does not change that constraint or the canonical event schema.

Employee V2 keeps a captured live selfie in browser memory only until the existing
Attendance writer accepts the action. Its result is shown before the confirmation
control, and a successful submission refreshes the Selfie Evidence view in the
same dashboard shell. Evidence reads the canonical Employee identity when the
compatibility `attendance.employee_id` is available, with the legacy email lookup
retained only for older rows without that column; this does not add a writer or a
second evidence owner.

Untuk aksi Attendance live tanpa `date` eksplisit, business date dihitung dari timezone Site pada Assignment aktif. Fallback `Asia/Jakarta` hanya dipakai untuk mencari Assignment awal, sehingga host UTC tidak memilih roster hari sebelumnya. Request historical/read-only dengan tanggal eksplisit tetap memakai tanggal tersebut.

Attendance Live Report memakai satu filter ringkas berlabel Project, mengikuti pola
Roster Harian. Nilai filter tetap `site_id`/`sites.id`; Project hanya label UI untuk
lokasi operasional canonical yang sama. Daftar kartu Site lama tidak lagi menjadi
entrypoint filter agar ruang vertikal tetap tersedia untuk report.

Manual Approval memakai selector Project dengan gaya yang sama. Attendance Live
Report dan Manual Approval memilih Head Office dari Site yang diizinkan saat URL
belum membawa `site_id`; pilihan Project eksplisit tetap berlaku. Tab Attendance
dan Leave pada Manual Approval memakai Site terpilih; API pending menerima `site_id` sebagai filter opsional,
memvalidasi Site yang dapat dilihat pengguna, lalu membatasi daftar ke Employee aktif
pada Site tersebut sebelum menerapkan limit. Endpoint approval dan hak keputusan
tetap mengikuti pemilik domain masing-masing. Tab Movement & Rehire serta Workflow
Analytics tetap lintas Project dan diberi keterangan cakupan pada tampilan.

Approval Bulk adalah tab ketiga pada binder Attendance. Satu tabel membaca pending
Manual Attendance, regularization, dan kiriman presensi beberapa hari dari seluruh
Project dalam tenant/scope approver
melalui `GET /api/attendance/approvals/recent`, dengan jendela tujuh hari kalender
terakhir termasuk hari ini berdasarkan tanggal pengajuan, bukan tanggal kerja.
Tab dan navigasi Attendance mengikuti izin `approve_requests` atau `manage_attendance`
yang juga diterima oleh route review dan endpoint keputusan.
Untuk pengajuan manual, label Project diambil dari Assignment pada tanggal kerja;
`branch_id` legacy tidak dianggap sebagai `sites.id`. Riwayat Assignment yang sudah
berakhir tetap dapat dipakai untuk memberi label Project pada pengajuan pending.
Keputusan item reguler memakai endpoint Attendance yang sudah ada. Kiriman presensi
beberapa hari menjadi satu baris per kiriman dalam tabel yang sama, dengan rincian hari
yang dapat dibuka, dan tetap memakai endpoint keputusan atomik/revision/bukti
`POST /api/attendance/bulk/<key>/decision`. `GET /api/attendance/bulk?review=1`
tetap tersedia untuk kontrak review canonical. Tombol Refresh meminta ulang tabel.
Daftar ditampilkan sebagai tabel Project, Employee, tanggal pengajuan/kerja,
jenis, alasan, bukti, dan aksi. Toggle Bulk mengikuti pola Daftar Roster: checkbox
baris menggantikan aksi individual, checkbox header memilih seluruh hasil daftar,
dan tombol Setujui/Tolak memproses hanya pilihan tersebut. Item regular memakai endpoint
Attendance, sedangkan kiriman beberapa hari memakai endpoint keputusan bulk, secara
berurutan; hasil parsial dilaporkan dan item gagal yang masih pending tetap dipilih
setelah refresh. Tidak ada transaksi
gabungan lintas pengajuan atau perubahan owner Attendance.

Saat Project dipilih tanpa rentang tanggal eksplisit, Attendance Report default ke
`Live Presensi`: hanya Employee yang sudah check-in dan belum check-out pada business
date Site yang tampil. Pilihan `Laporan rentang` atau URL yang sudah membawa rentang
tanggal mempertahankan laporan historis tanpa filter live.

Header Project Workspace menampilkan koordinat Site dan ringkasan kehadiran read-only
bagi pengguna dengan permission `view_attendance`. `Hadir live` menghitung Employee
unik yang mempunyai check-in tanpa checkout pada business date timezone Site, dari
`attendance_events` selain event rejected/superseded/void. `Belum hadir` menghitung
Employee unik dalam roster kerja hari tersebut yang belum mempunyai check-in;
roster cancelled, off-day, dan cuti approved tidak termasuk. Employee yang sudah
checkout tidak masuk kedua angka. `Belum hadir` adalah indikator operasional,
bukan penetapan alpa atau input perhitungan Payroll. Angka diperbarui setiap 60 detik
saat halaman terlihat, menampilkan waktu pembaruan, dan menjadi `—` bila refresh gagal.
Query dan endpoint memvalidasi exact tenant/Site serta memakai `Cache-Control: no-store`.

Software status is `FUNCTIONAL — MANUAL DEVICE UAT PENDING`: Roster readiness, immutable events, calculations, Leave effects, and downstream Timesheet/Payroll integration are certified. Physical GPS/camera/QR behavior, deployment scheduler registration, and target-environment operations require separate evidence.

Assignment Phase E membuat resolver context Employee-first. Login User hanya dapat
masuk melalui exact dated Assignment account link; email tidak dapat membentuk
Employee identity. Work Plan kemudian membaca `employee_rosters` melalui
`employee_id`. Account tetap prerequisite aksi Attendance, sedangkan Employee legal
dan PKWT tidak bergantung pada User. Schedule authority tetap roster-only sesuai
ADR-004 dan output canonical tetap `attendance_events -> attendance_calculations`.

Local two-session browser evidence on 2026-08-30 proves a GPS check-in from Employee
V2 persists the exact tenant, Employee, and Assignment IDs, then raises the
tenant-scoped Admin Overview `Pegawai hadir` count after hard refresh. This is local
disposable proof; physical-device and target operator evidence remain required.

Untuk tenant yang telah menyelesaikan publication cutover, Work Plan hanya ready
jika Roster locked tercakup `roster_publications` berstatus `PUBLISHED` dan checksum
item masih cocok. Roster tanpa bukti publication menghasilkan
`roster_not_published`; perubahan setelah publication menghasilkan
`roster_publication_drift`. Gate default compatibility/off agar tenant lama tidak
mendadak kehilangan akses Attendance sebelum backfill terkontrol selesai.

Work Plan resolution provenance membawa `publication_id`, `publication_key`, waktu
publication, dan checksum Roster. Canonical Attendance writer menyalin key tersebut
ke `attendance_events.roster_publication_key` serta tetap menyimpan full Work Plan
snapshot. Dengan demikian setiap event dapat ditelusuri ke Work Schedule resmi
tanpa menjadikan publication table sebagai schedule authority baru.

P2 menambahkan verifier read-only untuk membandingkan event nyata pada tenant/site/
tanggal dengan publication aktif. Verifier tidak membuat Attendance sintetis dan
membedakan `WAITING_ATTENDANCE`, `EVIDENCE_RECORDED`, `PROVENANCE_MISMATCH`, serta
`PUBLICATION_MISSING`. Drift monitor terjadwal membuat notifikasi in-app idempotent
untuk operator jadwal; prosedur revisi dan sign-off tetap menggunakan owner Roster
dan Attendance masing-masing.

Dashboard Finalisasi mengagregasi expected/evidenced/gap sebagai employee-day kerja
per site. Off-day dikecualikan. `WAITING_ATTENDANCE` tetap informasi operasional yang
harus dibaca sesuai waktu shift, sedangkan provenance mismatch menjadi alert dan
tidak diperbaiki dengan event sintetis.

Target online memiliki satu publication aktif dengan 960 item Roster, sementara
`attendance_events` masih kosong. Verifier untuk hari kerja publication menghasilkan
`WAITING_ATTENDANCE` dengan nol mismatch; kondisi ini adalah bukti pre-check-in,
bukan bukti physical-device Attendance.

## Matriks presensi pada parent Attendance

Sabtu/Minggu bukan libur otomatis. Status OFF membaca `employee_rosters` dan
flag Shift `is_off_day` (atau status roster `off`), menggunakan identitas Employee
canonical; email akun hanya untuk roster legacy tanpa `employee_id`.
Holiday Calendar memasukkan libur melalui roster Off sesuai ADR-004, sehingga
matriks tidak menimpa roster kerja yang dipertahankan oleh lifecycle Holiday.
Roster cancelled tidak menetapkan hari kerja. Tanpa roster dan tanpa bukti hadir
atau cuti approved, sel menampilkan “Belum ada roster”, bukan Alpa.
Bukti hadir/cuti mempertahankan prioritas tampilan existing. Ringkasan OFF/Alpa
mengikuti status sel; matriks ini tetap proyeksi read-only, bukan authority Payroll.
Baris Employee bergantian memakai tint accent 4% yang mengikuti tema, termasuk
kolom sticky; Sabtu/Minggu tidak diberi dekor yang menyiratkan libur. Badge OFF
memakai merah maroon, sedangkan Alpa memakai merah blood yang lebih terang;
keduanya tetap dapat dibedakan melalui inisial status.
