---
title: Payroll GMI v8 baseline review and roadmap alignment
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-24
verified_against_commit: 017eab2a
code_references:
  - services/payroll_gmi_policy.py
  - services/payroll_setup_configuration.py
  - services/payroll_compensation.py
  - static/js/payroll_setup_configuration.js
---

# Payroll GMI v8 — review sumber dan posisi implementasi

Tanggal: 24 Oktober 2026, lokal `hris-saas-1`. Scope: membaca workbook baru,
mencocokkan kontrak terhadap code, memperbarui blueprint/roadmap dan pointer canonical.
Tidak ada mutation operational database, import employee, schema migration, approval,
SSH/VPS, push, deployment atau perubahan source workbook.

## Sumber dan pembacaan

- [Workbook v8](../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx).
- SHA256: `d60af1b7b1a8b5412f172522c17ca11d7c6527a9df85741c2b64bc3fd335e671`.
- Inventory/read-only scan: 41 sheet, seluruh cached cells dibaca. Pembacaan mendalam
  terhadap master, decisions, audit lintas Project, salary/rate master, reconciliation,
  attendance/schedule, payer, external OT, kit proposal dan excluded archive.
- Prioritas aturan di workbook: `41_Engine_Master` → `35_Decision_Queue` → audit/detail
  terkini; sheet audit awal yang menyebut hanya Bitung atau tiga Project adalah riwayat.
- Scope golden sample: Mei 2026, 16 April–15 Mei; histori mencakup Januari–Juli.
  Koreksi jawaban sebelumnya: Mei bukan bulan terakhir semua data workbook.
- Proposal/instruksi workbook diperlakukan sebagai bahan rancangan; label FIX/FINAL
  tidak menjalankan approval aplikasi, operational import atau deployment.

## Trace aturan v8 ke rancangan repo

- **ENG-01/02/08:** default Project × role × periode, kontrak Employee dapat berbeda;
  BASE/FIX_OT/POSITION_ALLOWANCE terpisah. `28_Rate_Lookup_5P!A21:J24,A41:J42,A55:J56,A89:J95,A118:J119`
  memuat default Mei. Lookup role bukan bukti employee cohort. Compensation existing
  memiliki SITE_POSITION_RATE, EMPLOYEE_RATE, EMPLOYEE_EXCEPTION dan dated resolution.
  UI form-first serta pemakaian default sebagai template eksplisit masih belum selesai.
- **ENG-03/04/05/06/18:** Project Schedule 21/21/21/24/21; Corp Rate=(BASE+FIX_OT)/Project
  Schedule; absence/regular backup OT memakai quantity × rate. Employee Schedule 27
  tidak otomatis error/prorata. `calculate_pmr_corp_rate` runtime tetap PMR-only;
  versi lintas lima Project masih GAP. Source OT bukan izin bypass authority ADR-005.
- **ENG-07:** Daily empat Danru Papertech adalah entitlement Rp300.000 per periode,
  prorata eligible duty days / scheduled days sebagai keputusan desain. Histori 20/20
  records penuh/Absen=0 belum membuktikan prorata parsial. Masih perlu rule version,
  eligibility contract dan UAT sintetis partial/missing/zero schedule.
- **ENG-09:** payer terpisah; individual enrollment/zero/mismatch perlu review.
  Excel benefit perusahaan dan Deduc1 saling offset; normalized cash/employer-cost
  bridge wajib mencegah penambahan/potongan net dua kali. Rate statutory belum disahkan.
- **ENG-10:** external OT Papertech earning sudah masuk source Gross. Tujuh item aktif
  total Rp4.504.421,947976878. Belum ada audited source OT terpisah; development adapter
  bisa berjalan, posting final memerlukan dates/approval/source key/overlap control.
- **ENG-11/12/13:** kit default Rp2 juta hanya setelah issue+agreement+approval;
  DIRECT/PAYROLL/HYBRID, cicilan per individu, saldo lintas transfer, no auto final-pay
  sweep. Wagely terpisah. Saldo individual historis tidak disimpulkan dari empat potongan.
  Proposal tabel bukan schema runtime; project_id pada proposal harus canonical site_id.
- **ENG-14/15:** Loan Masterdata tersembunyi di REPORT wajib explicit line item;
  Total Deduction=printed deductions+Loan; Net=Gross+regular OT−Total Deduction.
  Setiap imported Loan tetap perlu klasifikasi/otorisasi; tidak otomatis kit.
- **ENG-16/17:** PPh21 compliance terpisah; Decimal intermediate, final output rounding
  versioned. V8 tidak menetapkan metode rounding universal; app HALF_UP_IDR pilihan
  draft tidak boleh diklaim sebagai default v8 yang sudah disahkan.
- **ENG-19:** 86 source rows; 84 aktif, dua excluded tetap arsip. Excluded bukan deletion
  request, antrean auto-fix, atau contoh enrollment exception sah.

## Verifikasi aritmetika independent, bukan engine UAT

