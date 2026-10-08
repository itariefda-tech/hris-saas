---
title: Rekomendasi Fitur dan Modul Project Workspace
document_type: recommendation
status: ACTIVE
module: project-workspace
owner: architecture-ui
last_verified: 2026-10-08
verified_against_commit: worktree
related_documents:
  - docs/00-CURRENT-APPLICATION-MAP.md
  - docs/06-EXECUTION/active-roadmaps/project-workspace.md
  - docs/05-MODULES/patrol-ops.md
  - docs/05-MODULES/attendance.md
  - docs/05-MODULES/shift-work-mode.md
  - docs/05-MODULES/assignment.md
---

# Rekomendasi Fitur & Modul Project Workspace

## 1. Pendahuluan & Ringkasan Eksekutif

Dokumen ini merekam hasil pendalaman arsitektur, inventarisasi status implementasi saat ini, analisis kesenjangan (*gaps*), serta rekomendasi penambahan modul dan fitur baru untuk **Project Workspace** pada HRIS SaaS.

Project Workspace dirancang sebagai **Operational Mission Control** terpadu untuk industri penyedia tenaga kerja (*workforce outsourcing*, jasa pengamanan/satpam, *cleaning service*, dan *facility management*). Prinsip arsitektural utamanya adalah:

> **Pengguna memilih Project sekali, lalu mengelola seluruh siklus operasional harian di dalam konteks lokasi tersebut tanpa membentuk tabel bisnis terpisah (`project_*`), tanpa membelokkan *domain writer* kanonikal, dan tanpa *bypass* aturan keamanan/isolasi tenant.**

---

## 2. Arsitektur & Inventarisasi Status Terkini

### A. Kontrak Kanonikal
1. **Identitas Lokasi Tunggal**: Sesuai `AGENTS.md`, `Site = Branch = Project = Penempatan` merujuk pada identitas tunggal `sites.id` / `site_id`.
2. **Pemisahan Klien**: `clients.id` tetap merupakan pemilik komersial yang terpisah dari lokasi fisik.
3. **Penyedia Data**: Project Workspace bertindak sebagai *view projection* dan *orchestration layer* di atas tabel kanonikal (`assignments`, `employee_rosters`, `attendance_events`, `attendance_calculations`, `employee_contracts`, `timesheets`, `overtime_requests`, dll.).
4. **Desain Visual**: Mengikuti standar palet modern eksekutif dan *parent binder tabs* di `templates/dashboard/projects/_style.html`.

### B. Status 8 Navigasi Utama Saat Ini

| Tab Navigasi | Sub-navigasi / Konten | Status Operasional | Catatan Arsitektur |
| :--- | :--- | :--- | :--- |
| **01 Overview** | 8 KPI Card, 2 Chart (Tren Kehadiran 7 Hari, Komposisi Posisi), 2 Feed (Live Activity, Exception & Alerts) | Aktif (Read-Only) | Murni *computed projection*, tidak menulis data. |
| **02 Workforce** | `Employees`, `Assignment`, `PKWT`, `Position`, `Employee Capability` | Aktif (Multi-entrypoint) | Menggunakan shared binder dan *site-locked* view. |
| **03 Scheduling** | `Shift`, `Roster`, `Break Time`, `Holiday` | Aktif | *Site-scoped* Shift & Roster kanonikal (ADR-004). |
| **04 Attendance** | `Log & Live Presensi`, `Rekap Kalkulasi`, `Koreksi & Regularization`, `Cuti & Izin` | Aktif (Sebagian Read-Only) | Rekap dan perhitungan berbasis `attendance_calculations`. |
| **05 Work Time** | `Timesheet`, `Overtime`, `Perlu Ditangani`, `Rekonsiliasi` | Aktif via Adapter | Adapter API tipis di `project_workspace/work_time.py`. |
| **06 Payroll** | *Readiness indicator*, *blockers check*, riwayat *existing payroll* | Aktif (Readiness Gate) | Mengunci *readiness* hulu, tidak mengeksekusi mutasi (ADR-005). |
| **07 Reports** | *Operational report*, filter tanggal & periode, ekspor CSV ber-snapshot | Aktif | Ekspor CSV per 5.000 baris dengan paginasi aman. |
| **08 Project Setup** | Info Site, Titik Koordinat & Radius (Geofence), Access & PIC, Color Studio, Skema Cut-off Gaji | Aktif | Memperbarui langsung konfigurasi Site kanonikal. |

