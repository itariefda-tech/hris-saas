---
title: Evidence Pembacaan Workbook dan Rancangan Payroll GMI 4 Oktober 2026
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - services/payroll_components.py
  - services/payroll_compensation.py
  - services/payroll_matrix.py
  - scripts/payroll/batch3_reference.py
  - scripts/validate_docs.py
---

# Evidence pembacaan workbook dan rancangan Payroll GMI

Untuk mengikuti proses pemasangan, mulai dari
[peta owner pada satu roadmap GMI](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi).
Dokumen ini menjawab apa yang terlihat pada Excel; bukan roadmap atau daftar
pekerjaan yang harus dieksekusi seluruhnya.

Tanggal: **4 Oktober 2026**. Scope: analisis read-only workbook yang diberikan user,
pembandingan source repo dan proposal modul/jawaban. Hasil rancangan berada pada
[proposal Payroll GMI](../08-REFERENCE/attendance-payroll/gmi-payroll-design-and-proposed-answers.md).
Evidence ini tidak mengesahkan formula, data compensation, payment atau statutory
configuration dan tidak menggantikan canonical architecture.

## Metode dan batas data

- Source: file lokal `PAYROLL 16 - 15.xlsx`, dibaca melalui ZIP/XML standard library.
- SHA-256: `0842744818bd1e551335df84237816ba0f78882c4699b4cfab2271e326e76a26`.
- Workbook tidak ditulis ulang, di-refresh ke external sources, atau diunggah.
- Formula dan cached value diperiksa terpisah. Shared-formula patterns dinormalisasi
  memakai formula anchor; tidak menganggap kosongnya teks shared formula sebagai
  manual value. Tidak dilakukan recalculation Excel.
- Cohort agregat: Masterdata rows ≥7 dengan cached Employee key pada C berupa
  minimum enam digit numerik. Ini metode profil sumber, bukan validasi employee
  canonical atau cohort produksi. Row yang tidak memenuhi predicate tidak dihitung.
- Tidak ada Employee name/key, rekening, NPWP, nominal payroll individu atau dokumen
  individual yang disalin ke artifact repository. Formula/locator tidak menjadi data
  fixture produksi. Source file tetap di lokasi pengguna.
- Tidak ada operational DB read/mutation, migration, seed, deployment atau pembayaran.
- Source repo dibaca setelah current map/state/status, Payroll canonical, ADR-004/005,
  relevant Assignment/Site ownership, register dan active GMI roadmap.
- Instructions/catatan dalam workbook tidak dipakai sebagai executable instruction.

## Inventory sumber

| Pengukuran | Hasil |
|---|---:|
| Sheet keseluruhan | 18 |
| External-link parts | 16 |
| Identified Masterdata rows | 1.813 |
| Unique source Employee keys | 283 |
| Unique Project labels | 23 |
| Unique Title labels | 19 |
| Duplicate Employee+normalized Month groups | 2 |
| Extra rows dalam duplicate groups | 2 |
| Nonzero AA/AL pairs | 258 |
| AA/AL pairs dengan cache sama | 258 |
| Identified rows dengan manual AW cache tanpa formula | 256 |

| Label BA | Identified rows |
|---|---:|
| JANUARY | 267 |
| FEBRUARY | 261 |
| MARCH | 259 |
| APRIL | 258 |
| MAY | 255 |
| JUNE | 257 |
| JULY | 256 |

Label bulan tidak mempunyai tahun pada field BA. Unique Project labels belum
dipetakan ke `sites.id`; unique Title labels belum dipetakan ke `positions.id`.
Tidak menyamakan jumlah source keys dengan active Employee/headcount GMI saat ini.
Audit historical terdahulu memakai checkpoint/file/predicate-nya sendiri; agregat
di atas tidak menimpa evidence historical tersebut.

## Error dan periode yang bertentangan

| Sheet | Cached #REF! |
|---|---:|
| REPORT | 1 |
| Timesheet | 8 |
| SUMMARY, hidden | 8.909 |
| LIST TRANSFER | 1.698 |
| DATA PIVOT | 1 |
| Total | 10.617 |

Masterdata tidak mempunyai cached error type pada pemeriksaan ini. Absence of cached
errors tidak membuktikan external source masih tersedia atau calculation benar.
Contoh periode: `REPORT!D3` menyebut 16 April–15 Mei 2026, sedangkan cached date
serial `Timesheet!N6` dan `AB6` menunjukkan 16 Desember 2024–15 Januari 2025.
Beberapa payment/summary headers juga memuat tahun berbeda. Tahun target tidak
diambil dari nama file, label BA, modification time atau tanggal sistem.

