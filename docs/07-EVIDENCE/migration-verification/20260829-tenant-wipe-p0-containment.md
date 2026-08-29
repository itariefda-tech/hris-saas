---
title: Tenant Wipe P0 Fail-closed Containment
document_type: evidence
status: ACTIVE
module: saas-platform
concern: tenant-wipe-fail-closed-containment
environment: local-disposable
verified_at: 2026-08-29
verified_against_commit: worktree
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

At this evidence checkpoint the implementation is local only. Until the code is
deployed, the production runtime still contains the unsafe legacy function and both
operations must remain operationally prohibited. Deployment is code-only: it requires
no schema migration and must preserve the exact 878-violation baseline. Production
postflight must verify source/image identity, HTTP health, unchanged FK fingerprint,
and the contained route/UI behavior without executing a destructive operation.

## Next phase

A future safe deletion capability is a separate project. It requires dependency-graph
preview, target-native backup and restore proof, typed approval, bounded transaction,
foreign-key enforcement/postflight, rollback tests, and an explicit retention policy.
Containment must not be weakened while that design is incomplete.