---

## 3. Temuan Kesenjangan & Masalah Operasional (Current Gaps)

Meskipun fondasi Project Workspace sudah stabil, audit menemukan beberapa friksi operasional dan fitur yang terputus (*disconnected*):

### A. Context Escape (Aksi yang Melempar Pengguna Keluar)
1. **Approval Koreksi Presensi & Cuti**:
   - Pada tab *Attendance &rarr; Koreksi* dan *Attendance &rarr; Cuti & Izin*, tombol review/persetujuan mengarahkan URL ke:
     `{{ url_for('admin.approvals') }}?tab=attendance` atau `?tab=leave`.
   - **Dampak**: Pengguna terlempar keluar dari konteks Project Workspace ke halaman approval global seluruh tenant. Fokus dan konteks site yang sedang dikerjakan menjadi hilang.
2. **Aksi Work Time (Timesheet & Overtime)**:
   - Tombol pada Work Time masih berupa tautan ke menu admin global (`admin.timesheets`, `admin.overtime`) via query param, alih-alih menyediakan modal tindakan inline atau sub-view terisolasi.

### B. Modul Lapangan yang Sudah Ada di Repo tapi Belum Terhubung
1. **Patroli Operasional (Patrol Ops & Guard Tour)**:
   - Di repository telah tersedia tabel lengkap (`patrol_routes`, `patrol_checkpoints`, `patrol_scans`, `patrol_incidents`, `patrol_evidence`), backend handler, serta template `admin_patroli_ops.html`.
   - Pada Project Workspace, **sama sekali belum tersedia tab Patroli**. Padahal dalam bisnis outsourcing satpam/keamanan gedung, patroli barcode/NFC dan pemantauan pos jaga adalah aktivitas operasional harian utama.
2. **Duty Coverage (Penggantian Dinas / Backup Personil)**:
   - Backend telah memiliki layanan lengkap di `services/duty_coverage.py` dan modal penggantian jadwal.
   - Pada Project Workspace, sub-nav Scheduling hanya menyediakan *Shift, Roster, Break Time, Holiday*. Belum ada antarmuka khusus untuk menangani satpam mangkir/sakit mendadak dan mencatat penugasan dinas pengganti (*reliever*).
3. **Shift Swap (Tukar Jaga)**:
   - Skema database tukar jaga (`20261003_shift_swap_f6.sql`) sudah tersedia, namun belum ada UI untuk memproses permohonan tukar shift di level project.

### C. Masalah Visibilitas & Interaktivitas Pasif
1. **Overview Bersifat Pasif**:
   - Tampilan Overview hanya menyajikan angka dan grafik tanpa *quick action* darurat (misal: tombol lapor insiden, cari personil pengganti, atau siarkan instruksi pos).
2. **Geofence Belum Memiliki Peta Visual**:
   - Form penataan lokasi di Project Setup hanya mengandalkan angka latitude, longitude, dan radius meter tanpa peta interaktif (Leaflet/MapLibre), sehingga rawan terjadi salah ketik koordinat oleh operator.

---

## 4. Rekomendasi Modul Baru untuk Outsourcing & Security Ops

Berikut adalah rekomendasi modul baru yang dirancang khusus untuk memperkuat proposisi nilai HRIS SaaS pada sektor *outsourcing tenaga kerja & jasa keamanan*:

### 1. Modul Patroli & Guard Tour (Project Patrol Ops)
* **Status di Repo**: Kode backend dan tabel sudah ada, tinggal diintegrasikan sebagai tab resmi di Project Workspace.
* **Tujuan**: Memantau aktivitas ronda/patroli petugas keamanan di site terkait secara langsung.
* **Komponen & Sub-tab**:
  1. *Master Checkpoint*: Pendaftaran titik scan (QR Code/NFC Tag) khusus untuk site ini (misal: Pintu Darurat Lt 1, Ruang Genset, Pagar Barat).
  2. *Rute & Jadwal Ronda*: Konfigurasi rute patroli per shift (misal: Shift Malam wajib 4x keliling).
  3. *Live Patrol Stream*: Tampilan linimasa patroli terkini (waktu scan, petugas, foto kondisi lokasi).
  4. *Log Temuan & Insiden*: Catatan temuan saat patroli (pintu tidak terkunci, lampu padam, kebocoran air, dsb).

