---
title: Employee Import XLSX Phase 9 Add On and Medical v3
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-16
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - services/employee/import_commit.py
  - services/employee/core_service.py
  - tests/test_employee_import_phase9_add_on_medical_v3.py
---

# Employee Import XLSX — Phase 9 Add On dan Medical v3

Phase 9 menambahkan Add On ke transaksi create-only Employee import yang sama.
Template terbaru adalah v3 dan menambahkan sheet restricted `Medical_Notes`; template
v1 dan v2 tetap dapat diparse untuk compatibility, tetapi tidak memperoleh Medical
secara implisit.

## Contract dan ownership

- `Additional_Profile` di-commit melalui `AdditionalInfoService.update_profile`.
- `Skills` dan `Languages` di-commit melalui
  `AdditionalInfoService.upsert_repeatable` dengan order `sort_order` canonical.
- `Medical_Notes` di-commit melalui `AdditionalInfoService.update_medical`.
- Seluruh mutation tetap berada dalam transaksi batch atomic yang caller-owned.
- Tidak ada schema/migration baru dan tidak ada record/file `employee_documents`.

## Privacy, permission, dan retention

Medical memakai dua gate existing: actor harus boleh manage Employee dan memiliki
permission restricted Employee (`employee.sensitive.view`, `employee.manage`, atau
`manage_employees_actions`; role owner/hr_superadmin mengikuti behavior canonical).
Tenant actor tetap wajib sama dengan tenant batch.

Nilai mentah medical tidak dimasukkan ke preview, issue, result, error workbook,
atau batch audit. Sanitizer audit service juga meredaksi seluruh field medical dan
`internal_hr_notes`. Audit batch hanya menyimpan count dan nama action.

Workbook staging tetap private dengan expiry 24 jam dan dihapus setelah commit atau
cleanup expiry. Setelah commit, Medical Notes menjadi bagian record Employee dan
mengikuti lifecycle/soft-delete Employee existing. Phase ini sengaja tidak menambah
purge permanen otomatis karena durasi retensi record medis memerlukan keputusan
legal/produk tenant dan purge merupakan operasi destruktif.

## Validation dan invariants

- maksimal satu Additional Profile dan satu Medical Notes per Employee;
- `height_cm` 30–260 dan `weight_kg` 2–350;
- medical clearance hanya `unknown`, `fit`, `fit_with_restriction`, `unfit`, atau
  `pending`;
- skill/language wajib bernama, duplicate logical case-insensitive ditolak, dan
  reload mengikuti `sort_order` lalu nama;
- exact sheet/header contract menolak tambahan document/file column;
- kegagalan pada child Add On terakhir me-rollback seluruh batch.

## Verification

Targeted Phase 9 plus compatibility template/generator gate: 25 passed, 0 failed,
0 skipped. Full Employee import Phase 1–9, Add On owner, dan PKWT gate: 126 passed,
0 failed, 0 skipped. Retention assertion yang diperketat setelah full collection
diulang terpisah: 1 passed.

## Batas berikutnya

Browser UI upload/preview/commit, operational recovery, dan controlled rollout tetap
milik Phase 10–11. Kebijakan purge medis permanen tetap membutuhkan persetujuan
produk/legal sebelum implementasi.
