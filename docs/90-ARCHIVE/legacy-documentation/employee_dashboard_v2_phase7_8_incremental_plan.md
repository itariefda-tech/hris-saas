---
title: "Employee Dashboard V2 Phase 7-8 Incremental Implementation"
document_type: archive
status: ARCHIVED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Dashboard V2 Phase 7-8 Incremental Implementation

Tanggal: 2026-05-21
Status: Employee V2 AI Analysis pages parked; HRD Archive & System Center implemented as 5-page group.

## Prinsip

Melanjutkan pola Phase 3-6:

- V2 tetap presentation layer.
- Core action tetap memakai endpoint shared existing.
- AI employee V2 tidak ditampilkan dulu karena prioritas saat ini adalah arsip, HRD, payroll/employment, dan pengaturan sistem.
- HRD Archive & System Center hanya menampilkan dan mengubah data pegawai sendiri.
- Capability tetap menjadi gate untuk experience dan modul premium lain.

## Phase 7 - AI Smart Analysis

Status Employee V2:

- Route lama `/dashboard/pegawai-enterprise/ai` tetap ada sebagai redirect kompatibilitas ke `/dashboard/pegawai-enterprise/personal`.
- Route lama `/dashboard/pegawai-enterprise/ai/investigation` tetap ada sebagai redirect kompatibilitas ke `/dashboard/pegawai-enterprise/personal`.
- Tidak ada facility tile, child menu, atau page Jinja AI Analysis pada Employee V2.

Catatan:

- Konsep AI Smart Analysis tetap dapat dipakai untuk backlog analytics/admin enterprise.
- Tidak memakai endpoint admin AI yang role-nya admin-only.
- Tidak membuat model AI baru.

## Phase 8 - HRD Archive & System Center

Route:

```text
/dashboard/pegawai-enterprise/personal
/dashboard/pegawai-enterprise/personal/documents
/dashboard/pegawai-enterprise/personal/hr
/dashboard/pegawai-enterprise/personal/payroll
/dashboard/pegawai-enterprise/personal/settings
```

Endpoint aggregator:

```text
GET /api/employee/dashboard-v2/personal
```

Shared endpoints yang dipakai action:

```text
POST /api/leave/request
GET  /api/leave/my
POST /api/user/profile_photo
GET  /api/payroll/my
GET  /api/chat/list
```

Scope halaman:

- Profile Archive: identity, profile photo upload, employee snapshot, dan archive readiness.
- Document Vault: document status, validation KPI, archive queue, dan storage usage.
- HR Service: administrative request, permission history, dan communication center.
- Payroll & Employment: attendance report, payroll summary, schedule, asset logistic, BPJS, dan pajak.
- System Settings: account security, display, notification, device health, language, dan support.

## Risk Control

1. AI route lama redirect ke Profile Archive agar link lama tidak pecah.
2. HRD Archive & System Center tidak membuka report massal.
3. Leave action tetap memakai validation backend existing.
4. Profile photo upload tetap memakai endpoint user existing.
5. Payroll dan communication hanya tampil sebagai summary jika capability aktif.
6. Test memastikan route AI lama redirect dan Personal payload milik employee sendiri.
7. Test memastikan seluruh halaman HRD Archive & System Center memakai parent bottom nav `HRD` / key `report`.

## Next Stabilization

Urutan aman berikutnya:

1. Tambah archive document upload table khusus, bukan menumpang profile photo.
2. Tambah payroll slip detail view pribadi.
3. Tambah communication room detail yang tetap memakai `/api/chat/*`.
4. Pendekkan label bertahap agar semua KPI tetap nyaman satu row.
5. Tambah visual regression untuk HRD Archive & System Center mobile.
