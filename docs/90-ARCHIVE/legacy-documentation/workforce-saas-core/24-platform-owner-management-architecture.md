---
title: "Platform Owner Management Architecture"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Platform Owner Management Architecture

## Tujuan

Dokumen ini mendefinisikan layer Platform Owner untuk Workforce Operations Enterprise SaaS Platform. Layer ini adalah boundary administrasi global yang mengelola tenant, package, subscription, provisioning, security visibility, dan onboarding enterprise tanpa mengambil alih flow operasional tenant sehari-hari.

Status dokumen: Phase 11 foundation. Implementasi production console, support impersonation, billing vendor, dan orchestration eksternal masih pending.

## Role Platform

| Role | Scope utama | Batas akses |
| --- | --- | --- |
| Platform Owner | Administrasi global platform, package, tenant lifecycle, security escalation | Tidak menjalankan operasi tenant tanpa policy support access |
| Platform Operator | Provisioning, recovery, status tenant, operational readiness | Tidak mengubah billing commercial terms tanpa Billing Operator/Owner |
| Billing Operator | Subscription lifecycle, invoice foundation, package/add-on activation | Tidak mengakses data operasional tenant kecuali metadata billing |
| Support Operator | Triage support, audit metadata terbatas, recovery assistance | Tidak boleh melihat payroll/detail employee tanpa emergency approval |

## Management Scope

- Global tenant management: membuat, mengaktifkan, menonaktifkan, memulihkan, dan membaca metadata tenant.
- SaaS package management: menjaga katalog Basic, HRIS Pro, Pro Plus Bundle compatibility `HRIS_PRO_PLUS`, dan HRIS Enterprise sebagai source of truth package/bundle.
- Subscription lifecycle: trial, active, past due, suspended, expired, cancelled, dan reactivation.
- Manual provisioning: legacy owner toggle tetap dipertahankan sebagai mode provisioning manual.
- API provisioning: API key tenant dibuat, direvoke, dan divalidasi terhadap tenant, subscription, module, scope, dan status key.
- Tenant suspension: tenant tidak aktif harus ditolak oleh route guard sebelum data sensitif diproses.
- Tenant recovery: reactivation wajib mencatat audit trail dan memulihkan module sesuai package/add-on aktif.
- Tenant audit visibility: Platform Owner dapat melihat metadata security/audit lintas tenant, tetapi detail tenant sensitif tetap mengikuti privacy boundary.
- Enterprise onboarding: tenant enterprise dapat dipetakan ke client organization, branch, project, site, dan module operational workforce.

## Security Scope

- Route Platform Owner harus memerlukan authentication dan role platform.
- Subscription/package/module management harus tercatat di audit log.
- API key secret tidak boleh dikembalikan ulang setelah provisioning awal.
- Support access harus berbasis ticket/approval dan tidak menjadi default access path.
- Emergency access harus dibatasi durasi, dicatat, dan direview.

## Access Boundary

Platform layer boleh mengelola metadata global, lifecycle tenant, package, module, dan subscription. Platform layer tidak boleh menjadi jalur default untuk membaca data payroll, dokumen karyawan, attendance detail, atau evidence operasional tenant tanpa policy eksplisit.

Tenant data tetap berada di tenant boundary. Query lintas tenant hanya boleh untuk summary yang memang dirancang sebagai platform visibility dan harus memakai tenant-aware aggregation.

## Escalation Boundary

| Kondisi | Escalation |
| --- | --- |
| Tenant suspended ingin reaktivasi | Billing Operator atau Platform Owner |
| API key leak | Platform Owner untuk revoke, Tenant Admin untuk rotation request |
| Data isolation anomaly | Platform Owner dan Security Operator review |
| Payroll/privacy incident | Platform Owner approval plus tenant contact |
| Production outage | Platform Operator, observability owner, dan tenant communication |

## Phase 11 Foundation

Phase 11 menambahkan dokumentasi management layer, mapping route, dan regression test tenant/API-key boundary. Setelah Phase 13, sebagian route legacy dan audit taxonomy sudah di-hardening; platform management UI besar, workflow approval support access, dan billing vendor production tetap menjadi gap Phase 14+.
