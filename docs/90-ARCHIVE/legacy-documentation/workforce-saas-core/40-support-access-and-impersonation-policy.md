---
title: "Support Access and Impersonation Policy"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Support Access and Impersonation Policy

Status: Phase 14 final additive foundation.

## Support Access Policy

Support access is exceptional, tenant-scoped, time-limited, and audited. It exists for emergency response, approved investigation, or tenant-approved troubleshooting. It is not a normal tenant administration role.

## Emergency Support Access

Emergency access must include:

- support actor;
- target tenant;
- target user or resource;
- reason;
- expiry;
- audit log.

The maximum foundation expiry is 60 minutes. Production may shorten this through operating policy.

## Impersonation Restriction

- Support Operator tidak boleh bypass tenant isolation.
- All impersonation must be explicitly approved or emergency justified.
- All impersonation must be audited.
- Support access must be time-limited.
- Platform Owner cannot use support access as a silent tenant business action.

## Tenant Privacy Boundary

Support can see only what is necessary for the approved case. Payroll export, API key secret access, role escalation, subscription changes, and destructive employee actions are forbidden unless a separate tenant/admin route with its own approval exists.

## Audit Requirement

Every support attempt, allowed or denied, must create audit event `support_impersonation_access` with:

| Field | Requirement |
| --- | --- |
| actor | Support actor user id and role. |
| tenant_id | Target tenant id. |
| target_resource | Target user/resource id. |
| reason | Emergency, investigation, or tenant approved. |
| expiry | Required. |
| allowed | Boolean. |
| denial_reason | Required when denied. |

## Approval Flow

1. Tenant requests support or incident is declared.
2. Support Operator requests temporary access.
3. Tenant Owner, Tenant Admin, or emergency policy approves.
4. System validates tenant match, permission, reason, and expiry.
5. System writes audit log.
6. Access expires automatically.

## Support Visibility Limitation

Support visibility is read-focused. Support cannot see plaintext API keys, cannot export payroll by default, cannot mutate roles, and cannot change subscription package.

## Forbidden Support Action

| Action | Status |
| --- | --- |
| Bypass tenant isolation | Forbidden |
| Create/rotate/revoke API key | Forbidden through support access |
| Change subscription package | Forbidden through support access |
| Change role permission | Forbidden through support access |
| Export payroll/report data | Forbidden by default |
| Delete employee or site data | Forbidden |
| Disable audit logging | Forbidden |
