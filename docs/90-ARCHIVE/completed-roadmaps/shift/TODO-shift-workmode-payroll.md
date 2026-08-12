---
title: "TODO - Shift Work Mode Payroll"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/payroll.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# TODO - Shift Work Mode Payroll

Last updated: 2026-07-19
Current phase: SHIFT-R1H - Schema Contract Cleanup, complete
Current branch: main
Last commit: not recorded

> DS-5 supersession (2026-07-20): Payroll V2, Work Plan, Attendance summary, and
> `assignment_fallback_days` references below describe the historical compatibility
> path only. Official Payroll generation now requires an approved/locked canonical
> Timesheet plus a locked Overtime period and persists that authority snapshot as
> `approved_timesheet_and_overtime`. Assignment fallback must not be interpreted as
> a current schedule or Payroll authority.

## Current Goal

Menyiapkan penerapan shift/jam kerja dan work mode yang tersambung ke attendance dan payroll sesuai roadmap 79.

> Correction status: keputusan Employee-centric SHIFT-R1B–R1H menggantikan
> keterangan lama di bawah yang menyebut Assignment sebagai fallback/default Shift.
> Employee Roster sekarang satu-satunya pemilik jadwal Shift aktif; Assignment dan
> Site hanya menjadi konteks operasional; kontrak Shift legacy telah dihapus.

## SHIFT-R1F Update

- [x] Shift dihapus dari form/list Site dan Assignment.
- [x] Route Site tidak lagi menulis `site_shift_availability`.
- [x] Service/route Assignment tidak lagi menerima atau materialize `shift_id`.
- [x] Existing Assignment Shift dipertahankan read-only sebagai migration evidence.
- [x] Pending Assignment tidak lagi menulis atau meneruskan Shift.
- [x] Payload lama diabaikan dengan compatibility warning eksplisit.
- [x] Schema legacy tidak dihapus.
- [x] Gate gabungan: 89 passed, 3 baseline legacy unrelated deselected.
- [x] SHIFT-R1G bulk Employee Shift Management:
  - filter Site/search Employee;
  - canonical `employee_id` selection;
  - persisted preview and dry-run;
  - checksum-protected apply;
  - one roster row per Employee/date;
  - existing roster wins;
  - canonical copy and CSV import;
  - per-row and batch audit;
  - bounded batch up to 100 Employee × 31 dates.
- [x] SHIFT-R1H verified zero-use schema contract cleanup:
  - zero-use gate untuk Assignment, pending Assignment, Employment, dan Site relation;
  - checksum-protected migration rehearsal;
  - physical drop kolom/tabel legacy;
  - migration audit dan rollback;
  - post-bootstrap no-recreation check;
  - foreign-key check tanpa pelanggaran;
  - 108 test gabungan lulus.

Dokumen utama:

```text
docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md
```

## Done This Session

- Membuat roadmap 79 untuk penerapan shift, work mode, attendance, roster, dan payroll.
- Menetapkan prinsip:
  - Shift = waktu kerja.
  - Work mode = aturan lokasi absensi.
  - Roster adalah sumber utama jadwal harian.
  - Assignment adalah fallback/default.
  - Site bukan sumber tunggal shift.
  - Work mode setup operasional hanya Office, Visit, Remote.
- Membuat TODO resume file agar proses bisa dilanjutkan jika koneksi atau listrik terputus.
- Mulai implementasi Phase 0 audit dan Phase 1 schema additive.
- Phase 0 audit selesai:
  - `sites.work_mode`, `sites.shift_mode`, dan `sites.shift_data` masih metadata/template site.
  - `shifts` existing sudah menjadi kandidat master shift.
  - `assignments.shift_id` sudah dipakai beberapa flow attendance/policy/patrol.
  - `attendance_policies.shift_id` sudah mendukung policy per shift.
  - Payroll path `_calculate_attendance_summary_by_cycle` masih menghitung dari assignment/check-in, belum dari roster.
  - `employee_schedules` lebih cocok dipertahankan sebagai calendar schedule, bukan sumber payroll formal.
- Phase 1 schema additive selesai:
  - Memperluas tabel `shifts` dengan kolom tenant/code/minimum work/overnight/off day/update timestamp.
  - Menambah tabel `work_mode_policies`.
  - Menambah tabel `site_shift_availability`.
  - Menambah tabel `employee_rosters`.
  - Menambah fallback work mode di `assignments` dan `pending_employee_assignments`.
  - Menambah kolom ringkasan roster/work mode pada `payroll`.
  - Seed default work mode global tetap backward compatible, tetapi setup operasional hanya expose Office/Visit/Remote.
  - Menambah test schema additive.
