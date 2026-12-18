---
title: Patrol Ops & Guard Tour — Consolidated Knowledge, Audit, Fixes, & Roadmap
document_type: reference
status: ACTIVE
module: patrol-ops
owner: patrol-ops
last_verified: 2026-12-18
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/mobile_api.py
  - services/mobile_guard_tour.py
  - templates/dashboard/admin_guard_tour.html
  - templates/dashboard/admin_patroli_ops.html
  - templates/dashboard/employee_v2_page.html
  - templates/dashboard/dsbev1/_tab_guard_tour.html
  - static/js/dsbev1_guard_tour.js
  - static/css/dsbev1_guard_tour.css
  - templates/dashboard/employee_v2_patrol_group.html
  - static/js/employee_v2.js
  - static/js/employee_v2_pages.js
  - static/js/employee_v2_patrol_ops.js
  - static/js/employee_v2_patrol_map.js
  - static/js/global_project_filter.js
  - tests/test_patrol_capability_v2_sync.py
  - tests/test_mobile_guard_tour_p1.py
  - tests/test_guard_tour_p2.py
  - tests/test_guard_tour_p3.py
  - tests/test_guard_tour_p4.py
  - tests/test_hris_flow_integrity.py
  - tests/test_employee_v2_policy_freeze_audit.py
  - tests/test_employee_dashboard_v2.py
---

# Patrol Ops & Guard Tour — Consolidated Knowledge, Audit, Perbaikan, & Rencana Penyempurnaan

Dokumen ini menghimpun seluruh knowledge terbaru, hasil audit & perbaikan keterhubungan Patroli Ops + Guard Tour, analisis komprehensif **modul Guard Tour sebagai modul tunggal** (kebutuhan industri, gap, backend, Admin, Employee V2, Android Kotlin), serta realisasi **Prioritas 1 & Prioritas 2** dan rencana **Prioritas 3 & Prioritas 4**.

Dokumen kanonikal utama modul tetap berada pada [patrol-ops.md](../05-MODULES/patrol-ops.md).

---

## 1. Knowledge & Pencapaian Terbaru (Baseline)

### 1.0 Status Integrasi DSBEV1 (2026-12-18)

Guard Tour kini tersedia langsung di pane 2 Dashboard Employee V1. Surface V1 memakai API Guard Tour session yang sama dengan V2, menyimpan ronde/scan ke tabel kanonis yang dipantau Admin/Superadmin, dan mengikuti batas Site, Assignment, shift, attendance, serta Employee Capability yang sama. Kemampuan V1 mencakup status dan mulai ronde, scan QR/NFC dengan validasi GPS/selfie route, peta Leaflet/checkpoint, timer ronde/SLA, riwayat, CSV employee-scoped, dan request setup route/checkpoint dengan approval Admin. Web V1 memerlukan koneksi; offline sync tetap melalui native Android Priority 1.

Panel `/dashboard/admin/guard-tour` tetap menjadi konsol konfigurasi, approval, monitoring, dan laporan untuk seluruh client. V1 tidak menulis salinan data lain; perubahan muncul pada dashboard Admin melalui domain `patrol_routes`, `patrol_tours`, `patrol_scans`, dan `guard_tour_setup_requests` yang sudah ada.

### 1.1 Admin Executive Cockpit & Shared Project Scope Filter
- Halaman global `/dashboard/admin/guard-tour` ([admin_guard_tour.html](../../templates/dashboard/admin_guard_tour.html)) dan `/dashboard/admin/patroli-ops` ([admin_patroli_ops.html](../../templates/dashboard/admin_patroli_ops.html)) telah diseragamkan ke tema **Executive Cockpit** modern (Light & Dark Mode token, KPI grid 4-kolom, toolbar filter terpadu, tabel operasional ber-border modern).
- Keduanya memasang komponen shared **Project Scope Filter** (`_project_scope_filter.html` + [global_project_filter.js](../../static/js/global_project_filter.js)) di bagian paling atas sebagai sumber tunggal (`site_id` / project terpilih) dan menghilangkan filter client/site ganda di bawahnya.

