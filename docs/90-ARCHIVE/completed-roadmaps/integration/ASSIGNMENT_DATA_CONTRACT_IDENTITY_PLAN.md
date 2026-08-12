---
title: "Assignment Data Contract And Identity Plan"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/assignment.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Assignment Data Contract And Identity Plan

Date: 2026-07-18

Status: STAGE 8 complete. Local DB has 0 blockers and 1 branch compatibility warning.

## Outcome

Assignment should become the historical operational-placement authority through an additive identity contract. The current `employee_user_id` bridge must remain compatible until all active consumers are migrated, but new Assignment service/runtime work should resolve and persist canonical employee identity through `employees.id` and current employment context from `employee_employments`.

This plan intentionally stops before schema/backfill implementation. It defines the contract, validation rules, data-quality checks, and backfill sequence required before service integration. Phase 2A has now added a read-only report command for these checks.

## Canonical Identity Contract

| Contract field | Source | Status | Rule |
| --- | --- | --- | --- |
| `assignment.employee_id` | `employees.id` | Added as nullable additive field | Canonical employee identity for Assignment. Nullable during compatibility window, required after backfill hardening. |
| `assignment.employee_user_id` | `users.id` | Existing field | Compatibility identity for current consumers. Keep until route/helper/test consumers are migrated. |
| `assignment.employment_id` | `employee_employments.id` | Optional future additive field | Captures the employment record active when assignment starts. Useful for rehire/employment-period correctness. |
| `assignment.tenant_id` | `employee_employments.tenant_id` or site/client scope | Existing/additive depending current DB | Must match employee employment scope and site/client scope when available. |
| `assignment.client_id` | `sites.client_id` | Existing denormalized/snapshot field | Derived from canonical `site_id`. Do not allow manual conflict with site client. |
| `assignment.site_id` | `sites.id` | Existing field | Canonical operational location. Required for active assignment. |
| `assignment.branch_id` | Compatibility alias/snapshot | Existing field | Compatibility-only. Never source of truth. Do not use to choose operational location. |

## Identity Resolution Rules

### Read Path

1. If `assignments.employee_id` exists and is populated, use it as canonical employee identity.
2. If `employee_id` is missing but `employee_user_id` exists, resolve through `users.email`.
3. Match `users.email` to `employees.email` first.
4. If no `employees.email` match exists, match `users.email` to `employee_employments.work_email`.
5. If multiple employees match the same normalized email, mark the assignment as unresolved and require manual remediation.
6. If tenant scope exists, prefer the employee employment row whose `tenant_id` matches assignment/site/client scope.
7. Keep returning `employee_user_id` for legacy consumers until all old callers are migrated.

### Write Path

1. New service-backed writes must accept canonical `employee_id`.
2. During compatibility window, service may also accept `employee_user_id` but must resolve and store `employee_id`.
3. If both `employee_id` and `employee_user_id` are supplied, they must map to the same normalized email and tenant scope.
4. If the mapping is ambiguous, reject the write with validation status `identity_ambiguous`.
5. If no employee record exists, do not create an authoritative assignment; use pending assignment flow or explicit employee provisioning first.

### Rehire Path

1. Rehire creates or reactivates employee/employment state first.
2. Assignment apply receives the newly active `employee_id` and employment context.
3. Assignment service creates a new operational placement period; it must not attach the new rehire assignment to an old inactive employment period.
4. Existing `integration_status` remains visible until assignment/account/payroll hooks are fully applied.

## Site And Branch Contract

### `site_id`

`site_id` is canonical for operational placement. Assignment must use `sites.id` as the only operational location selector.

Rules:

- Active assignments require a valid `site_id`.
- `client_id` is derived from `sites.client_id` when the site has a client.
- If submitted `client_id` conflicts with `sites.client_id`, reject or overwrite according to service policy, but record the decision in audit payload.
- Site inactive/default/internal flags may be used for validation, but do not create a separate location master.

### `branch_id`

`branch_id` is compatibility-only. It can be kept for old reports or legacy UI labels, but it must not drive runtime assignment placement.

