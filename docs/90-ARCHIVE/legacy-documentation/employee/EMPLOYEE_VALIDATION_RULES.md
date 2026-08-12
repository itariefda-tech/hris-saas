---
title: "Employee Data Tab 6 - Validation Rules"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/employee.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Employee Data Tab 6 - Validation Rules

Last updated: 2026-07-10
Source roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 1 - Finalize Data Contract

## Global Rules

- Trim string input.
- Convert empty strings to null for optional fields.
- Store normalized enum values in database.
- Keep UI labels separate from stored values.
- Validate dates as ISO `YYYY-MM-DD` internally.
- Do not hard-delete employee records with historical attendance, payroll, assignment, document, or audit dependencies.
- All sensitive reads should be permission checked and audit ready.

## Required Rules

Current legacy create remains valid until later phases:

- `nik` required.
- `name` required.
- `email` required and must look like email.
- `no_hp` required.
- `address` required.
- `gender` required.
- `status_nikah` required.

Future Employee Data Tab 6 minimal create:

- `employee_number` required.
- `full_name` required.
- `primary_phone` required.
- `gender` required.
- `tenant_id` required.
- `employment_status` required.
- `work_email` required only when login/work email is created immediately.

Future active employee readiness:

- Core identity complete.
- Employment status not `draft`.
- Tenant/company scope exists.
- At least one active login or invitation path exists when the employee uses mobile attendance.
- Active assignment exists only when the employee needs attendance/deployment.

## Uniqueness Rules

| Field | Rule |
|---|---|
| employee_number | Unique per tenant |
| work_email | Unique per tenant when present |
| users.email | Unique according to current auth policy |
| national_id_number | Unique per tenant when present and verified |
| tax_number | Unique per tenant when present and verified |
| bank_account_number | Not globally unique; employee scoped with duplicate warning |
| primary_phone | Optional tenant scoped duplicate warning |

## Enum Rules

### gender

Allowed stored values:

```text
male
female
```

Legacy values must be mapped before storing in Employee Data Tab 6.

### marital_status

Allowed stored values:

```text
single
married
divorced
widowed
```

### employment_status

Allowed stored values:

```text
draft
active
probation
contract
permanent
suspended
resigned
terminated
retired
inactive
```

### employment_type

Allowed stored values:

```text
permanent
contract
probation
intern
daily
freelance
outsourced
```

### address_type

Allowed stored values:

```text
registered
domicile
other
```

### relationship

Allowed stored values:

```text
spouse
child
father
mother
sibling
guardian
other
```

### document and compliance verification_status

Allowed stored values:

```text
pending
verified
rejected
expired
```

## Format Rules

| Field group | Rule |
|---|---|
| Email | Lowercase, trim, validate format |
| Phone | Trim, allow Indonesian phone formats, normalize display consistently |
| Date | Must be valid date, stored as `YYYY-MM-DD` |
| Postal code | String of digits where applicable, keep leading zero |
| Bank account | Digits/string, strip spaces, never display full value by default |
| KTP/NIK identity | Prefer 16 digits for Indonesian KTP, but allow policy override for legacy cleanup |
| NPWP | Validate according to configured Indonesian NPWP policy; allow legacy cleanup notes |
| BPJS | Digits/string with policy-specific length warning |

## Date Rules

- `birth_date` must not be in the future.
- Employee age warning should trigger when `birth_date` implies under legal working age according to policy.
- `join_date` must be before or equal to `last_working_date` when both exist.
- `probation_start_date` must be before or equal to `probation_end_date`.
- Contract `start_date` must be before or equal to `end_date`.
- `expiry_date` before today should mark document/compliance as `expired` unless manually overridden by authorized HR/legal.

## Repeatable Record Rules

- One employee can have many addresses.
- One employee can have many family members.
- One employee can have many emergency contacts.
- One employee can have many education, work experience, certification, legal compliance, and document records.
- Only one primary emergency contact per employee.
- Only one primary payroll bank account per employee.
- Address primary rule should be one primary per employee, or one primary per address type if product decision requires it.

## Masking Rules

Default display masks:

| Field | Masking |
|---|---|
| national_id_number | Show last 4 digits only |
| family_card_number | Show last 4 digits only |
| tax_number | Show last 4 digits only |
| bank_account_number | Show bank name plus last 4 digits only |
| bpjs_kesehatan_number | Show last 4 digits only |
| bpjs_tk_number | Show last 4 digits only |
| address_line | Show city/province summary unless full address permission exists |
| medical_notes | Hidden unless restricted permission exists |
| document file_path | Never expose raw storage path in UI |

Full reveal requires:

- Explicit permission.
- Business reason in route/UI where appropriate.
- Audit event for sensitive reveal/export.

## Ownership Rules

| Field group | Owner |
|---|---|
| Root identity | HR |
| Login email/account | HR and IT/system |
| Personal contact | HR and employee self-service where enabled |
| Employment status/type | HR |
| Payroll finance | Payroll and HR |
| Legal compliance | HR/legal/payroll by compliance type |
| Documents | HR/legal/system uploader |
| Assignment/deployment | Assignment module owner, not Employee Data Tab 6 |

## Retention and Delete Rules

- Use soft delete for employee and child records.
- Keep audit metadata: `created_at`, `created_by_user_id`, `updated_at`, `updated_by_user_id`, `deleted_at`, `deleted_by`, `delete_reason`.
- Hard delete is only allowed for demo/test data or records with no transaction dependencies.
- Historical attendance, payroll, assignment, and audit references must remain readable after employee offboarding.

## Phase 2 Guardrails

- Do not drop legacy employee columns.
- Do not rename current form fields before adding compatibility mapping.
- Do not make Assignment & Deployment fields part of Employee Data Tab 6.
- Add tests for enum normalization, masking helpers, and backfill idempotency before exposing new UI.
