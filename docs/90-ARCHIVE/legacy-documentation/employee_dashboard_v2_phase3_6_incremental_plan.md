---
title: "Employee Dashboard V2 Phase 3-6 Incremental Implementation"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Dashboard V2 Phase 3-6 Incremental Implementation

Tanggal: 2026-05-13
Status: production-safe shell implemented; Attendance Action stabilization complete.

## Prinsip Implementasi

Phase 3-6 dikerjakan sebagai thin presentation layer:

- UI V2 boleh baru.
- Action tetap memakai endpoint shared existing.
- Endpoint baru hanya aggregator/presentation.
- Setiap halaman fokus satu workflow.
- Capability tetap menjadi gerbang route production.
- Jika fitur premium belum aktif, halaman tetap tidak menyalin logic backend.

## Phase 3 - Panic Button Main Flow

Route:

```text
/dashboard/pegawai-enterprise/emergency
```

Shared endpoint:

```text
POST /api/patrol_ops/create
```

Behavior:

- SOS visible di home, bottom nav, dan Emergency Command Center.
- Confirm bottom sheet tetap 2-step.
- GPS dicoba otomatis.
- Jika GPS gagal, payload memakai `gps_unavailable_reason`.
- Emergency disimpan sebagai Patrol Ops incident `critical`.

## Phase 4 - Attendance Dedicated Page

Route:

```text
/dashboard/pegawai-enterprise/attendance
```

Shared endpoints:

```text
GET  /api/attendance/proof
POST /api/attendance/checkin
POST /api/attendance/checkout
GET  /api/attendance/today
```

Scope awal:

- Employee card.
- Duty status.
- Readiness GPS, internet, time, battery.
- Attendance In dan Attendance Out.
- Method GPS, GPS + Selfie, QR.
- Anti-fraud proof tetap dari backend shared.

Update stabilisasi 2026-05-13:

- `/dashboard/pegawai-enterprise/attendance` sekarang langsung menjadi layar MASUK/PULANG.
- `/dashboard/pegawai-enterprise/attendance/check` tetap aktif sebagai alias kompatibilitas.
- Method attendance ditentukan server melalui `method_config` dari policy site/client/shift atau owner override `attendance_method_policy`.
- Dropdown metode pegawai dan upload file selfie langsung di form Attendance dihapus.
- Jika metode efektif `gps_selfie`, user diarahkan ke Selfie Validation saat live selfie belum tersedia.
- Jika metode efektif `qr`, UI menampilkan scanner kamera dan tombol MASUK/PULANG terkunci sampai payload QR terbaca.
- Duty indicator `ON Duty` / `OFF Duty` tampil di hero dan ikut berubah setelah submit sukses.

## Phase 5 - Selfie Validation Page

Route:

```text
/dashboard/pegawai-enterprise/selfie
```

Scope awal:

- Camera preview full page.
- Face frame.
- Device readiness.
- Capture preview.
- Switch camera.

Catatan:

- Page ini sekarang menjadi bagian dari flow Attendance GPS+Selfie.
- Live selfie disimpan sementara di browser dan dipakai otomatis saat submit Attendance.
- Submit attendance tetap dari Attendance Page supaya validasi proof, GPS, QR, dan status duty berada di satu alur yang terkendali.

## Phase 6 - Patrol Operational & Guard Tour Pages

Route:

```text
/dashboard/pegawai-enterprise/patrol
```

Shared endpoints:

```text
GET  /api/patrol/status
POST /api/patrol/start
POST /api/patrol/scan
POST /api/patrol_ops/create
GET  /api/patrol_ops/timeline
```

Scope awal:

- Mission Control.
- Start Patrol.
- Checkpoint scanner form.
- GPS capture.
- Duty report: notes, gate log, incident, handover.
- Evidence photo upload.
- Tactical route snapshot from checkpoint payload.
- Investigative timeline from checkpoint status.

## Risk Control

Untuk menghindari bug karena terburu-buru:

1. V1 tetap untouched sebagai fallback.
2. V2 production route gated by `employee_dashboard_enterprise`.
3. UI Phase 3-6 hanya memanggil endpoint existing.
4. Tidak ada duplikasi attendance/patrol/patrol ops engine.
5. Test memastikan route gated, page render, dan SOS reuse Patrol Ops emergency.
6. Kamera/selfie dibuat validasi halaman dulu; submit attendance tetap flow khusus lewat Attendance Action.
7. Patrol map masih snapshot dari data checkpoint, belum real-time map kompleks.
8. Regression coverage menutup Attendance Action baru, owner method override, dan integrasi attendance-payroll.

## Next Stabilization

Urutan aman setelah shell ini:

1. Audit mobile viewport untuk empat halaman.
2. Tambah Playwright smoke test untuk no-overlap dan panic sheet.
3. Tambah progressive enhancement QR scanner di Patrol page.
4. Tambah direct handover/gate log specialized form validation.
5. Baru pecah Evidence Gallery, Live Patrol Map, dan Investigative Timeline menjadi halaman mandiri.
