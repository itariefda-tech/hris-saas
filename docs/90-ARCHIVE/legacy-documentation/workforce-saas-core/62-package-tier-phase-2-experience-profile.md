---
title: "Package and Tier Refactor Phase 2 Experience Profile"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Phase 2 Experience Profile

## Scope

Phase 2 dijalankan sebagai additive resolver + test. Tidak ada perubahan menu, route guard, database, provisioning behavior, atau UI behavior.

Tujuan Phase 2:

- Menambahkan `experience_profile` sebagai layer konseptual antara package/organization type dan dashboard experience.
- Membuat mapping profile yang bisa dipakai Phase 3 untuk menu masking.
- Menjaga backend module guard lama tetap berjalan.
- Menyiapkan test agar perubahan menu berikutnya punya fondasi stabil.

## Resolver

Helper baru:

- `_tenant_experience_profile(package_key, organization_type, addons=None)`

Output utama:

- `key`
- `label`
- `package_key`
- `organization_type`
- `bundle_key`
- `dashboard_shape`
- boolean helper:
  - `is_basic`
  - `is_single_company`
  - `is_multi_branch`
  - `is_enterprise_workforce`
- safety notes:
  - `menu_behavior_changed: False`
  - `route_behavior_changed: False`

## Profile Keys

| Profile | Makna |
| --- | --- |
| `starter_basic` | Basic starter/trial atau paid-light terbatas. |
| `single_company_pro` | HRIS Pro untuk single branch internal. |
| `multi_branch_pro_bundle` | HRIS Pro dengan Pro Plus Bundle atau legacy `HRIS_PRO_PLUS`. |
| `enterprise_workforce_ops` | Enterprise untuk outsourcing/workforce atau paket Enterprise. |

## Mapping Implemented

| Input | Profile |
| --- | --- |
| `BASIC + single_branch` | `starter_basic` |
| `HRIS_PRO + single_branch` | `single_company_pro` |
| `HRIS_PRO + Pro Plus Bundle` | `multi_branch_pro_bundle` |
| `HRIS_PRO + multi_branch` | `multi_branch_pro_bundle` |
| `HRIS_PRO_PLUS + multi_branch` | `multi_branch_pro_bundle` |
| `HRIS_ENTERPRISE + outsourcing_workforce` | `enterprise_workforce_ops` |
| `outsourcing_workforce + any package` | `enterprise_workforce_ops` expectation layer |

## Compatibility Rules

- `HRIS_PRO_PLUS` tetap diterima sebagai package key legacy.
- Product language diarahkan ke `pro_plus_bundle`.
- Profile belum mengubah module entitlement.
- Profile belum mengubah sidebar/menu.
- Profile belum mengubah akses endpoint manual.
- Profile belum mengubah onboarding recommendation lama.

## Test

Test baru:

- `test_phase2_experience_profile_resolver_maps_package_org_and_bundle`

Coverage:

- Basic maps to `starter_basic`.
- HRIS Pro single branch maps to `single_company_pro`.
- HRIS Pro with Pro Plus Bundle maps to `multi_branch_pro_bundle`.
- Legacy `HRIS_PRO_PLUS` maps to `multi_branch_pro_bundle`.
- Enterprise outsourcing maps to `enterprise_workforce_ops`.
- Resolver explicitly reports no menu/route behavior change.

## Gate Status

- [x] Profile resolver added.
- [x] Profile matrix documented.
- [x] Resolver test added.
- [x] No menu behavior change.
- [x] No route behavior change.
- [x] No database migration.

## Recommended Next Step

Proceed to Phase 3: Dashboard Menu Masking.

Recommended Phase 3 order:

- Start with read-only helper for menu visibility.
- Apply masking first to admin sidebar for Basic and Pro single branch.
- Keep route guards unchanged first, then add denial tests in Phase 5.
- Verify Enterprise outsourcing menu remains complete.