### 1.2 Sinkronisasi Employee Capability -> Employee Dashboard V2 & Mobile Bootstrap
- Pengaturan **Employee Capability** oleh Admin (`patrol.guard_tour` dan `patrol.ops` yang disimpan eksplisit dengan `setting_id != None` dan `setting_source_type == None`) langsung menjadi otoritas efektif pada **Employee Dashboard V2** tanpa harus menunggu tenant cutover:
  - Mengendalikan `capabilities`, `nav`, `facilities`, guard masuk langsung halaman (`direct-entry`), serta penolakan server-side `409 CAPABILITY_DISABLED` pada `/api/patrol/*` dan `/api/patrol_ops/*`.
  - `/api/v1/mobile/bootstrap` mengekspos `patrol.guard_tour` dan `patrol.ops` (beserta alias underscore) pada `authorization.capabilities` untuk aplikasi Android Kotlin.

### 1.3 Audit Awal & Perbaikan Mock/Flow Logic Patroli Ops + Guard Tour
Audit menyeluruh pada flow UI -> JS handler -> Flask endpoint -> service -> SQLite persistence menemukan dan langsung menutup celah berikut:

| Area Audit | Temuan Sebelum Perbaikan | Perbaikan yang Diterapkan |
| :--- | :--- | :--- |
| **Employee Capability -> V2** | Toggle ON/OFF `patrol.guard_tour` & `patrol.ops` di Admin Capability tidak memunculkan/menyembunyikan menu & halaman di Employee Dashboard V2. | Menyelaraskan resolver capability di backend, guard direct-entry V2, dan bootstrap mobile; mengembalikan `409 CAPABILITY_DISABLED` bila nonaktif. |
| **Guard Tour Binding V2** | Binding tombol `Start Patrol` di `guardtur` tidak terisolasi ketat pada mode/rute aktif, dan mode `gps` tidak ternormalisasi ke kontrak scan backend. | Scoping binding pada grup `guardtur` (`G`), normalisasi mode `gps` -> `qr` di `submitPatrolScan`, persistensi `area_checks` (`checklist_json`) dan `note` pada `patrol_scans`, serta perhitungan real `progress.pending` & `progress.missed` pada `/api/patrol/status`. |
| **Patroli Ops Metrics & Evidence** | Beberapa ringkasan handover, gate log, incident, dan evidence gallery belum membaca agregat database penuh / belum live-refresh. | Mengaktifkan metrik database penuh (`gate_in`, `gate_out`, `gate_verified`, `incident_progress`, `photo_count`, `video_count`, `document_count`), dukungan upload foto/video/PDF (`event_type="evidence"`), dan sinkronisasi live `/api/patrol_ops/timeline` di [employee_v2_patrol_ops.js](../../static/js/employee_v2_patrol_ops.js). |

---

## 2. Analisis Komprehensif Modul Guard Tour (Modul Tunggal)

Bagian ini mendokumentasikan hasil analisa lengkap modul **Guard Tour** secara tunggal (terpisah dari Patroli Ops), membandingkan kebutuhan umum & khusus patroli *security tag* di industri terhadap kondisi aktual pada **Backend, Dashboard Admin/Superadmin, Employee Dashboard V2, dan Android Kotlin / Mobile API** pada saat audit dilakukan sebelum eksekusi Prioritas 1 & Prioritas 2.

### A. Referensi Keumuman & Kekhususan Modul Guard Tour (*Security Tag Patrol*)

Secara standar industri (aplikasi seperti *TrackTik, GuardPro, QR-Patrol, TrackForce, JWM RFID*), modul Guard Tour khusus keamanan memiliki karakteristik berikut:

1. **Teknologi & Integritas Tag Checkpoint (*Proof of Presence*)**:
   - **NFC / RFID (NTAG / MIFARE Classic/DESFire) & QR**: Tap tag fisik di lapangan (bukan input teks bebas), plus pengikatan UID fisik tag ke checkpoint, serta QR tahan-spoof (dinamis/signed atau *combo* tag + GPS + selfie wajib).
   - **Anti-Fraud & Telemetry**: Deteksi Fake GPS / Mock Location, interval minimal antar titik, kecepatan tempuh tak wajar (*impossible jump*), dan validasi bukti foto/selfie saat diwajibkan.
