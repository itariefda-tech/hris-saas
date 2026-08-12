---
title: "79 - Shift, Work Mode, Payroll Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/payroll.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# 79 - Shift, Work Mode, Payroll Roadmap

Tanggal: 2026-07-02

## Background

Saat ini field shift dan work mode di Site masih lebih dekat ke data masukan atau metadata operasional. Kebutuhan produksi sudah lebih kompleks:

- Dalam satu office atau site bisa ada beberapa jam kerja berbeda per jabatan atau fungsi.
- Employee operasional lapangan, marketing, admin kantor, security, cleaning, dan supervisor bisa bekerja di site yang sama tetapi dengan jam kerja dan aturan lokasi absensi berbeda.
- Ada employee dengan shift tetap.
- Ada employee dengan shift berubah harian atau mingguan.
- Payroll harus menghitung working day, attendance day, late, absent, dan potongan dari jadwal kerja aktual, bukan hanya dari site.
- Work mode harus menentukan validasi lokasi absensi, bukan menentukan gaji langsung.

Dokumen ini menjadi roadmap implementasi bertahap agar shift/jam kerja dan work mode terkoneksi ke attendance dan payroll secara aman.

## Core Decision

Pisahkan konsep waktu kerja dan lokasi kerja:

```text
Shift / Jam Kerja = kapan employee harus bekerja
Work Mode = dari lokasi mana employee boleh absensi
```

Struktur final yang direkomendasikan:

```text
tenant
-> master_shifts
-> work_mode_policies
-> sites
-> site_shift_availability
-> assignments
-> employee_rosters
-> attendance
-> payroll
```

Makna:

- `master_shifts` adalah katalog jam kerja.
- `work_mode_policies` adalah aturan validasi lokasi absensi.
- `sites` adalah lokasi/geofence operasional.
- `site_shift_availability` membatasi shift yang tersedia di site tertentu.
- `assignments` menempatkan employee ke site, jabatan, default shift, dan default work mode.
- `employee_rosters` menentukan shift dan work mode aktual per employee per tanggal.
- `attendance` membaca jadwal aktual hari itu.
- `payroll` menghitung dari jadwal aktual dan attendance.

## Design Principle

- Site tidak boleh menjadi sumber tunggal shift.
- Site hanya menyimpan geofence/lokasi dan daftar shift yang tersedia.
- Shift final employee untuk tanggal tertentu berasal dari roster.
- Assignment shift hanya fallback ketika roster belum ada.
- Work mode tidak langsung mengubah gaji, tetapi menentukan apakah absensi valid, perlu review, atau ditolak.
- Payroll membaca working days dari roster/assignment, bukan dari jumlah hari kalender mentah.
- Semua perubahan harus additive dan backward compatible dengan data existing.
- Selama transisi, sistem lama tetap berjalan dengan fallback assignment.

## Operating Rule

Prioritas resolusi jadwal harian:

```text
1. employee_rosters untuk employee + tanggal
2. assignments.default_shift_id dan assignments.default_work_mode
3. blokir atau warning jika jadwal kerja tidak lengkap
```

Prioritas validasi lokasi absensi:

```text
1. roster.work_mode_policy_id
2. assignment.default_work_mode_policy_id
3. tenant attendance policy default
```

## Work Mode Model

Work mode adalah aturan lokasi absensi.

Tipe operasional:

| Key | Makna | Validasi Lokasi |
| --- | --- | --- |
| ONSITE / Office | Wajib hadir di office/site | GPS harus masuk radius site |
| CLIENT_VISIT / Visit | Kunjungan client/meeting | GPS direkam dan wajib isi client/tugas |
| REMOTE | Kerja remote | GPS/selfie sesuai policy |

Catatan compatibility:

- `MOBILE` dan `HYBRID` adalah legacy/internal compatibility key dan tidak ditampilkan sebagai pilihan setup operasional baru.
- Setup baru hanya menampilkan Office, Visit, dan Remote.

Field awal:

```text
id
tenant_id
key
name
requires_site_geofence
allows_mobile_gps
requires_selfie
requires_task_context
requires_client_context
requires_approval
is_active
created_at
updated_at
```

## Shift Model

Master shift adalah katalog jam kerja.

Field awal:

```text
id
tenant_id
name
code
start_time
end_time
grace_minutes
minimum_work_minutes
is_overnight
is_off_day
is_active
created_at
updated_at
```

Contoh:

| Shift | Jam |
| --- | --- |
| Office Normal | 08:00-17:00 |
| Ops Siang | 13:00-21:00 |
| Night Shift | 17:00-05:00 |
| Off | libur |

## Phase 0 - Current-State Audit

Tujuan: memastikan titik awal sebelum coding.

- [x] Audit field existing `sites.work_mode`, `sites.shift_mode`, `sites.shift_data`.
- [x] Audit tabel existing `shifts`, `assignments.shift_id`, `attendance_policies.shift_id`.
- [x] Audit payroll path `_calculate_attendance_summary_by_cycle`.
- [x] Audit attendance readiness/check-in/checkout path.
- [x] Audit UI admin/client site yang sudah punya input shift/work mode.
- [x] Audit employee assignment UI apakah sudah pilih shift.
- [x] Audit calendar/schedule table apakah bisa dipakai ulang atau perlu dipisah dari roster.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Current DB fields:
- Current routes:
- Current payroll dependency:
- Current fallback behavior:
- Gaps:
```

What next:

- Audit awal selesai pada 2026-07-02.
- `shifts` existing dipakai ulang sebagai master shift dengan kolom additive.
- `employee_schedules` tetap diperlakukan sebagai calendar schedule; roadmap payroll/attendance memakai `employee_rosters` baru agar sumber jadwal kerja formal tidak bercampur dengan calendar.

## Phase 1 - Data Model Foundation

Tujuan: membuat fondasi data tanpa mengubah behavior lama.

- [x] Tambah/rapikan `master_shifts` atau perluas tabel `shifts` existing.
- [x] Tambah `work_mode_policies`.
- [x] Tambah `site_shift_availability`.
- [x] Tambah `employee_rosters`.
- [x] Tambah kolom fallback pada `assignments` jika belum lengkap:
  - [x] `shift_id`
  - [x] `work_mode_policy_id`
  - [x] `default_work_mode`
- [x] Tambah index:
  - [x] roster employee + date
  - [x] roster site + date
  - [x] shift tenant + active
  - [x] work mode tenant + active
- [x] Buat migration additive di `_init_db()`.
- [x] Backfill minimal shift default dari data existing jika aman.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 1 schema changes:
- Backfill strategy:
- Compatibility notes:
- Test commands:
- Result:
```

Verification:

- [ ] `_init_db()` bisa dijalankan berulang.
- [ ] DB lama tidak kehilangan data.
- [ ] Existing tests payroll/attendance tetap lolos.

What next:

- Phase 1 schema additive selesai pada 2026-07-02.
- Setelah schema aman, lanjut helper resolusi jadwal harian di Phase 2.

## Phase 2 - Daily Work Plan Resolver

Tujuan: satu helper resmi untuk menentukan shift dan work mode employee pada tanggal tertentu.

Tambah helper konseptual:

```text
_resolve_employee_work_plan(employee_user_id, date_key)
```

Return minimal:

```text
employee_user_id
date
source = roster | assignment | site_default | missing
site_id
client_id
shift_id
shift_name
start_time
end_time
grace_minutes
is_overnight
is_off_day
work_mode
work_mode_policy
requires_site_geofence
allows_mobile_gps
requires_task_context
requires_approval
```

Checklist:

- [x] Resolver membaca roster lebih dulu.
- [x] Fallback ke assignment jika roster kosong.
- [x] Fallback ke site default hanya sementara.
- [x] Resolver mendukung overnight shift.
- [x] Resolver mendukung off day.
- [x] Resolver mengembalikan blocker jika tidak ada jadwal.
- [x] Unit test untuk roster > assignment fallback.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 2 resolver behavior:
- Edge cases:
- Tests added:
- Result:
```

What next:

- Phase 2 resolver selesai pada 2026-07-02.
- Resolver belum disambungkan ke attendance/payroll agar go-live schema tetap aman.
- Setelah resolver stabil, sambungkan ke attendance di Phase 3.

## Phase 3 - Attendance Integration

Tujuan: attendance memakai jadwal aktual dan work mode aktual.

Checklist:

- [x] `attendance_readiness` memakai `_resolve_employee_work_plan`.
- [x] Check-in memakai shift start/grace dari work plan.
- [x] Checkout memakai shift end dari work plan.
- [x] Late flag dihitung dari roster shift jika ada.
- [x] Early checkout dihitung dari roster shift jika ada.
- [x] ONSITE wajib geofence site.
- [x] MOBILE boleh di luar geofence tapi tetap rekam GPS/selfie.
- [x] CLIENT_VISIT wajib isi konteks client/tugas di Employee V2 UI.
- [ ] REMOTE mengikuti policy remote.
- [x] Attendance record menyimpan snapshot:
  - [x] `work_plan_source`
  - [x] `shift_id`
  - [x] `shift_name`
  - [x] `scheduled_start`
  - [x] `scheduled_end`
  - [x] `work_mode`
  - [x] `location_validation_status`
- [x] Backward compatibility untuk attendance lama.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 3 attendance behavior:
- Snapshot fields:
- Manual smoke:
- Result:
```

