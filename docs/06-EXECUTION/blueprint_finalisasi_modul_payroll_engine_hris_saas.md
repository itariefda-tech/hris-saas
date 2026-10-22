---
title: Blueprint Finalisasi Modul Setup Payroll Engine HRIS SaaS - GMI UAT
document_type: reference
status: ACTIVE
module: payroll
last_verified: 2026-10-22
verified_against_commit: worktree
supersedes: []
code_references: []
---
# Blueprint Finalisasi Modul Setup Payroll Engine HRIS SaaS — GMI UAT (Updated)

**Dokumen arahan bisnis dan teknis untuk Codex · Repository: itariefda-tech/hris-saas**
**Prioritas:** Payroll GMI untuk UAT; generalisasi dilakukan setelah UAT. Dokumen ini adalah *baseline* terverifikasi, bukan pengganti inspeksi repositori atau keputusan akhir Finance.

---

## 1. Tujuan, Prioritas, dan Batas Proyek

Tujuan modul ini adalah membuat mesin *payroll* yang bisa menghitung, menjelaskan, merekonsiliasi, dan mengaudit penggajian GMI secara konsisten untuk lima proyek sampel. Jangan langsung membangun mesin *payroll* generik untuk semua perusahaan di Indonesia. Selesaikan kebutuhan GMI terlebih dahulu, validasi melalui UAT, kemudian baru generalisasi berdasarkan pengalaman nyata.

### Prinsip Implementasi
1. **Inspeksi repo aktif dahulu:** Baca arsitektur, model database, *routes*, API, *migrations*, *permissions*, *templates/static*, *calculation flow*, modul payroll existing, dan *existing tests* sebelum memulai. Jangan membuat sistem paralel.
2. **Kesesuaian dengan Baseline:** Cocokkan kondisi repo dengan blueprint dan workbook. Jangan menerima atau menolak baseline secara membabi buta. Target sekitar **80% mengikuti baseline** jika sesuai; adaptasi sekitar **20%** hanya dengan bukti dan alasan tertulis.
3. **Hindari Refactor Luas:** Jangan melakukan *rewrite framework* atau *refactor* besar tanpa alasan. Pertahankan UX aktif. Pendekatan harus GMI-first dan konfigurasi per *project/effective date*, bukan *hardcode*.
4. **Validasi:** *Automated check* cukup ringan dan terarah (syntax, import, route, template/static guard, dan smoke test minimal). Hindari menjalankan *test suite* besar berulang kali tanpa alasan. UAT manual oleh pemilik produk tetap menjadi validasi akhir (checkpoint penerimaan utama).

### Batas yang Tidak Boleh Dilanggar
1. Jangan mengubah data sumber hanya agar angka payroll terlihat cocok.
2. Jangan menyamakan seluruh nilai gaji, tunjangan, jadwal, atau potongan antar proyek.
3. Jangan menganggap semua kolom bernama "Total", "Title", atau "Kesehatan 1" mempunyai arti sama (workbook memiliki nama kolom berulang).
4. Jangan memperlakukan *Less Salary* sebagai potongan gaji.
5. Jangan menghapus data karyawan yang dikecualikan dari UAT; pertahankan rekam sumber dan status pengecualiannya.
6. Jangan mengunci aturan pajak, pembulatan, atau BPJS yang belum terbukti sebagai aturan universal.
7. Jangan mengubah UI/UX modul lain atau memperluas proyek ke payroll global sebelum GMI lulus UAT.

---

## 2. Data Sumber dan Dataset Acuan UAT

Agar Codex tidak mencampur fakta dengan asumsi, setiap aturan payroll perlu diberi status (*Terkonfirmasi*, *Teramati di workbook*, *Keputusan desain sementara*, atau *Perlu validasi*).

