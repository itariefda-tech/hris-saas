---
title: "Strict Scope Validation Hardening"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Strict Scope Validation Hardening

## Soft vs Strict Scope

Soft scope validation preserves legacy compatibility. If branch/project metadata is incomplete, validation falls back to tenant/site/client checks.

Strict scope validation blocks access when requested branch/project/site cannot be proven to belong to the actor scope.

## Strict Branch Validation

Use strict branch validation for branch-admin actions that change employees, policies, approvals, or site operations. If branch rows are not complete, Phase 13 falls back to site-equivalent validation only where `branch_id` maps to legacy `site_id`.

## Strict Project Validation

Use strict project validation for workforce/project assignment and future project-level reporting. Current Phase 13 helper supports `strict=True`, but full project blocking is documented as Phase 14+ because project data is not yet complete across legacy records.

## Strict Site Validation

Use strict site validation for employee CRUD, Guard Tour setup, attendance correction, and AI location detail. Site scope can be enforced today because legacy `users.site_id`, `employees.site_id`, `attendance.site_id`, and `sites.id` are already present.

## Fallback

If branch/project is unavailable:

- use tenant scope for tenant admin;
- use client/site scope for client admin;
- block only high-risk strict routes where a target site is explicit;
- document any non-blocking fallback in execution record.

## Bertahap ke Full Scope

1. Tenant/client/site guard first.
2. Add strict site guard for mutation routes.
3. Add branch mapping once branch data is consistently backfilled.
4. Add project mapping once assignment/project relationships are complete.
5. Convert report and admin blueprint filters to branch/project-aware scopes.

## Risiko Jika Terlalu Cepat

Strict validation too early can block legitimate legacy admins, break form redirects, and create false incident signals. Phase 13 therefore applies strict mode only to explicit high-risk site/client actions.
