---
title: "Platform Management Route Mapping"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Platform Management Route Mapping

## Tujuan

Dokumen ini memetakan route sensitif untuk Workforce Operations Enterprise SaaS Platform. Mapping ini adalah working route guard map Phase 11, bukan klaim semua route sudah selesai guarded penuh.

## Route Mapping

| Route / Area | Current guard | Required guard | Required role | Required module | Required scope | Risk | Priority |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `/api/owner/addons` | Owner role legacy | Login, platform role | Platform Owner/Operator | Platform management | platform | High | P0 |
| `/dashboard/owner` | Owner role legacy | Login, platform role | Platform Owner/Operator | Platform management | platform | High | P0 |
| `/api/payment/webhook` | HMAC foundation | Signature, idempotency, tenant/subscription reconciliation | Payment system | Billing | payment:webhook | High | P0 |
| `/api/platform/attendance/summary` | API key scope + tenant mismatch denial | API key active, tenant active, subscription active, API Access, attendance scope | Tenant API key | API Access | attendance, tenant | High | P0 |
| `/api/platform/payroll/summary` | API key scope + tenant mismatch denial | API key active, tenant active, subscription active, API Access, payroll scope | Tenant API key | API Access | payroll, tenant | Critical | P0 |
| `/api/tenant/operational/snapshot` | Login, tenant, subscription, module, permission | Same plus rate/usage policy | Tenant Admin/Client Admin | Operational Monitoring | tenant | High | P0 |
| `/api/clients` | Login, role, tenant-scoped result | Login, tenant, subscription, Employee/Client module, permission | Tenant/Admin/Client Admin | Client Organization or Employee Management | tenant/client | High | P0 |
| `/api/sites` | Login, role, tenant/client/site-scoped result | Login, tenant, subscription, Project/Site module, permission | Tenant/Admin/Client/Branch Admin | Project/Site Hierarchy | tenant/client/site | High | P0 |
| `/api/payroll/generate` | Admin/client role legacy | Login, tenant, subscription, Payroll module, `view_payroll`, scope | Payroll Admin/Tenant Admin | Payroll | tenant/client/site | Critical | P1 |
| `/api/payroll/list` | Admin/client role legacy | Login, tenant, subscription, Payroll module, `view_payroll`, scope | Payroll Admin/Tenant Admin | Payroll | tenant/client/site | Critical | P1 |
| `/api/payroll/<id>/approve` | Admin/client role legacy | Login, tenant, subscription, Payroll module, approval permission | Payroll Admin/Tenant Owner | Payroll | tenant/client/site | Critical | P1 |
| `/api/attendance/approve` | Admin/client role legacy | Login, tenant, subscription, Attendance module, `approve_requests`, scope | HR/Admin/Supervisor | Attendance | tenant/site | High | P1 |
| `/api/attendance/reject` | Admin/client role legacy | Login, tenant, subscription, Attendance module, `approve_requests`, scope | HR/Admin/Supervisor | Attendance | tenant/site | High | P1 |
| `/api/attendance/manual` | Login legacy | Login, tenant, subscription, Attendance module, scope | Employee/Admin | Attendance | tenant/site/self | High | P1 |
| `/api/employees` | Role legacy | Login, tenant, subscription, Employee module, permission, scope | HR/Admin/Client Admin | Employee Management | tenant/client/site | High | P1 |
| `/client/employees/create` | Client/admin legacy | Login, tenant, subscription, Employee module, permission, scope | HR/Admin/Client Admin | Employee Management | client/site | High | P1 |
| `/client/employees/<id>/update` | Client/admin legacy | Login, tenant, subscription, Employee module, permission, scope | HR/Admin/Client Admin | Employee Management | client/site | High | P1 |
| `/client/employees/delete` | Client/admin legacy | Login, tenant, subscription, Employee module, permission, scope | HR/Admin/Client Admin | Employee Management | client/site | High | P1 |
| `/api/admin/guard_tour/setup/route` | Admin/client role legacy | Login, tenant, subscription, Guard Tour module, `view_patrol`, scope | Tenant Admin/Site Supervisor | Guard Tour | tenant/site | High | P1 |
| `/api/client/patrol/checkpoints/create` | Client role legacy | Login, tenant, subscription, Guard Tour module, scope | Client Admin/Site Supervisor | Guard Tour | client/site | High | P1 |
| `/api/admin/ai-analysis/*` | Admin permission feature | Login, tenant, subscription, AI Analysis/Operational module, `view_ai_analysis`, scope | Tenant Admin/Analyst | AI Analysis | tenant/client/site | High | P1 |
| `/api/report/*` | Admin/client legacy | Login, tenant, subscription, Reporting module, permission, scope | Tenant Admin/Client Admin | Basic/Advanced Reporting | tenant/client/site | Medium | P2 |
| `/api/admin/notifications/*` | Login/role legacy | Login, tenant, subscription, module context | Tenant Admin/User | Communication | tenant/user | Medium | P2 |
| `/admin/clients/*` blueprint | Admin role legacy | Login, tenant/platform boundary, subscription, module, permission | Platform/Tenant Admin | Client Organization | tenant/client | High | P1 |
| `/admin/settings/subscription/*` blueprint | Admin role legacy | Login, tenant, subscription/billing module, permission | Tenant Owner/Admin | Billing/API Access | tenant | High | P1 |
| `/admin/manual_attendance/*` blueprint | Admin role legacy | Login, tenant, subscription, Attendance module, approval permission | HR/Admin/Supervisor | Attendance | tenant/site | High | P1 |

