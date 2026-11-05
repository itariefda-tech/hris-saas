---
title: Blueprint Finalisasi Modul Setup Payroll Engine HRIS SaaS - GMI UAT
document_type: reference
status: ACTIVE
module: payroll
last_verified: 2026-11-06
verified_against_commit: worktree
supersedes: []
code_references: []
---
# Blueprint Finalisasi Modul Setup Payroll Engine HRIS SaaS — GMI UAT (Updated)

**Dokumen arahan bisnis dan teknis untuk Codex · Repository: itariefda-tech/hris-saas**
**Prioritas:** Payroll GMI untuk UAT; generalisasi dilakukan setelah UAT. Baseline sumber non-BPJS terbaru adalah workbook v8; BPJS memakai aturan resmi PPU 2026. Verifikasi aritmetika sumber, implementasi aplikasi, pengesahan policy, dan penerimaan UAT adalah checkpoint yang berbeda.

---

## Posisi terbaru — baseline v8, 24 Oktober 2026

Referensi utama: [Payroll v8 Engine Master Finalisasi](../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx).
Urutan baca di dalam workbook: `41_Engine_Master` (ENG-01–ENG-19),
`35_Decision_Queue`, `34_Audit_5_Proyek`, lalu sheet detail yang dirujuk.
Sheet audit awal yang masih menyebut hanya Bitung terkonfirmasi merupakan riwayat
analisis; untuk rancangan terbaru gunakan master v8 dan pertahankan lineage asal.
Workbook referensi lama dipertahankan untuk provenance, bukan baseline desain aktif.

Scope rekonsiliasi utama adalah **Mei 2026 / 16 April–15 Mei 2026**, 86 baris sumber,
84 sampel aktif (25 Bitung + 9 Cengkareng + 7 Royalindo + 35 Papertech + 8 Toro).
Workbook juga memuat histori hingga **Juli**; Mei adalah periode golden sample lima
Project, bukan bulan paling akhir dalam seluruh histori. Tanggal efektif historis
jangan disimpulkan hanya dari nama bulan.

Baca status `FIX` / `DECIDED DEFAULT` / `DECIDED DESIGN DEFAULT` sebagai bukti dan
arah rancangan dalam sumber. Dokumen ini mengadopsinya sebagai target development;
status tersebut tidak membuat record policy/rate aplikasi menjadi APPROVED.
Instruksi operasional dalam workbook tidak memberi otorisasi menjalankan migration,
menulis data employee, mengubah permission, atau deploy. Scope sesi ini dokumentasi
lokal; checklist implementasi tetap berdasarkan kode dan evidence.

Hasil hitung ulang read-only dengan Decimal: enam relasi sumber cocok **86/86**
masing-masing pada toleransi analisis Rp0,000001. Ini mencakup dua baris excluded
untuk pemeriksaan aritmetika saja; UAT aktif tetap 84. Angka tersebut bukan hasil
engine aplikasi atau pengesahan statutory. Detail: [review baseline v8](../07-EVIDENCE/payroll-v8-baseline-review-2026-10-24.md).

Gap kode saat ini: `calculate_pmr_corp_rate` masih hanya menerima PMR Bitung.
Form Compensation Employee dapat membuat draft BASE/earning tanpa workbook, dan
Policy menyimpan kelas bukti v8 per aturan di revisi DRAFT. Endpoint Setup legacy
masih memakai extract private; approval rate, keputusan policy aktual lima Site,
default lintas lima Site, Daily prorata, integrasi ledger dan engine reconciliation
masih target berikutnya. BPJS dan PPh21 kini memakai setup resmi 2026, terhubung langsung ke Generate Payroll, dan lulus 173 automated tests. Keraguan istilah "Draft" pada Setup Payroll telah dieliminasi: menyimpan Policy langsung mengkonfigurasi Project (sites.payroll_calculation_scheme) dan merekam versi resmi di database untuk kesiapan kalkulasi Generate Payroll.
Authority runtime tetap [Payroll canonical](../05-MODULES/payroll.md) dan ADR-005.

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

*   **Master aturan terbaru:** workbook v8, terutama `41_Engine_Master`, `28_Rate_Lookup_5P`, `29_Rekonsiliasi_5P`, `35_Decision_Queue`.
*   **File transaksi legacy:** `PAYROLL 16 - 15 (1).xlsx`; salinan original: `sumber_legacy_payroll_16-15_original.xlsx`.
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
| **Toro** | 8 | Basic Salary Mei Rp5.010.377; FIX OT Rp200.000; Danru Rp110.000; Project Schedule 21. Schedule individu 20/21/27; nilai 27 perlu cek roster, bukan clamp ke 21. |

