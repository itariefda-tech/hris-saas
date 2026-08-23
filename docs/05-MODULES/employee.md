---
title: Employee
document_type: canonical
status: ACTIVE
module: employee
owner: employee
last_verified: 2026-08-24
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
  - services/employee/import_buffer.py
  - services/employee/import_approval.py
  - services/employee/import_operations.py
  - services/employee/validation.py
  - services/employee/permissions.py
  - migrations/20260710_employee_core7_phase2.sql
  - migrations/20260822_employee_import_review_buffer.sql
  - tests/test_employee_core7_phase13.py
  - tests/test_employee_import_phase2_secure_parser.py
  - tests/test_employee_import_phase3_template_generator.py
  - tests/test_employee_import_phase10_ui_operations.py
  - tests/test_employee_import_phase10_playwright_e2e.py
  - tests/test_employee_import_review_buffer_phase1.py
  - tests/test_employee_import_phase11_controlled_rollout.py
---

# Employee

Employee owns canonical person identity, personal profile, address, family/emergency contacts, employment/contracts/history, education/experience/certification, payroll-finance profile, compliance, additional information, documents, movement, rehire, and effective-date processing.

`services/employee/` is the preferred business boundary. Internal relations use `employee_id`; `employee_number` is the business identifier. Sensitive data requires permission-aware masking and server validation. History/lifecycle rows are additive; a UI status toggle cannot replace movement/rehire ownership.

Assignment is a separate downstream domain. Payroll profile data is not Payroll calculation authority. Status is `PARTIAL` because the broad runtime/test foundation exists while downstream convergence and environment-specific manual evidence remain bounded.

The Employee sidebar owns top-level navigation to List Employee, Add Employee,
Import XLSX, and Movement & Status. Those child links are the only parent navigation;
the List, Add, and Lookup workspaces do not repeat an Employee Management header or
parent tab strip. Internal tabs that organize a single form or workflow remain owned
by that workspace. The Add Employee parent tabs use the shared `hr-binder` shell;
its child tabs remain local to the form section they organize.

Employee Detail and the standalone Edit Employee form read the same canonical
Employee aggregate. Edit hydration starts from the root compatibility row and then
overlays canonical Personal, Address, Family/Emergency, Employment, latest
Education/Experience/Certification, Payroll-Finance, Compliance, Additional,
Medical, Skill, Language, and Document data. Consequently, a value visible in Detail
is prefilled in the corresponding Edit field. For repeatable collections the compact
Edit form intentionally shows the primary or latest record; the complete collection
remains owned by Detail. The unified Edit email and phone fields prefer Personal when
Personal and Employment contacts differ, and a successful save converges both
canonical profiles before redirecting to Employee Detail. Assignment/deployment
ownership remains separate and is not inferred from editable profile fields.

