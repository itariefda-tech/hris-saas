---
title: Employee Import Phase 15 Parser Resilience and Error Taxonomy
document_type: evidence
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/import_parser.py
  - services/employee/import_validation.py
  - services/employee/__init__.py
  - migrations/20260824_employee_import_phase15.sql
  - tests/test_employee_import_phase2_secure_parser.py
  - tests/test_employee_import_phase12_forensic_audit.py
  - tests/test_employee_import_phase15_parser_resilience.py
---

# Employee Import Phase 15 — Parser Resilience and Error Taxonomy

## Status and scope boundary

Phase 15 selesai pada development lokal. Missing worksheet dimension dan blank
formatted rows/cells yang tidak mempunyai nilai sekarang diperlakukan sebagai safe
in-memory structural normalization dengan warning, bukan generic corruption atau
false business-data resource rejection. Uploaded bytes, manifest, signature input,
dan nilai cell tidak ditulis ulang.

Perubahan ini tidak menerima workbook arbitrer dan tidak melemahkan create-only,
draft-only, tenant, signature, expiry, exact sheet/header, type, formula, macro,
relationship, reference, identity, permission, restricted-data, maupun domain
validation. Tidak ada Employee, User, Assignment, Attendance, atau Payroll yang dibuat
oleh parser/validation.

Phase 14 tetap IN_REVIEW secara terpisah. Pengguna mengonfirmasi template dapat
diunduh dan dibuka dengan nyaman pada 2026-08-24, tetapi memilih menunda validasi
manual. Editor/version, screenshot, leading-zero save/reopen, dropdown/error behavior,
dan LibreOffice belum dibuktikan. Instruksi melanjutkan Phase 15 tidak dianggap sebagai
release sign-off Phase 13/14.

## Behavior before and after

| Synthetic condition | Before Phase 15 | Phase 15 result |
| --- | --- | --- |
| Valid v4 | Parsed | Parsed tanpa normalization warning |
| Seluruh `<dimension>` worksheet dihapus | Generic `XLSX_CORRUPT` | Parsed; 18 `WORKSHEET_DIMENSION_RECONSTRUCTED` warnings |
| Satu styled/value-less row 3002 | `XLSX_RESOURCE_LIMIT_EXCEEDED` / `sheet_dimension` | Parsed; satu `EMPTY_FORMATTED_ROWS_IGNORED` warning |
| Cell berisi di row 3002 | Resource blocker | Tetap resource blocker `effective_row_index` |
| Cell berisi di luar kolom contract | Dapat terlewat oleh `zip()` | Blocker `CELL_OUTSIDE_CONTRACT` dengan sheet/row/column |
| Styled blank cell pada structural row 10001 | Belum mempunyai limit terpisah | Resource blocker `structural_row_index` |
| Formula di worksheet | Blocker saat parse cell | Fail-fast preflight `FORMULA_NOT_ALLOWED` |

## Accounting and security limits

Parser tidak lagi membandingkan `worksheet.max_row/max_column` yang dapat `None` atau
percaya penuh pada declared dimension. `ReadOnlyWorksheet.reset_dimensions()` hanya
mereset bounds di memory; actual XML row/cell nodes tetap menjadi sumber iterasi.

Telemetry membedakan:

- physical XML row/cell nodes;
- effective non-empty rows/cells;
- Employee rows;
- child rows;
- maximum effective row/column per sheet;
- reconstructed-dimension count;
- ignored empty-formatted-row count;
- safe-normalization count, parse duration, dan rejection class.

Business limits tetap 3.001 row per sheet, 4.000 effective total rows, 64 contract
columns, 100.000 non-empty cells, 500 Employee, 2.500 child, 10 MiB file, dan 30 detik
parse. Structural limits tambahan mencegah formatting noise menjadi DoS bypass:

| Structural limit | Value |
| --- | ---: |
| Row nodes per worksheet | 10.000 |
| Total row nodes | 50.000 |
| Cell nodes per worksheet | 200.000 |
| Total cell nodes | 300.000 |
| Maximum structural row index | 10.000 |
| Maximum structural column index | 256 |