### 2. Modul Buku Mutasi Jaga Digital & Serah Terima Shift (Digital Handover)
* **Kebutuhan Lapangan**: Petugas keamanan wajib mengisi buku mutasi jurnal fisik di pos jaga setiap pergantian shift. Seringkali buku fisik hilang, rusak, atau sulit diaudit manajemen.
* **Tujuan**: Digitalisasi buku mutasi serah terima jaga antar-shift di pos pengamanan.
* **Komponen & Fitur**:
  1. *Form Serah Terima (Handover)*: Pencatatan Danru/Petugas shift lama menyerahkan tugas ke shift baru.
  2. *Checklist Inventaris Pos*: Pengecekan barang inventaris (HT, senter, borgol, tongkat T, kunci master, metal detector) dengan status Lengkap / Rusak / Dipinjam.
  3. *Catatan Khusus (Special Occurrences)*: Catatan tamu penting, pekerjaan kontraktor malam hari, atau instruksi khusus dari Building Management.
  4. *Tanda Tangan Digital*: Konfirmasi penyerahan dan penerimaan tugas secara tercatat.

### 3. Modul Logistik, Seragam & Aset Proyek (Uniform & Equipment Tracking)
* **Kebutuhan Lapangan**: Perusahaan outsourcing mengelola ratusan seragam (PDH, PDL, sepatu boots) dan aset peralatan pos (HT, rompi, payung, traffic cone). Kerap terjadi kehilangan perlengkapan atau keterlambatan pembagian seragam baru.
* **Komponen & Fitur**:
  1. *Distribusi Seragam*: Memanfaatkan data ukuran seragam (`uniform_size`) pada profil karyawan untuk mencatat penerimaan paket seragam tahunan/berkala.
  2. *Aset Pos Terpasang*: Inventaris peralatan milik perusahaan yang ditempatkan di project (jumlah unit HT, serial number, kondisi unit).
  3. *Form Peminjaman & Pengembalian*: Pencatatan peminjaman peralatan operasional harian.

### 4. Modul Kepatuhan KTA & Sertifikasi Satpam (Compliance Tracker)
* **Kebutuhan Legal**: Perpol No. 4 Tahun 2020 mewajibkan satpam memiliki KTA aktif dan sertifikat kualifikasi (Gada Pratama, Gada Madya, Gada Utama). Klien korporat rutin mengaudit kelengkapan legalitas ini.
* **Komponen & Fitur**:
  1. *Compliance Health Score*: Persentase kelengkapan legalitas personil yang bertugas di project tersebut.
  2. *Expiry Early Warning*: Notifikasi peringatan dini (H-60 dan H-30) untuk KTA atau sertifikat yang akan habis masa berlakunya.
  3. *Filter Kualifikasi*: Kemudahan memeriksa apakah komposisi personil sudah memenuhi standar kontrak (misal: Danru wajib Gada Madya).

### 5. Modul Plotting Pos Jaga & Manpower Shortfall (Post Allocation Matrix)
* **Kebutuhan Lapangan**: Di lokasi, personil tidak hanya ditempatkan di site, tetapi di pos jaga spesifik (Pos 1 Gerbang, Pos 2 Lobby, Pos 3 Loading Dock).
* **Komponen & Fitur**:
  1. *Struktur Pos Jaga*: Definisi titik pos jaga dan kuota minimal personil per shift.
  2. *Slotting Harian*: Memetakan nama personil ke pos jaga pada shift berjalan.
  3. *Shortfall Alert*: Peringatan otomatis apabila ada pos yang kosong akibat personil alpa/terlambat, sehingga koordinator lapangan dapat langsung mengambil tindakan.

### 6. Modul Billing Readiness & Penagihan Klien (Client Contract vs Deployment)
* **Kebutuhan Bisnis**: Perusahaan outsourcing menagih invoice bulanan ke klien berdasarkan pemenuhan jumlah tenaga kerja dan lembur yang disetujui klien.
* **Komponen & Fitur**:
  1. *Komitmen Kontrak vs Realisasi*: Membandingkan kuota kontrak (misal: 10 personil) dengan realisasi kehadiran harian.
  2. *Pemantauan Shortfall (Potongan Billing)*: Rekapitulasi hari kerja yang tidak terisi yang berpotensi menjadi penalti/potongan tagihan oleh klien.
  3. *Lembur Rebillable vs Internal*: Klasifikasi lembur yang dapat ditagihkan ke klien (*client-approved*) vs lembur internal karena saling menggantikan (*covering*).

