# SaaS Onboarding Lifecycle

Status: Phase 16.1 additive orchestration foundation.

## Lifecycle Flow

```text
Platform Owner
  |
  v
Organization Type Selection
  |
  v
Package Recommendation
  |
  +-- restricted package? --> Stop normal provisioning and show warning
  |
  v
Tenant Provisioning
  |
  v
Default Hierarchy Provisioning
  |
  v
Default Module Provisioning
  |
  v
Default Role Provisioning
  |
  v
Trial Lifecycle Started
  |
  v
Starter API Key Provisioning
  |
  v
Tenant Ready State
  |
  v
Phase 16.2 Demo Flow / QA
```

## Organization Type Selection

The onboarding flow starts with one of:

- Single Branch Company
- Multi Branch Company
- Outsourcing / Workforce Company

The selected type is stored as `organization_type`.

## Package Recommendation

The recommendation engine stores `recommended_package` and validates whether selected package can continue provisioning.

## Tenant Provisioning

Provisioning creates or updates the tenant, tenant settings, subscription/trial metadata, module sync, default hierarchy, role policy foundation, starter API key when eligible, and ready state.

## Onboarding State

| State | Meaning |
| --- | --- |
| `draft` | Tenant not yet provisioned. |
| `recommended` | Recommendation available. |
| `provisioning` | Foundation provisioning in progress. |
| `ready` | Tenant is demo-ready. |
| `restricted` | Trial or package restriction blocks premium access. |
| `failed` | Provisioning failed and minimal rollback state was recorded. |

## API Key Provisioning

Starter API key is created for Enterprise onboarding with tenant scopes attendance, employee, and reporting. Plaintext is returned once by helper; UI stores only masked status.

## Tenant Activation State

The tenant is created with trial state and can be visible in Platform Owner and Tenant Admin consoles. `tenant_ready_at` records when provisioning completes.

## Trial State

Trial state is derived from `trial_started_at`, `trial_expires_at`, and `trial_status`. Expired trial restricts premium modules while keeping status visibility available.

## Tenant Ready State

Tenant is ready when tenant, hierarchy, module, role, trial, and optional starter API key foundations are complete.
