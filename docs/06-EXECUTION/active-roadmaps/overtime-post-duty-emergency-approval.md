---
title: Post-Duty & Emergency Unscheduled Duty Approval (1 Hari Duty Susulan)
document_type: active-roadmap
status: IMPLEMENTED_LOCAL_VERIFIED
module: timesheet-overtime
owner: time-review
last_verified: 2026-12-22
related_adrs:
  - docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
related_roadmaps:
  - docs/06-EXECUTION/active-roadmaps/overtime-post-checkout-approval.md
  - docs/06-EXECUTION/active-roadmaps/work-time-overtime-enhancement.md
---

# Post-Duty & Emergency Unscheduled Duty Approval (1 Hari Duty Susulan)

Dokumen ini merumuskan rancangan resmi jalur **Overtime Harian / 1 Hari Duty Setelah Bertugas (`post_duty` / Darurat Penebalan)** yang tetap mematuhi **ADR-004** (*Roster is the daily schedule authority*), **ADR-005** (`Attendance → Timesheet → Overtime → Payroll`), dan melengkapi fitur **Post-Checkout Overtime Per Jam** yang sudah diimplementasikan pada `overtime-post-checkout-approval.md`.

---

## 1. Latar Belakang Operasional

Pada proyek pengamanan atau alih daya operasional, sering terjadi kondisi darurat mendadak (mis. kerusuhan, unjuk rasa, bencana, gangguan keamanan mendesak) yang membutuhkan **penebalan / penambahan personel segera**:
- Personel yang dipanggil berada pada hari **Off** (`is_off_day = 1`) atau **belum memiliki roster** pada tanggal tersebut.
- Personel tidak sempat menunggu approval Client PIC sebelum berangkat dan check-in di Site.
- Jalur **1 Hari Duty** *existing* (`authorization_type = 'duty'`, `approval_timing = 'pre_checkout'`) secara ketat menolak pengajuan maupun approval setelah shift dimulai, setelah ada check-in, atau ketika roster hari itu sudah terpublikasi/locked, serta `/api/attendance/checkin` memblokir check-in bila `work_plan.ready == False` (`employee_roster_missing`).

---

## 2. Temuan Celah pada Jalur `1 Hari Duty` Saat Ini

1. **Gate Check-in Tanpa Roster**: Check-in ditolak (`409 Employee Roster belum siap untuk tanggal ini`) ketika pegawai tidak memiliki baris `employee_rosters` aktif pada tanggal tersebut.
2. **Validasi Minimum Menit Duty Terlalu Rendah**: `_evaluate_overtime_request_with_conn` masih mengecek `policy.minimum_eligible_minutes` (default `30` menit) untuk `overtime_type = 'duty'`. Secara teoretis, hadir 31 menit bisa lolos menjadi 1 hari duty penuh.
3. **Batas Atas Menit Duty Di-hardcode `480` Menit**: Pola shift sekuriti **12 jam (720 menit)** berpotensi terpotong ke 8 jam jika memakai fallback hitungan per jam (`overtime_duty_rate == 0`).
4. **Belum Ada Saklar Policy & Jalur Approval Post-Duty**: Tidak ada `allow_post_duty_approval` dan tidak ada opsi check-in penebalan darurat di DSBEV1.

---

## 3. Keputusan Desain v1 (Disetujui 2026-12-22)

1. **Check-in Darurat Tanpa Roster / Hari Off Dikendalikan Policy Toggle (Default OFF)**
   - Bila aktif pada Overtime Policy Site/Client/Tenant, karyawan ber-Assignment aktif tetap boleh Check-in/Check-out di Site meskipun berstatus **Off** atau **belum ada roster**.
   - Check-in ini langsung tercatat sebagai **indikasi duty darurat/penebalan (`unscheduled_emergency`)** — **BUKAN** klaim otomatis yang langsung dibayar. Pembayaran tetap mensyaratkan pengajuan eksplisit, pemenuhan durasi kerja, **approval Client PIC**, Timesheet approved/locked, dan Overtime period lock.
   - Verifikasi fisik Site (GPS radius, Selfie live, atau QR Site sesuai policy Attendance Site) tetap wajib agar tidak terjadi absensi fiktif.
