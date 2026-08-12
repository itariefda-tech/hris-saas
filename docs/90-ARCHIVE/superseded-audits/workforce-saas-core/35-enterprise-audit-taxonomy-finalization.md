---
title: "Enterprise Audit Taxonomy Finalization"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Enterprise Audit Taxonomy Finalization

## Taxonomy

| event_name | Actor | target_resource | Severity | tenant_id wajib | before_state | after_state | Privacy note |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `employee_create` | Tenant/Admin/Client Admin | Employee email/id | High | Yes for tenant-aware route | Optional | Yes | Avoid storing sensitive documents in audit detail |
| `employee_update` | Tenant/Admin/Client Admin | Employee email/id | High | Yes for tenant-aware route | Yes | Yes | Mask payroll/private fields where not needed |
| `employee_delete` | Tenant/Admin/Client Admin | Employee email/id | Critical | Yes for tenant-aware route | Yes | Optional | Soft-delete detail only; avoid document payload |
| `employee_archive_upload` | HR/Admin | Employee archive/document | High | Yes | Optional | Metadata only | Store file metadata, not file body |
| `payroll_access` | Payroll/Admin | Payroll record/list | High | Yes | No | Optional | Payroll amount details should be minimized |
| `payroll_update` | Payroll/Admin | Payroll record | Critical | Yes | Yes | Yes | Payroll monetary values are sensitive |
| `payroll_approve` | Payroll/Admin | Payroll record | Critical | Yes | Yes | Yes | Approval event should include approver and period |
| `attendance_approval` | HR/Admin/Supervisor | Manual attendance request | High | Yes | Optional | Yes | Attendance location evidence should be minimized |
| `attendance_correction` | HR/Admin/Supervisor | Attendance/manual request | High | Yes | Optional | Yes | Correction reason may contain personal data |
| `guard_tour_setup_change` | Tenant/Admin/Supervisor | Route/checkpoint/site | High | Yes | Optional | Yes | Avoid exposing GPS beyond required fields |
| `subscription_change` | Platform/Tenant Owner | Subscription/package | High | Yes if tenant-local | Yes | Yes | Commercial terms may be confidential |
| `module_access_change` | Platform/Tenant Owner | Tenant module | High | Yes | Yes | Yes | Keep package decision traceable |
| `api_key_create` | Platform/Tenant Owner | API key metadata | Critical | Yes | No | Metadata only | Never store plaintext key after creation |
| `api_key_rotate` | Platform/Tenant Owner | API key metadata | Critical | Yes | Yes | Metadata only | Do not store old/new secret |
| `api_key_revoke` | Platform/Tenant Owner | API key metadata | Critical | Yes | Yes | Yes | Include reason and actor |
| `security_config_change` | Platform/Tenant Admin | Security/AI config | High | Yes where tenant-local | Yes | Yes | Avoid leaking investigation notes |
| `ai_analysis_access` | Admin/Analyst | AI analysis resource | High | Yes | No | Optional | AI output can reveal workforce risk profile |
| `report_export` | Admin/Analyst | Report/export | High | Yes | No | Export metadata | Store filters/format, not exported file |
| `support_access` | Support/Platform | Tenant support session | Critical | Yes | Optional | Yes | Requires explicit support policy and expiry |
| `support_impersonation_access` | Support Operator | Target user support session | Critical | Yes | Optional | Yes | Mandatory audit for allowed and denied impersonation attempts |

## Implementation Notes

Phase 13 stores taxonomy through `_audit_sensitive_route_event(...)`, which writes `event_name`, `target_resource`, `target_id`, `severity`, actor, tenant, IP, user agent, before/after state, and route action into existing audit infrastructure.

## Production Gap

Phase 14 adds support impersonation audit foundation and keeps production UI pending. API key rotation/revoke remains audited via tenant API key lifecycle helpers; production console route can reuse the taxonomy without renaming events.