- Mulai Phase 2 resolver jadwal harian.
- Phase 2 selesai:
  - Menambah `_resolve_employee_work_plan(employee_user_id, date_key)`.
  - Menambah resolver internal `_resolve_employee_work_plan_with_conn`.
  - Menambah resolver work mode policy dan normalisasi work mode.
  - Resolver membaca `employee_rosters` lebih dulu.
  - Jika roster kosong, resolver fallback ke assignment aktif.
  - Resolver mengembalikan `source`, `ready`, `blockers`, shift snapshot, dan work mode policy snapshot.
  - Resolver mendukung overnight shift dan off day dari master shift.
  - Test coverage ditambah untuk roster override assignment.
- Mulai Phase 3 attendance integration.
- Phase 3A selesai:
  - `attendance_readiness` sekarang memuat `work_plan`.
  - `attendance_readiness.location_validation` sekarang membedakan `site_geofence` vs `mobile_gps`.
  - Check-in dan checkout membaca work mode policy dari work plan.
  - ONSITE tetap strict radius site.
  - MOBILE/CLIENT_VISIT tidak dipaksa masuk radius site, tetapi GPS tetap wajib untuk metode GPS.
  - `_create_attendance_record` menyimpan snapshot work plan.
  - Late dan early checkout memakai shift dari work plan/roster jika tersedia.
  - Attendance schema ditambah kolom snapshot work plan.
  - Test coverage ditambah untuk readiness mobile roster dan snapshot attendance.
- Mulai Phase 3B Employee V2 mobile/client visit context UX.
- Phase 3B selesai:
  - Employee V2 attendance form punya panel Work Mode dinamis.
  - MOBILE menampilkan dan mewajibkan catatan tugas lapangan di UI.
  - CLIENT_VISIT menampilkan dan mewajibkan client/tujuan kunjungan di UI.
  - Form submit mengirim `work_context`, `mobile_task_context`, dan `client_visit_context`.
  - Backend menyimpan context ke attendance snapshot.
  - Cache-buster Employee V2 dinaikkan ke `phase79-work-context-20260702`.
  - Test coverage ditambah untuk marker UI dan context snapshot.
- Mulai Phase 4 payroll integration dry-run.
- Phase 4A payroll integration dry-run selesai:
  - Menambah kalkulator kandidat `_calculate_attendance_summary_by_work_plan_cycle`.
  - Kandidat membaca work plan per tanggal dari roster, lalu fallback assignment.
  - `working_days`, `late_days`, `absent_days`, dan `off_days` dihitung dari jadwal work plan.
  - Hari shift `is_off_day` tidak dihitung working day.
  - Late memakai shift/grace dari roster/work plan per tanggal.
  - Minimum work minutes sekarang dihitung dari check-in pertama dan checkout terakhir per tanggal.
  - Hari dengan durasi kerja kurang dari `shift.minimum_work_minutes` masuk `under_minimum_work_days`.
  - Saat Payroll V2 cutover ON, `under_minimum_work_days` memotong payroll melalui `potongan_under_minimum_work` dan terekam di breakdown payroll.
  - `_calculate_payroll` sekarang membawa `work_plan_dry_run` sebagai pembanding, sementara kalkulasi resmi tetap memakai baseline lama.
  - Draft payroll menyimpan `work_plan_dry_run_json`.
  - Draft payroll juga menyimpan ringkasan `scheduled_work_days`, `roster_source_days`, `assignment_fallback_days`, `off_days`, `mobile_work_days`, `onsite_work_days`, `under_minimum_work_days`, dan `potongan_under_minimum_work`.
  - Test coverage ditambah untuk dry-run payroll roster/off-day dan persistensi draft payroll.
- Phase 4B payroll dry-run review UI selesai:
  - Payload payroll record sekarang parse `work_plan_dry_run_json` menjadi `work_plan_dry_run`.
  - Payload menambah flag `has_work_plan_diff` dan `has_critical_work_plan_diff`.
  - Modal detail admin payroll menampilkan panel Work Plan Dry-Run.
  - Panel admin menampilkan badge `Review Needed` jika diff penting muncul pada `working_days`, `late_days`, `absent_days`, atau `off_days`.
  - Table payroll admin memberi badge `Work Plan Diff` pada slip yang perlu review.
  - Export CSV admin payroll menambah kolom work plan baseline/review.
  - Dashboard client slip detail menampilkan preview Work Plan Dry-Run.
  - Export CSV client payroll menambah kolom work plan baseline/review.
  - Test marker UI Phase 4B ditambah.