*   **File Sumber:** `PAYROLL 16 - 15 (1).xlsx`; salinan original: `sumber_legacy_payroll_16-15_original.xlsx`.
*   **Periode Penggajian:** **16 April–15 Mei 2026** (disebut periode "May"). Jadi payroll GMI tidak boleh otomatis mengasumsikan semua perusahaan memakai tanggal 1 sampai akhir bulan. Periode harus memiliki tanggal mulai dan akhir yang jelas.
*   **Total Baris Sumber:** 86 baris.
*   **Target UAT Aktif:** 84 karyawan.

### Rincian Konteks Lima Proyek

| Proyek | Karyawan | Fokus UAT & Catatan Konteks |
| :--- | :---: | :--- |
| **PMR Bitung** | 25 | Basic Salary Rp5.010.377; FIX OT Rp200.000; Danru Rp300.000; Project Schedule 21 (dipakai sbg basis Corp Rate). Contoh Employee Schedule individu 20. |
| **PMR Cengkareng** | 9 | Basic Salary Rp5.529.876 (Feb–May) vs Rp5.196.761 (Jan); FIX OT Rp200.000; Danru Rp110.000; Project Schedule 21; schedule individu 20–21. |
| **Royalindo** | 7 | Basic Salary Rp5.010.377; FIX OT Rp200.000; Danru Rp300.000; Project Schedule 21. <br> *Kasus Khusus:* Istiyanah dengan Schedule individu 27 (harus di-warning/cek roster, bukan otomatis auto-reject). Terdapat Odih Loan Rp500.000 Feb-May = Rp2.000.000 (belum membuktikan kit loan lunas, periksa histori potongan tanpa asumsi). |
| **Papertech** | 35 (dari 37) | Basic Salary Mei bervariasi (Rp3.737.482 / Rp4.004.582 / Rp8.000.000); FIX OT 0; Project Schedule 24. <br> Tunjangan jabatan: Danru Rp500.000, Wadanru Rp150.000, OP Timbang Rp500.000. <br> Empat Danru punya *Daily* Rp300.000 berbasis kehadiran/tugas. Ada lembur eksternal (*Less Salary*). |
| **Toro** | 8 | Mapping komponen, aturan proyek, hasil gaji, dan potongan harus diverifikasi sesuai sumber. |

### Pengecualian UAT (Papertech)
Dua karyawan Papertech dikecualikan dari UAT aktif, namun **jangan dihapus** (simpan sumber asli, alasan pengecualian, dan statusnya untuk audit):
1. **Topan Laksana Mulya** — ID `2201010300466`, baris sumber REPORT 1111.
2. **Johan Untung** — ID `2201010300465`, baris sumber REPORT 1116.
*Alasan:* Keduanya memiliki anomali berupa potongan BPJS Kesehatan karyawan sebesar Rp37.374,82 sementara nilai benefit/kontribusi perusahaan nol. Jangan mengarang koreksi.

### Header dan Lineage (Pemetaan Kolom Ganda)
Kolom dengan nama ganda harus dipetakan secara eksplisit berdasarkan **posisi kolom + sheet/project**, bukan sekadar teksnya:
*   `D` / `K` (Title): Kolom D = Role/Title jabatan; Kolom K = Title Allowance (Tunjangan Jabatan).
*   `U` / `AJ` (Total): Kolom U = Total Allowance; Kolom AJ = Total Deduction.
*   `AG` / `AH` (Kesehatan 1): Konteks Papertech, AG = Deduction 1 (Employer/Perusahaan), AH = Deduction 2 (Employee/Karyawan).
*Wajib menyimpan file, sheet, source row/column/header, transform, canonical code, reviewer, dan timestamp.* Catatan sumber menyebut 23 nominal report components + 3 operational variables + 5 calculated totals/rates, rekonsiliasi katalog sebelum finalisasi.

---

## 3. Alur Kerja Payroll Engine dan Model Konseptual

Codex perlu memetakan alur ini ke struktur aplikasi yang sudah ada dengan menggunakan entitas repo yang setara.

