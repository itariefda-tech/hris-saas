---
title: Employee Import XLSX Phase 6 Repeatable and Hierarchy
document_type: execution-evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-15
code_references:
  - services/employee/import_validation.py
  - services/employee/import_commit.py
  - tests/test_employee_import_phase6_repeatable_hierarchy.py
---

# Employee Import XLSX — Phase 6 Repeatable dan Hierarchy

Phase 6 memperluas transaksi atomic Phase 5 kepada `Family_Members`,
`Emergency_Contacts`, `Contracts`, serta supervisor/manager existing dan intra-batch.
Tidak ada schema baru; seluruh persistence memakai canonical Employee tables dan
service owners.

## Validation

- Parent employee number wajib berada pada sheet `Employees`.
- Family memakai logical duplicate key employee, relationship, name, dan birth date.
- Emergency contact menolak duplicate priority dan lebih dari satu primary.
- Contract menolak duplicate contract number per Employee; date ordering tetap
  memakai canonical validator.
- Supervisor/manager menerima active exact-tenant Employee atau Employee dalam batch
  yang sama.
- Cross-tenant, missing reference, self-reference, dan combined existing+batch cycle
  menjadi blocker dengan stable issue code dan lokasi.

## Commit order

Dalam transaksi `BEGIN IMMEDIATE` Phase 5:

1. seluruh draft core Employee dibuat melalui coordinator;
2. employee number baru dipetakan ke internal `employee_id`;
3. supervisor/manager diterapkan second-pass melalui `EmploymentService`;
4. Family dan Emergency dibuat melalui service canonical;
5. Contracts dibuat melalui `EmploymentService` dengan server-forced
   `contract_status=draft` dan `is_active=0`;
6. trace, sanitized batch audit, result, dan `COMMITTED` disimpan bersama.

Failure pada hierarchy atau repeatable row mana pun me-rollback root, child,
employment history, trace, audit, dan final state. Batch audit hanya menyimpan count,
employee ID, serta allow-list action; nama, phone, dan payload child tidak disimpan.

## Evidence

- targeted Phase 6: 7 passed mencakup existing/intra-batch hierarchy, reload,
  repeatable count, draft contract, PKWT no-side-effect, invalid preview, serta
  rollback child terakhir;
- Phase 4–6: 25 passed;
- import Phase 1–6: 94 passed pada full gate;
- combined Employee/PKWT: 166 passed dalam 622,93 detik;
- tidak ada migration Phase 6 karena schema canonical sudah mencukupi.

## Batas tersisa

Education, Work Experience, dan Certification tetap Phase 7. Position, job level,
grade, dan reports-to-position tetap ditolak pada scope ini. UI penuh tetap Phase 10.