- Phase 4C payroll V2 feature flag cutover selesai:
  - Menambah tenant setting additive `enable_shift_workmode_payroll_v2`.
  - Menambah env override `SHIFT_WORKMODE_PAYROLL_V2` untuk cutover/rollback global.
  - Default flag OFF sehingga payroll resmi tetap baseline.
  - Saat flag ON, `_calculate_payroll` memakai `work_plan_summary` sebagai official attendance summary.
  - Dry-run tetap menyimpan baseline vs work_plan diff untuk audit walaupun flag ON.
  - Draft payroll menyimpan `official_calculation_source`.
  - Payload payroll menambah `payroll_v2_cutover_enabled`.
  - Admin settings Operational Readiness punya toggle Payroll V2 Cutover dan rollback OFF.
  - Admin/client payroll detail dan export menampilkan `Official Source`.
  - Test coverage ditambah untuk flag OFF/ON dan persistensi official source.
- Phase 5 Admin UI Master Shift and Work Mode selesai:
  - Menambah tab Settings `Shift & Work Mode`.
  - Menambah UI create/edit Master Jam Kerja tenant.
  - Shift UI mendukung code, start/end, grace, minimum work minutes, off-day, active, dan badge overnight.
  - Shift global tampil sebagai referensi read-only.
  - Menambah UI Work Mode Policy tenant.
  - Work mode setup operasional dibatasi ke Office, Visit, dan Remote.
  - Work mode UI mendukung geofence, GPS mobile/remote, selfie, task context, client context, approval, dan active.
  - Work mode global default tetap ada untuk compatibility, tetapi UI setup baru tidak menampilkan Hybrid/Mobile.
  - Menambah backend helper list/create/update untuk shift dan work mode tenant.
  - Menambah route admin settings untuk create/update shift dan work mode.
  - Test coverage ditambah untuk helper Phase 5 dan marker UI.
- Phase 6 Site Availability and Assignment UI selesai:
  - Site create/edit punya section `Shift Tersedia Site`.
  - Admin bisa memilih beberapa master shift aktif untuk satu site.
  - Admin bisa memilih default shift site di tabel `site_shift_availability`.
  - Assignment create/edit punya default shift dan default work mode.
  - Assignment default work mode dibatasi ke Office, Visit, dan Remote.
  - Pilihan shift assignment difilter dari availability site di UI.
  - Backend memvalidasi shift assignment terhadap availability site.
  - Existing assignment tanpa shift tetap kompatibel dan diberi warning UI.
  - Resolver work plan membaca shift/work mode default dari assignment saat roster harian belum ada.
  - Employee admin profile/readiness menampilkan shift/work mode default hari ini.
  - Tab Settings `Shift & Work Mode` diperbaiki agar tidak kembali ke default tab.
  - Work Mode dan setup shift legacy di Site form admin/client dihapus dari UI.
  - Route save Site tidak lagi membaca/menulis `work_mode`, `shift_mode`, atau `shift_data` dari form.
  - Test coverage ditambah untuk helper Phase 6 dan marker UI.
- Phase 7A Core Roster / Jadwal Shift Harian selesai:
  - Menambah menu admin `Roster`.
  - Menambah halaman roster per periode bulan dengan filter site dan employee.
  - Menambah create/update roster per assignment dan tanggal.
  - Roster bisa override default shift assignment per tanggal.
  - Roster bisa override work mode assignment per tanggal.
  - Work mode roster dibatasi ke Office, Visit, dan Remote.
  - Off day didukung lewat master shift `is_off_day`.
  - Shift roster divalidasi terhadap `site_shift_availability` bila site sudah punya availability.
  - Conflict employee/tanggal ditangani sebagai upsert unik, bukan duplikasi jadwal.
  - Roster locked tidak bisa diubah.
  - Perubahan roster dicatat ke audit log `employee_roster`.
  - Resolver work plan membaca roster sebagai sumber utama dan assignment sebagai fallback.
  - Test coverage ditambah untuk helper roster dan marker UI.
- Phase 7B Bulk Roster Tools selesai:
  - Menambah bulk generate roster untuk banyak assignment dan rentang tanggal.
  - Bulk generate mendukung pattern shift berulang via `shift_pattern_ids`.
  - Menambah copy roster dari rentang sumber ke rentang target.
  - Menambah import CSV roster.
  - Import CSV mendukung kolom `assignment_id`, `roster_date`, `shift_id`, `work_mode_policy_id`, `status`, dan `notes`.
  - Menambah lock roster berdasarkan site/employee/rentang tanggal.
  - Lock roster mengisi `locked_at`, `approved_at`, dan `approved_by_user_id`.
  - Roster locked tetap diblokir oleh `_upsert_employee_roster`.
  - Client admin wajib memilih site saat lock roster.
  - Client admin import CSV dibatasi ke assignment dalam scope site/client.
  - UI roster punya panel Bulk Generate, Copy Roster, Import CSV, dan Lock Roster.
  - Test coverage ditambah untuk helper Phase 7B dan marker UI.