2. **Penjadwalan Ronde (*Multi-Round Scheduling*) & SLA Window**:
   - Satu shift (8–12 jam) umumnya mewajibkan **beberapa ronde** (misal per 1 jam / 2 jam: Ronde 22:00, 23:00, 00:00, dst.) atau jendela waktu per checkpoint (`window_start`–`window_end` + *grace period*).
3. **Offline-First Queue & Sync (Khas Area Basement/Remote)**:
   - Pos/basement sering tidak ada sinyal seluler/Wi-Fi. Aplikasi lapangan wajib menyimpan manifest rute + daftar checkpoint secara lokal dan menampung scan beserta **timestamp lokal perangkat yang tervalidasi** untuk auto-sync begitu online.
4. **Exception Handling & Eskalasi Real-Time**:
   - Deteksi otomatis & notifikasi ke Danru/Supervisor/Admin untuk: ronde telat dimulai, checkpoint terlewat (*missed*) saat batas waktu lewat, *out-of-sequence*, *too fast*, atau *GPS out-of-radius*.
5. **Peta Operasional Nyata & Pelaporan Klien (*Audit-Ready*)**:
   - Plot koordinat GPS nyata + jalur rute (*polyline*), laporan kepatuhan per ronde/shift/guard (*compliance rate*), ekspor PDF/CSV siap-audit untuk klien, serta cetak massal stiker QR/NFC tag.

---

### B. Analisis Kekurangan, Gap, dan Minus Modul Exist (Baseline Sebelum P1 & P2)

#### 1. Flow & Arsitektur Domain (Backend [app.py](../../app.py))

| Aspek | Kondisi Saat Audit (Sebelum P1/P2) | Dampak / Minus | Status Setelah P1 & P2 |
| :--- | :--- | :--- | :--- |
| **Batasan 1 Ronde per Shift/Hari** | Di `patrol_start()`, jika sudah ada tour `completed` di `(employee_email, today, route_id)`, server menolak: *"Guard Tour sudah selesai untuk shift ini"* | **Kritis**: Security di shift 8–12 jam hanya bisa patroli **1 kali per rute per hari**. Tidak mendukung multi-ronde (mis. patroli tiap jam). | **SELESAI (P2)**: Mendukung `rounds_per_shift` (`1..24`) & `round_interval_minutes` cooldown (`400 ROUND_COOLDOWN`, `400 ALL_ROUNDS_COMPLETED`). |
| **Tidak Ada Jadwal Ronde & SLA Window** | Tabel `patrol_routes` tidak punya `frequency_minutes`, `rounds_per_shift`, `window_start/end`, atau *grace period*; `api_admin_guard_tour_setup_route` juga belum menyimpan `shift_id` meski kolomnya ada | Tidak bisa memantau apakah ronde jam 01:00 atau 02:00 telat atau terlewat (*missed SLA*). | **SELESAI (P2)**: Ditambahkan `rounds_per_shift`, `round_interval_minutes`, `sla_window_minutes`, `shift_id` di `patrol_routes` serta `round_no` & `due_at` di `patrol_tours`. |
| **Bug Shift Malam (Cross-Midnight)** | `patrol_start`, `patrol_scan`, dan `_patrol_status_payload` memakai `today = _today_key()` (tanggal kalender), bukan *business date* Work Plan | Guard shift malam (check-in jam `22:00` hari ke-1) ketika scan pukul `01:00` hari ke-2 dianggap **"belum check-in"** dan kehilangan tour berjalan dari malam sebelumnya. | **SELESAI (P1)**: `_guard_tour_business_date` menjaga business date shift malam aktif lintas tengah malam di Web V2 & Mobile API. |
| **Overnight / Abandoned Tour Tidak Ditutup Otomatis** | Tidak ada scheduler/job yang menutup tour `ongoing` menjadi `incomplete` saat shift/checkout berakhir | Tour yang ditinggal di tengah jalan tetap menggantung berstatus `ongoing`, dan tidak memicu alert *missed checkpoint* real-time. | **SELESAI (P2)**: `_sweep_overdue_and_missed_patrol_tours` + `_notify_guard_tour_missed_alert` + `_close_open_patrol_tours_on_checkout` menutup tour overdue/abandoned dan mengirim alert supervisor idempoten (`missed_alerted_at`). |
| **Selfie Wajib Tidak Benar-Benar Diblokir** | Di `patrol_scan()`, `selfie_valid = True` di-set statis meski `require_selfie` aktif (dan di QR mode `require_selfie` dipaksa `1`), sehingga blok `elif not selfie_valid:` menjadi *dead code* | Setting Admin *"Selfie checkpoint: Wajib saat scan"* hanya bersifat opsional; scan tetap lulus valid tanpa selfie. | **SELESAI (P2)**: Override paksa QR dihapus; `selfie_valid = (not selfie_required) or bool(selfie_path)` menolak `400 SELFIE_MISSING`. |
| **Setup Request Menumpang Tabel Cuti (`leave_requests`)** | `employee_guard_tour_setup_request` menyimpan pengajuan route/checkpoint ke tabel `leave_requests` dengan `leave_type = 'guard_tour_setup'` | **Polusi domain**: Sedikitnya 5 modul lain (`leave`, attendance KPI, payroll, cuti) harus memasang filter `<> 'guard_tour_setup'` agar data cuti/saldo pegawai tidak tercemar. | **SELESAI (P3)**: Dipisahkan ke tabel khusus `guard_tour_setup_requests` + endpoint `/api/admin/guard_tour/setup/requests/<id>/decision` (kompatibilitas baca baris legacy tetap dijaga). |
| **Duplikasi Tabel & Ownership** | Ada 4 tabel tumpang-tindih: `patrol_routes`/`patrol_checkpoints`/`patrol_tours`/`patrol_scans` + mirror `patrol_sessions`/`patrol_logs`, ditambah API ganda Admin (`/api/admin/guard_tour/*`) vs Client (`/api/client/patrol/*`) | Setup Admin & Client terpecah kontraknya; jika endpoint Admin & Client tidak dirawat paralel, fitur menjadi timpang. | **SELESAI PARSIAL (P3)**: Admin Setup kini punya paritas CRUD penuh route/checkpoint, reorder, bind NFC, dan QR PDF memakai helper bersama. |
| **Limit Checkpoint Statis (30)** | `PATROL_MAX_CHECKPOINTS = 30` dikunci keras di konstanta meski tenant memakai tier Pro+ / Enterprise | Tidak membaca limit dinamis dari paket/entitlement tenant. | **SELESAI (P3)**: `_patrol_checkpoint_limit_for_site` membaca paket tenant (`30` default, `60` Pro+, `120` Enterprise). |

