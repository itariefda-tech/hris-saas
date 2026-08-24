---
title: Employee Import Phase 16 Actionable Error UX and Repair Guidance
document_type: evidence
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/import_validation.py
  - app.py
  - templates/dashboard/admin_employee_import.html
  - static/js/employee_import_phase10.js
  - static/css/employee_import_phase10.css
  - migrations/20260824_employee_import_phase16.sql
  - tests/test_employee_import_phase16_actionable_error_ux.py
  - tests/test_employee_import_phase10_playwright_e2e.py
---

# Employee Import Phase 16 — Actionable Error UX and Repair Guidance

## Status and scope boundary

Phase 16 selesai pada development lokal. Operator sekarang melihat hasil validasi
sebagai tiga kelompok: `Error wajib diperbaiki`, `Warning dapat ditinjau`, dan
`Normalisasi teknis aman`. Tidak ada nilai cell mentah atau nilai restricted ditambahkan
ke UI, API issue, laporan XLSX/CSV, telemetry, maupun audit.

Phase ini hanya memperjelas flow validasi/review buffer. Ia tidak mengubah
create-only/draft-only rule, tidak membuat Employee saat upload, tidak melonggarkan
parser/security/permission/reference validation, dan tidak mengubah policy approval
candidate. Migration additive hanya menyimpan acknowledgement warning milik actor
batch; tidak menyentuh Employee atau candidate.

Phase 13 Product/HR copy review dan Phase 14 manual cross-editor validation tetap
IN_REVIEW. Implementasi Phase 16 bukan release approval.

## Operator contract

Batch detail aman sekarang memuat tanpa membuka `__Manifest`:

- detected template version, Employee count, child-row count, safe-normalization count,
  duration, dan status reference tenant aktif;
- error/warning count dalam summary terpisah;
- rekomendasi template baru hanya untuk expired, unsupported, atau reference stale;
- issue dengan sheet/baris/kolom, label manusia, stable code, penyebab aman, dan
  langkah perbaikan;
- filter exact menurut severity, sheet, atau code, dengan pagination bounded;
- laporan XLSX dan CSV mengikuti filter aktif.

`field_label` berasal dari `FIELD_LABELS`; fallback hanya mengubah nama kolom teknis
menjadi teks judul dan tidak mengambil value workbook. `recommended_action` Phase 15
menyediakan action map: perbaiki cell, hapus/koreksi row parsial, pilih reference aktif,
koreksi duplicate, minta permission, atau unduh template baru.

`XLSX_CORRUPT` tetap hanya berasal dari parser untuk ZIP/XML/workbook yang benar-benar
tidak dapat dibaca. Dimension hilang dan styled blank row tetap memakai warning khusus
`WORKSHEET_DIMENSION_RECONSTRUCTED` dan `EMPTY_FORMATTED_ROWS_IGNORED`.

## Safe reports and acknowledgement

`GET /errors.xlsx` dan `GET /errors.csv` menerima filter `severity`, `sheet`, dan
`code`. Keduanya hanya membaca `safe_message`, metadata lokasi, label, dan action
tersanitasi. Semua field report dibungkus apostrophe bila diawali `=`, `+`, `-`, atau
`@`; CSV memakai UTF-8 BOM agar aman dibuka di Excel. Report tidak menyalin restricted
value atau raw uploaded cell.

Warning acknowledgement menggunakan endpoint tenant/actor-scoped:

```text
POST /dashboard/admin/employees/import/batches/<batch_id>/warnings/acknowledgement
```

Endpoint ini idempotent dan hanya menulis `warnings_acknowledged_at` serta
`warnings_acknowledged_by_user_id`. UI menonaktifkan checkbox setelah tersimpan,
sehingga acknowledgement tidak ditanya ulang sesudah reload. Selection candidate yang
eligible disimpan sebagai opaque candidate IDs dalam URL history (`selected`), dibatasi
50 dan divalidasi lagi terhadap batch/actor/status saat buffer dimuat; tidak memuat PII.

Approval tetap tidak tersedia bagi `BLOCKED` candidate karena selector hanya
mengaktifkan `NEEDS_REVIEW` belum expired. Error batch tetap invalid dan flow discard
tetap menjelaskan buffer/Employee existing secara terpisah.

## Verification

Semua test mutasi memakai SQLite dan private storage disposable.

```text
Phase 16 service/API/static/Phase 15 focused gate: 11 passed, 0 failed, 0 skipped
  - repair metadata, exact filter, XLSX/CSV formula escaping, redaction,
    acknowledgement, additive migration, zero Employee mutation, JS syntax,
    Python compile, dan diff check
Phase 16 Chromium warning + blocker/retry/reload/mobile/cross-tenant gate:
  2 passed, 0 failed, 0 skipped (125.92s)
```

Browser proof mencakup warning acknowledgement yang tetap setelah reload, screenshot
`phase16-warning-acknowledged.png` dengan data sintetis, candidate selection restore,
warning continuation melalui Review Buffer, blocker invalid state, retry, back/forward,
desktop/mobile overflow, focus/dialog, dan cross-tenant batch denial. Native controls,
`role=status`, `role=alert`, label form/table, serta keyboard-focus assertion workspace
tetap tercakup. Manual screen-reader audit tetap Phase 18 UAT concern.

## Residual risks and next recommendation

- Product/HR wording sign-off (Phase 13) tetap diperlukan.
- Excel macOS/Windows dan LibreOffice save/reopen validation (Phase 14/17) tidak dapat
  disimpulkan dari automation lokal.
- Phase 17 wajib menjalankan compatibility, hostile corpus, maximum-load, full
  regression, dan cross-editor matrix sebelum tenant UAT.
- Staging/production, target backup/recovery, dan rollout tetap HOLD.

Rekomendasi: **Phase 17 — Compatibility, Security, Performance, and Regression Gate**.
Priority tinggi karena repair sudah actionable tetapi semua editor dan batas workload
belum terbukti. Aman dikerjakan lokal dengan synthetic/disposable data; UAT/release
tetap membutuhkan gate Phase 13/14/17/18 dan persetujuan terpisah.
