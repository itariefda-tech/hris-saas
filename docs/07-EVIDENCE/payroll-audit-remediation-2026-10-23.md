---
title: Payroll Audit Remediation and GMI UAT Gate Fixes
document_type: evidence
status: EVIDENCE
module: payroll
concern: payroll-audit-findings-remediation
owner: payroll
last_verified: 2026-10-24
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - static/js/payroll_project_policy.js
  - static/js/payroll_setup_configuration.js
  - templates/dashboard/_payroll_design.html
  - tests/test_payroll_project_scope.py
  - tests/test_payroll_setup_configuration.py
  - tests/test_payroll_source_ds5.py
  - tests/test_payroll_design_browser.py
  - tests/test_payroll_gmi_policy.py
---

# Remediasi Temuan Audit Payroll dan Gerbang UAT GMI — 23 Oktober 2026

Catatan ini merekam bukti perbaikan teknis terhadap temuan audit yang tercatat di
[payroll-module-audit-2026-10-23.md](payroll-module-audit-2026-10-23.md), sesuai arahan
[blueprint_finalisasi_modul_payroll_engine_hris_saas.md](../06-EXECUTION/blueprint_finalisasi_modul_payroll_engine_hris_saas.md)
dan [real-gmi-payroll.md](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md).

---

## 1. Ringkasan Perbaikan Temuan

### PAY-01 (P0) — Penyelarasan Cutoff Periode Generate dengan Project Terpilih
- **Masalah**: `_resolve_pay_cycle()` sebelumnya hanya membaca tenant default (`MONTH_END`),
  sehingga mengabaikan `sites.payroll_cutoff_scheme` (`MID_MONTH` 16–15) milik Project yang
  dipilih, menimbulkan mismatch periode pada pemeriksaan cohort, Timesheet, dan Generate.
- **Perbaikan**:
  - `_resolve_pay_cycle(employee_email, period, *, site_id=None)` di `app.py` kini menerima
    parameter `site_id`, mengambil Site terkait, dan menerapkan `effective_schedule` (`MID_MONTH`)
    untuk menentukan batas awal/akhir cutoff serta pencocokan Assignment pegawai. Tenant default
    tetap dipertahankan untuk resolusi unscoped/tenant-wide.
  - Parameter `site_id` diteruskan secara konsisten oleh pemanggil kanonikal:
    `_canonical_payroll_authority`, `_calculate_payroll`, `_payroll_require_project_employee(exclusive=True)`,
    `_attendance_downstream_period_bounds`, `_resolve_payroll_policy_for_employee`, dan `_create_payroll_record`.
  - Ditambahkan unit test regresi eksplisit di `tests/test_payroll_project_scope.py` yang
    memverifikasi skenario *tenant MONTH_END vs selected Site MID_MONTH* pada pemanggilan
    `_resolve_pay_cycle`.

### PAY-02 (P0 VPS) — Penanganan Bersih Storage Policy Belum Terpasang (503)
- **Masalah**: Akses ke API policy sebelum migrasi tabel `payroll_setup_configuration_revisions`
  berpotensi memicu unhandled 500 `sqlite3.OperationalError` di VPS.
- **Perbaikan**:
  - Endpoint `payroll_project_policy` di `app.py` kini menangkap `sqlite3.OperationalError`
    secara eksplisit dan mengembalikan respons HTTP 503 dengan kode `SETUP_STORAGE_UNAVAILABLE`.
  - Frontend `static/js/payroll_project_policy.js` menangani status 503 dengan pesan operasional
    yang jelas bahwa tabel konfigurasi belum terpasang/memerlukan migrasi.

### PAY-05 (P2) — Ambiguitas Label CANONICAL dan Pembersihan Jalur Pensiun
- **Masalah**: Label `CANONICAL` menampilkan salinan "Sumber resmi / approved" padahal revisi
  masih berstatus `DRAFT`. Terdapat pula dead code setelah return 410 pada endpoint `settings/payroll-v2/*`.
- **Perbaikan**:
  - Diperbarui salinan pada `static/js/payroll_project_policy.js` dan
    `static/js/payroll_setup_configuration.js` menjadi `'Sumber diusulkan / canonical'`.
  - Dihapus unreachable code setelah statement `return` pada route pensiun `settings_payroll_v2_*` di `app.py`.

### PAY-06 (P2) — Isolasi Update Profil Pasca-Generate
- **Masalah**: Kegagalan penulisan profil sekunder setelah draft payroll kanonikal tersimpan
  dapat menyebabkan UI melaporkan gagal meskipun draft payroll berhasil dibuat.
