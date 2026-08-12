---
title: "Operational Workflow Route Map"
document_type: archive
status: SUPERSEDED
superseded_by: docs/00-CURRENT_STATE.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Operational Workflow Route Map

Status: Phase 0 deliverable for workflow continuity audit.

## Purpose

Dokumen ini memetakan route operasional normal agar workflow HRIS SaaS tidak terputus:

```text
tenant registration
  -> platform approval/provisioning
  -> PIC HR login
  -> tenant/admin setup
  -> policy
  -> role/user
  -> employee
  -> assignment
  -> attendance
  -> payroll
  -> reports
```

Dokumen ini bukan security audit. Route guard hanya dicatat bila response/guard dapat membuat workflow user berhenti.

## Organization Type Truth Table

| Organization type | Primary shape | Required baseline | Client row required | Normal operational surface | Known Phase 0 alarm |
| --- | --- | --- | --- | --- | --- |
| `single_branch` | `tenant -> default site -> employee` | tenant, default site, PIC HR admin, modules, role policy | No | Tenant Console, Admin Dashboard, Employee Dashboard, API attendance/payroll/reports | Runtime proof covers attendance-ready employee creation without forcing `client_id`. |
| `multi_branch` | `tenant -> branch/site -> employee` | tenant, branch/site baseline, PIC HR admin, modules, role policy | No unless mapped to outsourcing/client | Tenant Console, Admin Dashboard, Employee Dashboard, API attendance/payroll/reports | Phase 9 runtime proof now covers branch/site policy, selected-site employee activation, attendance, payroll, and reports. |
| `outsourcing` | `tenant -> client/project/site -> employee` | tenant, client organization, project/branch, site, PIC HR admin, modules, role policy | Yes | Platform onboarding, Admin Dashboard, Client Dashboard, Employee Dashboard, API attendance/payroll/reports | Phase 9 runtime proof now covers client/site policy, selected-site employee activation, attendance, payroll, and reports. |

## Route Source Legend

| Source | Meaning |
| --- | --- |
| Public | No logged-in tenant/operator required; intake only. |
| Platform | Platform Owner lifecycle and tenant provisioning. |
| Tenant Console | Tenant admin visibility/status surface. |
| Admin Blueprint | Tenant HR operational backoffice under `/dashboard/admin`. |
| Client Dashboard | Legacy/client-site operational surface under `/dashboard/client` and `/client/*`. |
| Employee Dashboard | Employee self-service UI. |
| API | JSON/API endpoints used by frontend workflow. |
| Legacy/demo/helper | Compatibility surface, foundation route, or route not recommended as primary workflow path. |

## Normal Workflow Route Chain

### Intake And Provisioning

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Public tenant request page | Public | `/tenant/register` | GET | none | form | HTML 200 | submit request | Ready |
| Public tenant request submit | Public | `/tenant/register` | POST | company, organization type, contact | `tenant_registration_requests` row | HTML 200 with submitted state | Platform review | Ready |
| Public tenant request API | Public/API | `/api/tenant/register` | POST | registration JSON | `tenant_registration_requests` row | JSON 200/400 | Platform review | Ready, alternative route |
| Request list | Platform | `/platform/tenant-requests` | GET | Platform Owner session | request list | HTML 200 | request detail | Ready |
| Request detail | Platform | `/platform/tenant-requests/<request_id>` | GET | request id | request detail | HTML 200/404 | approve/reject | Ready |
| Approve and convert | Platform | `/platform/tenant-requests/<request_id>/approve` | POST | request id | tenant, subscription/trial, modules, hierarchy, default roles, initial PIC admin | Redirect to tenant detail | PIC HR login | Ready |
| Compatibility convert | Platform/legacy | `/platform/tenant-requests/<request_id>/convert-to-onboarding` | POST | request id | delegates to approve+convert | Redirect | PIC HR login | Compatibility only |
| Direct onboarding page | Platform | `/platform/onboarding` | GET | optional registration request id | onboarding form | HTML 200 | direct create | Ready |
| Direct onboarding create | Platform | `/platform/onboarding/create` | POST | tenant name, org type, package, contact | tenant foundation | Redirect to onboarding detail | PIC HR login | Ready |
| Tenant provisioning detail | Platform | `/platform/onboarding/<tenant_id>` | GET | tenant id | tenant onboarding payload | HTML 200 | tenant/admin setup | Ready |
| Tenant detail | Platform | `/platform/tenants/<tenant_id>` | GET | tenant id | tenant console payload | HTML 200 | tenant/admin setup | Ready |

