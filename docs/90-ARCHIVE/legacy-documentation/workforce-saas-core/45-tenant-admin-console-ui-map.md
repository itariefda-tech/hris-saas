---
title: "Tenant Admin Console UI Map"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Tenant Admin Console UI Map

## Route Map

| Page | Route | Access | Mode |
| --- | --- | --- | --- |
| Organization Summary | `/tenant/console` | Tenant admin with tenant context | Read-only |
| Branch/Site Summary | `/tenant/console` | Tenant admin with tenant context | Read-only |
| Employee Summary | `/tenant/console` | Tenant admin with tenant context | Read-only |
| Attendance Summary | `/tenant/console` | Tenant admin with tenant context | Read-only |
| Payroll Summary | `/tenant/console` | Tenant admin with tenant context | Read-only |
| Module Access Status | `/tenant/modules` | Tenant admin with `manage_subscription` | Read-only |
| API Access Status | `/tenant/api-keys` | Tenant admin with `manage_api_keys` | Read + revoke |
| Security Alerts | `/tenant/security` | Tenant admin with `view_audit` or `manage_security` | Read-only |

## Organization Summary

Shows tenant name, package, subscription status, and access allowed/blocked state.

## Branch/Site Summary

Shows branch, project, and site counts. Phase 15 reads existing tenant-aware tables and does not create new hierarchy UI.

## Employee Summary

Shows tenant-scoped user count as operational foundation. Future Phase 16 QA can validate demo data alignment.

## Attendance Summary

Shows tenant-scoped attendance count where tenant-aware data exists.

## Payroll Summary

Shows tenant-scoped payroll count where tenant-aware payroll data exists. It does not expose payroll amounts.

## Module Access Status

Shows enabled and disabled module status so downgrade/suspension behavior is visible.

## API Access Status

Shows masked keys, scopes, status, and last used timestamp. Active tenant-owned keys can be revoked.

## Security Alerts

Shows tenant-scoped audit log. Support access records are visible if audited for the tenant.