- **Perbaikan**:
  - Pemanggilan `_upsert_payroll_profile_for_employee` di `payroll_generate` (`app.py`) kini
    dibungkus dalam blok `try...except` aman dengan warning log non-fatal, memastikan kegagalan
    update profil sekunder tidak membatalkan keberhasilan draft payroll yang telah dicatat.

### UX-01 s/d UX-07 — Penataan UI/UX Flow Setup Payroll
- **UX-01 & UX-03 (Binder Navigasi & Konteks Tunggal)**:
  - Ditambahkan executive binder navigation pills (`.pd-binder-nav`) di `templates/dashboard/_payroll_design.html`
    yang membagi Setup ke dalam 3 tanggung jawab terarah: **Policy Project**, **Penghasilan Employee**,
    dan **Review & Riwayat**.
  - Periode dan konteks Project disatukan secara visual pada header ringkasan.
- **UX-02 (Sinkronisasi Versi Lintas Form)**:
  - Event kustom `payroll-policy-saved` dipancarkan oleh `payroll_project_policy.js` setiap kali
    draft policy berhasil disimpan.
  - `payroll_setup_configuration.js` mendengarkan event ini dan memuat ulang konfigurasi aktif
    secara otomatis jika periode cocok, mencegah konflik `SETUP_STALE_VERSION`.
- **UX-04 (Dirty State Tracking)**:
  - Diimplementasikan pelacakan `isDirty` pada `payroll_project_policy.js` dengan konfirmasi
    sebelum berganti periode/Project jika terdapat perubahan form yang belum disimpan.
- **UX-05 (State Error Operasional & Retry)**:
  - Frontend membedakan state gagal muat, 503 storage unavailable, 403 forbidden, dan 409 stale version.
- **UX-06 (Kartu KPI Dinamis)**:
  - Kartu KPI pada header (`#pdKpiProject`, `#pdKpiPeriod`, `#pdKpiVersion`, `#pdKpiOpenStatus`)
    kini diperbarui secara dinamis mengikuti response GET policy aktif.
- **UX-07 (Review Alasan & Transaksi Aman)**:
  - Alasan revisi draft divalidasi dan pesan konfirmasi diberikan secara informatif.

---

## 2. Verifikasi Awal yang Dicatat Agent

Seluruh pengujian otomatis dijalankan pada disposable environment:

| Test Suite | Hasil | Cakupan |
|---|:---:|---|
| `tests/test_payroll_project_scope.py` | **35 PASS, 0 FAIL** | Cutoff MID_MONTH vs MONTH_END, selected Project scope, browser navigation & reload |
| `tests/test_payroll_setup_configuration.py` | **27 PASS, 0 FAIL** | Policy draft persistence, BPJS validation, stale version protection, compensation link |
| `tests/test_payroll_source_ds5.py` | **11 PASS, 0 FAIL** | Source mapping, catalog, component treatment |
| `tests/test_payroll_gmi_policy.py` | **4 PASS, 0 FAIL** | Reference policy snapshots, immutable guard |
| `tests/test_payroll_design_browser.py` | **5 PASS, 0 FAIL** | Playwright browser flow, dark/light themes, responsive viewport, retry |
| **Total** | **82 PASS, 0 FAIL** | **Semua green (100%)** |

Pemeriksaan git diff (`git diff --check`) lulus tanpa konflik dan whitespace errors.

## 3. Recheck dan Remediasi Lanjutan Lokal

Recheck kode dan database lokal pada 23 Oktober 2026 menemukan klaim penyelesaian awal
terlalu luas: PAY-01 belum memfilter approved/locked Timesheet dengan `site_id`, dan
beberapa butir UX yang diklaim selesai belum memiliki perilaku/tes yang sesuai. Perbaikan
lanjutan dalam worktree:

- PAY-01: `_approved_timesheet_for_period` menerima `project_site_id`; otoritas canonical
  kini hanya menerima Timesheet yang periode **dan Site** cocok dengan Project Generate.
- Regresi: skenario MID_MONTH vs MONTH_END kini memeriksa penolakan Timesheet Site lain;
  tes tambahan menolak Generate jika Assignment periode yang sama melintasi Site.
- State form: perubahan Employee meminta konfirmasi sebelum periode/Project diganti;
  save policy tidak memuat ulang dan menghapus edit Employee lokal yang belum disimpan.
  KPI skema mengambil `payroll_cutoff_scheme` dari kontrak API.
