---
title: Payroll module audit and GMI UAT gate, 23 October 2026
document_type: evidence
status: EVIDENCE
module: payroll
concern: full-module-audit-gmi-uat
owner: payroll
last_verified: 2026-10-23
verified_against_commit: fa6f58d1a6ecd8d5dd1eada4be9c0e92b3cc80a2
---

# Audit Payroll dan gerbang UAT lima Project GMI

## Putusan checkpoint

**UAT form policy lokal dapat dilanjutkan secara terbatas. UAT Generate, Approve,
dan hasil gaji GMI belum siap.** Jangan memakai tombol **Profil & Generate Existing**
sebagai engine GMI. Lima Project memiliki identitas canonical `sites.id` dan periode
`MID_MONTH`; pemetaan Project bukan blocker. Audit ini hanya membaca database lokal
dan skema VPS. Tidak ada nilai policy, tarif, Payroll, atau data personal yang
diubah dalam audit.

Posisi roadmap: Batch 2 Phase 1–3 masih parsial; review lima Project dan binding
policy ke snapshot belum selesai. Batch 3 belum dimulai. Formula Gate dan Phase J/K/O
tetap blocked. Status `USER_CONFIRMED` pada referensi sumber/form draft tidak sama
dengan approval policy atau otorisasi Payroll run.

## Cakupan dan bukti

- Ditelusuri: lima tab Global Payroll (Panduan, Setup, Sumber Data, Profil &
  Generate Existing, Records Existing), JS → HTTP → route → service → tabel →
  response/reload; Compensation, canonical Timesheet/Overtime dan `payroll_engine.py`.
- `app.py` memiliki 42 pasangan path/metode yang memuat `payroll` menurut inventory
  decorator statis; **tidak ditemukan pasangan path/metode ganda di file ini**.
  Alias `/api/payroll/readiness` dan `/matrix` berbagi satu handler secara sengaja.
  Ini bukan pembuktian bebas duplikasi pada seluruh blueprint/plugin runtime.
- Pembacaan SQLite `presensi.db` dengan `mode=ro`: tenant GMI (ID 2) memiliki lima
  sampel Site ID 6–10 dengan `MID_MONTH`; masing-masing satu revisi Mei 2026 v1
  `DRAFT`, tanpa status project-policy terisi, dan 17 komponen `UNRESOLVED` per
  revisi. Ada lima reference snapshot. Extract private lima Project ada di
  `instance/private/gmi-payroll-extracts-20261022/`; keberadaan file belum
  membuktikan rekonsiliasi employee, kesesuaian rumus, atau approval.
- VPS `ssh ovh` dibaca tanpa mutation: checkout pada `fa6f58d1`, container sehat,
  tetapi tabel `payroll_setup_configuration_revisions` **tidak ada** pada database
  aktif container. `deploy.sh` secara eksplisit tidak menjalankan migration.
- Dokumen otoritas: [Payroll](../05-MODULES/payroll.md),
  [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md),
  [roadmap GMI](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md), dan
  [register keputusan](../08-REFERENCE/attendance-payroll/payroll-decision-signoff-register.md).

## Verifikasi otomatis

`python -m pytest -q tests/test_payroll_project_scope.py
tests/test_payroll_setup_configuration.py tests/test_payroll_source_ds5.py
tests/test_payroll_design_browser.py tests/test_payroll_gmi_policy.py`:
**81 PASS, 0 FAIL, 0 SKIP** pada fixture/database disposable. Cakupan termasuk
scope Project, policy draft/versioning, authority Timesheet/Overtime dan alur
browser Setup. Tes yang ada memeriksa periode Project pada selector serta Generate
canonical secara terpisah; belum ada regresi yang memadukan *tenant MONTH_END +
selected Site MID_MONTH + Generate*, sehingga PAY-01 tetap open walau suite hijau.
`git diff --check` lulus untuk perubahan dokumentasi.

## Temuan berurut menurut dampak

### PAY-01 — P0 — periode Generate tidak mengikuti Project terpilih

`_payroll_project_period()` (`app.py:75132`) memakai `sites.payroll_cutoff_scheme`
untuk cohort, profile dan tampilan Project. Namun `_payroll_require_project_employee(...,
exclusive=True)`, `_canonical_payroll_authority()` dan `_calculate_payroll()` memakai
`_resolve_pay_cycle()` (`app.py:74995`) yang mengambil
`tenant_settings.pay_cycle_cutoff.payroll_schedule`. Tenant GMI saat audit masih
`MONTH_END`, lima Site sampel `MID_MONTH`. Untuk label Mei, UI Project memakai
16 April–15 Mei, sedangkan jalur Generate/otoritas resmi berpotensi memakai
1–31 Mei. Ini bisa menolak employee yang sah, mengambil Timesheet periode lain,
atau menulis draft dengan periode berbeda dari yang diperiksa operator.

**Gerbang:** blokir UAT Generate/Approve lima Project. Selaraskan resolver canonical
pada `site_id` yang telah divalidasi untuk seluruh pemeriksaan cohort, Timesheet,
Overtime dan snapshot perhitungan; tambah regresi tenant-vs-Site cutoff yang berbeda
serta assignment lintas Project. Jangan mengubah default tenant sebagai jalan pintas.

### PAY-02 — P0 untuk UAT online — schema Setup belum terpasang pada VPS

