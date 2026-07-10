# TODO - Employee Core 7 Live Resume

Last updated: 2026-07-10
Current phase: Phase 1 - Finalize Data Contract, complete
Main roadmap: `docs/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`

## Current Goal

Menerapkan Employee Core 7 secara bertahap dari dokumen 82. Sesi ini hanya mengerjakan Phase 0 sampai Phase 1.

## Live Progress

- [x] Membaca dokumen 82 bagian tujuan, scope, Core 7, prinsip data, UI/UX, role baseline, validation, audit, API direction, dan roadmap Phase 0-1.
- [x] Menetapkan batas kerja sesi: tidak membuat schema Core 7 baru, tidak refactor besar, tidak mengubah sidebar.
- [x] Phase 0 - audit repo dan safety baseline.
- [x] Membuat backup database development: `backups/presensi_employee_core7_phase0_20260710.db`.
- [x] Membuat `docs/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md`.
- [x] Membuat `docs/employee/EMPLOYEE_DEPENDENCY_MAP.md`.
- [x] Phase 1 - finalize data contract.
- [x] Membuat `docs/employee/EMPLOYEE_FIELD_DICTIONARY.md`.
- [x] Membuat `docs/employee/EMPLOYEE_DATA_MAPPING.md`.
- [x] Membuat `docs/employee/EMPLOYEE_VALIDATION_RULES.md`.
- [x] Validasi akhir.

## Validation Log

- [x] `python3 -m py_compile app.py`
- [x] Flask runtime Jinja load:
  - `dashboard/admin_employees.html`
  - `dashboard/client.html`
  - `dashboard/_hr_management_tabs.html`
  - `dashboard/_live_report_tabs.html`
- [x] `git diff --check`

Catatan: validasi Jinja standalone tanpa Flask app context gagal untuk `dashboard/client.html` karena filter runtime `ddmmyyyy` tidak tersedia di environment polos. Validasi diulang melalui `create_app().jinja_env` dan berhasil.

## Files Expected From This Session

```text
docs/employee/EMPLOYEE_CURRENT_STATE_AUDIT.md
docs/employee/EMPLOYEE_DEPENDENCY_MAP.md
docs/employee/EMPLOYEE_FIELD_DICTIONARY.md
docs/employee/EMPLOYEE_DATA_MAPPING.md
docs/employee/EMPLOYEE_VALIDATION_RULES.md
```

## Resume Notes

- Employee group UI implementation harus mengikuti Core 7, tetapi Phase 0-1 hanya mengunci fondasi dan kontrak.
- Assignment & Deployment tetap modul terpisah sesuai dokumen 82, bukan klasifikasi utama Core 7.
- Data sensitif harus dimasking dan permission-protected pada fase implementasi berikutnya.
- Jangan drop/rename kolom legacy `employees` pada Phase 2. Gunakan migration additive, backfill idempotent, dan fallback read.
- Field `nik` saat ini diperlakukan sebagai `employee_number`, bukan `national_id_number`.
- Field `site_id`, `client_id`, dan `branch_id` tetap compatibility/deployment fallback, bukan Core 7.

## Recommended Next Step

Review dan approve kontrak Phase 1 terlebih dahulu, terutama keputusan:

- `nik` menjadi `employee_number`.
- `email` tetap compatibility key untuk login, assignment, attendance, payroll, dan report.
- Assignment & Deployment tidak masuk Core 7.
- Sensitive fields wajib masking sebelum UI Core 7.

Setelah disetujui, lanjut ke Phase 2 - Database Foundation dengan migration additive, bukan refactor besar.