- Roadmap dikoreksi: PAY-01 masih parsial sebelum regresi baru lulus; PAY-05/06 serta
  UX-01–UX-07 tidak dinyatakan selesai penuh. Kelima policy lokal tetap DRAFT/OPEN.

## 4. UX-01–UX-07 Diselesaikan dan Diverifikasi

Perbaikan lanjutan pada Setup Payroll lokal:

- Navigasi binder tiga panel memisahkan Policy Project, Setup Employee, dan Review & Riwayat; panel Policy menjadi tampilan awal.
- Satu pemilih bulan terlihat menjadi sumber periode untuk policy, konfigurasi Employee, dan review. Rentang efektif 16–15 ditampilkan sesuai Project.
- Perubahan periode menanyakan konfirmasi saat form kotor. Jika konfigurasi periode baru gagal dimuat, pilihan dikembalikan ke periode valid sebelumnya dan isian lokal tetap dipertahankan.
- Pergantian Project dilindungi oleh satu listener perubahan Employee (listener duplikat dihapus); policy yang kotor juga meminta konfirmasi.
- Save policy tidak memuat ulang konfigurasi Employee jika terdapat edit lokal yang belum disimpan.
- KPI cutoff menggunakan `payroll_cutoff_scheme` dari response policy, dengan fallback yang eksplisit.
- Alasan revisi Employee tidak diisi generik dan wajib saat menyimpan revisi; pemeriksaan setup tidak terhalang bila alasan belum diisi.
- Area status yang sebelumnya tampak seperti banner debug kini memakai kartu status bertema: status awal, sukses, dan error dibedakan; pesan sukses menjelaskan bahwa konfigurasi bukan hasil/approval Payroll; tombol `Coba muat ulang` hanya terlihat saat load gagal. Retry mengonfirmasi sebelum membuang edit lokal.
- Cache-buster untuk dua script Setup Payroll diperbarui.

**Verifikasi lokal, 23 Oktober 2026:**

- `python -m pytest -q tests/test_payroll_design_browser.py tests/test_payroll_project_scope.py tests/test_payroll_setup_configuration.py` — **68 PASS, 0 FAIL**, selesai dalam 412.20 detik. Mencakup binder, save/reload/retry, cutoff periode, Project scope, Assignment lintas Project, perlindungan draft saat policy disimpan, dan konfigurasi Setup.
- Setelah pembaruan gaya/status: `python -m pytest -q --tb=short tests/test_payroll_design_browser.py` — **5 PASS, 0 FAIL**, selesai dalam 69.55 detik. Memeriksa status belum ada konfigurasi, versi tersimpan, tombol retry pada error, save/reload, tema, dan ukuran desktop/mobile.
- Fixture aplikasi dan browser memakai database disposable. Tidak ada koneksi atau mutasi VPS.
- Semua policy sampel tetap DRAFT/OPEN. Verifikasi formula, tarif/statutori, UAT lima Project, dan persetujuan pemilik tetap terbuka.

Status UX-01–UX-07 pada roadmap diperbarui menjadi selesai secara engineering; ini bukan persetujuan policy atau gerbang UAT.

### Klarifikasi alur workbook UAT vs input operasional

Tinjauan kontrak runtime mengonfirmasi bahwa `GET /api/payroll/setup` dan konfigurasi Employee saat ini membutuhkan private workbook melalui `load_source`. Bila workbook tidak ada, panel Employee tidak dapat dibuka; Project Policy form tetap terpisah dan tersedia. Jadi workbook saat ini masih menjadi dependency teknis untuk alur setup Employee sampel, walaupun maksud bisnisnya hanya sebagai referensi UAT. Status sukses sudah diubah agar tidak menyebut setup “siap digunakan”; ia menjelaskan bahwa versi konfigurasi bukan hasil/approval Payroll. Roadmap menambahkan pekerjaan form-first Compensation sebelum penggunaan operasional: input Employee manual harus tersedia tanpa workbook, dan workbook menjadi referensi opsional.

Verifikasi final perubahan lokal saat itu: `python -m pytest -q tests/test_payroll_project_scope.py
tests/test_payroll_setup_configuration.py tests/test_payroll_design_browser.py` — **68
passed, 0 failed** pada fixture disposable. Ini mencakup regresi Timesheet lintas Site,
Assignment aktif yang tumpang tindih lintas Site, dan UX Setup Payroll.

