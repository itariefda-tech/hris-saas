---
title: Shift and Work Mode
document_type: canonical
status: ACTIVE
module: shift-work-mode
owner: scheduling
last_verified: 2026-10-19
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md
  - docs/90-ARCHIVE/superseded-audits/work-mode/WORK_MODE_CURRENT_STATE_AUDIT.md
code_references:
  - app.py
  - services/shift_swap_service.py
  - services/shift_swap_blueprint.py
  - migrations/20261011_shift_swap_requests.sql
  - tests/test_shift_swap_workflow.py
  - tests/test_shift_swap_f6.py
  - services/roster_group_setup.py
  - migrations/20260829_shift_scheduled_change_v1.sql
  - tests/test_shift_scheduled_change_v1.py
  - tests/test_roster_group_setup.py
  - tests/test_roster_continuation.py
  - tests/test_shift_rotation_routes_rcr3a.py
  - templates/dashboard/_roster_continue.html
  - static/css/roster_continuation.css
  - static/js/roster_continuation_bulk.js
  - tests/test_daily_roster_shift_contract.py
  - tests/test_daily_roster_bulk_mode.py
  - tests/test_bulk_operations_workspace_batch3.py
  - static/js/bulk_operations_workspace_batch3.js
  - tests/test_roster_matrix_view.py
  - tests/test_project_matrix_contract.py
  - static/js/project_matrix_pan.js
  - static/js/roster_matrix_order.js
  - tests/test_roster_selected_copy.py
  - docs/07-EVIDENCE/regression-reports/20260829-shift-scheduled-change-local-uat.md
  - docs/07-EVIDENCE/migration-verification/20260829-shift-scheduled-change-production-activation.md
  - services/duty_coverage.py
  - migrations/20260816_duty_coverage_phase1.sql
  - tests/test_duty_coverage_phase1_foundation.py
  - tests/test_duty_coverage_phase2_candidates.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE2_CANDIDATE_PREVIEW.md
  - tests/test_duty_coverage_phase3_planned.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE3_PLANNED_COORDINATION.md
  - tests/test_duty_coverage_phase4_apply.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE4_CANONICAL_APPLY.md
  - tests/test_duty_coverage_phase5_emergency.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE5_EMERGENCY_REVIEW.md
  - tests/test_duty_coverage_phase8_hardening.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE8_SECURITY_OBSERVABILITY.md
  - tests/test_duty_coverage_phase9_operational.py
  - tests/test_duty_coverage_phase9_playwright_e2e.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE9_OPERATIONAL_READINESS.md
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE9_OPERATOR_RUNBOOK.md
  - tests/test_duty_coverage_phase10_rollout.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE10_ROLLOUT_HANDOVER.md
  - tests/test_duty_coverage_phase65_naming.py
  - docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE65_CANONICAL_NAMING.md
  - tests/test_shift_rotation_crew_rcr1.py
  - tests/test_shift_rotation_preview_rcr2.py
  - tests/test_work_mode_r0_observability.py
---

# Shift and Work Mode

Owns shift master data, versioned work-mode policies, daily roster, work-plan
resolution, snapshots, and review/audit contracts. `employee_rosters` is the dated
schedule authority. Runtime resolution is roster-only: Assignment and legacy Site
Shift availability are not schedule fallbacks. Dated Assignment remains a separate
eligibility/context owner for authoring workflows.

Shift master tenant memiliki ownership scope eksplisit `CLIENT`, `SITE`, atau
`EMPLOYEE`. `SITE` berarti Site/Branch/Project canonical dan menjadi scope umum
operasional; `CLIENT` berbagi Shift ke customer owner, sedangkan `EMPLOYEE` adalah
pengecualian khusus satu Employee. Nama Shift tetap generik seperti `Shift Pagi`,
`Shift Siang`, atau `Shift Malam`; sistem menampilkan badge scope dan nama owner serta
membentuk kode unik dalam scope owner. Scope divalidasi exact-tenant. Ownership
master ini tidak menggantikan `employee_rosters` sebagai authority jadwal per tanggal.
Kode operasional baru pada Setup Shift memakai tepat dua karakter dari nama Shift
(contoh `SP` untuk Shift Pagi, `PR` untuk Pagi Reguler, `OF` untuk Off); jika
dua nama berbeda bentrok dalam scope yang sama, karakter kedua dialokasikan
secara deterministik. Kode legacy yang lebih panjang tetap disimpan untuk
kompatibilitas referensi lama, sedangkan daftar Setup Shift dan matriks
menampilkan singkatan dua karakter. Filter Project pada Setup Shift global
menyaring daftar berdasarkan Site terpilih, termasuk Shift Employee yang
terikat pada Site tersebut.
Create/Edit Shift memakai toggle scope yang sama dengan Policies dan Leave Policy:
`Client`, `Site`, `Employee`, dengan `Site` aktif secara default. UI operasional hanya
menyebut `Site`; alias Branch/Project tidak ditampilkan pada selector Shift.
Selector owner berada dalam satu row berurutan Client → Site → Employee. Scope Client
hanya membuka Client; scope Site membuka Client lalu Site setelah Client dipilih;
scope Employee membuka ketiganya secara bertahap setelah parent sebelumnya dipilih.
Pilihan Site difilter berdasarkan Client dan Employee difilter berdasarkan Site.
Opsi Employee pada form Shift berasal dari Employee yang memiliki mapping akun tunggal
dan Assignment aktif canonical; atribut Client/Site untuk filter UI tidak lagi membaca
kolom placement legacy pada master Employee. Karena itu pemilihan Site hanya menampilkan
Employee yang Assignment aktifnya berada pada Site tersebut.
Cascade scope pada Shift, Attendance Policy, Leave Policy, dan Break Time memakai
urutan yang sama: Client selalu dipilih lebih dulu untuk scope Site/Employee, pilihan
Site dibatasi ke Client tersebut, lalu pilihan Employee dibatasi ke Site tersebut.
Opsi yang tidak cocok dibuat hidden sekaligus disabled agar perilaku konsisten lintas
browser dan nilai scope lama tidak dapat ikut terkirim.
Form Create/Edit Shift mengikuti formasi Leave Policy: header satu baris menempatkan
toggle Scope di kiri dan Nama Shift di kanan, sedangkan Client, Site, Employee, kode,
waktu, serta field operasional lain memakai grid empat kolom yang turun responsif pada
viewport sempit.
Holiday Calendar memakai formasi visual yang sama: toggle Scope di kiri, Nama Holiday
di kanan, dan field berikutnya dalam grid empat kolom responsif. Scope Holiday tetap
mengikuti model runtime existing tenant-wide, `Client`, atau `Site`; tenant-wide
ditampilkan sebagai label UI `Semua` tanpa mengubah value internal. Pilihan Site
dibuka setelah Client dan hanya menampilkan Site milik Client tersebut.
Saat Holiday aktif disimpan, sinkronisasi pada tanggal dan scope yang berlaku
menulis Shift Off ke `employee_rosters` bagi Assignment aktif yang tidak ambigu.
Roster yang belum ada dibuat dengan sumber `holiday_calendar` dan Work Mode Office
versi aktif; roster kerja yang belum terkunci diubah ke Shift Off sambil mempertahankan
sumber dan snapshot Work Mode asalnya. Shift Off diambil dari scope Employee, Site,
atau Client; bila belum ada, sistem membuat Shift Off milik Site. Roster terkunci,
sudah memiliki publication item, atau sudah memiliki bukti Attendance tidak diubah.
`holiday_roster_links` mencatat shift semula untuk pemulihan saat Holiday dinonaktifkan,
dipindah tanggal/scope, atau di-archive. Pemulihan hanya dilakukan bila roster masih
belum terkunci, belum dikonsumsi, dan belum diubah setelah sinkronisasi. Holiday
tahunan dimaterialisasi untuk tahun perencanaan berjalan dan tahun berikutnya pada
saat penyimpanan; tanggal lampau tidak mengubah roster. Resolusi Attendance
tahunan tetap mengikuti aturan Holiday asli.
Hasil sinkronisasi dan baris yang dipertahankan ditampilkan pada form Holiday.
Compatibility Shift tenant tanpa owner telah dihapus: migration hanya menerima legacy
Shift dengan bukti tepat satu Site dari binding/Roster, memetakannya ke scope `SITE`,
membersihkan suffix nama/kode proyek lama, dan gagal bila evidence hilang atau ambigu.
Trigger database mewajibkan tepat satu owner pada setiap insert/update Shift tenant.
Fixture integrasi yang memakai schema runtime juga harus mengisi owner eksplisit,
termasuk Shift off-day dan overnight. Fixture Duty Coverage dan R1B memakai `SITE`
dengan `sites.id` tenant terkait; Shift global R1B tetap tanpa tenant/owner.

