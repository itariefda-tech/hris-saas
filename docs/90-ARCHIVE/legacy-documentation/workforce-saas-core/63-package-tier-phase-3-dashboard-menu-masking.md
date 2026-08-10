---
title: "Package and Tier Refactor Phase 3 Dashboard Menu Masking"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Phase 3 Dashboard Menu Masking

## Scope

Phase 3 dijalankan sebagai dashboard menu masking. Perubahan ini hanya menyentuh visibility sidebar dashboard admin, bukan route guard, database, atau module entitlement.

Tujuan:

- Tenant single branch tidak lagi melihat menu enterprise sebagai workflow utama.
- Tenant Basic tampil lebih sederhana.
- Tenant Pro single branch tampil sebagai company HRIS dashboard.
- Tenant Pro Plus Bundle tampil branch-aware tanpa client outsourcing workflow.
- Tenant Enterprise outsourcing tetap melihat menu enterprise lengkap.

## Implementation

Helper baru:

- `_default_dashboard_menu_visibility()`
- `_dashboard_menu_visibility_for_profile(profile)`
- `_dashboard_menu_visibility_for_user(user)`

Context template:

- `dashboard_menu_visibility`

Template yang memakai masking:

- `templates/dashboard/base.html`

## Profile Behavior

### `starter_basic`

Menu ditampilkan:

- Dashboard
- Employee
- Attendance
- Reports
- Settings

Menu dimasking:

- Client
- Sites
- Assignments
- Calendar
- Policies
- Barcode
- Approval
- Communication
- AI Analysis
- Guard Tour
- Patroli Ops
- Billing
- Contract
- Payroll

### `single_company_pro`

Menu dimasking:

- Client
- Sites
- Assignments
- AI Analysis
- Guard Tour
- Patroli Ops
- Billing
- Contract

Menu HRIS utama seperti Employee, Attendance, Calendar, Policies, Approval, Communication, Reports, Payroll, dan Settings tetap mengikuti permission existing.

### `multi_branch_pro_bundle`

Menu dimasking:

- Client
- Assignments
- AI Analysis
- Guard Tour
- Patroli Ops
- Billing
- Contract

Menu Sites tetap tampil tetapi label sidebar menjadi `Work Locations`.

### `enterprise_workforce_ops`

Semua menu tetap mengikuti permission existing. Tidak ada masking tambahan.

## Compatibility

- Legacy admin tanpa tenant context tetap memakai menu default penuh.
- Owner/platform role tidak terkena masking dashboard admin.
- Menu hiding tidak dianggap proteksi endpoint.
- Route guard tightening tetap masuk Phase 5.

## Tests

Test baru:

- `test_phase3_dashboard_menu_masking_uses_experience_profile`

Coverage:

- Pro single branch tidak melihat Client/Sites/Assignments/Billing/Contract.
- Pro single branch tetap melihat Payroll jika permission/module mengizinkan.
- Pro Plus Bundle tidak melihat Client/Assignments, tetapi melihat Sites sebagai Work Locations.
- Enterprise outsourcing tetap melihat Client/Sites/Assignments/Billing/Contract.

## Gate Status

- [x] Menu visibility berdasarkan experience profile.
- [x] Basic menu disederhanakan di helper.
- [x] Pro single branch tidak melihat Client/Sites/Assignments sebagai menu utama.
- [x] Pro Plus Bundle memakai Work Locations.
- [x] Enterprise outsourcing tetap full permission-based.
- [x] Route guard tidak diubah.
- [x] Test menu masking ditambahkan.

## Recommended Next Step

Proceed to Phase 4: Tool Builder Refactor, atau lakukan quick visual pass dulu pada dashboard admin Basic/Pro/Pro Plus/Enterprise.

Catatan penting untuk Phase 5:

- Semua endpoint yang disembunyikan dari menu tetap harus diperketat melalui route guard.
- Jangan mengandalkan menu masking sebagai security boundary.