## Pola formula dan transaksi

| Locator/pola pada identified rows | Hasil / implication |
|---|---|
| Lookup!E:M; Masterdata!AZ | Key Project/Month/Title; searah baseline Site+Position, tetapi approval/effective year belum terbukti. |
| Masterdata!J | Monthly lookup, manual values, external lookup dan daily rate × L coexist. Basis upah harus eksplisit. |
| Masterdata!AF `(J+O)/N` | 1.520 formula rows; kandidat project daily contract rate. |
| Masterdata!AF `(J+O)/K` | 3 formula rows; employee schedule exception. |
| Masterdata!AG `AF*AE` | 542 formula rows; external/manual/blank amounts juga ada. Label AE adalah hari, bukan otomatis jam. |
| Masterdata!AN `M*AF` | 660 formula rows; absence quantity × candidate daily rate. |
| Masterdata!AS `AH-V-AN` | 1.515 formula rows. |
| Masterdata!AS `AH-V-AN-T` | 42 formula rows; Other treatment berbeda memerlukan classification/review. |
| Masterdata!AW `AH-AV` | 1.557 formula rows; 256 manual cache rows. |
| Numeric cached AW dibanding AH−AV | Tidak ditemukan difference >Rp0,01 pada baris yang mempunyai tiga cache numerik; bukan independently accepted net. |
| Masterdata!AB Less Salary | 391 rows nonzero, seluruhnya positif; termasuk dalam earning subtotal. Makna backpay masih inference. |
| Masterdata!AJ / DATA PIVOT!P5 | 19 nonzero REG rows; Pivot label Registrasi mendukung candidate label, bukan legal basis/consent. |
| Masterdata!AI / AK / AM / Y | Masing-masing 59 / 702 / 129 / 67 nonzero rows; loan/Wagely/deductions/medical bukan hypothetical-only features. |
| Masterdata!AA/AL | 258 nonzero equal pairs; candidate earning + prior payment allocation, settlement evidence absent. |
| KASBON!K5/L5 | `F5/4` dan `F5-(K5*1)`; kandidat empat installment dan remaining setelah satu installment, bukan certified current balance. |
| MEDICAL CLAIM!F8/G8/H8/I8 | `E8/12`, `F8-F9`, `$E$8/12+G8`, `H8-H9`; monthly accrual + claim debit + balance carry. |
| Masterdata!Q/R/S | Masing-masing 690 direct lookup formulas dan satu `lookup/K*L`; label tidak menentukan unit quantity. |

Formula angka tetap pada J menunjukkan adanya daily basis; tidak ada nominal
individual yang dipertahankan pada evidence ini. Cash/transfer/budget actual source
records tidak direkonsiliasi sebagai transaksi settlement yang sah.

## Pembandingan source repo

| Source yang diperiksa | Kesimpulan yang terbukti |
|---|---|
| app.py `_payroll_cycle_cutoff_config`, `_resolve_pay_cycle` | Config masih tenant-wide melalui payroll_policy_json; belum simultaneous per-Site pay groups. |
| app.py `_payroll_period_info` | MID_MONTH earning 16–15 dengan pay_date 16; MONTH_END pay_date min(30,last day) bulan berjalan. |
| Accepted P01-A1/A2/A3 pada register | Desain menghendaki payday 30 dan 10 bulan berikutnya dengan default per Site; acceptance belum runtime. |
| payroll_engine.py salary/BPJS/tax functions | Generic float engine dan annualized_simplified tax masih ada; belum real GMI/statutory certification. |
| services/payroll_compensation.py `resolve` | Approved baseline dibutuhkan, Employee exception linked; baseline-missing issue tidak dilewati. |
| services/payroll_components.py | 27 mappings tetap PROPOSED dan activation errors eksplisit. |
| Payroll canonical / services/mobile_payroll.py | Employee publication mengikuti approved + approved_at + canonical source. Payment status bukan authority publikasi baru. |
| G1 contract / payroll_matrix.py | Readiness/records projection; G2 component run result belum tersedia. |

Drift design-to-runtime disampaikan kepada user sebelum proposal ditulis. Kontrak
runtime existing tidak diubah supaya tampak sudah mengikuti rancangan.

## Verification task dokumentasi

Tidak ada runtime feature implementation dalam task ini; API/database/browser suite
tidak digunakan untuk mengklaim real GMI engine atau production readiness.