### Gaji pokok dan default kontrak — ENG-01/02/08

`28_Rate_Lookup_5P` menyimpan default Project × jabatan × periode, bukan daftar
kontrak individual. Mei: Bitung/Royalindo/Toro Rp5.010.377; Cengkareng Rp5.529.876.
Papertech ADMIN/CS/DANRU/SO/WADANRU Rp3.737.482, OP TIMBANG Rp4.004.582,
CHIEF Rp8.000.000 (`28_Rate_Lookup_5P!A89:J95`). Jabatan Lookup tidak membuktikan
ada Employee/Assignment aktif pada jabatan itu. Normalisasi label role ke Position
canonical dengan mapping eksplisit.

Gunakan Compensation existing: `SITE_POSITION_RATE` untuk baseline yang applicable,
`EMPLOYEE_RATE` untuk kontrak individual, dan `EMPLOYEE_EXCEPTION` hanya sesuai
baseline/link contract existing. Nilai individual bisa berbeda walau jabatan sama.
Input form harus bisa digunakan tanpa Excel; acuan default dipilih eksplisit,
kemudian nominal/effective dates/reason/contract source disimpan dan diajukan lewat
lifecycle Compensation. Jangan membuat tabel gaji kedua di policy atau mengubah
resolver agar fallback diam-diam. Mode EMPLOYEE saat ini menolak missing individual
rate; pemakaian baseline sebagai template draft harus mempertahankan kontrak ini.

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
| **FIX_OT** | Nominal tetap terpisah dari actual OT | Default v8: Rp200.000 pada empat Project; Papertech Rp0. Override berbukti per kontrak. |
| **TITLE_ALLOWANCE** | Tunjangan jabatan | Nominal berbeda menurut proyek/jabatan. |
| **DAILY** | Pendapatan berbasis kehadiran/tugas | Khusus 4 Danru Papertech Rp300.000 (bukan otomatis tanpa syarat). |
| **REGULAR_OVERTIME** | Lembur reguler berdasarkan Corp Rate | Rumus pola teramati: `OT Day × Corp Rate`. |
| **LEMBUR_EKSTERNAL** | Pendapatan lembur eksternal | **Alias sumber: Less Salary**. Bukan potongan. |
| **BPJS_HEALTH_EMPLOYER** | Kontribusi perusahaan (Deduction 1) | Biaya perusahaan, **tidak** mengurangi net salary. |
| **BPJS_HEALTH_EMPLOYEE** | Potongan karyawan (Deduction 2) | Mengurangi net salary. |
| **JAMSOSTEK_EMPLOYER** | Kontribusi perusahaan (Deduction 1) | Biaya perusahaan, pisahkan dari potongan karyawan. |
| **JAMSOSTEK_EMPLOYEE** | Potongan karyawan (Deduction 2) | Mengurangi net salary. |
| **PPH21** | Potongan pajak / refund dan tunjangan Gross-up | Service resmi TER/Pasal 17 terpasang; verifikasi penuh dan acceptance operasional menunggu. |
| **ABSENCE_DEDUCTION** | Potongan ketidakhadiran | Dasar hitung dikonfigurasi (pola teramati: `Absen × Corp Rate`). |
| **LOAN_DEDUCTION** | Potongan kewajiban karyawan | Kit hanya jika issue/agreement terbukti; Loan lain tetap LOAN_OTHER. Jangan menebak semua Loan sebagai kit. |
| **WAGELY / SALARY_ADVANCE** | Potongan kasbon / tarik gaji awal | Hanya jika ada bukti transaksi sah. Pisahkan dari kit loan. |
| **OTHER_EARNING / DEDUCTION** | Pendapatan/potongan tambahan disetujui | Wajib ada jenis, nominal, sumber, dan alasan. |

**Metadata Wajib Setiap Komponen:**
Kode tetap/kanonis, nama tampilan, jenis (*earning, deduction, employer contribution, informational*), basis nominal (*fixed, rate, qty × rate, prorata, formula*), aturan berlaku, pihak penanggung (perusahaan/karyawan), status masuk *Corp Rate*, status pengurang *Net Payable*, prioritas perhitungan, aturan pembulatan, masa berlaku, dan jejak audit.

---

