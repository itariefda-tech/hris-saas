---
title: Employee Import Phase 17 Compatibility Security Performance Gate
document_type: evidence
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - tests/test_employee_import_phase2_secure_parser.py
  - tests/test_employee_import_phase10_ui_operations.py
  - tests/test_employee_import_phase10_playwright_e2e.py
  - tests/test_employee_import_phase17_compatibility_gate.py
---

# Employee Import Phase 17 — Compatibility, Security, Performance, and Regression Gate

## Status

**IN_REVIEW — seluruh gate otomatis lokal lulus; bukti manual editor masih wajib.**

Phase ini tidak mengubah runtime contract atau melakukan deployment. Ia menambah
regression matrix untuk menutup evidence yang sebelumnya tersebar di Phase 2, 4, 5,
10, 12, 14, 15, dan 16. Semua workload memakai fixture non-PII, SQLite, dan private
storage disposable. Tidak ada Employee nyata, target environment, atau data eksternal
yang dimutasi.

## Automated compatibility matrix

| Editor/path | Evidence | Result |
| --- | --- | --- |
| Generator v1–v4 → parser | Blank signed workbook setiap contract | PASS |
| openpyxl save/reopen v1–v4 → parser | Sheet/header, signed manifest values, protection/state, dan validation count identik | PASS |
| openpyxl v4 → 32 Employee/full child sheets → validator | 32 Employee + 448 child rows, exact count, READY, zero Employee mutation | PASS |
| Missing dimensions + 20.000 styled blank rows | 4 sheet × 5.000 row; effective business data tetap 1 Employee + 1 Address | PASS warning-only |
| Excel macOS | Manual save/reopen/upload | PENDING manual evidence |
| Excel Windows | Manual save/reopen/upload | PENDING manual evidence |
| LibreOffice | Compatibility test atau approved unsupported decision | PENDING product/editor decision |

Openpyxl adalah compatibility harness, bukan substitusi bukti Excel/LibreOffice.
Tidak ada supported-editor claim untuk editor yang belum diuji manual.

## Security, resource, and data-integrity coverage

Regression non-browser mencakup 500 Employee/2.500 child, parser timeout, peak-memory
budget, 10 MiB/file-entry/ZIP/compression limits, 100.000 effective cells, row/column
contract, 501/2.501 and sparse/out-of-contract boundaries, formula, macro, ActiveX,
OLE, embedded/media, external relationship, encryption, traversal, ZIP bomb, malformed
XML/entity, duplicate header, manifest tamper, tenant/signature/expiry, stale reference,
restricted permission, duplicate identity, hierarchy, Review Buffer, commit, reload,
and no provisioning side effect.

The Phase 17 20.000-row corpus additionally proves safe normalization does not depend
on declared worksheet dimensions and does not accept non-empty data outside limits.
The existing Phase 15 hostile corpus and structural-limit tests remain fail-closed.

## Measured local results

| Gate | Result |
| --- | --- |
| Phase 17 focused compatibility gate | 6 passed, 0 failed, 0 skipped; 16.91s |
| Full Employee Import non-browser suite | 173 passed, 4 browser tests deselected, 0 failed; 500.75s |
| Chromium import suite | 4 passed, 0 failed, 0 skipped; 172.27s |
| Disjoint local total | 177 passed, 0 failed, 0 skipped |

The 20.000 styled-row corpus remained below the parser’s 30-second/128 MiB test
budget while preserving exact effective data and producing only
`WORKSHEET_DIMENSION_RECONSTRUCTED` plus `EMPTY_FORMATTED_ROWS_IGNORED` warnings.

## Operator presentation remediation (2026-08-24)

The Papertech v4 investigation found 18 accepted missing-dimension repairs alongside
four valid `EMPLOYEE_ALREADY_EXISTS` create-only blockers. Parser repair audit rows
remain persisted, but ordinary issue listing and XLSX/CSV repair reports now exclude
the two technical-normalization codes. Batch detail returns one aggregated,
non-actionable message stating that business values were not changed. This avoids
asking an operator to download a new template for an already accepted workbook.

`EMPLOYEE_ALREADY_EXISTS` now states that the conflict is with active tenant data,
that the create-only row should be removed when it targets an existing Employee, and
that an existing Employee change belongs to a separate update workflow. No existing
identifier value is exposed by either message or report.

## Required manual closure before Phase 18

1. Save/reopen and upload a fresh v4 workbook in Excel macOS, then record version,
   leading-zero identifiers, dropdown/error/protection behavior, and result.
2. Repeat the same controlled synthetic scenario in Excel Windows.
3. Test LibreOffice or obtain a Product/HR decision that it is unsupported; if
   unsupported, show that warning before an operator fills the workbook.
4. Complete pending Product/HR instruction-copy review from Phase 13 and Phase 14
   manual validation record.

Until these are complete, Phase 17 and external rollout remain HOLD. The next safe
action is collecting the above manual evidence; Phase 18 tenant UAT must not begin as
a release gate before Phase 17 is marked complete.