### PIC HR And Tenant Admin Entry

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Login | API | `/api/auth/login` | POST | PIC email/password | session user | JSON 200/4xx | tenant console/admin dashboard | Route exists; Phase 0 did not retest credential delivery. |
| Tenant console | Tenant Console | `/tenant/console` | GET | PIC HR tenant session | tenant overview payload | HTML 200 | onboarding status/admin dashboard | Ready |
| Tenant onboarding status | Tenant Console | `/tenant/onboarding/status` | GET | tenant session | readiness/status payload | HTML 200 | admin setup | Ready; operational checklist and repair action are available. |
| Admin dashboard | Admin Blueprint | `/dashboard/admin/` | GET | tenant admin session | operational overview | HTML 200 | setup policy/user/employee | Ready |

### Setup Policy

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Policy page | Admin Blueprint | `/dashboard/admin/policies` | GET | admin session, tenant/site context | policy UI | HTML 200 | create policy | Ready |
| Create policy | Admin Blueprint | `/dashboard/admin/policies/create` | POST | scope, normalized effective date, attendance controls, payroll scheme/schedule | tenant-scoped `attendance_policies` row with active/scheduled/ended UI state | Redirect to policies | employee/attendance setup | Phase 2 fixed: single branch is forced to tenant `GLOBAL`, backend dates are normalized, and policy page shows active/empty readiness. |
| Update policy | Admin Blueprint | `/dashboard/admin/policies/<policy_id>/update` | POST | policy id, policy fields | updated policy | Redirect | attendance/payroll | Ready |
| End policy | Admin Blueprint | `/dashboard/admin/policies/<policy_id>/end` | POST | policy id | ended policy | Redirect | policy replacement | Ready |
| Client site policy create | Client Dashboard | `/client/policies/create` | POST | client admin site context, normalized policy fields | site policy | Redirect to client dashboard | employee/attendance setup | Outsource/client path; Phase 2 regression covers date normalization. |

### Setup Role And User

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Settings page | Admin Blueprint | `/dashboard/admin/settings` | GET | HR superadmin session | users/roles/settings UI | HTML 200 | create/update users/roles | Ready |
| Create admin user | Admin Blueprint | `/dashboard/admin/settings/users/create` | POST | name, email, tenant admin role, password | tenant-aware `users` admin row, `must_change_password` first-login flag | Redirect to settings | operator can work | Phase 3 fixed: tenant propagation, single-branch no-client admin user, first-login copy, and tenant-scoped role permissions. |
| Update admin user | Admin Blueprint | `/dashboard/admin/settings/users/<user_id>/update` | POST | user id, user fields | updated user | Redirect | operator can work | Ready |
| Toggle admin user | Admin Blueprint | `/dashboard/admin/settings/users/<user_id>/toggle` | POST | user id | active/inactive user | Redirect | operator availability | Ready |
| Assign supervisor sites | Admin Blueprint | `/dashboard/admin/settings/users/<user_id>/assign_sites` | POST | supervisor id, site ids | supervisor site scope | Redirect | approvals/attendance supervision | Ready; branch/site workflow is covered by multi-branch runtime proof. |
| Update role permissions | Admin Blueprint | `/dashboard/admin/settings/roles/update` | POST | role key, permission flags | tenant role policy overlay for SaaS tenants, global fallback otherwise | Redirect to roles tab | user can access workflow | Phase 3 fixed for tenant-scoped workflow permissions. |
| Client user create | Client Dashboard | `/client/users/create` | POST | client/site context, role, email/password | client user | Redirect | client operator flow | Legacy/client surface; outsource/client path only. |