- Phase 8 Employee V2 and Mobile UX selesai:
  - Menambah summary work plan employee untuk shift hari ini, jam, source roster/assignment, work mode, dan status geofence.
  - Attendance readiness API mengirim `work_plan_summary`.
  - Employee V2 Attendance menampilkan kartu `Jadwal Hari Ini`.
  - Employee V2 Attendance menampilkan work mode Office, Visit, atau Remote.
  - Readiness chips menampilkan shift, work mode, site, policy, dan pesan geofence.
  - Off Day dari roster memblokir readiness attendance dengan blocker jelas.
  - Visit dan Remote memakai panel konteks kerja sesuai policy.
  - Office/ONSITE menampilkan geofence site sebagai aturan lokasi.
  - Payroll personal page menampilkan `Work Plan Summary`.
  - `/api/payroll/my` menambah `work_plan_summary` jika slip payroll tersedia.
  - Cache-buster Employee V2 dinaikkan ke `phase80-workplan-payroll-20260703`.
  - Test coverage ditambah untuk payload readiness dan marker UI Phase 8.
- Phase 9 Reports, Audit, and Payroll Review selesai:
  - Payroll payload menambah `work_plan_review` per slip.
  - `work_plan_review` memberi status Ready, Fallback Review, Critical Diff, atau Missing Schedule.
  - Payroll list API meta menambah summary work plan review periode.
  - Payroll list API meta menambah status Payroll V2 cutover dan recent roster audit.
  - Admin payroll menampilkan panel Work Plan Review.
  - Detail slip menampilkan alasan review work plan.
  - Export CSV payroll menambah review status, cutover ready, reasons, scheduled work days, roster source days, assignment fallback days, mobile/onsite days, dan critical diff keys.
  - Test coverage ditambah untuk helper review dan marker UI Phase 9.
- Phase 10 Cutover and Backward Compatibility selesai:
  - Menambah helper `_payroll_v2_cutover_readiness()` untuk pre-cutover checklist per tenant/periode.
  - Readiness mengecek tenant opt-in, assignment fallback, default shift, default work mode, roster completeness, roster lock, dry-run comparison, dan rollback switch.
  - Status Payroll V2 cutover sekarang membawa `readiness`, counts, blockers, warnings, rollback metadata, dan production smoke checklist.
  - Toggle Payroll V2 tenant menolak aktivasi ON jika ada blocker keras, tetapi rollback OFF tetap bisa dilakukan.
  - Audit toggle Payroll V2 menyimpan readiness status/counts/blockers/warnings.
  - Operational Readiness UI menampilkan Pre-Cutover, Assignment Fallback, Roster Completeness, Fallback Days, checklist, warning/blocker, rollback tenant/env, dan Production Smoke.
  - Backward compatibility tetap memakai assignment fallback untuk hari tanpa roster; fallback days dimonitor sebagai warning.
  - Test coverage ditambah untuk helper readiness dan marker UI Phase 10.
- Phase 11 Default Model and Migration Hardening selesai:
  - Payroll schema additive menambah `work_plan_review_approved_by`, `work_plan_review_approved_at`, dan `work_plan_review_note`.
  - Payroll payload dan `work_plan_review` membawa status approval Work Plan Review.
  - `cutover_ready` untuk payroll record sekarang mensyaratkan review approved, tidak hanya diff bersih.
  - Summary payroll review menghitung `approved_records` dan `pending_approval_records`.
  - Cutover readiness memblokir Payroll V2 ON jika payroll record masih pending Work Plan Review approval.
  - Readiness menambah `backfill` priority/actions untuk tenant yang masih berat di assignment fallback.
  - Menambah helper `_payroll_v2_cutover_monitoring()` untuk monitoring lintas tenant: enabled, blocked, fallback days, critical diff, pending approval, rollback events.
  - Menambah endpoint `/api/payroll/<id>/work-plan-review/approve` untuk approval eksplisit sebelum cutover.
  - Admin payroll detail punya tombol `Approve Work Plan Review` dan export CSV membawa approval review.
  - Operational Readiness menampilkan Backfill Plan dan Tenant Cutover Monitor lintas tenant.
  - Test coverage ditambah untuk approval contract, monitoring/backfill contract, dan marker UI/endpoint Phase 11.