1. **Setup & Periode (Payroll Period & Scope):** Setup periode, kebijakan proyek (*project policy*), katalog komponen, profil kontrak karyawan, dan *statutory policy*.
2. **Ambil Data Sumber (Snapshot):** Tarik *snapshot* kontrak/gaji pokok, jabatan, *attendance/roster*, penugasan (*employee assignment*), lembur yang disetujui, pinjaman, kebijakan BPJS, dan pajak.
3. **Validasi Data:** Cek exception (data hilang, ID ganda/kosong, *source row* tak terpetakan, *salary/policy* tidak tersedia, jadwal mismatch, anomali payer, dan pengecualian UAT).
4. **Hitung Komponen (Calculate):** *Calculate with policy version* untuk Gaji pokok + tunjangan + Daily + lembur reguler + lembur eksternal + potongan + kontribusi perusahaan + PPh 21. Simpan *calculation lines* dan *formula version/source lineage*.
5. **Rekonsiliasi & Audit:** Bandingkan (*reconcile*) nilai *workbook* (*source value*) dengan *engine value*. Simpan delta, toleransi, rincian rumus dan input.
6. **Review, Approval, & Publish:** Workflow: `DRAFT → PREPARED → CALCULATED → VALIDATION_REQUIRED / READY_FOR_REVIEW → APPROVED → LOCKED → PUBLISHED`.
7. **Post-Lock Adjustment:** *Lock* bersifat *immutable*. Perubahan pasca-lock (*roster*, komponen, dll) harus melalui mekanisme *adjustment run* terpisah agar histori *payroll* lama tidak berubah diam-diam.
8. **Report & Export:** Laporan berdasarkan akun, proyek, periode, dan hak akses.

### Security & Hak Akses
Tegakkan *account/project scope* di server. Sediakan *permission* terpisah untuk aktivitas *setup, calculate, review, approve, lock, publish, adjust, export*. Wajib ada log audit perubahan *before/after*, aktor, alasan, persetujuan, dan kalkulasi ulang.

---

## 4. Katalog Komponen Payroll GMI

Buat katalog komponen *payroll* terpusat (konfigurabel per proyek, periode, jabatan, kontrak, *effective date*). Jangan menganggap setiap komponen berlaku universal.

| Komponen | Perlakuan dalam Engine | Status & Catatan |
| :--- | :--- | :--- |
| **BASIC_SALARY** | Pendapatan dasar | Nilai berbeda antar proyek, periode, kontrak. |
| **FIX_OT** | Nominal tetap (masuk rumus Corp Rate) | Terkonfirmasi untuk pola PMR Bitung. |
| **TITLE_ALLOWANCE** | Tunjangan jabatan | Nominal berbeda menurut proyek/jabatan. |
| **DAILY** | Pendapatan berbasis kehadiran/tugas | Khusus 4 Danru Papertech Rp300.000 (bukan otomatis tanpa syarat). |
| **REGULAR_OVERTIME** | Lembur reguler berdasarkan Corp Rate | Rumus pola teramati: `OT Day × Corp Rate`. |
| **LEMBUR_EKSTERNAL** | Pendapatan lembur eksternal | **Alias sumber: Less Salary**. Bukan potongan. |
| **BPJS_HEALTH_EMPLOYER** | Kontribusi perusahaan (Deduction 1) | Biaya perusahaan, **tidak** mengurangi net salary. |
| **BPJS_HEALTH_EMPLOYEE** | Potongan karyawan (Deduction 2) | Mengurangi net salary. |
| **JAMSOSTEK_EMPLOYER** | Kontribusi perusahaan (Deduction 1) | Biaya perusahaan, pisahkan dari potongan karyawan. |
| **JAMSOSTEK_EMPLOYEE** | Potongan karyawan (Deduction 2) | Mengurangi net salary. |
| **PPH21** | Potongan pajak karyawan | Tahap terpisah. Formula/perlakuan butuh validasi (belum disahkan). |
| **ABSENCE_DEDUCTION** | Potongan ketidakhadiran | Dasar hitung dikonfigurasi (pola teramati: `Absen × Corp Rate`). |
| **LOAN_DEDUCTION** | Potongan kewajiban karyawan | Harus terhubung ke ledger kewajiban perlengkapan. |
| **WAGELY / SALARY_ADVANCE** | Potongan kasbon / tarik gaji awal | Hanya jika ada bukti transaksi sah. Pisahkan dari kit loan. |
| **OTHER_EARNING / DEDUCTION** | Pendapatan/potongan tambahan disetujui | Wajib ada jenis, nominal, sumber, dan alasan. |

