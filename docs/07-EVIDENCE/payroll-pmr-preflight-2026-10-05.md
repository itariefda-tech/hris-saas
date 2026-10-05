---
title: PT. PRIMA MAKMUR BITUNG payroll preflight, August–September 2026
document_type: evidence
status: EVIDENCE
module: payroll
owner: payroll
last_verified: 2026-10-05
verified_against_commit: worktree
code_references:
  - services/payroll_readiness.py
  - services/payroll_compensation.py
  - services/payroll_components.py
  - services/payroll_setup_configuration.py
---

# Preflight sebelum gaji final, PT. PRIMA MAKMUR BITUNG

Target adalah tenant 2, canonical Site 7, periode kerja **16 Agustus–15 September
2026**, dengan bulan bayar yang direncanakan September 2026. Audit pada 5 Oktober
2026 membaca database VPS `/opt/hris-saas-data/presensi.db` melalui koneksi SQLite
`mode=ro` dan `PRAGMA query_only=ON`. Semua angka di bawah adalah agregat; tidak ada
identitas, nomor pajak/BPJS, atau nilai gaji personal yang diekspor. Tidak ada
database write, migrasi, aktivasi fitur, approval, atau payroll run.

## Tarif yang siap diajukan untuk review, belum disetujui

Workbook `docs/PAYROLL 16 - 15.xlsx`, sheet `Lookup`, menyebut sumber `PMR BITUNG`
yang dipetakan hanya sebagai alias ke Site operasional tersebut. Baris September
38–41 tidak memiliki tahun efektif. Periode 2026 berasal dari instruksi owner,
bukan dari tanggal di workbook.

- Security Officer (`POS-SEC-OFC`, 21 Assignment): `Lookup!F41` gaji pokok
  Rp5.010.377 dan `G41` FIX OT Rp200.000 per bulan.
- SECWAN (`POS-SECWAN`, 2 Assignment): `F40` Rp5.010.377 dan `G40`
  Rp200.000 per bulan.
- DANRU (`POS-DANRU`, 2 Assignment): `F39` Rp5.010.377,
  `G39` Rp200.000 dan `H39` tunjangan jabatan Rp300.000 per bulan.
- CHIEF (`F38:G38`) ada di source tetapi tidak memiliki Assignment efektif
  pada Site/periode ini. Jangan membuat karyawan atau tarif berlaku untuk jabatan
  yang tidak dipakai hanya untuk melengkapi empat baris workbook.

`Lookup!M38:M41` bernilai 21 sebagai divisor sumber; ini bukan jumlah hadir.
Komponen tarif lain di baris tersebut kosong dan telah dipilih nonaktif khusus
periode ini, dengan nilai sumber tetap null. Nominal di atas adalah **usulan tarif
bruto sebelum prorata, pajak, BPJS dan potongan**, bukan hak per karyawan atau gaji
final. Kontrak FIX OT versus lembur aktual dan perlakuan PPh21/BPJS setiap komponen
belum disahkan. Karena itu angka tidak boleh dijadikan `APPROVED` hanya berdasarkan
kesamaan Excel dan Assignment.

Approval melalui Compensation belum dapat diajukan secara sah: tabel
`payroll_compensation_records/revisions/lines` dan
`payroll_setup_configuration_revisions/rate_links` belum ada di VPS. Untuk tenant
ini tidak ditemukan policy routing maupun penugasan approver bertipe
`payroll_compensation_rate`/`payroll_compensation_exception`. Katalog 27 komponen
di kode masih `PROPOSED`; `CompensationService._validate()` akan menolak submit
selama treatment, tanggal efektif dan versi kebijakan belum diterima. Approval
harus berjalan melalui policy routing dan aktor approver berwenang yang berbeda
dari pembuat/beneficiary. Audit ini tidak membuat status approval alternatif.

## BPJS dan PTKP

Cohort Assignment efektif berisi 25 karyawan. Lima tidak memiliki profil Employee
Finance aktif; 20 lainnya berstatus `unverified`. Seluruh 25 tidak mempunyai
`ptkp_status`, 5 tidak mempunyai `tax_number`, 24 tidak mempunyai nomor BPJS
Kesehatan, dan 22 tidak mempunyai nomor BPJS Ketenagakerjaan dalam profil Finance.
Status kepesertaan kedua program kosong bagi seluruh cohort; tanggal efektif
profil Payroll Finance juga kosong. Seluruh 25 belum mempunyai
`payroll_employee_profiles` untuk Site 7; rate baru tetap harus bersumber dari
Compensation yang approved, bukan diisi diam-diam ke profil legacy. Angka kosong
ini **tidak** berarti tidak wajib
ikut program, tarif iuran nol, atau otomatis PTKP `TK/0`. Tidak ditemukan konflik
PTKP dengan profil Payroll legacy karena sisi Finance sendiri belum berisi PTKP.

