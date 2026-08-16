---
title: HRIS SaaS Current State
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-08-16
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/root-architecture.md
  - docs/07-EVIDENCE/regression-reports/progress_updated_moudul_HRIS_Enterprise_outsource.md
code_references:
  - app.py
  - services/
  - models/
  - migrations/
  - tests/
---

# HRIS SaaS Current State

This is the first implementation-context document. It is intentionally short; details belong in the linked canonical module documents.

## Project and architecture

The repository is a Flask HRIS/workforce SaaS application. `app.py` remains the runtime composition root and owns substantial legacy-compatible routing and additive schema initialization. Extracted services currently own Employee, Assignment, Organization, and PKWT behavior. SQLite is the locally verified database; PostgreSQL production cutover is not proven by this checkout.

All business data must remain tenant-scoped. Tenant/package/module/permission gates are platform concerns; employee identity, assignment history, schedule resolution, attendance, timesheet/overtime, and payroll each retain separate owners.

## Module state

All active modules are summarized in [03-MODULE_STATUS.md](03-MODULE_STATUS.md). The detailed implementation authorities are under [05-MODULES/](05-MODULES/README.md).

Current active concerns are limited to:

- Assignment & Deployment canonicalization after the completed Phase 0 audit.
- Employee import XLSX create-only; Phase 0–10 and Phase 11 local rollout gates are complete, while target-environment rollout evidence remains external.
- Rotation & Crew external pilot evidence; RCR-0 through RCR-5 and local disposable rehearsal are complete.
- Tukar Jaga / Duty Coverage Phase 0–5 are complete locally through atomic planned
  and emergency apply into canonical `employee_rosters`, controlled retained-lock
  off-day override, and retrospective review. The latest expanded gate is 300 PASS,
  0 FAIL, 1 optional HTTPS rehearsal SKIP. Workflow UI, notification delivery,
  recovery/downstream review enforcement, and target-environment migration remain
  pending.
- Production/environment proof that cannot be inferred from local SQLite or automated tests.

## Known blockers and boundaries

- PostgreSQL rehearsal/cutover, hosted deployment, external scheduler registration, and physical-device evidence require external environments.
- Local tests prove only the checkout and environment in which they ran.
- Several modules are `PARTIAL` because runtime foundations exist while external rollout, manual/pilot, or full consumer convergence is not proven.

## Deprecated and forbidden paths

- `docs/90-ARCHIVE/` is historical only and cannot authorize implementation.
- Historical prompts, completion records, and roadmap checklists are not specifications.
- The legacy `attendance` table is not the official Payroll calculation source.
- Rotation/Crew must not become a parallel schedule authority; applied output belongs to canonical `employee_rosters`.
- Assignment/deployment history must not be collapsed into mutable Employee profile fields.
- Do not revive tenant-unsafe global resolution or undocumented compatibility fallbacks.

## Authoritative reading path

1. This document.
2. [03-MODULE_STATUS.md](03-MODULE_STATUS.md).
3. One relevant document under [05-MODULES/](05-MODULES/README.md).
4. Relevant accepted ADR under [04-DECISIONS/](04-DECISIONS/README.md).
5. One active execution document only when working on that concern.
6. Runtime code, schema, migration, and tests, which override documentation drift.
