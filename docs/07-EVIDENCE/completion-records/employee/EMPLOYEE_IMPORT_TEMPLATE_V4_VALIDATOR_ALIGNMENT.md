---
title: Employee Import Template v4 Validator Alignment
document_type: evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-23
verified_against_commit: worktree
authority: evidence-only
supersedes: []
code_references:
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - services/employee/import_commit.py
  - services/employee/import_approval.py
  - app.py
  - tests/test_employee_import_phase3_template_generator.py
  - tests/test_employee_import_phase4_validation_preview.py
---

# Employee Import Template v4 Validator Alignment

## Audit finding

The Add Employee form requires one `email`, one `phone`, gender, marital status,
employee number, name, and address. Template v3 instead exposed `work_email`,
`personal_email`, `primary_phone`, and `secondary_phone`. The import adapter then
created deterministic placeholder values when work email, primary phone, or marital
status was blank. This allowed a structurally valid workbook to reach review with
business-required values absent. Manifest cells were also written with general cell
typing, increasing the chance that spreadsheet software converted ISO timestamps to
Excel serial dates.

Optional child sheets remain another common operator error source: a partially filled
row is a real row, so its sheet-specific required columns must be present. Assignment,
employment exit lifecycle, and document binary fields remain intentionally outside
the create-only Employee import contract.

## Implemented correction

- default download and audit metadata now use signed template v4;
- `Employees.email` and `Employees.phone` match Add Employee terminology;
- parser normalization maps them to canonical `work_email` and `primary_phone`;
- `personal_email` is absent from v4, removing the ambiguous second email request;
- missing email, phone, and marital status are blocking errors in v4;
- fallback placeholders remain scoped to v1-v3 compatibility only;
- validation issues use v4-facing `email` and `phone` column names;
- Excel entry validation and explicit instructions cover core required fields and
  incomplete optional rows;
- manifest keys and values are forced to text before save;
- exact v1-v3 parsing remains supported and regression-tested.

## Remaining controlled boundaries

- current-tenant duplicate identity, active references, sensitive-data permission,
  and template expiry can still correctly block an upload;
- tenant UAT must use a freshly downloaded v4 template;
- file/document upload stays in Document Management after Employee creation;
- site and workforce scope stay in Assignment & Deployment;
- status exit dates and reasons stay in Movement & Status.

## Verification

- Employee import non-browser regression: 160 passed, 0 failed, 0 skipped.
- Employee import Chromium/Playwright E2E: 4 passed, 0 failed, 0 skipped.
- Employee Core7 and PKWT downstream regression: 51 passed, 0 failed, 0 skipped.
- Documentation validator: 1 passed, 0 failed, 0 skipped.
- Python compilation and `git diff --check`: passed.

One runtime regression and two stale UI assertions were found and corrected during
the gate. Buffered-candidate approval did not carry the source batch
`template_version` into its internal workbook, which caused a valid v4 candidate to
fail promotion. The version is now loaded from the batch before commit validation.
The UI assertions described toolbar/export markup that runtime had already replaced;
the tests now assert the canonical markup.