Rules:

- Do not create new branch authority.
- Do not use `branches` to resolve assignment target location.
- If retained, `branch_id` should be treated as a historical compatibility snapshot.
- New service code should prefer `site_id` and expose branch label only through a compatibility presenter.
- Any backfill that sets `branch_id` must be documented as compatibility metadata, not source-of-truth repair.

## Data-Quality Checks Before Migration

Run these checks in a read-only report before any schema migration or backfill. The queries are intentionally written as planning SQL and may need minor adjustment for the active SQLite connection helpers.

### Duplicate Or Ambiguous Emails

```sql
SELECT lower(email) AS normalized_email, COUNT(*) AS user_count
FROM users
WHERE email IS NOT NULL AND trim(email) <> ''
GROUP BY lower(email)
HAVING COUNT(*) > 1;
```

```sql
SELECT lower(email) AS normalized_email, COUNT(*) AS employee_count
FROM employees
WHERE email IS NOT NULL AND trim(email) <> ''
GROUP BY lower(email)
HAVING COUNT(*) > 1;
```

```sql
SELECT lower(work_email) AS normalized_work_email, COUNT(*) AS employment_count
FROM employee_employments
WHERE work_email IS NOT NULL AND trim(work_email) <> '' AND deleted_at IS NULL
GROUP BY lower(work_email)
HAVING COUNT(*) > 1;
```

### Assignment Identity Mapping

```sql
SELECT a.id AS assignment_id, a.employee_user_id, u.email
FROM assignments a
LEFT JOIN users u ON u.id = a.employee_user_id
WHERE u.id IS NULL;
```

```sql
SELECT
    a.id AS assignment_id,
    a.employee_user_id,
    u.email AS user_email,
    COUNT(DISTINCT e.id) AS employee_matches
FROM assignments a
JOIN users u ON u.id = a.employee_user_id
LEFT JOIN employees e ON lower(e.email) = lower(u.email)
GROUP BY a.id, a.employee_user_id, u.email
HAVING COUNT(DISTINCT e.id) <> 1;
```

```sql
SELECT
    a.id AS assignment_id,
    a.employee_user_id,
    u.email AS user_email,
    COUNT(DISTINCT ee.employee_id) AS employment_email_matches
FROM assignments a
JOIN users u ON u.id = a.employee_user_id
LEFT JOIN employee_employments ee
    ON lower(ee.work_email) = lower(u.email)
   AND ee.deleted_at IS NULL
GROUP BY a.id, a.employee_user_id, u.email
HAVING COUNT(DISTINCT ee.employee_id) > 1;
```

### Site And Client Consistency

```sql
SELECT a.id AS assignment_id, a.site_id
FROM assignments a
LEFT JOIN sites s ON s.id = a.site_id
WHERE s.id IS NULL;
```

```sql
SELECT
    a.id AS assignment_id,
    a.client_id AS assignment_client_id,
    s.client_id AS site_client_id
FROM assignments a
JOIN sites s ON s.id = a.site_id
WHERE a.client_id IS NOT NULL
  AND s.client_id IS NOT NULL
  AND a.client_id <> s.client_id;
```

### Branch Compatibility Review

```sql
SELECT
    a.id AS assignment_id,
    a.site_id,
    a.branch_id,
    s.name AS site_name
FROM assignments a
JOIN sites s ON s.id = a.site_id
WHERE a.branch_id IS NOT NULL
  AND a.branch_id <> a.site_id;
```

```sql
SELECT COUNT(*) AS branch_equals_site_rows
FROM assignments
WHERE branch_id IS NOT NULL
  AND site_id IS NOT NULL
  AND branch_id = site_id;
```

### Pending Assignment Identity Risk

