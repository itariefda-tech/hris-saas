---
title: HRIS SaaS Architecture
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/root-architecture.md
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/07-data-model-impact.md
code_references:
  - app.py
  - payroll_engine.py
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

The application is a server-rendered Flask system with JSON/file/action APIs and
dashboard JavaScript. `app.py` is the composition root and still contains substantial
route, additive schema initialization, compatibility, and cross-domain orchestration
code. Extracted services are the preferred domain boundaries when present, including:

- `services/employee/` for Employee aggregate, lifecycle, import, and readiness;
- `services/assignment.py` for dated Assignment;
- `services/organization.py` plus `organization/` for Organization Structure;
- `services/pkwt.py` for PKWT;
- account provisioning/onboarding, Duty Coverage, Approval Routing, roster setup, and
  Work Time exception services for their named concerns.

The runtime primarily uses direct SQLite SQL. `models/__init__.py` is not an ORM model
layer; repositories and service-local queries are focused helpers. Jinja templates and
static assets implement the browser UI.

## Persistence and ownership

SQLite is the locally verified store. Additive schema initialization remains in
`app.py`; numerous explicit migrations under `migrations/` cover newer domains.
Production database and PostgreSQL equivalence require separate evidence.

```text
Tenant/package/module/role gates
  -> Organization and Employee identity
  -> dated Assignment to Client + canonical Site
  -> Work Rules and employee_rosters
  -> attendance_events and attendance_calculations
  -> approved/locked Timesheet and approved Overtime/locked period
  -> Payroll
```

`employee_rosters` is the only daily schedule authority. Missing roster is a blocker:
Assignment and legacy Site Shift are not fallbacks. Rotation/Crew and Duty Coverage are
governed authoring/workflow facilities whose accepted result converges on the roster;
publication tables are lifecycle evidence, not schedule owners.

## Cross-layer contract

Important flows must be traceable from UI action through handler, HTTP method, route,
guard, service owner, table/column, transaction, response, browser state, and persistence
after reload. Tenant isolation, permissions, validation, error visibility, idempotency,
and downstream consumers are part of every domain boundary.

Compatibility paths may remain where active consumers exist, but cannot silently become
canonical owners. Project Workforce / Project Workspace code is WIP and explicitly
excluded from the current canonical baseline.

## Deployment boundary

Local pytest/browser/subprocess evidence does not prove hosted CI eligibility,
production worker/scheduler registration, PostgreSQL behavior, or physical
device/GPS/camera behavior. Those claims require environment-specific evidence.
