---
title: "End-to-End Demo Flow"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# End-to-End Demo Flow

Status: Phase 16.2 final demo-ready flow.

## Full Demo Flow

```text
1. Platform Owner login
   |
   v
2. Open Platform Console
   |
   v
3. Submit or select tenant request
   |
   v
4. Approve+convert tenant request
   |
   v
5. Package recommendation / restriction validation
   |
   v
6. Tenant provisioning
   |
   v
7. Trial activation
   |
   v
8. Initial PIC login provisioning
   |
   v
9. Tenant Admin login
   |
   v
10. Tenant console / onboarding status
   |
   v
11. Employee CRUD
   |
   v
12. Attendance
   |
   v
13. Payroll
   |
   v
14. Guard Tour
   |
   v
15. Report export
   |
   v
16. AI analysis access
   |
   v
17. Audit log visibility
   |
   v
18. Payment/subscription activation and API key provisioning
   |
   v
19. Trial restriction behavior
```

## Single Branch Flow

```text
Platform Owner
  -> Approve+convert Tenant Request
  -> Single Branch Company
  -> Recommended HRIS Pro
  -> Provision Tenant
  -> PIC Login with trial1234
  -> Employee CRUD
  -> Attendance
  -> Payroll
  -> Report
  -> Audit
```

Validation points:

- recommendation returns HRIS Pro;
- tenant becomes ready;
- PIC tenant admin login succeeds;
- tenant admin console renders;
- core HR modules are available according to package;
- audit events record provisioning.

## Multi Branch Flow

```text
Platform Owner
  -> Approve+convert Tenant Request
  -> Multi Branch Company
  -> Recommended HRIS Pro + Pro Plus Bundle
  -> Provision Branch Structure
  -> Branch Admin Flow
  -> Attendance / Payroll
  -> Reporting
  -> Audit
```

Validation points:

- recommendation returns HRIS Pro + Pro Plus Bundle language with `HRIS_PRO_PLUS` compatibility key;
- branch/module foundation is enabled;
- branch-scoped governance remains isolated;
- audit route visibility is available.

## Outsource Enterprise Flow

```text
Platform Owner
  -> Approve+convert Tenant Request
  -> Outsource Company
  -> Mandatory Enterprise
  -> Client / Project / Site hierarchy
  -> Guard Tour
  -> AI Analysis
  -> Audit
  -> API Access
```

Validation points:

- non-Enterprise package is rejected;
- client/project/site hierarchy is created;
- API key is deferred until payment/subscription activation;
- API scope and tenant isolation are enforced;
- audit log captures provisioning and API key actions.
