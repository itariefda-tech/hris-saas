# Tenant Registration Execution Record

## Scope

Implemented a public tenant registration intake and Platform Owner review flow without exposing internal onboarding to public users.

## Files Created

- `templates/tenant_register.html`
- `templates/dashboard/platform_tenant_requests.html`
- `templates/dashboard/platform_tenant_request_detail.html`
- `docs/workforce-saas-core/56-tenant-registration-flow.md`
- `docs/workforce-saas-core/57-tenant-registration-ui-map.md`
- `docs/workforce-saas-core/58-tenant-registration-execution-record.md`

## Files Updated

- `app.py`
- `templates/dashboard/onboarding_create.html`
- `templates/dashboard/platform_console.html`
- `templates/dashboard/platform_tenants.html`
- `tests/test_workforce_saas_phase2_3_baseline.py`

## Routes Created

- `GET /tenant/register`
- `POST /tenant/register`
- `GET /platform/tenant-requests`
- `GET /platform/tenant-requests/<request_id>`
- `POST /platform/tenant-requests/<request_id>/approve`
- `POST /platform/tenant-requests/<request_id>/reject`
- `POST /platform/tenant-requests/<request_id>/convert-to-onboarding`

## Data Model

Added additive table `tenant_registration_requests`.

Important fields:

- `company_name`
- `organization_type`
- `recommended_package`
- `estimated_employees`
- `estimated_branches`
- `needs_guard_tour`
- `contact_name`
- `contact_email`
- `contact_phone`
- `notes`
- `status`
- `reviewed_by`
- `reviewed_at`
- `converted_tenant_id`
- `created_at`
- `updated_at`

## Helpers Created

- `_tenant_registration_payload`
- `_create_tenant_registration_request`
- `_get_tenant_registration_request`
- `_list_tenant_registration_requests`
- `_review_tenant_registration_request`
- `_mark_tenant_registration_provisioned`
- `_record_tenant_registration_event`

## Security Boundary

Public request submission creates only a pending request. Tenant provisioning remains guarded by Platform Owner routes.

Platform review actions require Platform Owner access and write audit events.

Tenant admin status remains tenant-scoped through existing `/tenant/onboarding/status`.

## Test Result

- `pytest tests/test_workforce_saas_phase2_3_baseline.py -q` -> 80 passed.
- `pytest tests/test_theme_owner_settings.py -q` -> 10 passed.

## Gap

- No payment gateway integration.
- No email/WhatsApp notification.
- No advanced spam/rate-limit on public registration beyond validation.
- Tenant admin account invitation remains a later setup step.
