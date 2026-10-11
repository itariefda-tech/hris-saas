# CETAK BIRU TEKNIS & ARSITEKTUR: MODUL TUKAR JAGA (SHIFT SWAP)
## Persetujuan Superadmin (Fallback), Delegasi Mandat Danru, & Integrasi Pengajuan Karyawan

**Dokumen Status**: FINAL APPROVED & ACTIVE (Kanonikal Disetujui & Beroperasi Penuh)  
**Tanggal Persetujuan**: 2026-10-11 (Proceed Approved)  
**Target Modul**: Scheduling & Approval Routing (`roster`, `attendance`, `approval_routing`)  
**Referensi Standar**: ADR-004 (Roster Schedule Authority), ADR-005 (Attendance-to-Payroll Chain), AGENTS.md Bagian 7 (Canonical UI Color Palette & Executive Panel Design)

---

## 1. Ringkasan Eksekutif & Latar Belakang

Sesuai instruksi dan kebutuhan operasional lapangan (khususnya sektor security/outsourcing tenaga kerja):
1. **Superadmin Approval (Fallback)**: Superadmin membutuhkan halaman persetujuan terpusat untuk Tukar Jaga yang terintegrasi di halaman induk Manual Approval (`/dashboard/admin/approvals`), lengkap dengan tombol toggle **Delegasi Mandat ke Danru (ON/OFF)**.
2. **Delegasi Mandat ke Danru**: Jika toggle diaktifkan (**ON**), sistem mendelegasikan hak persetujuan awal kepada Komandan Regu (Danru / Supervisor) di lapangan. Di Dashboard Employee Danru muncul modul tambahan **"Approval Tukar Jaga"**. Jika toggle dinonaktifkan (**OFF**) atau Danru belum memproses, Superadmin dapat langsung mengambil alih (fallback takeover) dan mengeksekusi persetujuan.
3. **Penyambungan Pengajuan Karyawan (End-to-End)**: Form pengajuan Tukar Jaga yang sebelumnya masih berstatus mock/demo pada antarmuka karyawan telah dihubungkan secara penuh dengan backend, memvalidasi data roster riil dari `employee_rosters`, dan mengalirkan permohonan ke dalam antrian persetujuan.

---

## 2. Diagram Alur Lifecycle & Domain Flow

```mermaid
flowchart TD
    subgraph Employee Submission
        A["Pegawai Pemohon"] -->|"Pilih Tanggal, Shift & Rekan Pengganti"| B("Form Pengajuan Tukar Jaga")
        B -->|"Validasi Roster Aktif & Site Sama"| C{"Submit Berhasil?"}
        C -->|"Ya"| D[("shift_swap_requests: PENDING")]
    end

    subgraph Decision Routing & Delegation
        D --> E{"Toggle Delegasi Danru?"}
        E -->|"ON"| F["Step: COORDINATOR / DANRU"]
        E -->|"OFF"| G["Step: ADMIN DIRECT"]
        F --> H["Danru Dashboard: Modul Approval"]
        H -->|"Danru Approve/Reject"| I{"Keputusan Danru?"}
        F -.->|"SLA Menipis / Takeover"| G
        G --> J["Superadmin Manual Approval: Tab Tukar Jaga"]
        J -->|"Superadmin Approve/Reject"| K{"Keputusan Admin?"}
    end

    subgraph Canonical Roster Mutation
        I -->|"Approved"| L["Eksekusi Atomic Roster Swap"]
        K -->|"Approved"| L
        I -->|"Rejected"| M["Status: REJECTED"]
        K -->|"Rejected"| M
        L --> N[("employee_rosters: Pertukaran Shift")]
        N --> O["Attendance Check-in & Payroll Validated ADR-004/005"]
    end
```

---

## 3. Spesifikasi Arsitektur Domain & Database Schema

### 3.1. Entitas `shift_swap_requests` & `shift_swap_site_settings`
Tabel ini mencatat seluruh riwayat pertukaran shift antar-pegawai secara transparan serta setting delegasi per site:

