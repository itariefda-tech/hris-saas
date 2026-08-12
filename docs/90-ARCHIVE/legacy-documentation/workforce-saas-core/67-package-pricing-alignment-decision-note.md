---
title: "Package Pricing Alignment Decision Note"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package Pricing Alignment Decision Note

## Status

Phase 7 documentation and pricing alignment.

This note aligns product language, onboarding recommendation, Tool Builder taxonomy, dashboard profile, and documentation.

## Product Structure

Package utama:

- `BASIC`
- `HRIS_PRO`
- `HRIS_ENTERPRISE`

Commercial bundle:

- Pro Plus Bundle

Compatibility key:

- `HRIS_PRO_PLUS`

## Final Working Language

| Product Language | Implementation Key | Role |
| --- | --- | --- |
| Basic | `BASIC` | Starter/trial or paid-light package. |
| HRIS Pro | `HRIS_PRO` | Main package for internal single branch company. |
| Pro Plus Bundle | `HRIS_PRO_PLUS` compatibility key and `pro_plus_bundle` recommendation bundle | Multi branch internal extension above HRIS Pro. |
| HRIS Enterprise | `HRIS_ENTERPRISE` | Enterprise package for outsourcing/workforce/security/manpower operations. |

## Organization Mapping

| Organization Type | Recommendation | Experience Profile |
| --- | --- | --- |
| `single_branch` | HRIS Pro | `single_company_pro` |
| `multi_branch` | HRIS Pro + Pro Plus Bundle | `multi_branch_pro_bundle` |
| `outsourcing_workforce` | HRIS Enterprise mandatory | `enterprise_workforce_ops` |

## Add-on Eligibility Baseline

| Capability | Basic | HRIS Pro | Pro Plus Bundle | HRIS Enterprise |
| --- | --- | --- | --- | --- |
| Multi branch | No | Bundle only | Included | Included |
| Branch policy | No | Bundle only | Included | Included |
| API Access | No | Policy-gated | Policy-gated | Eligible |
| Advanced Reporting | No | Limited optional | Optional | Eligible |
| AI Analysis | No | No / pilot only | Policy-gated | Eligible |
| Guard Tour | No | Custom only | Custom / policy-gated | Eligible |
| Patroli Ops | No | Custom only | Custom / policy-gated | Eligible |
| Billing + Contract | No | No | No / custom only | Eligible |
| SLA Tracking | No | No | No / custom only | Eligible |
| Client Organization | No | No | No | Included |
| Project/Site enterprise hierarchy | No | No | No | Included |

## Dashboard UX Alignment

| Profile | Dashboard Behavior |
| --- | --- |
| `starter_basic` | Simple admin menu: employee, attendance, reports, settings. |
| `single_company_pro` | Company HRIS dashboard without Client/Sites/Assignments enterprise workflow. |
| `multi_branch_pro_bundle` | Branch-aware dashboard with Work Locations, without outsourcing Client/Assignment workflow. |
| `enterprise_workforce_ops` | Full enterprise workforce operations dashboard. |

## Tool Builder Alignment

Tool Builder now uses these labels:

- Included by package.
- Enabled by bundle.
- Optional add-on.
- Enterprise only.
- Manual override active.

Future labels for backend eligibility hardening:

- Not eligible for this organization type.
- Disabled by subscription status.

## Pricing Alignment

Pricing copy should show three primary package columns:

- Basic
- HRIS Pro
- HRIS Enterprise

Pro Plus should appear as:

- Bundle / upgrade band above HRIS Pro.
- Not a fourth equal package column in product language.
- Compatibility note can remain internal only.

Pricing numbers, quotas, limits, and payment vendor are still pending product-owner decision.

## Compatibility

- Database and code may continue storing `HRIS_PRO_PLUS`.
- Existing subscription catalog can keep all four keys until optional cutover.
- UI, docs, onboarding, and Tool Builder should prefer "Pro Plus Bundle" language.
- Route/menu behavior should use `experience_profile` rather than package label alone.

## Approval Baseline

- [x] 3 package + Pro Plus Bundle direction.
- [x] Basic as starter/trial or paid-light.
- [x] HRIS Pro for single branch internal.
- [x] Pro Plus Bundle for multi branch internal.
- [x] HRIS Enterprise mandatory for outsourcing/workforce.
- [x] Experience profile included in onboarding recommendation.
- [ ] Final price numbers.
- [ ] Final quotas.
- [ ] Payment vendor.
- [ ] Production billing portal flow.
