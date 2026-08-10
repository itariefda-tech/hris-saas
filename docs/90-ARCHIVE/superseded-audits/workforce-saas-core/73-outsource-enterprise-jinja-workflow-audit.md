---
title: "73 - Outsource Enterprise Jinja Workflow Audit"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# 73 - Outsource Enterprise Jinja Workflow Audit

Tanggal audit: 2026-06-26

## Scope

Audit ini fokus pada workflow Jinja/runtime untuk jalur:

`outsourcing_workforce -> HRIS_ENTERPRISE/full enterprise tier -> admin dashboard -> client dashboard -> employee dashboard v2`

Tujuan audit:

- Memastikan workflow tidak terputus oleh template Jinja, route, atau context yang hilang.
- Mencari indikasi mock/stub/placeholder yang menutupi workflow runtime.
- Mencari orphan template, `url_for` endpoint hilang, duplicate route, dan domain name/label yang dapat membingungkan jalur tenant/client/site.
- Memastikan jalur employee v2 tidak hanya preview/mock, tetapi menerima payload runtime dari tenant/client/site/assignment.

## Commands Run

```bash
.venv/bin/pytest tests/test_operational_workflow_continuity.py -q
.venv/bin/pytest tests/test_employee_dashboard_v2.py -q
.venv/bin/pytest tests/test_client_subscription_portal.py tests/test_theme_owner_settings.py -q
.venv/bin/python - <<'PY'
# Static audit:
# - collect Flask endpoints
# - scan templates/*.html url_for(...)
# - compare endpoint existence
# - compare render_template/include/extends usage for template orphan candidates
# - detect duplicate Flask rule + method pairs
PY
.venv/bin/python - <<'PY'
# Runtime smoke:
# - create temp DB
# - provision outsourcing_workforce tenant with HRIS_ENTERPRISE
# - enable enterprise + employee_dashboard_enterprise
# - open admin dashboard, client dashboard, employee v2 home, employee v2 attendance, employee v2 API
PY
```

## Runtime Result

### Passed

- `tests/test_operational_workflow_continuity.py`: `12 passed`
- `tests/test_client_subscription_portal.py tests/test_theme_owner_settings.py`: `14 passed`
- Ad-hoc runtime smoke for requested path passed:
  - `/dashboard/admin/` -> 200
  - `/dashboard/admin/clients` -> 200
  - `/dashboard/admin/sites` -> 200
  - `/dashboard/admin/employees` -> 200
  - `/dashboard/client` as `client_admin` -> 200
  - `/dashboard/pegawai-enterprise` as employee -> 200
  - `/dashboard/pegawai-enterprise/attendance` as employee -> 200
  - `/api/employee/dashboard-v2` as employee -> 200

The runtime smoke also verified active assignment continuity:

- `tenant_id` propagated to assignment.
- `client_id` propagated to assignment.
- `site_id` propagated to assignment.
- Employee v2 payload reported `employee_dashboard_enterprise = true`.
- Employee v2 payload resolved the active site label from runtime data.

## Findings

### P1 - Employee V2 Test Suite Is Partially Blocked by Local Python Hashing Support

`tests/test_employee_dashboard_v2.py` failed before most route assertions because the active Python/OpenSSL build does not expose `hashlib.scrypt`, while Werkzeug defaults to `scrypt`.

Observed failure:

```text
AttributeError: module 'hashlib' has no attribute 'scrypt'
```

Impact:

- This blocks employee v2 regression coverage in this local environment.
- It does not prove the product workflow is broken, because the ad-hoc runtime smoke using app helpers passed.
- It does mean CI/local test reliability is brittle unless the test hash method is pinned to a compatible method or Python/OpenSSL is aligned.

Recommendation:

- Pin test password hashes to a supported method such as `pbkdf2:sha256` in `tests/test_employee_dashboard_v2.py`, or configure Werkzeug hashing for this environment.

### P1 - Employee V2 Navigation Guardrail Test Found a Real Static Drift

One static assertion in `tests/test_employee_dashboard_v2.py` failed independently of `hashlib.scrypt`:

```text
assert 'EmployeeV2GroupShell?.navigateToUrl?.(new URL(location.href), { push: false })' in navigation_js
```

Current `static/js/employee_v2_navigation.js` uses group shell navigation in normal navigation paths, but the exact popstate guardrail string expected by the test is no longer present.

Impact:

- This may indicate the group-shell/back-button no-swap guardrail drifted from the intended implementation.
- Runtime route smoke still returns 200, but browser navigation behavior should be rechecked for employee v2 group pages.

Recommendation:

- Reconcile `employee_v2_navigation.js` with the guardrail expectation, or update the test only if the new implementation is intentionally equivalent.

### P2 - Orphan Jinja Template With Broken `url_for` Endpoints

Static Jinja audit found 4 missing endpoints, all inside an orphan template:

```text
templates/dashboard/admin_shifts.html:22 admin.settings_shifts_create
templates/dashboard/admin_shifts.html:66 admin.settings_shifts_update
templates/dashboard/admin_shifts.html:70 admin.settings_shifts_toggle
templates/dashboard/admin_shifts.html:74 admin.settings_shifts_delete
```

The same audit found `dashboard/admin_shifts.html` is not referenced by `render_template`, `include`, or `extends`.

Impact:

- Not currently breaking the requested outsource/admin/client/employee v2 path.
- If the template is reactivated later, it will break immediately.

Recommendation:

- Delete the template if the shift workflow moved elsewhere, or restore the matching blueprint routes before linking it again.

### P3 - `admin_manual_attendance.html` Also Appears Orphaned

Static audit marked:

```text
dashboard/admin_manual_attendance.html
```

as not referenced by `render_template`, `include`, or `extends`.

