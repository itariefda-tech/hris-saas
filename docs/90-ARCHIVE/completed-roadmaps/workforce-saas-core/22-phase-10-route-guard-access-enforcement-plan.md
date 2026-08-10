---
title: "Phase 10 Route Guard & Access Enforcement Plan"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/patrol-ops.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Phase 10 Route Guard & Access Enforcement Plan

## Tujuan

Phase 10 membangun fondasi guard route/API untuk Workforce Operations Enterprise SaaS Platform.

Guard enterprise harus memvalidasi:

- Authentication.
- Tenant context.
- Subscription status.
- Package/module access.
- RBAC permission.
- User scope.
- API key scope untuk request API key.

Scope fase ini additive. Route legacy tidak dirombak besar dan owner toggle lama tetap dianggap manual provisioning mode.

## Route Sensitif Dan Status Guard

| Area | Route/Pattern | Status Saat Ini | Guard Dibutuhkan | Risiko Jika Belum Lengkap | Prioritas |
| --- | --- | --- | --- | --- | --- |
| Platform Owner | `/api/owner/addons`, `/api/owner/login-logo`, `/dashboard/owner` | Sudah role-check platform owner pada sebagian route | Login, platform owner role, audit | Konfigurasi global bisa diubah user non-platform | P0 |
| Tenant operational snapshot | `/api/tenant/operational/snapshot` | Phase 10 guarded foundation | Login, tenant, subscription, module, RBAC | Snapshot lintas tenant atau fitur tanpa subscription | P0 |
| Tenant API platform | `/api/platform/attendance/summary`, `/api/platform/payroll/summary` | Phase 10 guarded foundation | API key aktif, tenant aktif, subscription aktif, API Access module, scope, rate log | API key salah scope mengakses domain lain | P0 |
| Payment webhook | `/api/payment/webhook` | HMAC signature, idempotency | Signature, event idempotency, payload validation | Payment spoofing atau double processing | P0 |
| Client/tenant data API | `/api/clients`, `/api/sites`, `/api/employees` | Role/scope partial | Login, tenant context, user scope, module | User tenant A membaca tenant B | P0 |
| Subscription/API key management | `/settings/subscription/*`, `/client/subscription/*` | Legacy role checks/manual disable | Platform/tenant role, subscription permission, audit | API key lifecycle tanpa authorization granular | P0 |
| Audit/security | Audit logs, role permissions, session/security helpers | Helper foundation ada, UI route belum penuh | RBAC permission, tenant scope, platform support policy | Audit/security data bocor lintas tenant | P0 |
| Billing/contract | `/admin/billing`, `/admin/contract`, `/settings/subscription/update` | Admin role and existing helper checks | Tenant, billing permission, package status | Billing data lintas client/tenant | P1 |
| Payroll/admin | `/admin/payroll`, payroll generation/export | Add-on/role checks legacy | Tenant, module payroll, RBAC, scope | Payroll data sensitif bocor | P1 |
| Employee management | `/admin/employees/*`, `/client/employees/*` | Role/client checks partial | Tenant, module employee, scope | CRUD employee lintas tenant | P1 |
| Attendance correction/manual approval | `/api/attendance/approve`, `/manual_attendance/*` | Approver checks partial | Tenant, permission approve, employee scope | Approval attendance lintas tenant/site | P1 |
| Guard Tour setup | `/api/client/patrol/*`, `/admin/guard-tour` | Client/site checks and add-on legacy | Tenant, Guard Tour module, RBAC, site scope | Route/checkpoint lintas site | P1 |
| Operational intelligence | Snapshot helpers and future dashboard | Helper only before Phase 10 | Tenant, Operational Monitoring module, RBAC | Intelligence lintas tenant | P1 |
| Communication/calendar | `/api/chat/*`, `/api/admin/calendar/*` | Feature checks partial | Tenant, module, scope, permission | Calendar/chat leakage | P2 |

## Guard Helper Foundation

Phase 10 helper target:

- `_require_login(...)`
- `_require_tenant_context(...)`
- `_require_subscription_status(...)`
- `_require_module_access(...)`
- `_require_permission(...)`
- `_require_scope(...)`
- `_require_api_key_scope(...)`

Helper ini harus reusable, ringan, dan tidak menghapus helper lama seperti `_require_api_role(...)`, `_require_platform_owner(...)`, `_require_client_addon(...)`, atau legacy owner toggle.

## Implementasi Prioritas Phase 10

P0 yang dikerjakan dulu:

- Tenant operational snapshot route.
- API key scoped platform endpoints.
- Tenant API key authorization diperluas agar membaca tenant status dan subscription status.
- Regression test untuk module/package/subscription/API scope.

P1/P2 dicatat untuk Phase 11 karena perlu mapping route-by-route agar tidak mematahkan legacy flow.

## Acceptance Criteria

- Employee tidak dapat mengakses route admin/tenant operational.
- Tenant tanpa module tidak dapat mengakses route module.
- Subscription suspended atau trial expired ditolak.
- API key tanpa scope endpoint ditolak dan usage log tetap tercatat.
- API key tenant suspended ditolak dan usage log tetap tercatat.
- Dokumentasi route sensitif dan gap tersedia.
