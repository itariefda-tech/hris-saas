---
title: "Phase 1 Foundation Record"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Phase 1 Foundation Record

## Status

Phase 1 - SaaS Foundation: **documentation foundation ready**.

Status ini berarti pondasi arsitektur SaaS sudah cukup untuk menjadi rujukan Phase 2 planning, tetapi belum berarti database, backend guard, migration, payment gateway, atau tenant isolation sudah diimplementasikan.

## Scope Phase 1

Phase 1 berfokus pada:

- Struktur dokumentasi SaaS.
- Standardisasi terminology.
- Tenant hierarchy.
- Organization hierarchy.
- SaaS package model.
- RBAC structure.
- Module Access Control.

## Keputusan Foundation

### 1. Product Positioning

HRIS GMI diposisikan sebagai Workforce Operations Enterprise SaaS Platform.

Batasan:

- Bukan sekadar attendance app.
- Bukan HRIS CRUD biasa.
- Attendance tetap use case utama, tetapi berada dalam konteks tenant, package, scope, audit, assignment, dan workforce operations.

Rujukan:

- `00-product-positioning.md`

### 2. SaaS Package Model

Package awal:

- Basic
- HRIS Pro
- HRIS Pro + Pro Plus Bundle (`HRIS_PRO_PLUS` compatibility key)
- HRIS Enterprise

Add-on awal:

- Guard Tour
- API Access
- Advanced Reporting
- AI Analysis

Rujukan:

- `01-saas-package-model.md`

### 3. Tenant And Organization Model

Organization type awal:

- Single Branch Company
- Multi Branch Company
- Outsourcing / Workforce Company

Hierarchy target:

```txt
Single Branch:
Tenant Admin
`-- Employee

Multi Branch:
Tenant Owner
`-- Branch Admin
    `-- Employee

Outsourcing / Workforce:
Tenant Owner
`-- Client Organization
    `-- Branch
        `-- Project
            `-- Site
                `-- Employee
```

Rujukan:

- `02-tenant-and-organization-model.md`

### 4. Role And Access Model

Role model awal:

- Platform Owner
- Platform Operator
- Tenant Owner
- Tenant Admin
- Branch Admin
- Client Admin
- Project Manager
- Site Supervisor
- HR Admin
- Payroll Admin
- Employee

Prinsip utama:

- Platform role mengelola SaaS platform dan lintas tenant.
- Tenant role dibatasi oleh Tenant Organization dan scope operasional.
- API key diperlakukan sebagai integration principal, bukan user biasa.

Rujukan:

- `03-role-and-access-model.md`

### 5. Module Access Control

Flow akses standar:

```txt
Subscription
-> Module Access
-> Role Permission
-> Scope Validation
-> Feature Access
```

Owner toggle lama dipertahankan sebagai:

> Legacy/manual provisioning mode

Rujukan:

- `04-module-access-control.md`

## Terminology Working Standard

Istilah berikut menjadi working standard sampai ada revisi arsitektur:

| Istilah | Definisi Kerja |
| --- | --- |
| Platform Owner | Operator tertinggi SaaS platform. |
| Tenant Organization | Perusahaan pelanggan yang berlangganan platform. |
| Subscription Package | Paket berlangganan yang menentukan eligibility module. |
| Module Access Control | Gating fitur berdasarkan package, add-on, role, scope, dan API scope. |
| Tenant Provisioning | Proses membuat dan mengaktifkan tenant beserta package/module awal. |
| API Key Management | Pengelolaan generate, activate, rotate, revoke, suspend, scope, usage log, dan rate limit API key. |
| Tenant Isolation | Pemisahan data dan akses antar tenant. |
| Organization Hierarchy | Struktur tenant, branch, client organization, project, site, dan employee. |
| Client Organization | Organisasi klien yang dilayani tenant outsourcing/security/manpower. |
| Branch | Unit cabang, region, atau area operasional. |
| Project | Kontrak atau unit layanan operasional. |
| Site | Unit kerja spesifik untuk assignment, policy, attendance, dan guard tour. |
| Assignment | Penempatan Workforce Employee ke scope operasional tertentu. |
| Workforce Employee | Pegawai/tenaga kerja yang dikelola tenant. |

## Keputusan Yang Belum Final

Item berikut belum boleh dianggap selesai untuk coding:

- Mapping final `clients` menjadi `tenants` atau `client_organizations`.
- Package matrix final untuk pricing, quota, dan limit.
- Role mapping final dari role lama ke role enterprise.
- Source of truth final untuk Module Access Control.
- Tenant isolation strategy final.
- Subscription status transition final.
- API scope dan rate limit final.

Rujukan:

- `08-implementation-readiness-checklist.md`

## Exit Criteria Phase 1

- [x] Struktur dokumentasi SaaS tersedia.
- [x] Terminology working standard tersedia.
- [x] Tenant hierarchy didefinisikan.
- [x] Organization hierarchy didefinisikan.
- [x] SaaS packages didefinisikan.
- [x] RBAC structure awal didefinisikan.
- [x] Module Access Control didefinisikan.

## Next Phase

Phase 2 - Multi-Tenant Foundation harus dimulai dari dokumen berikut:

1. `02-tenant-and-organization-model.md`
2. `04-module-access-control.md`
3. `07-data-model-impact.md`
4. `08-implementation-readiness-checklist.md`

Phase 2 tidak boleh langsung membuat migration sebelum mapping `clients` diputuskan.
