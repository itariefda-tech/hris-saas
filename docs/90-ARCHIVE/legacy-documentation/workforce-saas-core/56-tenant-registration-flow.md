---
title: "Tenant Registration Flow"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/saas-platform.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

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
- Uses combined approve+convert flow from tenant request detail.
- Creates tenant, subscription/trial, modules, hierarchy, roles, and initial PIC login.
- Defers API key until payment/subscription activation.

## Request Lifecycle

- `pending_review`: public request submitted and waiting for Platform Owner review.
- `approved`: legacy transitional status, no longer exposed as a separate UI table.
- `rejected`: Platform Owner rejected the request.
- `converted`: Platform Owner approved and provisioned the request. UI labels this as `approved+converted`.

## Initial Tenant Login

Until email delivery exists, approve+convert creates first tenant login manually:

- username: request PIC email;
- password: `trial1234`;
- all organization types role: `hr_superadmin`.

PIC email diperlakukan sebagai HRD/PIC HR / Superadmin HR untuk tenant HRIS. Single branch tidak boleh diprovision sebagai `admin_asistent` karena role tersebut tidak merepresentasikan kuasa penuh kepegawaian.

Converted requests are repaired on app start if the PIC login user is missing.

## Routes

Public:

- `GET /tenant/register`
- `POST /tenant/register`

Platform Owner:

- `GET /platform/tenant-requests`
- `GET /platform/tenant-requests/<request_id>`
- `POST /platform/tenant-requests/<request_id>/approve`
- `POST /platform/tenant-requests/<request_id>/reject`
- `POST /platform/tenant-requests/<request_id>/convert-to-onboarding` compatibility route; delegates to approve+convert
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
