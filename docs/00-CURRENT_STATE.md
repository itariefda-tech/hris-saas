---
title: HRIS SaaS Current State
document_type: canonical
status: ACTIVE
module: repository
owner: platform
last_verified: 2026-09-27
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/workforce-saas-core/README_WORKFORCE.md
code_references:
  - app.py
  - payroll_engine.py
  - services/
  - migrations/
  - templates/
  - tests/
---

# HRIS SaaS Current State

This file is the concise operational summary. The detailed, evidence-backed map of
record is [00-CURRENT-APPLICATION-MAP.md](00-CURRENT-APPLICATION-MAP.md). When this
summary conflicts with runtime code, schema, migrations, tests, an accepted ADR, or the
map of record, verify the implementation and correct this summary.

## Baseline boundary

- Employee Capability storage now uses `employee_capability_attendance_rules` and
  `employee_capability_leave_rules`. Existing databases require the explicit
  [storage migration](08-REFERENCE/employee-capability-storage-migration.md) before
  this code starts; live maintenance/deletion is separate from local verification.

- Verified checkout: `dev` worktree on 2026-09-12.
- Current runtime is a server-rendered Flask application with JSON/file/action APIs,
  direct SQLite persistence, extracted domain services, Jinja templates, and browser
  JavaScript.
- Disposable initialization registered 651 URL rules and 185 non-internal tables.
  The canonical baseline contains 640 rules; 11 Project Workspace rules are excluded.
- Project Workforce / Project Workspace remains **WIP execution material** and is not a
  current canonical domain, module owner, or source of application-wide requirements.
- PostgreSQL equivalence, production deployment state, hosted workers/schedulers, and
  physical-device behavior require separate environment evidence.

## Canonical ownership chain

```text
tenant/package/module/permission
  -> Organization + Employee
  -> dated Assignment to Client + Site
  -> Work Rules + employee_rosters
  -> attendance_events -> attendance_calculations
  -> approved/locked Timesheet + approved Overtime/locked period
  -> Payroll
```

Key rules:

- `employees.id` is internal Employee identity; `employee_number` is the business key.
- `clients.id` is the commercial/customer owner.
- `sites.id` is the outsourcing operational location. Site, Branch, Project, and
  Penempatan are UI aliases only in this context and must not create a second location
  identity.
- `assignments` owns effective-dated deployment. Position is optional on Assignment;
  when supplied it must resolve to the active tenant-scoped Organization Structure.
- `employee_rosters` is the only dated daily schedule authority. Missing roster is a
  blocker; Assignment and legacy Site Shift are not schedule fallbacks.
- Attendance fact, calculation, Timesheet/Overtime approval and locks, and Payroll remain
  separate owners as fixed by ADR-005.
- Employee Import's current download contract is template v5.
- Assisted Employee account provisioning currently generates a `GMI-` prefixed
  temporary credential with four randomized alphanumeric suffix characters, a 72-hour
  expiry, and one-time plaintext response.

## Current module posture

The core Employee → Assignment → Roster → Attendance/Leave → Timesheet/Overtime →
Payroll software chain passed minimum-sufficient functional certification on
2026-09-09. Roster and Attendance retain manual operator/device qualifiers;
Payroll still requires operator and policy acceptance and is not thereby production-ready. Non-core modules remain
`PARTIAL` where rollout, external proof, legacy convergence, or workflow gaps remain.
Use [03-MODULE_STATUS.md](03-MODULE_STATUS.md) for the status index and one relevant
document under [05-MODULES](05-MODULES/README.md) for module boundaries.

High-impact current facts:

- HRIS offers three peer working methods: Global module pages, Project Workspace
  (still WIP-qualified), and standalone Bulk Operations. Bulk appears under the Features parent alongside
  Calendar and Reports in the main sidebar and uses the canonical Employee/Assignment/Movement/
  Roster services. Project content must not embed Bulk or add a contextual shortcut;
  a Site filter within Bulk only narrows its cohort. The current editable cells remain
  the five uniform sizes; other supported domains use validated commands. See the
  [Bulk contract](06-EXECUTION/active-roadmaps/bulk-operations-workspace.md).
