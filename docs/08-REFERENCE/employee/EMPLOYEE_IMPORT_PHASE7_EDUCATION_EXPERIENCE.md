---
title: Employee Import Phase 7 Education and Experience
document_type: evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-15
---

# Employee Import Phase 7 — Education & Experience

Phase 7 menambahkan `Educations`, `Work_Experiences`, dan `Certifications` ke commit
create-only yang sudah atomic. Semua mutation menggunakan `EducationExperienceService`
dan transaksi caller Phase 5; tidak ada owner domain, endpoint, atau migration baru.

## Contract yang terbukti

- Required field, year/date ordering, GPA, current employment, expiry, dan sort order
  divalidasi oleh validator canonical.
- Logical duplicate per Employee ditolak pada preview dan divalidasi ulang saat commit.
- `document_id` tidak tersedia dalam template dan dipaksa `NULL` secara defensif;
  Phase 7 tidak membuat record `employee_documents` atau file dokumen.
- Result/reload hanya mengembalikan count; audit batch hanya menyimpan count dan
  service action allow-list, tanpa education/experience/certification raw values.
- Kegagalan repeatable terakhir rollback root, semua child, trace, dan audit batch.

## Verification

- `PYTHONPATH=. .venv/bin/pytest -q tests/test_employee_import_phase7_education_experience.py tests/test_employee_core7_phase6.py`
  — 12 passed, 0 failed, 0 skipped, 61.42s.
- `python3 -m py_compile services/employee/import_commit.py services/employee/import_validation.py tests/test_employee_import_phase7_education_experience.py`
  — lulus.
- `PYTHONPATH=. .venv/bin/pytest -q tests/test_employee_import_phase*.py tests/test_employee_core7_phase*.py tests/test_pkwt*.py`
  — 152 passed, 0 failed, 0 skipped, 384.23s.
- Satu run pertama menemukan audit Phase 6 menerima key Phase 7 bernilai nol. Bentuk
  audit diperbaiki agar key kosong tetap dihilangkan; dua regression terkait lulus,
  lalu full gate diulang sampai seluruh 152 test green tanpa mengubah assertion lama.

## Batas tersisa

Phase ini tidak membuktikan restricted Payroll/Finance/Legal, Add On/Medical, atau
browser UI import. Phase 8 memerlukan security review serta persetujuan eksplisit
sebelum permission dan masking restricted data diimplementasikan.
