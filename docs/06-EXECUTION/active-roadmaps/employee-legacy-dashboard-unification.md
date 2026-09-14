---
title: Employee Legacy Dashboard Entry Point and Unification Plan
document_type: execution
status: ACTIVE
module: employee
owner: employee
concern: employee-legacy-dashboard-unification
created_at: 2026-09-13
last_verified: 2026-09-15
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - templates/dashboard/employee.html
  - static/css/employee_mobile.css
  - static/js/dashboard_employee_mobile.js
  - templates/dashboard/_employee_v2_bottom_nav.html
  - tests/test_employee_dashboard_v2.py
  - tests/test_operational_communication.py
---

# Employee Legacy Dashboard Entry Point and Unification Plan

Status: **Phase 0 dan Batch 1/A sampai 3/C selesai lokal; operator/device/production UAT tetap terpisah.**
Status aktif tidak menyatakan seluruh pemulihan atau production acceptance sudah tersedia.
Baseline dan hasil verifikasi disimpan di
[Phase 0 evidence](../../07-EVIDENCE/regression-reports/20260914-employee-legacy-dashboard-phase0.md).

## Tujuan dan batas entry point

Pulihkan kegunaan beranda lama di `/dashboard/pegawai` sebagai pintu masuk tambahan
ke fitur Employee v2 yang sudah tersedia. Pertahankan identitas visual lama dan dua
URL dashboard. Legacy tidak menjadi domain owner atau tempat menyalin implementasi v2.

Tahap pertama bersifat additive: ringkasan dan aksi legacy existing tetap tersedia,
ditambah navigasi biasa ke halaman v2 sesuai capability. Tidak ada penggantian landing
setelah login/onboarding atau perubahan tombol Home di v2 pada tahap ini. Home v2
saat ini kembali ke `/dashboard/pegawai-enterprise`; browser Back dapat kembali ke
legacy. Jika kelak semua login/Home harus menuju legacy, itu perlu rancangan routing
tersendiri karena menyentuh v2/auth dan melampaui scope lock awal.

Kesamaan nilai domain adalah target verifikasi, bukan asumsi dari penggunaan endpoint
bersama. Tabel `attendance` yang masih dibaca untuk sebagian tampilan merupakan
compatibility projection; authority tetap mengikuti
[ADR-005](../../04-DECISIONS/ADR-005-attendance-payroll-authority.md).

## Scope lock dan batas Android

- Perubahan implementasi pertama dibatasi pada template/CSS/JS legacy serta test
  terarah. Perubahan pada route legacy di `app.py` hanya bila data yang diperlukan
  tidak tersedia, dalam commit terpisah setelah inspeksi ulang perubahan concurrent.
- Pertahankan route, payload, template, JS, CSS, partial, dan behavior v2. Freeze
  mencakup `employee_v2*.html`, `_employee_v2*.html`, `employee_v2*.js`, dan stylesheet
  v2; termasuk `_employee_v2_bottom_nav.html` yang belum tercantum pada draft awal.
- Jangan memakai `?v=2`, `/dashboard/pegawai-v2`, atau partial preview sebagai jalan
  melewati entitlement. Link harus menuju route v2 normal dengan guard existing.
- Tidak mengubah Mobile API, `services/mobile_api.py`, `contracts/mobile/openapi-v1.yaml`,
  mobile Blueprint di `app.py`, native Android, mobile tests, atau roadmap Android.
- Tidak mengubah business policy, permission model, migration, login/onboarding,
  domain writers, atau chain Employee -> Assignment -> Roster -> Attendance ->
  Timesheet/Overtime -> Payroll. Tidak menghapus compatibility path.
- Site/Branch/Project/Penempatan tetap satu lokasi operational dengan `site_id`;
  Client tetap owner customer. Header lokasi bukan bukti roster siap.
- Gunakan worktree task dari `origin/dev`; jangan switch/pull checkout yang sedang
  dipakai agent lain. Sebelum integrasi, fetch ulang dan periksa perubahan file/hunk.
  Integrasi ke `dev` secara serial; tidak push paksa atau promosi ke `main`.

