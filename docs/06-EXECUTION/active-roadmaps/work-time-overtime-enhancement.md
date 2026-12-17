---
title: Work Time & Overtime Enhancement — Diskusi, Evaluasi, dan Rancangan
document_type: active-roadmap
status: IMPLEMENTED_LOCALLY
module: timesheet-overtime
owner: time-review
last_verified: 2026-12-18
code_references:
  - app.py
  - payroll_engine.py
  - templates/dashboard/admin_timesheet_overtime.html
  - tests/test_overtime_engine_ds4.py
  - tests/test_overtime_client_authorization.py
  - tests/test_client_dashboard_overtime_browser.py
  - migrations/20261218_overtime_client_authorizations.sql
---

# Work Time & Overtime Enhancement — Diskusi & Rancangan

Dokumen ini merekam hasil diskusi operasional dan rancangan teknis pembenahan modul **Work Time** (4 sub-halaman: **Timesheet**, **Overtime**, **Perlu Ditangani**, dan **Rekonsiliasi**) beserta hubungannya dengan **Payroll** dan **Tukar Jaga / Penggantian**.

---

## 1. Kebutuhan & Penekanan Operasional

Dalam operasional di lapangan (khususnya tenaga kerja outsourcing / pengamanan), terdapat **2 jenis Overtime utama** dan **1 pengecualian tegas**:

### A. Overtime Penambahan Jam (`hours`)
1. **Penambahan jam di hari kerja normal**:
   - Contoh: Jadwal bertugas 10 jam, client membutuhkan lembur 3 jam sehingga total menjadi 13 jam → lembur dihitung **3 jam**.
2. **Lembur beberapa jam saat jadwal `off` atau tanggal merah (`holiday`)**:
   - Contoh: Karyawan sedang jadwal `off` atau libur tanggal merah, lalu diinstruksikan lembur hanya beberapa jam saja (misalnya **4 jam**).
   - Rate berbeda dengan hari kerja biasa (mengikuti rumus pemerintah PP 35/2021 atau kesepakatan custom client/site).
   - **Keputusan input**: Diinput oleh **Admin di halaman Work Time** (tidak mewajibkan karyawan memiliki jadwal shift aktif di roster untuk hari tersebut).

### B. Overtime Bertugas Harian (`duty` / Shift Penuh)
1. **Menggantikan employee yang tidak bisa masuk** (*Duty Coverage / Penggantian*):
   - Berasal dari modul Penggantian saat roster awal pengganti adalah `off_day`.
2. **Penambahan personil bertugas (Penebalan)** karena kebutuhan/kasus tertentu tanpa menggantikan siapa pun.
3. **Bertugas harian saat tanggal merah / `holiday`**:
   - Perbedaan utama ada pada **rate / multiplier harga** hari libur (`holiday_duty_multiplier`).

### C. Kombinasi dalam 1 Hari yang Sama
- Di lapangan **dapat terjadi** dalam 1 tanggal yang sama: seorang karyawan ditugaskan **1 hari penuh (`duty`)** dan ternyata ada **tambahan jam lembur (`hours`)** juga.
- Sistem tidak boleh memblokir pengajuan `hours` dan `duty` pada tanggal yang sama.

### D. Tukar Jaga (`shift_swap`) — BUKAN Overtime
- **Tukar jaga sementara** maupun **tukar jaga selamanya** (pada Roster/Timesheet) **bukan overtime**, karena kedua karyawan hanya bertukar jadwal dan tidak ada kelebihan jam/hari kerja.
- Di sistem, `shift_swap_requests` menulis ke `employee_rosters` dengan jalur `shift_swap`, terpisah dari `duty_coverage`, sehingga tidak pernah menghasilkan candidate overtime.

---

## 2. Evaluasi Kondisi *Existing* Sebelum Pembenahan

1. **4 Sub-halaman Work Time**:
   - `01 Timesheet`: Generate, Submit, Approve & Lock snapshot kehadiran (`timesheets` + `timesheet_entries`) dari `attendance_calculations` final.
   - `02 Overtime`: Mengatur `overtime_policies`, `overtime_coverage_compensation_policies`, pengajuan `overtime_requests`, perhitungan `overtime_calculations`, dan `overtime_period_locks`.
   - `03 Perlu Ditangani` (`exceptions`): Inbox *read-only* blocker lintas domain menuju Payroll.
   - `04 Rekonsiliasi` (`reconciliation`): Tampilan *read-only* rantai otoritas `Attendance → Timesheet → Overtime → Payroll`.
