---
title: Evidence Payroll GMI — Modul Rancangan dan Simulasi Draft
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/payroll_design.py
  - static/js/payroll_design.js
  - templates/dashboard/_payroll_design.html
  - templates/dashboard/admin_payroll.html
  - tests/test_payroll_design.py
  - tests/test_payroll_design_browser.py
---

# Evidence modul draft Payroll GMI — 4 Oktober 2026

Owner mengoreksi pendekatan: bangun modul yang bisa disesuaikan belakangan, kedua
skema periode sekaligus, tanpa meminta attendance aktual atau banyak keputusan
operator lebih dulu. Head Office menjadi konteks utama mencoba modul; SII menjadi
referensi pola outsourcing. Instruksi “lanjutkan” melanjutkan implementasi lokal
ini. Mandatnya tidak mencakup gaji/pembayaran nyata atau deployment.

## Hasil dan perubahan arah

Satu [roadmap GMI](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md) tetap menjadi
peta owner: bentuk modul → setup dua skema → simulasi → run/review draft → struktur
pembayaran/laporan → validasi aktual/aktivasi. Gate pengesahan membatasi pemakaian
operasional; tidak menjadi blocker untuk seluruh development. Register, proposal,
spesifikasi P0 dan Payroll canonical mengikuti batas tersebut tanpa menutup fakta
atau acceptance yang belum tersedia.

Global Payroll mempunyai tab **Rancangan & Simulasi**, dengan konfigurasi, komponen
dan hasil. Dua preset memakai angka buatan, bukan nominal Excel individu. GET/POST
`/api/payroll/design-preview` memakai service Payroll yang hanya menerima input
contoh; tidak membentuk domain atau writer payroll baru.

- Dua kalender dihitung bersama, termasuk Februari, leap year, pergantian tahun,
  payday weekend dan hari libur eksplisit.
- Kamus tetap 27 kode existing/PROPOSED; sebelas earning dapat diedit dengan
  metode monthly prorata, payable day, payable shift atau amount.
- Potongan unpaid bulanan, kasbon/other dan alokasi pembayaran THR/Wagely dibedakan;
  daily base tidak dipotong absence lagi. Trace memperlihatkan nilai, faktor dan
  amount per komponen. Saldo contoh sebelum statutory adalah hasil parsial.
- BPJS, PPh21, taxable gross dan final net bernilai null. Keluaran selalu sintetis,
  tanpa official calculation source atau production authorization.
- Draft dapat disimpan di browser per akun/tenant. Reload memuat input, perubahan
  membatalkan hasil lama, request gagal menyediakan retry. Binder keyboard dan
  layout mengikuti palet/Grid Project Workspace.

Telaah lanjutan workbook menemukan 63 **baris historis** berlabel mengandung SII;
pola pokok/FIX OT, kasbon, Wagely, THR/backpay mendukung bentuk preset outsourcing.
Metode, fingerprint, occurrence dan batasnya berada pada
[evidence workbook](gmi-payroll-workbook-review-2026-10-04.md#telaah-lanjutan-konteks-sii--4-oktober-2026).
Tidak ada PII, rekening atau angka payroll individual yang dimasukkan ke fixtures.

## Verification otomatis

Semua mutation tests memakai fixture SQLite `tmp_path` disposable.
`PRESENSI_DB_PATH` import guard terpisah
dan `ENABLE_SEED_DATA=0` memastikan database default repository tidak dipakai.

| Pemeriksaan | PASS | FAIL final | SKIP | Cakupan |
|---|---:|---:|---:|---|
| `tests/test_payroll_design.py` | 38 | 0 | 0 | Arithmetic, dua skema, MONTHLY/DAILY, tanggal/rounding, validasi, access guard dan DB read/write isolation. |
| `test_payroll_gmi_p0_reference.py` + `test_payroll_batch3_reference.py` | 63 | 0 | 0 | Pembanding independen P0 dan Batch 3; seluruh tests unchanged tetap lulus. |
| Batch1 safety, Batch2, Compensation Batch2, Batch3, Source DS5, Cycle Cutoff Settings | 36 | 0 | 0 | Enam file existing: tenant/permission, compensation, readiness/Matrix, approved-source lock dan cutoff/config compatibility. |
| Browser draft + browser Batch3 Matrix | 2 | 0 | 0 | Actual local HTTP/CSRF, tab, save/reload, retry 503, kedua hasil, trace, daily, keyboard, mobile dan Matrix existing. |
| Python compilation tiga file baru + Node syntax | 4 | 0 | 0 | Service/tests Python dan JavaScript; app imported oleh API/integration checks. |
| Delapan dokumen berubah | 8 | 0 | 0 | Metadata, code references, internal file links/anchors, table widths dan fences. |
| `git diff --check` | 1 | 0 | 0 | Tracked diff whitespace. |
| Global docs validator, 444 Markdown | 0 | 23 existing violations | 0 | Exact violations sama dengan HEAD baseline; 0 introduced. |

Total pytest **139 distinct tests PASS, 0 FAIL final, 0 SKIP**; rerun tidak dihitung
sebagai test tambahan. Domain/API/regression run terakhir 74 PASS; reference suite
63 PASS dan browser 2 PASS pada focused runs. Seluruh import guards tidak membuat
database. Screenshot sintetis desktop/mobile diperiksa lokal; artifact temporary
tidak dimasukkan ke repository.

Temuan pada tes awal: assertion “seluruh akses DB dilarang” memblokir guard tenant
canonical, kemudian whitelist yang belum menyertakan `sqlite_master` memblokir
schema existence check guard. Ini defect asumsi fixture, bukan alasan melewati
authorization. Perbaikannya mengizinkan hanya read tenant/schema metadata, menolak
read sumber operasional via SQLite authorizer, menolak write via query-only dan
membandingkan record Payroll/Profile/Timesheet/Overtime sebelum/sesudah. Guards dan
assertion integritas tetap aktif.

Satu browser run menemukan race fixture: `networkidle` selesai sebelum async preview
form dirender. Tes kini menunggu state form visible secara eksplisit sebelum
assertion; rerun 1 PASS. Pemeriksaan screenshot menemukan global light-theme button
CSS menimpa warna primary draft. Selector scoped pada tab/panel diperbaiki mengikuti
palet biru Project; assertion computed style dan browser rerun terakhir 1 PASS.
Tidak ada assertion integritas atau permission yang dikurangi.

Global documentation validator tetap gagal pada 23 baseline violations: metadata/
status/penempatan dokumen existing dan duplicate canonical Android authority.
Perbandingan memakai teks HEAD serta inventory tanpa file baru, tanpa reset/checkout.
Debt lint dokumentasi di luar Payroll tidak diubah; mandatory scope checks lulus.

## Batas checkpoint dan langkah berikut

Modul ini prototype yang dapat dicoba lokal; bukan engine, run, approval atau
payment GMI siap produksi. Save belum ke server/versioned master; tidak ada migration.
Employment preview hanya satu interval, tanpa rate slices/rehire/movement. Hari/shift
eksplisit dipakai sama pada kedua kalender, bukan hasil attendance atau entitlement.
Kandidat absence bukan kebijakan aktif; balances, consent dan settlement belum
divalidasi. Statutory/YTD, actual approved sources, rekonsiliasi dan UAT belum selesai.
Formula Gate tetap BLOCKED untuk pemakaian aktual.

Prioritas berikut: **P0 kontrak konfigurasi versioned dan run/review draft** pada
roadmap yang sama, memakai fixture sintetis. Aman melanjutkan drafting dalam mandat
owner yang ada; data/aktivasi operational mengikuti batas target tersendiri.
