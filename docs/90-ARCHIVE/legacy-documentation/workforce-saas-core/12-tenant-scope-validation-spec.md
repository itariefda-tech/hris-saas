---
title: "Tenant Scope Validation Spec"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Tenant Scope Validation Spec

## Status

Status: **helper foundation implemented, progressive route enforcement pending**.

Dokumen ini menjadi acuan implementasi tenant scope validation pada Phase 2. Helper resolusi tenant dan validasi scope awal sudah tersedia, tetapi belum semua route dipaksa tenant-aware.

## Tujuan

Tenant scope validation memastikan user, API key, dan background process hanya dapat mengakses data milik Tenant Organization yang sesuai.

Dalam HRIS GMI existing, scope utama masih berbasis:

- global role
- `client_id`
- `site_id`
- `branch_id`
- self/employee

Target baru menambahkan:

- `tenant_id`
- organization hierarchy
- module access

## Scope Type

| Scope | Deskripsi |
| --- | --- |
| `PLATFORM` | Operator platform lintas tenant. |
| `TENANT` | Seluruh data dalam satu Tenant Organization. |
| `CLIENT_ORGANIZATION` | Data satu Client Organization dalam tenant. |
| `BRANCH` | Data satu branch. |
| `PROJECT` | Data satu project. |
| `SITE` | Data satu site. |
| `SELF` | Data user/employee sendiri. |

## Scope Resolution Untuk User

Urutan resolusi:

1. Jika role adalah Platform Owner atau Platform Operator, scope adalah `PLATFORM` dengan audit requirement.
2. Jika `users.tenant_id` tersedia, gunakan sebagai tenant boundary.
3. Jika user memiliki `client_id`, resolve tenant dari `clients.tenant_id`.
4. Jika user memiliki `site_id` atau `branch_id`, resolve tenant dari `sites.tenant_id` atau `sites.client_id -> clients.tenant_id`.
5. Jika employee/self, resolve dari active assignment.
6. Jika tenant tidak bisa di-resolve, fallback legacy dapat dipakai hanya untuk route lama dan harus ditandai sebagai technical debt.

Helper implementasi awal:

- `_resolve_tenant_id_for_client`
- `_resolve_tenant_id_for_site`
- `_resolve_tenant_id_for_assignment`
- `_resolve_tenant_id_for_user`
- `_tenant_scope_allows_client`
- `_tenant_scope_allows_site`

## Scope Resolution Untuk API Key

API key harus selalu memiliki:

- tenant identity
- module scope
- optional client/branch/project/site scope
- rate limit profile
- status

API key tidak boleh memakai fallback ambigu jika tenant tidak diketahui.

## Validation Pattern

Target validasi:

```txt
Actor Identity
-> Tenant Resolution
-> Subscription/Module Check
-> Role/API Permission Check
-> Hierarchy Scope Check
-> Resource Access
```

## Resource Scope Rules

### Client Organization

User boleh mengakses client jika:

- platform role dengan support/audit mode, atau
- `client.tenant_id == actor.tenant_id`, dan
- role/scope actor mengizinkan client tersebut.

### Branch

User boleh mengakses branch jika:

- `branch.tenant_id == actor.tenant_id`, dan
- branch berada dalam allowed client scope jika ada.

### Project

User boleh mengakses project jika:

- `project.tenant_id == actor.tenant_id`, dan
- project berada dalam allowed client/branch scope.

### Site

User boleh mengakses site jika:

- `site.tenant_id == actor.tenant_id`, atau fallback `site.client_id -> client.tenant_id == actor.tenant_id`, dan
- site berada dalam allowed branch/project/client scope.

### Assignment

User boleh mengakses assignment jika:

- assignment tenant sama, dan
- assignment berada dalam allowed site/project/branch/client scope.

### Attendance

User boleh mengakses attendance jika:

- attendance tenant sama, dan
- attendance berada dalam allowed site/project/branch/client scope, atau
- actor adalah employee pemilik record untuk self scope.

## Legacy Compatibility

Route lama berbasis helper seperti client admin scope dan site scope tetap dapat dipertahankan sementara.

Namun route baru harus:

- resolve tenant lebih dulu,
- memvalidasi tenant sebelum client/site,
- mencatat audit untuk platform support access,
- menghindari query tanpa tenant filter.

## Error Contract Awal

| Kondisi | Status | Message |
| --- | --- | --- |
| Tenant tidak ditemukan | `404` | Tenant tidak ditemukan. |
| Tenant suspended | `403` | Tenant sedang ditangguhkan. |
| Resource di luar tenant | `403` | Akses di luar tenant tidak diizinkan. |
| Scope role tidak cukup | `403` | Scope role tidak memiliki akses ke data ini. |
| API key scope tidak cukup | `403` | Scope API key tidak mengizinkan akses module ini. |

## Acceptance Criteria

- [x] Client Admin tidak bisa mengakses Client Organization lain pada baseline client/site scope.
- [ ] Branch Admin tidak bisa mengakses branch lain.
- [ ] Project Manager tidak bisa mengakses project lain.
- [ ] Site Supervisor tidak bisa mengakses site lain.
- [ ] Employee hanya bisa mengakses data self pada tenant-aware route baru.
- [ ] API key attendance tidak bisa mengakses payroll pada tenant-aware API scope.
- [ ] Platform Owner support access selalu tercatat audit.
