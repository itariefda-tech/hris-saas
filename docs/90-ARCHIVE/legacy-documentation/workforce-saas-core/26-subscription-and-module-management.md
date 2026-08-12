---
title: "Subscription and Module Management"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Subscription and Module Management

## Tujuan

Dokumen ini menyelaraskan subscription lifecycle, package, add-on, dan module gating untuk Workforce Operations Enterprise SaaS Platform.

Status dokumen: Phase 11 foundation. Pricing final, billing vendor production, quota final, dan customer billing portal masih pending.

## Subscription Lifecycle

| Status | Makna | Guard behavior |
| --- | --- | --- |
| trial | Tenant sedang mencoba package | Diizinkan selama belum expired |
| active | Subscription aktif | Diizinkan jika module/permission sesuai |
| past_due | Pembayaran bermasalah dalam grace period | Diizinkan sesuai policy grace |
| suspended | Akses tenant dibekukan | Route sensitif ditolak |
| expired | Trial/subscription habis | Route sensitif ditolak |
| cancelled | Subscription dihentikan | Route sensitif ditolak |

## Flow Management

- Package activation: membuat subscription current dan mengaktifkan module sesuai package.
- Package upgrade: mengaktifkan module tambahan dan menjaga audit trail.
- Package downgrade: menonaktifkan module yang tidak lagi termasuk package/add-on.
- Add-on activation: menambah module di luar package dasar, misalnya API Access, Advanced Reporting, AI Analysis, atau Guard Tour.
- Trial expiration: route guard menolak akses setelah tanggal trial/subscription melewati policy.
- Grace period: status past_due dapat diberi masa toleransi sesuai `PAYMENT_DEFAULT_GRACE_DAYS`.
- Tenant suspension: tenant status atau subscription suspended menolak route sensitif.
- Reactivation: subscription aktif kembali, module direkonsiliasi dari package/add-on, dan audit dicatat.

## Package Summary

| Package | Segment | Fokus |
| --- | --- | --- |
| Basic | Tenant kecil | Attendance, employee management, basic reporting |
| HRIS Pro | HR/ops menengah | Leave, payroll, operational monitoring |
| Pro Plus Bundle | Multi-branch internal | Multi-branch, branch policy, branch reporting, operational monitoring |
| HRIS Enterprise | Enterprise workforce operations | Client organization, advanced RBAC, enterprise operational foundation |

## Package-Module Matrix

| Module | Basic | HRIS Pro | Pro Plus Bundle | HRIS Enterprise |
| --- | --- | --- | --- | --- |
| Attendance | Yes | Yes | Yes | Yes |
| Employee Management | Yes | Yes | Yes | Yes |
| Basic Reporting | Yes | Yes | Yes | Yes |
| Workforce Assignment | Yes | Yes | Yes | Yes |
| Audit Logging | Yes | Yes | Yes | Yes |
| Leave | No | Yes | Yes | Yes |
| Payroll | No | Yes | Yes | Yes |
| Operational Monitoring | No | Yes | Yes | Yes |
| Multi Branch | No | No | Yes | Yes |
| Branch Policy | No | No | Yes | Yes |
| Project/Site Hierarchy | No | No | Yes | Yes |
| Advanced RBAC | No | No | Yes | Yes |
| Client Organization | No | No | No | Yes |

## Add-On Relationship

| Add-on | Module | Catatan |
| --- | --- | --- |
| API Access | API Access | Membuka tenant API key dan endpoint integration |
| Guard Tour | Guard Tour | Membuka patrol/checkpoint/route setup |
| Advanced Reporting | Advanced Reporting | Membuka report lanjutan/export/scheduling |
| AI Analysis | AI Analysis | Membuka AI analysis dan investigation foundation |

## Module Gating Matrix

| Area | Required module | Required permission/scope |
| --- | --- | --- |
| Payroll admin | Payroll | `view_payroll`, payroll scope |
| Attendance approval | Attendance | `approve_requests`, attendance scope |
| Employee CRUD | Employee Management | employee/admin scope |
| Guard tour setup | Guard Tour | `view_patrol`, guard_tour scope |
| Operational snapshot | Operational Monitoring | `view_ai_analysis` |
| API endpoints | API Access | endpoint-specific API scope |
| Audit/security | Audit Logging | admin/security permission mapping |

## Phase 11 Foundation

Phase 11 menambahkan test bahwa downgrade ke Basic memblokir route operational monitoring enterprise. Phase 12 memperluas module guard ke route payroll, attendance, employee API, Guard Tour setup, dan AI summary/run; Phase 13 memperluas guard untuk employee form, report export, dan AI export/detail foundation.