---

#### 2. Dashboard Admin & Superadmin ([admin_guard_tour.html](../../templates/dashboard/admin_guard_tour.html))

- **Tab `Permission Approval` Salah Domain** *(Masuk Prioritas 3)*:
  - Memanggil `/api/admin/guard_tour/permissions` yang mengambil `_list_leave_pending()` (mencampur pengajuan cuti/izin pegawai dan `guard_tour_setup`) lalu mengeksekusi `POST /api/leave/approve`. Nama tab *"Permission Approval"* rancu (salah kaprah dari *Perizinan/Leave*) dan tidak memisahkan inbox approval khusus **Setup Route/Checkpoint** dari cuti/izin karyawan.
- **CRUD Setup Checkpoint Admin Tidak Lengkap** *(Sebagian P2 + Lanjutan Prioritas 3)*:
  - Penugasan/input multi-ronde (`rounds_per_shift`, `round_interval_minutes`, `sla_window_minutes`) & hapus paksa selfie QR **sudah ditambahkan pada Prioritas 2**.
  - **Yang masih belum ada di Admin Guard Tour (Prioritas 3)**:
    - Edit satuan nama/koordinat/radius checkpoint yang sudah ada.
    - Hapus / nonaktifkan 1 checkpoint atau 1 route spesifik tanpa mereset satu site penuh (*Reset Route 0*).
    - Drag/reorder urutan (`sequence_no`) checkpoint (endpoint reorder & edit saat ini masih terpusat di `/api/client/patrol/checkpoints/*`).
    - UI selector penugasan route ke **Shift** tertentu pada form Admin (backend `shift_id` sudah menerima parameter di P2).
