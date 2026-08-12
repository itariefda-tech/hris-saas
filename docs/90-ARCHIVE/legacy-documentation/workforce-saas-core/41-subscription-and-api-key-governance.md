---
title: "Subscription and API Key Governance"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Subscription and API Key Governance

Status: Phase 14 final additive foundation.

## Production API Key Lifecycle

| Stage | Governance |
| --- | --- |
| Create | Requires tenant ownership, `manage_api_keys`, API Access module, scope selection, and audit. |
| Active | Key can call only allowed scopes and tenant endpoints. |
| Rotate | Old key is revoked, new key inherits tenant/client/scopes, plaintext shown once, audit required. |
| Suspend | Key denied without deleting metadata. |
| Revoke | Key denied permanently, metadata retained for audit. |

## API Key Ownership

Tenant API keys belong to a tenant and optionally a client. Client-specific keys cannot call another client or tenant. Platform staff cannot create tenant keys through support impersonation.

## API Key Audit

Audit must record create, rotate, revoke, suspend, scope change, and denied authorization. Plaintext secrets must never be stored in audit logs.

## API Key Scope Governance

Allowed scopes are attendance, employee, payroll, reporting, and guard tour. Scope is additive only inside an active API Access module and active subscription.

## Subscription Governance

| Event | Behavior |
| --- | --- |
| Upgrade | New package modules become active after subscription activation. |
| Downgrade | Modules not included in the new package become inactive and guarded routes return module denial. |
| Module removal | Feature UI may show disabled state, backend denies access. |
| Suspension | Tenant access to subscription-gated modules is denied. |
| Trial expiration | Access is denied unless grace policy allows it. |
| Grace period | Access remains allowed until `grace_until`, then denied. |
| Cancellation | Current subscription is inactive and modules are removed from active access. |

## Package Downgrade Behavior

Downgrade must not delete tenant data. It only changes active modules. Historical data remains retained but inaccessible through disabled modules until package/add-on is restored.

## Package Upgrade Behavior

Upgrade may activate modules immediately. It must not bypass permission or scope checks.

## Tenant Suspension Behavior

Suspended tenant cannot use guarded app routes or tenant API keys. Audit and platform metadata remain available to platform owner/support policy.

## Trial Expiration Behavior

Expired trial denies module access after grace. Production billing can restore access by setting subscription active or extending grace.

## Grace Period Governance

Grace period is a subscription-level exception, not a permission exception. It must be visible in audit/billing metadata and cannot grant modules outside the package/add-on matrix.

## Subscription Rollback Strategy

Rollback creates a new current subscription snapshot using the previous package/add-on set. It should not mutate historical subscription rows. API keys remain bound to tenant but still require active API Access module after rollback.
