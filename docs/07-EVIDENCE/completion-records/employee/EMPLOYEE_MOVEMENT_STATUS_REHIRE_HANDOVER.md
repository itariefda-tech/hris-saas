---
title: "Employee Movement, Employment Status, And Rehire - Handover"
document_type: evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
authority: evidence-only
---

> Evidence only. Verify current behavior against canonical documentation, code, schema, migrations, and tests.

# Employee Movement, Employment Status, And Rehire - Handover

Date: 2026-07-18  
Status: Complete through Phase 10, with known integration boundaries

## Module Overview

Modul ini mengelola lifecycle perubahan employee setelah profil master tersedia:

- Employee movement: promotion, mutation, rotation, demotion, employment status change, and contract extension.
- Rehire: lookup former employee, prevent duplicate identity, draft/approval/apply, and create a new employment period.
- Effective-date processing: apply approved/scheduled movement and rehire from an idempotent CLI job.
- Audit/history: request lifecycle, apply result, failure state, and safe audit payload.

Employee master identity remains in `employees`. Current employment state remains in `employee_employments`. Rehire period history uses `employee_employment_periods`. Assignment, account, payroll, benefit, leave, BPJS, and tax integrations are exposed as explicit hook/status output where full downstream automation is not yet owned by this module.

## Architecture

Runtime flow:

```text
Admin UI -> Flask admin routes -> services.employee service layer -> SQLite tables -> audit hook/history
```

Primary services:

| Service | Responsibility |
|---|---|
| `MovementService` | Draft/update/submit/approve/reject/cancel/apply movement requests. |
| `RehireService` | Former lookup, duplicate guard, eligibility, draft/approval/apply, employment period creation, integration status. |
| `EffectiveDateProcessingService` | Idempotent scheduled apply and explicit retry for due movement/rehire requests. |
| `EmploymentService` | Current employment and contract update adapter used during apply. |

Frontend surface:

| File | Purpose |
|---|---|
| `templates/dashboard/employees/movement_status.html` | Employee Movement & Status page with movement and rehire sections. |
| `static/js/employee_movement_status.js` | JSON API client, detail panels, forms, lifecycle actions, integration status rendering. |
| `static/css/employee_movement_status.css` | Scoped page styling using existing dashboard primitives. |

## Database Design

Schema is created additively by `_ensure_employee_movement_status_rehire_schema(conn)` in `app.py`.

| Table | Purpose |
|---|---|
| `employee_movement_requests` | Request header for movement and rehire workflows. |
| `employee_movement_request_items` | Field-level before/after items for movement and rehire payload comparison. |
| `employee_employment_periods` | Historical employment periods, including rehire periods. |

Important request fields:

| Field | Meaning |
|---|---|
| `movement_type` | Movement kind. Includes `REHIRE` for rehire requests. |
| `request_status` | Lifecycle status: `DRAFT`, `PENDING_APPROVAL`, `APPROVED`, `SCHEDULED`, `APPLIED`, `REJECTED`, `CANCELLED`, `FAILED`. |
| `effective_date` | Date when approved/scheduled request is eligible to apply. |
| `baseline_snapshot_json` | Baseline state captured at draft/update time. |
| `before_snapshot_json` | Field-level before state. |
| `after_snapshot_json` | Target state plus rehire `integration_hooks`/`integration_status` when applicable. |
| `apply_error` | Safe error text from failed apply. |

## Workflow And State Transition

Movement and rehire use the same approval lifecycle:

```text
DRAFT -> PENDING_APPROVAL -> APPROVED or SCHEDULED -> APPLIED
      -> REJECTED
      -> CANCELLED
      -> FAILED -> APPLIED after explicit retry
```

Rules:

- Future effective dates become `SCHEDULED` during approval.
- Due requests are `APPROVED` when approved on or after the effective date.
- `APPLIED`, `REJECTED`, and `CANCELLED` are final.
- `FAILED` is not final; it is retryable only through explicit apply/retry.
- Requests with `applied_at` are never applied again.

## Movement Types

Supported movement types:

| Type | Apply Behavior |
|---|---|
| `PROMOTION` | Updates supported employment fields after stale-data guard. |
| `MUTATION` | Updates supported employment fields after stale-data guard. |
| `ROTATION` | Updates supported employment fields after stale-data guard. |
| `DEMOTION` | Updates supported employment fields after stale-data guard. |
| `EMPLOYMENT_STATUS_CHANGE` | Updates supported employment status/type/date fields. |
| `CONTRACT_EXTENSION` | Creates a new active contract when contract fields are present. |
| `REHIRE` | Activates current employment, creates a new employment period, optionally creates a contract. |

