---
title: Employee V2 impact of legacy policy authoring freeze
document_type: evidence
status: AUDIT-COMPLETE-CUTOVER-GAPS-OPEN
module: employee/work-rules
last_verified: 2026-09-28
verified_against_commit: c77015c
---

# Employee V2 — dampak pembekuan Policies / Leave Policy

## Batas pengujian

Operator menjalankan UAT online. Pengujian agent memakai SQLite disposable di
`D:/Github/hris-saas-v2-policy-audit/.tmp`, tanpa mengubah database, konfigurasi,
atau deployment online. Worktree audit dibuat dari release `c77015c` agar tidak
bertabrakan dengan pekerjaan pada worktree lain.

Saklar yang diuji adalah `LEGACY_EMPLOYEE_POLICY_WRITES_ENABLED`: `0` membekukan
authoring Policies/Leave Policy; `1` membuka authoring. Saklar ini tidak mematikan
resolver regulasi lama dan tidak mengaktifkan cutover tenant. Skenario cutover
menggunakan preflight, backup fixture, migration apply, serta Capability SITE
yang sengaja berlawanan dengan nilai policy lama.

## Temuan cutover yang direproduksi

### P1 — Guard Tour / Patrol memakai authority berbeda antara Home dan akses halaman

Home `/api/employee/dashboard-v2` mengganti availability dengan Capability ketika
cutover aktif (`app.py:_employee_dashboard_v2_payload`). Tetapi
`_employee_dashboard_v2_allowed_page_keys`, `_render_employee_v2_guardtur_group`,
dan `_render_employee_v2_patrol_group` masih membaca
`_employee_v2_vertical_access`, yang memakai Attendance Policy lama.

- Capability Guard Tour ON, policy lama OFF: Home menampilkan `guard_mission`,
  partial Guard Tour `404`, halaman penuh `302` kembali ke Home.
- Capability Guard Tour/Patrol OFF, policy lama ON: Home menyembunyikan fasilitas,
  tetapi partial dan halaman penuh Guard Tour maupun Emergency tetap `200`.
- Kedua arah terjadi dengan saklar `0` dan `1`.

Dampak: fasilitas yang diizinkan tidak dapat dibuka, sementara fasilitas yang
dinonaktifkan masih dapat dibuka melalui URL langsung. Bukti terakhir adalah
akses halaman/partial; keberhasilan write/scan patrol tidak diuji dan tidak
diklaim. Ini bukan bukti kebocoran lintas tenant.

### P1 — Metode presensi V2 masih mengikuti policy lama

`_employee_dashboard_v2_attendance_method_config` membaca Work Plan/Attendance
Policy dan tidak memproyeksikan Capability. Nilai ini dirender oleh
`employee_v2_page.html` ke hidden input metode, badge, serta panel GPS/QR.

Reproduksi: Capability GPS ON, QR OFF, Selfie OFF; policy lama GPS OFF, QR ON,
Selfie ON. API V2 tetap mengirim `effective_method=qr`, `allow_gps=0`, `allow_qr=1`.
Sementara endpoint readiness QR menolak dengan HTTP `409`, blocker
`CAPABILITY_DISABLED` pada `attendance.qr`. Perilaku identik dengan saklar `0/1`.

Dampak: UI dapat mengarahkan Employee ke metode yang sudah dinonaktifkan,
sehingga presensi tertahan meskipun metode lain diizinkan Capability. Enforcement
backend tetap berjalan; ketidaksinkronan UI tidak membuka bypass check-in.

### P2 — Pilihan cuti V2 masih mengikuti Leave Policy lama

`_employee_dashboard_v2_permission_payload` memanggil
`_resolve_leave_policy_for_user` lalu `_leave_type_option_payload` tanpa proyeksi
Capability. Template `employee_v2_page.html` memakai `permission.type_options`.
Sebaliknya, `_submit_employee_leave` memeriksa Capability dan memakai
`_leave_policy_with_employee_capabilities` sebelum membuat request.

Reproduksi: `leave.annual` ON pada Capability, annual OFF pada policy lama.
API capability menyatakan ON; POST draft annual diterima `200`; form V2 hanya
menawarkan `permission`, `sick`, `special`. Hasil sama dengan saklar `0/1`.

Dampak: fasilitas cuti yang sudah diberikan melalui Capability tidak dapat
dipilih dari form V2. Reload tetap membaca sumber yang sama; masalah bukan cache.

## Pemeriksaan yang sudah lulus

- Perubahan saklar `1 → 0` tidak mengubah projection fasilitas, capability,
  navigasi, atau method configuration Employee pada fixture yang sama.
- Readiness tetap menolak metode QR yang dimatikan oleh Capability.
- Leave draft → submit → cancel serta queue lifecycle tetap berfungsi.
- Unit guard checkout dan break-end tetap mempertahankan jalur penutupan.
- Scope precedence, schema upgrade, dan read-only shadow report lulus.
- Test Break lama memakai TENANT OFF setelah writer Break Schedule membuat SITE
  ON. SITE memang lebih spesifik daripada TENANT. Fixture diperbaiki menjadi
  override SITE pada Site yang sama; test lengkap kemudian lulus. Tidak ada
  perubahan resolver, permission, atau pelonggaran assertion.

