---
title: "Employee Data Tab 6 - Phase 12 Search, Filter, and Export"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 12 Search, Filter, and Export

Date: 2026-07-11

## Implemented

- server-side search by employee number, name, or phone;
- combined employment status, department ID, position ID, contract expiry, and compliance expiry filters;
- allow-listed sorting and server-side pagination;
- permission-protected CSV and XLSX exports using the active filters;
- phone masking in every export;
- high-severity audit event for every export including format, row count, and filters.

The directory query remains tenant-scoped. Sort expressions are allow-listed and filter values use bound parameters.

## API/UI

- `GET /dashboard/admin/employees`
- `GET /dashboard/admin/employees/export.csv`
- `GET /dashboard/admin/employees/export.xlsx`

## Tests

`tests/test_employee_core7_phase12.py` covers combined filters, deterministic sorting, pagination, UI query handling, CSV masking, valid XLSX packaging, and export auditing.

## Next Step

Proceed to Phase 13 only after review. Phase 13 is testing and hardening; it must not introduce unrelated feature scope.
