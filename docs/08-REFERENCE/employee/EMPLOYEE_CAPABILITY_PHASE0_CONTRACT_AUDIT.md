---
title: Employee Capability Phase 0 contract and consumer audit
document_type: evidence
status: COMPLETE-LOCAL-EXTERNAL-EVIDENCE-PENDING
module: employee/work-rules
last_verified: 2026-09-24
verified_against_commit: fc4e539
supersedes: []
code_references:
  - app.py
  - services/mobile_employee.py
  - templates/dashboard/admin_policies.html
  - tests/test_leave_policy_toggle.py
  - tests/test_employee_dashboard_v2.py
  - D:/Github/hris-android/app/src/main/java/id/my/feira/app/hris/mobile/auth/MobileApiClient.kt
---

# Employee Capability — Phase 0 contract and consumer audit

## 1. Status dan batas audit

Phase 0 untuk source lokal **selesai**. Phase 1 additive read-model dan shadow
resolver telah tersedia, lalu Phase 2 read projection tahap awal telah dipasang secara
additive pada Dashboard V2, Mobile Attendance Today, legacy-state, dan Attendance
readiness/proof serta default-OFF check-in/out enforcement. Audit ini memetakan kontrak, resolver,
route, penyimpanan, UI, Android, dan automated test yang harus dipertahankan ketika
Employee Capability mulai dibangun.

Phase 0 tidak membuat schema, migration, resolver, endpoint, UI, ataupun perubahan
runtime; perubahan Phase 1/2 dicatat terpisah di bagian akhir. Access log production,
API gateway telemetry, dan consumer eksternal di luar
repository belum diperiksa karena tidak termasuk otorisasi perubahan lokal saat ini.
Kekurangan bukti eksternal tersebut tidak menghalangi Phase 1 yang additive dan
shadow-only, tetapi tetap memblokir deprecation atau penghapusan endpoint lama.

## 2. Keputusan kontrak Phase 0

Keputusan berikut menjadi input wajib untuk Phase 1:

- `attendance.break_time` adalah `CORE + CONFIGURABLE` dan default compatibility-nya
  mengikuti perilaku Break yang berlaku sebelum setting baru ada.
- Availability capability dapat diatur pada scope `TENANT`, `CLIENT`, `SITE`, dan
  `EMPLOYEE`, dengan precedence `EMPLOYEE > SITE > CLIENT > TENANT > compatibility
  default`.
- `SITE` memakai identity canonical `sites.id`; label UI dapat memakai **Project**.
  `CLIENT` dipertahankan sebagai scope backend/compatibility dan bukan identity
  lokasi operasional kedua.
- Capability setting tidak memiliki `shift_id`. Shift tetap menjadi input regulasi
  Attendance/Break setelah capability dinyatakan tersedia.
- Capability method Attendance boleh Employee-scoped. Permission, Assignment,
  resource scope, dan regulasi domain tetap dapat menolak transaksi walaupun
  capability ON.
- `patrol.guard_tour` dan `patrol.ops` memakai hasil add-on/flag lama sebagai fallback
  selama backfill. Tenant tidak dapat mengaktifkannya jika entitlement Platform OFF.
- Ketika belum ada setting baru, resolver memakai compatibility projection dari
  perilaku lama. Tidak ada perubahan diam-diam menjadi fail-closed selama migration.
- Endpoint dan response lama tidak dihapus atau diubah secara breaking. Capability
  hanya ditambahkan secara additive sampai consumer pindah dan zero-use terbukti.

## 3. Authority dan ownership

Employee Capability menjadi owner tunggal untuk keputusan **fasilitas tersedia atau
tidak**. Ia bukan owner regulasi atau fakta transaksi.

```text
Platform entitlement
  -> batas komersial maksimum
Employee Capability
  -> availability tenant pada scope dan tanggal efektif
Permission + Assignment
  -> hak actor dan konteks Employee/Site
Domain regulation
  -> cara Attendance, Leave, atau Break dijalankan
Domain writer
  -> event/request/history canonical
```

Attendance tetap memiliki proof, readiness, check-in/out, break event, dan
calculation. Leave tetap memiliki request, validation, approval, dan status. Break
schedule tetap memiliki waktu serta transisi Break. Attendance-to-Payroll tidak
dipindahkan ke Employee Capability.

## 4. Inventaris source of truth lama

Resolver dan gate utama yang ditemukan di `app.py`:

- `_resolve_attendance_policy` dan `_resolve_attendance_policy_with_conn` dipakai oleh
  readiness, proof/check-in/out, work-plan/today context, payroll-related resolution,
  mobile Attendance, dan admin preview.
