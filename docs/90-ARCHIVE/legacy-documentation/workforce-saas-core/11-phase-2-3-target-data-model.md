---
title: "Phase 2 And 3 Target Data Model"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Phase 2 And 3 Target Data Model

## Status

Status: **implemented as additive SQLite schema foundation**.

Dokumen ini menjabarkan target data model Phase 2 - Multi-Tenant Foundation dan Phase 3 - Organization Hierarchy. Implementasi awal sudah masuk secara additive dan tetap mempertahankan `client_id`.

## Prinsip

- Additive first: perubahan target harus bisa ditambahkan tanpa menghapus struktur lama.
- `client_id` tetap hidup selama transisi.
- `tenant_id` menjadi boundary SaaS baru.
- `site` tetap menjadi unit operasional utama untuk attendance, assignment, policy, dan guard tour.
- Branch dan project ditambahkan untuk memperkuat hierarchy, bukan mengganti site.
- Guard Tour dan Patroli Ops adalah fasilitas optional operasional security yang dikendalikan oleh attendance policy per `CLIENT`/`SITE`, bukan oleh Settings Add-ons. Ini menjaga site non-security seperti cleaning service atau Head Office tetap hanya memakai Attendance dan Payroll.

## Target Entity

### tenants

Mewakili Tenant Organization.

Field konseptual:

| Field | Tujuan |
| --- | --- |
| `id` | Primary key tenant. |
| `name` | Nama tenant. |
| `legal_name` | Nama legal tenant. |
| `organization_type` | `single_branch`, `multi_branch`, `outsourcing_workforce`. |
| `status` | `trial`, `active`, `suspended`, `inactive`. |
| `owner_user_id` | Tenant Owner awal. |
| `created_at` | Timestamp pembuatan. |
| `updated_at` | Timestamp perubahan. |

Implementation status: tersedia.

### tenant_settings

Menyimpan konfigurasi tenant.

Field konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Scope tenant. |
| `timezone` | Timezone default. |
| `locale` | Locale default. |
| `attendance_policy_json` | Default attendance policy. |
| `payroll_policy_json` | Default payroll policy. |
| `api_policy_json` | Default API policy. |
| `module_preferences_json` | Preferensi module tenant. |

Implementation status: tersedia.

### branches

Mewakili cabang, region, atau area.

Field konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant owner. |
| `client_id` | Optional Client Organization untuk outsourcing. |
| `name` | Nama branch. |
| `code` | Kode branch. |
| `status` | Active/inactive. |
| `created_at` | Timestamp pembuatan. |

Implementation status: tersedia.

### projects

Mewakili project, kontrak, atau unit layanan.

Field konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant owner. |
| `client_id` | Client Organization. |
| `branch_id` | Branch parent. |
| `name` | Nama project. |
| `contract_ref` | Referensi kontrak. |
| `status` | Active/inactive. |
| `start_date` | Tanggal mulai. |
| `end_date` | Tanggal selesai. |

Implementation status: tersedia.

### sites

Existing table tetap dipakai.

Tambahan konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant owner. |
| `branch_id` | Branch parent. |
| `project_id` | Project parent. |

Implementation status: tersedia.

### assignments

Existing table tetap dipakai.

Tambahan konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant owner. |
| `project_id` | Project assignment. |
| `branch_id` | Sudah ada, dipakai lebih konsisten. |

Implementation status: tersedia.

### attendance_policies

Existing table tetap dipakai sebagai pengatur aturan attendance untuk scope `CLIENT` atau `SITE`.

Tambahan konseptual:

| Field | Tujuan |
| --- | --- |
| `guard_tour_enabled` | Toggle fasilitas Guard Tour untuk policy client/site yang berisi employee security. Default off. |
| `patrol_ops_enabled` | Toggle fasilitas Patroli Ops untuk policy client/site yang berisi employee security. Default off. |

Catatan policy:

- Attendance dan Payroll adalah fasilitas wajib untuk semua employee.
- Guard Tour dan Patroli Ops hanya diaktifkan pada policy yang memang mewakili penempatan security.
- Outsourcing tenant dapat memiliki campuran employee security dan non-security; karena itu kontrol berada di policy client/site, bukan add-on tenant global.

Implementation status: tersedia secara additive.

### users

Existing table tetap dipakai.

Tambahan konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant user berada. |
| `platform_scope` | Pembeda platform role dan tenant role bila diperlukan. |

Implementation status: `tenant_id` tersedia; `platform_scope` belum ditambahkan karena belum diperlukan untuk kompatibilitas route saat ini.

### employees

Existing table tetap dipakai.

Tambahan konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant employee berada. |
| `branch_id` | Sudah ada, dipakai lebih konsisten. |

Implementation status: tersedia.

### attendance

Existing table tetap dipakai.

Tambahan konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant boundary attendance. |
| `project_id` | Snapshot project saat attendance. |

Implementation status: tersedia.

### audit_logs

Existing table tetap dipakai.

Tambahan konseptual:

| Field | Tujuan |
| --- | --- |
| `tenant_id` | Tenant event. |
| `project_id` | Optional project context. |
| `site_id` | Optional explicit site context, selain legacy `branch_id`. |

Implementation status: tersedia.

## Target Relationship

```txt
tenants
|-- tenant_settings
|-- users
|-- clients
|   `-- branches
|       `-- projects
|           `-- sites
|               `-- assignments
|                   `-- attendance
|-- employees
`-- audit_logs
```

Untuk single branch dan multi branch regular company, `clients` dapat menjadi bridge record dengan relasi 1:1 terhadap tenant.

Untuk outsourcing/security/manpower, `clients` adalah Client Organization di bawah tenant.

## Tenant Scope Resolution

Resolusi tenant awal harus bisa dilakukan dari:

1. `user.tenant_id`
2. `client.tenant_id`
3. `site.tenant_id`
4. `assignment.tenant_id`
5. fallback via `site.client_id -> clients.tenant_id`
6. fallback legacy via `client_id` jika tenant belum dimigrasikan

Fallback legacy harus diberi audit/technical note agar tidak menjadi state permanen.

## Index Target

Target index konseptual:

- `clients(tenant_id, status)`
- `sites(tenant_id, client_id, branch_id, project_id, is_active)`
- `users(tenant_id, role, is_active)`
- `employees(tenant_id, client_id, site_id, is_active)`
- `assignments(tenant_id, employee_user_id, site_id, status)`
- `attendance(tenant_id, client_id, branch_id, site_id, date)`
- `audit_logs(tenant_id, created_at)`

## Migration Guardrail

Sebelum migration:

- Backup SQLite wajib untuk production rollout.
- Baseline tests wajib.
- Tenant mapping untuk existing `clients` memakai bridge model.
- Default tenant strategy memakai `default-operator`.
- Rollback plan production masih wajib tersedia sebelum deploy.

## Hal Yang Tidak Dilakukan Di Phase Ini

- Tidak rename `clients`.
- Tidak drop `client_id`.
- Tidak menghapus owner toggle.
- Tidak mengubah assignment flow existing.
- Tidak mengubah attendance validation existing.