- Phase 12 Pilot Rollout and Default Policy selesai:
  - Menambah mode default policy Payroll V2: `opt_in`, `pilot`, `new_tenant_default`, dan `global_default`.
  - Menambah override eksplisit `payroll_v2_cutover_override` agar global default tetap bisa rollback OFF per tenant.
  - `_shift_workmode_payroll_v2_enabled()` sekarang mendukung policy global default tanpa memutus tenant override/env override.
  - Menambah bulk approve Work Plan Review per periode via `/api/payroll/work-plan-review/bulk-approve`.
  - Admin payroll menambah tombol Bulk Approve Work Plan Review dan counter Pending Approval.
  - Menambah pilot runbook audit `PAYROLL_V2_PILOT_RUNBOOK` untuk mencatat smoke attendance-roster-payroll-export-Employee V2-rollback.
  - Operational Readiness menampilkan Default Policy, Pilot Runbook, Sync Employee Schedules, dan alert monitor.
  - Tenant Cutover Monitor menambah alert untuk Payroll V2 ON yang masih punya fallback days, critical diff, atau pending review.
  - Menambah helper `_sync_employee_schedules_to_rosters()` untuk sync opsional calendar schedule ke roster formal.
  - Sync schedule memakai master shift yang cocok dari nama/jam, fallback ke assignment default, dan skip jika shift tidak jelas.
  - Test coverage ditambah untuk default policy/override, runbook monitoring, dan marker UI/endpoint Phase 12.

## Files Changed

```text
docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md
docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md
app.py
templates/dashboard/admin_assignments.html
templates/dashboard/admin_employees.html
templates/dashboard/base.html
templates/dashboard/admin_rosters.html
templates/organization/locations/index.html
templates/dashboard/admin_payroll.html
templates/dashboard/admin_settings.html
templates/dashboard/employee_v2.html
templates/dashboard/employee_v2_attendance_group.html
templates/dashboard/employee_v2_page.html
templates/dashboard/employee_v2_personal_group.html
static/css/employee_v2.attendance.css
static/js/employee_v2_pages.js
tests/test_workforce_saas_phase2_3_baseline.py
```

## Commands Run

```text
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
python3 - <<'PY'
manual _init_db() idempotency smoke for Phase 1 schema
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_payroll_phase1_schema_is_additive -q
python3 - <<'PY'
manual resolver smoke for Phase 2 roster > assignment
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_phase2_resolver_prefers_roster_over_assignment -q
python3 - <<'PY'
manual attendance snapshot smoke for Phase 3
PY
python3 - <<'PY'
manual attendance readiness mobile smoke for Phase 3
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py::test_shift_workmode_phase3_attendance_readiness_and_snapshot_use_work_plan -q
node --check static/js/employee_v2_pages.js
python3 - <<'PY'
manual attendance context smoke for Phase 3B
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "shift_workmode_phase4_payroll_dry_run"
python3 - <<'PY'
manual payroll dry-run smoke for Phase 4A
PY
node --check static/js/client_dashboard.js
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase4b or phase4_payroll_dry_run"
python3 - <<'PY'
manual payroll dry-run review UI smoke for Phase 4B
PY
python3 - <<'PY'
manual payroll V2 cutover smoke for Phase 4C
PY
python3 - <<'PY'
manual Phase 5 master shift/work mode helper smoke
PY
python3 - <<'PY'
route endpoint registration smoke for Phase 5 settings
PY
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase6 or phase5_admin_settings_ui_markers" -q
python3 - <<'PY'
manual Phase 6 site availability + assignment smoke
PY
python3 - <<'PY'
manual Phase 6 admin render smoke
PY
python3 - <<'PY'
manual work mode cleanup render smoke
PY
python3 - <<'PY'
manual operational work mode backend guard smoke
PY
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
python3 - <<'PY'
manual Phase 7 roster helper smoke
PY
python3 - <<'PY'
manual Phase 7 roster render smoke
PY
python3 - <<'PY'
manual Phase 7 legacy default guard smoke
PY
python3 - <<'PY'
manual month bounds compatibility smoke
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase7 or phase6" -q
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
python3 - <<'PY'
manual Phase 7B bulk/copy/import/lock smoke
PY
python3 - <<'PY'
manual Phase 7B roster bulk render smoke
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase7b or phase7" -q
python3 - <<'PY'
route endpoint registration smoke for Phase 7B roster tools
PY
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
node --check static/js/employee_v2_pages.js
python3 - <<'PY'
manual Phase 8 readiness work plan smoke
PY
python3 - <<'PY'
manual Phase 8 UI marker smoke
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase8 or phase7b" -q
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
python3 - <<'PY'
manual Phase 9 payroll review helper smoke
PY
python3 - <<'PY'
manual Phase 9 payroll template marker smoke
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase9 or phase8" -q
python3 - <<'PY'
manual Phase 10 cutover readiness helper smoke
PY
python3 - <<'PY'
manual Phase 10 settings template marker smoke
PY
python3 - <<'PY'
manual Phase 10 settings render smoke
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase10 or phase9_payroll_review_ui_markers"
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
node --check static/js/employee_v2_pages.js && node --check static/js/client_dashboard.js
python3 - <<'PY'
manual Phase 11 fresh DB schema + monitoring smoke
PY
python3 - <<'PY'
manual Phase 11 settings/payroll render smoke
PY
python3 - <<'PY'
manual Phase 11 Work Plan Review approval smoke
PY
python3 - <<'PY'
route endpoint registration smoke for Phase 11 Work Plan Review approval
PY
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase11 or phase10_cutover_ui_markers"
python3 - <<'PY'
manual Phase 12 settings/payroll render smoke
PY
python3 - <<'PY'
manual Phase 12 bulk approve + employee_schedules sync smoke
PY
python3 - <<'PY'
route endpoint registration smoke for Phase 12
PY
python3 -m py_compile app.py tests/test_workforce_saas_phase2_3_baseline.py
python3 -m pytest tests/test_workforce_saas_phase2_3_baseline.py -k "phase12 or phase11_cutover_ui"
```