---

## 5. Rekomendasi Penyempurnaan Fitur pada Tab Eksisting

| Tab Navigasi | Usulan Penyempurnaan | Detail Alur & Manfaat |
| :--- | :--- | :--- |
| **Overview** | **Quick Actions Bar** | Tambahkan tombol aksi cepat di bagian atas: *+ Lapor Insiden*, *+ Cari Pengganti*, *+ Buat Pengumuman Pos*. |
| **Attendance** | **In-Context Approval Modal** | Pada tab *Koreksi* dan *Cuti*, tombol Review membuka dialog modal persetujuan langsung di dalam Project Workspace tanpa melempar user ke halaman global. |
| **Project Setup** | **Peta Geofence Interaktif** | Integrasikan Leaflet.js pada form Titik Koordinat & Radius. Memungkinkan operator menggeser pin peta dan melihat lingkaran perimeter presensi secara visual. |
| **Scheduling** | **Sub-tab Penggantian (Duty Coverage)** | Sediakan tab kelima di Scheduling untuk memantau status kasus penggantian personil, memilih kandidat pengganti, dan mengonfirmasi kompensasi. |
| **Reports** | **Generator Laporan Bulanan Klien (PDF)** | Fitur cetak satu klik untuk menghasilkan dokumen PDF rekapitulasi kehadiran, lembur, dan insiden bulanan berformat resmi untuk ditandatangani oleh PIC Klien. |

---

## 6. Roadmap & Tahapan Implementasi

Pelaksanaan penambahan fitur direkomendasikan dibagi menjadi tiga fase:

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│ FASE 1: Quick Wins & Menutup Gap Alur Kerja (Estimasi: Prioritas Tinggi)    │
├─────────────────────────────────────────────────────────────────────────────┤
│ 1. In-Context Modal Approval untuk Koreksi & Cuti pada tab Attendance.      │
│ 2. Integrasikan Patroli Ops yang sudah ada di repo menjadi tab navigasi ke-9│
│    di Project Workspace.                                                    │
│ 3. Munculkan sub-tab Duty Coverage (Penggantian) di bawah Scheduling.       │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ FASE 2: Penguatan Operasional Lapangan (Estimasi: Prioritas Sedang)         │
├─────────────────────────────────────────────────────────────────────────────┤
│ 4. Fitur Buku Mutasi Jaga Digital & Serah Terima Shift (Handover).          │
│ 5. Tab Kepatuhan KTA & Sertifikasi Satpam di bawah Workforce.               │
│ 6. Peta interaktif Leaflet untuk pengaturan Geofence di Project Setup.      │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│ FASE 3: Komersial & Tata Kelola Klien Enterprise (Estimasi: Jangka Panjang) │
├─────────────────────────────────────────────────────────────────────────────┤
│ 7. Modul Plotting Pos Jaga & Pemantauan Shortfall Kuota Kontrak.            │
│ 8. Billing Readiness & Rekap Lembur Rebillable per Project.                 │
│ 9. Generator Laporan Operasional Bulanan Klien dalam format PDF.            │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. Batas Otonomi & Integritas Arsitektur

Dalam mengimplementasikan rekomendasi di atas, seluruh pengerjaan wajib mematuhi aturan baku:
1. **Tidak Ada Tabel Paralel**: Dilarang membuat tabel duplikat seperti `project_patrol` atau `project_handover`. Gunakan skema kanonikal dengan foreign key `site_id` / `tenant_id`.
2. **Preserve Single Writer**: Setiap mutasi data tetap harus melewati *service owner* kanonikal (`AttendanceService`, `DutyCoverageService`, `AssignmentService`, dsb.).
3. **Isolasi Tenant & Project**: Setiap query dan handler wajib memvalidasi `tenant_id` dan `site_id` dari sesi terotentikasi di sisi server (bukan hanya mengandalkan nilai input URL/form).
4. **Desain Terpadu**: Mengikuti token warna dan standar layout responsif yang didefinisikan dalam `templates/dashboard/projects/_style.html`.

