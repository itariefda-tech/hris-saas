---
title: "Employee Data Tab 6 - Dependency Map"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Dependency Map

Last updated: 2026-07-10
Source roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 0 - Repository Audit and Safety Baseline

## Root Identity

Current employee identity is split across:

| Entity | Key | Current use |
|---|---|---|
| employees | `id` | Legacy employee row id and payroll/profile references |
| employees | `email` | Compatibility identity used by users, client scope, payroll, attendance, pending assignment |
| employees | `nik` | UI employee number, not confirmed as KTP number |
| users | `id` | Login user id and assignment employee key |
| users | `email` | Login email, matched to employee email |
| assignments | `employee_user_id` | Points to `users.id`, not `employees.id` |

Critical invariant: `employees.id` and `users.id` are different concepts. Any Employee Data Tab 6 design must keep this separation explicit.

## Auth and Users

Dependency points:

- Employee login is stored in `users` with role `employee`.
- `users.email` is matched to `employees.email`.
- `users.is_active`, `users.must_change_password`, and `users.selfie_path` are part of employee operational readiness.
- Tenant/client/site scope may also exist on `users`.

Compatibility rule:

- Do not change employee email semantics without a migration path that updates or maps `users.email`.
- A future immutable employee key should be introduced, but email must remain a supported lookup during transition.

## Assignment, Client, Site, Branch

Dependency points:

- `assignments.employee_user_id` references `users.id`.
- `assignments.client_id`, `site_id`, `branch_id`, `shift_id`, `work_mode_policy_id`, `default_work_mode`, and `roster_required` determine deployment context.
- Admin employee list calculates readiness using active assignment and user/email relationships.
- Client admin employee list scopes by assignment and site/client.
- Legacy `employees.site_id`, `client_id`, and `branch_id` still exist and are used as fallback/scope metadata.

Compatibility rule:

- Assignment & Deployment is not Employee Data Tab 6. Keep it as a separate module.
- During migration, legacy scope columns can remain as fallback but should not be the authoritative long-term placement model.

## Attendance

Dependency points:

- Attendance depends on active employee login, user id, employee email, assignment, site, shift, work mode, and policy snapshots.
- Readiness banner in admin employee page checks whether employee can perform attendance.
- Manual attendance and attendance corrections can reference employee identity and email.

Compatibility rule:

- Do not remove or rename employee email/id fields used by attendance until attendance reads a stable employee identity service.
- Employee soft delete must preserve historical attendance.

## Payroll and Finance

Dependency points:

- `payroll` uses employee id and employee email in current reporting/payroll rows.
- `payroll_employee_profiles` stores salary, deductions, allowances, tax status, BPJS flags, and site/client scope.
- Current `employees` also stores bank account, NPWP, BPJS, and dependents, creating overlap with payroll finance and legal compliance.

Compatibility rule:

- Finance and legal fields should move to Employee Data Tab 6 child tables additively.
- Payroll should keep reading legacy values until new Employee Data Tab 6 finance/legal tables are backfilled and verified.

## Reporting and Analytics

Dependency points:

- Late/absent employee analytics use employee name/email and attendance state.
- Operational reports use employee, site, client, assignment, and payroll data.
- Audit logs record employee create/update/delete actions with before/after states.

Compatibility rule:

- Employee identity displayed in reports must remain stable after migration.
- Historical rows should not be rewritten destructively.

## Admin UI

Dependency points:

- `templates/dashboard/admin_employees.html` is the main admin Employee page.
- It includes add form, employee list, readiness status, profile modal, edit modal, soft delete, and hard delete.
- The form currently posts legacy names such as `nik`, `name`, `email`, `no_hp`, `address`, `gender`, `status_nikah`, plus extended biodata fields.

Compatibility rule:

- Phase 2 should keep existing form posts working.
- Binder/tab UI can be introduced later after data contract and migration are stable.

## Client UI

Dependency points:

- `templates/dashboard/client.html` has employee panels, profile modal, edit modal, create form, and client-scoped employee table.
- Client create/update currently uses the same parsing helper as admin.

Compatibility rule:

- Admin and client employee flows must not diverge silently. If Employee Data Tab 6 fields are added, decide which fields are editable by client admin.

## Employee V2

Dependency points:

- Employee V2 personal, attendance, HR, payroll, and document pages consume employee/user context.
- These pages are user-facing and should remain stable during Employee Data Tab 6 foundation work.

Compatibility rule:

- Do not change Employee V2 data shape until Employee Data Tab 6 read APIs are introduced and tested.

## High Risk Identifiers

Do not directly rewrite these without a compatibility plan:

- `employees.id`
- `employees.email`
- `users.id`
- `users.email`
- `assignments.employee_user_id`
- payroll employee references
- attendance employee references

## Recommended Boundary For Phase 2

Phase 2 should be additive only:

- Add Employee Data Tab 6 child tables.
- Add migration/backfill scripts.
- Keep legacy columns.
- Add read helpers with fallback.
- Add masking helpers before sensitive UI exposure.
- Do not change sidebar or unrelated HR/live report navigation.
