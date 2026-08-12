---
title: "Enterprise Permission Matrix"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Enterprise Permission Matrix

Status: Phase 14 final additive foundation.

## Permission Legend

| Code | Meaning |
| --- | --- |
| V | View |
| M | Manage |
| A | Approve |
| E | Export |
| S | Security/admin |
| API | API administration/access |
| - | Not allowed by default |

## Module Matrix

| Role | employee_management | attendance | payroll | reporting | advanced_reporting | ai_analysis | guard_tour | api_access | subscription_management | security_center | audit_center | communication | scheduling |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| platform_owner | S | S | S | V,E | V,E | V | S | API,S | M,S | S | V,M | S | S |
| platform_operator | V | V | V | V | V | V | V | V | V | S | V | V | V |
| billing_operator | - | - | V | V,E | - | - | - | - | M | - | V | - | - |
| support_operator | V | V | V | V | V | V | V | - | V | S | V | V | V |
| tenant_owner | V,M | V,M,A | V,M,A | V,E | V,E | V | V,M | API,M | M | S | V,M | M | M |
| tenant_admin | V,M | V,M,A | V | V,E | V,E | V | V,M | API | V | S | V | M | M |
| branch_admin | V,M | V,M,A | V | V | V,E | V | V,M | - | - | - | V | M | M |
| client_admin | V,M | V,M,A | V | V | V,E | V | V,M | - | - | - | V | M | M |
| HR_admin | V,M | V,M,A | V | V,E | V,E | V | V | - | - | - | V | M | M |
| payroll_admin | V | V | V,M,A | V,E | V,E | - | - | - | - | - | V | - | - |
| site_supervisor | V | V,M,A | - | V | - | V | V,M | - | - | - | - | M | M |
| employee | V self | V self | V self if enabled | V self | - | - | V self | - | - | - | - | V self | V self |

## Runtime Permission Keys

| Permission | Primary module | Purpose |
| --- | --- | --- |
| `view_payroll` | payroll | Payroll visibility. |
| `manage_payroll` | payroll | Payroll mutation and generation. |
| `approve_requests` | attendance/payroll | Approval action for attendance, leave, and payroll where applicable. |
| `manage_attendance` | attendance | Attendance correction/manual action. |
| `manage_employees` | employee_management | Enterprise employee administration. |
| `manage_guard_tour` | guard_tour | Guard Tour setup and mutation. |
| `view_ai_analysis` | ai_analysis | AI insight visibility. |
| `view_audit` | audit_center | Audit visibility. |
| `manage_security` | security_center | Security policy/configuration mutation. |
| `manage_subscription` | subscription_management | Subscription administration. |
| `manage_api_keys` | api_access | API key create/rotate/revoke governance. |
| `export_reports` | reporting/advanced_reporting | Export route access. |
| `view_reports` | reporting | Report visibility. |
| `manage_branch` | employee_management | Branch administration boundary. |
| `manage_project` | workforce_assignment | Project/assignment administration boundary. |
| `manage_site` | scheduling/attendance | Site administration boundary. |
| `manage_roles` | security_center | Role and permission administration. |
| `impersonate_support_access` | security_center | Time-limited support impersonation request. |
| `manage_audit_center` | audit_center | Audit center administration. |
| `manage_communication` | communication | Communication administration. |
| `manage_schedule` | scheduling | Calendar, task, and schedule mutation. |

## Role Notes

| Role | View permission | Manage permission | Approve permission | Export permission | Security permission | API permission |
| --- | --- | --- | --- | --- | --- | --- |
| platform_owner | Platform-wide metadata | Global package/module/settings | No tenant business approval by default | Metadata export only | Full platform security | Manage platform API policy |
| platform_operator | Platform operations visibility | Limited operational configuration | - | - | Operational security tasks | View API status |
| billing_operator | Billing/subscription visibility | Billing/subscription workflow | - | Invoice/report export | Audit billing actions | - |
| support_operator | Tenant support visibility when approved | No destructive tenant action | - | No payroll/export by default | Time-limited support access | No API key action |
| tenant_owner | Tenant-wide visibility | Tenant config, role policy, modules | Tenant approvals | Tenant report export | Tenant security center | Tenant API key ownership |
| tenant_admin | Tenant operations visibility | Tenant operations/admin | Attendance/HR approval | Report export if granted | Tenant security operation | Tenant API key operation if granted |
| branch_admin | Branch/project visibility | Branch/project/site users | Branch/site approval | Scoped export | No global security | - |
| client_admin | Client/site visibility | Client employee/site operations | Client/site approval | Scoped export | No global security | - |
| HR_admin | HR and attendance visibility | Employee/HR operations | HR approvals | HR reports | Limited HR security | - |
| payroll_admin | Payroll visibility | Payroll process | Payroll approval | Payroll/report export | No security center | - |
| site_supervisor | Site visibility | Site operations | Site approval | No export by default | - | - |
| employee | Self-service visibility | Self-service requests only | - | - | - | - |
