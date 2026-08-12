---
title: "SaaS Onboarding Lifecycle"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# SaaS Onboarding Lifecycle

Status: Phase 16.1 additive orchestration foundation.

## Lifecycle Flow

```text
Platform Owner
  |
  v
Tenant Request Review
  |
  v
Organization Type Selection
  |
  v
Package Recommendation
  |
  v
Bundle / Add-on Eligibility Draft
  |
  v
Experience Profile Resolution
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
Initial Tenant Admin Provisioning
  |
  v
Tenant Ready State
  |
  v
Payment Activation
  |
  v
API Key Provisioning
```

## Public Tenant Request

Tenant onboarding can start from the public login page through inline `Daftar Tenant`.

The request is stored as `tenant_registration_requests` with `pending_review`. Platform Owner reviews the request and uses a combined approve+convert action. The internal final status remains `converted`, while UI labels it as `approved+converted`.

## Organization Type Selection

The onboarding flow starts with one of:

- Single Branch Company
- Multi Branch Company
- Outsourcing / Workforce Company

The selected type is stored as `organization_type`.

## Package Recommendation

The recommendation engine stores legacy `recommended_package` and returns additive product context:

- `recommended_bundle`
- `eligible_addons`
- `experience_profile`
- `experience_label`
- `product_language`

Mapping:

- Single Branch Company -> HRIS Pro + `single_company_pro`.
- Multi Branch Company -> HRIS Pro + Pro Plus Bundle language, stored as `HRIS_PRO_PLUS` compatibility key, with `multi_branch_pro_bundle`.
- Outsourcing / Workforce Company -> HRIS Enterprise mandatory + `enterprise_workforce_ops`.

Validation still uses `allowed_packages` and `mandatory_package` to preserve existing provisioning behavior.

## Tenant Provisioning

Provisioning creates or updates the tenant, tenant settings, subscription/trial metadata, module sync, default hierarchy, role policy foundation, initial tenant admin user, and ready state.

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

Starter API key is no longer created during trial provisioning. API key provisioning is deferred until payment/subscription activation so trial tenants can evaluate the product without receiving integration credentials too early.

## Initial Tenant Admin Login

Until email delivery is implemented, provisioning creates an initial tenant login manually:

- username: request PIC email;
- password: `trial1234`;
- single branch role: `admin_asistent`;
- multi branch or outsourcing/workforce role: `hr_superadmin`.

Repair logic creates the initial tenant admin for already converted requests that were approved before this flow existed.

## Tenant Activation State

The tenant is created with trial state and can be visible in Platform Owner and Tenant Admin consoles. `tenant_ready_at` records when provisioning completes.

## Trial State

Trial state is derived from `trial_started_at`, `trial_expires_at`, and `trial_status`. Expired trial restricts premium modules while keeping status visibility available.

## Tenant Ready State

Tenant is ready when tenant, hierarchy, module, role, trial, and initial admin foundations are complete. API key readiness is tied to payment activation.
