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
- starter API key when Enterprise;
- trial lifecycle fields.

## Helper Map

| Helper | Responsibility |
| --- | --- |
| `_provision_tenant_foundation` | Main orchestration entrypoint. |
| `_provision_default_roles` | Creates tenant role policy foundation. |
| `_provision_default_modules` | Activates package/add-on module foundation. |
| `_provision_default_branch_site` | Creates default hierarchy based on organization type. |
| `_provision_starter_api_key` | Creates Enterprise starter API key. |
| `_record_provisioning_event` | Writes onboarding/provisioning audit events. |

## Default Hierarchy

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
