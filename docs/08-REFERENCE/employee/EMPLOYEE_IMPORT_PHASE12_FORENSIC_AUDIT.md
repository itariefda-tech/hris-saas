---
title: Employee Import Phase 12 Forensic Audit and Contract Freeze
document_type: evidence
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-08-24
verified_against_commit: worktree
code_references:
  - app.py
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - templates/dashboard/admin_employee_import.html
  - tests/test_employee_import_phase12_forensic_audit.py
  - tests/fixtures/employee_import/phase12_forensic_cases.json
---

# Employee Import Phase 12 — Forensic Audit and Contract Freeze

> Historical runtime note (2026-08-24): bagian yang menyebut missing dimension dan
> blank styled row sebagai current rejection merekam behavior sebelum Phase 15.
> Phase 15 kini menerima dua fixture tersebut dengan warning terstruktur tanpa
> melemahkan security/resource blocker. Lihat
> [Employee Import Phase 15 parser resilience](EMPLOYEE_IMPORT_PHASE15_PARSER_RESILIENCE.md).

## Status and boundary

Phase 12 selesai sebagai audit/test-fixture/documentation gate pada checkout lokal.
Tidak ada perubahan Employee, database non-disposable, deployment, upload workbook
operasional, atau pelemahan validator. Phase ini membuktikan sumber false rejection
dan membekukan boundary untuk Phase 13–18; perubahan parser/generator ditunda ke fase
yang memiliki scope tersebut.

## Traceability

Flow yang diaudit:

```text
GET /dashboard/admin/employees/import/template.xlsx
  -> EmployeeImportTemplateGenerator(contract v4)
  -> signed XLSX workbook
  -> spreadsheet round-trip / manual cell entry
  -> POST /dashboard/admin/employees/import/batches
  -> EmployeeImportValidationService.upload_and_validate()
  -> preflight_employee_import_xlsx()
  -> parse_employee_import_xlsx()
  -> domain/reference validation and redacted issue persistence
  -> Review Buffer candidate
```

Promotion tetap berada di flow terpisah: reviewer memilih kandidat `NEEDS_REVIEW`,
approval membuat Employee Draft secara atomic per kandidat, dan Employee tidak pernah
menjadi Assignment/User/Attendance/Payroll secara otomatis.

Template Download dan Employee Export juga tetap berbeda:

- Template Download: `/dashboard/admin/employees/import/template.xlsx`, workbook
  kosong/versioned dengan manifest/signature dan sheet resmi untuk diisi.
- Employee Export: endpoint export directory existing, salinan data untuk laporan;
  bukan sumber template import dan tidak boleh dipakai sebagai workbook import.

## Deterministic synthetic reproduction

Fixture [phase12_forensic_cases.json](../../../tests/fixtures/employee_import/phase12_forensic_cases.json)
dan test [test_employee_import_phase12_forensic_audit.py](../../../tests/test_employee_import_phase12_forensic_audit.py)
memakai nilai synthetic tanpa nama, kontak, rekening, legal, medical, credential, atau
workbook user. Baseline generated v4 yang di-round-trip lalu diisi satu row synthetic
terukur sebagai berikut; angka duration adalah observasi test, bukan SLA:

| Metric | Baseline synthetic v4 |
|---|---:|
| File size | 55,453 bytes |
| ZIP entries | 80 |
| ZIP uncompressed size | 242,938 bytes |
| Worksheet XML total | 78,176 bytes |
| Employees physical rows | 3 (header, example, one data row) |
| Effective imported Employee rows | 1 (`example_only=yes` diabaikan) |
| Non-empty cells reported by parser | 488 |
| Parse duration observed | 0.226315 seconds |
| Peak Python memory observed | ~1.1 MiB (`tracemalloc`, run-dependent) |

Two mutations reproduce the operational boundary without copying its workbook:

1. **Missing worksheet dimension** — remove the `<dimension>` element from worksheet
   XML. `openpyxl` cannot provide a usable physical dimension; the current parser
   catches the resulting failure as generic `XLSX_CORRUPT` with no sheet/row detail,
   before domain validation. This is an observability and false-rejection boundary,
   not evidence that the synthetic Employee data is invalid.
2. **Blank styled rows/cells** — append a value-less styled row `3002` and update the
   worksheet dimension to include it. Physical rows increase while effective imported
   data remains one Employee; the current parser rejects first with
   `XLSX_RESOURCE_LIMIT_EXCEEDED` / `sheet_dimension` because it uses
   `worksheet.max_row` before skipping blank rows.

The tests assert the current behavior explicitly so a future tolerance change cannot
silently alter the contract. The safe target for later phases is
`formatting-tolerant, data-strict, security-strict`: ignore only demonstrably cosmetic
noise, preserve business-value validation, and preserve all security boundaries.

## Version and sheet inventory

| Contract | Sheet count | Difference | Status |
|---|---:|---|---|
| v1 | 16 | Base contract | Supported compatibility |
| v2 | 17 | Adds `Bank_Accounts` | Supported compatibility; restricted |
| v3 | 18 | Adds `Medical_Notes` | Supported compatibility; restricted |
| v4 | 18 | Same sheet set as v3; `Employees.work_email` -> `email`, `primary_phone` -> `phone`; removes `personal_email` | Current Template Download |

All versions use the same parent key contract: `employee_number`. Sheet categories are
`metadata` (`Instructions`, `References`), `employee` (`Employees`), `child` (all
repeatable Employee-owned records), and `manifest` (`__Manifest`, veryHidden). No
Assignment, Site, Client, Branch, Shift, Roster, Attendance, Payroll run, or document
binary sheet is active in the import contract.

## Field/owner/validator matrix

The matrix is contract-driven and checked for every active v1–v4 column by the Phase 12
test. No active column is allowed to have an `UNKNOWN` owner or validator.