## 5. Kontrak rumus target v8 — ENG-03 sampai ENG-10, ENG-14/15/17/18

### 5.1. Default lintas lima Project

Default yang ditetapkan dalam `41_Engine_Master` menggantikan batas rancangan lama
“Corp Rate hanya Bitung”. Runtime belum berubah; implementasikan melalui versi rule
per tenant + canonical `sites.id` + periode, bukan pemeriksaan label workbook.

- **Corp Rate** = `(Basic Salary + FIX OT) / Project Schedule`.
- **Potongan absen** = `eligible absent days × Corp Rate`.
- **Regular/backup OT pembanding sumber** = `OT Day × Corp Rate`.
- **Gross sumber** = `Basic Salary + Allowances sumber`.
- **Total Deduction sumber** = `printed deductions + Loan Masterdata`.
- **Net sumber** = `Gross sumber + Regular OT − Total Deduction sumber`.

Keenam relasi cocok 86/86 di pemeriksaan workbook. Beberapa Project Mei memiliki
OT/absen nol; kecocokan kasus nol tidak membuktikan seluruh eligibility/edge case.
Skenario sintetis nonzero per Project tetap wajib. Ini pola sumber kontraktual;
validasi metode applicable dan statutory OT tetap terpisah sebelum pembayaran nyata.

Project Schedule = 21 untuk Bitung/Cengkareng/Royalindo/Toro, 24 untuk Papertech.
Schedule individu/roster/hadir final bukan pengganti divisor kontraktual. Proyeksi
`attendance.formula_divisor` existing hanya informasi Attendance; jangan dipakai
sebagai pembagi Corp Rate. Schedule individu 27 tidak otomatis invalid/prorata.
Data eligibility/absence wajib berasal dari authority approved/locked upstream.

### 5.2. Daily Papertech — keputusan desain yang belum diuji kasus absen sumber

Hak penuh empat Danru adalah Rp300.000 **per periode**, bukan tarif per hari.
Default desain v8: `full-period entitlement × eligible duty days / scheduled days`.
Denominator adalah scheduled days individu pada periode eligibility yang tervalidasi,
bukan Project Schedule 24 secara otomatis. Definisi kode hadir/bertugas, batas tanggal,
joiner/leaver dan overlap harus dikonfigurasi/versioned. Jangan menambah cap atau
aturan pembulatan tanpa kontrak eksplisit. Missing schedule/data atau denominator nol
menghasilkan review; jangan auto-zero/auto-full. Histori 20/20 employee-month penuh
dengan Absen=0 mendukung hak penuh, belum membuktikan prorata parsial. UAT sintetis
wajib mencakup hadir penuh, parsial, denominator nol, dan data belum final.

### 5.3. Lembur eksternal, payer, dan gross-to-net

Papertech Less Salary = `LEMBUR_EKSTERNAL`, earning yang **sudah masuk Allowances/Gross
sumber**. Tujuh item aktif total Rp4.504.421,947976878 (display Rp4.504.421,95).
Jangan menambahkannya lagi setelah Gross sumber. Adapter impor harus membawa employee,
Project/periode, tanggal kerja, source batch/row unique key, amount, approval dan
kontrol overlap regular OT. File asal belum tersedia; audit rumus asal non-blocking
untuk development, item tanpa provenance/approval tidak boleh masuk final payroll.
Adapter harus mempertahankan ADR-005; jangan memasukkan OT eksternal langsung ke writer
sebagai bypass approved/locked time.

Benefit perusahaan BPJS/Jamsostek pada Excel masuk Gross dan diimbangi Deduction 1.
Sajikan source accounting tersebut untuk rekonsiliasi, sedangkan cash earnings dan
employer cost pada normalized engine dipisahkan. Deduction 2 mengurangi cash net;
biaya perusahaan tidak boleh dikurangkan dua kali. Jangan membuang employer offset
dari deduction tetapi masih mempertahankan benefit-nya dalam cash gross.

### 5.4. Presisi dan dependency

Gunakan Decimal; pertahankan presisi intermediate/Corp Rate sampai kalkulasi selesai.
Rounding di output payslip/transfer mengikuti rule version; v8 belum menetapkan
metode final tunggal. Toleransi analisis Rp0,000001 bukan kebijakan transfer.
PPh21, rate/base/cap/enrollment BPJS, actual OT statutory, treatment pajak dan final
settlement tetap memerlukan aturan berlaku dan test vectors. Dependency ini menahan
aktivasi komponen terkait/final run, tidak menahan pembangunan earnings/deductions.