Employee import XLSX remains create-only and template-bound. Phase 0–10 are complete:
the field/storage contract is frozen, draft aggregate creation has one atomic service
owner, the XLSX parser is secure and database-neutral, and the signed tenant-bound
template generator is available through a guarded download endpoint, and upload,
private staging, validation, masked preview, issue persistence, and cleanup are
available without Employee mutation. Atomic/idempotent core batch commit now creates
only draft root, Personal, primary registered Address, and Employment through the
canonical coordinator. Family, emergency contacts, draft/inactive contracts, and
existing/intra-batch supervisor-manager hierarchy now commit in that same atomic
transaction. Additional domicile/other Addresses commit through canonical
`AddressService` in that same transaction without requiring Client, Site, Assignment,
or Deployment. Education, work experience, and certification now use the canonical
EducationExperienceService in the same transaction, with stable sort order and no
document IDs/files. Template v2 adds restricted Bank, non-transactional Payroll
Finance, and Legal Compliance through their canonical services. Restricted values
stay out of preview/result/audit, verification remains inactive, and KTP/NPWP/BPJS
have Legal Compliance as their single workbook owner with compatibility mirrors.
Financial identifiers accept Excel's single leading text-prefix apostrophe and
remove it before canonical validation/storage; unsupported characters remain blockers.
Validation rejects duplicate normalized `work_email` and `primary_phone` identities
inside the workbook before atomic commit starts.
For exact normalized duplicate `full_name` values, import keeps only the row with the
latest `join_date` (a later spreadsheet row breaks an equal-date tie), excludes child
rows for discarded employee numbers, and records an actionable preview warning. This
is intentionally not fuzzy person matching and does not merge existing Employees.
An approved 2026-08-22 workflow amendment introduces a tenant-scoped review buffer.
Validated XLSX rows become review candidates before they may create Employee Drafts.
The runtime upload path stages candidate/child payloads for 30 days and never creates
Employee rows. Exact normalized duplicate names retain the latest `join_date` as
`NEEDS_REVIEW`; older rows remain visible as `SUPERSEDED`. Reviewers can filter,
select, soft-reject, discard an entire unpromoted batch, or approve candidates in bulk.
Whole-batch discard is tenant-scoped and is denied while approval is processing or
after any Employee has been created. It deletes candidate/child payloads, validation
preview/issues, and the private XLSX while retaining a safe batch tombstone; it never
deletes Employee. Approval revalidates and promotes
each selected candidate in its own atomic transaction through the canonical Employee
coordinator; failure isolation, idempotency, audit events, reload persistence, tenant
isolation, and Chrome E2E are covered. Only `NEEDS_REVIEW` is approvable. Created
records remain draft/inactive with no User, Assignment, Attendance, or Payroll side
effect. Existing committed Employee rows are not retroactively moved.
Template v3 adds Additional Profile, Skills, Languages, and restricted Medical Notes
through `AdditionalInfoService` in the same atomic transaction. Medical values are
permission-gated and excluded from preview/result/issues/audit; private staging has
a 24-hour TTL and is deleted after commit/expiry. The dashboard workspace, browser
E2E, 25/100/500 load calibration, timing metrics, cleanup command, and conservative
stale-COMMITTING recovery are complete. Permanent medical purge remains a separate
legal/product decision. Phase 11 now has a default-off global emergency switch, a
package-independent per-tenant feature toggle owned by Owner Console Tool Builder,
read-only history under kill switch, rollout metrics/alerts,
disposable SQLite backup/restore rehearsal, and a 25-Employee local pilot. Real
development tenant `19` has also completed a canonical 25-Employee synthetic pilot
with actual pre-pilot SQLite backup, disposable restore verification, zero alerts,
and no operational provisioning side effect. Staging/production rollout and native
target-environment backup proof remain external gates in
`docs/06-EXECUTION/active-roadmaps/import_data_emplyee.md`.

The default download now uses template v4. Its primary contact columns are `email`
and `phone`, matching Add Employee; the parser maps them to canonical `work_email`
and `primary_phone` before domain validation. `personal_email` is absent from v4
because the Add Employee create flow exposes one required email and the old two-email
workbook was operationally ambiguous. V4 requires email, phone, and marital status
without compatibility placeholders, reports issues using v4 column names, adds
workbook-side entry validation and clearer partial-row instructions, and stores signed
manifest values explicitly as text. V1-v3 parsing and legacy fallback behavior remain
available only for existing signed workbooks.

An operationally filled v4 workbook proved a remaining compatibility boundary rather
than a domain-data defect: worksheet dimensions may be absent and spreadsheet/editor
processing may materialize large numbers of blank styled rows/cells. The current
parser can reject that structure before otherwise valid rows reach domain validation.
External rollout is therefore HOLD. The single active Employee Import roadmap now
contains Phase 12–18 for forensic non-PII reproduction, field/wording completeness,
generator workbook UX, physical-versus-effective parser limits, actionable issue UX,
cross-editor/security/performance regression, and controlled tenant UAT. Safe
formatting tolerance must never weaken formula/macro, tenant, permission, signature,
reference, identity, restricted-data, or business-value validation.
