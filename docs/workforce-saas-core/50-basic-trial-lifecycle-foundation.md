# Basic Trial Lifecycle Foundation

Status: Phase 16.1 additive orchestration foundation.

## Trial Window

Phase 16.1 supports a 14-30 day onboarding trial. The helper normalizes any requested value into that range.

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

Warning state keeps modules available while showing status for upgrade flow.

## Expired State

Expired trial blocks subscription-gated modules through existing module access checks. Tenant console and onboarding status remain visible so tenant/admin can understand the state.

## Restricted State

Restricted state is used for failed provisioning or invalid trial metadata. Premium modules should be denied.

## Upgrade Recommendation

Upgrade recommendation follows organization type:

- Single Branch: HRIS Pro, upgrade to Pro Plus/Enterprise.
- Multi Branch: HRIS Pro Plus, upgrade to Enterprise.
- Outsourcing/Workforce: Enterprise mandatory.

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