```sql
SELECT
    lower(pa.employee_email) AS normalized_email,
    COUNT(DISTINCT e.id) AS employee_matches,
    COUNT(DISTINCT u.id) AS user_matches
FROM pending_employee_assignments pa
LEFT JOIN employees e ON lower(e.email) = lower(pa.employee_email)
LEFT JOIN users u ON lower(u.email) = lower(pa.employee_email)
WHERE pa.consumed_at IS NULL
GROUP BY lower(pa.employee_email)
HAVING COUNT(DISTINCT e.id) <> 1
    OR COUNT(DISTINCT u.id) > 1;
```

## Future Additive Migration Plan

### Phase 2A - Report Only

- Add a read-only data-quality command or admin-only report. Completed as `flask assignment-data-quality-report`.
- Run identity, site/client, and branch compatibility checks.
- Export unresolved rows into a handover artifact.
- Do not alter data.

### Phase 2B - Additive Schema

- Add nullable `employee_id` to `assignments`. Completed.
- Add nullable `employment_id` only if the rehire/employment-period integration requires it at assignment history level.
- Add indexes for `employee_id`, `(employee_id, status, start_date)`, and `(site_id, status, start_date)`. Completed for employee/status and employee/site lookup.
- Keep `employee_user_id` unchanged. Completed.
- Keep `branch_id` unchanged but document compatibility semantics. Completed.

### Phase 2C - Backfill

- Backfill `assignments.employee_id` from `users.email -> employees.email` when exactly one employee matches. Completed.
- If no employee email match exists, backfill from `users.email -> employee_employments.work_email` when exactly one active employment employee matches.
- Set `employment_id` from the active or nearest employment row for the resolved employee and assignment start date.
- Skip ambiguous rows and write them to the report.
- Do not infer identity from employee name.
- Do not infer location from branch.

### Phase 2D - Validation Gate

- New assignment writes must resolve `employee_id`.
- Legacy writes using only `employee_user_id` remain accepted only if resolution is unambiguous.
- Reject conflicting `employee_id`/`employee_user_id` pairs.
- Reject assignment `client_id` conflict with `sites.client_id`.
- Preserve current consumers by still returning `employee_user_id`.

### Phase 2E - Compatibility Window

- Existing reports/routes/tests can continue reading `employee_user_id`.
- New AssignmentService should read/write canonical `employee_id`.
- Compatibility presenter can expose branch label if required, but service rules must use site.
- Do not remove `employee_user_id` until all consumers are migrated and regression is complete.

## Rollback Plan

- Additive columns can be ignored by old runtime if a rollback is needed.
- Backfilled `employee_id`/`employment_id` values can be cleared for rows included in the backfill run id/report.
- Existing `employee_user_id`, `site_id`, `client_id`, and `branch_id` values remain untouched.
- If validation rejects too many writes, disable new service validation and keep legacy route behavior while the data-quality report is remediated.

## Stage Report

Outcome:

- STAGE 2 planning completed.
- Canonical assignment identity contract defined.
- `site_id` canonical semantics defined.
- `branch_id` compatibility-only semantics defined.
- Data-quality and backfill plan defined.
- Runtime implementation remains blocked until report-only checks are implemented and reviewed.

Reused:

- Existing Assignment runtime fields.
- Existing `employees`, `users`, `employee_employments`, and `sites` tables.
- Existing Movement/Rehire and Organization source-of-truth boundaries.

Extended:

- Added a staged identity bridge plan from `employee_user_id` to canonical `employee_id`.
- Added read-only SQL checks for identity, site/client, branch compatibility, and pending assignment risk.

New Components:

- `docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md`
- `docs/07-EVIDENCE/regression-reports/integration/ASSIGNMENT_DATA_QUALITY_REPORT_2026-07-18.md`
- `flask assignment-data-quality-report`
- `tests/test_assignment_data_quality_report.py`
- `_ensure_assignment_employee_identity_schema`
- `_resolve_assignment_employee_id`
- `AssignmentRepository`
- `AssignmentService`
- Assignment archive lifecycle metadata: `archived_at`, `archived_by_user_id`, `archive_reason`
- Movement operational assignment snapshot: `after_snapshot_json.operational_assignment_snapshot`
- Rehire operational assignment snapshot: `after_snapshot_json.operational_assignment_snapshot`
- Organization Chart holder context: `holder.operational_assignment`
- STAGE 8 handover: `ASSIGNMENT_MOVEMENT_ORGANIZATION_HANDOVER.md`