### Employee And Assignment

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Employees page | Admin Blueprint | `/dashboard/admin/employees` | GET | admin session | employee UI | HTML 200 | create employee | Ready |
| Create employee | Admin Blueprint | `/dashboard/admin/employees/create` | POST | employee identity/contact, optional site for multi-site/client-site tenants | `employees`, employee `users`, active `assignments` when default/selected site is clear | Redirect to employees | employee attendance | Phase 4/9 baseline fixed for single/default-site, multi-branch selected-site, and outsource selected-site tenants. |
| Update employee | Admin Blueprint | `/dashboard/admin/employees/<employee_id>/update` | POST | employee id, fields | updated employee | Redirect | operational use | Ready |
| Delete employee | Admin Blueprint | `/dashboard/admin/employees/<employee_id>/delete` | POST | employee id | deleted employee/assignment cleanup | Redirect | n/a | Ready |
| Assignments page | Admin Blueprint | `/dashboard/admin/assignments` | GET | admin session | assignment UI | HTML 200 | create assignment | Ready |
| Create assignment | Admin Blueprint | `/dashboard/admin/assignments/create` | POST | employee user, site, dates, job title | tenant-aware `assignments` row | Redirect to assignments | employee attendance | Phase 4 baseline fixed: status normalized and `tenant_id` propagated. |
| Update assignment | Admin Blueprint | `/dashboard/admin/assignments/<assignment_id>/update` | POST | assignment id, fields | updated assignment | Redirect | employee attendance | Ready |
| End assignment | Admin Blueprint | `/dashboard/admin/assignments/<assignment_id>/end` | POST | assignment id | ended assignment | Redirect | replacement assignment | Ready |
| Client employee create | Client Dashboard | `/client/employees/create` | POST | client admin site context, employee fields, assignment payload | employee row plus active/pending assignment | Redirect | employee login/attendance | Useful for outsource/client path; not primary single branch path. |
| Employee signup | Public/API | `/api/auth/signup` | POST | employee identity, company code, password/selfie | user row, pending assignment attachment | JSON 200/4xx | employee dashboard | Existing route, but should not be the only way to make employee attendance-ready. |

### Attendance

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Employee attendance UI | Employee Dashboard | `/dashboard/pegawai-enterprise/attendance` | GET | employee session | attendance UI | HTML 200 | proof/checkin | Ready |
| Attendance proof | API | `/api/attendance/proof` | GET | employee session, action/method | attendance proof token | JSON 200 | checkin/checkout | Ready |
| Checkin | API | `/api/attendance/checkin` | POST | employee session, active assignment, policy, method/proof | attendance checkin row | JSON 200/4xx | checkout/payroll/report | Phase 5/10 fixed: employee readiness exposes blockers and GPS fallback metadata; admin Attendance page shows setup blockers for selected site. |
| Checkout | API | `/api/attendance/checkout` | POST | employee session, active assignment, prior checkin context, proof | attendance checkout row | JSON 200/4xx | payroll/report | Ready if active assignment exists. |
| Today | API | `/api/attendance/today` | GET | employee session | today attendance state | JSON 200 | employee dashboard | Ready |
| Summary | API | `/api/attendance/summary` | GET | employee session | attendance summary | JSON 200 | employee dashboard/report | Ready |
| Admin attendance page | Admin Blueprint | `/dashboard/admin/attendance` | GET | admin session | attendance records/manual requests UI plus readiness blockers | HTML 200 | reports/payroll | Ready; Phase 10 readiness panel shows employee/assignment/policy/GPS fallback blockers. |
| Manual attendance | API/Admin | `/api/attendance/manual` | POST | employee/admin context | manual request/record | JSON 200/4xx | approvals | Secondary workflow, not primary Phase 0 chain. |

### Payroll

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Payroll page | Admin Blueprint | `/dashboard/admin/payroll` | GET | admin session, payroll enabled | payroll UI plus readiness blockers | HTML 200 or upgrade prompt | generate payroll | Phase 10 readiness panel shows employee/assignment/policy/module blockers before generate. |
| Payroll profile | API | `/api/payroll/profile` | GET/POST | employee email, salary/profile fields | payroll profile | JSON 200/4xx | generate payroll | Phase 6 baseline verified generate fallback when no manual profile exists. |
| Latest input | API | `/api/payroll/latest-input` | GET | employee email | latest/profile defaults | JSON 200/4xx | generate payroll | Ready |
| Generate payroll | API | `/api/payroll/generate` | POST | period, employee email, salary base | payroll row | JSON 200/4xx expected | Phase 6 fixed: tenant module `payroll` enables endpoint, legacy add-on is fallback. |
| Payroll list | API | `/api/payroll/list` | GET | period/filter | payroll rows | JSON 200/4xx | detail/approve/report | Phase 6 baseline verified single branch tenant/site with `client_id = NULL`. |
| Payroll detail | API | `/api/payroll/<payroll_id>` | GET | payroll id | payroll detail | JSON 200/404 | update/approve | Phase 6 baseline verified for single branch. |
| Payroll update | API | `/api/payroll/<payroll_id>/update` | POST | payroll id, adjustment fields | updated payroll | JSON 200/4xx | approve | Phase 6 baseline verified before approve; approved record rejects edits. |
| Payroll approve | API | `/api/payroll/<payroll_id>/approve` | POST | payroll id | approved payroll | JSON 200/4xx | report/final payroll | Phase 6 baseline verified. |
| Employee payroll view | API | `/api/payroll/my` | GET | employee session, period | own payroll | JSON 200 | employee payroll page | Ready |

