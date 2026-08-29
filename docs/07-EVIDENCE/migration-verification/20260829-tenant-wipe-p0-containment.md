---
title: Tenant Wipe P0 Fail-closed Containment
document_type: evidence
status: ACTIVE
module: saas-platform
concern: tenant-wipe-fail-closed-containment
environment: production
verified_at: 2026-08-29
verified_against_commit: df4637a8616f
release_commit: df4637a8616f
canonical_references:
  - ../../05-MODULES/saas-platform.md
  - ../../04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md
  - ../../04-DECISIONS/ADR-002-employee-identity-lifecycle-owner.md
code_references:
  - ../../../app.py
  - ../../../templates/dashboard/platform_tenant_detail.html
  - ../../../tests/test_tenant_wipe_containment.py
---

# Tenant Wipe P0 Fail-closed Containment

## Outcome

The unsafe tenant wipe producer is fail-closed in the local implementation. Both
Platform Owner POST routes remain addressable for compatibility, but the shared
`_wipe_tenant_completely` boundary returns `TENANT_WIPE_CONTAINED` without opening a
write transaction or deleting any row. The Platform tenant-detail page no longer
offers a destructive form and instead shows an accessible disabled state with the
containment reason.

This phase does not restore, re-key, delete, or otherwise mutate the historical 878
production FK violations. It only prevents the known code path from producing another
cohort after deployment.

## Implementation

- preserved the Platform Owner permission guard on both routes;
- preserved not-found and default-tenant protections;
- replaced the legacy destructive implementation with one explicit non-mutating
  compatibility result;
- removed the orphan-producing FK-off transaction and its now-unused tenant-wipe
  discovery/delete helpers;
- removed the UI form, CSRF payload, browser confirmation, and actionable submit;
- exposed one shared operator-facing containment message;
- did not add an environment flag or bypass that could silently re-enable the unsafe
  operation.

## Disposable verification

The fixture creates a non-default tenant, active tenant admin, Employee root, Personal
profile, Address, Employment, and Employment history with foreign keys enabled.

One combined run produced:

- 14 PASS;
- 0 FAIL;
- 0 SKIP;
- 124 unrelated tests deselected.

Coverage includes:

- direct internal wipe boundary returns the exact containment contract;
- `/wipe` and `/clean-records` are non-mutating for Platform Owner;
- both routes remain forbidden to tenant admin;
- tenant, Employee, Personal, Address, Employment, history, audit event count, and FK
  state are identical before and after every attempt;
- the detail UI renders the disabled explanation and contains no clean-records form;
- broader Platform console owner/tenant access boundaries and onboarding/detail smoke
  remain green.

Syntax compilation and repository diff checks also passed.

## Deployment boundary

The code-only containment was deployed as immutable image
`hris-saas-app:df4637a8616f`. The deployment created the mode-`0600` SQLite backup
`/opt/hris-saas-data/backups/presensi-df4637a8616f-20260829-212005.db` before replacing
the container and did not run a migration, cutover, restore, or business-data command.

Production postflight proved:

- server source and container image both resolve to `df4637a8616f`;
- local and public HTTP returned 200;
- unauthenticated POST to the legacy wipe path was rejected with 403;
- runtime source contains the `TENANT_WIPE_CONTAINED` marker;
- the runtime detail template contains zero `platform_tenant_clean_records` form
  markers;
- live and backup integrity are both `ok`;
- live and backup both retain exactly 878 FK violations with fingerprint
  `4cdc02525aa9b08e722051af885c87582baecb9a1c807b0537f8ab5524b37719`;
- `TENANT_WIPED` audit event count remained three;
- recent runtime error markers were zero.

No authenticated destructive POST was executed during postflight. Containment behavior
for a Platform Owner is proven by the disposable route regression, while production
verification remains non-mutating.

## Next phase

A future safe deletion capability is a separate project. It requires dependency-graph
preview, target-native backup and restore proof, typed approval, bounded transaction,
foreign-key enforcement/postflight, rollback tests, and an explicit retention policy.
Containment must not be weakened while that design is incomplete.
