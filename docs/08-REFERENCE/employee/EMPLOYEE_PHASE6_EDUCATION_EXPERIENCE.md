---
title: "Employee Data Tab 6 - Phase 6 Education and Experience"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 6 Education and Experience

Date: 2026-07-10

## Scope

Phase 6 implements repeatable child records for:

- education;
- work experience;
- certification.

This phase keeps the implementation additive. It does not drop or rename legacy employee columns, and it does not implement Payroll/Finance, Legal/Compliance, Add On, or full Documents management.

## Runtime Changes

- `_ensure_employee_core7_phase6_schema(conn)` now runs during `_init_db()`.
- New tables:
  - `employee_educations`
  - `employee_work_experiences`
  - `employee_certifications`
- New service:
  - `EducationExperienceService`
- New admin endpoints:
  - `GET /dashboard/admin/employees/<employee_id>/education-experience`
  - `POST /dashboard/admin/employees/<employee_id>/education-experience/<record_type>`
  - `POST /dashboard/admin/employees/<employee_id>/education-experience/<record_type>/<record_id>`
  - `POST /dashboard/admin/employees/<employee_id>/education-experience/<record_type>/<record_id>/archive`
- Admin Employee Data Tab 6 modal now has an `Education` tab with basic forms and repeatable lists.

## Validation

- Education requires `institution_name`.
- Education `start_year` cannot be after `graduation_year`.
- GPA, when supplied, must be between 0 and 4.
- Work experience requires `company_name`.
- Work experience `start_date` cannot be after `end_date`.
- Current work experience clears `end_date`.
- Certification requires `certification_name`.
- Certification `issue_date` cannot be after `expiry_date`.
- `document_id` is optional and must be a positive integer when supplied.

## Archiving

Records are archived through soft delete fields:

- `deleted_at`
- `deleted_by`
- `delete_reason`

Archived records are excluded from the detail API response.

## Tests

- `tests/test_employee_core7_phase6.py`

Covered:

- additive schema;
- admin UI tab exposure;
- create/update/archive APIs;
- repeatable record response;
- invalid date/year range rejection.

## Next Step

Proceed to Phase 7 - Payroll and Finance Profile only after reviewing Phase 6. Keep Phase 7 limited to profile data, not payroll engine logic.