2. **Celah yang ditemukan pada implementasi awal**:
   - Rumus perhitungan jam lembur di `app.py` masih **flat single-tier** (`(eligible_minutes / 60) * hourly_rate * multiplier`), belum mendukung **rumus bertingkat Pemerintah (PP 35/2021: basis `1/173`, 1.5x / 2x / 3x / 4x)** maupun pilihan mode **Pemerintah vs Custom**.
   - Belum ada toggle basis upah PP 35/2021 (**Gaji Pokok saja** vs **Gaji Pokok + Tunjangan Tetap**).
   - `overtime_requests` memiliki constraint `UNIQUE(timesheet_id, work_date)` yang melarang kombinasi `duty` + `hours` di tanggal yang sama.
   - Lembur jam di hari `off`/`holiday` yang diinput admin di Work Time terblokir `no_overtime_evidence` jika `net_work_minutes == 0` di Timesheet.
   - `overtime_type = 'duty'` manual ikut terpotong oleh `maximum_daily_minutes` (default 240 menit / 4 jam) milik lembur jam.
   - Belum ada kategori alasan terstruktur (`overtime_category`) untuk membedakan penambahan jam, lembur hari off/libur, penggantian, dan penebalan personil.
   - Di tab `02 Overtime`, operator belum memiliki tabel ringkasan/daftar request overtime lintas pegawai untuk review cepat.

---

## 3. Keputusan & Rancangan Teknis

### A. Perubahan Skema (`overtime_policies` & `overtime_requests` & `overtime_calculations`)
1. **`overtime_policies`**:
   - `calculation_mode TEXT NOT NULL DEFAULT 'CUSTOM'` (`CUSTOM` | `GOVERNMENT_PP35`).
   - `pp35_salary_basis TEXT NOT NULL DEFAULT 'base_salary_only'` (`base_salary_only` | `base_plus_fixed_allowances`).
   - `pp35_work_pattern TEXT NOT NULL DEFAULT '5_days'` (`5_days` | `6_days`) — menentukan batas 7 jam vs 8 jam pada tier 2x di hari libur/off sesuai PP 35/2021.
2. **`overtime_requests`**:
   - `overtime_category TEXT NOT NULL DEFAULT 'shift_extension'` (`shift_extension` | `off_day_hours` | `holiday_hours` | `duty_replacement` | `duty_reinforcement` | `duty_holiday`).
   - `evidence_source TEXT NOT NULL DEFAULT 'attendance'` (`attendance` | `admin_work_time` | `duty_coverage`).
   - **Relaksasi Unique Key**: Mengubah `UNIQUE(timesheet_id, work_date)` menjadi **`UNIQUE(timesheet_id, work_date, overtime_type)`** (via migrasi aman pada SQLite) agar 1 tanggal dapat memiliki 1 `duty` + 1 `hours`.
3. **`overtime_calculations`**:
   - Menyimpan rincian tier/rumus pada `evidence_snapshot_json` (`calculation_mode`, `pp35_salary_basis`, `hourly_rate_source`, `tier_breakdown`) agar transparan saat audit dan rekonsiliasi.

### B. Mesin Perhitungan Overtime (`_evaluate_overtime_request_with_conn`)
1. **Evidence Minutes untuk Admin-Entered Off/Holiday**:
   - Jika `overtime_type == 'hours'` pada `off_day` / `holiday` dan `evidence_source == 'admin_work_time'` (atau `net_work_minutes == 0` dengan kategori `off_day_hours` / `holiday_hours` / `duty_reinforcement`), maka `evidence_minutes` menggunakan `requested_minutes` yang diotorisasi admin (tidak gagal `no_overtime_evidence`).
   - Jika hari kerja normal (`weekday` + `shift_extension`), tetap memvalidasi `actual_checkout - scheduled_end` (atau `net_work_minutes` bila relevan).
2. **Cap Maksimum Harian**:
   - Untuk `overtime_type == 'hours'`, tetap dibatasi `policy.maximum_daily_minutes`.
   - Untuk `overtime_type == 'duty'` (baik penggantian maupun penebalan), memakai batas shift penuh (dari `coverage_policy.maximum_work_minutes` jika ada, atau `max(policy.maximum_daily_minutes, 480)` hingga 1440 menit) agar duty 8 jam tidak terpotong ke 240 menit.