Files Changed:

- `app.py`
- `services/assignment.py`
- `services/__init__.py`
- `templates/dashboard/admin_assignments.html`
- `services/employee/core_service.py`
- `tests/test_assignment_data_quality_report.py`
- `tests/test_organization_structure_management_phase_org6.py`
- `tests/test_employee_movement_status_rehire_phase6.py`
- `tests/test_employee_movement_status_rehire_phase7.py`
- `tests/test_employee_movement_status_rehire_phase8.py`
- `services/organization.py`
- `tests/test_organization_structure_management_phase_org2.py`
- `docs/07-EVIDENCE/completion-records/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_HANDOVER.md`
- `docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_DATA_CONTRACT_IDENTITY_PLAN.md`
- `docs/90-ARCHIVE/completed-roadmaps/integration/ASSIGNMENT_MOVEMENT_ORGANIZATION_INTEGRATION_ROADMAP.md`
- `docs/07-EVIDENCE/regression-reports/integration/ASSIGNMENT_DATA_QUALITY_REPORT_2026-07-18.md`

DB Changes:

- Nullable `assignments.employee_id` added.
- Nullable `assignments.archived_at` added.
- Nullable `assignments.archived_by_user_id` added.
- Nullable `assignments.archive_reason` added.
- `idx_assignments_employee_status` added.
- `idx_assignments_employee_site` added.
- `idx_assignments_status_archived` added.
- Existing `employee_user_id` preserved.
- Existing `branch_id` preserved and not rewritten.

Runtime Integration:

- Additive assignment identity schema/backfill only.
- New assignment creation fills `employee_id` when `employee_user_id` maps unambiguously.
- AssignmentService now wraps create/update/end/archive-safe behavior.
- Legacy route helpers call AssignmentService without a large route rewrite.
- Admin delete compatibility route now archives assignment rows instead of hard-deleting them.
- MovementService now accepts opt-in `assignment_payload` for operational assignment changes and applies it through AssignmentService.
- RehireService now stores complete `assignment_payload` and applies it through AssignmentService after the new employment period is created.
- Organization movement fields remain in the normal before/after snapshots.
- Operational assignment apply result is stored separately as `operational_assignment_snapshot`.
- `integration_status.assignment.status` becomes `applied` after successful assignment placement, while account/payroll remain visible as pending follow-up where applicable.
- OrganizationChartService now exposes current active assignment context on holders as `operational_assignment`.
- Organization Chart unit/position/reporting/vacant authority remains based on organization structure tables and employee employment state.
- No branch rewrite or destructive migration.

Compatibility:

- `employee_user_id` remains required for legacy consumers during the compatibility window.
- `branch_id` remains compatibility-only and must not become operational source of truth.

Tests:

- Added Phase 2A report command tests.
- Added tests for employee_id backfill and create-time employee_id fill.
- Added STAGE 3 tests for active assignment replacement, stale guard, and non-destructive archive behavior.
- Added STAGE 4 tests for archive metadata, legacy delete helper archive behavior, and admin template archive copy.
- Added STAGE 5 tests for Movement-to-Assignment apply, separate snapshot storage, and assignment stale guard.
- Scheduler regression remains green through existing effective-date apply tests.
- Added STAGE 6 tests for Rehire-to-Assignment apply, route/API/UI status, and scheduler due rehire apply.
- Added STAGE 7 tests for chart operational assignment context without changing vacant/filled/reporting behavior.
- Cross-module regression and handover completed for STAGE 8.

Risks:

- Duplicate or mismatched user/employee emails may block full backfill.
- Rows with `branch_id` values not matching canonical site semantics require manual compatibility classification.
- Rehire assignment creation must wait until employee/employment identity is unambiguous.

Next Stage:

- Integration completed through STAGE 8.
- Keep the branch compatibility warning row classified as metadata, not operational source of truth.