ZIP entry, compressed/uncompressed byte, compression-ratio, unsafe relationship,
content-type, XML safety, merge, macro/ActiveX/OLE/external-link, and deadline checks
tetap aktif sebelum domain validation.

## Warning and error contract

Warning formatting baru stabil dan tidak memuat nilai Employee:

- `WORKSHEET_DIMENSION_RECONSTRUCTED`;
- `EMPTY_FORMATTED_ROWS_IGNORED`.

Parser error response mempertahankan field lama `ok`, `code`, `message`, dan `details`,
lalu menambah `rejection_class` serta `recommended_action`. Validation issue API dan
error workbook juga menambah `recommended_action` secara additive. Migration
`20260824_employee_import_phase15.sql` menambah parser telemetry pada batch serta
recommended action pada issue; runtime schema initializer melakukan equivalent
idempotent column check.

Row-level issue collection dibatasi maksimal 5.000. Jika issue berikutnya terpotong,
`ISSUE_COLLECTION_LIMIT_REACHED` memberi tindakan perbaikan dan tidak menyatakan data
valid. Security/structure blocker tetap fail-fast.

## Observed synthetic metrics

Angka berikut merupakan satu observasi lokal dengan fixture non-PII, bukan SLA:

| Case | Bytes | Parse seconds | Peak Python bytes | Physical rows/cells | Effective rows/cells | Employee/child | Normalizations |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Baseline v4 | 62.906 | 0,386837 | 951.954 | 126 / 568 | 126 / 521 | 1 / 1 | 0 |
| Missing dimensions | 62.679 | 0,371252 | 788.901 | 126 / 568 | 126 / 521 | 1 / 1 | 18 |
| Blank styled row | 62.921 | 0,445902 | 821.846 | 127 / 569 | 126 / 521 | 1 / 1 | 1 |

Semantic parsed sheets dan manifest pada dua normalization cases identik dengan
baseline. Preflight SHA-256 selalu dihitung dari uploaded bytes asli, dan persisted
private staging bytes terbukti byte-identical setelah validation.

## Verification

```text
Phase 15 targeted: 7 passed, 0 failed, 0 skipped
Parser/validation/forensic focused gate: 58 passed, 0 failed, 0 skipped
Employee Import Phase 1–15 non-browser: 176 passed, 0 failed, 0 skipped,
  1 browser test deselected dan dijalankan pada command terpisah
Employee Import browser gate: 5 passed, 0 failed, 0 skipped
Total disjoint final import gate: 181 passed, 0 failed, 0 skipped
Documentation gate: 335 Markdown passed, 0 broken link/duplicate authority/
  duplicate roadmap/metadata/stale-reference violation; documentation test 1 passed
```

Percobaan browser pertama gagal sebelum aplikasi diuji karena sandbox menolak bind
socket localhost (`PermissionError`). Root cause adalah environment permission; lima
test tersebut diulang dengan akses localhost terkontrol dan seluruhnya lulus.

Coverage mencakup malformed/hostile corpus, formula, ZIP/XML/resource limits,
missing/wrong dimensions, blank formatted rows, sparse business data, out-of-contract
cell, v1–v4 compatibility, domain/reference/identity/permission validation, Review
Buffer, UI service, reload/discard/approval browser flow, bounded issues, telemetry,
source-byte preservation, zero Employee mutation, dan migration rehearsal pada
SQLite disposable.

## Residual risks and next recommendation

- Product/HR wording sign-off Phase 13 belum tersedia.
- Phase 14 manual validation, save/reopen leading zero, screenshot, Excel version,
  dan LibreOffice belum tersedia.
- Phase 16 UI belum mengelompokkan error/warning/normalization atau menampilkan semua
  corrective action secara optimal.
- Cross-editor matrix, malformed-editor corpus yang lebih luas, dan performance gate
  final tetap Phase 17.
- Staging/production, native target migration/backup, tenant UAT, dan rollout tetap
  HOLD serta membutuhkan persetujuan terpisah.

Rekomendasi berikutnya adalah Phase 16 Actionable Error UX agar taxonomy dan
recommended action Phase 15 benar-benar terlihat jelas oleh operator. Aman dikerjakan
secara lokal; release/deployment tetap memerlukan seluruh gate Phase 13–18.
