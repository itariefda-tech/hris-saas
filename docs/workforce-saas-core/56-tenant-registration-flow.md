# Tenant Registration Flow

## Concept

Public tenant registration is the intake flow for organizations that want to use the application. It collects business and contact context, creates a pending request, and keeps provisioning under Platform Owner control.

Registration is not provisioning. A public registration request does not create an active tenant, does not open Tenant Admin Console, and does not generate production API keys.

## Registration vs Provisioning

Registration:

- Public route.
- No login required.
- Creates `tenant_registration_requests`.
- Status starts as `pending_review`.
- Stores recommended package derived from organization type.

Provisioning:

- Platform Owner route.
- Login and `platform_owner` role required.
- Uses existing `/platform/onboarding` flow.
- Creates tenant, subscription/trial, modules, hierarchy, roles, and starter API key when eligible.

## Request Lifecycle

- `pending_review`: public request submitted and waiting for Platform Owner review.
- `approved`: Platform Owner accepted the request for follow-up.
- `rejected`: Platform Owner rejected the request.
- `converted`: Platform Owner moved the request into internal onboarding/provisioning flow.

## Routes

Public:

- `GET /tenant/register`
- `POST /tenant/register`

Platform Owner:

- `GET /platform/tenant-requests`
- `GET /platform/tenant-requests/<request_id>`
- `POST /platform/tenant-requests/<request_id>/approve`
- `POST /platform/tenant-requests/<request_id>/reject`
- `POST /platform/tenant-requests/<request_id>/convert-to-onboarding`
- `GET /platform/onboarding?registration_request_id=<request_id>`

Tenant Admin:

- `GET /tenant/onboarding/status`

## Security Boundary

Public registration validates input and exposes no existing tenant data.

Platform Owner review requires `platform_owner` guard and records audit events.

Tenant Admin status remains tenant-scoped and only renders for authenticated tenant users.

Audit events:

- `tenant_registration_submitted`
- `tenant_registration_approved`
- `tenant_registration_rejected`
- `tenant_registration_converted_to_onboarding`