Batas di atas mengikuti [Android core/web/mobile boundary](../../05-MODULES/android-mobile-blueprint.md#11-corewebmobile-boundary).
Isolasi Git mengurangi bentrok file, bukan menjamin tidak ada dampak shared backend.
Lokasi kerja dan uncommitted work Gemini belum diverifikasi; tidak ada komunikasi
ke agent/service eksternal dalam Phase 0.

## Matriks navigasi target

Matriks ini adalah target lintas batch. Batch 1 memasang menu Presensi, Kepegawaian
dan Operasional; shortcut Jadwal tersendiri serta perubahan panel existing belum termasuk. Link v2
hanya ditampilkan ketika enterprise capability dan capability tujuan mengizinkan.
Jika tidak tersedia, tampilkan keterangan yang jelas tanpa link aktif; server tetap
melakukan pemeriksaan pada direct URL. Gunakan `url_for()` dan navigasi full-page
agar tidak menyalin initializer/partial v2 ke halaman legacy.

| Bagian legacy | Perlakuan tahap awal | Tujuan existing / keputusan |
|---|---|---|
| Header, identitas, Client/Site | Pertahankan tampilan; gunakan context existing | Detail profil opsional ke `dashboard_employee_enterprise_personal` |
| Masuk/Pulang, lokasi, selfie | Pertahankan aksi existing; perbaikan readiness masuk Phase 2 | Tambah akses ke `dashboard_employee_enterprise_attendance` |
| Riwayat/ringkasan presensi | Pertahankan ringkasan; tampilkan periode/sumber yang jelas | `dashboard_employee_enterprise_attendance_report` |
| Selfie tersimpan | Link fitur existing, tanpa membuat bank foto kedua | `dashboard_employee_enterprise_attendance_selfie_bank` |
| Izin/cuti | Form dan riwayat existing tetap; jangan campur dengan koreksi presensi | `dashboard_employee_enterprise_personal_hr` |
| Koreksi presensi | Link terpisah dari Izin/cuti | `dashboard_employee_enterprise_attendance_permission` |
| Guard Tour: route/start/scan | Pertahankan compatibility actions; label mengikuti fungsi sebenarnya | `dashboard_employee_enterprise_guardtur` |
| Patroli Ops: notes/report/incident | Pertahankan surface existing sesuai capability | `dashboard_employee_enterprise_patrol`; incident ke `dashboard_employee_enterprise_patrol_incident` |
| Emergency/SOS | Link ke flow existing; klik link tidak boleh langsung mengirim laporan | `dashboard_employee_enterprise_emergency` |
| Chat, thread, announcement, incident komunikasi | Tetap dalam panel komunikasi legacy | Tidak ada route chat v2 khusus yang terbukti dari inventaris; jangan membuat link perkiraan |
| Jadwal | Jangan menganggap label Site/Assignment sebagai jadwal | Tinjau panel personal existing sebelum menambah shortcut; sumber tetap `employee_rosters` |
| Slip gaji | Link read-only, mengikuti capability payroll | `dashboard_employee_enterprise_personal_payroll` |
| Dokumen dan pengaturan | Link fitur existing | `dashboard_employee_enterprise_personal_documents`, `dashboard_employee_enterprise_personal_settings` |
| Logout/change password | Pertahankan mekanisme existing | Tidak mengganti session/account owner |

Nama pane/tab Patrol pada legacy tidak sepenuhnya sejalan dengan fungsinya. Mapping
harus mengikuti handler/API, bukan nama CSS atau angka tab. Akses v2 awal sebaiknya
berupa area menu tersendiri agar filter/list/form existing tidak tercampur.

## Batch execution (2026-09-14)

User meminta fase dikelompokkan untuk percepatan; setiap batch tetap memiliki gate
sendiri. Nomor fase tetap dipertahankan untuk traceability, bukan dieksekusi sebagai
empat pekerjaan terpisah tanpa regression.

| Batch | Gabungan fase | Deliverable dan batas | Gate akhir |
|---|---|---|---|
| 1 / A - SELESAI LOKAL - Entry point dan capability menu | Phase 1 + bagian Phase 3 untuk menu baru + Phase 4 terarah | Menu layanan legacy dengan link normal ke v2, entitlement/payroll/effective vertical policy; tanpa aggregate endpoint/JS baru atau perubahan writer | Read/navigation/policy parity, no-business-write legacy GET, auth/revocation, destination GET, v2 regression, browser desktop/mobile, dokumentasi |
| 2 / B - SELESAI LOKAL - Readiness dan aksi legacy | Phase 2 + sisa Phase 3 pada panel/actions existing + Phase 4 dependency | Read adapter server untuk readiness/date/overnight state, refresh fakta sesudah aksi, Leave action guards, capability panel/polling guard | Disposable read/action/retry/persistence/tenant tests; writer, policy, dan Mobile contract tidak berubah |
| 3 / C - SELESAI LOKAL - Certification dan handoff | Sisa Phase 4 + Done Criteria | Cross-dashboard parity, downstream relevan, hard reload/Back/error/retry, operator UAT checklist dan residual gaps | Tidak ada kegagalan dalam scope: 19 test legacy, 27 dependency test, dan 1 browser flow Attendance-to-Payroll; device/production acceptance tetap terpisah |

Batch A tidak menandai seluruh Phase 3 selesai: visibility/action state pada panel
legacy existing dan communication tetap Batch B. Full aggregate GET tidak diperlukan
untuk menu; route legacy menambahkan hasil helper effective policy v2 ke context,
sedangkan entitlement/payroll berasal dari context yang sudah dibagi dengan v2.
Rendering SSR dan elemen HTML `details` menghindari fetch/loading/error/retry/bootstrap
baru untuk navigasi. Refresh halaman memperoleh capability terkini; server tujuan
menegakkan guard jika capability berubah setelah halaman dibuka.

## Phase 0 - Baseline & Freeze

- [x] Periksa Git state dan gunakan worktree terisolasi dari `origin/dev`.
- [x] Baca baseline aplikasi, module/ADR relevan, dan roadmap ini.
- [x] Capture route legacy/v2, shared context, payload, dan navigasi kembali.
- [x] Petakan endpoint Attendance, Leave, Guard Tour, Patrol Ops, Communication,
  serta profile/settings dependencies, termasuk JavaScript inline.
- [x] Catat owner, persistence, guard, kontrak respons, risiko, dan batas bukti statis.
- [x] Definisikan scope freeze v2/Mobile dan matriks navigasi target.
- [x] Tentukan gate implementasi dan verifikasi berikutnya; catat hasil di evidence.

## Phase 1 - Navigasi dan read state minimum (Legacy Only)

- [x] Rekonfirmasi baseline `origin/dev` dan overlap Gemini sebelum coding.
- [x] Tambahkan area akses fitur v2 ke legacy, mengikuti matriks dan capability server.
- [x] Tentukan sumber capability yang konsisten dengan payload v2. Context legacy
  memiliki `employee_access_summary`, tetapi flag vertical-nya belum setara dengan
  `_employee_v2_vertical_access()` yang mempertimbangkan policy efektif.
- [x] Evaluasi reuse kontrak GET `/api/employee/dashboard-v2` tanpa perubahan kontrak,
  atau context khusus legacy yang hanya memanggil helper existing. API GET ini juga
  menyusun data komunikasi; jangan menganggap semua helper GET bebas write incidental.
- [x] Endpoint agregat baru **bersyarat**, hanya jika terbukti ada kebutuhan yang tidak
  dapat dipenuhi context/endpoint existing. Catat alasan, consumer, guard, respons,
  freshness, biaya query dan uji parity sebelum memilihnya. Jangan menciptakan kalkulasi
  domain baru atau memperluas akses data.
- [x] Pertahankan beranda legacy untuk user tanpa entitlement v2. Jangan menampilkan
  link mati/loop redirect atau menggunakan preview untuk melewati guard.
- [x] Verifikasi keyboard/focus, mobile overflow, loading/error/retry, double init,
  hard refresh, browser Back, dan Home v2 yang tetap menuju v2.

Gate Phase 1: navigasi dan capability terbukti; belum berarti readiness/action parity
atau seluruh pemulihan dashboard telah selesai.

## Phase 2 - Readiness dan Action Path Alignment (Legacy Only)

- [x] Legacy menampilkan readiness/blocker server; state GPS/selfie lokal hanya
  kesiapan capture, bukan keputusan eligibility. Policy metode tidak di-hard-code.
- [x] Trace Attendance proof -> POST checkin/checkout -> writer -> canonical event
  -> respons -> refresh legacy/v2. Uji penolakan, retry, duplicate, overnight/timezone.
- [x] Refresh status dari respons/read model server; hindari memakai jam browser
  sebagai fakta waktu presensi setelah sukses.
- [x] Trace Leave create/submit/cancel dan status canonical. Jangan menyamakan Leave
  dengan Attendance regularization atau mengubah aturan draft/submit.
- [x] Trace Patrol/Communication action ke owner existing; validasi request_id,
  room/site/tenant scope, error, persist/reload, dan incidental side effects.
- [x] Tambahkan adapter tipis hanya pada legacy jika diperlukan. Defect shared writer
  yang berdampak Mobile dipisahkan untuk koordinasi; jangan refactor lintas domain.

## Phase 3 - Capability & Policy Parity (Legacy Only)

- [x] Legacy mengikuti effective capability yang sama dengan v2 untuk guard_tour,
  patrol_ops, payroll, dan masing-masing fitur communication.
- [x] Disabled/forbidden state harus jelas; role, tenant, Site dan direct URL tetap
  fail-closed. Hide/disable UI tidak menggantikan authorization backend.
- [x] Uji policy ON tanpa addon, policy OFF dengan addon, override Employee atas Site,
  missing/inactive Employee, missing Assignment/roster, entitlement OFF, expired session.
- [x] Nilai domain dibandingkan pada user, tenant, Site, business date/periode dan
  state yang sama; jangan menjadikan compatibility projection sebagai authority baru.

## Phase 4 - Verification dan handoff

- [x] Targeted template/navigation checks dan regression `tests/test_employee_dashboard_v2.py`.
- [x] Disposable read/action parity legacy -> v2 dan v2 -> legacy, termasuk no-write
  pada navigasi serta satu action/satu event saat retry yang sah.
- [x] Relevant Leave, Patrol, Communication dan tenant-scope regressions.
- [x] Attendance/Payroll downstream dan Mobile compatibility bila shared helper/writer
  tersentuh; migration rehearsal hanya bila ada migration terpisah yang disetujui.
- [x] Browser/E2E desktop/mobile, loading/empty/error/retry, hard reload, Back,
  capability denial, duplicate initialization, dan persistence setelah aksi.
- [x] Catat PASS/FAIL/SKIP, root cause, rerun, coverage nyata, dan residual gap.
- [x] Update canonical module documentation setelah behavior diimplementasikan;
  simpan hasil verifikasi sebagai evidence, bukan architecture authority baru.

## Done criteria dan langkah terdekat

Feature selesai setelah navigasi tersambung, UI legacy usable, guard v2/Mobile tetap,
read/action parity terbukti, domain ownership terjaga, dan semua gate relevan lulus.
Tidak perlu endpoint baru apabila reuse existing cukup.

Batch 2/B menyelesaikan readiness dan capability panel legacy dengan adapter GET
`/api/employee/legacy-state`. Adapter tersebut membangun Site-local business date,
keputusan readiness existing, state checkout overnight, compatibility read projection,
dan capability efektif tanpa memakai aggregate Dashboard V2 atau writer baru. Hasil
dan batas verifikasi ada di
[Batch 2 evidence](../../07-EVIDENCE/regression-reports/20260914-employee-legacy-batch2.md).

Batch 3/C menyelesaikan sertifikasi lokal. Ia membuktikan state check-in yang sama
terbaca pada adapter legacy dan payload V2, rehydration setelah reload, keadaan gagal
memuat yang tetap fail-closed sampai refresh berhasil, serta penyembunyian panel
vertical saat capability dicabut pada sesi aktif. Bukti lengkap dan checklist UAT ada
di [Batch 3 evidence](../../07-EVIDENCE/regression-reports/20260914-employee-legacy-batch3.md).

Langkah berikutnya adalah **UAT operator pada device target**, prioritas P1 karena
masih memerlukan GPS/kamera/QR nyata dan acceptance operator. Aman disiapkan dengan
data non-produksi yang disetujui; native Android, perubahan landing login/Home,
entitlement policy, dan deploy tetap memerlukan scope/acceptance terpisah.

## Follow-up yang disetujui: navbar dan Attendance legacy (2026-09-14)

Scope lanjutan dari pengguna mencakup visibilitas tombol floating navbar sesuai
capability, Break In/Out, dan konteks kerja wajib. Navbar memperlakukan `hidden`
secara konsisten terhadap CSS display, menghitung ulang offset panel, dan memulihkan
focus ke tab tersedia saat capability aktif dicabut. Break dan konteks kerja memakai
readiness, proof dan endpoint domain existing; tidak ada schema atau writer baru.

Mandatory browser verification menemukan drift langsung pada shared break
readiness: setelah satu pasangan break selesai, readiness mengizinkan pasangan
berikutnya sementara unique daily-action constraint menolak penyimpanannya dengan
SQL error. Guard `break_completed` menyelaraskan readiness dengan batas persistence
yang sudah berlaku. Ini merupakan koreksi dependency langsung; V2 frontend,
Mobile contract dan schema tetap dipertahankan. Multi-break per hari tidak diaktifkan.

Pencarian gap lanjutan saat itu bersifat read-only. Sisa gap adalah jenis cuti/draft, rincian Work Plan,
Jadwal, laporan rinci dan akses layanan detail. Pengguna kemudian mengotorisasi
penyetaraan fungsi pada 15 September; status implementasi terbaru ada di bawah.

## Penyetaraan fungsi yang disetujui (2026-09-15)

Target kini adalah dua alternatif dashboard dengan kelengkapan fungsi yang sama
untuk akun/hak akses yang sama. Scope freeze awal diperluas secara terbatas untuk
link kembali ke legacy pada header halaman layanan bersama. Home V2 dan login tidak
berubah. Patrol/Guard Tour tetap dikecualikan dari perluasan fitur ini.

- Pilihan cuti native mengikuti policy, dengan Simpan Draft dan Kirim melalui writer
  Leave existing; riwayat submit/cancel memakai guard server yang sama.
- Rincian Work Plan menampilkan tanggal, shift/jam, mode kerja, radius, sumber dan status.
- Shortcut Jadwal menampilkan 10 roster mendatang dari helper bersama.
- Laporan native memakai filter minggu/bulan/rentang, summary dan log yang sama
  dengan V2, termasuk batas tampilan 45 log. Query dijalankan saat laporan diminta.
- Profil, kelengkapan dokumen, payroll, koreksi dan evidence/validasi selfie memakai
  halaman layanan bersama. Link Izin dan cuti menuju Attendance Permission.
- Halaman layanan menyediakan link Dashboard legacy. Perbedaan penempatan panel
  tidak dianggap kekurangan fungsi; tidak ada writer atau owner domain baru.

Sesuai permintaan pengguna, verifikasi tahap ini dibatasi pada pemeriksaan sintaks,
render dan route terarah; tidak mengulang suite besar. Manual UAT menjadi checkpoint
berikutnya (P1): cuti/draft, filter laporan, jadwal dan navigasi kembali pada device.
Hasil uji tahap navbar/break sebelumnya tidak diklaim sebagai bukti perubahan baru.

Verifikasi follow-up: 2 focused smoke test PASS, 0 FAIL, 0 SKIP pada hasil akhir;
JavaScript syntax, Python AST, 4 template Jinja dan `git diff --check` lulus.
Percobaan pertama smoke panel berhenti karena fixture roster tanpa tenant;
fixture diperbaiki memakai helper tenant existing lalu test yang sama lulus.
Belum ada browser/device UAT baru atau pembuktian submit Leave end-to-end tahap ini.