What next:

- Phase 3A attendance resolver integration selesai pada 2026-07-02.
- Phase 3B Employee V2 mobile/client context selesai pada 2026-07-02.
- Policy khusus `REMOTE` masih ditahan karena belum ada UX remote terpisah.
- Setelah Phase 3B aman, payroll bisa membaca data jadwal dan attendance yang sama.

## Phase 4 - Payroll Integration

Tujuan: payroll menghitung dari jadwal kerja aktual.

Aturan payroll:

```text
working_days = jumlah hari dengan roster/assignment kerja
attendance_days = jumlah hari kerja yang punya check-in valid
late_days = jumlah hari check-in > shift start + grace
under_minimum_work_days = jumlah hari kerja dengan durasi check-in/out < shift.minimum_work_minutes
absent_days = working_days - attendance_days - approved_leave_days
off_day = tidak dihitung working day
```

Checklist:

- [ ] `_calculate_attendance_summary_by_cycle` memakai work plan resolver per tanggal.
- [x] Phase 4A dry-run kandidat memakai work plan resolver per tanggal.
- [x] Phase 4A dry-run: hari off tidak masuk working day.
- [x] Phase 4A dry-run: hari roster kerja tanpa check-in menjadi absent.
- [x] Phase 4A dry-run: late memakai shift per tanggal.
- [x] Phase 4A dry-run: minimum work minutes memakai durasi check-in/out per tanggal.
- [ ] Overnight shift tidak merusak tanggal payroll.
- [x] Phase 4A dry-run: FULL_MONTHLY_DEDUCTION resmi tetap memakai baseline lama.
- [x] Phase 4A dry-run: PRORATED_ATTENDANCE resmi tetap memakai baseline lama.
- [x] Phase 4B: payroll detail UI menampilkan diff baseline vs work plan.
- [x] Phase 4B: payroll table memberi badge untuk diff penting.
- [x] Phase 4B: payroll export membawa kolom dry-run review.
- [x] Phase 4C: feature flag tenant/env untuk payroll V2 cutover.
- [x] Phase 4C: flag OFF memakai baseline sebagai official source.
- [x] Phase 4C: flag ON memakai work_plan sebagai official source.
- [x] Phase 4C: rollback switch tenant tersedia di Operational Readiness.
- [x] Payroll detail/export menampilkan official calculation source setelah cutover.
- [x] Payroll record menyimpan ringkasan:
  - [x] `scheduled_work_days`
  - [x] `roster_source_days`
  - [x] `assignment_fallback_days`
  - [x] `off_days`
  - [x] `mobile_work_days`
  - [x] `onsite_work_days`
  - [x] `under_minimum_work_days`
  - [x] `potongan_under_minimum_work`
  - [x] `work_plan_dry_run_json`

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 4A payroll formula:
- Baseline official tetap `attendance_summary_by_cycle`.
- Candidate dry-run memakai `work_plan`.
- Before/after example:
  - baseline 3 hari: working_days=3, absent_days=2
  - work_plan 3 hari: working_days=2, off_days=1, absent_days=1, under_minimum_work_days=1 jika checkout lebih cepat dari minimum shift
- Tests added:
  - `test_shift_workmode_phase4_payroll_dry_run_reads_work_plan_roster`
- Result:
  - py_compile passed
  - manual payroll dry-run smoke passed
  - pytest target not run karena environment tidak punya module pytest
- Phase 4B review UI:
  - Admin payroll detail menampilkan panel Work Plan Dry-Run.
  - Client payroll detail menampilkan preview Work Plan Dry-Run.
  - CSV admin/client membawa kolom work_plan summary dan diff keys.
  - `_payroll_record_payload` parse `work_plan_dry_run_json`.
  - Manual UI marker smoke passed.
