---
title: "Package and Tier Refactor Phase 5 Route Guard Tightening"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Phase 5 Route Guard Tightening

## Scope

Phase 5 dijalankan sebagai route guard tightening awal untuk dashboard admin. Perubahan ini menambahkan guard berbasis `experience_profile` agar menu yang sudah dimasking di Phase 3 tidak tetap terbuka lewat URL manual.

Tidak dilakukan pada tahap ini:

- Tidak ada database migration.
- Tidak menghapus route legacy.
- Tidak menghapus owner toggle legacy.
- Tidak mengubah contract endpoint `/api/owner/addons`.
- Tidak mengganti seluruh module access engine.

## Implementation

Helper baru:

- `_admin_endpoint_menu_key(endpoint)`
- `_require_admin_menu_visibility(user, endpoint)`

Hook:

- `admin_bp().before_request`

Guard bekerja setelah role permission dasar dan sebelum route handler dijalankan.

## Guard Matrix Awal

| Endpoint Area | Menu Key | Basic | Pro Single Branch | Pro Plus Bundle | Enterprise Workforce |
| --- | --- | --- | --- | --- | --- |
| `/admin/organization/clients` | `clients` | Deny | Deny | Deny | Allow |
| `/admin/organization/locations` | `sites` | Deny | Deny | Allow | Allow |
| `/dashboard/admin/assignments` | `assignments` | Deny | Deny | Deny | Allow |
| `/dashboard/admin/billing` | `billing` | Deny | Deny | Deny | Allow by existing feature guard |
| `/dashboard/admin/contract` | `contract` | Deny | Deny | Deny | Allow by existing feature guard |
| `/dashboard/admin/guard-tour` | `guard_tour` | Deny | Deny | Deny | Allow by existing feature guard |
| `/dashboard/admin/patroli-ops` | `patroli_ops` | Deny | Deny | Deny | Allow by existing feature guard |
| `/dashboard/admin/ai-analysis` | `ai_analysis` | Deny | Deny | Deny | Allow by existing feature guard |

## Denied Response

Guard returns:

- HTTP `403`
- reason: `experience_profile_denied`

Message:

- `Fitur ini tidak tersedia untuk package atau experience profile tenant saat ini.`

## Compatibility

- Legacy admin without tenant context falls back to default visibility.
- Enterprise outsourcing remains permission-based and feature-guarded.
- Existing subscription status, module, role, tenant scope, and feature guards still run.
- This guard is an additional layer, not a replacement for module guards.

## Tests

Test baru:

- `test_phase5_admin_routes_follow_experience_profile_visibility`

Coverage:

- Pro single branch denied from Client/Sites/Assignments by direct URL.
- Pro Plus Bundle denied from Client/Assignments but allowed Sites.
- Enterprise outsourcing allowed Client/Sites/Assignments.

## Gate Status

- [x] Menu hiding is no longer the only protection for admin Client/Sites/Assignments routes.
- [x] Pro single branch denied from enterprise-shaped admin routes.
- [x] Pro Plus Bundle remains branch-aware and can access Sites.
- [x] Enterprise outsourcing remains able to access Client/Sites/Assignments.
- [x] Test allowed/denied per profile added.
- [ ] Full endpoint matrix for API/export/background job. Target follow-up hardening.
- [x] Audit event for manual override. Implemented in Phase 8 as `OWNER_MANUAL_OVERRIDE_UPDATE`.

## Post Phase 8 Closure

Phase 5 route guard baseline remains valid after Phase 8 source-of-truth cleanup.

Completed follow-up:

- Manual override audit is available.
- Tenant product access context now separates subscription package/add-on from owner manual override.
- Phase 6 recommendation output includes package, bundle, eligible add-ons, and `experience_profile`.

Remaining outside Phase 5:

- Extend route guard matrix to every sensitive non-priority endpoint, API/export route, and background job.
