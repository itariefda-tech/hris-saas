---
title: "Regression and Smoke Test Plan"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Regression and Smoke Test Plan

Status: Phase 16.2 final.

## Regression Checklist

- [x] Existing baseline SaaS tests pass.
- [x] API Access feature tests pass.
- [x] HRIS flow integrity tests pass.
- [x] AI analysis tests pass.
- [x] Phase 16 hardening/scale tests pass.

## Smoke Test Checklist

- [x] App compiles with `python -m py_compile app.py`.
- [x] Onboarding templates render.
- [x] Platform console templates render.
- [x] Tenant console templates render.
- [x] API key pages render.
- [x] Audit/security pages render.

## Onboarding Smoke

- [x] Platform Owner can open `/platform/onboarding`.
- [x] Platform Owner can create onboarding tenant.
- [x] Tenant detail renders after provisioning.
- [x] Tenant onboarding status renders for tenant admin.
- [x] Public inline tenant request can submit from index.
- [x] Platform Owner can approve+convert tenant request.
- [x] Converted request creates or repairs initial PIC login.
- [x] PIC email can login with temporary password `trial1234`.

## Tenant Isolation Smoke

- [x] Tenant admin cannot access Platform Owner console.
- [x] Tenant A cannot request Tenant B onboarding status.
- [x] API key cannot request another tenant.
- [x] Support access is tenant-bound.

## Package Gating Smoke

- [x] Basic blocks enterprise modules.
- [x] Pro does not enable enterprise-only features.
- [x] Pro Plus enables multi-branch foundation.
- [x] Outsource requires Enterprise.
- [x] Disabled module is blocked.
- [x] Suspended tenant is blocked.

## API Key Lifecycle Smoke

- [x] Trial provisioning does not issue starter API key.
- [x] Payment/subscription activation can auto-generate tenant API key.
- [x] API key is tenant-scoped.
- [x] Revoked API key is blocked.
- [x] Rotated key invalidates old key.
- [x] API scope is enforced.
- [x] API key revoke writes audit.

## UI/Jinja Smoke

- [x] `/platform/console`
- [x] `/platform/tenants`
- [x] `/platform/api-keys`
- [x] `/platform/security`
- [x] `/platform/onboarding`
- [x] `/tenant/console`
- [x] `/tenant/modules`
- [x] `/tenant/api-keys`
- [x] `/tenant/security`
- [x] `/tenant/onboarding/status`
- [x] `/dashboard/manual_attendance` redirects to `/dashboard/admin/attendance#manual-attendance-requests`

## Audit Smoke

- [x] Provisioning started/completed events are written.
- [x] Package selection event is written.
- [x] Trial started event is written.
- [x] API key revoke event is written.
- [x] Support impersonation attempt is written.

## Permission Smoke

- [x] Employee cannot access platform console.
- [x] Tenant admin cannot access platform console.
- [x] `manage_api_keys` gates tenant API key page/action.
- [x] `manage_subscription` gates tenant module visibility.
- [x] `view_audit` or `manage_security` gates tenant security visibility.

## Trial Lifecycle Smoke

- [x] Trial start and expiration are stored.
- [x] Tenant request approval starts 30 day trial.
- [x] Warning/expired/restricted status can be derived.
- [x] Expired trial restricts premium module access.
- [x] Tenant console remains visible for status.