- Phase 4C feature flag cutover:
  - Tenant setting `enable_shift_workmode_payroll_v2`.
  - Env override `SHIFT_WORKMODE_PAYROLL_V2`.
  - Official source disimpan di payroll record.
  - Manual cutover smoke passed:
    - OFF: official source baseline, working_days=31
    - ON: official source work_plan, working_days=30
```

What next:

- Phase 5: lanjut UI setup master shift/work mode.
- Setelah master data siap, lanjut mapping site availability, assignment, dan roster UI.

## Phase 5 - Admin UI Master Shift and Work Mode

Tujuan: admin bisa mengelola katalog shift dan work mode.

Checklist:

- [x] Menu Master Jam Kerja / Shift.
- [x] Create/edit/nonaktif shift tenant.
- [x] Validasi overnight shift.
- [x] Validasi jam mulai/jam selesai.
- [x] Menu Work Mode Policy.
- [x] Review/edit work mode policy tenant untuk Office, Visit, Remote.
- [x] Office, Visit, dan Remote tampil sebagai work mode operasional.
- [x] Audit log setiap perubahan create/update.
- [ ] Delete shift/work mode dari UI ditahan sampai dependency mapping lebih jelas.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 5 UI routes:
  - `admin.settings_shift_master_create`
  - `admin.settings_shift_master_update`
  - `admin.settings_work_mode_policy_create`
  - `admin.settings_work_mode_policy_update`
- Screens touched:
  - `templates/dashboard/admin_settings.html`
- Validation rules:
  - shift kerja wajib start/end valid
  - off-day tidak wajib jam kerja normal
  - overnight dihitung otomatis jika start > end
  - work mode key wajib uppercase/number/underscore
- Result:
  - py_compile passed
  - manual helper smoke passed
  - endpoint registration smoke passed
  - pytest target not run karena environment tidak punya module pytest
- Design cleanup:
  - create bebas work mode disembunyikan dari UI.
  - `HYBRID` dan `MOBILE` tidak ditampilkan sebagai pilihan setup baru.
```

What next:

- Setelah master data bisa dibuat, lanjut mapping ke site dan assignment.

## Phase 6 - Site Availability and Assignment UI

Tujuan: site mengatur shift yang tersedia, assignment menentukan shift employee.

Checklist:

- [x] Site detail punya tab/section shift tersedia.
- [x] Admin bisa aktifkan beberapa shift untuk satu site.
- [x] Admin bisa set default shift site.
- [x] Assignment form opsional pilih default shift sesuai compatibility policy.
- [x] Assignment form pilih default work mode.
- [x] Pilihan shift di assignment difilter dari shift yang tersedia di site.
- [x] Existing assignment tanpa shift tetap bisa jalan dengan warning.
- [x] Employee profile menampilkan shift/work mode default.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 6 assignment behavior:
  - assignment create/update menyimpan `shift_id`, `work_mode_policy_id`, dan `default_work_mode`.
  - `_resolve_employee_work_plan` memakai default assignment saat roster harian belum ada.
  - employee admin readiness menampilkan shift/work mode default hari ini.
  - assignment default work mode hanya Office, Visit, atau Remote.
- Compatibility behavior:
  - shift assignment tetap boleh kosong.
  - jika site belum punya availability, backend masih menerima shift master valid agar tenant lama tidak langsung terblokir.
  - jika site sudah punya availability, backend menolak shift assignment yang tidak tersedia di site.
  - Site form tidak lagi menampilkan/menulis `sites.work_mode`, `sites.shift_mode`, atau `sites.shift_data`.
- Manual smoke:
  - manual Phase 6 site availability + assignment smoke passed.
  - manual Phase 6 admin render smoke passed.
- Result:
  - `py_compile` passed.
  - pytest target not run karena environment tidak punya module `pytest`.
```

What next:

- Setelah assignment default rapi, lanjut roster harian.

## Phase 7 - Roster / Jadwal Shift Harian

Tujuan: mendukung employee yang shift-nya berubah tiap hari.

Checklist:

- [x] Menu Roster.
- [x] View roster per site, client, employee, dan periode.
- [x] Create/edit shift per employee per tanggal.
- [x] Work mode per tanggal.
- [x] Off day.
- [x] Bulk generate pola rotasi.
- [x] Copy jadwal minggu/bulan sebelumnya.
- [x] Import CSV/Excel optional.
- [x] Lock roster setelah approved.
- [ ] Approval roster optional.
- [x] Validasi bentrok shift.
- [x] Audit log perubahan roster.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 7 roster flows:
- Bulk tools:
- Approval/lock decision:
- Result:
```

What next:

