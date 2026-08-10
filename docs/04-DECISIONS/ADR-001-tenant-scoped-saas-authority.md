---
title: ADR-001 Tenant-scoped SaaS authority
document_type: decision
status: ACTIVE
module: saas-platform
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/02-tenant-and-organization-model.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/39-role-module-scope-governance.md
code_references:
  - app.py
  - tests/test_workforce_saas_phase2_3_baseline.py
---

# ADR-001 — Tenant-scoped SaaS Authority

Status: Accepted  
Date: 2026-08-10  
Module: saas-platform

## Context

The runtime serves multiple tenants with package, module, role, permission, and scoped-resource controls.

## Decision

Tenant context is mandatory for business-domain reads and writes. Package/module access, role/permission, and resource scope are independent checks. Platform-global behavior must be explicit and restricted to the platform owner.

## Consequences

Routes, services, exports, background jobs, and reports must carry tenant scope. Tests must prove cross-tenant denial, not only successful same-tenant access.

## Prohibited Legacy Paths

- implicit global tenant fallback for business commands;
- treating enabled module as permission;
- trusting client-supplied tenant/resource identifiers without scoped lookup.

## Supersedes

Scattered tenant/permission decisions in historical workforce phase documents.

## Code Evidence

`app.py`, tenant/module/permission tables, and tenant-boundary/platform tests.