Impact:

- No current break detected in requested workflow.
- Possible legacy template that can confuse future route/template maintenance.

Recommendation:

- Confirm whether manual attendance now renders through `admin_attendance.html`; if yes, archive/delete the orphan.

### P3 - Domain Label Defaults Are Runtime-Safe but Can Look Generic

The ad-hoc outsource enterprise smoke produced employee v2 payload:

```text
employee_v2_client_label = "Default Client"
employee_v2_site_label = "Audit 73 Site"
```

This happened because the probe did not rename the provisioned default client. The route/context did not break, and `client_id/site_id` were correct.

Impact:

- Workflow is connected, but default naming can look like mock data if tenant onboarding does not rename client organization.

Recommendation:

- In platform onboarding for outsourcing tenants, require/encourage a real client organization name before handoff, or surface a readiness warning while client name remains `Default Client`.

## No-Break Evidence

### Outsource Enterprise Product Rules

Code audit confirms:

- `TENANT_ORG_OUTSOURCING` maps to `EXPERIENCE_PROFILE_ENTERPRISE_WORKFORCE_OPS`.
- Outsourcing recommendation forces `SUBSCRIPTION_PACKAGE_HRIS_ENTERPRISE`.
- Enterprise package enables the enterprise workforce profile and enterprise dashboard shape.
- Admin menu visibility keeps outsourcing enterprise surfaces available while single/multi branch hide client-heavy surfaces.

### Jinja Endpoint Integrity

Static endpoint scan:

- Flask endpoints discovered: `279`
- Missing `url_for` endpoints in active templates: none found.
- Missing `url_for` endpoints found only in orphan `admin_shifts.html`.
- Duplicate Flask rule+method pairs: `0`

### Runtime Workflow Continuity

Existing regression suite confirms:

- Single branch registration to report path.
- Multi branch selected-site employee workflow.
- Outsource client/site employee workflow to payroll and reports.
- Orphan repair idempotency.
- Tenant onboarding status/repair/admin pages.
- Admin role/user/policy continuity.
- Platform tenant list/detail tenant isolation.
- Advanced report/export tenant scope.

Ad-hoc runtime smoke extends the proof for this audit by adding:

- Client dashboard render after outsource enterprise setup.
- Employee v2 home render after employee assignment.
- Employee v2 attendance render after employee assignment.
- Employee v2 API payload under the same tenant/client/site context.

## Audit Verdict

Requested workflow is not currently broken at the runtime Jinja/route level:

`outsourcing_workforce -> HRIS_ENTERPRISE -> admin dashboard -> client dashboard -> employee v2`

No active duplicate route, active missing Jinja endpoint, or runtime orphan break was found on that path.

Main risks to resolve next:

1. Make employee v2 tests runnable in the current environment by avoiding unsupported `hashlib.scrypt`.
2. Reconcile the employee v2 navigation guardrail drift.
3. Remove or repair orphan templates, especially `admin_shifts.html`.
4. Add a first-class regression test that combines outsource enterprise, client dashboard, and employee v2 in one test instead of relying on separate coverage plus ad-hoc smoke.

## Resolution Update - 2026-06-27

Status: completed for the Jinja/runtime workflow audit scope.

Implemented changes:

- Removed orphan legacy templates:
  - `templates/dashboard/admin_shifts.html`
  - `templates/dashboard/admin_manual_attendance.html`
- Extended `tests/test_operational_workflow_continuity.py::test_outsource_client_site_employee_workflow_reaches_report` into a first-class runtime regression for:
  - outsourcing tenant with `HRIS_ENTERPRISE`
  - admin dashboard routes
  - client dashboard route as scoped `client_admin`
  - employee v2 home
  - employee v2 attendance
  - employee v2 API payload
  - assignment continuity through tenant/client/site
- Confirmed password hashing is no longer blocked by `hashlib.scrypt`; app test hashes use `pbkdf2:sha256` through `_generate_password_hash`.
- Confirmed employee v2 navigation popstate guardrail is present in `static/js/employee_v2_navigation.js`:
  - `EmployeeV2GroupShell?.navigateToUrl?.(new URL(location.href), { push: false })`

Verification output:

```text
.venv/bin/pytest tests/test_operational_workflow_continuity.py -q
12 passed in 79.62s

.venv/bin/pytest tests/test_client_subscription_portal.py tests/test_theme_owner_settings.py -q
14 passed in 18.87s

Static Jinja scan:
missing_url_for_count = 0
deleted_orphan_present = {
  'dashboard/admin_shifts.html': False,
  'dashboard/admin_manual_attendance.html': False
}
render_refs = {
  'dashboard/admin_shifts.html': False,
  'dashboard/admin_manual_attendance.html': False
}
```

Additional note:

- `tests/test_employee_dashboard_v2.py` is no longer blocked by the original `hashlib.scrypt` failure, but the full suite currently has residual failures outside this audit's Jinja continuity scope: attendance owner override expectation, security add-on route expectations, personal content markers, and asset budget thresholds. Latest local result: `26 passed, 6 failed`.

## Next Production Steps

Recommended next steps toward final production:

1. Resolve the residual `tests/test_employee_dashboard_v2.py` failures or split obsolete expectations from active product behavior.
2. Add the static Jinja endpoint/orphan scan as a committed CI test so missing `url_for` endpoints cannot re-enter silently.
3. Run a browser smoke pass for the outsource enterprise path with real session navigation, including back/forward group shell behavior.
4. Freeze production readiness gates for tenant onboarding, client scope, employee assignment, attendance proof, payroll/report export, and audit logging.
5. Perform production cutover checks: PostgreSQL migration rehearsal, backup/restore rehearsal, secrets/env review, worker/scheduler review, observability alerts, and rollback plan.