- Phase 7A core roster selesai pada 2026-07-03.
- Roster harian sudah bisa override assignment default per tanggal.
- Validasi shift memakai site availability jika sudah diset.
- Validasi work mode hanya Office, Visit, Remote.
- Conflict employee/tanggal memakai upsert unik `(employee_user_id, roster_date)`.
- Audit perubahan roster dicatat sebagai `employee_roster`.
- Phase 7B bulk roster tools selesai pada 2026-07-03.
- Bulk generate memakai pattern shift berulang untuk rentang tanggal.
- Copy roster menyalin rentang sumber ke target untuk assignment yang dipilih.
- Import CSV mendukung kolom `assignment_id`, `roster_date`, `shift_id`, `work_mode_policy_id`, `status`, dan `notes`.
- Lock roster memakai kolom `locked_at`, `approved_at`, dan `approved_by_user_id`.
- Approval roster formal masih optional dan belum dipisah dari lock.
- Lanjut Phase 8 Employee V2 and Mobile UX.

## Phase 8 - Employee V2 and Mobile UX

Tujuan: employee memahami jadwal hari ini dan alasan validasi lokasi.

Checklist:

- [x] Employee V2 menampilkan shift hari ini.
- [x] Employee V2 menampilkan work mode hari ini.
- [x] Jika Visit/Remote membutuhkan konteks, UI meminta task/client context sesuai policy.
- [x] Jika ONSITE, UI menampilkan site geofence.
- [x] Attendance readiness menjelaskan blocker secara jelas.
- [x] Selfie/GPS proof menyimpan konteks work mode.
- [x] Payroll personal page menampilkan ringkasan working day, late, absent.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 8 employee UX:
- Mobile smoke devices:
- Result:
```

What next:

- Phase 8 Employee V2 and Mobile UX selesai pada 2026-07-03.
- Attendance page menampilkan kartu jadwal hari ini dari roster/assignment.
- Readiness API mengirim `work_plan_summary`, work mode label, source roster/assignment, dan status geofence.
- Visit/Remote meminta konteks kerja sesuai policy, sedangkan Office menampilkan geofence site.
- Payroll personal page menampilkan ringkasan work plan payroll dan attendance period.
- Setelah employee UX aman, lanjut Phase 9 report, audit, dan payroll review.

## Phase 9 - Reports, Audit, and Payroll Review

Tujuan: admin bisa menjelaskan hasil payroll dari jadwal kerja.

Checklist:

- [x] Report schedule vs attendance.
- [x] Report late/absent berdasarkan roster.
- [x] Report mobile/onsite attendance.
- [x] Payroll review menampilkan hari kerja detail.
- [x] Export payroll menyertakan scheduled/off/mobile/onsite days.
- [x] Audit trail perubahan shift/work mode/roster.
- [x] Warning jika payroll dihitung dengan assignment fallback, bukan roster.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 9 reports:
- Export fields:
- Audit checks:
- Result:
```

What next:

- Phase 9 Reports, Audit, and Payroll Review selesai pada 2026-07-03.
- Payroll API menambah `work_plan_review` per slip.
- Payroll list meta menambah summary readiness cutover, fallback records, critical diff records, dan recent roster audit.
- Admin payroll menampilkan panel Work Plan Review dan alasan per slip.
- Export CSV payroll membawa review status, cutover ready, scheduled/roster/fallback/off/mobile/onsite days, dan critical diff keys.
- Setelah report jelas, lanjut Phase 10 cutover bertahap.

## Phase 10 - Cutover and Backward Compatibility

Tujuan: mengaktifkan model baru tanpa merusak tenant existing.

Checklist:

- [x] Feature flag `SHIFT_WORKMODE_PAYROLL_V2`.
- [x] Tenant opt-in.
- [ ] Migration/backfill tenant existing.
- [x] Fallback assignment untuk tenant belum opt-in.
- [x] Dry-run payroll comparison:
  - [x] old calculation
  - [x] new roster calculation
