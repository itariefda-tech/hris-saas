---
title: Employee Import XLSX Phase 4 Validation and Preview
document_type: execution-evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-14
code_references:
  - services/employee/import_validation.py
  - migrations/20260814_employee_import_phase4.sql
  - app.py
  - tests/test_employee_import_phase4_validation_preview.py
---

# Employee Import XLSX — Phase 4 Validation dan Preview

Phase 4 menyediakan upload XLSX, private staging, validasi domain, dan preview
reload-safe tanpa jalur commit Employee. Scope ini sengaja berhenti pada status
`INVALID` atau `READY`; mutation Employee tetap milik Phase 5.

## Kontrak runtime

- `POST /dashboard/admin/employees/import/batches` melakukan streaming read dengan
  hard limit parser, CSRF, module, permission, dan tenant guard.
- `GET /dashboard/admin/employees/import/batches/<batch_id>` memulihkan summary dan
  maksimal 25 Employee preview yang field kontaknya termasking.
- endpoint `/issues` menyediakan filter severity dan pagination query tunggal.
- endpoint `/errors.xlsx` mengekspor issue aman dengan formula-injection escaping.
- batch ID dan storage key random/opaque; file tersimpan mode `0600` di private root.
- batch hanya dapat dibaca actor pembuat dalam tenant yang tepat.
- cleanup expiry menghapus hanya storage key batch terpilih, mengubah status menjadi
  `EXPIRED`, dan idempotent pada retry.

## Validasi

Pipeline menjalankan parser aman Phase 2, verifikasi signed manifest, exact current
reference snapshot, required fields, canonical Employee/child validators,
duplicate tenant dan duplicate workbook, parent-child linkage, primary registered
address, hierarchy self-reference, restricted permission, serta reference aktif.
Issue menyimpan stable code, lokasi bila tersedia, dan pesan tanpa raw restricted
value.

## Persistence dan no-mutation

Schema additive `employee_import_batches` dan `employee_import_issues` hanya
menyimpan metadata, masked preview, serta issue. Regression menghitung root dan
child Employee sebelum/sesudah preview valid dan invalid; seluruh count tetap.

## Evidence

- targeted Phase 4: `6 passed` termasuk route/CSRF dan maximum fixture;
- parser + template + validation Phase 2–4: `50 passed` dalam 66,63 detik;
- import Phase 1–4: `74 passed` dalam 57,29 detik;
- combined Employee/PKWT regression: `146 passed` dalam 484,64 detik;
- `py_compile` dan `git diff --check` lulus.

## Batas tersisa

- Tidak ada tombol commit, create Employee, assignment, login, invitation,
  attendance, payroll calculation, atau notification pada Phase 4.
- Browser UI import penuh tetap Phase 10; Phase 4 membuktikan HTTP/API reload flow.
- Phase 5 hanya boleh dimulai setelah instruksi pengguna berikutnya.
