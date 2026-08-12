---
title: "Assignment Movement Organization Handover"
document_type: evidence
status: HISTORICAL
module: assignment
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Assignment Movement Organization Handover

Date: 2026-07-18

Status: Complete through STAGE 8.

## Outcome

Assignment & Deployment is now integrated with Employee Movement, Rehire, and Organization Structure without rebuilding the protected Movement/Rehire or Organization baselines.

Assignment is the operational placement authority. Organization Structure remains the structural authority. Movement/Rehire explain why and when a change happened, then call AssignmentService only when an operational placement payload exists.

## Runtime Boundaries

| Domain | Authority | Runtime behavior |
| --- | --- | --- |
| Organization unit, position, job level, grade | Organization Structure | Stored and displayed through `departments`, `positions`, `job_levels`, `grades`, and `employee_employments`. |
| Reporting line and vacant/filled chart | Organization Structure | Organization Chart remains structure-first and uses position/holder data. |
| Operational placement | Assignment | Stored in `assignments` with canonical `site_id` and additive `employee_id`. |
| Movement reason/effective date/approval | MovementService | Applies employment/org changes and optionally calls AssignmentService for operational placement. |
| Rehire employment period | RehireService | Creates/reactivates employment state first, then applies assignment when payload is complete. |
| Branch term | Compatibility only | `branch_id` remains legacy metadata. It is not used as operational source of truth. |

## Assignment State Transition

| Action | Result |
| --- | --- |
| Create active assignment | New row becomes `ACTIVE`; other active rows for same employee identity are ended. |
| Update active assignment | Service validates identity/site and applies stale-data guard when expected timestamp is supplied. |
| End assignment | Row becomes `ENDED`; historical row remains inspectable. |
| Admin delete compatibility route | Row becomes `ARCHIVED`; hard delete is no longer used for normal admin action. |
| Movement apply with `assignment_payload` | AssignmentService creates or updates assignment and stores `operational_assignment_snapshot`. |
| Rehire apply with complete assignment payload | AssignmentService creates assignment after new employment period; `integration_status.assignment.status` becomes `applied`. |

## API And Route Notes

Existing admin routes remain compatible:

- `POST /dashboard/admin/assignments/create`
- `POST /dashboard/admin/assignments/<assignment_id>/update`
- `POST /dashboard/admin/assignments/<assignment_id>/end`
- `POST /dashboard/admin/assignments/<assignment_id>/delete`

Important route behavior:

- The delete compatibility route now archives assignment rows instead of deleting them.
- Admin UI copy now says Archive/Arsipkan.
- Movement/Rehire routes and APIs keep returning `integration_status` for admin follow-up visibility.
- Organization Chart returns `holder.operational_assignment` as context only.

## Scheduler And Operations

Read-only data-quality command:

```powershell
python -m flask --app app assignment-data-quality-report --json-output
```

Expected local result after STAGE 8:

- `blocker_count: 0`
- `warning_count: 1`

Scheduler command already used by Movement/Rehire:

```powershell
python -m flask --app app employee-effective-date-apply --json-output
```

Operational notes:

- Due Movement apply can call AssignmentService when `assignment_payload` exists.
- Due Rehire apply can call AssignmentService when complete assignment payload exists.
- Failures are tracked through existing movement/rehire `request_status = FAILED` and `apply_error`.
- Retry remains supported through the existing effective-date processor.

## Snapshot Rules

Organization snapshots:

- Continue using movement `before_snapshot_json` and `after_snapshot_json` for employment/org fields.
- Organization reference stale guard remains based on Organization Structure references.

Assignment snapshots:

- Movement and Rehire assignment payloads are stored as `assignment_payload`.
- Applied operational placement result is stored as `operational_assignment_snapshot`.
- This keeps site/client/shift/work mode separate from organization unit/position/job level/grade.

## Artifact Matrix

| Artifact | Purpose |
| --- | --- |
| `services/assignment.py` | AssignmentRepository and AssignmentService. |
| `app.py` | Read-only report command, additive assignment schema/backfill, helper wrappers, archive-backed admin compatibility route. |
| `services/employee/core_service.py` | Movement/Rehire assignment adapters and operational snapshots. |
| `services/organization.py` | Organization Chart holder operational assignment context. |
| `templates/dashboard/admin_assignments.html` | Archive copy for admin assignment action. |
| `tests/test_assignment_data_quality_report.py` | Assignment data-quality, identity, service, archive, and template coverage. |
| `tests/test_organization_structure_management_phase_org2.py` | Chart operational context coverage. |
| `tests/test_organization_structure_management_phase_org6.py` | Movement-Assignment integration and stale guard coverage. |
| `tests/test_employee_movement_status_rehire_phase6.py` | Rehire-Assignment backend coverage. |
| `tests/test_employee_movement_status_rehire_phase7.py` | Rehire route/API/UI integration status coverage. |
| `tests/test_employee_movement_status_rehire_phase8.py` | Scheduler due apply coverage. |

## Known Limitations

- `employee_user_id` remains preserved for legacy consumers and because current schema still requires it.
- `branch_id` remains compatibility metadata and is not rewritten in this rollout.
- Local DB still has one branch compatibility warning: `assignment_id=1`, `site_id=3`, `branch_id=4`.
- `employment_id` on assignments is not added yet; use `employee_id` plus movement/rehire snapshots for the current integration.
- Account reactivation remains policy/manual follow-up.
- Payroll/benefit/leave/BPJS/tax setup remains follow-up via `integration_status`.
- No sidebar/topbar/theme changes were made.

## Regression Evidence

Final STAGE 8 targeted regression is intended to be run in smaller chunks so long-running suites do not mask the result with a command timeout:

```powershell
python -m py_compile app.py services\assignment.py services\employee\core_service.py services\organization.py
python -m pytest tests/test_assignment_data_quality_report.py -q
python -m pytest tests/test_employee_movement_status_rehire_phase2.py tests/test_employee_movement_status_rehire_phase3.py tests/test_employee_movement_status_rehire_phase4.py tests/test_employee_movement_status_rehire_phase5.py -q
python -m pytest tests/test_employee_movement_status_rehire_phase6.py tests/test_employee_movement_status_rehire_phase7.py tests/test_employee_movement_status_rehire_phase8.py tests/test_employee_movement_status_rehire_phase9.py -q
python -m pytest tests/test_organization_structure_management_phase_org2.py tests/test_organization_structure_management_phase_org6.py tests/test_jinja_template_integrity.py -q
python -m flask --app app assignment-data-quality-report --json-output
```

Broad legacy regression suites were also sampled during STAGE 8. They still contain pre-existing compatibility failures outside the Assignment-Movement-Organization boundary:

```powershell
$env:DISABLE_PLATFORM_OWNER_SEED='1'; python -m pytest tests/test_attendance_payroll_integration.py -q
$env:DISABLE_PLATFORM_OWNER_SEED='1'; python -m pytest tests/test_operational_workflow_continuity.py -q
$env:DISABLE_PLATFORM_OWNER_SEED='1'; python -m pytest tests/test_hris_flow_integrity.py -q
```

Observed broad-suite residuals: legacy report permission fixtures using session-only `user_id=0`, attendance CSV header expectation after company metadata preamble, signup selfie persistence, and older operational workflow assumptions around Staff HO readiness and branch/site admin flows. These are tracked as product regression backlog, not blockers for the assignment integration handover.

## Next Recommendation

Proceed to normal product hardening only after reviewing the one branch compatibility warning row. The implementation can move forward without rebuilding Movement/Rehire or Organization Structure.