**Metadata Wajib Setiap Komponen:**
Kode tetap/kanonis, nama tampilan, jenis (*earning, deduction, employer contribution, informational*), basis nominal (*fixed, rate, qty × rate, prorata, formula*), aturan berlaku, pihak penanggung (perusahaan/karyawan), status masuk *Corp Rate*, status pengurang *Net Payable*, prioritas perhitungan, aturan pembulatan, masa berlaku, dan jejak audit.

---

## 5. Rumus Payroll: Pola Dikonfirmasi dan Diobservasi

### 5.1. Dikonfirmasi Pengguna

**A. Corp Rate (PMR Bitung)**
$$ \text{Corp Rate} = \frac{\text{Basic Salary} + \text{FIX OT}}{\text{Project Schedule}} $$
*   Contoh (Bitung): (Rp5.010.377 + Rp200.000) / 21 = Rp248.113,190476.
*   *Project Schedule* (contoh: 21) = dasar pembagi Corp Rate, absen, lembur.
*   *Employee Schedule* individu (contoh: 20) = jadwal kerja; **tidak** otomatis menggantikan Project Schedule sebagai pembagi Corp Rate.
*   *Note:* Pola ini cocok untuk proyek lain, tetapi **jangan** jadikan universal tanpa konfigurasi dan rekonsiliasi sumber.

**B. Papertech — Lembur Eksternal (*Less Salary*)**
*   *Less Salary* = Lembur yang dihitung terpisah, perlakukan sebagai pendapatan lembur eksternal. Jangan kurangi gaji.
*   Kode kanonis: `LEMBUR_EKSTERNAL`. Pertahankan *Less Salary* sebagai alias audit.
*   Total sampel Mei (7 entri): Rp4.504.421,95. Jangan hitung ulang/double-count dengan lembur reguler.

**C. BPJS / Jamsostek (Papertech & Bitung)**
*   Deduction 1 = Kontribusi Perusahaan (*Employer*), menambah biaya perusahaan, tidak mengurangi gaji net.
*   Deduction 2 = Potongan Karyawan (*Employee*), mengurangi gaji net.

### 5.2. Pola Observasi (Perlu Direkonsiliasi Ulang / Belum Disahkan)

**A. Gaji Pokok, Pendapatan, Net Payable**
*   $$ \text{Base Earnings} = \text{Basic Salary} + \text{Allowances} $$
*   $$ \text{Gross Payable} = \text{Base Earnings} + \text{Regular Overtime} + \text{External Overtime} + \text{Other Earnings} $$
*   $$ \text{Total Deduction} = \text{Displayed Deductions} + \text{Loan from Masterdata} $$
*   $$ \text{Net Payable} = \text{Gross Payable} - \text{Total Deduction} $$ *(Pastikan Employer Contribution tidak masuk ke pengurang Net Payable karyawan)*.

**B. Lembur Reguler dan Potongan Absen**
*   $$ \text{Regular Overtime} = \text{OT Day} \times \text{Corp Rate} $$
*   $$ \text{Absence Deduction} = \text{Absen} \times \text{Corp Rate} $$
*   *Validasi:* Absen tak boleh negatif, Schedule > 0. Simpan variabel (*OT Day, Corp Rate, Absen*), jangan hanya hasil akhir.