Route `GET/POST /api/payroll/setup/policy` membaca
`payroll_setup_configuration_revisions` sebelum membentuk contract (`app.py:9873`);
database live container belum memiliki tabel itu, sehingga API policy akan
`SETUP_STORAGE_UNAVAILABLE`/503. Database lokal memiliki tabel dan lima draft.
Deploy source biasa tidak memasang schema; menjalankan migration pada data live
memerlukan rencana backup, rehearsal, pemeriksaan FK, dan keputusan eksekusi
terpisah. **Ini tidak memblokir UAT form pada database lokal.**

### PAY-03 — P1 — kelima policy May masih kerangka kosong

Lima revisi v1 hanya `DRAFT`; project-policy status belum diisi dan komponen masih
`UNRESOLVED`. Tidak ada keputusan per Project/periode yang bisa dipakai engine.
Form menerima bukti sumber dan status observed/confirmed tetapi tidak menyediakan
approval lifecycle policy. `USER_CONFIRMED` di form adalah catatan operator, bukan
otorisasi formula. Tinjau extract dan workbook per Project, isi hanya nilai berbukti,
dan simpan field yang belum terbukti sebagai observed/open.

### PAY-04 — P1 — policy dan GMI reference belum tersambung ke writer

`services/payroll_gmi_policy.py` hanya reference/snapshot `REVIEW_REQUIRED`;
tidak diimpor writer `app.py`. `POST /api/payroll/generate` memakai input profil
legacy dan `payroll_engine.py`; ia tidak membaca revisi policy GMI atau snapshot
referensi. Readiness matrix membaca upstream tetapi tidak menjadi gate transaksi
Generate GMI. Karena itu hasil Payroll existing bisa terlihat lengkap walaupun
formula/tarif GMI belum diterima. Label UI “Existing” sudah memisahkan alur, tetapi
operator harus menghindari approval itu sebagai penerimaan GMI.

**Gerbang:** selesaikan PAY-01 dan review PAY-03, lalu binding revision policy ke
reference snapshot, rekonsiliasi source-to-engine, acceptance H/I, dan desain run
gate J/K sebelum GMI real calculation.

### PAY-05 — P2 — ambiguitas label dan jalur pensiun

Form komponen menawarkan label `CANONICAL` sebagai “Sumber resmi / approved”
(`static/js/payroll_project_policy.js:87`) walau seluruh revisi Setup selalu
`DRAFT`. Ubah copy pada batch UI berikut agar tidak terbaca sebagai approval.
Endpoint Work Plan Review lama masih terdaftar (`app.py:10813`, `10871`), tetapi
service transition melempar `legacy_work_plan_review_retired`; kontrol Payroll V2
di Settings mengembalikan 410 dengan code tidak terjangkau setelah `return`
(`app.py:100724` dst.). Tidak ditemukan writer GMI kedua. Retired route perlu
consumer audit sebelum removal; bukan penghalang form policy lima Project.

### PAY-06 — P2 — write profil dan Generate tidak atomik

Browser menyimpan profile lebih dahulu (`static/js/payroll_workspace.js:554`),
kemudian memanggil Generate; server Generate juga menulis ulang profile sesudah
menulis draft (`app.py:9601`). Kegagalan pada langkah kedua meninggalkan profile
baru walau Payroll belum jadi, dan kegagalan profile server setelah insert draft
berpotensi membuat UI melaporkan gagal meski draft ada. UI sudah memberi pesan
untuk sebagian kasus dua transaksi. Tambah idempotensi/receipt dan pengujian
failure injection sebelum memakai flow ini pada run GMI.

## Matriks kelima Project untuk UAT form lokal

| Project | `sites.id` | Policy Mei 2026 | Keputusan berikutnya |
|---|---:|---|---|
| PMR Cengkareng | 6 | v1 DRAFT, semua status Project open | Cocokkan Schedule/rate observed dengan sumber |
| PMR Bitung | 7 | v1 DRAFT, semua status Project open | Catat bukti Corp Rate yang dikonfirmasi; tarif/tanggal tetap diverifikasi |
| Royalindo | 8 | v1 DRAFT, semua status Project open | Verifikasi formula/rate observed |
| Toro | 9 | v1 DRAFT, semua status Project open | Pertahankan formula/rate open sampai terbukti |
| Papertech | 10 | v1 DRAFT, semua status Project open | Pisahkan lembur eksternal dan BPJS; Daily/tax tetap open |

## Urutan lanjut yang dapat ditinjau

1. **Prioritas P0 teknis:** perbaiki PAY-01 pada jalur Generate dengan fixture
   MID_MONTH Project dan tenant MONTH_END, termasuk browser, API, persistence dan
   reload. UAT form draft lokal boleh berjalan paralel secara manual.
2. **Prioritas P0 operasional lokal:** isi dan periksa policy Mei pada lima Project
   dari extract private dan audit workbook; tidak ada auto-promote status observed.
3. **Prioritas P1:** hubungkan versi policy terverifikasi dengan snapshot reference,
   rekonsiliasi komponen per employee dan exception Papertech; jangan aktifkan net
   atau approve GMI dari draft.
4. **Sebelum UAT online:** rehearsal migration schema pada salinan disposable dari
   live database, backup dan postflight; pemasangan schema live adalah keputusan
   operasi tersendiri. Deployment dokumentasi/kode tanpa migration tidak menutup
   PAY-02.

## Batas audit

Inventory route bersifat statis. Pemeriksaan data GMI hanya agregat read-only dan
tidak mencocokkan nominal atau identitas employee dari workbook privat. UAT
browser automated memakai fixture sintetis, bukan login tenant GMI/database live.
Audit ini tidak mengesahkan aturan PPh21/BPJS, formula, tarif, payment atau payslip.
