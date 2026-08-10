---
title: "Package and Tier Refactor Phase 0 Audit Record"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Package and Tier Refactor Phase 0 Audit Record

## Scope

Phase 0 dijalankan sebagai audit-only. Tidak ada perubahan route, database, UI behavior, helper backend, atau test expectation.

Tujuan audit:

- Memetakan package subscription existing.
- Memetakan add-on dan Owner Console Tool Builder existing.
- Memetakan menu dashboard yang menjadi sumber kerancuan single branch.
- Memetakan guard/helper yang masih bergantung pada owner/global add-on.
- Memetakan test yang relevan untuk regression sebelum phase berikutnya.

## Package Existing

Konstanta package tenant-level tersedia di `app.py`:

| Package | Status Existing | Catatan Audit |
| --- | --- | --- |
| `BASIC` | Subscription package aktif | Berisi module dasar, tetapi masih punya `workforce_assignment` dan audit/reporting foundation. |
| `HRIS_PRO` | Subscription package aktif | Direkomendasikan untuk `single_branch`. Sudah membawa payroll, communication, scheduling, operational monitoring, dan workforce assignment. |
| `HRIS_PRO_PLUS` | Subscription package aktif | Direkomendasikan untuk `multi_branch`. Menambah multi branch, branch policy, project/site hierarchy, advanced RBAC. |
| `HRIS_ENTERPRISE` | Subscription package aktif | Wajib untuk `outsourcing_workforce`. Menambah client organization, subscription/security/audit center, dan hierarchy enterprise. |

Temuan:

- `HRIS_PRO_PLUS` saat ini benar-benar package di code, bukan sekadar bundle.
- Roadmap Phase 1 perlu memutuskan apakah Pro Plus tetap package atau menjadi product-language bundle di atas Pro.
- `BASIC` dan `HRIS_PRO` sama-sama masih memiliki `workforce_assignment`, sehingga masking UX perlu dilakukan di menu/dashboard, bukan dengan menghapus backend relation.

## Package vs Module Matrix Existing

| Module | Basic | HRIS Pro | Pro Plus Bundle / legacy HRIS Pro Plus | HRIS Enterprise |
| --- | --- | --- | --- | --- |
| `attendance` | Yes | Yes | Yes | Yes |
| `employee_management` | Yes | Yes | Yes | Yes |
| `basic_reporting` | Yes | Yes | Yes | Yes |
| `reporting` | Yes | Yes | Yes | Yes |
| `audit_logging` | Yes | Yes | Yes | Yes |
| `workforce_assignment` | Yes | Yes | Yes | Yes |
| `leave` | No | Yes | Yes | Yes |
| `payroll` | No | Yes | Yes | Yes |
| `operational_monitoring` | No | Yes | Yes | Yes |
| `communication` | No | Yes | Yes | Yes |
| `scheduling` | No | Yes | Yes | Yes |
| `multi_branch` | No | No | Yes | Yes |
| `branch_policy` | No | No | Yes | Yes |
| `project_site_hierarchy` | No | No | Yes | Yes |
| `advanced_rbac` | No | No | Yes | Yes |
| `client_organization` | No | No | No | Yes |
| `subscription_management` | No | No | No | Yes |
| `security_center` | No | No | No | Yes |
| `audit_center` | No | No | No | Yes |

Audit note:

- The largest UX mismatch is not only package entitlement. It is that the admin dashboard exposes enterprise-shaped menus through permissions even when the tenant is single branch.
- `workforce_assignment` is package-included from Basic upward, so Phase 3 must distinguish backend assignment from user-facing Assignment menu.

## Subscription Add-on vs Module Matrix Existing

`SUBSCRIPTION_ADDON_MODULES` maps only four add-ons into tenant modules:

| Add-on | Module Enabled |
| --- | --- |
| `patrol` | `guard_tour` |
| `api_access` | `api_access` |
| `reporting_advanced` | `advanced_reporting` |
| `ai` | `ai_analysis` |

Audit note:

- Subscription add-on module mapping is narrower than Owner Console Tool Builder add-ons.
- Owner Tool Builder has additional global/manual add-ons like Patrol Ops, Calendar, Payroll, Employee Dashboard V2, Billing, Contract, SLA, and Communication.

## Owner Console Tool Builder Existing

Owner Console addon cards are defined in `dashboard_owner()` and include:

| Group | Add-ons |
| --- | --- |
| Suite | HRIS Enterprise, HRIS Pro, legacy HRIS Pro Plus |
| Operations | Guard Tour, Patroli Ops, Calendar, SLA Tracking |
| Analytics | Reporting Advanced, AI Analysis |
| Experience | Dashboard Employee V2 |
| Integration | API Access |
| Finance | Payroll, Billing + Contract |
| Communication | Live Chat, Announcement, Incident System |

Normalization behavior:

- `enterprise_tier` mode auto-enables most non-suite add-ons.
- `hris_pro` mode disables enterprise auto-enabled add-ons.
- `hris_pro_plus` mode is inferred if advanced add-ons are active without explicit suite mode.
- Billing and Contract are normalized together.
- Incident auto-enables Announcement and Live Chat.
- Announcement auto-enables Live Chat.

Audit note:

- Tool Builder is already more powerful than subscription package mapping.
- Phase 4 must not treat Tool Builder as simple toggle UI.
- Tool Builder should become package/bundle/add-on/manual override control center.

## Organization Recommendation Existing

Onboarding recommendation helper:

| Organization Type | Existing Recommendation | Existing Allowed Packages |
| --- | --- | --- |
| `single_branch` | `HRIS_PRO` | `HRIS_PRO`, `HRIS_PRO_PLUS`, `HRIS_ENTERPRISE` |
| `multi_branch` | `HRIS_PRO_PLUS` | `HRIS_PRO_PLUS`, `HRIS_ENTERPRISE` |
| `outsourcing_workforce` | `HRIS_ENTERPRISE` | `HRIS_ENTERPRISE` only |

Audit note:

- Existing recommendation already encodes the product direction.
- The mismatch happens after onboarding, because dashboard/menu experience does not yet simplify by organization type.
- Phase 6 should extend recommendation output to include `experience_profile`, recommended bundle, and eligible add-ons.

## Admin Dashboard Menu Existing

Admin sidebar currently shows menu by permission/role, not by package/organization experience profile.

Relevant menu items:

| Menu | Current Gate Source | Audit Note |
| --- | --- | --- |
| Dashboard | `view_overview` | Safe core menu. |
| Client | `manage_clients_view` | Should be hidden/masked for single branch. |
| Sites | `manage_sites` | Should be relabeled/masked as Work Location for single branch if needed. |
| Employee | `manage_employees_view` | Core menu. |
| Assignments | `manage_assignments` | Should not be top-level for single branch. |
| Calendar | `view_calendar` | Add-on/global calendar related. |
| Policies | `manage_policies` | Could remain for HR policy/attendance policy. |
| Barcode | Always visible | Needs later review for Basic/Pro relevance. |
| Attendance | `view_attendance` | Core menu. |
| Approval | `approve_requests` | Pro+ operational menu. |
| Communication | role-based | Add-on/module dependent in future. |
| AI Analysis | `view_ai_analysis` | Add-on/module dependent. |
| Reports | `view_reports` | Core/basic vs advanced split needed. |
| Guard Tour | `view_patrol` | Add-on/module dependent. |
| Patroli Ops | `view_patrol_ops` | Add-on/global helper dependent. |
| Billing | `view_billing` | Enterprise/add-on dependent. |
| Contract | `view_contract` | Enterprise/add-on dependent. |
| Payroll | `view_payroll` | Pro+ core. |
| Settings | role-based | Core admin menu, but sub-tabs should be masked later. |

Audit note:

- This menu is the visible source of the single-branch inconsistency.
- Phase 3 should add experience-profile menu masking without deleting routes.

## Tenant Console Existing

Tenant admin console currently shows:

- Overview
- Modules
- API Keys
- Security
- Admin Dashboard link