HR Management exposes `Work Rules` and `Work Schedule` as permission-aware sidebar
children. Employee Capability is not a separate sidebar child. For a cutover tenant,
Shift (01), Break Time (02), Holiday (03), and Employee Capability (04) are the visible
Work Rules parent binder tabs. Before cutover, Policies remains a compatibility tab at
the end (05), after Employee Capability (04). Policies menampilkan bagian Presensi & operasional dan
Izin & cuti pada satu workspace dengan form Simpan yang terpisah. Tabel
`employee_capability_attendance_rules` dan `employee_capability_leave_rules`, resolver, serta lifecycle masing-masing
tetap mempertahankan aturan domain asal. Tabel lama dimigrasikan melalui
[runbook storage](../08-REFERENCE/employee-capability-storage-migration.md).
URL `policy_child_tab=leave-policy` membuka workspace kompatibilitas sebelum cutover,
dan Employee Capability untuk HR Superadmin setelah cutover. Pratinjau fasilitas efektif membaca
kedua resolver berdasarkan Project, Employee opsional, dan tanggal; hasil policy
bukan pengganti gate paket, permission, Assignment, atau Roster.
Entrypoint global Work Rules membuka Shift sebagai tab awal. Employee Capability
menempatkan log simpan perubahan di bawah daftar fasilitas dan aksi Simpan.
Pada masa UAT, Hapus Shift menyembunyikan master dari daftar dan pilihan authoring
dengan `is_deleted=1` serta `is_active=0`, sambil mempertahankan row untuk referensi
Attendance dan roster historis. Shift pada roster hari ini/mendatang atau pola
Roster Group aktif dengan periode belum berakhir ditolak untuk dihapus.
Tepat di bawah binder tab pada entrypoint global Work Rules, terdapat dedicated Project
Filter panel (`.work-rules-project-filter-panel`)
yang memfilter data tampilan berdasarkan Project (`site_id`) tanpa month picker.
Pada antarmuka keempat tab Work Rules, scope Client telah dihilangkan sepenuhnya dari UI
dan input form: hanya scope Project (`SITE`) dan Employee (`EMPLOYEE`, difilter sesuai
Project) yang diekspos kepada pengguna. Backend secara otomatis menurunkan dan
menyinkronkan `client_id` dari relasi canonical `sites.client_id` demi integritas data
dan kompatibilitas backward contract. Khusus pada tab Holiday, ketika scope toggle
dipilih "Semua" (`TENANT`), filter project utama di atas secara otomatis direset menjadi
"Pilih Project (Semua)" dan daftar memuat seluruh holiday tanpa batasan site_id.
Work Schedule langsung membuka workspace Roster tanpa tab parent tambahan. Penggantian
tetap dibuka sebagai aksi operasional dari Daftar Hasil Roster ketika feature aktif.
Workspace global memiliki satu panel filter Project (`sites.id`) mandiri yang memakai
ukuran dan padding panel Project Filter Work Rules. Tepat di bawah filter tersebut,
tiga tombol top nav berurutan **Matriks Roster** (`/dashboard/admin/rosters`),
**Tabel Roster** (`/dashboard/admin/rosters/table`), dan **Add Roster**
(`/dashboard/admin/rosters/add`) membuka halaman masing-masing, bukan parent binder.
Filter Project berada di atas navigasi global. Matriks Roster hanya memuat matriks
dan periode semua Employee dengan Assignment aktif pada Project terpilih, termasuk
Employee yang belum memiliki roster. Tabel Roster memiliki filter hasil dan aksi
operasionalnya sendiri. Pada client_admin, Tabel Roster menampilkan daftar Group
terbatas sesuai permission existing. Add Roster memiliki form authoring tanpa matriks
atau tabel.
Card legenda `KODE & JAM SHIFT` pada matriks bersifat read-only dan tidak menampilkan
ikon edit; Setup Shift tetap dimiliki flow authoring Roster.
Filter **Bulan** membaca `sites.payroll_cutoff_scheme` dari Project yang diizinkan.
`MONTH_END` menampilkan tanggal 1 sampai akhir bulan terpilih; `MID_MONTH`
menampilkan 16 bulan sebelumnya sampai 15 bulan terpilih, sama dengan resolver
periode matriks Attendance (`_payroll_period_info`). Oktober 2026 berarti
1–31 Oktober atau 16 September–15 Oktober. Hari diurutkan kronologis termasuk
pergantian bulan/tahun dan Februari kabisat. Default bulan mengikuti timezone Site.
Skema ditampilkan di toolbar; label bulan dan field tetap sejajar satu baris.
Matriks, ringkasan HK/OFF, Assignment yang overlap, pengesahan bulanan, Export PDF,
serta default readiness/Finalisasi memakai bulan/rentang yang sama. Link GET baru
memakai `month=YYYY-MM`. Link legacy `period_start` tetap diterima dan dipetakan
ke periode gaji yang mencakup tanggal tersebut; `month` eksplisit selalu menang.
Query kalender tidak menulis roster atau mengubah skema gaji Project.
Tombol panah atas/bawah di samping nama dan jabatan memindahkan satu baris;
Ctrl + klik panah memindahkan lima baris, dibatasi ujung tabel. Tombol **A–Z** pada
header Employee/Jabatan mengurutkan nama sesuai abjad. Urutan terakhir dan penomoran
disimpan sebagai preferensi localStorage per tenant, akun, dan Site tanpa kunci
periode; reload, perpindahan halaman, perubahan periode, dan kembali ke Project
mempertahankannya. Employee baru ditambahkan setelah urutan tersimpan; Employee
yang sementara tidak ada pada periode tetap memiliki posisi dalam preferensi.
Preferensi dipakai bersama Matriks Presensi pada browser/origin yang sama dan tidak
mengubah domain roster atau urutan export PDF server. Key Employee canonical dan
migrasi alias akun menjaga urutan lama. Kegagalan penyimpanan browser ditampilkan
ke pengguna. Klik + geser, seleksi teks dengan modifier, panah, Ctrl + klik lima
baris, serta A–Z memakai plugin/macro yang sama pada kedua matriks. Tautan antar
matriks mempertahankan Project dan bulan serta mengikuti permission tujuan.
Lihat [kontrak keterikatan matriks](attendance.md#keterikatan-matriks-roster-dan-matriks-presensi)
untuk endpoint, cohort Assignment periode, realisasi versus rencana, dan batas
compatibility Attendance. Status roster `off` juga dihitung sebagai OFF di matriks
meskipun flag master Shift belum menyatakan off-day; cancelled tidak masuk total.
Halaman Add Roster memuat pilihan metode Harian dan Group beserta formnya, tanpa
matriks atau daftar hasil. Tanggal Mulai pada form menjadi input authoring mandiri;
Bulan matriks tidak membatasi tanggal tersebut. Preview/Apply tetap memakai
validasi dan writer canonical. Hasil Apply membuka halaman Matriks Roster pada
Project/periode hasil.

**Lanjutkan Roster** tersedia dari Matriks, Tabel, dan Add Roster untuk Project
terpilih. Semua tombol menuju satu flow authoring di Add Roster → Roster Group.
Operator memilih regu pada pola aktif dan menekan Generate Roster. Server menentukan
tepat satu periode gaji berikutnya berdasarkan `sites.payroll_cutoff_scheme` dan
periode Project terpilih; tanggal tidak dapat diedit. Periode 16 September–15 Oktober
menghasilkan 16 Oktober–15 November.

Kelanjutan memakai generator Rotation existing: posisi siklus dihitung dari
`template.effective_from`, tanggal target, dan `crew.phase_offset_days`, bukan
dari tanggal awal batch baru. Contoh Pagi hari ke-1 diteruskan menjadi Pagi hari ke-2.
Perubahan insidental pada roster tidak menggeser siklus tersimpan. Roster Harian
tanpa pola Group tidak digunakan untuk menebak siklus.

Request kelanjutan mengikat `continuation_site_id` ke pola Project canonical dan
mewajibkan pilihan regu. Perencanaan batch/checksum internal, validasi Assignment/Membership,
tenant/Client scope, dan writer `employee_rosters` existing tetap digunakan.
Roster yang sudah ada, termasuk locked, dipertahankan; Apply merevalidasi sumber,
bersifat atomik dan idempotent. Setelah Apply, matriks membuka periode yang
mencakup tanggal awal hasil. Tidak ada schema, Shift, Crew, atau pola baru yang
dibuat oleh flow kelanjutan.

Jika satu Project memiliki dua atau lebih pola Rotation aktif dengan Crew aktif,
**Generate Semua Siklus** memakai regu yang dicentang pada setiap pola untuk satu
periode yang sama. Employee/tanggal yang muncul pada lebih dari satu pola diblokir;
seluruh checksum divalidasi kembali dan seluruh batch diterapkan dalam satu transaksi.
Batch anggota bulk tidak dapat diterapkan terpisah melalui Apply Rotation biasa.
Seluruh hasil tetap ditulis ke `employee_rosters`; tidak ada owner jadwal kedua
atau schema tambahan.

**Roster Mundur** adalah alat UAT di samping Lanjutkan Roster. Server menentukan
satu periode gaji sebelum periode Project terpilih. Regu dan pola pada akhir periode
acuan diproyeksikan ke belakang menggunakan posisi siklus yang sama, tanpa mengubah
tanggal efektif Crew/Membership/Assignment. Hanya tanggal dengan tepat satu Assignment
efektif di Project yang menghasilkan roster; tanggal tanpa Assignment Project
dilewati. Regu harus memiliki roster Rotation pada periode acuan. Assignment ambigu,
membership historis pada regu lain, publikasi, Attendance, Timesheet, atau Payroll yang
terdampak menahan transaksi. Roster existing tetap dipertahankan. Semua pola yang
dipilih disimpan atomik dan audit mencatat periode serta jumlah hasil.
Jika kalender gaji Project berubah setelah halaman dibuka, Generate ditolak sampai
operator memuat ulang periode yang ditampilkan.

Pada entrypoint Project Workspace, Project sudah dikunci oleh context URL canonical
`sites.id`; form Roster Harian tidak meminta pemilihan Site/Project kedua dan langsung
memuat Employee Assignment serta Shift yang berada dalam Project tersebut.
Scheduling Project Workspace juga menyediakan Employee Capability sebagai parent tab
ketiga setelah Roster dan Work Rules. Builder memakai `sites.id` dari URL, tidak
menampilkan filter Project kedua, dan tetap mendelegasikan read/write ke API capability
canonical. Employee dibatasi ke Project terpilih; Jabatan tetap tenant-wide sesuai
kontrak `POSITION` yang sudah ada.
Salin adalah aksi metode Harian yang membutuhkan roster Harian sumber. Group memakai
Project dari filter Add Roster dan tanggal mulai form sendiri, tanpa selector Client.
Form **Buat Roster Group** memakai
satu panel tanpa tiga wrapper/judul langkah; susunan field memakai style Roster Harian
(lima kolom desktop, label di atas input tanpa inset tambahan), mengikuti grid responsif
Roster Harian pada layar kecil.
Satu fieldset tanpa border mempertahankan penguncian input selama Preview/Simpan:


- Project dipilih sekali pada card filter; Client diturunkan dari `sites.client_id`.
  Seluruh form setup terkunci sampai Project dipilih. Tanggal Mulai menentukan tanggal
  efektif dan periode hasil; Work Mode menjadi default bersama.
  Form tidak menampilkan Nama Pola atau Tanggal Selesai: nama dibuat server dari
  nama Site (`<Site> — Rotasi`) dan setup berlaku tanpa tanggal akhir. Periode anggota
  tetap dapat disesuaikan agar berada dalam Assignment; kontrak API optional existing
  dipertahankan.
- Setup dimulai dengan satu baris Setup Shift ringkas; tidak ada field Jumlah Shift.
  Setiap baris pola dapat memilih Shift aktif yang sudah tersimpan untuk Project
  dan mengisi Durasi (hari), atau memilih `Buat Shift baru`. Pemilihan Shift
  tersimpan tidak membuat master Shift tambahan. Project Site lebih diutamakan
  daripada Shift Client sesuai kontrak authoring yang sudah ada.
  Pada Roster Group panel ini terbuka secara default, termasuk sebelum Project dipilih,
  dan dapat dibuka/tutup
  melalui tombol ikon kalender-plus `Susun Pola Shift`. Metadata Roster Group memakai grid CSS
  mandiri agar tidak terikat pada grid Roster Harian; pada desktop kolom Tanggal Mulai
  selebar 156 px dan berada rata kiri bersama Work Mode serta Jumlah regu setelah panel
  Create Shift.
  Aksi `Tambah Shift` menambahkan baris berikutnya sampai batas kompatibilitas 20 baris.
  Setiap baris mengikuti kontrak Roster Harian: toggle Work/Off, Nama Shift, Mulai,
  Selesai, Grace, Minimum Work, serta Durasi (hari). Urutan baris Setup Shift adalah
  urutan pola. Nama Shift dibatasi ringkas agar seluruh field tetap satu baris desktop;
  label hanya terlihat pada baris pertama dan tetap tersedia secara aksesibel pada baris berikutnya.
  Pada Konfirmasi & Terapkan Roster, setiap baris yang belum disimpan dibuat atomik sebagai master Shift aktif scope
  `SITE` milik Project dengan kode dan overnight dari fallback canonical. Off mengabaikan
  jam, Grace, serta Minimum Work sesuai kontrak master Shift. Preview memakai transaksi rollback sehingga tidak
  menyimpan Shift; pola dapat langsung memakai Shift baru maupun pilihan yang sudah ada.
- Total siklus dihitung dari jumlah Durasi seluruh baris Setup Shift (1–366 hari),
  bukan dari jumlah Shift atau regu. Kontrak ini terbatas pada setup gabungan;
  generator existing tidak diubah.
- Jumlah regu membentuk panel horizontal berisi nama, posisi awal dalam siklus, cari
  anggota, dan pilihan Danru opsional dari anggota regu. Jika Danru tidak dipilih,
  regu tetap valid dan semua anggotanya disimpan sebagai `member`. Daftar anggota hanya menampilkan nama,
  dengan footer yang menampilkan total sekaligus nama anggota terpilih;
  dibatasi lima baris terlihat dengan scroll untuk sisanya; periode tetap mengikuti
  Assignment/setup canonical dan payload optional existing dipertahankan.
- `POST /rosters/rotations/setup/preview` memvalidasi menggunakan writer domain existing
  dalam transaksi yang di-rollback. Preview modal menampilkan pola, Crew, anggota/Danru,
  matriks satu siklus, serta roster tanggal hasil sampai satu hari sebelum tanggal yang
  sama pada bulan berikutnya (atau tanggal efektif selesai bila lebih awal); tidak
  menyimpan setup maupun roster.
- `POST /rosters/rotations/setup/save` membutuhkan token preview bertanda tangan yang
  mengikat payload, actor, tenant, dan masa berlaku 30 menit. Validasi diulang, lalu
  master Shift yang belum tersimpan, snapshot pola aktif, day slots, Crew, Membership,
  roster hasil, dan audit disimpan atomik. Request
  key dan kode otomatis membuat retry payload yang sama idempotent tanpa tabel baru.
- Form hanya memiliki aksi bawah `Preview`, dengan bentuk dan posisi yang sama seperti
  aksi Preview pada Roster Harian. Modal menyediakan `Kembali Edit`
  yang mempertahankan semua input dan `Konfirmasi & Terapkan Roster` sebagai satu-satunya
  titik persistensi. Tidak ada tombol `Simpan Setup` terpisah pada flow pembuatan Group.
- Form setup adalah satu-satunya jalur UI untuk membuat pola. UI pengelolaan Template
  lama dihilangkan; tabel `shift_rotation_templates` dan foreign key `template_id`
  tetap dipertahankan sebagai persistence compatibility internal untuk pola, Crew,
  checksum, dan generator. Tidak ada variabel pola baru. Generate compatibility untuk
  Crew existing tetap tersedia, tetapi pembuatan Group baru langsung memakai Tinjau →
  Konfirmasi & Terapkan ke `employee_rosters`.
- Hasil Apply dapat diperiksa melalui Matriks Roster atau Tabel Roster. Scope
  Project/bulan tetap sama; `source=rotation_template` tetap terlihat sebagai asal
  jadwal. Tabel client_admin mempertahankan daftar Group terbatas sesuai permission
  existing.
- Input dipertahankan saat validasi/server gagal; perubahan susunan membatalkan preview.
  Tidak ada perubahan otomatis pada roster existing, publication, atau Assignment.

Pengelolaan regu/keanggotaan existing berada dalam panel terpisah.
Panel ini berada tepat setelah form setup di Add Roster. Panel
memakai Project dari filter utama Roster Group, tanpa tombol atau state collapsed.
Sesudah Apply, hasil dibuka di Matriks Roster. Saat kembali ke Add Roster Group,
Project yang sudah memiliki Group langsung menampilkan panel pengelolaannya, sedangkan Project
tanpa Group belum menampilkan panel tersebut. Daftar Crew,
Membership, serta modal Edit/Generate/Akhiri hanya dirender untuk `site_id` tersebut.
Project tetap merupakan label UI untuk Site operational. Endpoint Template lama tetap
dipertahankan sebagai compatibility path tanpa kontrol navigasi pada UI. Perubahan
keanggotaan operasional setelah roster berjalan tetap mengikuti Perubahan Terjadwal.
Tabel Crew tidak mengulang kolom Scope atau nama Project pada Pola/Posisi karena
seluruh baris sudah mengikuti Project filter utama. Kolom pilihan sebelum Aksi memakai
`All` untuk memilih seluruh Crew. Menu bulk `⋮` hanya muncul saat ada pilihan dan
berisi Generate Roster serta Hapus; Edit tetap hanya tersedia per Crew. Generate bulk
mewajibkan Crew aktif dengan snapshot pola yang sama. Hapus bulk bersifat atomik dan
tetap mengikuti guard zero-use existing.
Tombol Perubahan Terjadwal dan Riwayat Generate Roster berada bersama kumpulan aksi pada header
Daftar Hasil Roster ketika metode Roster Group aktif,
berjajar di desktop dan membungkus di layar sempit tanpa label pengantar.
Generate Roster ditempelkan sebagai aksi pada setiap Crew aktif. Modal tidak meminta
Crew atau Work Mode ulang: Crew berasal dari baris aksi dan Work Mode mengikuti pola
tersimpan; operator hanya menentukan batas batch maksimal 31 hari.
Riwayat Generate Roster merupakan modal dari toolbar Daftar Hasil Roster, berisi tabel `Riwayat Generate
Roster` untuk riwayat Preview/Apply, bukan finalisasi Lock Roster. Identifier batch
dan checksum tetap internal untuk audit/idempotensi dan tidak ditampilkan sebagai
kolom pengguna. `rotation_view=history` membuka modal riwayat tersebut;
`rotation_view=scheduled_changes` membuka Perubahan Terjadwal.

Create dan Edit pada Daftar Roster Harian hanya menawarkan Shift aktif dari tier
pertama yang tersedia: milik Employee terpilih → milik Site Assignment terpilih →
milik Client terpilih. Opsi antar-tier tidak digabung, Shift global/tanpa owner tidak
menjadi fallback. Bila ketiganya kosong, create diblokir dengan arahan melengkapi
setup Shift. Form Roster Harian menyediakan Setup Shift dengan kontrak master
yang sama untuk nama, Work/Off, mulai, selesai, Grace, dan Minimum Work. Saat collapsed,
Setup Shift dibuka melalui tombol ikon kalender-plus di header `Buat Roster Harian`;
tooltip dan accessible name tombol menggunakan label `Create Shift`. Ikon simpan per baris
membuat master Shift aktif scope Site secara atomik dan audited. Setup ini tidak
membuat durasi maupun pola Roster Group. Server memvalidasi ulang pilihan dengan identitas Employee canonical,
tenant, dan konteks Assignment sebelum penyimpanan; tanggal harus berada dalam
periode Assignment aktif. Kontrak ini berlaku pada authoring harian, bukan fallback
runtime Attendance atau perubahan aturan generator Rotation maupun request Bulk legacy.
Authoring Roster Harian per-Employee maupun bulk hanya memiliki aksi `Preview`.
Preview ditampilkan dalam modal dan belum menulis `employee_rosters`; `Kembali Edit`
mempertahankan input, sedangkan `Konfirmasi & Terapkan Roster` merevalidasi preview dan
baru menulis hasil. Di Add Roster global, bulan payload Harian diturunkan dari tanggal
form dan validasi Assignment tetap mengikuti tanggal tersebut. Daftar Hasil Roster
mempertahankan filter selama edit dan membuka bulan hasil setelah Apply berhasil.
Filter Project Roster berdiri sendiri; kontrol pada kartu Matriks Work
Schedule telah diganti menjadi filter Bulan dengan label/field sejajar satu baris
melalui `month=YYYY-MM`. Matriks mengikuti kalender gaji Project seperti kontrak
di atas. Daftar Hasil tetap memiliki filter bulan kalender sendiri; perubahan filter
daftar tidak mengubah bulan matriks. Form Harian/Group tetap memakai tanggal
authoring mandiri dan hasil Apply membuka periode gaji yang mencakup tanggal hasil.
Form Harian
disabled sampai Project dipilih dan Project membawa konteks Client-nya secara
canonical. Pemicu edit Pengesahan Operasional hanya dirender pada kartu matriks di
workspace global dan Project; form roster tetap tidak memuat tombol tersebut.
Project Workspace menyediakan workspace Roster sebagai entry point kontekstual lain
tanpa menjadi owner jadwal baru. Di dalam Roster tersedia subhalaman **Matriks Roster**,
**Tabel Roster**, dan **Add Roster** dalam urutan tersebut. Matriks hanya merender
Matriks Work Schedule; Tabel memiliki Daftar Hasil, filter, Salin, Lock, dan publication;
Add memuat panel metode Harian dan Group. Site (`sites.id`) dikunci oleh route sehingga
selector Project/Site tidak dirender; pengguna memilih Bulan matriks atau tabel pada
halaman terkait.
Seluruh form memakai endpoint, service, validasi, dan tabel canonical yang sama dengan
Work Schedule global. Setelah aksi selesai, konteks `project_site_id` mengembalikan
pengguna ke route Project Workspace yang sama. Import dan Salin dari entry point ini
dibatasi ke Project aktif. Halaman Project tidak lagi memakai Roster Projection terpisah.
Panel Attendance Coverage yang membaca rantai Attendance harian tetap menjadi fasilitas
entry point global dan tidak dihitung saat render awal Project Workspace, sehingga authoring
Roster Project tidak tertahan oleh perhitungan lintas hari.
Di halaman Tabel Roster, Daftar Hasil Roster memakai Project dan bulan daftar yang
dipilih, memuat semua sumber termasuk `rotation_template`, `copy`, dan import. Filter
Employee dan Tanggal opsional mempersempit daftar hasil saja; Tanggal dibatasi ke bulan
daftar. Halaman Matriks tetap menampilkan seluruh Employee Project pada periode yang
dipilih dan tidak berubah oleh filter tabel. Daftar memakai satu baris per roster
dengan kolom operasional Tanggal, Employee, Jabatan, Shift, Kode & Jam Shift,
Work Mode, Status, Lock, Sumber, Catatan, Dikunci Pada, dan Dibuat Pada.
Kode & Jam Shift memakai format `KODE | HH:MM - HH:MM`. Semua kolom operasional
tampil secara bawaan dan dapat diatur lewat Kelola Kolom; pilihan disimpan di browser.
Pada Tabel Roster global, preferensi kolom yang tersimpan diterapkan sebelum tabel
pertama kali terlihat, sehingga kolom yang disembunyikan tidak sempat tampil saat
halaman dimuat ulang. Jika penyimpanan browser tidak tersedia, semua kolom tampil.
Kolom Aksi selalu terlihat agar Edit, Lock, dan Bulk tetap dapat digunakan. Roster
cancelled juga dibedakan pada tanggalnya. Import membuka modal canonical; Bulk menyediakan Lock Roster
dan Hapus, sedangkan Salin tersedia saat metode Harian dipilih. Aksi pilihan tetap
dibatasi ke Project/bulan yang sedang dipilih; guard Final, Penggantian, Attendance,
version, permission, dan tenant tetap dimiliki server. Tampilan tabel dan horizontal
scroll mobile mengikuti daftar canonical. Create selalu menyimpan `scheduled` dan
menolak Employee/tanggal yang sudah memiliki roster; perubahan existing memakai Edit. Kontrol
`scheduled`/`cancelled` tetap tersedia di Edit.
Form Create desktop tetap memakai grid lima kolom: Mode Roster, Tanggal, Employee,
Shift, dan Work Mode; Notes selebar form. Layout turun menjadi dua kolom pada tablet
dan satu kolom pada mobile.
Mode Roster default `Per-employee`. Mode `Bulk` menonaktifkan Employee tunggal dan
menampilkan checkbox Bulk Employee pada baris tersendiri selebar form sebelum Notes,
dengan label nama Employee saja. Pilihan berasal dari Assignment canonical aktif pada Client/Site dan
tanggal terpilih, bukan placement master Employee. Pilih semua hanya mencakup opsi
eligible; perubahan filter membersihkan pilihan yang tidak lagi eligible. Maksimal
100 Employee per batch. Shift hanya menawarkan irisan pilihan yang valid untuk setiap
Employee menurut prioritas Employee → Site → Client; irisan kosong memblokir preview.
Sebelum checkbox Employee dicentang, mode Bulk menampilkan Shift bersama aktif dari
Site terpilih (atau Client bila Site belum memiliki Shift), sehingga master Shift
baru tetap dapat ditemukan tanpa ikatan Employee. Preview tetap disabled sampai
Employee dipilih; setelah pemilihan, opsi kembali memakai irisan tier canonical
setiap Employee. Simpan Setup Shift mempertahankan mode Bulk, Project, dan bulan
pada redirect ke Add Roster untuk entrypoint global; reload memuat master Shift terbaru.

Bulk terintegrasi memakai tanggal, Shift, Work Mode, dan Notes form harian yang sama,
selalu `scheduled`, serta mempertahankan owner batch R1G Preview → Apply. Preview
persisted muncul di Roster Harian, apply merevalidasi Assignment/scope/Shift/checksum,
roster existing dipertahankan, dan replay tidak menduplikasi hasil. Tidak ada tab atau
form Bulk Shift terpisah. Deep link `roster_tab=bulk` membuka authoring Roster Harian
dalam mode Bulk; endpoint bulk-generate/bulk-apply serta request legacy rentang
tanggal/pattern tetap kompatibel.

Bulk Operations menyediakan entry point kedua untuk command Roster satu tanggal dari
selection Employee yang sudah dibekukan. Command ini tetap memakai preview dan receipt
R1G yang sama, dibatasi maksimal 100 Employee, menerima `sites.id`, Shift aktif bersama,
dan Work Mode operasional, lalu menulis hanya ke `employee_rosters`. Apply mengikat actor
dan tenant, kedaluwarsa setelah 30 menit, merevalidasi checksum serta reference master,
dan menyimpan seluruh roster beserta completion receipt dalam satu transaksi. Existing
Roster selalu dipertahankan; command tidak mengubah Assignment, Shift master,
Rotation/Crew, publication, Attendance, Timesheet, atau Payroll. Hasilnya dapat dibuka
ulang melalui Daftar Roster dan langsung menjadi input resolver Work Plan Attendance.

Create, Bulk Apply, dan Copy dari metode Harian mempertahankan `roster_tab=daily`
serta konteks Site/bulan pada redirect. Edit, Delete, dan aksi Bulk dari daftar hasil
mempertahankan metode yang sedang dipilih.
Bulk Apply juga mempertahankan mode Bulk dan batch yang sudah diproses agar pilihan
tetap dapat diperiksa setelah reload; kegagalan Apply mempertahankan Site asal.
Import dan Generate Roster Group menggunakan daftar hasil canonical. Kegagalan validasi
kembali ke form atau preview asal. URL `roster_tab=list` tetap diterima sebagai
compatibility alias ke workspace Roster metode Harian. URL lama untuk lock/copy/import
dan `roster_tab=bulk` tetap dinormalisasi ke workspace dan action yang sesuai.


Daftar Roster menyediakan Edit dan Hapus hanya untuk roster yang belum Final,
belum dipakai oleh snapshot Attendance, dan bukan hasil flow `Penggantian`.
Edit memakai version check dan dapat memindahkan tanggal typo tanpa membuat duplikasi;
hapus menyimpan audit snapshot. Roster Final tetap harus melalui Finalisasi Ulang atau
owner correction yang sesuai agar bukti publikasi dan downstream tetap konsisten.
Mode seleksi daftar memakai tombol `Bulk` dan menu aksi `Salin`, `Edit Work Mode`,
`Hapus`, serta `Lock Roster`. Edit Work Mode memilih satu policy operasional yang
aktif untuk seluruh roster terpilih. Server memvalidasi tenant, Site, Employee,
versi policy, dan mutability setiap roster; hanya snapshot Work Mode, versi,
provenance, actor, dan waktu update yang berubah. Shift, tanggal, status, source,
serta notes tetap. Roster Final, hasil Penggantian, atau yang sudah dipakai
Attendance dilewati dan diringkas bersama hasil lainnya. Pengaturan geofence/GPS
tetap mengikuti versi Work Mode dan Attendance Policy yang ada; memilih Remote
tidak otomatis menghapus kebutuhan koordinat GPS pada metode presensi GPS.
Hapus dan Lock memvalidasi ulang setiap roster di server: item eligible
tetap diproses, sedangkan roster Final, roster Penggantian, roster yang sudah dipakai
Attendance, roster yang sudah di-lock, atau item yang gagal readiness dilewati dan
diringkas melalui alert. Seluruh ID pilihan harus tetap berada dalam filter Bulan,
Site, Employee, tenant, dan Client aktif; pelanggaran scope menolak request sebelum
ada item yang diproses. Bulk Lock memublikasikan hanya employee/tanggal terpilih dan
tidak memperluas lock ke roster lain dalam bulan yang sama.

Modal Salin Roster memisahkan ringkasan roster sumber, penjelasan perpindahan tanggal,
tanggal target mulai, dan footer Batal/Salin. Layout mengikuti tema terang/gelap dan
tetap berada dalam viewport mobile; modal progres memakai surface dan hierarki yang
sama. Kontrak pilihan `roster_ids`, jarak tanggal sumber, penolakan konflik target,
Work Mode, permission, tenant/Site scope, dan reload tetap dimiliki alur copy existing.
Progres menyatakan berhasil setelah respons server `ok`; hasil copy dapat diperiksa
di daftar hasil dan database setelah reload. Coverage ada pada
`tests/test_project_site_form_ui.py` dan `tests/test_roster_copy_progress_ui.py`.
Kolom Aksi memakai lebar tetap 126 px untuk maksimal tiga tombol ikon 32 px (Edit,
Hapus, dan status Lock). Setiap ikon memiliki `title`, `aria-label`, dan focus outline;
menu Bulk menggunakan semantics menu serta status pilihan `aria-live`. Tombol Bulk
disabled sampai filter Site diterapkan dan menjelaskan prasyarat melalui tooltip.
Pada layar maksimal 640 px tabel mempertahankan lebar minimum 820 px di dalam
container horizontal-scroll agar isi kolom dan target sentuh tidak dipadatkan.
Modal Work Schedule mengambil stacking layer binder saat terbuka sehingga tab aktif
tidak muncul di atas backdrop. Modal yang ditambahkan pada flow Roster Harian,
Daftar Roster, dan Roster Group memakai tombol `×` absolut di sudut kanan atas kartu;
aksi `Batal` dalam form tetap dipertahankan sebagai pembatalan workflow.

Assignment Phase E mengubah Work Plan read resolver agar memilih Roster dengan
canonical `employee_id`; `employee_user_id` hanya compatibility/account metadata.
Perubahan ini tidak menambah schedule fallback dan tidak mengubah authority
`employee_rosters` pada ADR-004.

Finalisasi Work Schedule memiliki publication evidence additive melalui
`roster_publications` dan `roster_publication_items`. Record tersebut menyimpan
scope, periode, jumlah Employee/Roster, workday/off-day, actor, waktu, item Roster,
dan checksum, tetapi tidak menggantikan authority `employee_rosters`. Finalisasi
memvalidasi kelengkapan Assignment aktif × tanggal, Employee/account aktif, Shift,
dan snapshot Work Mode sebelum lock dan publication dibuat atomik. Attendance
publication gate dikendalikan per tenant dan default compatibility/off sampai
locked Roster historis selesai dibackfill serta diverifikasi.

Publication detail menyediakan snapshot item, actor, checksum, export CSV, banner
periode aktif, dan CTA Finalisasi Ulang. Drift monitoring membandingkan setiap
Roster canonical terhadap checksum item publication aktif. Perubahan yang sah
ditutup melalui republication atomik; publication lama menjadi `SUPERSEDED`.
Runbook monitoring, chain verification, revision, dan sign-off berada di
`docs/08-REFERENCE/shift/ROSTER_PUBLICATION_OPERATIONAL_RUNBOOK.md`.
P2 menyediakan dashboard employee-day coverage/gap per site pada Finalisasi.
Off-day tidak menuntut event Attendance, publication scope semua-site tetap
di-resolve melalui item Roster site terkait, dan monitor bertanggal mengirim alert
in-app idempotent untuk drift, missing publication saat gate aktif, serta provenance
mismatch.

Target rollout 2026-08-27 menempatkan P2 pada release `main@2a2cb24`. Systemd timer
10 menit aktif untuk tenant publication target dan run awal sukses. Chromium publik
membuktikan Admin dapat membuka dashboard Finalisasi, detail, dan export evidence;
Owner tetap ditolak dari route Roster tenant. Check-in fisik belum tersedia.

Rotation/Crew is a deterministic planning tool: template and effective membership produce preview/checksum/batch output, which applies into the canonical roster with existing-data precedence and tenant/site scope. It cannot become a second schedule authority.

Edit Crew menyediakan penambahan satu personil per tindakan melalui Assignment aktif
pada Project Crew dan tanggal membership dalam batas Assignment serta Crew. Penambahan
anggota beserta roster otomatis disimpan dalam satu transaksi, dari tanggal mulai hingga
roster Rotation terakhir anggota lain pada Crew yang sama, dibatasi akhir membership.
Roster existing dipertahankan; jika tidak ada roster acuan, periode sudah dipublikasikan,
atau validasi gagal, seluruh transaksi ditolak. Perubahan posisi awal tetap mengikuti guard Crew yang telah dipakai.
Keanggotaan tanpa tanggal akhir tetap berlaku untuk kelanjutan roster berikutnya.
Membership yang sudah ada sebelum fitur otomatis dapat memakai tindakan Lengkapi Roster
Personil; tindakan ini hanya mengisi roster kosong dan aman diulang.

Roster Group setup includes active Assignments overlapping its initial output period,
including employees whose Assignment begins after the Group start. Membership starts
no earlier than the Assignment, ends with its end date when present, and the preview
shows the effective membership dates. Matrix quick creation accepts dates across the
selected Site period and returns to that matrix when validation fails.

Roster Group membutuhkan schema RCR-1 melalui `shift-rotation-schema-migrate`;
child Perubahan Terjadwal juga membutuhkan `shift-scheduled-change-schema-migrate`.
Keduanya merupakan migration eksplisit dengan preflight/checksum, bukan schema
yang otomatis dibuat saat halaman dibuka. Database baru atau hasil reset perlu
diperiksa tersendiri; status deployment sebelumnya tidak membuktikan kesiapan
database lokal. Bila schema belum tersedia, halaman tetap memblokir form. Rehearsal
wajib memakai database disposable sebelum penerapan pada database operasional
yang telah diotorisasi, dengan backup dan verifikasi integrity/FK.

Perubahan rutin anggota/regu ke depan dimiliki oleh child workflow
`Roster Group -> Perubahan Terjadwal`, bukan oleh Penggantian insidental dan bukan
oleh schedule table paralel. Release pertama menangani satu atau banyak perpindahan
membership pada satu Client/Site, termasuk pertukaran dua arah. Request menyimpan
sumber alasan Client/SO/refresh operasional, tanggal efektif, horizon revisi roster
maksimal 31 hari, preview before/after, checksum, revision, requester, approver, dan
append-only event. Requester dan approver wajib berbeda; employee acknowledgement
opsional dan bukan blocker.

Apply wajib approval lebih dahulu dan dilakukan atomik: membership lama berakhir
pada D-1, membership tujuan mulai pada D, lalu roster kosong dibuat atau roster
`source=rotation_template` yang belum Final direvisi. Roster masa lalu, locked,
memiliki `roster_publication_items`, sudah dipakai Attendance snapshot, atau berasal
dari manual/import/bulk/Penggantian memblokir seluruh apply. Bukti publication
canonical adalah publication item/lock; kolom legacy `employee_rosters.published_at`
tidak cukup karena masih diisi oleh validator umum. Assignment tetap menjadi owner
deployment Client/Site, sehingga perpindahan lintas Site ditolak sampai Assignment
efektif diperbarui lebih dahulu. Attendance tetap hanya membaca hasil akhirnya dari
`employee_rosters`.

Migration additive Perubahan Terjadwal mencatat FK baseline sebelum transaksi dan
menolak apply bila schema baru menambah violation. Baseline historis yang sudah ada
tidak dibersihkan atau dianggap milik migration ini; pola guard sama dengan deployment
database validation dan tetap melaporkan jumlah sebelum/sesudah.

Production release `06487b285a14` dan schema additive aktif pada 2026-08-29. Apply
mempertahankan baseline 878 FK violation historis tanpa menambah violation baru;
kedua tabel workflow mulai dari zero row. First real two-actor operator UAT tetap
belum dilakukan.

Crew dapat dikoreksi melalui menu aksi `⋮` untuk nama, kode, dan posisi awal.
Membership dapat dikoreksi untuk peran dan tanggal, atau dihapus. Hapus Crew
menghapus Membership terkait dalam satu transaksi ketika belum ada roster Rotation
yang masih memakai Crew tersebut; riwayat batch dan audit tetap disimpan.
Perubahan yang masih digunakan roster atau perubahan terjadwal yang disetujui
ditolak sampai jadwal tersebut diselesaikan melalui alur Roster.
Form Crew tidak mengekspos istilah teknis phase offset. Operator memilih
`Jadwal pada Tanggal Mulai` sebagai Hari Pola 1–N lengkap dengan nama Shift dan
urutan kemunculannya; UI menerjemahkan pilihan tersebut ke offset internal 0-based
tanpa mengubah persistence atau perhitungan Rotation canonical.

Core Shift/Roster software status is `FUNCTIONAL — MANUAL OPERATOR UAT PENDING` after
Daily, Bulk, and Rotation-to-Payroll certification on 2026-09-09. RCR-0 through
RCR-5 and a local disposable rehearsal are complete; optional Duty Coverage external
pilot evidence remains pending. Duty Coverage Phase 0
contract freeze, Phase 1 additive foundation, Phase 2 read-only candidate preview,
Phase 3 planned coordination, Phase 4 atomic planned apply, Phase 5 emergency
apply/review, Phase 6 Roster workspace/notification delivery, and Phase 6.5
canonical naming, Phase 7 Attendance/downstream integration and safe recovery,
Phase 8 security/concurrency/audit/observability hardening, and Phase 9 browser,
performance, notification retry, and operational readiness are complete locally.
Phase 10 controlled local rollout is also complete for authorized tenant 19. UI
uses `Penggantian`; runtime uses
`Duty Coverage`, `duty_coverage`, `DUTY_COVERAGE_ENABLED`, and
`independent_feature_duty_coverage`. Phase 8 provides append-only redacted denial
telemetry, tenant/site-scoped metrics and consistency alerts, immutable audit
reconstruction, and stale apply-claim recovery only when no Roster/apply proof
exists. Phase 9 provides a tenant-scoped durable notification outbox with bounded
retry and repeated-failure alerts, Chromium blocker/race/retry coverage, calibrated
1,000-candidate and apply timing, plus disposable migration/backup/restore
rehearsal and an operator runbook. PostgreSQL locking, hosted scheduler/backup,
target-tenant load, external alerts, and external rollout gates remain pending.
Tenant 19 local evidence includes effective feature/workspace
and operations access, native SQLite backup/restore, kill-switch behavior, and
planned/emergency pilot with exact recovery on disposable tenant-19 data. Its
active database remains free of synthetic Duty Coverage case/roster history.
Staging/production, hosted scheduler/alerts, named owners, target operator feedback,
PostgreSQL proof, and Product/HR/Operations sign-off remain on hold. The local
tenant 19 entitlement and
development global switch are enabled, and live Flask/BrowserSync plus Chromium
navigation prove its HR Superadmin can open the Roster `Penggantian` workspace.
Planned/emergency apply writes only the replacement schedule to canonical
`employee_rosters`, using the replacement Assignment and target duty context while
preserving the original roster plus Leave/Assignment/Attendance/downstream owners.
Missing replacement rosters are inserted; unlocked off-day rows are transformed in
place; and locked off-day rows require the dedicated emergency permission, retain
their exact lock, fail closed on Attendance evidence, and enter mandatory
retrospective review with a 24-hour SLA. Scheduled non-off-day rows remain blockers.
Safe recovery requires cancel/recovery plus mode-equivalent apply permission,
reason, confirmation, current revision, exact applied snapshot, and a completed
emergency review. It deletes only an inserted replacement row or restores the exact
off-day before state while no downstream evidence exists. Attendance, active
Timesheet, Overtime, or Payroll evidence blocks recovery and directs the operator
to that domain's correction/reopen owner; the official payroll source remains
`approved_timesheet_and_overtime`.

Extension agar duty Penggantian dapat diklasifikasikan sebagai hari kerja tambahan
dan diteruskan ke Overtime dicatat pada
[Duty Coverage Compensation Roadmap](../06-EXECUTION/active-roadmaps/duty-coverage-compensation.md).
Phase 0 dan Phase 1 policy foundation sudah selesai lokal, termasuk fallback 8 jam
per hari dan 24 hari kerja berturut-turut serta rest/break manual-optional. Apply
Duty Coverage tetap tidak menulis Attendance, Timesheet, Overtime calculation, atau
Payroll runtime. Phase 2 membaca evidence Roster/Attendance dan menyimpan
classification immutable dalam owner Overtime. Phase 3 yang selesai lokal kemudian
membuat draft Overtime idempotent hanya setelah Timesheet approved/locked,
merevalidasi source aktif sebelum approval, dan mewajibkan calculation serta period
lock sebelum Payroll. Workspace Penggantian tetap hanya menjalankan pemeriksaan
evidence read-only; aksi tersebut tidak membuat Overtime/Payroll.

Work Mode ditampilkan sebagai modal informasi read-only melalui tombol `!` di kanan
baris tab Work Rules untuk HR Superadmin. Modal menampilkan master dan ketentuan
existing tanpa form setup/edit. URL lama `shift_tab=work-mode` membuka modal di atas
Shift; endpoint backend existing tetap dipertahankan.

Import Roster memakai modal dari tombol `Import` sebelum tombol info `!` pada baris
aksi Daftar Roster, bukan child binder. URL import lama membuka modal di atas daftar;
upload CSV, download template, endpoint, dan validasi existing tetap dipertahankan.
Modal mendukung Escape, fokus keyboard, dan scroll pada layar kecil.
Modal Import, Status Publikasi Roster, target Salin, dan progres Salin berada di atas layer panel binder,
sehingga editor Roster Harian tidak menembus overlay maupun menerima klik di belakangnya.

Salin Roster terintegrasi di Daftar Hasil Roster saat metode Harian dipilih. Tombol `Bulk` di toolbar daftar
aktif setelah filter Bulan + Site diterapkan (Employee opsional). Mode Pilih
mengganti tampilan aksi baris dengan checkbox; pilihan dibersihkan dan mode diblokir
kembali bila filter berubah sebelum Apply. Menu `⋮` → `Salin` membuka modal tanggal
target mulai. Hanya ID roster yang dicentang disalin, dengan jarak hari relatif
terhadap tanggal sumber paling awal. Server memvalidasi seluruh ID terhadap tenant,
Site, bulan, dan filter Employee sebelum mutation; maksimal 100 Employee/3.100 baris.
Sumber terpilih harus berasal dari metode Harian; roster Group, Salin, Import, dan
Penggantian ditolak sebagai sumber. Target yang sudah ada dipertahankan, termasuk target locked, dan dilaporkan lewat
hasil existing Copy. Source tetap utuh; hasil menggunakan `source=copy` dengan
referensi ID source. Parser/endpoint copy legacy dipertahankan, sedangkan URL/tab
Salin lama membuka workspace Roster. Tidak ada child tab/form Salin terpisah.

Toolbar pilihan roster menempatkan petunjuk/jumlah pilihan di kiri dan tombol Pilih
di kanan. Menu `⋮` tersembunyi sampai mode Pilih aktif. Header Aksi menampilkan
checkbox `Hal.` di kiri untuk memilih/melepas baris pada halaman pagination aktif,
serta checkbox `Semua` di kanan untuk seluruh hasil filter lintas halaman.
Pilihan pada halaman lain dipertahankan ketika berpindah halaman. Kedua checkbox
menampilkan indikator indeterminate saat sebagian scope-nya dipilih.

Header Daftar Roster memuat jumlah roster, toolbar aksi memuat Perubahan Terjadwal, Riwayat Generate Roster, Coverage Roster, Riwayat Publikasi, tombol Import, dan info publication `!`.
Perubahan Terjadwal dan Riwayat Generate Roster beserta modalnya tersedia sejak halaman pertama
dibuka pada metode Harian maupun Group, tanpa harus masuk Roster Group terlebih dahulu.
Daftar ini menampilkan seluruh sumber roster canonical. Kolom Aksi menampilkan status
gembok: terbuka untuk roster belum Final, tertutup untuk publication aktif, dan status
peringatan untuk locked roster yang belum memiliki publication aktif atau mengalami
drift. Klik status membuka modal Lock Roster atau detail publication; tidak tersedia
aksi unlock langsung.

Matriks Work Schedule menyediakan Export PDF read-only untuk Project dan periode aktif.
PDF memakai read model matriks yang sama tanpa mengubah konten atau authority
`employee_rosters`, dalam format A3 landscape dengan logo perusahaan, Project/periode,
Employee dan jabatan, kode Shift per tanggal, H.K/OFF, legenda Shift, serta pengesahan
operasional. Endpoint export mempertahankan tenant dan Site scope pengguna serta tidak
melakukan persistence.

### Employee Tukar Tugas dua arah & Persetujuan Tukar Jaga (Shift Swap)

Tukar Tugas / Tukar Jaga adalah workflow insidental terpisah dari Perubahan Terjadwal Crew dan
Leave. Employee memilih satu roster tugas miliknya dan satu roster tugas Employee
pasangan dalam Site yang sama melalui mobile app atau web dashboard (`employee_v2.html`,
`employee_v2_page.html`, dan `employee.html`).

Workflow persetujuan didukung oleh arsitektur delegasi mandat dan fallback:
1. **Delegasi Mandat ke Danru**: Pengaturan per-Site (`shift_swap_site_settings.danru_delegation_enabled`)
   mengizinkan Komandan Regu (Danru / Supervisor lapangan) memproses permohonan anggota di
   dashboard Employee V1, tab Izin, dengan KPI tiga kolom dan daftar pengaju yang dapat
   disetujui tanpa meninggalkan halaman. Workspace Danru terpisah tetap tersedia sebagai
   jalur kompatibilitas.
2. **Superadmin Approval & Fallback Takeover**: Tab "Tukar Jaga" di Manual Approvals
   (`/dashboard/admin/approvals`) menyediakan toggle switch delegasi per-Site serta tabel antrian
   lengkap. Jika toggle dinonaktifkan (OFF) atau permohonan membutuhkan penanganan langsung,
   Superadmin dapat langsung mengeksekusi persetujuan (fallback takeover).
3. **Penyimpanan Transaksional**: Dicatat dalam tabel kanonikal `shift_swap_requests` dan
   `shift_swap_site_settings` (migrasi `migrations/20261011_shift_swap_requests.sql`),
   ditangani oleh `services/shift_swap_service.py` dan blueprint `services/shift_swap_blueprint.py`.

Pengajuan normal ditutup 12 jam sebelum Shift paling awal. Server merevalidasi
Assignment, Shift, overlap, minimum rest tenant yang enforced, lock, publication,
Attendance evidence, source checksum, dan CAS tepat sebelum Apply. Untuk dua tanggal,
kedua Employee wajib memiliki roster pada kedua tanggal; seluruh dua atau empat baris
ditukar dalam satu transaksi atomik. `employee_rosters` tetap authority dan hanya payload
jadwal yang berpindah, sedangkan identitas Employee, Assignment, Client, dan Site tidak.
Event request/consent/decision bersifat append-only. Sesudah Apply, reversal harus
berupa pengajuan baru. Emergency sesudah cut-off memakai Duty Coverage, dan Leave baru
tetap dibutuhkan bila Employee tidak dapat menjalankan roster hasil pertukaran.

### Project Setup Shift entrypoint

`/dashboard/admin/projects/<site_id>/scheduling/shift-setup` renders the existing
Shift form/actions for SITE-owned masters of the selected canonical Site. Project
and scope are fixed; server guards reject another Site, another tenant, or a
Client/Employee scope mutation through this entrypoint. Create/edit/delete return
to the same Project and use the existing canonical writers, audit and validation.
Global Work Rules retains all supported scopes. This entrypoint does not alter
roster authority or Employee/Site/Client precedence. Manual visual UAT is pending.

### Project Employee Capability entrypoint

`/dashboard/admin/projects/<site_id>/scheduling/employee-capabilities` renders the
canonical Employee Capability builder with an immutable Project context. It does not
render a Project selector and does not create a Project-specific capability writer.
The canonical APIs receive `project_site_id` as a containment guard: SITE and EMPLOYEE
scope must match the URL Site, while POSITION remains explicitly tenant-wide.


### Global Daily Roster diagnostics visibility

The global Daily Roster hides the Coverage Roster to Attendance per Site and
Work Schedule Publication History panels. Project-scoped Daily Roster and other
roster methods retain the existing operational-diagnostics visibility guard.