### Reports

| Step | Source | Endpoint | Method | Required data | Output data | Expected response | Next step | Phase 0 status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Reports page | Admin Blueprint | `/dashboard/admin/reports` | GET | admin session | report UI plus readiness/empty-state context | HTML 200 | report APIs | Ready; Phase 10 readiness panel distinguishes setup blockers from no-data filter results. |
| Attendance report | API | `/api/reports/attendance` | GET | date range, optional client/site | attendance report payload plus empty/scope meta | JSON 200/4xx | final report | Runtime covered for single branch, multi branch site scope, outsource client/site scope, and empty-state meta. |
| Summary report | API | `/api/reports/summary` | GET | date range, optional client/site | summary payload plus empty/scope meta | JSON 200/4xx | final report | Runtime covered for single branch, multi branch site scope, and outsource client/site scope. |
| Late report | API | `/api/reports/late` | GET | date range, optional client/site | late payload plus empty/scope meta | JSON 200/4xx | advanced report | Advanced/add-on route, now tenant/site aware when enabled. |
| Absent report | API | `/api/reports/absent` | GET | date range, optional client/site | absent payload plus empty/scope meta | JSON 200/4xx | advanced report | Advanced/add-on route, now tenant/site aware when enabled. |
| Basic attendance CSV | Admin Blueprint | `/dashboard/admin/attendance/csv` | GET | site and date range | CSV file | text/csv or redirect | report/export | Basic export path; tenant-aware and not gated by Advanced Reporting add-on. |
| Advanced report APIs | API | `/api/report/*` | GET/POST | advanced reporting enabled, filters | advanced payload/export | JSON/file response | advanced reporting | Optional; tenant/site scope validated without forcing single branch into client scope. |

## Production Workflow Routes

Use these as the primary chain for normal HRIS SaaS:

- `/tenant/register`
- `/platform/tenant-requests`
- `/platform/tenant-requests/<request_id>`
- `/platform/tenant-requests/<request_id>/approve`
- `/tenant/console`
- `/tenant/onboarding/status`
- `/dashboard/admin/`
- `/dashboard/admin/policies`
- `/dashboard/admin/policies/create`
- `/dashboard/admin/settings`
- `/dashboard/admin/settings/roles/update`
- `/dashboard/admin/settings/users/create`
- `/dashboard/admin/employees`
- `/dashboard/admin/employees/create`
- `/dashboard/admin/assignments`
- `/dashboard/admin/assignments/create`
- `/dashboard/pegawai-enterprise/attendance`
- `/api/attendance/proof`
- `/api/attendance/checkin`
- `/api/attendance/checkout`
- `/dashboard/admin/payroll`
- `/api/payroll/profile`
- `/api/payroll/generate`
- `/api/payroll/list`
- `/api/payroll/<payroll_id>`
- `/api/payroll/<payroll_id>/approve`
- `/dashboard/admin/reports`
- `/api/reports/attendance`
- `/api/reports/summary`

## Compatibility Or Legacy Routes

Keep these routes working, but do not use them as the first workflow path for new single branch tenant unless explicitly needed:

- `/platform/onboarding`
- `/platform/onboarding/create`
- `/platform/tenant-requests/<request_id>/convert-to-onboarding`
- `/dashboard/client`
- `/client/*`
- `/client/subscription/api-token/*`
- `/dashboard/manual_attendance`
- `/api/report/*` advanced reporting endpoints
- `/admin/ai-analysis/*`
- `/api/admin/ai-analysis/*`
- Guard Tour, Patrol Ops, Communication, Calendar route families unless tenant/add-on needs them.

## Data Dependency Map

