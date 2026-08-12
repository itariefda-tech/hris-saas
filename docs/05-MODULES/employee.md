---
title: Employee
document_type: canonical
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md
  - docs/90-ARCHIVE/completed-roadmaps/employee/TODO-employee-data-tab6-live.md
  - docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md
code_references:
  - services/employee/core_service.py
  - services/employee/validation.py
  - services/employee/permissions.py
  - migrations/20260710_employee_core7_phase2.sql
  - tests/test_employee_core7_phase13.py
---

# Employee

Employee owns canonical person identity, personal profile, address, family/emergency contacts, employment/contracts/history, education/experience/certification, payroll-finance profile, compliance, additional information, documents, movement, rehire, and effective-date processing.

`services/employee/` is the preferred business boundary. Internal relations use `employee_id`; `employee_number` is the business identifier. Sensitive data requires permission-aware masking and server validation. History/lifecycle rows are additive; a UI status toggle cannot replace movement/rehire ownership.

Assignment is a separate downstream domain. Payroll profile data is not Payroll calculation authority. Status is `PARTIAL` because the broad runtime/test foundation exists while downstream convergence and environment-specific manual evidence remain bounded.

