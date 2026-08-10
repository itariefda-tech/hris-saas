---
title: "Basic Trial Lifecycle Foundation"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Basic Trial Lifecycle Foundation

Status: Phase 16.1 additive orchestration foundation.

## Trial Window

The current tenant request flow starts a 30 day onboarding trial. The helper normalizes any requested value into the supported 1-30 day range, with 30 days as the default.

## Stored Fields

| Field | Purpose |
| --- | --- |
| `trial_started_at` | Trial start date. |
| `trial_expires_at` | Trial expiration date. |
| `trial_status` | active, warning, expired, or restricted. |

## Trial Status

| Status | Meaning |
| --- | --- |
| `active` | Trial is running. |
| `warning` | Trial expires within three days. |
| `expired` | Trial date is past. |
| `restricted` | Trial state is invalid or provisioning failed. |

## Warning State

Warning state starts when the trial is within three days of expiration. Modules remain available while the UI/payment flow can prompt upgrade.

## Expired State

Expired trial blocks subscription-gated modules through existing module access checks. Tenant console and onboarding status remain visible so tenant/admin can understand the state.

## Restricted State

Restricted state is used for failed provisioning or invalid trial metadata. Premium modules should be denied.

## Upgrade Recommendation

Upgrade recommendation follows organization type:

- Single Branch: HRIS Pro, upgrade to Pro Plus Bundle or Enterprise.
- Multi Branch: HRIS Pro + Pro Plus Bundle, upgrade to Enterprise.
- Outsourcing/Workforce: Enterprise mandatory.

## Payment and API Key

Trial does not issue an API key. API key provisioning happens after payment/subscription activation, so integration credentials are only available for paid or activated tenants.

## Module Restriction Behavior

When trial/subscription access is no longer allowed, module sync disables active module access and guarded routes return module/subscription denial.

## Tenant Suspension Behavior

Suspended tenant keeps console visibility for status, but business modules and tenant API keys are denied.

## Expired Access

Still visible:

- tenant console;
- onboarding status;
- subscription status;
- module disabled state;
- audit/status metadata.

Blocked:

- premium module routes;
- tenant API key authorization;
- export/AI/payroll/advanced module actions.
