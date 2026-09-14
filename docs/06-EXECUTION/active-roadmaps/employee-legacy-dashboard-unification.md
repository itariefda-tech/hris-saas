---
title: Employee Legacy Dashboard Entry Point and Unification Plan
document_type: execution
status: DRAFT
module: employee
owner: employee
concern: employee-legacy-dashboard-unification
created_at: 2026-09-13
last_verified: 2026-09-14
verified_against_commit: b24dd97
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

Status: **Phase 0 selesai untuk audit statis dan rancangan; Phase 1-4 belum
diimplementasikan.** DRAFT tetap berarti rancangan target belum tersedia di runtime.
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

Semua baris berikut adalah rancangan, bukan klaim fitur telah dipasang. Link v2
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

- [ ] Rekonfirmasi baseline `origin/dev` dan overlap Gemini sebelum coding.
- [ ] Tambahkan area akses fitur v2 ke legacy, mengikuti matriks dan capability server.
- [ ] Tentukan sumber capability yang konsisten dengan payload v2. Context legacy
  memiliki `employee_access_summary`, tetapi flag vertical-nya belum setara dengan
  `_employee_v2_vertical_access()` yang mempertimbangkan policy efektif.
- [ ] Evaluasi reuse kontrak GET `/api/employee/dashboard-v2` tanpa perubahan kontrak,
  atau context khusus legacy yang hanya memanggil helper existing. API GET ini juga
  menyusun data komunikasi; jangan menganggap semua helper GET bebas write incidental.
- [ ] Endpoint agregat baru **bersyarat**, hanya jika terbukti ada kebutuhan yang tidak
  dapat dipenuhi context/endpoint existing. Catat alasan, consumer, guard, respons,
  freshness, biaya query dan uji parity sebelum memilihnya. Jangan menciptakan kalkulasi
  domain baru atau memperluas akses data.
- [ ] Pertahankan beranda legacy untuk user tanpa entitlement v2. Jangan menampilkan
  link mati/loop redirect atau menggunakan preview untuk melewati guard.
- [ ] Verifikasi keyboard/focus, mobile overflow, loading/error/retry, double init,
  hard refresh, browser Back, dan Home v2 yang tetap menuju v2.

Gate Phase 1: navigasi dan capability terbukti; belum berarti readiness/action parity
atau seluruh pemulihan dashboard telah selesai.

## Phase 2 - Readiness dan Action Path Alignment (Legacy Only)

- [ ] Legacy menampilkan readiness/blocker server; state GPS/selfie lokal hanya
  kesiapan capture, bukan keputusan eligibility. Policy metode tidak di-hard-code.
- [ ] Trace Attendance proof -> POST checkin/checkout -> writer -> canonical event
  -> respons -> refresh legacy/v2. Uji penolakan, retry, duplicate, overnight/timezone.
- [ ] Refresh status dari respons/read model server; hindari memakai jam browser
  sebagai fakta waktu presensi setelah sukses.
- [ ] Trace Leave create/submit/cancel dan status canonical. Jangan menyamakan Leave
  dengan Attendance regularization atau mengubah aturan draft/submit.
- [ ] Trace Patrol/Communication action ke owner existing; validasi request_id,
  room/site/tenant scope, error, persist/reload, dan incidental side effects.
- [ ] Tambahkan adapter tipis hanya pada legacy jika diperlukan. Defect shared writer
  yang berdampak Mobile dipisahkan untuk koordinasi; jangan refactor lintas domain.

## Phase 3 - Capability & Policy Parity (Legacy Only)

- [ ] Legacy mengikuti effective capability yang sama dengan v2 untuk guard_tour,
  patrol_ops, payroll, dan masing-masing fitur communication.
- [ ] Disabled/forbidden state harus jelas; role, tenant, Site dan direct URL tetap
  fail-closed. Hide/disable UI tidak menggantikan authorization backend.
- [ ] Uji policy ON tanpa addon, policy OFF dengan addon, override Employee atas Site,
  missing/inactive Employee, missing Assignment/roster, entitlement OFF, expired session.
- [ ] Nilai domain dibandingkan pada user, tenant, Site, business date/periode dan
  state yang sama; jangan menjadikan compatibility projection sebagai authority baru.

## Phase 4 - Verification dan handoff

- [ ] Targeted template/navigation checks dan regression `tests/test_employee_dashboard_v2.py`.
- [ ] Disposable read/action parity legacy -> v2 dan v2 -> legacy, termasuk no-write
  pada navigasi serta satu action/satu event saat retry yang sah.
- [ ] Relevant Leave, Patrol, Communication dan tenant-scope regressions.
- [ ] Attendance/Payroll downstream dan Mobile compatibility bila shared helper/writer
  tersentuh; migration rehearsal hanya bila ada migration terpisah yang disetujui.
- [ ] Browser/E2E desktop/mobile, loading/empty/error/retry, hard reload, Back,
  capability denial, duplicate initialization, dan persistence setelah aksi.
- [ ] Catat PASS/FAIL/SKIP, root cause, rerun, coverage nyata, dan residual gap.
- [ ] Update canonical module documentation setelah behavior diimplementasikan;
  simpan hasil verifikasi sebagai evidence, bukan architecture authority baru.

## Done criteria dan langkah terdekat

Feature selesai setelah navigasi tersambung, UI legacy usable, guard v2/Mobile tetap,
read/action parity terbukti, domain ownership terjaga, dan semua gate relevan lulus.
Tidak perlu endpoint baru apabila reuse existing cukup.

Langkah berikutnya adalah **Phase 1: navigasi v2 dari beranda legacy dengan capability
server**, prioritas P1 untuk mencegah akses/menu menyesatkan sebelum memperluas UI.
Aman sebagai perubahan web terisolasi setelah overlap diperiksa. Mengganti landing
login/Home v2, mengubah entitlement, memperbaiki shared writer, atau deploy berada di
luar paket Phase 1 dan harus dibahas sebagai scope terpisah.
