---
title: Recruitment
document_type: canonical
status: ACTIVE
module: recruitment
owner: recruitment
last_verified: 2026-09-12
verified_against_commit: worktree
supersedes: []
code_references:
  - services/recruitment.py
  - migrations/20260911_recruitment_applications.sql
  - templates/recruitment_apply.html
  - templates/dashboard/admin_recruitment.html
  - static/js/recruitment.js
  - static/js/recruitment_admin.js
  - tests/test_public_recruitment.py
---

# Recruitment

Recruitment owns public applicant intake and pre-employment review. Its canonical
aggregate is `recruitment_applications` with private document metadata in
`recruitment_documents`. An applicant is not an Employee, User, Assignment, roster
member, or Payroll subject.

The public `/recruitment/apply` workflow is tenant-bound, fixed to the Security Officer
position, and organized into Personal, Education, Experience, Security Competency,
Family/Emergency, Operational Readiness, Other Information, and Document sections.
Required submission controls include CSRF, a honeypot, idempotency, bounded rate
limiting, server-side field validation, file size/type/signature validation, and private
non-static storage (default `instance/recruitment_documents`). Applicant files have no public download route; tenant-scoped HR users with
Employee view permission may download them through an audited private endpoint.

HR reviews tenant-scoped candidates at `/dashboard/admin/recruitment`. The one-way
`Diterima` toggle is guarded by Employee add permission and a revision check. Acceptance
atomically creates exactly one canonical Employee aggregate through
`EmployeeCreateCoordinator`, keeps root `is_active = 0` and Employment status `draft`,
then records the Employee link on the application. Personal profile, registered address,
emergency contact, available family/education/experience/certification values, and
supported root compliance identifiers are handed off. Source documents remain in
Recruitment until HR verifies them; no User, credential, Assignment, Site placement,
activation, Attendance, or Payroll record is created.

The generated Employee number uses the immutable recruitment application number as a
safe draft identity. HR may complete canonical Employee data and follow normal readiness,
Position, Assignment, account provisioning, and activation workflows afterward.
