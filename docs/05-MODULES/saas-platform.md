---
title: SaaS Platform
document_type: canonical
status: ACTIVE
module: saas-platform
owner: platform
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/00-product-positioning.md
code_references:
  - app.py
  - tests/test_workforce_saas_phase2_3_baseline.py
---

# SaaS Platform

Owns tenant registration/provisioning, package and subscription state, module availability, role/permission/scope governance, API keys, onboarding gates, platform-owner management, and tenant administration.

Active persistence includes tenants, clients, sites, package/subscription/module tables, roles/permissions/scopes, API keys/usage/integrations/webhooks, registration requests, company profiles, audit/security/operational tables, and platform background-job records.

Company Profile completion can gate tenant admin workflows. Tests must establish it before interpreting a redirect as a module failure. Package/module enablement never replaces permission and tenant-resource checks.

Status is `PARTIAL`: local runtime foundations are broad, while production billing/provider orchestration, hosted workers/schedulers, PostgreSQL equivalence, and deployment observability require external evidence.

