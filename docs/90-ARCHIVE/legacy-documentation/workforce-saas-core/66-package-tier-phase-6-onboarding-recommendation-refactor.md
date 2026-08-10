---
title: "Package and Tier Refactor Phase 6 Onboarding Recommendation Refactor"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Phase 6 Onboarding Recommendation Refactor

## Scope

Phase 6 dijalankan sebagai refactor additive pada recommendation output. Field legacy seperti `recommended_package`, `allowed_packages`, dan `mandatory_package` tetap dipertahankan.

Tidak dilakukan pada tahap ini:

- Tidak ada database migration.
- Tidak mengubah tabel `tenant_registration_requests`.
- Tidak menghapus `HRIS_PRO_PLUS` sebagai compatibility package key.
- Tidak mengubah rule mandatory Enterprise untuk outsourcing/workforce.

## Implementation

Helper yang diperluas:

- `_package_recommendation_for_org_type(organization_type)`

Field lama yang tetap ada:

- `organization_type`
- `recommended_package`
- `allowed_packages`
- `mandatory_package`
- `reason`

Field baru:

- `recommended_bundle`
- `experience_profile`
- `experience_label`
- `product_language`
- `eligible_addons`

## Recommendation Matrix

| Organization Type | Recommended Package | Recommended Bundle | Experience Profile |
| --- | --- | --- | --- |
| `single_branch` | `HRIS_PRO` | None | `single_company_pro` |
| `multi_branch` | `HRIS_PRO_PLUS` compatibility key | `pro_plus_bundle` | `multi_branch_pro_bundle` |
| `outsourcing_workforce` | `HRIS_ENTERPRISE` | None | `enterprise_workforce_ops` |

## Product Language

### Single Branch

Product direction:

- HRIS Pro untuk single branch internal.

Eligible add-on draft:

- Calendar: optional.
- Payroll: included or optional depending final commercial policy.
- Advanced Reporting: limited optional.
- API Access: policy-gated.

### Multi Branch

Product direction:

- HRIS Pro + Pro Plus Bundle untuk multi branch internal.

Compatibility:

- `recommended_package` tetap `HRIS_PRO_PLUS`.
- `recommended_bundle` menjadi `pro_plus_bundle`.

Eligible add-on draft:

- Pro Plus Bundle: recommended bundle.
- Advanced Reporting: optional.
- API Access: policy-gated.
- AI Analysis: policy-gated.
- Guard Tour: custom policy.

### Outsourcing / Workforce

Product direction:

- HRIS Enterprise untuk outsourcing/workforce operations.

Eligible add-on draft:

- API Access.
- Guard Tour.
- Patroli Ops.
- Advanced Reporting.
- AI Analysis.
- Billing + Contract.
- SLA Tracking.

Operational policy note:

- Attendance dan Payroll adalah fasilitas wajib untuk semua employee.
- Guard Tour dan Patroli Ops adalah fasilitas optional untuk kebutuhan security operations.
- Untuk outsourcing/workforce, tidak semua employee adalah security; contoh non-security meliputi cleaning service dan employee Head Office.
- Karena itu Guard Tour dan Patroli Ops tidak boleh diperlakukan sebagai toggle operasional tenant-wide di Settings Add-ons. Aktivasi operasionalnya berada di Policies per `CLIENT` atau `SITE`, supaya satu tenant outsource bisa memiliki site security yang ON dan site non-security yang OFF.
- Single Branch dan Multi Branch tidak membawa fasilitas Guard Tour/Patroli Ops sebagai bagian default operasionalnya.

## UI Touchpoint

Template updated:

- `templates/dashboard/onboarding_create.html`

Platform onboarding now shows:

- Experience profile.
- Product direction.
- Recommended bundle when available.
- Eligible add-ons when recommendation is shown.
- Tenant request prefill can show recommendation experience profile.

## Tests

Tests updated:

- Single branch recommendation now asserts `single_company_pro`.
- Multi branch recommendation now asserts `pro_plus_bundle` and `multi_branch_pro_bundle`.
- Outsourcing validation now asserts `enterprise_workforce_ops`.
- Tenant request onboarding prefill asserts experience profile is rendered.

## Gate Status

- [x] Recommendation output includes organization type.
- [x] Recommendation output includes recommended package.
- [x] Recommendation output includes recommended bundle.
- [x] Recommendation output includes eligible add-ons.
- [x] Recommendation output includes experience profile.
- [x] Single branch remains HRIS Pro/simple profile.
- [x] Multi branch gets Pro Plus Bundle language while preserving `HRIS_PRO_PLUS`.
- [x] Outsourcing remains Enterprise mandatory.
- [x] Tests updated.

## Post Phase 8 Closure

Phase 6 dependency on later source-of-truth cleanup is now closed by Phase 8 safe compatibility cutover.

Follow-up that was completed after Phase 6:

- Phase 7 aligned documentation and pricing language.
- Phase 8 added `_tenant_product_access_context(tenant_id)`.
- Tenant capability resolution now prefers subscription package/add-on before owner manual override.
- Owner Tool Builder override is audit-tracked as `OWNER_MANUAL_OVERRIDE_UPDATE`.

Remaining outside Phase 6:

- Final pricing numbers.
- Final quotas.
- Full production billing portal flow.
