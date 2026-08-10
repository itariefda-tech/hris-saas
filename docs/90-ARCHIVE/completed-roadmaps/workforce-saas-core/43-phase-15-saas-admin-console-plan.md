---
title: "Phase 15 SaaS Admin Console Plan"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Phase 15 SaaS Admin Console Plan

## Goal

Phase 15 creates a lightweight operational console that can be tested end-to-end. It is not a final enterprise dashboard and does not redesign the existing admin UI.

## Minimal Pages

| Console | Page | Route | Purpose |
| --- | --- | --- | --- |
| Platform Owner | Overview | `/platform/console` | Platform readiness, tenant count, API key count, recent audit. |
| Platform Owner | Tenant List | `/platform/tenants` | Tenant subscription and access visibility. |
| Platform Owner | Tenant Detail | `/platform/tenants/<tenant_id>` | Tenant package, module, organization summary. |
| Platform Owner | Security | `/platform/security` | Audit log and support access attempt record. |
| Platform Owner | API Keys | `/platform/api-keys` | Cross-tenant API key status visibility. |
| Tenant Admin | Overview | `/tenant/console` | Organization, site, employee, attendance, payroll summary. |
| Tenant Admin | Modules | `/tenant/modules` | Module access status. |
| Tenant Admin | Security | `/tenant/security` | Tenant audit/security log visibility. |
| Tenant Admin | API Keys | `/tenant/api-keys` | Tenant API key status and revoke action. |

## Roles

| Role | Access |
| --- | --- |
| `platform_owner` | Platform console routes. |
| Tenant admin roles | Tenant console routes with tenant context. |
| Client/site roles | Tenant console only if tenant context and permission allow. |
| Employee | No console access. |

## Modules Displayed

The console displays subscription package modules and add-on modules, including disabled modules. Disabled state is visible even when subscription is suspended.

## Allowed Actions

| Action | Route | Guard |
| --- | --- | --- |
| Revoke tenant API key | `/tenant/api-keys/<id>/revoke` | Login, tenant context, `manage_api_keys`, tenant key ownership, audit. |
| Record support access attempt | `/platform/security` POST | Login, platform owner, audit. |

## Read-Only Areas

- Subscription status.
- Module access.
- Tenant list/detail.
- API key status in platform console.
- Audit/security log.
- Operational readiness.
- Organization, branch/site, attendance, payroll summary.

## Phase 15 Boundaries

No PostgreSQL cutover, no real payment gateway vendor, no microservice, no total UI redesign, no large enterprise dashboard. Phase 15 exists to make Phase 16 demo and regression stabilization concrete.