2. **Syarat Kerja Penuh dengan Batas Toleransi Konfigurabel di Policy**
   - Kelayakan **1 Hari Duty penuh** dihitung terhadap target durasi penuh (durasi Shift referensi saat approval, atau `480` menit sebagai acuan kandidat awal), dikurangi **`duty_shortfall_tolerance_minutes`** (default `90` menit; rentang `0..480`).
   - Contoh: target shift 8 jam (`480` menit) dengan toleransi `90` menit → durasi minimum sah 1 hari duty adalah `390` menit (6 jam 30 menit). Pegawai yang bekerja `6 jam 45 menit` (`405` menit) tetap dianggap memenuhi 1 hari duty penuh karena masih dalam batas toleransi.
   - Jika durasi aktual tetap berada di bawah `(target - toleransi)`, policy menentukan perilaku eksplisit lewat **`duty_below_minimum_behavior`** (`hourly_fallback` = jatuh ke perhitungan per jam aktual | `reject` = tidak layak dibayar).
3. **Batas Maksimum Menit Duty Dinamis (`duty_maximum_minutes`)**
   - Mengganti hardcode `480` menit menjadi kolom policy `duty_maximum_minutes` (default `720` menit / 12 jam; rentang `60..1440`).
4. **Cakupan Aktor v1**
   - **v1**: Pengajuan mandiri oleh **Employee di DSBEV1** → **Review & Approval Client-only di Client Dashboard** → **Monitoring Read-only Admin/Superadmin di Work Time → Overtime**.
   - **Out-of-Scope v1 (Rencana v2)**: **Batch Dispatch / Pengajuan Kolektif Insiden oleh Danru / Admin Ops** ditunda untuk iterasi berikutnya.

---

## 4. Arsitektur & Skema Data

### A. Reuse Tabel Kanonikal (Tanpa Tabel Kalkulasi Baru)
Jalur darurat/post-duty menggunakan ulang **`overtime_authorizations`** dengan `authorization_type = 'duty'` dan `approval_timing = 'post_checkout'`.

### B. Penambahan Kolom Additive pada `overtime_policies`
| Kolom | Tipe | Default | Keterangan |
|---|---|---|---|
| `allow_post_duty_approval` | `INTEGER NOT NULL` | `0` | Toggle utama **Izinkan approval 1 hari duty setelah bertugas** (default **OFF**). |
| `allow_emergency_unscheduled_checkin` | `INTEGER NOT NULL` | `0` | Izinkan check-in saat **Off / tanpa roster** sebagai indikasi penebalan darurat (hanya berlaku jika `allow_post_duty_approval = 1`). |
| `duty_shortfall_tolerance_minutes` | `INTEGER NOT NULL` | `90` | Batas toleransi kekurangan jam terhadap durasi penuh shift (`0..480` menit). |
| `duty_maximum_minutes` | `INTEGER NOT NULL` | `720` | Batas maksimum menit untuk 1 hari duty (`60..1440` menit). |
| `duty_below_minimum_behavior` | `TEXT NOT NULL` | `'hourly_fallback'` | Perilaku bila di bawah `(target - toleransi)`: `'hourly_fallback'` atau `'reject'`. |

### C. Kolom Tambahan pada `overtime_authorizations`
| Kolom | Tipe | Keterangan |
|---|---|---|
| `incident_reference` | `TEXT` | Nomor insiden / berita acara / rujukan perintah cepat (opsional, maks 120 karakter). |
| `duty_reference_shift_id` | `INTEGER` | Shift Site yang dipilih Client PIC sebagai referensi durasi & kategori (`duty_maximum_minutes`, jadwal pembanding toleransi). |

