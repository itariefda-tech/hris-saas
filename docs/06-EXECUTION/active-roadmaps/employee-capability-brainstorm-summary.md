---
title: Employee Capability brainstorming summary
document_type: execution
status: ACCEPTED-DESIGN-DIRECTION
module: employee/work-rules
last_verified: 2026-09-24
verified_against_commit: fc4e539
supersedes: []
code_references:
  - app.py
  - services/mobile_employee.py
  - templates/dashboard/admin_policies.html
  - docs/06-EXECUTION/active-roadmaps/employee-capability-architecture.md
---

# Employee Capability — ringkasan brainstorming

## Status

Dokumen ini mencatat arah desain yang disetujui sebelum implementation backend.
Belum ada runtime, schema, migration, endpoint, atau UI yang diubah oleh keputusan
ini. Rancangan detail berada di
[employee-capability-architecture.md](employee-capability-architecture.md).

## Keputusan utama

`Attendance Policy` dan `Leave Policy` tidak dilebur menjadi satu domain lama.
Sistem akan membangun lapisan baru bernama **Employee Capability** yang menjadi
owner keputusan fasilitas tersedia atau tidak bagi Employee pada scope dan tanggal
tertentu.

Tabel, route, resolver, dan consumer lama tetap dipertahankan selama masih dipakai.
Migration dilakukan dengan resolver baru dan compatibility adapter, bukan dengan
penghapusan langsung.

## Model authority yang disepakati

```text
SaaS / Tier Entitlement
        ↓ batas maksimum
Employee Capability Setting
        ↓ pilihan tenant pada scope tertentu
Domain Regulation
        ↓ aturan pelaksanaan
Permission + Assignment + Runtime validation
```

- **SaaS/Tier Entitlement** dimiliki Platform/SaaS. Tenant tidak dapat mengaktifkan
  capability yang tidak tersedia di tier atau add-on.
- **Employee Capability Setting** dimiliki tenant/operator berpermission. Tenant dapat
  mematikan capability yang tersedia di tier dan dapat memberi scope Tenant, Client,
  Site, atau Employee sesuai kontrak.
- **Regulation** dimiliki domain asal. Attendance tetap memiliki aturan teknis
  Attendance; Leave tetap memiliki lifecycle, approval, dan efek Leave; Break Time
  tetap memiliki aturan jadwal/transisinya.
- **Permission, Assignment, dan scope** tetap menjadi gate runtime. Capability ON
  tidak otomatis memberi akses kepada actor tanpa permission atau Assignment yang valid.

Tidak ada satu domain lama yang menjadi leader semua keputusan. Employee Capability
menjadi leader untuk availability tenant; Attendance, Leave, dan Break tetap menjadi
owner perilaku dan fakta domainnya.

## Vocabulary baru

Bahasa produk baru tidak menggunakan `Policy` sebagai istilah utama:

- **Paket & Add-on** — commercial SaaS entitlement;
- **Fasilitas Employee** — fasilitas yang dapat tersedia bagi Employee;
- **Capability/Kapabilitas** — key teknis terdaftar, misalnya `attendance.gps`;
- **Regulasi Attendance** — aturan pelaksanaan Attendance;
- **Regulasi Leave** — aturan pelaksanaan Leave;
- **Regulasi Break Time** — aturan jadwal dan transisi break;
- **Pengaturan/Setting** — konfigurasi teknis atau pilihan tenant;
- **Hak Akses** — role, permission, dan scope.

Istilah `policy` lama tetap menjadi compatibility vocabulary sampai seluruh consumer
dan dokumentasi aktif dapat dipindahkan dengan bukti zero-use.

## Capability tambahan yang disepakati

`Break Time` harus menjadi capability eksplisit karena sebagian perusahaan tidak
menggunakan atau tidak membahas break sebagai fasilitas operasional.

Capability awal yang direncanakan:

```text
attendance
attendance.gps
attendance.qr
attendance.selfie
attendance.auto_checkout
attendance.break_time
patrol.guard_tour
patrol.ops
leave.request
leave.annual
leave.sick
leave.permission
leave.special
leave.unpaid
```

`attendance.break_time` mengontrol availability Break In/Out dan flow baru. Data
break lama tidak dihapus. Jika capability dimatikan ketika Employee sedang berada
dalam break aktif, sistem harus menyediakan jalur close/recovery agar tidak
menciptakan state break menggantung.

## Prinsip compatibility

- Endpoint admin lama tetap tersedia dan pada masa transisi mendelegasikan toggle ke
  Employee Capability.
- Endpoint Employee web dan mobile tetap menggunakan path dan response lama.
- Response baru boleh menambahkan `capabilities`, `capability_revision`, dan alasan
  keputusan tanpa menghapus field lama seperti `allow_gps`, `allow_qr`, atau
  `require_selfie`.
- Capability resolver baru menjadi satu sumber keputusan untuk Dashboard, readiness,
  check-in/out, Leave request, mobile, dan Break transition.
- Tidak ada penghapusan `attendance_policies`, `leave_policies`, `break_schedules`,
  atau route aktif sebelum audit consumer dan rollback membuktikan aman.

## Hal yang belum dilakukan

- Belum ada tabel baru atau migration.
- Belum ada endpoint baru.
- Belum ada perubahan pada tier, permission, Attendance, Leave, atau Break runtime.
- Belum ada production log/access-log verification.
- Belum ada implementation approval untuk migration atau cutover.

## Gate sebelum implementation

1. Capability catalog dan vocabulary disetujui.
2. Scope precedence dan default compatibility disetujui.
3. Audit consumer repository dan access-log eksternal selesai.
4. Shadow resolver menghasilkan keputusan yang sama dengan resolver lama pada fixture
   representative.
5. Compatibility endpoint dan rollback plan tersedia.
