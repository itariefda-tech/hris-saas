---
title: Employee Import Phase 13 Field, Vocabulary, and Instruction Contract
document_type: reference
status: HISTORICAL
module: employee
owner: employee
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - templates/dashboard/partials/employee_create_form.html
  - tests/test_employee_import_phase13_contract.py
---

# Employee Import Phase 13 — Field, Vocabulary, and Instruction Contract

> Historical v4 contract evidence. The current template download is v5; use the
> canonical Employee module and runtime contract before changing import behavior.

## Status and decision

Phase 13 technical contract review selesai di local checkout. Header dan semantic
contract v4 tidak diubah; perubahan pada fase ini hanya memperjelas Instructions dan
mengunci evidence parity/ownership. Contract hash v4 tetap sama, signed v1–v3 tetap
kompatibel, dan tidak ada perubahan persistence, permission, atau provisioning.

Contract hash v4 yang dibekukan:
`ed01503ec81e1ff95bbfbbe11fb510e394e8f1498ed6d9e2058dc6827df17cd9`.

Status release: **IN_REVIEW**. Technical evidence sudah tersedia, tetapi review
Product/HR terhadap bahasa operator dan sign-off belum dilakukan. External rollout
tetap HOLD.

## Canonical flow and boundaries

```text
Add Employee field contract
  -> v4 workbook field/header contract
  -> parser normalization (email -> work_email, phone -> primary_phone)
  -> EmployeeImportValidationService
  -> canonical Employee services
  -> review buffer
  -> per-candidate Employee Draft promotion
```

Import tetap `create-only`. Workbook tidak boleh memuat Assignment, Deployment, Site,
Branch, Shift, Roster, Attendance, Payroll run, User, credential, atau document
binary. Import tidak mengaktifkan Employee dan tidak membuat side effect operasional.

## Add Employee parity

| Konsep | Add Employee | Import v4 | Keputusan |
| --- | --- | --- | --- |
| Business key | `employee_number` / NIP | `Employees.employee_number` | Satu parent key; child tidak memakai database ID |
| Nama | `name` | `full_name` | Alias UI/runtime dinormalisasi ke Employee canonical |
| Email utama | `email` | `email` | Satu email utama; parser menyimpan sebagai `work_email` |
| Telepon utama | `phone` | `phone` | Satu telepon utama; parser menyimpan sebagai `primary_phone` |
| Gender | `gender` | `gender` | Exact enum `male`/`female` |
| Status pernikahan | `marital_status` | `marital_status` | Required v4; tidak memakai placeholder |
| Alamat | form `address` required | `Addresses` registered primary | Intentional child-sheet difference; satu primary registered wajib |
| Status hasil | interactive create dapat masuk readiness flow | review/promotion membuat draft inactive | Import tidak provisioning |
| Email pribadi | tidak ada field terpisah pada Add Employee | `personal_email` tidak ada di v4 | Menghapus pilihan yang ambigu; v1–v3 legacy tetap dibaca |

## Sheet ownership and cardinality matrix

