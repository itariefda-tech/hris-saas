---
title: "Phase 13 Legacy Form Admin Blueprint Hardening Plan"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Phase 13 Legacy Form Admin Blueprint Hardening Plan

## Tujuan

Phase 13 mengamankan legacy form dan admin blueprint route yang masih gap setelah Phase 12. Scope tetap hardening foundation: tidak ada UI besar, PostgreSQL cutover, vendor payment gateway, microservice, atau refactor total `app.py`.

## Route Hardening Matrix

| Route / family | Status sebelum Phase 13 | Guard target | Permission target | Scope target | Risk | Priority |
| --- | --- | --- | --- | --- | --- | --- |
| `/client/employees/create` | Client admin legacy | Login, tenant, subscription, Employee module, strict site scope, audit | `manage_employees`, `manage_employees_add` | CLIENT, SITE | High | P0 |
| `/client/employees/<id>/update` | Client admin legacy + site check | Login, tenant, subscription, Employee module, strict site scope, audit | `manage_employees`, `manage_employees_actions` | CLIENT, SITE | High | P0 |
| `/client/employees/delete` | Client admin legacy + site check | Login, tenant, subscription, Employee module, strict site scope, audit | `manage_employees`, `manage_employees_actions` | CLIENT, SITE | Critical | P0 |
| `/dashboard/admin/employees/create` | HR superadmin legacy | Login, tenant-compatible guard, Employee module where tenant-aware, audit | `manage_employees`, `manage_employees_add` | TENANT | High | P0 |
| `/dashboard/admin/employees/<id>/update` | HR superadmin legacy | Login, tenant-compatible guard, Employee module where tenant-aware, audit | `manage_employees`, `manage_employees_actions` | TENANT | High | P0 |
| `/dashboard/admin/employees/<id>/delete` | HR superadmin legacy | Login, tenant-compatible guard, Employee module where tenant-aware, audit | `manage_employees`, `manage_employees_actions` | TENANT | Critical | P0 |
| `/dashboard/admin/settings/subscription/update` | Disabled legacy subscription action | Login, admin blueprint guard, audit blocked action | `manage_subscription`, `manage_api_keys` | TENANT/GLOBAL | Medium | P1 |
| `/dashboard/admin/settings/subscription/<client_id>/api-access/token` | Disabled legacy API key action | Login, admin blueprint guard, audit blocked action | `manage_api_keys` | CLIENT/TENANT | High | P1 |
| `/dashboard/admin/settings/subscription/<client_id>/api-access/token/<token_id>/revoke` | Disabled legacy API key action | Login, admin blueprint guard, audit blocked action | `manage_api_keys` | CLIENT/TENANT | High | P1 |
| `/api/report/export` | Advanced reporting add-on check | Login, tenant, subscription, Advanced Reporting module, permission, audit | `export_reports`, `view_reports` | TENANT, CLIENT, SITE | High | P0 |
| `/api/report/schedule` | Advanced reporting add-on check | Login, tenant, subscription, Advanced Reporting module, permission, audit | `export_reports`, `view_reports` | TENANT, CLIENT, SITE | Medium | P1 |
| `/api/report/custom` | Advanced reporting add-on check | Login, tenant, subscription, Advanced Reporting module, permission | `view_reports` | TENANT, CLIENT, SITE | Medium | P1 |
| `/api/admin/ai-analysis/history` | AI add-on check | Login, tenant, subscription, AI module, permission, audit | `view_ai_analysis` | TENANT | Medium | P1 |
| `/api/admin/ai-analysis/config` | AI add-on check | Login, tenant, subscription, AI module, permission, audit | `view_ai_analysis`, `manage_security` | TENANT | High | P1 |
| `/api/admin/ai-analysis/cases` | AI add-on check | Login, tenant, subscription, AI module, permission, audit | `view_ai_analysis` | TENANT | High | P1 |
| `/api/admin/ai-analysis/employee/<id>` | AI add-on check + audit log | Login, tenant, subscription, AI module, permission, audit | `view_ai_analysis` | TENANT, SELF/admin | High | P1 |
| `/api/admin/ai-analysis/client/<id>` | AI add-on check | Login, tenant, subscription, AI module, strict client scope, audit | `view_ai_analysis` | CLIENT | High | P1 |
| `/api/admin/ai-analysis/location/<id>` | AI add-on check | Login, tenant, subscription, AI module, strict site scope, audit | `view_ai_analysis` | SITE | High | P1 |
| `/api/admin/ai-analysis/export` | AI add-on check + audit log | Login, tenant, subscription, AI module, export permission, audit | `view_ai_analysis`, `export_reports` | TENANT, CLIENT, SITE | High | P0 |

## Remaining Mapping

Admin blueprint calendar/task/policy/assignment routes still use legacy route checks plus existing audit logs. Full conversion to enterprise route guard remains Phase 14 candidate because those routes mix form redirect behavior, old permission keys, and compatibility UI.
