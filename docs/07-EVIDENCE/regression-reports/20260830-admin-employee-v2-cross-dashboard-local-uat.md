---
title: Admin Employee V2 Cross-dashboard Local Closure and Manual UAT
document_type: evidence
status: ACTIVE
module: cross-module
concern: admin-employee-v2-connectivity
environment: disposable-local-sqlite
verified_at: 2026-08-30
verified_against_commit: worktree
canonical_references:
  - ../../05-MODULES/assignment.md
  - ../../05-MODULES/employee.md
  - ../../05-MODULES/attendance.md
  - ../../04-DECISIONS/ADR-002-employee-contact-identity-separation.md
  - ../../04-DECISIONS/ADR-003-assignment-dated-domain.md
  - ../../04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
code_references:
  - ../../../app.py
  - ../../../tests/test_employee_dashboard_v2.py
  - ../../../tests/test_admin_employee_v2_connectivity.py
---

# Admin Employee V2 Cross-dashboard Local Closure and Manual UAT

This document is local implementation evidence plus the operator checklist. It is not
proof of staging/production acceptance or authority to mutate unrelated operational
data.

## Result

The local cross-dashboard path is closed in both directions:

```text
Admin Assignment edit
-> dated Assignment persistence
-> Employee V2 hard reload
-> updated job title

Employee V2 GPS check-in
-> Attendance persistence with tenant/Employee/Assignment IDs
-> Admin Overview hard refresh
-> Pegawai hadir +1
```

The browser proof uses two independent authenticated contexts. The Assignment fixture
has a null `employee_user_id`; Employee resolution therefore uses the canonical
provisioning link to `employee_id`. Optional lazy Employee panels and settings polling
are replaced with deterministic local responses so the single-thread test server does
not serialize unrelated prefetch traffic; the Assignment UI, Employee shell/hard
reload, Attendance readiness/proof/check-in APIs, database writes, and Admin Overview
render remain real.

## Automated verification

Primary cross-module command:

```text
.venv/bin/python -m pytest -q \
  tests/test_employee_dashboard_v2.py \
  tests/test_employee_account_phase_k.py \
  tests/test_admin_employee_v2_connectivity.py \
  tests/test_attendance_payroll_integration.py
```

Result: **79 PASS, 0 FAIL, 0 SKIP** in 1,204.87 seconds. This includes the real
Chromium two-session case, tenant-scoped Admin connectivity, Employee V2 identity and
effective-date tests, assisted account behavior, and Attendance-to-Payroll integration.

A focused post-run gate repeated the canonical identity/tenant fail-closed assertion
and covered downstream Break plus Patrol Ops behavior: **4 PASS, 0 FAIL, 0 SKIP** in
32.18 seconds. Python compilation, patch whitespace validation, and documentation
validation also pass; documentation reports 356 Markdown files, zero broken link,
zero duplicate authority/roadmap, and zero metadata/stale-reference violation.

An initial direct `pytest` invocation failed during collection because this checkout
expects module execution for repository-root import resolution. It performed no test
or data mutation; the canonical `.venv/bin/python -m pytest` invocation above is the
recorded result.

## Automated versus operator responsibility

| Concern | Automated gate | Manual operator/UAT |
|---|---|---|
| Canonical Employee identity | Proves provisioning `user_id -> employee_id`, no email lookup, tenant equality, and fail-closed ambiguity | Confirm the chosen test Employee and account are the intended same person |
| Assignment effective date | Proves future/expired rows are not returned as current | Confirm the UAT Assignment dates are correct before saving |
| Admin -> Employee | Real Admin form POST, CSRF/session, persistence, independent Employee session, cache-disabled reload, DOM assertion | Confirm wording, placement, and visual usability on the actual supported browser/device |
| Employee -> Admin | Real GPS readiness/proof/check-in, tenant/Employee/Assignment persistence, independent Admin refresh, KPI `0 -> 1` | Confirm physical permission prompt, site radius, operational timestamp, and expected KPI delta |
| Tenant/RBAC | Existing tenant-scope and role regression | Use only a designated tenant and least-privilege Admin role planned for operations |
| Production acceptance | Not covered by local disposable tests | Named owner records PASS, screenshots, time, browser/device, and any deviation |

## Fast manual UAT — about 10 minutes

Use one designated non-production/test Employee. Do not use a payroll-critical person
or delete Attendance evidence to reset the test.

### Preconditions

- Browser A is logged in as the authorized Admin; Browser B is an incognito/private
  session logged in as the designated Employee.
- Both accounts belong to the same tenant. The Employee account is `READY` and linked
  to the intended Employee record.
- The Employee has one effective `ACTIVE` Assignment for today, plus a valid Roster,
  Shift, Site coordinates/radius, and Attendance policy.
- Record the original job title and current `Pegawai hadir` value. If the Employee has
  already checked in today, use another designated test Employee/day; do not delete an
  existing event.

### UAT-01 — Admin Assignment to Employee hard reload

1. In Browser A open `Admin -> HR Management -> Assignment -> Daftar Assignment`.
2. Filter the designated Client/Site and open `Edit` for the test Employee.
3. Change only `Jabatan` to a unique reversible value such as
   `UAT Cross Dashboard 20260830`; keep Employee, Site, start/end dates, and status.
4. Save and confirm the Assignment row shows the new value.
5. In Browser B open Employee V2 Home and perform a hard reload:
   macOS Chrome `Cmd+Shift+R`; Windows Chrome/Edge `Ctrl+Shift+R`.
6. PASS when the new job title appears while Employee name, Client, and Site remain
   correct. Capture the Admin row and Employee header screenshots.
7. Restore the original job title through the same Admin form, hard reload Browser B,
   and confirm the original value returns.

### UAT-02 — Employee Attendance to Admin refresh

1. Record the `Pegawai hadir` value in Browser A Admin Overview.
2. In Browser B open `Attendance`, select/use the intended method, grant the physical
   browser permission, capture location/proof, and press `Check-in` once.
3. PASS on Employee when the UI reports `Presensi tercatat` and the event appears in
   today's history after reload.
4. Hard refresh Browser A Admin Overview.
5. PASS on Admin when `Pegawai hadir` increases exactly by one and the designated
   Employee appears in the tenant-scoped Attendance view.
6. Complete normal checkout later if required by policy. Do not manually remove or
   rewrite the event.

### Stop conditions

Stop and record FAIL without retrying destructive work when any of these occurs:

- another Employee, Client, Site, or tenant appears;
- the Admin save succeeds but the Assignment row does not persist after reload;
- Employee still shows the old title after a true hard reload;
- check-in produces no persisted history, duplicates an event, or changes the wrong
  tenant's KPI;
- permission, geolocation, Roster/publication, policy, or effective-date readiness is
  blocked. Capture the exact UI message rather than bypassing it.

## Operator sign-off record

| Case | Result | Time (WIB) | Browser/device | Evidence path | Notes |
|---|---|---|---|---|---|
| UAT-01 Admin -> Employee | PENDING |  |  |  |  |
| UAT-02 Employee -> Admin | PENDING |  |  |  |  |
| Original job title restored | PENDING |  |  |  |  |

Acceptance requires all three rows PASS, no cross-tenant/identity deviation, and no
unexplained browser or server error. Until then, the automated local closure is green
but operator UAT remains pending.
