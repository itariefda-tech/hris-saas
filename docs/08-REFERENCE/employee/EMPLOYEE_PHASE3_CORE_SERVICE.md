---
title: "Employee Data Tab 6 - Phase 3 Core Service"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 3 Core Service

Last updated: 2026-07-10
Source roadmap: `docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 3 - Employee Core Service

## Scope Implemented

Phase 3 adds a backend service layer only. It does not build the full Employee UI and does not replace existing admin/client Employee routes yet.

Implemented services:

- `EmployeeService`
- `PersonalProfileService`
- `AddressService`
- `EmergencyContactService`
- `EmploymentService`

Supporting layer:

- standard service errors;
- DTO/schema validation;
- permission checks;
- injectable audit hook.

## Files

```text
services/employee/core_service.py
services/employee/errors.py
services/employee/permissions.py
services/employee/validation.py
tests/test_employee_core7_phase3.py
```

## Design Notes

- Services accept a `sqlite3.Connection` and do not require Flask request/render context.
- Actor permission can be passed as a simple dict/object with `role`, `tenant_id`, `id`/`user_id`, and `permissions`.
- Audit hook is injectable so runtime routes can bridge to existing audit logging later.
- Services read/write the additive Employee Data Tab 6 tables from Phase 2.
- Existing legacy routes remain unchanged in this phase.

## Guardrails

- Unauthorized update must raise `EmployeeServiceForbidden`.
- Invalid server-side payload must raise `EmployeeValidationError`.
- Missing employee must raise `EmployeeServiceNotFound`.
- Sensitive reveal/export is not implemented here; Phase 4 should connect masking and UI permissions before exposing restricted fields.

## Readiness Verdict

READY FOR PHASE 4 after tests pass.