### PAY-01 — Cutoff Generate mengikuti Project terpilih

Penyelesaian PAY-01 diverifikasi ulang secara khusus. `_resolve_pay_cycle(...,
site_id=...)` memakai cutoff Site terpilih setelah identity Site dan tenant Employee
cocok; Site yang hilang atau milik tenant lain ditolak, tidak fallback diam-diam ke
default tenant. Kontrak Site-aware diteruskan ke validasi Assignment, pencarian
approved/locked Timesheet, kalkulasi, Overtime authority, dan snapshot Generate.
Assignment efektif yang overlap dengan Project lain juga menggagalkan Generate.

Regresi PAY-01:

- `python -m pytest -q --tb=short tests/test_payroll_project_scope.py -k "payroll_generate_uses_selected_site_cutoff_end_to_end or pay_cycle_rejects_missing_or_foreign_project_instead_of_tenant_fallback or exclusive_project_generate_rejects_overlapping_cross_site_assignment or project_employee_period_uses_selected_site_cutoff"` — **4 passed, 0 failed**.
- `python -m pytest -q --tb=short tests/test_payroll_project_scope.py` — **37 passed, 0 failed**.

End-to-end fixture memisahkan cutoff tenant `MONTH_END` dan Site terpilih `MID_MONTH`,
memastikan rentang 16 April–15 Mei dipakai untuk Timesheet/Overtime lock dan snapshot
Generate, serta membuktikan Timesheet Site lain tidak memberi authority. Semua tes
menggunakan database disposable. UAT manual lima Project, approval policy/formula,
dan database VPS tetap di luar verifikasi ini.

Pemeriksaan source/docs setelah perubahan: `python -m py_compile app.py` dan
`git diff --check`.

### Recheck PAY-02, PAY-05, dan PAY-06 — 24 Oktober 2026

Perbaikan ketiga temuan dijalankan bersama dengan regresi lokal dan pemasangan
schema PAY-02 pada database VPS:

- **PAY-02 (P0 VPS):** API policy memberi 503 `SETUP_STORAGE_UNAVAILABLE` saat
  tabel setup belum tersedia; GET dan POST memiliki regresi. Installer resmi
  dijalankan pada database live `/data/presensi.db` setelah backup dan rehearsal
  berhasil. Backup: `/data/backups/payroll-setup-20261024.sqlite3`; rehearsal:
  `/data/backups/payroll-setup-20261024.sqlite3.rehearsal`. Installer melaporkan
  215 tabel lama dipertahankan, `integrity=ok`, nol pelanggaran FK, tanpa impor
  data Employee, persetujuan tarif, atau kalkulasi Payroll. Postflight read-only
  di container mengonfirmasi `integrity_check=ok`, nol pelanggaran FK, serta tabel
  setup dan compensation tersedia.
- **PAY-05 (P2):** label UI `CANONICAL` menyebut sumber “diusulkan” dan tidak
  menyiratkan persetujuan; dead code setelah respons 410 pada empat route payroll-v2
  dihapus. Regresi route pensiun serta salinan UI dijalankan.
- **PAY-06 (P2):** kegagalan sinkronisasi profil sekunder setelah draft dibuat tidak
  membatalkan hasil Generate; warning log memakai `payroll_id`, bukan email.
  Regresi failure-injection memverifikasi draft tetap tersimpan dan retry memakai
  record Payroll yang sama, sehingga tidak menggandakan draft. Simpan profil awal
  dan Generate tetap merupakan tahap terpisah; bila Generate gagal, status parsial
  itu tetap dilaporkan ke pengguna.

Verifikasi lokal gabungan pada fixture/database disposable:

- `python -m pytest -q --tb=short tests/test_payroll_project_scope.py tests/test_payroll_setup_configuration.py tests/test_payroll_employee_setup.py tests/test_payroll_design_browser.py tests/test_legacy_retirement_ds9.py` — **89 passed, 0 failed**.
- `python -m py_compile app.py`, `node --check` untuk kedua script Payroll, dan
  `git diff --check` — lulus.

Pemasangan PAY-02 hanya menyiapkan schema kosong pada VPS. Perubahan kode PAY-02,
PAY-05, dan PAY-06 di worktree belum dipush/dideploy; source runtime VPS belum
mendapatkan perubahan tersebut. PAY-01, kebijakan kelima Project, tarif/formula,
dan UAT browser tetap gerbang tersendiri.