---

## 6. BPJS Kesehatan, Jamsostek, dan PPh 21

### BPJS & Jamsostek
Keputusan owner 3 November 2026 menggantikan semua arahan BPJS berbasis workbook:
gunakan aturan resmi pemerintah PPU 2026. V8/PAYROLL 16–15 bukan sumber parameter
atau target penerimaan BPJS; nominal dan anomali sumber lama bersifat historis.

1. Pisahkan kontribusi perusahaan dan potongan Employee per program.
2. Project mengisi wilayah/upah minimum resmi, NPP dan kelas risiko JKK. Tarif dan
   plafon ditentukan server menurut bulan iuran, bukan input bebas operator.
3. Employee mengisi upah bulanan yang dilaporkan, status tiap program, alasan
   pengecualian, keluarga tambahan JKN dan rujukan kuasa pemotongannya. Identitas
   serta status BPJS tetap milik Employee Finance.
4. Generate memakai snapshot BPJS Employee tersimpan yang lengkap; ulangi validasi
   Finance saat Generate. Gunakan upah iuran tanpa prorata Attendance.
5. Rekonsiliasi BPJS terhadap dasar kepesertaan dan tagihan resmi. Keringanan khusus
   tidak otomatis berlaku. Approval run, PPh21 dan pembayaran tetap tahap terpisah.

### PPh21 resmi — pemasangan 3 November 2026

