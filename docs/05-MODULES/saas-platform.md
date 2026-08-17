---
title: SaaS Platform
document_type: canonical
status: ACTIVE
module: saas-platform
owner: platform
last_verified: 2026-08-17
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/SAAS_TRANSFORMATION_ROADMAP.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/00-product-positioning.md
code_references:
  - app.py
  - services/approval_routing/
  - migrations/20260817_approval_routing_phase2.sql
  - tests/test_approval_routing_phase2_foundation.py
  - tests/test_workforce_saas_phase2_3_baseline.py
---

# SaaS Platform

Owns tenant registration/provisioning, package and subscription state, module availability, role/permission/scope governance, API keys, onboarding gates, platform-owner management, and tenant administration.

Active persistence includes tenants, clients, sites, package/subscription/module tables, roles/permissions/scopes, API keys/usage/integrations/webhooks, registration requests, company profiles, audit/security/operational tables, and platform background-job records.

Company Profile completion can gate tenant admin workflows. Tests must establish it before interpreting a redirect as a module failure. Package/module enablement never replaces permission and tenant-resource checks.

Status is `PARTIAL`: local runtime foundations are broad, while production billing/provider orchestration, hosted workers/schedulers, PostgreSQL equivalence, and deployment observability require external evidence.

Approval Routing Phase 2 menyediakan foundation additive dan default-off berupa
registry approval type/route/permission tunggal, policy ber-version dengan
precedence `SITE -> CLIENT -> TENANT -> legacy_current`, approver assignment
primary/backup berperiode, task/step snapshot, CAS dan request-key idempotency,
immutable event, SLA escalation tanpa auto-approve, permissioned Admin takeover,
serta consistency detector yang tidak menulis status owner domain. Schema hanya
memiliki enam tabel routing dan tidak mengambil alih authority Leave, Attendance,
Timesheet, Overtime, Duty Coverage, Employee, atau Payroll. Belum ada adapter,
endpoint, UI Supervisor, redirect, active policy, atau tenant rollout; seluruh
workflow existing tetap menjadi `legacy_current` sampai phase adapter dan opt-in
terpisah.