## Verification Result

```text
py_compile: passed
manual _init_db() idempotency smoke: passed
manual resolver smoke: passed
manual attendance snapshot smoke: passed
manual attendance readiness mobile smoke: passed
manual attendance context smoke: passed
node --check static/js/employee_v2_pages.js: passed
pytest target: not run, environment has no pytest module
manual payroll dry-run smoke: passed
  - baseline 3 hari: working_days=3, absent_days=2
  - work_plan 3 hari: working_days=2, off_days=1, absent_days=1, late_days=1
  - payroll resmi July tetap baseline working_days=31
  - dry-run work_plan July menghasilkan scheduled_work_days=30, off_days=1
  - draft payroll menyimpan work_plan_dry_run_json dan ringkasan roster/work mode
node --check static/js/client_dashboard.js: passed
manual payroll dry-run review UI smoke: passed
  - `_get_payroll_by_id` payload memiliki `work_plan_dry_run`
  - `has_work_plan_diff=True`
  - `has_critical_work_plan_diff=True`
  - diff working_days baseline=31, work_plan=30, delta=-1
  - marker admin/client UI tersedia
manual payroll V2 cutover smoke: passed
  - flag OFF: official source `attendance_summary_by_cycle`, working_days=31, absent_days=30
  - flag ON: official source `work_plan`, working_days=30, absent_days=29
  - draft payroll persisted official source `work_plan`
manual Phase 5 master shift/work mode helper smoke: passed
  - tenant shift `OPS_NIGHT` created with overnight=1
  - tenant off-day shift created with is_off_day=1
  - tenant work mode `FIELD_OPS` created with mobile GPS/task context
route endpoint registration smoke: passed
  - `admin.settings_shift_master_create`
  - `admin.settings_shift_master_update`
  - `admin.settings_work_mode_policy_create`
  - `admin.settings_work_mode_policy_update`
py_compile after Phase 6: passed
pytest Phase 6 target: not run, environment has no pytest module
manual Phase 6 site availability + assignment smoke: passed
  - site availability tersimpan di `site_shift_availability`
  - default shift site tersimpan
  - assignment default `shift_id`, `work_mode_policy_id`, dan `default_work_mode` tersimpan
  - `_resolve_employee_work_plan` membaca assignment default saat roster belum ada
manual Phase 6 admin render smoke: passed
  - `/dashboard/admin/sites` render marker Site Availability
  - `/dashboard/admin/assignments` render marker Assignment Shift/Work Mode
  - `/dashboard/admin/settings?tab=shift_workmode` render marker Phase 5 setelah whitelist tab diperbaiki
manual work mode cleanup render smoke: passed
  - Site admin tidak menampilkan `site-work-mode` atau `shift_mode`
  - Assignment/admin settings tidak menampilkan `HYBRID`
  - Assignment hanya menampilkan Office, Visit, Remote
manual operational work mode backend guard smoke: passed
  - assignment setup menolak legacy `MOBILE`
  - assignment setup menerima `CLIENT_VISIT` sebagai Visit
py_compile after Phase 7A: passed
manual Phase 7 roster helper smoke: passed
  - `_roster_payload_from_form` menerima assignment aktif, shift tersedia, dan work mode Visit
  - `_upsert_employee_roster` membuat roster harian
  - `_list_employee_rosters` membaca roster bulan berjalan
  - `_resolve_employee_work_plan` memakai source `roster`
manual Phase 7 roster render smoke: passed
  - `/dashboard/admin/rosters` render marker Roster
  - form save roster tersedia
manual Phase 7 legacy default guard smoke: passed
  - roster baru dengan default assignment legacy `MOBILE` dinormalisasi ke `ONSITE`
  - setup roster tetap hanya Office, Visit, Remote
manual month bounds compatibility smoke: passed
  - helper `_month_bounds` lama tetap mengembalikan `date`
  - helper roster memakai `_roster_month_bounds`
pytest Phase 7 target: not run, environment has no pytest module
py_compile after Phase 7B: passed
manual Phase 7B bulk/copy/import/lock smoke: passed
  - bulk generate membuat 2 roster dari pattern shift
  - copy roster menyalin 2 roster ke tanggal target
  - import CSV membuat 1 roster
  - lock roster mengunci roster dalam rentang
  - update roster locked ditolak
manual Phase 7B roster bulk render smoke: passed
  - `/dashboard/admin/rosters` render marker bulk generate, copy, import, dan lock
route endpoint registration smoke for Phase 7B roster tools: passed
pytest Phase 7B target: not run, environment has no pytest module
py_compile after Phase 8: passed
node --check static/js/employee_v2_pages.js: passed
manual Phase 8 readiness work plan smoke: passed
  - readiness mengirim `work_plan_summary`
  - roster Remote tampil sebagai source `Roster`
  - location validation memakai `mobile_gps`
  - dashboard attendance membawa work plan source `Roster`
manual Phase 8 UI marker smoke: passed
  - template memiliki kartu jadwal hari ini
  - template memiliki marker payroll work plan summary
  - JS memiliki `renderWorkPlanSummary`
pytest Phase 8 target: not run, environment has no pytest module
py_compile after Phase 9: passed
manual Phase 9 payroll review helper smoke: passed
  - critical diff terdeteksi dari diff `working_days`
  - fallback days masuk review summary
manual Phase 9 payroll template marker smoke: passed
  - admin payroll memiliki panel Work Plan Review
  - detail slip memiliki note review
  - export CSV memiliki critical diff keys
pytest Phase 9 target: not run, environment has no pytest module
py_compile after Phase 10: passed
manual Phase 10 cutover readiness helper smoke: passed
  - status `ready`
  - active assignments=1
  - assignment fallback expected days=30
  - production smoke checklist items=6
manual Phase 10 settings template marker smoke: passed
  - `data-payroll-v2-cutover-readiness` tersedia
  - Pre-Cutover Checklist tersedia
  - Production Smoke tersedia
  - rollback env tersedia
manual Phase 10 settings render smoke: passed
  - Operational Readiness template render dengan cutover readiness
pytest Phase 10 target: not run, environment has no pytest module
py_compile after Phase 11: passed
node --check static/js/employee_v2_pages.js: passed
node --check static/js/client_dashboard.js: passed
manual Phase 11 fresh DB schema + monitoring smoke: passed
  - `_payroll_v2_cutover_monitoring('2026-07')` mengembalikan period dan tenant totals
  - kolom approval Work Plan Review tersedia di payroll
manual Phase 11 settings/payroll render smoke: passed
  - Operational Readiness render dengan Tenant Cutover Monitor
  - Admin Payroll render dengan tombol Approve Work Plan Review
manual Phase 11 Work Plan Review approval smoke: passed
  - sebelum approval `review_approved=False`
  - setelah approval `review_approved=True`
  - approver tersimpan
route endpoint registration smoke for Phase 11: passed
  - `payroll_work_plan_review_approve`
pytest Phase 11 target: not run, environment has no pytest module
manual Phase 12 settings/payroll render smoke: passed
  - Operational Readiness render dengan Default Policy, Pilot Runbook, dan Sync Employee Schedules
  - Admin Payroll render dengan Bulk Approve Work Plan Review
manual Phase 12 bulk approve + employee_schedules sync smoke: passed
  - bulk approve approved=1 total=1
  - sync schedule created_or_updated=1 processed=1 skipped=0
route endpoint registration smoke for Phase 12: passed
  - `payroll_work_plan_review_bulk_approve`
  - `admin.settings_payroll_v2_default_policy`
  - `admin.settings_payroll_v2_pilot_runbook`
  - `admin.settings_payroll_v2_sync_schedules`
py_compile after Phase 12: passed
pytest Phase 12 target: not run, environment has no pytest module
```