**C. Papertech — Daily untuk Danru (Desain Sementara / UAT Sign-off Wajib)**
*   4 Danru mendapat *Daily* Rp300.000 berbasis *attendance* (tugas), bukan *flat rate*.
*   Kandidat desain: $$ \text{Daily Pay} = \text{Daily Full Amount} \times \frac{\text{Eligible Duty Days}}{\text{Scheduled Days}} $$
*   Jika belum terbukti atau data penugasan tidak sah/lengkap, tandai *review* (jangan otomatis 0 atau bayar penuh).

**D. Belum Disahkan (Jangan Menebak)**
*   Formula PPh 21, metode *rounding*, proporsionalitas *Daily*, validasi hukum tarif BPJS terkini (gunakan nominal input sumber jika masih nominal), pelunasan pinjaman seragam otomatis.

---

## 6. BPJS Kesehatan, Jamsostek, dan PPh 21

### BPJS & Jamsostek
1. Pisahkan secara ketat *Employer Contribution* (Deduction 1) dan *Employee Deduction* (Deduction 2).
2. Jika sumber berupa nominal, simpan nilai sumber sebagai input & hasil engine sebagai pembanding (jangan hitung ulang pakai persentase kecuali basis tarif dikonfirmasi).
3. Exception jika potongan karyawan muncul tanpa data pendukung (seperti kasus Topan/Johan).
4. Laporkan terpisah per proyek: Karyawan aktif, total kontribusi perusahaan, total potongan, *exception*, dan selisih engine vs workbook.

### PPh 21 (Tahap Tersendiri)
*   Pembahasan belum mengonfirmasi formula, basis pajak, PTKP, metode TER, dan *annualization*.
*   Maka: PPh 21 harus dikonfigurasi sebagai **tahap perhitungan tersendiri**.
*   Pisahkan nilai sumber dari hitung engine.
*   Jika belum lengkap, tandai perlunya *review*. Untuk UAT, pertahankan nilai nominal *workbook* sebagai pembanding sumber.
*   Cocoknya total gaji (Net) **bukan** bukti bahwa perhitungan PPh 21 di engine benar. Harus divalidasi pihak berwenang GMI.

---

## 7. Ledger Pinjaman Seragam (Kit Obligation) & Wagely

### Kewajiban Perlengkapan Kerja GMI
Kebijakan: Karyawan baru berutang +/- Rp2.000.000 untuk seragam/perlengkapan. Pembayaran bisa bertahap (potongan payroll), langsung, atau *hybrid*. Estimasi Rp2 juta ini **bukan** nilai terverifikasi mutlak tiap orang.
*   **Struktur Ledger:** Wajib menggunakan sistem *ledger* kewajiban karyawan, dipisahkan dari Wagely/Advance kasbon generik.
*   Catat: Karyawan/proyek, jenis alat, nilai awal berbukti, *acknowledgement*, cicilan payroll, pelunasan langsung (+ receipt), total saldo, *dispute*, dan log.
*   **Aturan Wajib:** Jangan memotong ganda. Jangan mengasumsikan pinjaman Odih otomatis = utang seragam/lunas tanpa bukti. Engine dilarang mengarang nominal cicilan tanpa persetujuan.

---

## 8. Pembulatan, Presisi Uang, dan Jejak Audit

*   Gunakan tipe desimal/presisi tinggi untuk akumulasi uang/rate (contoh hasil presisi: Rp92.931.740,31054647). Jangan gunakan floating-point biner biasa.
*   Jangan membulatkan *Corp Rate* terlalu awal; rekonsiliasi harus bisa menunjukkan selisih akibat pembulatan eksplisit.
*   **Jejak Audit Minimal:** Untuk tiap baris, simpan *payroll run*, proyek, kode, nilai input/sumber, dasar hitung, *formula version*, hasil sebelum/sesudah pembulatan, referensi data, status validasi, dan alasan koreksi.

---

## 9. Validasi, Workflow, dan Laporan UAT

