---
title: "Employee Data Tab 6 - Phase 9 Add On"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 9 Add On

Date: 2026-07-11

## Scope

Phase 9 implements additional employee information without mixing it into identity, payroll, or compliance tables.

Implemented:

- uniform sizes;
- physical data;
- repeatable skills;
- repeatable languages;
- general HR notes;
- restricted internal HR notes;
- restricted medical notes.

## Runtime Changes

- `_ensure_employee_core7_phase9_schema(conn)` now runs during `_init_db()`.
- New tables:
  - `employee_additional_profiles`
  - `employee_medical_notes`
  - `employee_skills`
  - `employee_languages`
- New service:
  - `AdditionalInfoService`
- New admin endpoints:
  - `GET /dashboard/admin/employees/<employee_id>/additional-info`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/profile`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/medical`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/<record_type>`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/<record_type>/<record_id>`
  - `POST /dashboard/admin/employees/<employee_id>/additional-info/<record_type>/<record_id>/archive`
- Admin Employee Data Tab 6 modal now has an `Additional` tab.

## Field-Level Permissions

Default detail responses hide sensitive fields:

- `internal_hr_notes` returns `[restricted]` when present;
- medical detail only returns `medical_clearance_status`, `last_medical_check_date`, and `restricted`.

Sensitive values require `reveal_sensitive=1`, which uses restricted employee permission checks.

## Validation

- `height_cm` must be within a reasonable positive range.
- `weight_kg` must be within a reasonable positive range.
- skill requires `skill_name`.
- language requires `language_name`.
- medical clearance status must be one of:
  - `unknown`
  - `fit`
  - `fit_with_restriction`
  - `unfit`
  - `pending`

## Tests

- `tests/test_employee_core7_phase9.py`

Covered:

- additive schema;
- admin UI tab exposure;
- profile and medical update;
- restricted response masking;
- reveal sensitive path;
- repeatable skills/languages;
- archive;
- validation failures.

## Next Step

Proceed to Phase 10 - Document Management after reviewing Phase 9. Keep Phase 10 focused on secure document metadata, upload/download, verification, confidentiality, audit, and soft delete.