### D. Kepatuhan ADR-004 (`employee_rosters` & `roster_publications`)
- Untuk **`post_duty`** yang berasal dari hari yang sudah lewat atau memiliki `roster_publications` berstatus `PUBLISHED`, sistem **tidak mengubah checksum roster yang sudah dipublikasikan**.
- Saat Check-in darurat tanpa roster, `_resolve_employee_work_plan_with_conn` menghasilkan work plan khusus bersumber dari Assignment aktif + Site + Work Mode `ONSITE` dengan penanda `source = 'emergency_unscheduled'` (hanya jika `allow_post_duty_approval = 1` dan `allow_emergency_unscheduled_checkin = 1`).
- Event Check-in menyimpan snapshot kontrak tersebut secara *immutable* (`attendance_events.metadata_json` / `source_snapshot`), sehingga Check-out dan `attendance_calculations` menghitung `gross_work_minutes`, `break_minutes`, dan `net_work_minutes` secara kanonikal dengan `day_type = 'rest_day'` (atau `'holiday'` jika tanggal merah).

---

## 5. Kontrak API & Guard Server

1. **`GET /api/overtime/authorizations/post-duty-candidates`** *(Employee only)*
   - Memindai tanggal check-out terbaru dalam `post_checkout_max_days` di mana:
     - Check-in + Check-out valid tercatat untuk tanggal yang awalnya berstatus `off_day`, `holiday`, atau `emergency_unscheduled` (tanpa working roster terjadwal);
     - Belum ada otorisasi `duty` aktif pada `(employee_id, work_date)`.
   - Mengembalikan `net_work_minutes`, `checkin_at`, `checkout_at`, `emergency_indication` (`true`/`false`), metadata policy (`enabled`, `allow_emergency_unscheduled_checkin`, `duty_shortfall_tolerance_minutes`, `duty_maximum_minutes`, `duty_below_minimum_behavior`), serta `blockers` (koreksi terbuka / Timesheet terkunci / sudah ada klaim duty).
2. **`POST /api/attendance/checkin`** *(DSBEV1 Check-in Darurat)*
   - Jika `work_plan.ready == False` karena `employee_roster_missing`, atau `work_plan.is_off_day == True`:
     - Jika mode check-in menyertakan `emergency_duty=1` **DAN** policy efektif Site mengaktifkan `allow_post_duty_approval = 1` & `allow_emergency_unscheduled_checkin = 1` **DAN** Assignment Site aktif valid: izinkan check-in dengan GPS/Selfie/QR tetap penuh, tandai `emergency_duty = True` + catatan singkat alasan penebalan.
     - Jika toggle **OFF** → tetap blokir `409 Employee Roster belum siap untuk tanggal ini` seperti perilaku existing.
3. **`POST /api/overtime/authorizations`** *(cabang `authorization_type='duty'` + `approval_timing='post_checkout'`)*
   - Guard wajib:
     - Policy efektif `allow_post_duty_approval == 1`;
     - Dalam rentang `post_checkout_max_days`;
     - Memiliki bukti Check-in + Check-out valid pada tanggal tersebut dan tidak ada koreksi absensi terbuka / Timesheet terkunci;
     - `employee_instruction_confirmed == True`, `instructed_by_name`, `instructed_by_role`, `instruction_channel`, `duty_mode` (`addition` | `replacement`), `reason`, dan opsional `incident_reference`;
     - Mengabaikan manipulasi durasi dari client — durasi diambil dari bukti absensi kanonikal;
     - Idempotent via `Idempotency-Key`.
4. **`POST /api/overtime/authorizations/<id>/approve|reject`** *(Client-only)*
   - Khusus `{"client_admin", "client_supervisor"}`.
   - Saat **Approve**, Client PIC memilih Shift Site referensi (atau pegawai yang digantikan bila mode `replacement`) untuk menetapkan `target_shift_minutes`.
   - Server melakukan **evidence drift check** (Check-in/Check-out dan `observed_minutes` tidak berubah sejak submit), mengunci `approved_minutes = actual_minutes = min(net_work_minutes, duty_maximum_minutes)`, serta menyimpan `policy_id`, `policy_version`, dan batas toleransi pada snapshot.