## Go Live State

Phase 1-3A aman untuk deploy sebagai foundation:

- Schema additive dan idempotent.
- Default work mode seeded.
- Resolver internal tersedia dan sudah dipakai oleh attendance readiness/check-in/check-out.
- Existing ONSITE behavior tetap strict geofence.
- MOBILE/CLIENT_VISIT dapat absen di luar radius site jika roster/work mode policy mengatur non-geofence.
- Attendance record menyimpan snapshot shift/work mode untuk audit/payroll future.
- Employee V2 sekarang meminta konteks untuk MOBILE/CLIENT_VISIT dan backend menyimpannya.
- Payroll production formula default belum berubah; tenant bisa opt-in Payroll V2 untuk menjadikan Work Plan/Roster sebagai official source.
- Draft payroll sekarang menyimpan snapshot dry-run untuk audit/review sebelum cutover.
- Admin/client payroll detail sekarang bisa mereview diff baseline vs work_plan.
- Export CSV payroll membawa kolom dry-run agar validasi bisa dilakukan di luar aplikasi.
- Payroll V2 cutover default OFF dan bisa diaktifkan per tenant dari Operational Readiness.
- Aktivasi Payroll V2 sekarang dijaga pre-cutover blocker untuk assignment default, critical diff, dan pending Work Plan Review approval.
- Work Plan Review punya approval eksplisit per payroll record sebelum cutover.
- Tenant Cutover Monitor tersedia untuk melihat fallback days, critical diff, pending approval, dan rollback events lintas tenant.
- Pilot rollout bisa dicatat sebagai runbook audit dari Operational Readiness.
- Default policy Payroll V2 bisa dipersiapkan bertahap dan global default tetap punya tenant rollback override.
- Rollback tenant: matikan toggle `enable_shift_workmode_payroll_v2`.
- Rollback global/env: unset atau set `SHIFT_WORKMODE_PAYROLL_V2=0`.
- Backend belum memaksa context untuk non-Employee V2/API lama agar go-live tidak memblokir integrasi existing.
- REMOTE belum punya UX/policy khusus selain jalur mobile GPS umum.
- Work mode setup baru hanya Office, Visit, Remote; legacy `MOBILE`/`HYBRID` tetap ada untuk data lama.
- Risiko go-live utama hanya migration SQLite `_init_db()` menambah tabel/kolom baru; smoke manual sudah passed.

