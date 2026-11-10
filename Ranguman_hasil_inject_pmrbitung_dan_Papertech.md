# Rangkuman Hasil Injeksi Setup Payroll — PMR Bitung & Papertech (Security)

Dokumen ini mencatat rekam jejak, konfigurasi aturan, dan rekonsiliasi data hasil injeksi setup payroll (Scope Project dan Scope Employee) untuk dua unit penempatan operasional (**PMR Bitung** dan **Papertech Security**) periode **Mei 2026** (`2026-05`).

---

## 1. Sumber Data & Referensi Resmi
- **File Sumber**: `docs/08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx`
- **Sheet Acuan PMR Bitung**:
  - `01_Ringkasan`: Gaji pokok, tunjangan, gross, potongan, dan net.
  - `03_Potongan`: Rincian Wagely, potongan absen, BPJS Jamsostek & Kesehatan, PPh 21.
  - `04_Dasar_Hitung`: Hari kerja, hari absen, hari lembur, pembagi corp rate (21 hari), TER rate.
  - `08_Aturan_FIX`: PMR-BITUNG-001 s.d. 003.
  - `41_Engine_Master`: ENG-01 s.d. ENG-19 (standar engine).
- **Sheet Acuan Papertech (Security)**:
  - `24_Papertech_May`: 35 sampel aktif + 2 sampel khusus (Topan Laksana Mulya & Johan Untung).
  - `36_FIX_4_5`: PAPERTECH-004 (Lembur Eksternal / Less Salary sebagai Earning), PAPERTECH-005A/B (BPJS Kesehatan Employer vs Employee).
  - `39_HRIS_Mapping_4_5`: Kontrak mapping komponen `LEMBUR_EKSTERNAL` dan `BPJS_KES`.
  - `40_Excluded_BPJS`: Dokumentasi audit kesalahan sumber BPJS Kes Deduc 2-only.
  - `41_Engine_Master`: ENG-03 (Project Schedule 24), ENG-04 (Corp Rate), ENG-07 (Daily Danru), ENG-10 (Lembur Eksternal).

---

## 2. Injeksi PMR Bitung (PT. PRIMA MAKMUR BITUNG)

### Identitas Entitas
- **Tenant ID**: `2` (`PT. GROUP MITRA INDONESIA` / GMI)
- **Site ID**: `7` (`PT. PRIMA MAKMUR BITUNG`)
- **Client ID**: `4` (`PMR`)
- **Periode Payroll**: `2026-05` (Cut-off 16 Apr 2026 – 15 Mei 2026, Bayar 25 Mei 2026)

### Konfigurasi Project Scope
- **Revisi Versi**:
  - Repo Lokal: **Version 9 (ID: 17)**
  - Database VPS: **Version 10 (ID: 18)** (menggantikan draft v9 sebelumnya yang belum lengkap)
- **Skema Perhitungan**: `PRORATED_ATTENDANCE`
- **Project Schedule**: `21 Hari` (*Evidence: SOURCE_CONFIRMED, referensi: 08_Aturan_FIX!A7; 41_Engine_Master!ENG-03*)
- **Corp Rate Pembagi**: `(Gaji Pokok + Fix OT) / 21` = `(5.010.377 + 200.000) / 21` = **Rp 248.113,190476**
- **Upah Minimum Acuan**: **Rp 5.010.377** (UMK Kab. Tangerang 2026 / Kepgub Banten 2026)
- **BPJS Perusahaan**:
  - NPP: `NPP-GMI-PMR-01`, Kategori Risiko JKK: `VERY_LOW` (0,24%).
  - Program Aktif: Health, JHT, JKK, JKM (`ACTIVE`). Program JP: `INACTIVE` (iuran JP Rp 0 pada paket penempatan PMR Bitung).
- **PPh 21**: Pemotong PT. GROUP MITRA INDONESIA, Skema TER Bulanan Kategori A (TK0 / K0).

### Rekonsiliasi Employee Scope (23 Pegawai)
- **Terinjeksi**: 23 personil aktif di `payroll_setup_employee_policy_revisions` dan `payroll_employee_profiles`.
- **Kasus Khusus Akhmad Khotib (ID 259 / NIK 2604250301288)**:
  - 5 program BPJS diset `INACTIVE` karena di sumber May iuran BPJS bernilai Rp 0.
  - Review Status: **Ready: True, Pending: []** (100% tervalidasi).
  - Mengalami 7 hari absen dengan potongan Rp 1.736.792,33.
