---
title: "Tenant Registration UI Map"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Tenant Registration UI Map

## Templates

Public:

- `templates/tenant_register.html`

Platform Owner:

- `templates/dashboard/platform_tenant_requests.html`
- `templates/dashboard/platform_tenant_request_detail.html`
- `templates/dashboard/onboarding_create.html`

Tenant:

- `templates/dashboard/onboarding_status.html`

## Route Map

Public registration:

- `GET /tenant/register`: render registration form.
- `POST /tenant/register`: validate and create pending request.

Platform owner review:

- `GET /platform/tenant-requests`: list requests with optional status filter.
- `GET /platform/tenant-requests/<request_id>`: request detail and actions.
- `POST /platform/tenant-requests/<request_id>/approve`: mark approved.
- `POST /platform/tenant-requests/<request_id>/reject`: mark rejected.
- `POST /platform/tenant-requests/<request_id>/convert-to-onboarding`: mark converted and redirect to onboarding prefill.

Provisioning:

- `GET /platform/onboarding?registration_request_id=<request_id>`: internal onboarding form prefilled from request.
- `POST /platform/onboarding/create`: creates tenant through existing provisioning helper.

Tenant:

- `GET /tenant/onboarding/status`: tenant-scoped setup and trial status.

## Form Fields

Public registration fields:

- `company_name`
- `organization_type`
- `estimated_employees`
- `estimated_branches`
- `needs_guard_tour`
- `contact_name`
- `contact_email`
- `contact_phone`
- `notes`

Internal onboarding prefill:

- `tenant_name`
- `organization_type`
- `package_key`
- `registration_request_id`

## Page States

`tenant_register.html`:

- empty form;
- validation error;
- submitted success with request id.

`platform_tenant_requests.html`:

- all requests;
- filtered by status;
- empty state.

`platform_tenant_request_detail.html`:

- request details;
- approve/reject/convert actions;
- converted tenant link when available.

`onboarding_create.html`:

- normal manual onboarding;
- prefilled onboarding from registration request;
- package restriction error state.

## Role Access

- Public registration: no login.
- Platform request list/detail/actions: `platform_owner`.
- Provisioning: `platform_owner`.
- Tenant onboarding status: authenticated tenant admin permission flow.

## Jinja Flow

Public form submits to request table. Platform Owner reviews the request, then sends it into onboarding using `registration_request_id`. Existing onboarding Jinja receives `attempted` values and renders selected organization type and recommended package.