- [x] Admin warning untuk data shift/roster belum lengkap.
- [x] Rollback switch.
- [x] Production smoke checklist.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 10 cutover tenants:
- Dry-run diff: payroll review summary dan critical diff blocker tersedia.
- Rollback command: tenant setting OFF atau unset `SHIFT_WORKMODE_PAYROLL_V2`.
- Result: tenant opt-in dijaga pre-cutover readiness; assignment fallback tetap backward compatible.
```

What next:

- Setelah tenant pilot stabil, lanjut Phase 11 untuk migration/backfill hardening dan menjadikan Work Plan/Roster default baru.

## Phase 11 - Default Model and Migration Hardening

Tujuan: memperkuat jalur dari opt-in tenant menuju model default baru tanpa kehilangan rollback dan audit.

Checklist:

- [x] Backfill plan untuk tenant existing yang masih berat di assignment fallback.
- [x] Approval eksplisit untuk Work Plan Review sebelum cutover.
- [x] Cutover blocker untuk payroll record yang belum approved review.
- [x] Monitoring lintas tenant untuk fallback days, critical diff, pending approval, dan rollback events.
- [x] Export/report membawa status approval review.
- [x] Persiapan default model melalui monitoring dan guard, bukan switch global langsung.
- [ ] Bulk approve Work Plan Review per periode.
- [ ] Migrasi/sinkronisasi opsional `employee_schedules` ke `employee_rosters`.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 11 migration hardening:
- Backfill plan:
- Work Plan Review approval:
- Tenant monitor:
- Result:
```

What next:

- Lanjut Phase 12 pilot rollout dan default policy bertahap.

## Phase 12 - Pilot Rollout and Default Policy

Tujuan: menaikkan Payroll V2 dari opt-in manual menuju rollout bertahap yang terukur.

Checklist:

- [x] Bulk approve Work Plan Review per periode.
- [x] Pilot runbook/checklist tercatat di audit aplikasi.
- [x] Default policy mode: tenant opt-in, pilot, new tenant default, global default.
- [x] Tenant override agar global default tetap bisa rollback OFF.
- [x] Alert monitor untuk tenant Payroll V2 ON dengan fallback days, critical diff, atau pending review.
- [x] Sync opsional `employee_schedules` ke `employee_rosters`.
- [ ] Preview modal sebelum bulk approve atau sync schedule.
- [ ] Job queue/background worker untuk tenant besar.
- [ ] Alert delivery ke email/in-app notification.
- [ ] Terapkan `new_tenant_default` saat tenant baru dibuat.

Output yang direkam:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
- Phase 12 pilot rollout:
- Bulk approve:
- Pilot runbook:
- Default policy:
- Schedule sync:
- Result:
```

What next:

- Lanjut Phase 13 production rollout automation.

## Docs TODO Protocol

Selama pengerjaan, setiap sesi wajib update file:

```text
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
```

Template isi:

```text
# TODO - Shift Work Mode Payroll

Last updated:
Current phase:
Current branch:
Last commit:

## Current Goal

## Done This Session

## Files Changed

## Commands Run

## Verification Result

## Open Risks

## Next Step

## Resume Prompt
Lanjutkan roadmap 79 phase <x>. Baca docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md dulu, lalu lanjut dari Next Step.
```

Aturan:

- Update TODO sebelum mulai edit besar.
- Update TODO setelah selesai satu sub-step.
- Catat command test yang dijalankan.
- Catat test yang gagal dan alasan.
- Catat file yang disentuh.
- Jangan mengandalkan chat history sebagai satu-satunya catatan.
- Kalau koneksi mati, sesi berikutnya wajib mulai dari file TODO.

## Initial Implementation Order

Rekomendasi urutan paling aman:

1. Phase 0 audit.
2. Phase 1 schema additive.
3. Phase 2 resolver.
4. Phase 3 attendance integration.
5. Phase 4 payroll integration.
6. Phase 5-7 UI setup dan roster.
7. Phase 8-10 UX, report, dan cutover.

Alasan:

- Payroll tidak boleh diubah sebelum resolver jadwal stabil.
- Attendance harus memakai resolver yang sama dengan payroll.
- UI bisa menyusul setelah behavior backend jelas.
- Roster adalah kebutuhan utama untuk shift berubah harian, tetapi assignment fallback perlu tetap hidup untuk tenant existing.

## Acceptance Criteria

Implementasi dianggap selesai jika:

- Employee dengan shift tetap dihitung payroll dari assignment shift.
- Employee dengan shift berubah harian dihitung payroll dari roster.
- Hari off tidak dihitung absent.
- Shift overnight tidak merusak tanggal attendance/payroll.
- Marketing/client visit bisa absensi di luar site sesuai work mode.
- Ops lapangan/mobile bisa absensi di luar site sesuai work mode.
- Admin bisa menjelaskan payroll dari report schedule vs attendance.
- Tenant existing tidak rusak saat fitur belum diaktifkan.
- Semua perubahan punya audit trail.
