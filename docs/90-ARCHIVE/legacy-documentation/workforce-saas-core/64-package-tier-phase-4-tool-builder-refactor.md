---
title: "Package and Tier Refactor Phase 4 Tool Builder Refactor"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Phase 4 Tool Builder Refactor

## Scope

Phase 4 dijalankan sebagai refactor presentasi dan taxonomy Tool Builder. Perubahan ini belum menghapus owner toggle legacy dan belum memaksa eligibility backend baru.

Tujuan:

- Tool Builder tidak lagi terasa seperti daftar toggle lepas.
- Package, bundle, add-on, enterprise-only add-on, dan manual override punya bahasa UI yang jelas.
- Pro Plus diposisikan sebagai Bundle sesuai keputusan Phase 1.
- Tenant setting legacy tetap tersimpan melalui endpoint existing.

## Implementation

Helper baru:

- `_owner_tool_builder_cards()`

Template:

- `templates/dashboard/owner_console.html`

Frontend:

- `static/js/owner_console.js`

Style:

- `static/css/owner_platform.css`

## Tool Builder Taxonomy

Status label yang sudah tampil:

- Included by package
- Enabled by bundle
- Optional add-on
- Enterprise only
- Not eligible for this organization type
- Manual override active
- Disabled by subscription status

Eligibility copy yang sudah tampil:

- Single branch internal
- Multi branch internal
- Outsourcing/workforce
- Enterprise-first
- Policy-gated
- Pro+
- Pro Plus / Enterprise
- Requires Live Chat
- Requires Announcement

## Behavior

- Suite `HRIS Pro` ditampilkan sebagai Package baseline.
- `Pro Plus Bundle` ditampilkan sebagai Bundle.
- `HRIS Enterprise` ditampilkan sebagai Package baseline untuk outsourcing/workforce.
- Add-on sensitif seperti Guard Tour, Patroli Ops, AI Analysis, Billing + Contract, SLA Tracking, dan Incident System diberi label Enterprise only.
- Toggle aktif non-suite diberi status dinamis `Manual override active`.
- Tenant non-eligible mendapat status `Not eligible for this organization type` dan perubahan ditolak backend.
- Tenant dengan subscription tidak aktif mendapat status `Disabled by subscription status` dan perubahan ditolak backend.
- Billing + Contract tetap memakai normalisasi legacy yang menyimpan billing dan contract bersama.
- Communication dependency legacy tetap dipertahankan:
  - Incident mengaktifkan Announcement dan Live Chat.
  - Announcement mengaktifkan Live Chat.

## Compatibility

- Endpoint `/api/owner/addons` tidak diubah kontraknya.
- Legacy global/tenant owner add-on tetap dibaca dan disimpan.
- Enterprise auto-enable behavior existing tetap dipertahankan.
- Pro Plus compatibility key `hris_pro_plus` tetap dipakai.
- Refactor ini menjadi eligibility boundary untuk perubahan Owner Tool Builder. Route/module guard tetap memakai Phase 5.

## Tests

Test baru:

- `test_owner_tool_builder_shows_package_bundle_addon_taxonomy`

Coverage:

- Owner Console menampilkan Package baseline.
- Owner Console menampilkan Pro Plus Bundle.
- Owner Console menampilkan Enabled by bundle.
- Owner Console menampilkan Optional add-on.
- Owner Console menampilkan Enterprise only.
- Owner Console menampilkan Policy-gated.
- Tool card punya `data-owner-tool-status`.
- Bundle dan enterprise add-on punya `data-owner-tool-type`.
- Single branch Pro tenant ditolak saat mencoba mengaktifkan enterprise add-on.
- Suspended subscription tenant ditolak saat mencoba mengubah Tool Builder.

## Gate Status

- [x] Package baseline taxonomy tampil.
- [x] Bundle taxonomy tampil.
- [x] Optional add-on taxonomy tampil.
- [x] Enterprise-only add-on taxonomy tampil.
- [x] Manual override active tampil secara dinamis saat toggle aktif.
- [x] Legacy owner add-on tetap dibaca sebagai fallback.
- [x] Tool Builder regression test ditambahkan.
- [x] Eligibility backend hardening untuk Owner Tool Builder.
- [x] Audit event khusus manual override. Implemented in Phase 8 as `OWNER_MANUAL_OVERRIDE_UPDATE`.

## Post Phase 8 Closure

Phase 4 audit dependency is now closed by Phase 8.

Completed follow-up:

- Manual override changes are audit-tracked.
- Tool Builder labels remain aligned to package, bundle, add-on, enterprise-only, and manual override.

Remaining outside Phase 4:

- Full backend eligibility enforcement for non-Tool Builder activation paths.
