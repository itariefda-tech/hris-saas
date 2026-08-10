---
title: HRIS SaaS Architecture
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/root-architecture.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md
code_references:
  - app.py
  - services/
  - models/
  - repositories/
  - migrations/
  - templates/
  - static/
  - tests/
---

# HRIS SaaS Architecture

## Runtime shape

The application is a server-rendered Flask system with JSON APIs and dashboard JavaScript. `app.py` is the composition root and still contains route, schema-ensure, compatibility, and cross-domain orchestration code. Extracted service packages are the preferred domain boundaries when present:

- `services/employee/` — employee lifecycle and profile domains;
- `services/assignment.py` — assignment history/readiness;
- `services/organization.py` — unit, level, grade, position, chart;
- `services/pkwt.py` — PKWT contracts;
- `models/employee/` and repositories — focused model/repository helpers.

Templates and static assets implement the server-rendered UI. Route guards, tenant resolution, company-profile readiness, module access, and permission checks remain platform responsibilities composed in the Flask runtime.

## Persistence

The locally verified store is SQLite. Most historical schema growth is additive and idempotently ensured from runtime initialization; explicit SQL migrations currently exist for Employee Core 7 and PKWT. Production database equivalence must be proven separately.

Canonical ownership flows are:

```text
Tenant/package/module/role gates
  -> organization and employee identity
  -> assignment/deployment context
  -> shift/work-mode/employee_rosters
  -> attendance_events and attendance_calculations
  -> approved/locked timesheet and overtime state
  -> payroll
```

Rotation/Crew is an authoring aid that previews and applies into `employee_rosters`; it is not another daily schedule store.

## Cross-layer contract

Important flows must be traceable from UI action through handler, HTTP method, Flask route, guard, service owner, table/column, response contract, UI state, and persistence after reload. Static selectors alone are not functional proof.

Tenant isolation, permissions, backend validation, error visibility, reload persistence, idempotency, and downstream consumers are part of every domain boundary. Compatibility paths may remain where active consumers exist, but cannot silently become the canonical owner.

## Deployment boundary

Local pytest/browser/subprocess evidence does not prove hosted CI eligibility, production worker/scheduler registration, PostgreSQL behavior, or physical device/GPS/camera behavior. Those claims require environment-specific evidence.

