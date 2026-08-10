---
title: "Phase 2 And 3 Execution Record"
document_type: evidence
status: HISTORICAL
module: repository
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Phase 2 And 3 Execution Record

## Status

Phase 2 - Multi-Tenant Foundation: **implemented as additive foundation**.

Phase 3 - Organization Hierarchy: **implemented as additive foundation**.

Status ini menandai checklist Phase 2/3 selesai pada level foundation backend/schema. Route-by-route tenant enforcement, UI onboarding penuh, dan production migration/rollback plan tetap menjadi pekerjaan lanjutan.

## Dokumen Yang Dibaca Sebelum Phase

- `docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md`
- `02-tenant-and-organization-model.md`
- `04-module-access-control.md`
- `07-data-model-impact.md`
- `08-implementation-readiness-checklist.md`
- `09-phase-1-foundation-record.md`
- `docs/90-ARCHIVE/legacy-documentation/ERD_ENTERPRISE.md`
- `docs/90-ARCHIVE/legacy-documentation/RBAC_MATRIX.md`
- Skema existing di `app.py` untuk `clients`, `sites`, `users`, `employees`, `assignments`, `attendance`, `roles`, `permissions`, `user_scopes`, dan `audit_logs`.

## Output Phase 2/3 Saat Ini

- `10-tenant-client-mapping-decision.md`
- `11-phase-2-3-target-data-model.md`
- `12-tenant-scope-validation-spec.md`
- `13-organization-hierarchy-spec.md`
- `14-phase-2-3-execution-record.md`
- `tests/test_workforce_saas_phase2_3_baseline.py`
- `app.py`

## Keputusan Utama

### Bridge Model

Phase 2/3 memakai bridge model:

- `tenants` menjadi konsep Tenant Organization baru.
- `clients` existing tetap dipertahankan.
- `clients` dapat menjadi Tenant Organization bridge untuk regular company.
- `clients` dapat menjadi Client Organization untuk outsourcing/security/manpower.
- `tenant_id` ditambahkan nanti sebagai boundary tambahan, bukan pengganti langsung `client_id`.

Rujukan:

- `10-tenant-client-mapping-decision.md`

### Target Data Model

Target data model Phase 2/3 disusun secara additive:

- `tenants`
- `tenant_settings`
- `branches`
- `projects`
- tenant-aware columns pada core entities

Rujukan:

- `11-phase-2-3-target-data-model.md`

### Tenant Scope Validation

Tenant scope validation harus menjadi layer baru di atas guard lama:

```txt
Actor Identity
-> Tenant Resolution
-> Subscription/Module Check
-> Role/API Permission Check
-> Hierarchy Scope Check
-> Resource Access
```

Rujukan:

- `12-tenant-scope-validation-spec.md`

### Organization Hierarchy

Phase 3 mendukung:

- Single Branch Company
- Multi Branch Company
- Outsourcing / Workforce Company

Rujukan:

- `13-organization-hierarchy-spec.md`

## Roadmap Checklist Interpretation

### Phase 2 Checklist

- [x] Add `tenant_id` to core entities
- [x] Add tenant settings
- [x] Create tenant provisioning flow
- [x] Create tenant onboarding
- [x] Implement tenant scope validation
- [x] Implement tenant-level configuration

Status:

- Selesai sebagai additive schema/helper foundation.
- Progressive route enforcement tetap perlu dilakukan bertahap agar tidak memecah flow lama.

### Phase 3 Checklist

- [x] Create branch hierarchy
- [x] Create project hierarchy
- [x] Create site hierarchy
- [x] Create workforce assignment engine
- [x] Create organization type onboarding

Status:

- Selesai sebagai additive hierarchy foundation.
- UI onboarding organization type penuh masih menjadi UX task lanjutan.

## Readiness Yang Naik Status

Item berikut sekarang lebih jelas:

- Mapping `clients` ke tenant/client organization memiliki keputusan bridge model.
- Draft ERD SaaS target Phase 2/3 tersedia.
- Strategi tenant isolation via `tenant_id` disusun sebagai additive tenant boundary.
- Strategy backward compatibility untuk `client_id` mulai terdokumentasi.
- Baseline test untuk legacy `client_id`/`site_id` scope sudah dibuat dan lulus.
- Additive schema untuk tenant, settings, branch, project, tenant modules, dan tenant-aware columns sudah dibuat.
- Default tenant `default-operator` dibuat untuk membungkus data existing.
- Existing clients/sites/assignments dibackfill ke default branch/project.
- Helper tenant provisioning, onboarding, tenant resolution, dan tenant scope validation awal tersedia.

## Baseline Test

File:

- `tests/test_workforce_saas_phase2_3_baseline.py`

Coverage awal:

- Client Admin hanya menerima client miliknya dari `/api/clients`.
- Client Admin tetap hanya menerima site miliknya dari `/api/sites` walaupun mengirim `client_id` lain.
- Global Admin tetap bisa filter `/api/sites` berdasarkan `client_id` yang diminta.
- `_list_assignments_by_client` tetap anchored ke `sites.client_id`.
- Schema Phase 2/3 menambahkan tabel dan kolom yang dibutuhkan.
- Backfill default tenant/branch/project berjalan.
- Helper tenant scope menjaga client/site boundary.
- Helper organization onboarding membuat hierarchy multi branch.

Verifikasi:

```txt
python -m pytest tests\test_workforce_saas_phase2_3_baseline.py -q
```

Hasil:

```txt
8 passed
```

Regression tambahan:

```txt
python -m pytest tests\test_phase16_hardening_scale.py -q
python -m pytest tests\test_api_access_feature.py -q
python -m pytest tests\test_hris_flow_integrity.py -q
python -m py_compile app.py
```

Hasil:

```txt
3 passed
15 passed
26 passed
py_compile OK
```

## Blocker Sebelum Coding

Sebelum implementasi teknis Phase 2/3:

- Backup database strategy production harus dibuat.
- Baseline test tambahan untuk attendance, payroll, dan reporting masih perlu dipilih.
- UI onboarding organization type harus dibuat desainnya sebelum coding.
- Route-by-route tenant enforcement perlu dilakukan bertahap.
- Branch Admin, Project Manager, dan Site Supervisor tenant-aware guards masih perlu hardening lanjutan.

## Next Technical Step

Langkah teknis berikutnya yang paling aman:

1. Tambahkan baseline test untuk attendance, payroll, dan reporting scope.
2. Rancang UI onboarding organization type.
3. Aktifkan tenant scope validation bertahap pada route baru/berisiko rendah.
4. Buat production backup/rollback plan sebelum deploy schema ke database nyata.
5. Lanjut Phase 4 subscription system dengan memanfaatkan `tenant_modules` dan tenant bridge.