```sql
-- Pengaturan Delegasi Mandat per Site / Penempatan Operasional
CREATE TABLE IF NOT EXISTS shift_swap_site_settings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tenant_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    danru_delegation_enabled INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE(tenant_id, site_id)
);

-- Transaksional Permohonan Tukar Jaga (Kanonikal F6 & Ekstensi 20261011)
CREATE TABLE IF NOT EXISTS shift_swap_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    swap_key TEXT NOT NULL UNIQUE,
    tenant_id INTEGER NOT NULL,
    site_id INTEGER NOT NULL,
    client_id INTEGER NOT NULL,
    requester_employee_id INTEGER NOT NULL,
    requester_user_id INTEGER NOT NULL,
    partner_employee_id INTEGER NOT NULL,
    partner_user_id INTEGER NOT NULL,
    requester_roster_id INTEGER NOT NULL,
    partner_roster_id INTEGER NOT NULL,
    first_duty_date TEXT NOT NULL,
    second_duty_date TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN (
        'PENDING_PARTNER','PENDING_APPROVAL','APPLIED','REJECTED','CANCELLED'
    )),
    reason_note TEXT NOT NULL,
    source_snapshot_json TEXT NOT NULL,
    source_checksum TEXT NOT NULL,
    result_json TEXT,
    approval_task_key TEXT,
    delegated_to_danru INTEGER NOT NULL DEFAULT 1,
    requested_at TEXT NOT NULL,
    decided_at TEXT,
    decided_by_user_id INTEGER,
    decision_actor_role TEXT,
    decision_note TEXT,
    revision INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (requester_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT,
    FOREIGN KEY (partner_roster_id) REFERENCES employee_rosters(id) ON DELETE RESTRICT
);
```

### 3.2. Konfigurasi Toggle Delegasi Mandat (`shift_swap_site_settings`)
Pilihan delegasi ke Danru dikendalikan secara fleksibel:
- **Scope**: Per-Site (Project / Penempatan Operasional).
- **Default**: `1` (ON / Aktif).
- Ketika **ON**: Route approval dibuka untuk Danru di Site terkait dan Superadmin siaga sebagai fallback.
- Ketika **OFF**: Mandat ditarik penuh oleh Superadmin; Danru tidak dapat mengeksekusi persetujuan di dashboard mereka.

---

## 4. Rancang Bangun Antarmuka (UI/UX Specifications)

Sesuai dengan ketentuan **AGENTS.md Bagian 7 (Canonical UI Color Palette & Panel Design Standard)**, seluruh elemen UI mendukung Dark/Light mode, layout responsif, dan menggunakan token warna kanonikal.

### 4.1. UI Superadmin: Tab "Tukar Jaga" di Halaman Manual Approval (`admin_approvals.html`)
Terletak berdampingan dengan subtab `Attendance`, `Leave`, `Movement & Rehire`, dan `Workflow Analytics`.

#### Fitur Utama Tab Superadmin:
1. **Control Header & Mandate Toggle**:
   - Kontrol status delegasi interaktif:
     - Toggle Switch bergaya iOS/Modern: `Delegasi Mandat ke Danru [ON / OFF]`.
     - Status Chip: `Mandat Aktif di Danru (Superadmin Fallback Siaga)` jika ON, atau `Mandat Penuh Superadmin` jika OFF.
     - Penjelasan ringkas untuk operator: *"Ketika aktif, Danru pada Project terkait dapat menyetujui langsung. Superadmin tetap dapat melakukan approval sewaktu-waktu (fallback override)."*
2. **Modern Executive KPI Cards (CSS Grid 4-Kolom)**:
   - **Card 1 (Blue Strip)**: Total Permohonan (Headcount/Volume).
   - **Card 2 (Amber Strip)**: Menunggu Review (Pending Approval).
   - **Card 3 (Green Strip)**: Selesai Disetujui (Approved & Roster Applied).
   - **Card 4 (Purple Strip)**: Fallback Takeovers (Jumlah yang disetujui langsung oleh Superadmin).
