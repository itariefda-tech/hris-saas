---
title: "Employee Data Tab 6 - Phase 8 Legal and Compliance"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Data Tab 6 - Phase 8 Legal and Compliance

Date: 2026-07-11

## Scope

Phase 8 implements a generic repeatable compliance model for employee legal records.

Supported compliance types include:

- KTA;
- SKCK;
- SIM A/B1/B2/C;
- passport;
- visa;
- work permit;
- security license;
- medical clearance;
- other.

This phase does not implement background notifications, schedulers, or notification delivery. It only prepares a notification hook placeholder through audit events.

## Runtime Changes

- `_ensure_employee_core7_phase8_schema(conn)` now runs during `_init_db()`.
- New tables:
  - `employee_compliance_types`
  - `employee_compliance_records`
- New service:
  - `LegalComplianceService`
- New admin endpoints:
  - `GET /dashboard/admin/employees/<employee_id>/legal-compliance`
  - `POST /dashboard/admin/employees/<employee_id>/legal-compliance/records`
  - `POST /dashboard/admin/employees/<employee_id>/legal-compliance/records/<record_id>`
  - `POST /dashboard/admin/employees/<employee_id>/legal-compliance/records/<record_id>/archive`
- Admin Employee Data Tab 6 modal now has a `Legal` tab with generic compliance forms, status badges, filtering, and archive.

## Expiry Status

Computed status values:

- `valid`
- `expiring_soon`
- `expired`
- `not_required`
- `pending_verification`

`expiring_soon` uses a configurable request parameter `expiring_days`, defaulting to 30 days.

## Filtering

The detail endpoint supports:

- `expiry_filter=expiring_soon`
- `expiry_filter=expired`
- `expiring_days=<number>`

## Validation

- `compliance_type` is required and must be one of the supported generic types.
- `issued_date` cannot be after `expiry_date`.
- `document_id`, when supplied, must be a positive integer.
- Records without expiry are supported.

## Notification Hook Placeholder

When a compliance record with expiry is saved, the service emits an audit-hook event:

- `employee_compliance_notification_hook_prepared`

This prepares future notification integration without scheduler or delivery behavior.

## Tests

- `tests/test_employee_core7_phase8.py`

Covered:

- additive schema;
- compliance type seed/reference;
- admin UI tab exposure;
- record create/archive;
- expiry status calculation;
- expiring-soon filtering;
- invalid type/date validation.

## Next Step

Proceed to Phase 9 - Add On after reviewing Phase 8. Keep Phase 9 limited to operational additional data and restricted notes; do not mix it into identity, payroll, or compliance tables.