Overview cards include:

- Organization
- Subscription
- Branches
- Sites
- Employees
- Attendance records
- Payroll records
- Active API keys

Audit note:

- Tenant console already exposes Branches/Sites/API even if tenant is single branch.
- Phase 3 should mask or relabel cards for `single_company_pro`.

## Owner Platform Existing

Owner Platform nav includes:

- Overview
- Setup
- Tenants
- Tenant Requests
- Onboarding
- API Keys
- Security

Audit note:

- Platform owner UI is platform-scoped and does not need single-branch masking.
- It should remain as operational control plane.

## Guard and Helper Existing

Relevant guard/helper sources:

| Helper / Pattern | Current Behavior |
| --- | --- |
| `_tenant_module_enabled` | Checks effective `tenant_modules`. |
| `_require_module_access` / enterprise route guards | Used by several high-risk routes. |
| `_admin_enterprise_addon_enabled` | Requires admin role and enterprise user tier, then checks global add-on behavior. |
| `_require_admin_enterprise_addon` | Returns enterprise add-on required response. |
| `_require_client_addon` | Currently delegates to global `has_addon(None, feature)`. |
| `_client_feature_enabled` | Currently delegates to global `has_addon(None, feature)`. |
| `_patrol_ops_admin_enabled` | Allows Patrol Ops for Pro if add-on active, or Enterprise conditions. |
| `_calendar_feature_enabled` | Calendar active if global Calendar add-on or enterprise add-on helper passes. |
| `_ai_analysis_feature_enabled` | AI active if global AI add-on active. |

Audit note:

- There is still a mixed source of truth: subscription modules, global owner add-ons, and role/tier checks.
- Phase 5 must tighten route guards gradually and not rely only on menu masking.

## Test Surface Existing

Relevant test files:

| Test File | Relevant Coverage |
| --- | --- |
| `tests/test_api_access_feature.py` | Owner console login, owner settings/addons, API access add-on behavior, owner display settings. |
| `tests/test_theme_owner_settings.py` | Owner suite modes, tenant filter isolation, extra theme behavior, owner add-on behavior. |
| `tests/test_workforce_saas_phase2_3_baseline.py` | Package/subscription/module foundation, onboarding recommendations, platform owner access, tenant isolation, SaaS lifecycle. |
| `tests/test_employee_dashboard_v2.py` | Employee enterprise dashboard/add-on gating. |
| `tests/test_operational_communication.py` | Communication dependencies and owner communication add-ons. |
| `tests/test_phase15_billing_contract.py` | Billing/contract add-on behavior and owner-only model. |

Audit note:

- Phase 2 should add dedicated profile resolver tests before UI masking.
- Phase 3 should add menu visibility smoke tests.
- Phase 4 should add Tool Builder status/eligibility tests.

## Phase 0 Findings

- [x] Package matrix exists but does not yet solve UX simplification.
- [x] `HRIS_PRO_PLUS` is currently implemented as subscription package, not bundle.
- [x] Owner Tool Builder already behaves like a bundle/provisioning engine.
- [x] Single branch recommendation is correct at package level, but dashboard menu still remains enterprise-shaped.
- [x] Admin menu gating is permission-based, not organization-experience-based.
- [x] Tenant console exposes branch/site/API cards regardless of single-branch UX needs.
- [x] Route/helper access is mixed across tenant modules, global owner add-ons, user tier, and role permissions.

## Phase 0 Gate Status

- [x] No route changes were made.
- [x] No database changes were made.
- [x] No UI behavior changes were made as part of this audit.
- [x] Audit record created.

## Recommended Next Step

Proceed to Phase 1: Product Decision Options.

Decision required before implementation:

- [ ] Keep `HRIS_PRO_PLUS` as package.
- [ ] Or treat `HRIS_PRO_PLUS` as product bundle while preserving DB compatibility.
- [ ] Define Basic as trial-only or paid-light.
- [ ] Define Pro add-on eligibility.
- [ ] Define Enterprise-only add-ons.