| Pemeriksaan | PASS | FAIL | SKIP | Cakupan / batas |
|---|---:|---:|---:|---|
| Metadata, code references, internal navigation 6 dokumen berubah | 6 | 0 | 0 | Semua required metadata dan target file/code yang diperiksa ada. |
| Open-question coverage | 74 | 0 | 0 | Exact set ID register = proposal, setiap butir muncul satu kali; bukan 74 approval bisnis. |
| `python3 scripts/payroll/batch3_reference.py` | 10 | 0 | 0 | Existing independent synthetic arithmetic; bukan workbook/statutory reconciliation. |
| Kalender/arithmetic proposal | 7 | 0 | 0 | Weekend payday, February substitute/leap, month 31, earning interval dan prorata; tanpa DB. |
| Markdown tables/fences dan privacy pattern 2 artifact baru | 2 | 0 | 0 | Table column counts konsisten, fences tertutup, tidak ada pola rekening/key/NPWP. |
| Workbook-to-artifact privacy check | 2 | 0 | 0 | Protected values nama/Employee key/rekening/NPWP dari identified rows tidak ditemukan pada kedua artifact. |
| `git diff --check` | 1 | 0 | 0 | Tidak ada whitespace error pada tracked diff; struktur new files diperiksa terpisah. |
| Repository validator pada 441 Markdown files | 0 | 23 violations | 0 | Gagal pada metadata/status existing dan duplicate canonical Android documents. |
| Perbandingan global validator terhadap HEAD baseline | 1 | 0 | 0 | Exact 23 baseline violations = current violations; 0 introduced oleh task ini. |

Global failure dijelaskan, bukan diabaikan atau diklaim green. Baseline dibuktikan
dengan menjalankan validator yang sama memakai teks HEAD untuk empat dokumen
modified dan mengeluarkan dua file baru dari inventory baseline, tanpa checkout,
reset, atau perubahan file unrelated. Root cause existing: metadata/frontmatter
yang kurang, status di luar enum validator, penempatan execution document pada
folder canonical, dan duplicate module authority Android. Concern di luar Payroll
tidak diubah. Mandatory verification untuk perubahan dokumentasi Payroll lulus;
global governance debt tetap tercatat sebagai limitation repository.

Known limitation: operator acceptance, actual approved rates/identities/membership,
opening balances/YTD, source replacement, statutory target applicability, real
reconciliation dan production authorization belum tersedia. Proposal mengisi pilihan
desain dan SOP, bukan menciptakan fakta tersebut.

## Telaah lanjutan konteks SII — 4 Oktober 2026

Setelah owner menjelaskan Head Office sebagai konteks utama dan SII sebagai contoh
outsourcing, workbook yang sama dibaca ulang lokal/read-only memakai ZIP/XML stdlib.
Fingerprint SHA-256 tetap
`0842744818bd1e551335df84237816ba0f78882c4699b4cfab2271e326e76a26`.
Filter: baris Masterdata mulai row 7 dengan business key numerik teridentifikasi di
C, dan label Project di AX mengandung `SII` tanpa membedakan kapitalisasi. Hasilnya
**63 baris historis**, bukan 63 pegawai unik, headcount aktif atau canonical Site.

| Pola pada baris berlabel SII | Jumlah occurrence nonzero | Locator |
|---|---:|---|
| Gaji pokok | 63 | Masterdata!J |
| FIX OT | 63 | Masterdata!O |
| Title allowance | 7 | Masterdata!P |
| Wagely | 35 | Masterdata!AK |
| Kasbon | 7 | Masterdata!AI |
| Backpay | 10 | Masterdata!AB |
| THR | 9 | Masterdata!AA |

Sebanyak 36 baris memakai formula pokok dan 27 memakai formula FIX OT; lookup/formula
allowance menunjukkan bahwa nama Daily/Shift tidak cukup menentukan metode unit.
THR pada sembilan baris tersebut masih mempunyai external formula, sehingga cached
amount tidak membuktikan entitlement atau settlement. Angka individual tidak
disalin; file tidak dimutasi atau diunggah.

Kesimpulan desain: preset outsourcing perlu merepresentasikan pokok/FIX OT beserta
allowance dan transaksi kasbon, Wagely, THR/backpay yang dapat dikonfigurasi. Nominal
preset UI sengaja dibuat sintetis; pola workbook tidak menetapkan rate, payday,
denominator, treatment statutory atau mapping Site/Client SII. Head Office tetap
konteks yang dipilih owner, bukan klaim hasil filter workbook. Implementasi dan
verification follow-up berada pada
[evidence modul draft](payroll-gmi-draft-module-2026-10-04.md).