| Sheet | Purpose/cardinality | Required fields | Owner/validator | Permission |
| --- | --- | --- | --- | --- |
| `Employees` | satu row per Employee | `employee_number`, `full_name`, `email`, `phone`, `gender`, `marital_status` | EmployeeImportValidationService -> EmployeeCreateCoordinator | manage employee |
| `Addresses` | 0..N per Employee; tepat satu registered primary | `employee_number`, `address_type`, `address_line`, `is_primary`, `is_same_as_registered` | AddressService / `validate_address` | manage employee |
| `Family_Members` | 0..N per Employee | `employee_number`, `relationship`, `full_name` | FamilyService / `validate_family_member` | manage employee |
| `Emergency_Contacts` | 0..N per Employee | `employee_number`, `full_name`, `relationship`, `phone_number`, `priority_order` | EmergencyContactService / `validate_emergency_contact` | manage employee |
| `Contracts` | 0..N per Employee | `employee_number`, `contract_number`, `contract_type`, `start_date` | ContractService / `validate_contract` | manage employee |
| `Educations` | 0..N per Employee | `employee_number`, `institution_name` | EducationExperienceService / `validate_education` | manage employee |
| `Work_Experiences` | 0..N per Employee | `employee_number`, `company_name` | EducationExperienceService / `validate_work_experience` | manage employee |
| `Certifications` | 0..N per Employee | `employee_number`, `certification_name` | EducationExperienceService / `validate_certification` | manage employee |
| `Bank_Accounts` | 0..N per Employee | `employee_number`, `bank_name_fallback`, `account_number`, `account_holder_name` | BankAccountService / `validate_bank_account` | restricted Employee permission |
| `Payroll_Finance` | 0..1 profile per Employee | `employee_number` | PayrollFinanceService / `validate_payroll_finance_profile` | restricted Employee permission |
| `Legal_Compliance` | 0..N per Employee | `employee_number`, `compliance_type`, `document_number` | ComplianceService / `validate_compliance` | restricted Employee permission |
| `Additional_Profile` | 0..1 profile per Employee | `employee_number` | AdditionalProfileService / `validate_additional_profile` | manage employee |
| `Medical_Notes` | 0..1 profile per Employee | `employee_number` | MedicalNotesService / `validate_medical_notes` | restricted Employee permission |
| `Skills` | 0..N per Employee | `employee_number`, `skill_name` | SkillsService / `validate_skill` | manage employee |
| `Languages` | 0..N per Employee | `employee_number`, `language_name` | LanguageService / `validate_language` | manage employee |
| `Instructions` | one protected operator guide | `section`, `instruction` | EmployeeImportTemplateGenerator | system |
| `References` | one tenant-scoped exact-code snapshot | `reference_type`, `code`, `label` | EmployeeImportReferenceResolver | system/read-only |
| `__Manifest` | one veryHidden signed manifest | `key`, `value` | signed template boundary | system/read-only |