- **Pengelolaan Tag Fisik & Cetak Massal Belum Ada** *(Masuk Prioritas 3)*:
  - Belum ada fitur **Batch Print QR Tag / Stiker Checkpoint (PDF)** siap tempel untuk site.
  - Belum ada alur **Enroll/Bind UID NFC Fisik** (menempel UID dari hardware/Android ke checkpoint yang ada); NFC tag hanya diisi string acak `GT...` oleh server.
- **Monitoring & Exception Reporting Minim** *(Sebagian P2 + Lanjutan Prioritas 3)*:
  - Status ronde & batas SLA kini tampil pada monitoring admin (P2), namun belum ada tampilan **Peta Lokasi Nyata** (pin checkpoint + jejak GPS guard), filter khusus **Exception / Gagal Scan** (`wrong_sequence`, `scan_too_fast`, `gps_invalid`, `impossible_jump`), maupun laporan kepatuhan ronde/compliance PDF untuk klien (saat ini Export CSV raw scan).

---

#### 3. Employee Dashboard V2 (`guardtur*` di [employee_v2_page.html](../../templates/dashboard/employee_v2_page.html) & [employee_v2_pages.js](../../static/js/employee_v2_pages.js))

- **Live Patrol Map Masih Skematik Grid Statis** *(Masuk Prioritas 4)*:
  - Fungsi `renderPatrolMap` hanya menggambar maksimal **8 titik** (`checkpoints.slice(0, 8)`) pada grid CSS persentase (`12 + (index % 6) * 14%`). Tidak memakai koordinat GPS (`latitude`/`longitude`), tidak ada garis rute (*polyline*), tidak ada posisi live petugas, dan rute dengan 9–30 titik terpotong di visual peta.
- **NFC Scanner di Web Masih Input Teks Biasa** *(Masuk Prioritas 4)*:
  - Input `[data-v2-patrol-nfc-data]` adalah `<input>` teks manual (`Tap / input UID NFC tag`), belum memakai Web NFC (`NDEFReader`) maupun pengamanan terhadap input manual teks UID tag.
- **Mission Control `Timer` Belum Live** *(Sebagian P2 + Lanjutan Prioritas 4)*:
  - Indikator target/progres ronde (`Ronde X/Y`) dan batas waktu SLA (`due_at`) sudah ditambahkan di Prioritas 2, namun baris `Signal: Timer` di tabel Active Team belum menjalankan *live elapsed/countdown ticker* per detik.
- **Export Report Employee Hanya Teks Placeholder** *(Masuk Prioritas 4)*:
  - Pada panel `guardtur_report` tertulis *"AI recommendation dan export PDF/Excel mengikuti integrasi report enterprise"* — belum ada tombol unduh laporan/CSV/PDF maupun detail riwayat per scan (waktu, jarak GPS, status valid/rejected, catatan per titik).
- **Catatan konsolidasi setup request**:
  - Permission granular `patrol.guard_tour_setup` sudah tersedia pada Employee Capability untuk V1/V2. Endpoint request memeriksa keputusan eksplisit capability tersebut dan Admin/Superadmin menyetujui request melalui inbox setup Guard Tour.

---

#### 4. Android Kotlin & Mobile API (`/api/v1/mobile/*`, [services/mobile_api.py](../../services/mobile_api.py), [android-mobile-blueprint.md](../05-MODULES/android-mobile-blueprint.md))

Gap yang ditemukan pada audit awal dan status penanganannya:

1. **Endpoint Guard Tour Native di `/api/v1/mobile/*`** *(SELESAI — Prioritas 1)*:
   - Sebelumnya belum ada route Guard Tour di `mobile_api_bp`. Kini sudah tersedia lengkap di [services/mobile_guard_tour.py](../../services/mobile_guard_tour.py): `GET /api/v1/mobile/patrol/status` (manifest offline), `POST /api/v1/mobile/patrol/start`, `POST /api/v1/mobile/patrol/scan`, dan `POST /api/v1/mobile/patrol/sync` berbasis Bearer JWT + `MobileIdempotencyService`.
2. **`scan_proof` dan Timing Scan pada Offline Queue Android** *(SELESAI — Prioritas 1)*:
   - Offline sync di `/api/v1/mobile/patrol/sync` mengurutkan scan secara kronologis berdasarkan `device_timestamp` yang divalidasi skew-nya (`INVALID_DEVICE_TIME` `422`), bukan waktu server menerima HTTP request, sehingga batch sync 5+ scan saat sinyal kembali tidak ditolak `scan_too_fast`/`impossible_jump`.