Workbook memang mempunyai `Masterdata!G:H` (status historis ke kategori TER),
`Masterdata!U:X/AP/AR` (lookup iuran) dan sheet `lookup BPJS dan Kasbon`
berisi nominal per orang. Formula `Masterdata!H7` memetakan kode PTKP ke TER;
`AT7` mencari tarif TER. Source ini tidak menetapkan tanggal berlaku 2026,
status kepesertaan sekarang, kelas risiko/program, atau identitas Finance
kanonikal. Nominal historis dan data personal pada sheet tersebut tidak disalin
ke VPS atau evidence ini, dan tidak dipakai sebagai default ketika profil kosong.

Perlu validasi identitas pajak/PTKP dari dokumen yang berwenang, status peserta
dan program BPJS aktual, dasar upah, kelas risiko JKK, cap/floor yang berlaku
September 2026, dan perlakuan employer/employee tiap komponen. Referensi resmi
[PMK 168/2023](https://jdih.kemenkeu.go.id/dok/pmk-168-tahun-2023/summary)
memakai TER untuk masa selain masa pajak terakhir dan rekonsiliasi pada masa
terakhir; [DJP](https://www.pajak.go.id/en/node/119356) memetakan kategori TER
berdasarkan PTKP. [Panduan BPJS Ketenagakerjaan PU](https://www.bpjsketenagakerjaan.go.id/penerima-upah.html)
dan [panduan BPJS Kesehatan PPU](https://web.bpjs-kesehatan.go.id/uploads/information/4bd28c6ea8f022040f6eb93cfcd6e723.pdf)
memberi aturan umum, tetapi tidak membuktikan kepesertaan, kelas JKK dan dasar
upah Site ini. [PMK 105/2025](https://www.jdih.kemenkeu.go.id/dok/pmk-105-tahun-2025/summary)
memungkinkan fasilitas PPh21 DTP 2026 hanya bila kriteria pemberi kerja/pegawai
terpenuhi; kelayakan tenant ini belum diverifikasi. Pilihan metode `GROSS` dari
formula workbook tetap **draft**, belum perhitungan pajak yang sah.

## Otoritas sumber waktu

Ada 775 baris roster terbit untuk 25 karyawan × 31 hari: 270 Shift Pagi, 248
Shift Malam, dan 257 Libur Kerja. Semua roster tersebut belum `locked_at`.
Untuk 518 hari kerja, terdapat tepat satu check-in dan satu checkout per
karyawan/tanggal; 257 hari libur tidak mempunyai punch. Semua 1.036 event
berasal dari `event_source='import'`, berstatus `raw`, cocok pada tenant/Site,
tanggal dan Assignment roster. Tidak ditemukan workday tanpa pasangan punch,
punch pada hari libur, atau event di luar roster dalam lingkup pemeriksaan ini.
Ini hanya membuktikan kelengkapan **import normal yang dibuat sebelumnya**,
bukan kehadiran fisik atau ketepatan jam kerja yang telah diotorisasi.

Untuk periode yang sama, `attendance_calculations` = 0, `timesheets` = 0,
dan `overtime_period_locks` = 0. Rantai ADR-005 belum mencapai Attendance
final/locked, Timesheet approved/locked untuk seluruh hari (termasuk libur),
atau deklarasi/penguncian Overtime periode termasuk jika nihil. Tarif waktu,
prorata dan potongan ketidakhadiran tidak boleh dihitung dari raw event langsung.

## Keputusan gerbang

**BLOCKED untuk menghitung gaji final.** Urutan kerja yang dapat diperiksa:

1. Operator Payroll/HR memverifikasi dokumen Finance per karyawan, mengisi PTKP,
   status dan nomor BPJS yang berlaku, serta tanggal efektif. Tax/Finance menilai
   kategori TER, YTD/masa terakhir dan kemungkinan PPh21 DTP; jangan mengisi default
   dari status kosong.
2. Owner Compensation menyetujui makna komponen BASE, FIX OT dan tunjangan
   jabatan, treatment cash/tax/BPJS, interval efektif dan policy version.
   Setelah deployment/migrasi dengan backup dan routing approver nyata,
   submit tiga tarif jabatan yang dipakai. Approver yang berwenang memutuskan
   melalui lifecycle Compensation; CHIEF menunggu Assignment yang relevan.
3. Owner Attendance menghitung dan memeriksa 775 tanggal roster terhadap
   1.036 event import, menyelesaikan exception, lalu menghasilkan
   `attendance_calculations` final/locked. Owner Timesheet meninjau dan
   mengesahkan/mengunci seluruh 25 Timesheet; owner Overtime menyelesaikan
   klaim atau deklarasi nihil dan lock periode.
4. Jalankan ulang readiness pada snapshot sumber yang sama. Payroll final baru
   boleh dipertimbangkan setelah tarif approved, sumber waktu approved/locked,
   kebijakan BPJS/PTKP/TER yang berlaku, potongan dan bank terverifikasi, serta
   Formula Gate dan rekonsiliasi run lulus.

Pemeriksaan ini adalah snapshot read-only pada 5 Oktober; operator harus mengulang
sebelum approval/run karena data VPS dapat berubah. Jadwal pembayaran 30 September
di draft sudah lewat pada tanggal audit, tetapi tidak ada bukti pembayaran atau
masa pengakuan pajak dari tanggal jadwal tersebut.