Modul harus menghasilkan laporan (*scoped exports*) untuk penelusuran dari agregat proyek hingga detail karyawan:
1. **Payroll Register:** Karyawan, proyek, base salary, total pendapatan/potongan, net payable.
2. **Rekap per Proyek:** Headcount, total pendapatan/potongan, *employer cost*.
3. **Rekap BPJS/Jamsostek:** Terpisah antara beban perusahaan vs potongan karyawan.
4. **Rekap PPh 21:** Nilai, basis, status validasi, selisih.
5. **Rekap Lembur:** Pemisahan OT reguler & eksternal (*Less Salary*).
6. **Rekap Absensi:** Schedule individu vs Project Schedule, absen, rate.
7. **Rekap Pinjaman/Kit:** Saldo awal, potongan, saldo akhir.
8. **Exception Report:** ID kosong/ganda, anomali komponen, sumber vs engine delta, BPJS mismatch.
9. **Reconciliation Report:** Nilai workbook vs engine, toleransi, selisih, status review per periode/proyek.

### Kriteria Kelulusan Rekonsiliasi
*   Headcount UAT aktif 84 (25+9+7+35+8). Tidak ada *double count*.
*   Lembur eksternal tidak dihitung ganda & bukan potongan. Kontribusi perusahaan tidak mengurangi *Net Payable*. Saldo pinjaman cocok dengan ledger.
*   Selisih workbook vs engine dapat dijelaskan. PPh 21 dan pembulatan ditandai jelas statusnya.

---

## 10. Tahapan Implementasi Codex (Batches)

Kerjakan secara bertahap (*batch*); perhatikan *checkpoint* sebelum melanjutkan.

### Batch 1: Fondasi
*   **Phase 1 — Audit Arsitektur:** Inspeksi repo aktif, identifikasi *modul payroll existing, models, services, API, templates*, kontrak attendance/roster/timesheet.
*   **Phase 2 — Mapping Data Sumber:** Buat *gap map* (`MATCH / PARTIAL / GAP / CONFLICT / NOT APPLICABLE`). Petakan header ganda, 84 aktif, 2 exception. Catat adaptasi/file.
*   **Phase 3 — Katalog & Konfigurasi:** Sesuaikan katalog/kebijakan proyek secara fleksibel (payer, rate, jenis komponen, versi aturan).
*   *Checkpoint:* Dokumen mapping/gap tersedia, sistem komponen dapat dilacak, **belum ada refactor luas**.

### Batch 2: Kalkulasi
*   **Phase 4 — Kalkulasi Service:** Bangun *calculation pipeline* (presisi desimal, aturan urutan, *snapshots*, dan *formula lineage*).
*   **Phase 5 — Attendance & Pola Spesifik:** Integrasi data kehadiran, implementasikan lembur eksternal (*Less Salary*), hitung OT/Absen, dan bangun logika penugasan *Daily* (berstatus review).
*   **Phase 6 — BPJS, PPh21, & Ledger:** Pisahkan kontribusi employer vs potongan employee. Siapkan tempat/metode PPh 21 sesuai konfigurasi. Bangun *ledger* kewajiban seragam terhubung ke payroll.
*   *Checkpoint:* Hasil kalkulasi dapat direproduksi dari input sumber, formula/engine value vs source value siap direkonsiliasi.

### Batch 3: Laporan & UAT
*   **Phase 7 — Register & Exception:** Bangun *Reconciliation Report*, rincian karyawan, rekap beban perusahaan vs beban karyawan, laporan ledger, dan *exception report*.
*   **Phase 8 — Workflow & Finalisasi:** Gunakan alur *approval* existing. Terapkan mekanisme *lock* yang *immutable*, *post-lock adjustment*, pencetakan *payslip*, serta jejak audit aktor perubahan.
*   **Phase 9 — UAT Handoff:** Lakukan inspeksi *smoke test* minimum, rute/template *guard*. Jangan jalankan *test suite* masif berulang tanpa fokus. Susun daftar selisih/rekonsiliasi lalu serahkan ke pengguna.
*   *Checkpoint:* UAT handoff, hasil rekonsiliasi dan daftar komponen yang belum disahkan (PPh 21, rounding rules, tax) tercatat dengan sangat jelas.