Input: `29_Rekonsiliasi_5P!A5:AG90`, cached numeric values, dibaca read-only dengan
openpyxl. Perhitungan ulang menggunakan Python Decimal dari string angka; tidak
menggunakan kolom hasil hitung/delta workbook sebagai expected yang dipercaya.
Expected adalah kolom nominal sumber. Toleransi analisis Rp0,000001, bukan rounding
payslip/transfer. Tidak mengubah source cells atau menggunakan database aplikasi.

- Corp Rate: source H vs `(E+F)/G` — **86 PASS**, max delta ~Rp3,34e-11.
- Gross: source L vs `E+K` — **86 PASS**, max delta Rp1e-9.
- Regular OT: source P vs `O×(E+F)/G` — **86 PASS**, max delta ~Rp6,67e-11.
- Potongan absen: source S vs `AE×(E+F)/G` — **86 PASS**, max delta ~Rp3,34e-10.
- Total deduction: source X vs `V+W` — **86 PASS**, max delta Rp1e-9.
- Net: source AA vs `L+P−X` — **86 PASS**, max delta Rp1,1e-9.
- Total **516 arithmetic checks PASS, 0 FAIL, 0 SKIP**. Enam rumus masing-masing
  mencakup 86/86 sumber; population status 84 INCLUDED dan 2 EXCLUDED.
- Included counts: Bitung 25, Cengkareng 9, Royalindo 7, Papertech 35, Toro 8.
- Missing/nonzero edge cases dan authorizations tidak diuji oleh kecocokan aritmetika.
  Nilai sumber bukan approved/locked Timesheet, enrollment evidence atau tax test vector.
- Sheet `32_Odih_Loan_Source!C17` berisi cached `#VALUE!`; dipertahankan sebagai source
  anomaly, tidak dipakai sebagai nominal/aturan/saldo. Gap historis non-blocking untuk
  core; jangan menyatakan seluruh workbook bebas error. 40 sheet lain tidak memuat
  cached error cell standar yang terdeteksi oleh scan.

## Drift yang dikoreksi pada dokumen

1. Referensi aktif diganti ke v8; workbook Codex Reference lama tetap historical.
2. Toro bukan lagi tanpa informasi: Mei BASE Rp5.010.377, FIX_OT Rp200.000,
   Danru allowance Rp110.000, Project Schedule 21.
3. Batas desain “hanya PMR confirmed” diganti default lima Project berbukti v8;
   PMR-only code tetap dijelaskan sebagai gap implementasi yang belum ditutup.
4. Daily dan kit tidak lagi pertanyaan bisnis umum yang harus diulang. Statusnya
   keputusan desain sumber dengan acceptance/verification tersisa, bukan USER_CONFIRMED
   atau application APPROVED yang boleh dipalsukan untuk melewati guard.
5. Koreksi risiko double count: external OT sudah dalam Gross sumber dan employer
   benefit harus dipasangkan dengan offset saat dibandingkan dengan normalized cash net.
6. Body roadmap tetap menyimpan history bertanggal. Section v8 dan NEXT EXECUTABLE BATCH
   menjadi pointer aktif; 1/15 lama tidak digunakan sebagai persentase terkini.
7. Current UI tidak lagi memiliki KPI redundan; status/range badge ada di panel periode.
   Evidence sesi UI terdahulu: satu focused browser PASS. Tidak diulang untuk perubahan MD.

## Posisi dan urutan tindak lanjut

Setup/policy draft adalah engineering checkpoint existing. Core engine v8 lima
Project, refresh private source lineage, policy-to-calculation binding, item/ledger,
engine reconciliation, operational approval dan UAT belum selesai. Keberadaan workbook
baru tidak me-refresh extract, fingerprint, policy revision atau database secara otomatis.

**P1 — form-first Compensation + policy evidence v8**, lokal disposable fixtures.
Alasan: owner harus dapat memasukkan kontrak individu tanpa Excel sebelum engine
menerima input operasional. Reuse APIs/tables/resolver existing; default role sebagai
pilihan eksplisit, simpan EMPLOYEE_RATE berbeda untuk dua employee berjabatan sama,
maintain dates/reasons/approval. Mapping kelas design default perlu kontrak yang jelas.
Sesudah itu reference engine versioned dan refreshed 84-row reconciliation, lalu
external items/ledger/report dan manual UAT. Statutory dependency membatasi aktivasi
final, bukan alasan menghentikan engineering komponen inti.

## Batas verifikasi sesi dokumentasi

Source values/cached arithmetic dan current code diperiksa; tidak mengklaim UI/runtime
UAT baru, resolver approval gate PASS, Formula Gate PASS atau perubahan data lokal.
Tidak ada pytest suite atau test file baru: scope MD + read-only workbook.
Pemeriksaan akhir: diff whitespace, link file/anchor yang ditambah, workbook checksum
unchanged, source trace dan checklist coherence. Hasil: 100 local file links valid, 3 anchor links baru valid, tidak ada conflict marker pada empat dokumen, checksum v8 tidak berubah, dan `git diff --check` PASS. Tidak ada software-test/UAT baru yang diklaim.
