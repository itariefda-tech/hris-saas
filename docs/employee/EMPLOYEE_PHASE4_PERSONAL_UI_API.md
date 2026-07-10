# Employee Core 7 - Phase 4 Personal UI and API

Last updated: 2026-07-10
Source roadmap: `docs/workforce-saas-core/82-EMPLOYEE_DATA_ROADMAP.md`
Phase: 4 - Personal Information UI and API

## Scope Implemented

Implemented a limited Personal Information UI/API layer:

- admin Employee detail shell through a `Personal` action;
- Personal tab group in a modal shell;
- basic personal form;
- identity form with masked default display;
- registered/domicile address form;
- primary emergency contact form;
- completeness indicator;
- JSON API connected to Phase 3 service layer.

This phase does not implement Employment UI, Education, Payroll/Finance, Legal/Compliance, Additional Information, or Documents.

## API Endpoints

```text
GET  /dashboard/admin/employees/<employee_id>/personal
POST /dashboard/admin/employees/<employee_id>/personal/basic
POST /dashboard/admin/employees/<employee_id>/personal/identity
POST /dashboard/admin/employees/<employee_id>/personal/address
POST /dashboard/admin/employees/<employee_id>/personal/emergency
```

## UI Entry

Admin Employee list now has a `Personal` action beside `Profile` and `Edit`.

The Personal modal uses:

- service-backed GET for detail hydration;
- JSON POST for updates;
- CSRF header;
- normalized enum values;
- masked identity display by default.

## Guardrails

- Existing legacy Employee create/edit forms remain available.
- Existing Employee routes are not fully refactored to service layer yet.
- Sensitive identity fields are masked in default API response.
- Full sensitive reveal is guarded by service permission and is not exposed in this UI.

## Readiness Verdict

READY FOR PHASE 5 after review, or route-refactor hardening if preferred before Employment UI.