3. **Filter Toolbar (`.proj-op-filter-bar`)**:
   - Filter Status: `Semua`, `Menunggu Review`, `Disetujui`, `Ditolak`.
   - Filter Pencarian Nama Karyawan / NIP.
4. **Tabel Data Operasional Tukar Jaga**:
   - Kolom: No. Request & Tanggal, Pemohon, Rekan Pengganti, Project, Alasan, Status Mandat, dan Tombol Aksi (`Setujui` / `Tolak`).

---

### 4.2. UI Danru: Modul Tambahan "Approval" di Dashboard Employee
Ketika seorang karyawan yang memiliki mandat Danru (Komandan Regu / Supervisor) membuka dashboard employee:

#### Mekanisme Identifikasi Danru (Eligibility Check):
Karyawan dikenali sebagai Danru jika memenuhi salah satu dari kriteria berikut:
1. Terdaftar sebagai supervisor/lead pada penugasan site atau `supervisor_sites`.
2. Jabatan aktif (`positions.code` atau nama jabatan) mengandung kata kunci `DANRU`, `KOMANDAN REGU`, `CHIEF`, atau `SUPERVISOR`.

#### Tampilan Antarmuka di Dashboard Employee:
1. **Navigasi & Hero Banner**:
   - Jika Toggle Delegasi **ON**: Pada deretan quick menu / operational cards muncul banner & link khusus:
     - Judul: **Approval Tukar Jaga**.
     - Subteks: *"Persetujuan pertukaran dinas anggota regu penempatan Anda."*
     - Badge Counter: Angka menampilkan jumlah permohonan menunggu tindakan.
   - Jika Toggle Delegasi **OFF**: Modul ini disembunyikan secara rapi dari dashboard Danru.
2. **Halaman Workspace Approval Danru (`employee_shift_swap_danru.html`)**:
   - Menampilkan daftar permohonan khusus anggota yang berada pada Site dan Regu di bawah kepemimpinannya.
   - Kartu KPI 4-kolom standar eksekutif.
   - Tombol Aksi Cepat: `Setujui Tukar` dan `Tolak` (dengan modal catatan konfirmasi).

---

### 4.3. UI Pengajuan Tukar Jaga di Sisi Karyawan (Wiring End-to-End)
Menghubungkan form pengajuan karyawan pada antarmuka karyawan (`employee_v2.html`, `employee_v2_page.html`, dan `employee.html`):
1. **Pilihan Tanggal Dinas Pemohon**: Membaca jadwal riil pemohon dari `employee_rosters`.
2. **Pilihan Rekan Pengganti (Counterpart)**: Dropdown hanya memuat rekan kerja aktif yang memiliki Assignment pada Site (`site_id`) yang sama.
3. **Validasi Otomatis**:
   - Menolak jika jadwal sudah dikunci (`locked_at IS NOT NULL`).
   - Menolak jika shift sama persis pada tanggal yang sama.
   - Menolak permohonan ganda pada tanggal yang sama.
4. **Eksekusi Atomik & Kepatuhan ADR-004 & ADR-005**:
   - Saat disetujui (oleh Danru maupun Superadmin), `shift_id` kedua personil ditukar secara atomik di `employee_rosters` sehingga presensi dan payroll langsung akurat.

---

## 5. Implementasi & Verifikasi Kode yang Telah Selesai

- **Migrasi**: `migrations/20261011_shift_swap_requests.sql`
- **Service Layer**: `services/shift_swap_service.py`
- **Blueprint API**: `services/shift_swap_blueprint.py` (terdaftar di `app.py`)
- **Template Superadmin**: `templates/dashboard/admin_approvals.html`
- **Template Danru**: `templates/dashboard/employee_shift_swap_danru.html`
- **Template Employee**: `templates/dashboard/employee_v2.html`, `templates/dashboard/employee_v2_page.html`, `templates/dashboard/employee.html`
- **Integration Tests**: `tests/test_shift_swap_workflow.py` (3 passed, 100% green)
- **Regression Tests**: `tests/test_shift_swap_f6.py` (6 passed, 100% green)