5. **Materialisasi & Evaluasi (`_evaluate_overtime_request_with_conn`)**
   - Menggunakan `required_duty_minutes = max(policy.minimum_eligible_minutes, target_shift_minutes - duty_shortfall_tolerance_minutes)`.
   - Jika `net_work_minutes >= required_duty_minutes` → layak **1 Hari Duty penuh** (`overtime_duty_rate * multiplier`, dengan fallback tarif jam menggunakan cap `duty_maximum_minutes`).
   - Jika `net_work_minutes < required_duty_minutes`:
     - `duty_below_minimum_behavior == 'hourly_fallback'` → dihitung proporsional per jam aktual (capped ke `duty_maximum_minutes`) dan ditandai di `evidence_snapshot_json`.
     - `duty_below_minimum_behavior == 'reject'` → status perhitungan `ineligible` (alasan `duty_below_minimum_with_tolerance`) agar muncul di Rekonsiliasi Admin.

---

## 6. Rencana Implementasi Bertahap

- **Phase 1 — Schema & Policy API/UI** *(done — local verified)*
  - Kolom additive `overtime_policies` (`allow_post_duty_approval`, `allow_emergency_unscheduled_checkin`, `duty_shortfall_tolerance_minutes`, `duty_maximum_minutes`, `duty_below_minimum_behavior`) & `overtime_authorizations` (`incident_reference`, `duty_reference_shift_id`).
  - Validasi batas policy (`duty_shortfall_tolerance_minutes: 0..480`, `duty_maximum_minutes: 60..1440`, `duty_below_minimum_behavior in {'hourly_fallback', 'reject'}`), audit log, dan form kontrol di **Work Time → Overtime → Overtime Policy**.
- **Phase 2 — Emergency Check-in & Post-Duty Backend** *(done — local verified)*
  - Indikasi & izin check-in darurat pada `_resolve_emergency_duty_policy_context_with_conn`, `_build_emergency_unscheduled_work_plan_with_conn`, `_attendance_readiness_for_user`, `/api/attendance/checkin`, `/api/attendance/proof`, `/api/employee/legacy-state`, dan snapshot check-out (`_attendance_open_business_date`).
  - Endpoint `GET /api/overtime/authorizations/post-duty-candidates`, submit & approve `post_checkout` duty + evidence drift check, serta logika toleransi & `duty_maximum_minutes` di `_evaluate_overtime_request_with_conn`.
- **Phase 3 — UI (DSBEV1, Client Dashboard, Admin Monitoring)** *(done — local verified)*
  - **DSBEV1 Presensi**: Banner/toggle **"Check-in Penebalan / Darurat"** hanya saat policy mengizinkan dan roster hari ini kosong/Off.
  - **DSBEV1 Izin → Lembur → Duty Darurat**: Tab/opsi **Duty Darurat** dengan bukti jam hadir read-only, indikator toleransi jam penuh, konfirmasi perintah, dan rujukan insiden.
  - **Client Dashboard**: Inbox **Lembur Aktual & Duty Darurat** dengan pemilih shift acuan (`duty_reference_shift_id`), info durasi vs toleransi, dan preset alasan tolak *"Tidak ada perintah penebalan"*.
  - **Admin Work Time → Overtime**: Filter `Duty Susulan / Darurat`, badge `Post-Duty · Darurat`, insiden, toleransi terpakai, dan audit trail.
- **Phase 4 — Verification & Docs** *(done — local verified)*
  - Regression test lengkap di `tests/test_overtime_post_duty_phase1_4.py` + `tests/test_overtime_post_checkout_phase1.py` + `tests/test_overtime_post_checkout_phase2_3.py`.
  - Pembaruan `docs/05-MODULES/timesheet-overtime.md` dan `docs/05-MODULES/attendance.md`.

---

## 7. Rencana Pengembangan Berikutnya (v2 — Ditunda)

- **Batch Dispatch / Pengajuan Kolektif Insiden oleh Danru / Ops**: kemampuan komandan regu mengajukan beberapa personel yang sudah Check-in di lokasi saat kerusuhan dalam satu berita acara insiden, tetap membutuhkan persetujuan Client PIC.
