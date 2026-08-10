---
title: "Employee Data Tab 6 - Phase 2 Database Foundation"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 2 Database Foundation

Last updated: 2026-07-10
Source roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 2 - Database Foundation

## Scope Implemented

Implemented only the Phase 2 priority foundation:

- `employees`
- `employee_personal_profiles`
- `employee_addresses`
- `employee_emergency_contacts`
- `employee_employments`

No full UI was built. No legacy employee columns were removed or renamed.

## Runtime Migration Path

The additive migration is implemented in:

```text
app._ensure_employee_core7_phase2_schema(conn)
```

It is called from `_init_db()` after SaaS core schema is ensured and before shift/work mode/payroll schema is ensured.

## Additive Changes

`employees` gets compatibility columns:

- `employee_number`
- `full_name`
- `core7_migrated_at`

New child tables include:

- audit fields;
- soft delete fields;
- foreign keys to `employees`;
- indexes for tenant/status lookup;
- tenant-scoped unique employee number in `employee_employments`.

## Backfill Rules

- `employees.employee_number` is backfilled from `employees.nik`.
- `employees.full_name` is backfilled from `employees.name`.
- `employee_personal_profiles` is backfilled from biodata, phone, KTP, NPWP, gender, and marital status fields.
- `employee_addresses` is backfilled as one primary `registered` address from legacy address fields.
- `employee_emergency_contacts` is backfilled as one primary contact from legacy emergency fields.
- `employee_employments` is backfilled from employee number, email, phone, active status, and tenant.

Backfill is idempotent and uses `INSERT OR IGNORE`.

## Repository Layer

Lightweight repository/query layer:

```text
models/employee/core.py
repositories/employee/core_repository.py
```

The repository reads Employee Data Tab 6 tables first and falls back to legacy `employees` columns.

## Rollback

This phase is additive. The rollback boundary is:

1. Restore the pre-migration SQLite backup for full rollback.
2. Or stop reading Employee Data Tab 6 tables and continue using legacy `employees` columns.

Do not drop the new tables in a production-like database until backfill/export has been verified and a backup exists.

## Readiness Verdict

READY FOR PHASE 3 after tests pass.