- SaaS Platform, Organization, Employee, Assignment, PKWT, Work Rules, Roster
  (including Shift Swap with Danru delegation & Superadmin fallback),
  Attendance, Leave, Timesheet, Overtime, Payroll, Reporting, Approval/Supervisor, and
  optional Patrol surfaces exist.
- Recruitment provides a tenant-bound public Security Officer form, private audited
  document access for authorized HR, and an HR applicant list.
  Acceptance is a one-way, revision-checked handoff into one inactive Employee Draft;
  it never provisions an account, Assignment, activation, Attendance, or Payroll row.
- Mobile API V1 and Approval Routing are default-off/controlled rollout surfaces, not
  proof of production availability.
- Rotation/Crew and Duty Coverage may author or change roster through governed workflows;
  they do not become schedule authorities.
- Reports are read-only projections and must not introduce a second business owner.
- Legacy Client Portal routes remain active compatibility surfaces and are not assumed to
  share every modern Admin validation boundary.
- Core software certification covers eight domains and three representative golden
  flows with zero unresolved P0/P1; detailed evidence is under
  `docs/07-EVIDENCE/functional-certification/`.

## Known risks and boundaries

1. Historical Employee-child integrity evidence records 878 FK violations/811 orphan
   rows. No operational database was inspected or mutated in the 2026-09-09 baseline;
   remediation remains a separately authorized data-owner decision.
2. `app.py` remains a large compatibility and orchestration surface. Route naming alone
   cannot prove a path safe to remove.
3. Roster writers converge on `employee_rosters`, but validation is distributed across
   the composition root and extracted services.
4. Production/device/scheduler/PostgreSQL claims are not established by local evidence.
5. The superseded Employee parent-binder template was removed after static reference
   analysis confirmed it had no renderer, include, or extends consumer.

Local production hardening now includes a dependency-aware `/healthz`, fail-closed
deployment checks for secret/session/seed/demo/debug configuration, persistent mounts
for uploads, generated PKWT artifacts, and Employee Import staging, plus container
stdout/stderr logging. This does not prove the target reverse proxy, hosted scheduler,
off-host backup, restore ownership, or production environment values; those remain
operator gates.

Task 4B adds implementation-ready host operations without claiming activation:
`deploy.sh --preflight`, a secret-free production environment template, verified
provider-neutral off-host snapshot/transfer tooling, disposable restore rehearsal, and
systemd units/timers for conditional core jobs and daily backup. Target `.env`, remote
backup destination/encryption, systemd registration, and proxy/TLS checks remain named
owner actions at the final release gate.

The 2026-09-09 final release decision is **GO WITH CONDITIONS**. Core software and
authority gates remain passed, but owner Manual Operational UAT has no final acceptance
record and target activation is not evidenced. The currently reachable public host
serves HTTPS and redirects HTTP, but still runs the older health contract (`/healthz`
returns 404); it is not evidence that this worktree release has been deployed. A clean
release commit promoted through `dev -> main`, actual-host preflight, verified off-host
backup, required timers, and post-deploy health/proxy checks are mandatory before GO.

## Deprecated and forbidden paths

- Tenant wipe remains contained/deprecated; global factory reset is a separate guarded
  platform-owner concern.
- Legacy Attendance must never be restored as Payroll authority.
- Assignment, legacy Site Shift, Rotation/Crew workflow tables, or publication items must
  not become parallel daily schedule owners.
- Email and legacy User IDs must not replace canonical Employee identity.
- Legacy `branches.id`/`projects.id` must not be treated as numerically equal to
  `sites.id` without a proven mapping.
- Archive, old prompts, completion reports, and phase records are not implementation
  specifications.

## Reading path

1. [Current Application Map](00-CURRENT-APPLICATION-MAP.md)
2. This concise current-state summary
3. [Module Status](03-MODULE_STATUS.md)
4. One relevant [canonical module document](05-MODULES/README.md)
5. Relevant [accepted ADR](04-DECISIONS/README.md)
6. One [active execution document](06-EXECUTION/README.md), only for its concern
7. Relevant runtime code, schema/migration, and tests

Evidence and archive content are deliberately outside the default reading path.
