---
title: "Package Tier Phase 8 Optional Cutover"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package Tier Phase 8 Optional Cutover

## Status

Safe compatibility cutover baseline.

Phase 8 belum menghapus legacy owner toggle. Phase ini memindahkan pembacaan capability tenant ke resolver yang lebih jelas:

```txt
Subscription Package
-> Subscription Add-ons
-> Owner Manual Override
-> Effective Add-ons
```

## Cutover Decision

- Subscription package, bundle, dan subscription add-on menjadi source of truth utama untuk tenant yang sudah memiliki subscription.
- Owner Console global/toggle lama tetap dipertahankan sebagai manual override.
- Manual override tetap boleh memengaruhi effective add-ons, tetapi sekarang tercatat sebagai override terpisah.
- Data legacy `global_addons` tidak dihapus.

## Implementation Baseline

Helper baru:

- `_subscription_package_owner_addons(package_key)`
- `_tenant_product_access_context(tenant_id)`

Behavior baru:

- `_global_addons()` untuk tenant bersubscription memakai `_tenant_product_access_context()`.
- Tenant tanpa subscription tetap memakai owner console setting lama.
- Platform owner/global context tetap memakai owner console setting lama.
- Setter Owner Tool Builder menyimpan pilihan owner secara eksplisit/raw, sedangkan getter tetap mengembalikan normalized add-ons untuk compatibility.
- API `/api/owner/addons` mengembalikan `product_access_context`.
- Perubahan add-on melalui Owner Tool Builder dicatat sebagai `OWNER_MANUAL_OVERRIDE_UPDATE`.

## Product Access Context

Field utama:

- `source_of_truth`
- `has_subscription`
- `package_key`
- `package_baseline`
- `subscription_addons`
- `manual_overrides`
- `manual_override_active`
- `effective_addons`
- `access_allowed`

Source of truth values:

- `subscription_package_bundle_addon`
- `owner_tenant_manual_override`
- `owner_global_manual_override`

## Rollback Plan

Rollback paling aman:

1. Kembalikan `_global_addons()` agar langsung membaca `_owner_console_addons(tenant_id)`.
2. Biarkan `_tenant_product_access_context()` tetap ada sebagai observability helper jika tidak mengganggu.
3. Jika response API perlu disederhanakan, hapus `product_access_context` dari payload `/api/owner/addons`.
4. Audit event `OWNER_MANUAL_OVERRIDE_UPDATE` tidak perlu dihapus dari database karena bersifat historis.

Rollback tidak membutuhkan migrasi data karena Phase 8 tidak menghapus atau mengubah data legacy.

## Risk Handling

- Legacy owner toggle konflik dengan subscription: ditandai sebagai `manual_override_active`.
- Tenant belum punya subscription: tetap memakai owner manual override lama.
- Product owner belum menyetujui full cutover: compatibility key dan data lama tetap dipertahankan.
- Route guard tetap memakai experience profile yang sudah dipasang pada Phase 5.

## Test Coverage

- Product access context memprioritaskan subscription package/add-on.
- Manual override tetap masuk ke effective add-ons.
- `_global_addons()` dalam request tenant memakai resolver baru.

## Pending Before Full Cutover

- Product owner menyetujui final cutover.
- Legacy owner toggle dipisahkan UI-nya sebagai override eksplisit, bukan package selector utama.
- Test matrix lengkap dijalankan untuk semua package/profile/add-on.
- Semua route sensitif diverifikasi memakai module/profile guard.