- `_resolve_leave_policy_for_context` dan `_resolve_leave_policy_for_user` dipakai oleh
  legacy dashboard, Dashboard V2, Leave request enforcement, dan admin preview.
- `_leave_policy_type_enabled` menentukan visibility serta enforcement jenis Leave.
- `_employee_v2_vertical_access` menentukan Guard Tour dan Patroli Ops pada Dashboard
  V2 serta route guard terkait.
- `_resolve_break_schedule_with_conn` menyediakan regulasi Break untuk work-plan dan
  readiness; `shift_id` berada di jalur regulasi ini, bukan di capability setting.

Penyimpanan lama yang masih aktif:

- `attendance_policies` — regulasi Attendance sekaligus flag availability lama;
- `leave_policies` — regulasi dan toggle jenis Leave lama;
- `break_schedules` — regulasi Break berdasarkan scope/effective date/shift;
- subscription, package, dan add-on — entitlement komersial Platform;
- `attendance_events` dan `leave_requests` — fakta domain yang tidak dipindahkan.

Direct SQL terhadap tabel lama masih terdapat di `app.py`,
`scripts/production_rehearsal.py`, dan test terkait. Karena itu tabel serta kolom lama
belum memenuhi syarat zero-use.

## 5. Inventaris endpoint dan consumer

### Admin dan compatibility writer

- `GET /dashboard/admin/policies` merender Work Rules/preview lama.
- `POST /dashboard/admin/policies/create`
- `POST /dashboard/admin/policies/<id>/update`
- `POST /dashboard/admin/policies/<id>/end`
- `POST /dashboard/admin/policies/<id>/delete`
- `POST /dashboard/admin/policies/leave-policy/save`
- legacy Client writer `/client/policies/create`, `/<id>/update`, dan `/<id>/end`.
- Break regulation CRUD: `GET/POST /api/break-schedules`,
  `GET/PUT/PATCH /api/break-schedules/<id>`, dan
  `POST/DELETE /api/break-schedules/<id>/archive`.

Replacement contract: endpoint lama tetap menerima request yang sama. Pada Phase 3,
bagian availability didelegasikan ke canonical capability writer, sedangkan field
regulasi tetap diteruskan ke owner domain lama. Setiap dual-write harus transactional,
auditable, idempotent, dan memiliki rollback/reconciliation path.

### Employee web dan transaksi domain

- Dashboard: `/api/employee/dashboard-v2*` dan `/api/employee/legacy-state`.
- Attendance: `/api/attendance/readiness`, `/proof`, `/checkin`, `/checkout`, dan
  `/today`.
- Break: `/api/attendance/break-start` dan `/break-end`.
- Leave: `/api/leave/request`, `/my`, request submit/cancel, pending,
  approve, dan reject.

Replacement contract: route tidak berubah. Resolver capability dipasang di belakang
route secara bertahap dan server tetap melakukan permission, Assignment, regulation,
serta lifecycle validation. Field lama seperti `allow_gps`, `allow_qr`,
`require_selfie`, dan Leave type tetap tersedia selama masa compatibility.

### Mobile dan Android

- Backend mobile tetap melayani `/api/v1/mobile/attendance/today`, `/checkin`,
  `/checkout`, serta `/api/v1/mobile/leave/requests` GET/POST.
- Android saat ini memanggil path relatif `/attendance/today`, `/attendance/checkin`,
  `/attendance/checkout`, `/leave/requests`, dan `/dashboard-v2/personal`.
- Android tidak ditemukan memanggil endpoint admin policy secara langsung.

Replacement contract: response mobile hanya boleh ditambah secara additive dengan
`capabilities`, `capability_revision`, dan reason yang stabil. Android tidak wajib
berubah pada awal migration karena contract lama tetap diproyeksikan.

### Template, JavaScript, dan test

`templates/dashboard/admin_policies.html` masih merender daftar dan form policy lama.
UI ini bukan bukti bahwa availability telah berpindah; sampai Phase 3, writer lama
tetap canonical untuk perilaku runtime lama.

Regression surface minimum mencakup:

- `test_admin_employee_v2_connectivity.py`;
- `test_attendance_auto_checkout.py`;
- `test_attendance_calculation_stage5.py`;
- `test_attendance_payroll_integration.py`;
- `test_break_management_crud.py`;
- `test_employee_dashboard_v2.py`;
- `test_employee_legacy_navigation.py`;
- `test_leave_policy_toggle.py`;
- `test_operational_workflow_continuity.py`;
- `test_shift_policy_resolution_shift3.py`;
- `test_workforce_saas_phase2_3_baseline.py`.