3. **Kontrak NFC Hardware & Anti-Fake-GPS** *(SEBAGIAN SELESAI P1, LANJUTAN P3)*:
   - Verifikasi `mock_location` / `is_mock_location` (`400 GPS_MOCK_DETECTED` + kolom `is_mock_location`) sudah diterapkan di **Prioritas 1**.
   - Endpoint khusus **tap & register/bind hardware NFC UID** langsung dari Android Admin/Leader masuk **Prioritas 3**.
4. **Evidence Upload Terpisah / Retry Resumable** *(Masuk Prioritas 3/4)*:
   - Saat ini mobile scan mendukung `selfie_base64` langsung di payload JSON maupun multipart upload; pemisahan *deferred media outbox* tersendiri dapat ditambahkan pada tahap lanjutan bila ukuran media bukti membesar.

---

### C. Ringkasan Prioritas Rekomendasi & Status Eksekusi

| Prioritas | Fokus Utama | Status |
| :--- | :--- | :--- |
| **Prioritas 1** | **Fondasi Android Native & Offline Contract**: `/api/v1/mobile/patrol/*` (`status` manifest, `start`, `scan`, `sync` berbasis `device_timestamp` + `MobileIdempotencyService`), deteksi `is_mock_location`, serta *business date* shift malam lintas tengah malam (`_guard_tour_business_date`). | **DONE & VERIFIED** |
| **Prioritas 2** | **Aturan Bisnis Inti Security Guard Tour**: Multi-ronde dalam 1 shift (`rounds_per_shift`, `round_interval_minutes`, `sla_window_minutes`), auto-close tour overdue/abandoned + alert *missed checkpoint* supervisor idempoten (`PATROL_MISSED_CHECKPOINT_ALERT`), penegakan nyata `require_selfie` (tanpa override QR), dan perbaikan nilai eksplisit `min_scan_interval_seconds = 0`. | **DONE & VERIFIED** |
| **Prioritas 3** | **Admin Guard Tour & Pemisahan Domain**: Pisahkan `guard_tour_setup` dari `leave_requests` ke tabel khusus `guard_tour_setup_requests`, rapikan tab Setup Approval Admin, CRUD penuh checkpoint/route satuan di Admin Setup (edit/hapus/reorder/shift selector), binding UID NFC fisik (Admin + Mobile), cetak massal stiker QR PDF, serta limit checkpoint dinamis per paket tenant (`30`/`60`/`120`). | **DONE & VERIFIED** |
| **Prioritas 4** | **Peningkatan UX Employee V2 & Peta Real Akurasi Tinggi**: Upgrade `guardtur_map` dan monitoring Admin ke peta Leaflet GPS aktual seluruh titik + *polyline* + lingkaran radius ketat (`15m` default, clamp `5–50m`, tolak akurasi kasar `> 35m`), live `watchPosition` + jarak meter ke titik berikutnya, live elapsed/SLA timer pada Mission Control & Map, riwayat scan + ekspor CSV patroli Employee V2 (`/api/patrol/report/export`), serta permission granular `patrol.guard_tour_setup`. | **DONE & VERIFIED** |

---

## 3. Bukti Verifikasi & Status Rilis Git

- **Pengujian Otomatis (setelah edit terakhir Prioritas 2)**:
  - `python -m pytest tests/test_guard_tour_p2.py tests/test_mobile_guard_tour_p1.py tests/test_patrol_capability_v2_sync.py tests/test_hris_flow_integrity.py tests/test_employee_v2_policy_freeze_audit.py -v` -> **52 passed** (`0 failed`).
  - `python -m pytest tests/test_employee_dashboard_v2.py -k "patrol or guard_tour or guardtur or final_hardening" -v` -> **7 passed, 41 deselected** (termasuk `test_employee_v2_final_hardening_assets_and_guardrails`).
- **Status Git**:
  - Branch `dev` di-commit pada `d04d6b96` dan di-push ke `origin/dev`.
  - Branch `main` dipromosikan melalui merge commit `9a97adbc` dan di-push ke `origin/main` dengan `DIFF_FILES_VS_DEV=0`.