| Data object | Created by | Required by | Phase 0 concern |
| --- | --- | --- | --- |
| `tenant_registration_requests` | `/tenant/register`, `/api/tenant/register` | platform review/approval | Ready. |
| `tenants` | approve+convert or platform onboarding create | tenant console, admin dashboard, module gating | Ready. |
| `subscriptions` | tenant provisioning | module sync, package behavior | Ready. |
| `tenant_modules` | tenant provisioning/subscription sync | module-aware workflow | Phase 6 fixed payroll entitlement to read tenant module first. |
| `tenant_role_policies` | default role provisioning | tenant permission overlay | Ready. |
| `sites` | provisioning or admin settings/site create | policy, assignment, attendance, report | Ready for single branch default site. |
| `clients` | legacy/outsource client flow | client dashboard, outsource reporting/payroll scope | Not required for single branch. Alarm if route assumes client exists. |
| `users` | initial PIC provisioning, settings user create, signup, Phase 4 admin employee auto-activation | login/session, admin operations, employee dashboard | Phase 4 baseline fixed for admin employee create when default site is clear. |
| `employees` | admin/client employee create | HR records, payroll profile lookup, reports | Phase 4 baseline fixed: admin-created employee can be activated to attendance-ready path. |
| `assignments` | assignment create, client employee create, signup pending attach, Phase 4 admin employee auto-activation | attendance active assignment, payroll/report scope | Phase 4/8 fixed for new assignments and existing orphan repair. |
| `attendance_policies` | policy create | attendance policy resolution, payroll schedule/scheme | Phase 2 verified for single branch, multi branch, and outsource/client site policy. |
| `attendance` | checkin/checkout/manual attendance | payroll, reports | Ready if assignment exists. |
| `payroll_profiles` | payroll profile save/generate fallback | payroll generate | Phase 6 generate fallback verified without manual profile. |
| `payroll` | payroll generate | payroll list/detail/report | Phase 6 baseline fixed for generate/list/detail/update/approve. |

## Expected Response Contract

| Route family | Expected type | Phase 0 note |
| --- | --- | --- |
| Public tenant pages | HTML | OK for human flow. |
| Platform pages/actions | HTML redirect or HTML 200 | OK for human flow. |
| Tenant/Admin pages | HTML | OK for human flow. |
| Admin create/update forms | Redirect with flash | OK for human flow. |
| Employee attendance APIs | JSON | Must stay JSON because employee frontend expects payload. |
| Payroll APIs | JSON | Phase 6 fixed module/add-on blocker responses for core payroll APIs. |
| Report APIs | JSON or file download | Basic report should not require advanced report add-on. |

## Phase 0 Alarms

These alarms are intentionally left unresolved in Phase 0 so they are not forgotten:

- [x] Alarm P1: employee create route must not leave employee without login/assignment path when a default site can be safely resolved.
- [x] Alarm P1: assignment helper must normalize status and tenant context for new/updated assignments.
- [x] Alarm P1 resolved: attendance checkin now has a clear preflight/readiness reason before submit.
- [x] Alarm P1: payroll enablement must align with SaaS `tenant_modules.payroll`.
- [x] Alarm P1: payroll API should return JSON errors, not HTML, when called by frontend.
- [x] Alarm P2 resolved: single branch remains tenant/site based and is not forced into client outsourcing model.
- [x] Alarm P2 resolved: multi branch full workflow has runtime proof.
- [x] Alarm P2 resolved: outsource full workflow has runtime proof after single branch chain is stable.
- [x] Alarm P2 resolved: UI exposes setup checklist and per-employee readiness so PIC HR knows the next action.
- [x] Alarm P2 resolved: existing employee/user/assignment orphan rows have scanner, repair helper, and employee-list repair action.
- [x] Alarm P2 resolved: Attendance, Payroll, and Reports pages expose readiness blockers and empty-state guidance from the operational workflow helper.

## Phase 0 Exit Summary

- [x] Truth table for single branch, multi branch, and outsourcing is documented.
- [x] Normal operational route chain is documented.
- [x] Route source categories are documented.
- [x] Data dependencies are documented.
- [x] Production workflow routes are separated from compatibility/legacy routes.
- [x] Expected response contract is documented.
- [x] Skip/alarm memory is documented for items that need later phases.

Phase 0 does not claim that the workflow already passes end-to-end. It only completes the map needed to fix the workflow in the right order.