## Conflict And Stale-Data Guards

Hardening rules:

- Same employee + same effective date + same field cannot have multiple open non-rehire movement requests.
- Draft/update/submit runs open-conflict checks.
- Apply compares current employment field values against request `before_value`.
- Apply compares active contract fields for contract movement.
- Promotion/mutation/rotation/demotion are rejected if the employee became inactive/terminated before apply.
- Rehire prevents duplicate identity and blocks rehire once the employee is active or has an active period.
- Tenant-scoped actors cannot view or process another tenant's requests.

## API Routes

All routes are under `/dashboard/admin/employees`, require admin session, enterprise route guard, CSRF for POST, and employee permissions.

Movement:

| Route | Method | Purpose |
|---|---|---|
| `/movement-status` | GET | Server-rendered Movement & Rehire page. |
| `/movements` | GET | List movement requests. |
| `/movements` | POST | Create movement draft. |
| `/movements/<id>` | GET | Movement detail. |
| `/movements/<id>` | POST | Update movement draft. |
| `/movements/<id>/submit` | POST | Submit movement. |
| `/movements/<id>/approve` | POST | Approve/schedule movement. |
| `/movements/<id>/reject` | POST | Reject movement. |
| `/movements/<id>/cancel` | POST | Cancel movement. |
| `/movements/<id>/apply` | POST | Apply or retry movement. |
| `/<employee_id>/movements` | GET | Employee movement history. |

Rehire:

| Route | Method | Purpose |
|---|---|---|
| `/rehire-requests` | GET | List rehire requests. |
| `/rehire-requests/former` | GET | Former employee lookup. |
| `/rehire-requests` | POST | Create rehire draft. |
| `/rehire-requests/<id>` | GET | Rehire detail. |
| `/rehire-requests/<id>/submit` | POST | Submit rehire. |
| `/rehire-requests/<id>/approve` | POST | Approve/schedule rehire. |
| `/rehire-requests/<id>/reject` | POST | Reject rehire. |
| `/rehire-requests/<id>/cancel` | POST | Cancel rehire. |
| `/rehire-requests/<id>/apply` | POST | Apply or retry rehire. |
| `/<employee_id>/rehires` | GET | Employee rehire history. |

## Permission Contract

Baseline permission keys:

| Operation | Permission Keys |
|---|---|
| View/list/detail/history | `manage_employees` or `manage_employees_view` |
| Create/update/submit/cancel | `manage_employees` or `manage_employees_actions` |
| Approve/reject | route guard uses employee action permission; service also accepts `employee_movement.approve`, `employee.manage`, or `manage_employees_actions` |
| Apply/retry/scheduler | route guard uses employee action permission; service also accepts `employee_movement.apply`, `employee.manage`, or `manage_employees_actions` |

Tenant scoping is enforced by `EmployeePermissionChecker`. Global employee roles can cross tenant where the existing employee service model allows it; scoped roles are limited to their tenant.

## Effective-Date Scheduler Operation

The module does not run an infinite loop inside the web process. Use an external scheduler to call the Flask CLI command.

Daily or frequent scheduled apply:

```powershell
flask --app app employee-effective-date-apply --as-of 2026-07-18 --limit 100 --json-output
```

Retry failed after operator review:

```powershell
flask --app app employee-effective-date-apply --retry-failed --json-output
```

Optional scopes:

```powershell
flask --app app employee-effective-date-apply --movement-only
flask --app app employee-effective-date-apply --rehire-only
```

Exit codes:

- `0`: no failures in the current run.
- `1`: at least one selected request failed.

Operational notes:

- Re-running the command is safe because applied requests have `applied_at`.
- Failed requests are skipped unless `--retry-failed` is supplied.
- Review `apply_error` before retrying.

## Assignment, Account, Payroll Boundary

This module does not create fake downstream records.

| Area | Current Behavior | Next Integration Owner |
|---|---|---|
| Assignment/site/shift/work mode | Rehire captures hook payload and returns `pending_manual_setup` status after apply. | Assignment & Deployment module. |
| Account reactivation | Rehire returns `pending_policy_review` when reactivation is requested or matching user account is inactive. | User/account administration policy. |
| Payroll/benefit/leave/BPJS/tax | Rehire returns component-level hook status after apply. | Payroll/benefit/leave/compliance modules. |

