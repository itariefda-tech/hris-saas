---
title: "Platform Owner Console UI Map"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Platform Owner Console UI Map

## Route Map

| Page | Route | Access | Mode |
| --- | --- | --- | --- |
| Tenant List | `/platform/tenants` | `platform_owner` | Read-only |
| Tenant Detail | `/platform/tenants/<tenant_id>` | `platform_owner` | Read-only |
| Subscription Status | `/platform/console`, `/platform/tenants`, `/platform/tenants/<tenant_id>` | `platform_owner` | Read-only |
| Module Access | `/platform/tenants/<tenant_id>` | `platform_owner` | Read-only |
| API Key Overview | `/platform/api-keys` | `platform_owner` | Read-only |
| Security/Audit Overview | `/platform/security` | `platform_owner` | Read-only |
| Support Access Log | `/platform/security` | `platform_owner` | Read + record attempt |

## Tenant List

Shows tenant name, slug, organization type, package, subscription status, module count, API key count, and access status.

## Tenant Detail

Shows package, subscription status, client count, site count, employee count, and module enabled/disabled table.

## Subscription Status

Shows current package and status. Suspended or inactive subscription must display blocked/disabled state instead of hiding the tenant.

## Module Access

Shows all known module keys with enabled or disabled badge. This is visibility only.

## API Key Overview

Shows tenant, key label, masked token, scopes, status, and revoked timestamp. Platform route is read-only in Phase 15.

## Security and Audit Overview

Shows recent audit logs and support access attempt records.

## Support Access Log

Phase 15 can record a support access attempt for audit traceability. It does not grant impersonation or open a support session.
