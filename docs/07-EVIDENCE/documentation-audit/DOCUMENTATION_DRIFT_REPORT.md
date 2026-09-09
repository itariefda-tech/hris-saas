---
title: Documentation Drift Report
document_type: evidence
status: HISTORICAL
module: documentation-governance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references:
  - scripts/documentation_audit_inventory.py
---

# Documentation Drift Report

The findings below were verified against the active SQLite schema, runtime/service paths, migrations, and tests at the baseline commit. Line numbers in historical documents are evidence locators only.

| ID | Module | Document | Claim | Actual code evidence | Severity | Resolution |
|---|---|---|---|---|---|---|
| DRIFT-001 | repository | `DOCS_START_HERE.md`, `docs/README_DOCS_MAP.md` | Root and `workforce-saas-core` contain multiple active sources of truth. | 230 tracked Markdown files; 80+ numbered core documents mix architecture, plans, and execution records. | BLOCKER | Replace entry path with `00`, `03`, one module doc, then ADR/execution only as needed. |
| DRIFT-002 | shift/work mode | `docs/workforce-saas-core/79-shift-workmode-payroll-roadmap.md` | A roadmap remains active while most phases are completed and the same concern is repeated in TODO, audits, R0-R7 contracts, and Rotation design. | Active schema includes `shifts`, `employee_rosters`, `work_mode_policies`, versions, and snapshots; 19 shift and 3 work-mode test files exist. | HIGH | Canonicalize current runtime in one module doc; retain one Rotation external-pilot execution item; archive historical phase checklists. |
| DRIFT-003 | employee | `docs/employee/TODO-employee-data-tab6-live.md`, `docs/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md` | TODO/roadmap presentation implies execution authority although Phase 0-14 is closed. | `services/employee/core_service.py`, validation/permission services, two migrations, employee tables, and 34 employee test files are active. | HIGH | Move completed material to evidence/archive and make `05-MODULES/employee.md` authoritative. |
| DRIFT-004 | employee movement | `docs/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md` | Early sections claim movement service/routes are missing while later phases describe implemented services and schema. | `MovementService`, `RehireService`, effective-date processing, movement/period tables, and targeted tests exist. | HIGH | Treat the long roadmap as historical execution evidence; canonical doc states the verified current boundary. |
| DRIFT-005 | assignment | `docs/assignment/TODO-assignment-deployment-live.md` and roadmap | Two active trackers describe the same Phase 0 concern. | `services/assignment.py`, `assignments`, `pending_employee_assignments`, one assignment test file; no dedicated migration. | HIGH | Consolidate remaining work into one active assignment roadmap. |
| DRIFT-006 | attendance/payroll | legacy audits and `TODO-shift-workmode-payroll.md` | Older fallback/roadmap language competes with the canonical attendance-to-payroll authority. | Active chain uses `attendance_events`, `attendance_calculations`, timesheets, overtime locks/calculations, and payroll; dedicated tests cover the chain. | BLOCKER | Publish one attendance and one payroll module doc plus ADR for the authority chain; archive older prompts/audits. |
| DRIFT-007 | SaaS platform | `SAAS_TRANSFORMATION_ROADMAP.md` and numbered `workforce-saas-core` files | Many completed phases and future gaps coexist in documents labeled roadmap/source of truth. | Runtime routes, tenant/package/module/subscription tables, permission helpers, and platform tests exist, but production vendor/worker/PostgreSQL evidence remains external. | HIGH | Consolidate current platform boundary; preserve production gaps as module status, not historical checklist authority. |
| DRIFT-008 | archive | `docs_lama/**` | Archive semantics exist only by folder convention and lack per-document machine-readable warnings. | 58 tracked Markdown files are isolated but can still be found by broad search. | MEDIUM | Move under `docs/90-ARCHIVE/legacy-documentation` and prepend archive metadata/warning. |
| DRIFT-009 | completion evidence | multiple handover/completion/execution records | Completion records sit beside active designs and can be mistaken for rules. | Records describe past commands and snapshots; runtime/tests are the higher authority. | MEDIUM | Move into `07-EVIDENCE`; add evidence metadata and non-authority notice. |
| DRIFT-010 | current module status | progress/readiness reports | Percentages such as 80%/85% are ambiguous and stale-prone. | Code evidence is binary by capability while external pilot, PostgreSQL, hosted runner, and device proof remain separate. | HIGH | Replace percentages with controlled module statuses and explicit blockers/next actions. |
| DRIFT-011 | root architecture | `architecture.md` | Snapshot is presented near root without verification metadata and competes with later domain documents. | Runtime is a Flask application with extracted employee, assignment, organization, PKWT services and SQLite-first additive schema. | MEDIUM | Replace with verified `docs/01-ARCHITECTURE.md`; archive snapshot. |
| DRIFT-012 | prompt authority | prompt-like documents in root/legacy locations | Prompts are discoverable next to active docs and may be read as specification. | Prompts do not participate in runtime, schema, migration, or test authority. | MEDIUM | Keep generic audit methodology under reference; archive historical implementation prompts with warnings. |