*   PP58/2023 dan PMK168/2023 menjadi authority; [Kalkulator DJP](https://kalkulator.pajak.go.id/) menjadi pembanding bulanan/tahunan. GMI bukan sumber tarif/pengecualian pajak.
*   TER A/B/C untuk masa bulanan; rekonsiliasi tahunan Pasal 17 pada masa terakhir pegawai tetap pajak. PKWT penuh/teratur termasuk pegawai tetap pajak; pindah Project tidak mereset tahun pajak pada pemberi kerja sama.
*   Gross/Gross-up, premi perusahaan kena pajak, iuran Employee memenuhi syarat, natura/pengecualian, biaya jabatan, PTKP, kewajiban subjektif sebagian tahun, saldo satu masa/tahunan dan refund diatur melalui setup Employee tersimpan.
*   Pegawai tidak tetap bulanan tetap TER; nonbulanan memakai setiap kelompok pembayaran aktual dan rata-rata harian. Net/PPh26/pesangon final/DTP belum terverifikasi diblokir, bukan ditebak.
*   Binding ke canonical Generate dan snapshot `tax_json` terpasang. Seluruh 173 automated tests (66 PPh21, 32 BPJS, 37 Setup Configuration, 38 Design) telah lulus. Pengaturan resmi tersimpan langsung dipakai mesin Generate Payroll.

### 6.1. Standar Ergonomi UI & Model Kesiapan Operasional (November 2026)

Setup Payroll mengadopsi model kesiapan operasional resmi (menghilangkan kesan draft/ujicoba):
1. **Kejelasan Aksi Simpan**: Tombol "Simpan Setup" memperbarui `sites.payroll_calculation_scheme` di database dan mencatat revisi resmi berversi di `payroll_setup_configuration_revisions`. Subtitle dipertegas: *"Perhitungan Gaji langsung mengkonfigurasi Project dan aktif untuk kalkulasi. Seluruh policy dan tarif tersimpan resmi di database."*
2. **Kalkulasi Dinamis Kelas Risiko JKK**: Memilih kelas risiko JKK (Sangat Rendah 0,24% s/d Sangat Tinggi 1,74%) langsung memperbarui sel tarif beban perusahaan pada tabel tarif secara real-time.
3. **Input Wilayah Upah Minimum Kondisional**: Input teks manual default tersembunyi (`hidden`) dan hanya muncul otomatis saat opsi *"Ketik manual / wilayah khusus..."* dipilih.
4. **Form Pemberi Kerja Bersih**: Dropdown langsung menampilkan nama akun bisnis/tenant atau nama project terpilih tanpa prefiks redundant, dan field input teks custom di bawahnya disembunyikan.
5. **Dekorasi Header Panel Eksekutif**: Header BPJS (Hijau `#10b981`) dan PPh21 (Amber `#f59e0b`) didekorasi dengan ikon squircle dan border gradien sesuai standar Project Workspace.
6. **Standardisasi Grid 3 Kolom**: Seluruh grid form 4 kolom pada scope Project maupun Employee distandarkan menjadi 3 kolom responsif.


---

## 7. Ledger Pinjaman Seragam (Kit Obligation) & Wagely

### Kewajiban Perlengkapan Kerja GMI
Default desain ENG-11/12: kewajiban Rp2.000.000 hanya dibuat setelah kit diserahkan dan agreement/approval tercatat. Nominal pengecualian/waiver harus disetujui. Pembayaran DIRECT, PAYROLL atau HYBRID mengurangi obligation yang sama; nominal cicilan per individu, bukan Rp500.000 universal. Transfer Project tidak membuat utang baru; rehire tidak otomatis menambah/menghapus saldo. Saat keluar, sisa saldo tetap receivable sampai settlement sah; jangan otomatis potong penuh final salary.

`31_Kit_DataModel` adalah model konseptual. Field `project_id` pada proposal harus diadaptasi ke canonical `site_id`; Employee/Assignment/employment episode mengikuti owner existing. Reuse entity/ledger yang terbukti sesuai sebelum membuat schema; perubahan ini belum mengimplementasikan tabel usulan.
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

Status dan checklist aktif hanya pada [roadmap Payroll](active-roadmaps/real-gmi-payroll.md#baseline-v8--posisi-aktif-24-oktober-2026). Urutan berikut adalah target delivery, bukan bukti fitur selesai. Prioritas pertama: form penghasilan individual tanpa workbook dan mapping status keputusan v8, lalu reference engine lima Project dan rekonsiliasi lokal.

Kerjakan secara bertahap (*batch*); perhatikan *checkpoint* sebelum melanjutkan.

### Batch 1: Fondasi
*   **Phase 1 — Audit Arsitektur:** Inspeksi repo aktif, identifikasi *modul payroll existing, models, services, API, templates*, kontrak attendance/roster/timesheet.
*   **Phase 2 — Mapping Data Sumber:** Buat *gap map* (`MATCH / PARTIAL / GAP / CONFLICT / NOT APPLICABLE`). Petakan header ganda, 84 aktif, 2 exception. Catat adaptasi/file.
*   **Phase 3 — Katalog & Konfigurasi:** Sesuaikan katalog/kebijakan proyek secara fleksibel (payer, rate, jenis komponen, versi aturan).
*   *Checkpoint:* Dokumen mapping/gap tersedia, sistem komponen dapat dilacak, **belum ada refactor luas**.

### Batch 2: Kalkulasi
*   **Phase 4 — Kalkulasi Service:** Bangun *calculation pipeline* (presisi desimal, aturan urutan, *snapshots*, dan *formula lineage*).
*   **Phase 5 — Attendance & Pola Spesifik:** Integrasi data kehadiran, implementasikan lembur eksternal (*Less Salary*), hitung OT/Absen, dan bangun logika penugasan *Daily* (berstatus review).
*   **Phase 6 — BPJS, PPh21, & Setup Readiness:** Pisahkan kontribusi employer vs potongan employee. BPJS PPU 2026 dan PPh21 PP58/PMK168 terpasang penuh dan terhubung langsung ke mesin Generate Payroll. Konfigurasi resmi tersimpan langsung aktif di database (`sites.payroll_calculation_scheme`), didukung 173 automated tests. Bangun *ledger* kewajiban seragam terhubung ke payroll.
*   *Checkpoint:* Hasil kalkulasi dapat direproduksi dari input sumber, formula/engine value vs source value siap direkonsiliasi.

### Batch 3: Laporan & UAT
*   **Phase 7 — Register & Exception:** Bangun *Reconciliation Report*, rincian karyawan, rekap beban perusahaan vs beban karyawan, laporan ledger, dan *exception report*.
*   **Phase 8 — Workflow & Finalisasi:** Gunakan alur *approval* existing. Terapkan mekanisme *lock* yang *immutable*, *post-lock adjustment*, pencetakan *payslip*, serta jejak audit aktor perubahan.
*   **Phase 9 — UAT Handoff:** Lakukan inspeksi *smoke test* minimum, rute/template *guard*. Jangan jalankan *test suite* masif berulang tanpa fokus. Susun daftar selisih/rekonsiliasi lalu serahkan ke pengguna.
*   *Checkpoint:* UAT handoff, hasil rekonsiliasi dan daftar komponen yang belum disahkan (PPh 21, rounding rules, tax) tercatat dengan sangat jelas.