3. **Dua Mode Perhitungan**:
   - **Mode `GOVERNMENT_PP35` (untuk `hours`)**:
     - Ambil `basic_salary` dan `fixed_allowances` dari `payroll_employee_profiles` (fallback ke `overtime_rate` jika `basic_salary` belum diisi).
     - Basis upah = `basic_salary` (jika `base_salary_only`) atau `basic_salary + fixed_allowances` (jika `base_plus_fixed_allowances`).
     - `upah_sejam = basis_upah / 173.0`.
     - **Hari Kerja (`weekday`)**: Jam ke-1 = `1.5 × upah_sejam`, jam berikutnya = `2.0 × upah_sejam`.
     - **Hari Off / Holiday (`rest_day` / `holiday`)**:
       - Pola 5 hari (`5_days`): 8 jam pertama = `2.0×`, jam ke-9 = `3.0×`, jam ke-10 dst = `4.0×`.
       - Pola 6 hari (`6_days`): 7 jam pertama = `2.0×`, jam ke-8 = `3.0×`, jam ke-9 dst = `4.0×`.
   - **Mode `CUSTOM`**:
     - Tetap menggunakan formula existing: `(eligible_minutes / 60.0) * overtime_rate * multiplier` (untuk `hours`) dan `overtime_duty_rate * multiplier` (untuk `duty`).
   - **Untuk `duty` pada kedua mode**:
     - Jika `overtime_duty_rate > 0`, memakai `overtime_duty_rate * multiplier` (`rest_day_multiplier` atau `holiday_duty_multiplier`). Jika `0`, fallback ke rumus jam (`PP35` atau `CUSTOM`).

### C. Perubahan UI di Work Time (`02 Overtime` & `04 Rekonsiliasi`)
1. **Form Overtime Policy**:
   - Tambah pilihan **Mode Perhitungan**: `Custom (Multiplier & Rate)` vs `Rumus Pemerintah (PP 35/2021)`.
   - Saat memilih `Rumus Pemerintah (PP 35/2021)`, tampilkan **Toggle Basis Upah**: `Gaji Pokok Saja` vs `Gaji Pokok + Tunjangan Tetap`, serta **Pola Hari Kerja**: `5 Hari Kerja (8 jam tier 2x)` vs `6 Hari Kerja (7 jam tier 2x)`.
2. **Form Buat Overtime Request (Detail Timesheet)**:
   - Tambah pilihan **Kategori Overtime** (`Penambahan Jam Shift`, `Lembur Jam Hari Off / Libur`, `Penambahan Personil / Penebalan (Duty)`, `Duty Hari Libur / Tanggal Merah`).
   - Tambah checkbox/penanda **Input Admin (Tanpa Absen di Hari Off/Libur)** yang otomatis aktif untuk lembur di hari off/holiday.
3. **Daftar Request Overtime Lintas Pegawai** di tab `02 Overtime`:
   - Memudahkan admin melihat, memfilter, dan meng-approve/reject request overtime seluruh pegawai dalam periode aktif tanpa harus membuka detail Timesheet satu per satu.

## 4. Otorisasi Overtime per Jam Sebelum Checkout (2026-12-18)

Implementasi lokal menambahkan otorisasi saat Employee masih bertugas untuk alur
verbal instruction Client PIC → pengajuan DSBEV1 → persetujuan Client → checkout
Attendance → klaim setelah Timesheet final. `overtime_authorizations` menyimpan cap
durasi dan audit; `attendance_events` tetap menjadi sumber checkout; klaim yang dapat
masuk Payroll tetap dimaterialisasi ke `overtime_requests`/`overtime_calculations`.

- Pengajuan memakai roster, Assignment, tenant, Client, canonical Site, jadwal, dan
  timezone yang di-resolve backend. Hanya berlaku pada work date aktif setelah timestamp
  check-in benar-benar terjadi dan sebelum checkout; satu otorisasi aktif per
  Employee/roster/date.
- Client PIC menyetujui durasi yang diminta sebagai maksimum. Approval Routing tetap
  eksklusif saat diaktifkan. Approval setelah checkout ditolak agar persetujuan ini tidak
  berubah menjadi otorisasi retroaktif.
- Badge DSBEV1 tampil setelah approval. Waktu aktual dimulai dari waktu yang lebih akhir
  antara jadwal selesai dan check-in, lalu berakhir pada checkout Attendance. Durasi di
  atas cap disimpan terpisah dan mengarahkan Employee untuk checkout.
- Admin Work Time menerima tabel read-only. Klaim terbentuk hanya setelah Attendance
  calculation final serta Timesheet approved/locked. Snapshot Timesheet yang dikoreksi
  menyelaraskan aktual otorisasi dengan jejak histori sebelum klaim dibuat.
- Batas persetujuan adalah batas durasi, bukan batas nilai Rupiah. Perhitungan memakai
  policy Overtime dan Payroll profile yang berlaku; nilai employee-side bukan tarif invoice
  Client.

Verifikasi lokal akhir pada 2026-12-18 menjalankan suite terarah Overtime,
Approval Routing, Timesheet, Payroll, Admin UI, dan browser Client/DSBEV1:
**40 passed, 0 failed, 0 skipped**. Cakupan browser membuktikan Client PIC menyetujui
otorisasi lalu badge cap aktif muncul di DSBEV1. Cakupan integrasi membuktikan callback
checkout canonical, cap aktual, koreksi snapshot Timesheet, lalu klaim terbentuk setelah
Timesheet approved/locked; API Admin menerima proyeksi read-only. Implementasi lokal ini
belum merupakan deployment atau persetujuan tarif komersial.