- **Kasus Khusus Evan Dika Ardiansah (ID 293)**:
  - Mengalami 2 hari absen dengan potongan Rp 496.226,38.
- **Tunjangan Jabatan**:
  - Danru (3 orang: Muhaimin, Ahmad Suharno, Supriatna): Rp 300.000 (Total tunjangan: Rp 500.000 termasuk Fix OT Rp 200.000).
  - Security Officer (20 orang): Rp 0 (Total tunjangan: Rp 200.000 Fix OT).
- **Kasbon Wagely**: 14 personil tercatat memiliki potongan Wagely terpetakan per sumber.
- **Catatan Personil**: Dari 25 baris Excel May, 23 cocok sempurna. 2 pegawai di Excel (Amarudin & Abu Bakri) tidak lagi aktif di assignment penempatan Mei karena keluar/resign, digantikan oleh personil yang baru masuk setelah Mei (Madsuki ID 302 & Tubagus Robi ID 310).

---

## 3. Injeksi Papertech (PT. PAPERTECH INDONESIA - Security)

### Identitas Entitas
- **Tenant ID**: `2` (`PT. GROUP MITRA INDONESIA` / GMI)
- **Site ID**: `10` (`PT. PAPERTECH INDONESIA (Security)`)
- **Client ID**: `5` (`PT. PAPERTECH INDONESIA`)
- **Periode Payroll**: `2026-05` (Cut-off 16 Apr 2026 – 15 Mei 2026, Bayar 25 Mei 2026)

### Konfigurasi Project Scope
- **Revisi Versi**:
  - Repo Lokal: **Version 3 (ID: 18)**
  - Database VPS: **Version 3 (ID: 19)**
- **Skema Perhitungan**: `PRORATED_ATTENDANCE`
- **Project Schedule**: `24 Hari` (*Evidence: SOURCE_CONFIRMED, referensi: 24_Papertech_May!F4:F41; 41_Engine_Master!ENG-03*)
- **Corp Rate Pembagi**: `(Gaji Pokok + Fix OT) / 24` = **Rp 155.728,416667** (Chief: Rp 333.333,333333; OP Timbang: Rp 166.857,583333)
- **Upah Minimum Acuan**: **Rp 3.737.482** (UMK Kab. Subang 2026 / Kepgub Jawa Barat 2026)
- **Komponen Khusus Papertech Terkunci**:
  1. `Daily Treatment`: **ATTENDANCE_DUTY_BASED** (*USER_CONFIRMED / SOURCE_CONFIRMED, referensi: 24_Papertech_May!J4:J41; 41_Engine_Master!ENG-07*). Daily Rp 300.000 untuk 4 Danru adalah hak penuh periode berbasis kehadiran/tugas, bukan tarif harian.
  2. `External Overtime / Less Salary`: **SEPARATE_EARNING** (*USER_CONFIRMED / SOURCE_CONFIRMED, referensi: 36_FIX_4_5!PAPERTECH-004; 41_Engine_Master!ENG-10*). Nilai lembur eksternal menambah Gross/Penghasilan, bukan diperlakukan sebagai potongan.
- **BPJS Perusahaan**:
  - NPP: `NPP-GMI-PTI-01`, Risiko JKK: `VERY_LOW` (0,24%).
  - Program Aktif: Health, JHT, JKK, JKM. Program JP: `INACTIVE`.

### Rekonsiliasi Employee Scope (37 Pegawai Security)
- **Total Personil Terinjeksi**: **37 personil** (100% cocok dengan assignment Site 10 di database).
- **Rincian Jabatan & Gaji Pokok**:
  - **Chief Security (1 orang)**: Endang Suherman (ID 31) — Basic Rp 8.000.000, Corp Rate Rp 333.333,33.
  - **OP Timbang (1 orang)**: Ano Kartono (ID 262) — Basic Rp 4.004.582, Tunjangan Jabatan Rp 500.000, Corp Rate Rp 166.857,58.
  - **DANRU (4 orang)**: Dedi Waryadi (ID 72), Riki (ID 266), Rajak Setiadi (ID 267), Mohamad Yunus Akasah (ID 300) — Basic Rp 3.737.482, Tunjangan Jabatan Rp 500.000, Tunjangan Daily Rp 300.000 (Total Tunjangan: **Rp 800.000**), Corp Rate Rp 155.728,42.
  - **WADANRU (4 orang)**: Asep Sugianto (ID 284), Sukanta (ID 85), Dimas Prayuda (ID 291), Fransisco Xaverius Nando (ID 42) — Basic Rp 3.737.482, Tunjangan Jabatan Rp 150.000 (Total Tunjangan: **Rp 150.000**), Corp Rate Rp 155.728,42.
  - **Security Officer / Secwan / Support (27 orang)**: Basic Rp 3.737.482, Tunjangan Rp 0, Corp Rate Rp 155.728,42.
