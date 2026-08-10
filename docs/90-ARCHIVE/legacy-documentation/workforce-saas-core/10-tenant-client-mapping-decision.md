---
title: "Tenant Client Mapping Decision"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Tenant Client Mapping Decision

## Status

Decision status: **bridge model adopted and implemented as additive foundation**.

Keputusan ini menjadi dasar Phase 2 - Multi-Tenant Foundation dan Phase 3 - Organization Hierarchy. Implementasi additive sudah menambahkan tenant bridge tanpa menghapus atau rename `clients`.

## Masalah Yang Diputuskan

HRIS GMI existing memakai `clients` sebagai pusat struktur enterprise:

- `sites.client_id`
- `employees.client_id`
- `assignments.client_id`
- `attendance.client_id`
- `client_packages.client_id`
- `client_addons.client_id`
- `client_contracts.client_id`
- `billing_configs.client_id`
- `user_scopes.client_id`

Untuk transformasi SaaS, istilah baru membutuhkan:

- Tenant Organization
- Client Organization
- Branch
- Project
- Site
- Assignment

Pertanyaan utama:

> Apakah `clients` existing menjadi `tenants`, atau menjadi `client_organizations` di bawah tenant?

## Keputusan Phase 2/3

Gunakan **bridge model**.

Artinya:

1. `tenants` menjadi konsep baru untuk Tenant Organization.
2. `clients` existing tidak langsung dihapus atau diganti nama.
3. `clients` diperlakukan sebagai bridge entity yang dapat berperan sebagai:
   - Tenant Organization untuk regular company.
   - Client Organization untuk outsourcing/security/manpower.
4. Setiap row `clients` memiliki `tenant_id`.
5. Untuk migrasi awal, existing database dibungkus oleh default tenant `default-operator`.

## Kenapa Bridge Model

Bridge model dipilih karena:

- Existing code sangat bergantung pada `client_id`.
- `sites`, `employees`, `assignments`, `attendance`, billing, add-on, dan RBAC sudah memakai `client_id`.
- Rename langsung `clients` menjadi `tenants` akan terlalu besar dan berisiko.
- Untuk outsourcing/security, `clients` lebih natural menjadi Client Organization.
- Untuk single branch/multi branch company, `clients` dapat dipromosikan sebagai Tenant Organization dengan mapping 1:1.

## Mapping Per Organization Type

### Single Branch Company

Mapping:

```txt
Tenant Organization
`-- Default Client Bridge (clients row)
    `-- Default Site
        `-- Employee
```

Catatan:

- `clients` existing dapat dipakai sebagai tenant bridge.
- `sites` tetap dipakai jika attendance membutuhkan lokasi, radius, dan policy.

### Multi Branch Company

Mapping:

```txt
Tenant Organization
`-- Branch
    `-- Site
        `-- Employee
```

Catatan:

- `clients` existing tetap menjadi bridge tenant record.
- Branch baru dibutuhkan untuk scope Branch Admin dan reporting.
- Site berada di bawah branch.

### Outsourcing / Workforce Company

Mapping:

```txt
Tenant Organization
`-- Client Organization (clients row)
    `-- Branch
        `-- Project
            `-- Site
                `-- Employee
```

Catatan:

- Ini adalah mapping paling dekat dengan HRIS GMI existing.
- `clients` existing menjadi Client Organization.
- Tenant Organization adalah perusahaan outsourcing/security/manpower yang menggunakan platform.

## Dampak Ke Data Model

Konsep baru yang dibutuhkan:

- `tenants`
- `tenant_settings`
- `branches`
- `projects`
- `tenant_modules`

Kolom tenant-aware yang dibutuhkan secara konseptual:

- `clients.tenant_id`
- `sites.tenant_id`
- `users.tenant_id`
- `employees.tenant_id`
- `assignments.tenant_id`
- `attendance.tenant_id`
- `audit_logs.tenant_id`
- `user_scopes.tenant_id`

Kolom hierarchy yang dibutuhkan secara konseptual:

- `clients.organization_type`
- `branches.tenant_id`
- `branches.client_id`
- `projects.tenant_id`
- `projects.client_id`
- `projects.branch_id`
- `sites.branch_id`
- `sites.project_id`
- `assignments.branch_id`
- `assignments.project_id`

Status implementasi:

- Tabel `tenants`, `tenant_settings`, `branches`, `projects`, dan `tenant_modules` sudah tersedia.
- Kolom tenant-aware dan hierarchy context sudah ditambahkan secara additive.
- Existing `clients` dipetakan ke default tenant bridge.
- Existing `sites` dan `assignments` dipetakan ke default branch/project per client.

## Aturan Backward Compatibility

Selama transisi:

- `client_id` tetap dipertahankan.
- Existing route guard berbasis client/site tetap berlaku.
- `tenant_id` menjadi boundary tambahan, bukan pengganti langsung.
- Query baru harus mulai dirancang tenant-aware.
- Helper tenant scope harus bisa fallback ke `client_id` existing.

## Risiko

- Satu row `clients` dapat ambigu jika tidak diberi `organization_type`.
- Tenant regular company dan client organization outsourcing terlihat sama jika belum ada metadata.
- Route lama bisa tetap lolos hanya dengan `client_id` tanpa cek `tenant_id`.
- Reporting lintas tenant bisa bocor jika tenant scope tidak dipaksa di query baru.

## Keputusan Lanjutan Yang Masih Dibutuhkan

- Apakah default tenant `default-operator` akan diganti nama sesuai brand/operator produksi.
- Apakah tenant operator awal merepresentasikan GMI/internal atau customer pertama.
- Apakah `clients.organization_type` cukup, atau perlu tabel `client_organizations` terpisah di masa depan.
- Bagaimana strategi migrasi data untuk client lama yang sudah punya site, employee, dan assignment.
