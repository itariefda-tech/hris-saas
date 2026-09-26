---
title: "Employee Data Tab 6 - Phase 7 Payroll and Finance Profile"
document_type: reference
status: ACTIVE
module: payroll
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Kontrak data Finance masih memiliki implementation di
> `services/employee/core_service.py::PayrollFinanceService`. Bagian perubahan UI
> dan hasil test di bawah mencatat checkpoint Phase 7, bukan UI/status terbaru.
> Acuan saat ini: [Employee](../../05-MODULES/employee.md) dan
> [Payroll](../../05-MODULES/payroll.md).

# Employee Data Tab 6 - Phase 7 Payroll and Finance Profile

Date: 2026-07-10

## Scope

Phase 7 stores payroll and finance profile data only. It does not build a payroll engine, salary calculation, payroll run, or approval workflow.

Implemented:

- repeatable bank accounts;
- one primary payroll account rule;
- payroll finance profile placeholder;
- NPWP/PTKP;
- BPJS Health and BPJS Employment numbers/status fields;
- financial number masking by default;
- restricted permission path for revealing sensitive values;
- verification status.

## Runtime Changes

- `_ensure_employee_core7_phase7_schema(conn)` now runs during `_init_db()`.
- New tables:
  - `employee_bank_accounts`
  - `employee_payroll_finance_profiles`
- New service:
  - `PayrollFinanceService`
- New admin endpoints:
  - `GET /dashboard/admin/employees/<employee_id>/payroll-finance`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/profile`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/bank-accounts`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/bank-accounts/<account_id>`
  - `POST /dashboard/admin/employees/<employee_id>/payroll-finance/bank-accounts/<account_id>/archive`
- Admin Employee Data Tab 6 modal now has a `Finance` tab with basic profile and bank account forms.

## Validation

- Bank account requires `account_number` and `account_holder_name`.
- Financial numbers are normalized by removing spaces, dots, and dashes.
- Financial numbers must be alphanumeric and 4-40 characters after normalization.
- Verification status must be one of:
  - `unverified`
  - `pending`
  - `verified`
  - `rejected`
- Payment method must be one of:
  - `bank_transfer`
  - `cash`
  - `other`
- Currency must be a three-letter uppercase ISO-style code.

## Masking

The detail API masks these fields by default:

- bank account number;
- tax number;
- BPJS Health number;
- BPJS Employment number.

Sensitive values can only be revealed through `reveal_sensitive=1`, which uses restricted employee permission checks.

## Primary Account Rule

When a bank account is saved as primary, any previous active primary account for the same employee is automatically unset. Archived bank accounts are also unset from primary.

## Tests

- `tests/test_employee_core7_phase7.py`

Covered:

- additive schema;
- admin UI tab exposure;
- profile update;
- bank account create/archive;
- default masking;
- single primary payroll account rule;
- validation failures.

## Next Step

Instruksi melanjutkan Phase 8 adalah urutan implementasi historis dan tidak berlaku
sebagai next step saat ini. Untuk pekerjaan Payroll GMI, gunakan
[roadmap aktif](../../06-EXECUTION/active-roadmaps/real-gmi-payroll.md).
