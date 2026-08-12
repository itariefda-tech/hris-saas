---
title: "Phase 12 Legacy Route Guard Rollout Plan"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Phase 12 Legacy Route Guard Rollout Plan

## Tujuan

Phase 12 memperluas guard foundation Phase 10/11 ke route legacy berisiko tinggi tanpa redesign UI, tanpa PostgreSQL cutover, tanpa payment gateway vendor, dan tanpa refactor besar `app.py`.

## Rollout Plan

| Route family | Status guard saat ini | Guard target | Permission target | Scope target | Risk | Priority | Fallback |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `/api/payroll/*` | Legacy role/tier/add-on + sebagian audit | Login, tenant, subscription, Payroll module, permission, scope, audit | `view_payroll`, `manage_payroll`, `approve_requests` | TENANT, CLIENT, SITE | Critical | P0 | Jika payroll record belum tenant-aware penuh, pertahankan legacy client/site check |
| `/api/attendance/approve`, `/api/attendance/reject` | Legacy admin/approver check | Login, tenant, subscription, Attendance module, approval permission, audit | `approve_requests`, `manage_attendance` | TENANT, SITE | High | P0 | Jika request lama belum punya site, fallback ke employee approver check |
| `/api/attendance/manual` | Legacy admin/manual permission | Login, tenant, subscription, Attendance module, permission, audit | `manage_attendance`, `approve_requests` | TENANT, SELF/SITE | High | P0 | Pertahankan `_approver_can_handle` sebagai compatibility |
| `/api/employees` | Legacy admin/client filter | Login, tenant, subscription, Employee module, permission, scope | `manage_employees`, `manage_employees_view` | TENANT, CLIENT, SITE | High | P0 | Scope detail tetap memakai active assignment legacy |
| `/client/employees/*` | Legacy client dashboard role | Login, tenant, subscription, Employee module, permission, scope, audit | `manage_employees`, split legacy employee permissions | CLIENT, SITE | High | P1 | Dokumentasikan jika belum aman untuk full guard karena form redirect legacy |
| `/api/admin/guard_tour/setup/*` | Legacy admin + owner add-on | Login, tenant, subscription, Guard Tour module, permission, site scope, audit | `manage_guard_tour`, `view_patrol` | TENANT, SITE | High | P0 | Add-on owner check tetap dipertahankan |
| `/api/admin/ai-analysis/summary`, `/api/admin/ai-analysis/run` | Legacy admin + AI feature | Login, tenant, subscription, AI Analysis module, permission, audit | `view_ai_analysis`, `view_audit`, `manage_security` | TENANT | High | P1 | Route AI detail lain tetap dipetakan untuk Phase 13 |
| Admin blueprint tenant config | Legacy admin form routes | Login, tenant, subscription, module, permission, audit | `manage_subscription`, `manage_api_keys`, `manage_settings_*` | TENANT, CLIENT, SITE | High | P1 | Jangan paksa full guard jika redirect/form legacy riskan |
| Subscription/API key management | Legacy owner/client disabled token route | Platform owner/global, tenant owner/local bila aman, permission, audit | `manage_subscription`, `manage_api_keys` | GLOBAL, TENANT | High | P1 | Per-client token legacy tetap disabled |
| Tenant API endpoints | Tenant API key guard Phase 10/11 | API key active, tenant active, subscription active, API Access module, endpoint scope | API scope | TENANT | High | P0 | Usage log tetap dicatat untuk denial |

## Implementation Priority

P0 route yang sudah diubah di Phase 12:

- payroll route family;
- attendance approval/manual correction;
- employee API read;
- Guard Tour setup route/checkpoint/reset;
- AI summary/run;
- sensitive route audit wrapper.

P1/P2 tetap dicatat untuk Phase 13 karena route legacy form dan blueprint membutuhkan rollout lebih hati-hati.
