---
title: "Platform Tenant Request Core Update"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Platform Tenant Request Core Update

Status: Post Phase 16.2 core implementation update.

Tanggal: 2026-05-31

## Scope

Update ini menjahit public tenant request ke flow Platform Owner dan tenant login awal.

Perubahan bersifat core karena mengubah lifecycle operasional dari:

```text
manual onboarding only
```

menjadi:

```text
public tenant request -> Platform Owner approve+converted -> 30 day trial -> tenant PIC login -> payment -> API key
```

## Tenant Request Flow

Public login page sekarang memiliki form inline `Daftar Tenant` agar transisi dari login/register/reset password tetap satu pengalaman UI.

Request tenant masuk ke `tenant_registration_requests` dengan status awal `pending_review`.

Platform Owner mengelola request melalui:

- `/platform/tenant-requests`
- `/platform/tenant-requests/<request_id>`

## Approve+Converted Decision

Untuk menghemat logic dan menghindari status antara yang membingungkan, action approve dan convert digabung.

Status UI:

- `pending_review`
- `rejected`
- `approved+converted`

Status database untuk hasil final tetap memakai `converted` agar kompatibel dengan foundation sebelumnya. UI menerjemahkannya menjadi `approved+converted`.

## Trial Decision

Saat Platform Owner approve request:

- tenant dibuat dalam status tenant `active`;
- subscription dibuat sebagai `trial`;
- trial default adalah 30 hari;
- `trial_status` dimulai sebagai `active`;
- `warning` muncul saat H-3 menjelang expired;
- setelah expired, module/subscription guard membatasi akses premium.

## Initial Tenant Login

Push email belum dibuat. Untuk sementara provisioning membuat user login awal manual:

- username: email PIC/request;
- password: `trial1234`;
- single branch: role `admin_asistent`;
- multi branch dan outsourcing/workforce: role `hr_superadmin`.

Repair logic memastikan request lama yang sudah `converted` tetapi belum memiliki user PIC akan dibuatkan akun saat app start atau saat request approve ditekan ulang.

## API Key Decision

Starter API key tidak diberikan saat trial.

API key diberikan setelah pembayaran berhasil melalui payment webhook/subscription activation. Payload payment dapat memicu auto-generate API key selama akses API diaktifkan.

## Platform Tenant List

`/platform/tenants` sekarang menampilkan kolom `Email PIC/Request` dari `tenant_registration_requests.contact_email` berdasarkan `converted_tenant_id`.

Tenant yang tidak berasal dari request menampilkan `-`.

## Legacy Manual Attendance Cleanup

Menu lama `Manual Attendance Request` di sidebar admin dihapus karena flow manual attendance sudah digabung ke group Attendance.

GET ke endpoint lama `/dashboard/manual_attendance` diarahkan ke:

```text
/dashboard/admin/attendance#manual-attendance-requests
```

POST lama tetap ada sementara untuk kompatibilitas form/cache lama.

## Deployment Secret Alignment

Deployment script memastikan `.env` tersedia dan `FLASK_SECRET` dibuat bila belum ada. Container dijalankan dengan `--env-file` agar Flask secret tidak hilang saat deploy.

## Verification

- `python -m py_compile app.py`
- `node --check static/js/app.js`
- Smoke login PIC/request dengan password `trial1234`
- Smoke redirect `/dashboard/manual_attendance`
- Git commit: `78e2f1b platform dan tenant request`
