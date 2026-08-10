---
title: "Employee Data Tab 6 - Phase 5 Employment"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 5 Employment

Date: 2026-07-10

## Scope

Phase 5 implements a limited Employment foundation:

- additive schema for employment Phase 5 columns;
- repeatable `employee_contracts`;
- `employee_employment_histories`;
- service methods for employment detail/update and contract create;
- admin Employee modal tab `Employment`;
- API routes connected to the service layer;
- validation for employment and contract date ranges.

This phase does not drop or rename legacy `employees` columns. It also does not implement Education, Payroll/Finance, Legal/Compliance, Add On, or Documents.

## Runtime Changes

- `_ensure_employee_core7_phase5_schema(conn)` now runs during `_init_db()`.
- New admin endpoints:
  - `GET /dashboard/admin/employees/<employee_id>/employment`
  - `POST /dashboard/admin/employees/<employee_id>/employment`
  - `POST /dashboard/admin/employees/<employee_id>/employment/contracts`
- `EmploymentService` now supports:
  - `get_employment_detail`
  - `update_employment`
  - `create_contract`
- Contract creation is repeatable. When a new active contract is created, previous active contracts for the same employee are marked inactive.
- Employment and contract mutations append `employee_employment_histories` records.

## Validation

- Employment status must be known.
- Employment type must be known when supplied.
- Probation start cannot be after probation end.
- Join date cannot be after permanent date.
- Join date cannot be after last working date.
- Contract start cannot be after contract end.
- Work email is normalized and validated.

## Tests

- `tests/test_employee_core7_phase5.py`

Covered:

- admin Employee page exposes the Employment tab;
- employment detail/update API;
- invalid date range rejection;
- repeatable contracts with single active contract rule.

## Next Step

Proceed to Phase 6 - Education and Experience after a focused review of Phase 5. Phase 6 should build repeatable CRUD for education, work experience, and certifications with validation, sorting, soft delete, and optional document references.