Test baru tidak boleh menggantikan assertion lama dengan assertion yang lebih lemah.
Keduanya harus membuktikan projection lama dan keputusan capability baru konsisten.

## 6. Contract pengganti per jalur

Pemetaan migrasi yang harus diikuti:

1. Dashboard dan navigation membaca effective capabilities dari resolver baru, lalu
   membentuk payload lama dari hasil yang sama.
2. Attendance readiness/proof/check-in/out mengecek parent `attendance` dan method
   terkait sebelum menjalankan validation domain yang sudah ada.
3. Leave request mengecek `leave.request` dan capability jenis Leave sebelum
   menjalankan eligibility, approval, dan persistence Leave.
4. Break start mengecek `attendance.break_time`; Break end tetap menyediakan
   close/recovery ketika break aktif sudah terlanjur ada.
5. Guard Tour dan Patroli Ops membaca key capability baru dengan entitlement/add-on
   sebagai ceiling dan fallback lama selama setting belum dibuat.
6. Admin preview memperlihatkan effective result serta source/reason, bukan hanya row
   policy yang kebetulan terpilih.
7. Endpoint lama menggunakan adapter dan projection; endpoint baru tidak boleh
   menciptakan writer paralel yang berbeda hasil.

## 7. Compatibility defaults dan failure behavior

- Tidak ada setting baru: hasil identik dengan resolver/flag lama untuk tanggal dan
  scope yang sama.
- Entitlement Platform OFF: hasil capability OFF walaupun setting tenant ON.
- Tenant setting OFF: hasil OFF walaupun compatibility default ON.
- Parent capability OFF: child capability efektif OFF.
- Regulation tidak ditemukan: capability dapat ON, tetapi transaksi tetap ditolak
  oleh domain dengan reason regulasi/readiness yang sudah berlaku.
- Resolver capability gagal: endpoint transaksi harus fail closed dan mencatat error;
  rollout shadow tidak boleh mengubah response lama.
- Break Time berubah OFF saat break aktif: start baru ditolak, end/recovery diizinkan,
  history dipertahankan.

## 8. Gate Phase 0 dan izin Phase berikutnya

Gate lokal berikut terpenuhi:

- vocabulary dan capability catalog awal telah dibakukan;
- ownership, scope, precedence, dan compatibility default telah diputuskan;
- resolver, route, storage, UI, mobile, raw SQL, serta regression surface telah
  diinventaris;
- replacement contract untuk seluruh kelompok consumer telah disiapkan;
- tidak ada runtime atau data yang diubah pada Phase 0.

Yang belum terpenuhi:

- belum ada bukti access log/API gateway untuk consumer eksternal;
- fixture shadow comparison tersedia; rollback rehearsal operasional belum dilakukan;
- belum ada production telemetry untuk menyatakan endpoint atau flag lama zero-use.

Keputusan gate: **Phase 1 foundation tersedia sebagai schema/read-model additive dan
shadow resolver tanpa perubahan writer aktif.** Runtime read adoption additive dan
default-OFF diperbolehkan setelah test lokal; deprecation, penghapusan, production
migration, dan broad cutover tetap dilarang sampai evidence eksternal dan gate fase
terkait terpenuhi.

Verifikasi Phase 1 lokal:

- `python -m py_compile app.py` — lulus;
- `C:\Users\Administrator\.venv-presensi\Scripts\python.exe -m pytest -q tests/test_employee_capability_phase1.py` — **4 passed** setelah test enforcement ditambahkan;
- `_init_db()` dan `employee-capability-shadow-report` pada SQLite disposable —
  catalog 14, settings 0, values 0, mismatch 0.

Verifikasi Phase 2 tahap awal:

- `tests/test_employee_capability_phase1.py` — **4 passed**;
- `tests/test_employee_dashboard_v2.py` — **8 passed**;
- legacy navigation/read-state dan readiness/proof regression tetap lulus pada run
  terarah;
- check-in/out capability enforcement tersedia di balik default-OFF rollout switch;
  check-out tetap menjadi recovery path ketika capability berubah OFF;
- Leave request web/mobile dan submit-draft memakai capability gate bersama; cancel
  tetap tersedia dan mobile idempotent replay mempertahankan `CAPABILITY_DISABLED`;
- focused Leave/mobile verification — **7 passed, 2 deselected**;
- Mobile Attendance check-in/out dan Break start/end telah diadopsi; checkout dan
  Break end tetap menjadi recovery path setelah capability OFF;
- focused Break recovery verification — **1 passed, 47 deselected**;
- response lama tetap dipertahankan; field capability baru hanya additive.
