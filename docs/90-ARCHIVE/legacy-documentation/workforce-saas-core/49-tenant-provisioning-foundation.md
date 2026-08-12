---
title: "Tenant Provisioning Foundation"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Tenant Provisioning Foundation

Status: Phase 16.1 additive orchestration foundation.

## Automatic Provisioning

Provisioning helper `_provision_tenant_foundation` orchestrates:

- tenant;
- tenant settings;
- default branch/site;
- default role policy;
- default modules through subscription sync;
- onboarding state;
- initial tenant admin login;
- trial lifecycle fields.

## Helper Map

| Helper | Responsibility |
| --- | --- |
| `_provision_tenant_foundation` | Main orchestration entrypoint. |
| `_provision_default_roles` | Creates tenant role policy foundation. |
| `_provision_default_modules` | Activates package/add-on module foundation. |
| `_provision_default_branch_site` | Creates default hierarchy based on organization type. |
| `_provision_initial_tenant_admin` | Creates first tenant login from request PIC email. |
| `_ensure_initial_tenant_admins_for_converted_requests` | Repairs converted tenant requests that do not yet have PIC login users. |
| `_record_provisioning_event` | Writes onboarding/provisioning audit events. |

## Tenant Request Approval

Platform Owner approval and conversion are combined. When a tenant request is approved, provisioning:

- creates tenant foundation;
- starts a 30 day trial subscription;
- creates default hierarchy, modules, and role policy;
- creates first tenant user from request PIC email;
- marks the request as `converted`, shown in UI as `approved+converted`.

## Initial Login

Initial login is intentionally manual until email delivery is built:

- username: request PIC email;
- password: `trial1234`;
- all organization types role: `hr_superadmin`.

PIC email dipetakan sebagai HRD/PIC HR / Superadmin HR. Single branch tidak boleh memakai `admin_asistent` sebagai admin awal karena role tersebut adalah role turunan/operasional, bukan kuasa penuh HRIS.

If the PIC email already belongs to another user outside that tenant, provisioning blocks the approval to avoid cross-tenant account collision.

## API Key Timing

Provisioning does not issue API keys during trial. API key creation is deferred to successful payment/subscription activation.

## Current Default Authority Hierarchy

```text
Single Branch
HRD/PIC HR / Superadmin HR
`-- Employee

Multi Branch
HRD Pusat / Superadmin HR
`-- Branch Admin / Site Admin
    `-- Employee

Outsource
HRD Provider / Superadmin HR
`-- Client Admin / PIC Client
    `-- Branch Admin / Site Admin
        `-- Employee
```

## Legacy Default Hierarchy

Status: superseded by the HRIS core authority decision in `69-hris-core-authority-hierarchy-decision.md`.

```text
Single Branch
Tenant
└── Admin
    └── Employee

Multi Branch
Tenant
└── Branch
    └── Branch Admin
        └── Employee

Outsource
Tenant
└── Client
    └── Project
        └── Site
            └── Employee
```

## Fallback if Provisioning Fails

If provisioning fails after tenant creation, the tenant onboarding state becomes `failed` and trial status becomes `restricted`. Audit event `tenant_provision_failed` records the error.

## Minimal Rollback

Phase 16.1 does not delete partially created tenant data. It marks the tenant failed/restricted so Platform Owner can inspect and retry safely.

## Provisioning Audit Log

The foundation writes:

- `tenant_provision_started`
- `tenant_provision_completed`
- `tenant_provision_failed`
- `onboarding_package_selected`
- `onboarding_trial_started`