## Audit And Sensitive Data

Audit events are emitted through service audit hooks and app-level audit recording. Before audit emission:

- Identity/contact fields such as `nik`, `email`, `personal_email`, `work_email`, `no_hp`, `address`, and `password_hash` are redacted.
- Snapshot JSON fields are replaced with `[SNAPSHOT_REDACTED]`.
- Request details remain available in the database to authorized app flows; audit payload is intentionally smaller.

## Rollback And Recovery

Emergency application rollback:

1. Stop scheduled command execution.
2. Restore previous application version.
3. Keep additive movement/rehire tables in place; do not drop them during emergency rollback.
4. If a request failed during apply, inspect `employee_movement_requests.apply_error`.
5. Fix stale baseline or source data only after review.
6. Retry with `employee-effective-date-apply --retry-failed` or authorized UI apply.

Data rollback:

- Because apply writes current employment/contract/period state, destructive data rollback requires database backup restore or a reviewed compensating movement.
- For rehire, do not delete the old employment period; preserve period history and create a reversing status movement if needed.

## Testing Notes

Targeted regression command:

```powershell
python -m pytest tests\test_employee_movement_status_rehire_phase2.py tests\test_employee_movement_status_rehire_phase3.py tests\test_employee_movement_status_rehire_phase4.py tests\test_employee_movement_status_rehire_phase5.py tests\test_employee_movement_status_rehire_phase6.py tests\test_employee_movement_status_rehire_phase7.py tests\test_employee_movement_status_rehire_phase8.py tests\test_employee_movement_status_rehire_phase9.py tests\test_employee_core7_phase5.py tests\test_employee_core7_phase10.py -q
```

Phase coverage:

| Test File | Coverage |
|---|---|
| `tests/test_employee_movement_status_rehire_phase2.py` | Schema/database foundation. |
| `tests/test_employee_movement_status_rehire_phase3.py` | Movement service lifecycle and apply. |
| `tests/test_employee_movement_status_rehire_phase4.py` | Movement admin API/routes. |
| `tests/test_employee_movement_status_rehire_phase5.py` | Movement UI and transfer mock replacement. |
| `tests/test_employee_movement_status_rehire_phase6.py` | Rehire backend lifecycle and integration hook status. |
| `tests/test_employee_movement_status_rehire_phase7.py` | Rehire routes/UI and integration status display. |
| `tests/test_employee_movement_status_rehire_phase8.py` | Effective-date processor, retry, failure tracking, CLI. |
| `tests/test_employee_movement_status_rehire_phase9.py` | Conflict/stale-data/tenant/audit hardening. |

## Feature Matrix

| Feature | Status |
|---|---|
| Movement database foundation | Complete |
| Movement service lifecycle | Complete |
| Movement admin JSON API | Complete |
| Movement admin UI | Complete |
| Rehire backend lifecycle | Complete |
| Rehire route/UI | Complete |
| Rehire employment period creation | Complete |
| Rehire integration status | Complete |
| Effective-date scheduler command | Complete |
| Retry failed apply | Complete |
| Conflict/stale-data hardening | Complete |
| Audit redaction | Complete |
| Automatic assignment creation | Known boundary |
| Automatic account reactivation | Known boundary |
| Automatic payroll/benefit/leave/BPJS/tax processing | Known boundary |

## Known Limitations

- Scheduler execution depends on an external scheduler invoking the Flask CLI command.
- Assignment/site/shift/work mode is recorded as hook/status only during rehire.
- Account reactivation is policy-review status only, not automatic user activation.
- Payroll/benefit/leave/BPJS/tax integration is component-level hook/status only.
- SQLite remains the current runtime; high-concurrency production operation should be revisited for PostgreSQL/transaction locking strategy.
- UI tests are server-rendered and route smoke tests, not full browser automation.

## Changelog

- Phase 1: Roadmap and decision matrix.
- Phase 2: Database and domain foundation.
- Phase 3: Movement backend foundation.
- Phase 4: Movement routes/API.
- Phase 5: Movement UI and transfer mock replacement.
- Phase 6: Rehire backend foundation.
- Phase 6.1: Rehire integration hook/status pass.
- Phase 7: Rehire routes/UI with `integration_status`.
- Phase 8: Effective-date processor and CLI scheduler command.
- Phase 9: Conflict/stale-data/tenant/audit hardening.
- Phase 10: Documentation, regression, and handover.

