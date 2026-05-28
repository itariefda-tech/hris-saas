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
3. Create onboarding tenant
   |
   v
4. Select organization type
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
8. Starter API key provisioning where eligible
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
18. API key revoke
   |
   v
19. Trial restriction behavior
```

## Single Branch Flow

```text
Platform Owner
  -> Create Tenant
  -> Single Branch Company
  -> Recommended HRIS Pro
  -> Provision Tenant
  -> Tenant Admin Login
  -> Employee CRUD
  -> Attendance
  -> Payroll
  -> Report
  -> Audit
```

Validation points:

- recommendation returns HRIS Pro;
- tenant becomes ready;
- tenant admin console renders;
- core HR modules are available according to package;
- audit events record provisioning.

## Multi Branch Flow

```text
Platform Owner
  -> Create Tenant
  -> Multi Branch Company
  -> Recommended HRIS Pro Plus
  -> Provision Branch Structure
  -> Branch Admin Flow
  -> Attendance / Payroll
  -> Reporting
  -> Audit
```

Validation points:

- recommendation returns HRIS Pro Plus;
- branch/module foundation is enabled;
- branch-scoped governance remains isolated;
- audit route visibility is available.

## Outsource Enterprise Flow

```text
Platform Owner
  -> Create Tenant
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
- starter API key is generated;
- API scope and tenant isolation are enforced;
- audit log captures provisioning and API key actions.