| Sheet class | Active owner | Validator/guard | Requirement policy |
|---|---|---|---|
| `Employees` | `EmployeeImportValidationService` -> `EmployeeCreateCoordinator` | required-column contract, typed parser, canonical Employee validation, duplicate/identity checks | v1–v3 require `work_email` and `primary_phone`; v4 presents `email` and `phone`; `full_name`, `employee_number`, `gender`, and `marital_status` remain required |
| `Addresses` | `AddressService` | `validate_address` | registered primary is required by domain flow; child row must be complete |
| `Family_Members` | `FamilyService` | `validate_family_member` | optional repeatable child; complete row when present |
| `Emergency_Contacts` | `EmergencyContactService` | `validate_emergency_contact` | optional repeatable child; complete row when present |
| `Contracts` | `ContractService` | `validate_contract` | optional repeatable child; complete row when present |
| `Educations`, `Work_Experiences`, `Certifications` | `EducationExperienceService` | corresponding canonical validator | optional repeatable child; complete row when present |
| `Bank_Accounts`, `Payroll_Finance` | Payroll/Finance Employee service boundary | `validate_bank_account`, `validate_payroll_finance_profile` plus restricted permission | restricted; masked preview and no raw audit value |
| `Legal_Compliance` | `ComplianceService` | `validate_compliance` plus restricted permission | restricted; policy-dependent requiredness |
| `Additional_Profile`, `Medical_Notes` | canonical Add-on/Medical service boundary | `validate_additional_profile`, `validate_medical_notes` plus restricted permission for medical | optional; restricted medical values never enter preview |
| `Skills`, `Languages` | canonical repeatable Employee service boundary | `validate_skill`, `validate_language` | optional repeatable child; complete row when present |
| `Instructions`, `References`, `__Manifest` | system/template generator | signature, reference, manifest, and structure guards | system-derived; operator does not edit or use as Employee data |

Required sets are taken from `REQUIRED_COLUMNS` and translated by
`required_columns_for_contract()` for v4. Column type is explicit (`text`, `date`,
`boolean`, `integer`, `decimal`, or `manifest`) for every active contract column.

## Behavior classification frozen for next phases

| Class | Examples | Phase 12 decision |
|---|---|---|
| Safe formatting normalization | trim text; accepted date/boolean representations already in contract; legacy v1–v3 fallback warnings | Allowed only when deterministic and surfaced; never for v4 required contact values |
| Warning-only | exact normalized duplicate-name resolution with latest join date; legacy placeholder/fallback path; review-buffer compatibility warning | Preserve audit code/message and corrective action; no silent business merge |
| Row blocker | missing required field, invalid enum/date/phone/email, malformed child row, duplicate identity, invalid reference | Reject row with sheet/row/column and safe repair action |
| Batch/structure blocker | wrong sheet/header/order, manifest/version/expiry issue, invalid workbook container, formulas, unsupported content | Reject before Employee mutation; do not downgrade to warning |
| Security/resource blocker | macro/ActiveX/OLE/external link, tenant/signature mismatch on strict path, ZIP/file/row/cell/text/time limits | Fail closed; never normalize or expose restricted values |
| Formatting-noise candidate for later hardening | missing dimension, blank styled rows/cells, harmless editor metadata | Phase 12 records reproduction only. Phase 15 may make handling warning/tolerant after physical/effective limits and security review |

## Drift and decisions

1. Runtime, schema, and tests are authoritative. The older field dictionary still
   lists `personal_email`, but current v4 intentionally removes it and maps the Add
   Employee primary contact names to `email`/`phone`. This is a versioned compatibility
   distinction, not a second v4 owner.
2. The upload audit action in `app.py` is still named `validate_preview_v3` while the
   download and parser serve v4. Existing history must remain readable; renaming this
   action is deferred until a compatibility-safe audit taxonomy change is planned.
3. The parser currently reports missing-dimension failures generically and counts
   physical dimensions before effective rows. This is a confirmed Phase 12 finding,
   not a reason to remove limits or bypass preflight. Hardening belongs to Phase 15.
4. The current v4 template generator includes an example row and explicit instruction
   that `example_only=yes` is ignored. A blank row must still be fully empty; copied
   styles alone must not cause a business-value blocker after the later tolerance
   change.

## Security and resource boundary freeze

The following limits remain unchanged during Phase 12 and cannot be relaxed merely to
accept a workbook: 10 MiB file, 256 ZIP entries, 50 MiB total uncompressed data, 20 MiB
per entry, compression ratio 100, 18 sheets, 3,001 rows per sheet, 4,000 total physical
rows, 64 columns, 100,000 non-empty cells, 10,000 text characters, 500 Employee rows,
2,500 child rows, and 30 seconds parse time. Phase 15 must separate physical/effective
accounting without weakening macro/formula/tenant/signature/reference/permission or
DoS controls.

## Verification and exit

```text
Phase 12 targeted forensic gate: 5 passed, 0 failed, 0 skipped
Import Phase 1–12 regression gate: 156 passed, 0 failed, 0 skipped
```

The gate covers valid v4 baseline, missing dimension, blank styled row, tenant/mutation
neutral fixture safety, and v1–v4 owner/type/required matrix completeness. No production
or non-disposable data was used. The broader regression includes create coordinator,
secure parser, template generator, validation/preview, repeatable/restricted/add-on
imports, Review Buffer, UI operations, and controlled-rollout regression.

Phase 12 exit is local audit completion. Before Phase 13 implementation, the owner
should review the frozen v4 vocabulary and the deferred audit-action rename decision.
Phase 13 may proceed on field completeness and instruction wording; parser/generator
behavior changes remain out of scope until their own checklist and regression evidence
are executed.
