---
title: Employee
document_type: canonical
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-08-16
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/completed-roadmaps/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md
  - docs/90-ARCHIVE/completed-roadmaps/employee/TODO-employee-data-tab6-live.md
  - docs/90-ARCHIVE/completed-roadmaps/employee/EMPLOYEE_MOVEMENT_STATUS_REHIRE_ROADMAP.md
code_references:
  - services/employee/core_service.py
  - services/employee/create_service.py
  - services/employee/import_parser.py
  - services/employee/import_template.py
  - services/employee/import_validation.py
  - services/employee/import_commit.py
  - services/employee/validation.py
  - services/employee/permissions.py
  - migrations/20260710_employee_core7_phase2.sql
  - tests/test_employee_core7_phase13.py
  - tests/test_employee_import_phase2_secure_parser.py
  - tests/test_employee_import_phase3_template_generator.py
---

# Employee

Employee owns canonical person identity, personal profile, address, family/emergency contacts, employment/contracts/history, education/experience/certification, payroll-finance profile, compliance, additional information, documents, movement, rehire, and effective-date processing.

`services/employee/` is the preferred business boundary. Internal relations use `employee_id`; `employee_number` is the business identifier. Sensitive data requires permission-aware masking and server validation. History/lifecycle rows are additive; a UI status toggle cannot replace movement/rehire ownership.

Assignment is a separate downstream domain. Payroll profile data is not Payroll calculation authority. Status is `PARTIAL` because the broad runtime/test foundation exists while downstream convergence and environment-specific manual evidence remain bounded.

Employee import XLSX remains create-only and template-bound. Phase 0–9 are complete:
the field/storage contract is frozen, draft aggregate creation has one atomic service
owner, the XLSX parser is secure and database-neutral, and the signed tenant-bound
template generator is available through a guarded download endpoint, and upload,
private staging, validation, masked preview, issue persistence, and cleanup are
available without Employee mutation. Atomic/idempotent core batch commit now creates
only draft root, Personal, primary registered Address, and Employment through the
canonical coordinator. Family, emergency contacts, draft/inactive contracts, and
existing/intra-batch supervisor-manager hierarchy now commit in that same atomic
transaction. Education, work experience, and certification now use the canonical
EducationExperienceService in the same transaction, with stable sort order and no
document IDs/files. Template v2 adds restricted Bank, non-transactional Payroll
Finance, and Legal Compliance through their canonical services. Restricted values
stay out of preview/result/audit, verification remains inactive, and KTP/NPWP/BPJS
have Legal Compliance as their single workbook owner with compatibility mirrors.
Template v3 adds Additional Profile, Skills, Languages, and restricted Medical Notes
through `AdditionalInfoService` in the same atomic transaction. Medical values are
permission-gated and excluded from preview/result/issues/audit; private staging has
a 24-hour TTL and is deleted after commit/expiry. Permanent medical purge remains a
separate legal/product decision. UI/E2E integration remains Phase 10 of
`docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md`.