Every data sheet also has `example_only` as a system marker. `example_only=yes` is a
synthetic example and is ignored; an operator does not need to delete it. A real row
must use `example_only=no` (or the parser's boolean equivalent after normalization).

## Field contract policy

The v4 headers are the exact source of truth in `EMPLOYEE_IMPORT_V4_CONTRACT`. The
following policy applies to every active column and is asserted by
`tests/test_employee_import_phase13_contract.py`:

| Field class | Fields/sheets | Label and definition rule | Format/example | Validation and storage |
| --- | --- | --- | --- | --- |
| Parent identity | `employee_number` on Employees and all child sheets | Label `NIP / Employee Number`; stable Employee business key, never DB ID | Text; synthetic `EXAMPLE-001` | tenant-scoped duplicate/exists check; Employee root or child FK owner |
| Required Employee identity | `full_name`, `email`, `phone`, `gender`, `marital_status` | Indonesian operator label mirrors Add Employee; one concept per column | Text/enum; synthetic non-PII values | `prepare_import_employee_command`, canonical create validation, Employee tables |
| Employee optional profile | `birth_place`, `birth_date`, `religion`, `blood_type`, `nationality`, `secondary_phone` | Header snake_case with humanized label; optional means blank allowed, not arbitrary format | Text/date/enum; blank or synthetic example | Personal profile validator/service |
| Employment | `employment_type`, dates, `work_phone`, `project_or_division_name`, exact position/job-level/grade/supervisor/manager references | `project_or_division_name` is descriptive Employee employment data; it is not Assignment scope | Date `YYYY-MM-DD`, references use exact code | Employment validator/service; no activation or assignment |
| Repeatable child data | `Addresses`, `Family_Members`, `Emergency_Contacts`, `Contracts`, `Educations`, `Work_Experiences`, `Certifications`, `Skills`, `Languages` | Sheet name describes one owner; each row repeats the same parent key | Required child columns per matrix; optional sheet may be empty | Sheet validator plus duplicate/orphan/cardinality checks; canonical child service |
| Restricted data | `Bank_Accounts`, `Payroll_Finance`, `Legal_Compliance`, `Medical_Notes` | Red marker and privacy notice; values never copied to preview/error/audit | Text/date/decimal/enum according to header contract | Permission gate, restricted validator/service, masking/redaction |
| System/metadata | `example_only`, `Instructions`, `References`, `__Manifest` | Do not edit system fields/sheets; reference labels are display-only | Text/boolean/manifest | Parser, exact tenant reference snapshot, HMAC/expiry/tenant checks |

Column format is taken from the machine contract: `text`, `date`, `boolean`,
`integer`, `decimal`, or `manifest`. Dates are ISO `YYYY-MM-DD`; booleans are
`yes/no`; decimal values use a dot. Identifier-like values stay Text so leading
zeroes in NIP, phone, legal numbers, postal code, certificates, and accounts survive
spreadsheet round-trip. Optional fields may be blank but still must satisfy type,
reference, length, and business validation when supplied.

## Instruction and vocabulary decisions

- `Template Download` is the official create-only workbook endpoint. `Employee Export`
  is a reporting copy and must never be presented as an import source.
- `employee_number` is the only parent key. A database ID, email, name, or label is
  never accepted as a child relation key.
- `email` and `phone` are the primary contact concepts in v4. Legacy canonical names
  (`work_email`, `primary_phone`) exist only after parser normalization; v4 does not
  expose `personal_email`.
- `References.code` is the entered value. `References.label` helps a human choose but
  is not a free-text lookup key.
- `required`, `optional`, `restricted`, and `system marker` are distinct statuses.
  Optional never means “skip format or validation”; restricted means permission and
  redaction requirements; system means operator must not edit it.
- A blank unused row is fully empty. A partial child row is a blocker, not a request
  to guess missing values. Formulas, macros, embedded objects, and hidden-manifest
  edits are prohibited.
- Import output is inactive Employee + draft Employment after approved promotion. It
  does not activate, provision, assign, schedule, attend, or calculate payroll.

## Ambiguity register and resolution

| Ambiguity | Resolution | Phase |
| --- | --- | --- |
| `email` vs `work_email` vs `personal_email` | v4 exposes only `email`; parser maps to canonical `work_email`; v1–v3 compatibility remains | Frozen Phase 12/13 |
| `phone` vs `primary_phone` vs `work_phone` | v4 `phone` is primary personal contact; `work_phone` remains optional employment contact | Frozen Phase 13 |
| `address` in Add Employee vs import sheet | import uses `Addresses.address_type=registered` and `is_primary=yes`; one parent key | Frozen Phase 13 |
| Employee number vs database ID | employee number is the only workbook parent key | Frozen Phase 13 |
| `project_or_division_name` vs Assignment | descriptive Employment field only; deployment scope remains Assignment-owned | ADR-002 / Phase 13 |
| Example row | `example_only=yes` is ignored and does not need deletion | Generator/parser contract |
| Restricted values in preview | permission gate plus no raw restricted value in preview/error/audit | Existing security contract |

## Verification and reviewer gate

Technical gate:

```text
Phase 13 contract tests: 4 passed, 0 failed, 0 skipped
Import Phase 1–13 regression gate: 160 passed, 0 failed, 0 skipped
Documentation validator: 333 Markdown; broken links 0; duplicate authority/roadmap 0
```

Targeted command:
`PYTHONPATH=. .venv/bin/pytest -q -p no:cacheprovider tests/test_employee_import_phase13_contract.py`

Regression command covers `tests/test_employee_import_phase1_create_coordinator.py`
through Phase 11, Review Buffer, Phase 12, and this Phase 13 contract test. Static
verification also ran AST syntax checks for the generator/test, the documentation
validator, `tests/test_validate_docs.py`, and `git diff --check`.

The tests prove v4/Add Employee primary-field parity, intentional Assignment boundary,
complete sheet owner/cardinality/validator/permission matrix, operator-safe
Instructions, and one synthetic example per data sheet. They do not claim Product/HR
copy approval or cross-editor manual acceptance.

Required before marking Phase 13 COMPLETE:

1. Product/HR reviewer reads the Instructions and can explain the fill/upload/review
   flow without source code.
2. Reviewer confirms Indonesian labels, `NIP` terminology, restricted privacy notice,
   and the intentional v4 differences from Add Employee.
3. The approved copy is kept as the canonical wording before Phase 14 generator UX
   work begins.

No production, staging, customer, employee, payroll, or non-disposable database data
was used for this evidence.