## Status Phase 11

Routes with concrete Phase 11 enforcement:

- `/api/clients` now returns tenant-scoped clients for non-platform users.
- `/api/sites` now returns tenant-scoped and site-scoped sites for non-platform users.
- `/api/platform/attendance/summary` rejects API key requests for another tenant.
- `/api/platform/payroll/summary` rejects API key requests for another tenant.
- `/api/tenant/operational/snapshot` remains guarded by Phase 10 helpers and validates package/module downgrade behavior.

## Gap Rollout

Sebelum Phase 12, payroll, attendance approval, employee CRUD, guard tour setup, admin blueprint, and security/audit route families masih membutuhkan helper rollout penuh. Phase 12 sudah menutup sebagian P0/P1 dan gap tersisa dicatat di bawah.

## Phase 12 Update

Route yang sudah mendapat rollout guard tambahan:

- `/api/payroll/generate`, `/api/payroll/list`, `/api/payroll/profile`, `/api/payroll/latest-input`, `/api/payroll/<id>`, `/api/payroll/<id>/update`, `/api/payroll/<id>/approve`
- `/api/attendance/manual`, `/api/attendance/approve`, `/api/attendance/reject`
- `/api/employees`
- `/api/admin/guard_tour/setup/route`, `/api/admin/guard_tour/setup/checkpoints/create`, `/api/admin/guard_tour/setup/routes/reset`
- `/api/admin/ai-analysis/summary`, `/api/admin/ai-analysis/recalculate`, `/api/admin/ai-analysis/run`

Route family yang tetap menjadi gap Phase 13:

- employee CRUD form legacy `/client/employees/*`;
- admin blueprint tenant configuration;
- subscription/API key management production flow;
- AI analysis detail/export/case route family;
- report/export route family;
- strict branch/project validation pada data legacy yang belum lengkap.

## Phase 13 Update

Route yang sudah mendapat hardening tambahan:

- `/client/employees/create`, `/client/employees/<id>/update`, `/client/employees/delete`
- `/dashboard/admin/employees/create`, `/dashboard/admin/employees/<id>/update`, `/dashboard/admin/employees/<id>/delete`
- `/dashboard/admin/settings/subscription/update`
- `/dashboard/admin/settings/subscription/<client_id>/api-access/token`
- `/dashboard/admin/settings/subscription/<client_id>/api-access/token/<token_id>/revoke`
- `/api/report/export`, `/api/report/schedule`, `/api/report/custom`
- `/api/admin/ai-analysis/history`, `/config`, `/cases`, `/employee/<id>`, `/client/<id>`, `/location/<id>`, `/audit-detail`, `/export`

Gap Phase 14:

- Full admin blueprint conversion untuk calendar/task/policy/assignment/communication/settings.
- Production subscription/API key management dan API key rotation.
- Project strict validation penuh.
- Support access workflow.

## Phase 14 Update

Route governance diperluas sebagai foundation:

| Route / Area | Phase 14 required permission | Module | Scope |
| --- | --- | --- | --- |
| `/dashboard/admin/settings/roles/update` | `manage_roles` | Security Center | tenant |
| `/dashboard/admin/settings/communication/update` | `manage_communication` | Communication | tenant/site |
| `/dashboard/admin/calendar/*` mutation | `manage_schedule` | Scheduling | tenant/site |
| `/dashboard/admin/assignments/*` mutation | `manage_project` | Workforce Assignment | tenant/client/site |
| `/dashboard/admin/policies/*` mutation | `manage_security` | Security Center | tenant/client/site |
| `/dashboard/admin/settings/subscription/update` | `manage_subscription` | Subscription Management | tenant |
| `/dashboard/admin/settings/subscription/*/api-access/token*` | `manage_api_keys` | API Access | tenant/client |
| `/api/report/export`, `/api/report/schedule`, AI export | `export_reports` | Advanced Reporting/AI Analysis | tenant/client/site |

Support impersonation remains helper-only in Phase 14: no UI route is opened, but any future route must call support policy, tenant scope, expiration, and audit helpers.