- **Kasus Khusus BPJS**:
  1. **Endang Suherman (ID 31, Chief)**: Iuran BPJS bernilai Rp 0 di sumber May -> 5 program BPJS diset `INACTIVE`. Status Review: **Ready: True, Pending: []**.
  2. **Topan Laksana Mulya (ID 15) & Johan Untung (ID 36)**: Berdasarkan audit `40_Excluded_BPJS`, keduanya dikecualikan dari kepesertaan aktif BPJS Kesehatan karena anomali data sumber `Deduc 2-only` tanpa kontribusi perusahaan. BPJS Kesehatan diset `INACTIVE`, sedangkan program ketenagakerjaan (JHT, JKK, JKM) tetap aktif.
  3. **34 Pegawai Lainnya**: BPJS Kesehatan, JHT, JKK, JKM aktif; JP nonaktif.
- **Lembur Eksternal (PAPERTECH-004)**:
  - 7 pegawai menerima tambahan penghasilan lembur eksternal total Rp 4.504.421,95:
    - Ano Kartono: Rp 248.445,34
    - Dedi Supriatna: Rp 1.004.583,31
    - Muhamad Putra Deni: Rp 1.350.246,39
    - Carhamin: Rp 896.563,60
    - Dedi Waryadi: Rp 334.861,10
    - Riki: Rp 334.861,10
    - Sukanta: Rp 334.861,10
- **Kasbon Wagely**: 22 pegawai tercatat memiliki kasbon Wagely total Rp 43.606.527,38 yang otomatis terpetakan ke `default_deduction_json`.

---

## 4. Matriks Perbandingan Injeksi

| Atribut | PMR Bitung (Site 7) | Papertech Security (Site 10) |
| :--- | :--- | :--- |
| **Client / Tenant** | PMR (ID 4) / GMI (ID 2) | PTI (ID 5) / GMI (ID 2) |
| **Revisi Project Scope (VPS)** | Version 10 (ID: 18) | Version 3 (ID: 19) |
| **Jumlah Karyawan Terinjeksi** | 23 Karyawan | 37 Karyawan |
| **Project Schedule** | 21 Hari | 24 Hari |
| **Upah Minimum Dasar** | Rp 5.010.377 (UMK Tangerang) | Rp 3.737.482 (UMK Subang) |
| **Formula Corp Rate** | `(Base + Fix OT 200k) / 21` = Rp 248.113,19 | `(Base + Fix OT 0) / 24` = Rp 155.728,42 |
| **Komponen Daily Danru** | Tidak Ada | Ada (Rp 300.000 kehadiran penuh) |
| **Tunjangan Jabatan Danru** | Rp 300.000 | Rp 500.000 |
| **Lembur Eksternal (Less Salary)**| Tidak Ada | Ada (7 pegawai, Total Rp 4,50 juta) |
| **Kasbon Wagely** | 14 Pegawai | 22 Pegawai (Total Rp 43,61 juta) |
| **Pengecualian Khusus BPJS** | Akhmad Khotib (iuran Rp 0) | Endang Suherman (iuran Rp 0), Topan & Johan (Excluded Kes) |
| **Snapshot Backup VPS** | `presensi.db.bak_before_pmr_bitung_setup_20261110_135428` | Termasuk dalam snapshot backup database |

---

## 5. Status Verifikasi Sistem
- **Database Lokal**: `presensi.db` terupdate penuh dan konsisten.
- **Database VPS (`ssh ovh`)**: `/opt/hris-saas-data/presensi.db` terupdate penuh.
- **Docker Container VPS**: Container `hris-saas` berjalan normal dan berstatus **healthy**.
- **Traceability**: Seluruh revisi tercatat di tabel `payroll_setup_configuration_revisions` dan `payroll_setup_employee_policy_revisions` dengan audit trail pengguna `actor_id = 2` (`Alkahfi Leonardi`).