## Open Risks

- Payroll V2 belum dijadikan default global; tenant masih perlu opt-in atau env override.
- Backend context enforcement global belum aktif untuk API non-Employee V2.
- Sync `employee_schedules` ke `employee_rosters` tersedia opsional, tetapi masih perlu operator memilih periode dan memastikan master shift cocok.
- Bulk approve Work Plan Review tersedia per periode, tetapi belum punya preview modal daftar slip yang akan di-skip.
- Payroll V2 ON sangat bergantung pada kelengkapan roster; assignment fallback tetap ada tetapi perlu dimonitor via `assignment_fallback_days`.
- Approval roster formal belum dipisah dari lock; saat ini lock dianggap final approval sederhana.
- Client dashboard employee-create masih memakai fallback lama untuk shift/work mode; fokus Phase 6 adalah admin flow.
- Legacy key `MOBILE`/`HYBRID` masih dipertahankan untuk data lama, tetapi tidak ditampilkan sebagai pilihan setup baru.

## Next Step

Rekomendasi lanjut Phase 13 - Production Rollout Automation:

- Tambah preview modal bulk approve dan sync schedule sebelum eksekusi final.
- Tambah background/job queue untuk sync roster dan payroll review pada tenant besar.
- Tambah alert delivery, misalnya email/in-app notification, ketika tenant V2 ON kembali punya fallback/critical diff.
- Tambah audit export untuk runbook pilot dan bukti production cutover.
- Tambah policy untuk tenant baru agar `new_tenant_default` benar-benar diterapkan saat tenant dibuat.

## Resume Prompt

Lanjutkan roadmap setelah Phase 12. Baca `docs/90-ARCHIVE/completed-roadmaps/shift/TODO-shift-workmode-payroll.md` dan `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/79-shift-workmode-payroll-roadmap.md` dulu, lalu buat Phase 13 untuk production rollout automation: preview bulk actions, job queue tenant besar, alert delivery, runbook export, dan penerapan default untuk tenant baru.