## Hasil eksekusi

- Suite OFF: `test_employee_dashboard_v2.py`,
  `test_admin_employee_v2_connectivity.py`, `test_employee_policy_uat_freeze.py`,
  dan `test_employee_capability_full_migration.py`: **53 PASS, 5 FAIL, 0 SKIP**
  dari 58 test, 812.81 detik. Termasuk browser lintas dashboard serta kontrak
  Android Attendance.
- Suite ON pembanding: `test_employee_dashboard_v2.py` dan
  `test_admin_employee_v2_connectivity.py`: **48 PASS, 4 FAIL, 0 SKIP** dari
  52 test, 764.57 detik. **Seluruh 52 test yang sama menghasilkan outcome
  identik dengan suite OFF**. Empat failure adalah fixture Break, dua marker
  UI lama, dan ukuran CSS CRLF. Kedua suite dimulai sebelum koreksi fixture.
- Probe tiga gap cutover, masing-masing pada saklar `0/1`: **0 PASS, 6 FAIL**.
- Probe direct entry Guard Tour/Patrol OFF pada saklar `0/1`: **0 PASS, 2 FAIL**.
- Invariance projection, rejection QR, Phase 1 guards/schema, dan Leave lifecycle:
  **9 PASS, 0 FAIL, 0 SKIP**.
- Rerun fixture Break pada scope yang benar dengan saklar `0`: **1 PASS**.
- Rerun writer-freeze test setelah lock database lokal: **1 PASS** tanpa
  perubahan kode aplikasi atau assertion.

### Lima failure suite OFF

1. `test_employee_v2_break_buttons_follow_event_based_break_scope`: fixture
   TENANT OFF kalah dari SITE ON. Perbaikan fixture dan rerun dijelaskan di atas.
2. `test_employee_v2_phase3_to_phase6_pages_are_capability_gated`: mengharapkan
   teks `Attendance Action` yang sudah dihapus. Test baru
   `test_employee_v2_attendance_announcement_and_camera_controls_contract`
   justru mewajibkan teks itu tidak ada. Ini konflik ekspektasi test, bukan
   bukti halaman gagal dimuat akibat freeze.
3. `test_employee_v2_phase9_field_polish_accessibility_and_offline_states`:
   mengharapkan asset version `home-facility-icons-20260630`; template memakai
   `home-facility-control-r2-20260916`. Failure pada marker lama, bukan respons
   HTTP atau pemuatan asset yang rusak.
4. `test_employee_v2_final_hardening_assets_and_guardrails`: ukuran CSS lokal
   CRLF 67,262 bytes melewati batas 65,000. Git blob/LF berukuran 64,889 bytes;
   2,373 CRLF menjelaskan selisih persis. Guard ukuran tidak portabel terhadap
   checkout Windows. Batas ukuran tidak dilonggarkan.
5. `test_uat_freeze_blocks_admin_and_client_writers_without_changing_data`:
   SQLite `database is locked` saat setup `_db_connect` menjalankan
   `PRAGMA journal_mode=WAL`, sebelum assertion writer. Rerun terisolasi lulus.
   Ini contention database disposable; sumber lock/thread spesifik belum
   dibuktikan. Tidak ada bukti lock pada database online dari pengujian ini.

JUnit disimpan di `.tmp/v2-freeze-suite.xml`, `v2-cutover-probes.xml`,
`v2-disabled-direct-entry.xml`, `v2-freeze-recovery.xml`,
`v2-break-correct-scope.xml`, `v2-freeze-lock-rerun.xml`, dan
`v2-writes-enabled-suite.xml` pada worktree audit. Perbandingan otomatis berada
di `.tmp/v2-impact-summary.json`.
Semua angka di atas adalah per-run; jangan dijumlahkan sebagai test unik.

## Kesimpulan dan tindak lanjut

Pembekuan authoring tidak sama dengan menghapus ketergantungan runtime pada
Policies/Leave Policy. Tiga celah di atas adalah gap cutover yang sudah ada dan
terjadi pada kedua nilai saklar, bukan regresi khusus akibat saklar `0`.
Pengujian release sebelumnya membuktikan pembekuan writer dan kontrak backend;
itu belum membuktikan keselarasan semua UI/route V2 ketika nilai Capability dan
policy lama bertentangan.

Prioritas berikutnya P1: samakan projection metode presensi dan guard halaman
Patrol/Guard Tour dengan Capability setelah cutover, lalu samakan pilihan Leave.
Pertahankan regulasi, entitlement, tenant isolation, checkout/break recovery,
serta history. Perbaikan lokal masih satu domain; deploy perbaikan adalah langkah
rilis berikutnya. Penghapusan policy lama belum layak berdasarkan hasil ini.

Audit selesai; kesiapan migrasi UI V2 **belum lulus**. Delapan assertion
reproduksi gap tetap gagal secara nyata dan tidak diubah menjadi skip/xfail.
Perubahan tersimpan hanya sebagai test fixture, test reproduksi, dan laporan
lokal. Tidak ada perubahan `app.py`, template, JavaScript, regulasi, database
online, push, promosi, maupun deployment pada audit ini.
