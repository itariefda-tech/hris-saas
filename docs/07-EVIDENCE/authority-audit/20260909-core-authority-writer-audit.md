---
title: Core Authority and Legacy Writer Audit 2026-09-09
document_type: evidence
status: HISTORICAL
module: core-authority
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - app.py
  - services/pkwt.py
  - services/employee/validation.py
  - static/js/client_dashboard.js
  - templates/dashboard/client.html
  - tests/test_employee_core7_phase5.py
  - tests/test_hris_flow_integrity.py
  - tests/test_workforce_saas_phase2_3_baseline.py
---

# Core Authority & Legacy Writer Audit — 2026-09-09

Status: **COMPLETE — GATE PASS AFTER FOCUSED REMEDIATION**

Repository: `hris-saas`

Branch/HEAD: `dev` / `5e3724f`
Baseline: `docs/00-CURRENT-APPLICATION-MAP.md` plus runtime, schema,
migrations, and focused tests.

Project Workforce / Project Workspace is excluded. Non-core add-ons are included only
when they write or alter a core authority.

## 1. Verdict

# CORE AUTHORITY GATE — PASS

The official downstream chain is singular and verified:

```text
employee_rosters
→ attendance_events
→ attendance_calculations
→ approved + locked timesheets
→ approved overtime + active locked overtime period
→ payroll (official_calculation_source=approved_timesheet_and_overtime)
```

No active official Payroll generator reads legacy `attendance`, an unlocked
Timesheet, or Assignment Shift as its official input. `employee_schedules` is not
consulted by the work-plan resolver and its browser sync route returns `410` before
the retained migration helper can run.

The three P1 writer families found by the audit are now fenced without migration or
business-policy expansion:

1. Client Portal Employee update omits `employees.is_active` from its profile SQL and
   rejects/audits any attempted lifecycle toggle.
2. Client Portal Employee delete remains a registered compatibility route but is
   fail-closed. It no longer mutates Employee, Assignment, or pending-assignment rows;
   the dangerous UI action was removed.
3. The shared generic Employment contract validator rejects case-insensitive PKWT
   input before persistence. Admin generic contract, import, Movement, and Rehire
   callers therefore cannot bypass `services/pkwt.py`.

One previously unknown P0 cross-domain leak was corrected in this audit. Approved
`guard_tour_setup` control requests stored in `leave_requests` were treated as real
Leave by check-in readiness, Attendance Calculation, and absence reporting. Those
rows are now excluded from all three consumers, with focused regression coverage.

## 2. Method and counting

The audit traced registered mutation routes, callable services/helpers, direct SQL,
background/operator functions, imports, compatibility bridges, and relevant tests.
Bootstrap repair SQL is separated from business writers.

A writer family is one logical mutation contract. URL aliases sharing one handler
count once. Several SQL statements in one domain transaction also count once. The
counts are therefore intentionally lower than the 294 raw core-table SQL mutations
identified during static extraction.

| Measure | Count |
|---|---:|
| Canonical concepts inspected | 21 |
| Logical writer families mapped | 92 |
| Active writer families | 89 |
| Dead/fail-closed writer families retained as evidence | 3 |
| Safe canonical writers | 39 |
| Safe adapters | 32 |
| Direct writers requiring review | 3 |
| Duplicate-business-logic writers | 6 |
| Active legacy compatibility writers | 9 |
| Dangerous parallel authorities after remediation | 0 |

The active classification counts total 89. No dangerous parallel authority means
that no second table is consumed as an official fact owner. It does not make the
direct or duplicate-rule writers safe.

## 3. Authority matrix

| Concept | Canonical Authority | Writers | Shared Service? | Parallel Writer? | Risk |
|---|---|---:|---|---|---|
| Tenant / Akun Bisnis | `tenants` | 3 | Partial | No | LOW |
| Employee identity | `employees` | 9 | Partial | No | MEDIUM — legacy profile duplication |
| Employment/history | `employee_employments` + periods/history | 8 | Mostly | No | MEDIUM |
| Position/Jabatan | `positions.id` | 4 | Yes, coordinator | No | LOW |
| Organization unit | `departments.id` / structure owner | 3 | Yes | No | LOW |
| Client | `clients.id` | 2 | Mostly | No | LOW |
| Operational location | `sites.id` | 3 | Partial | No | MEDIUM |
| Assignment | `assignments` | 8 | Mostly | No | LOW — legacy delete fail-closed |
| PKWT | `employee_contracts` via `services/pkwt.py` | 7 | Partial | No; generic path rejects PKWT | LOW |
| Shift master | `shifts` | 3 | Yes | No | LOW |
| Work Mode | `work_mode_policies` + versions | 2 | Yes | No | LOW |
| Daily schedule | `employee_rosters` | 14 | Partial | No | MEDIUM |
| Roster publication | `roster_publications` + items | 1 | Yes | Evidence only | LOW |
| Attendance fact | `attendance_events` | 6 | Yes | Legacy projection only | LOW |
| Attendance result | `attendance_calculations` | 2 | Yes | No | LOW |
| Leave | `leave_requests` | 6 | Mostly | Add-on control subtype contained | MEDIUM |
| Timesheet | `timesheets` + entries/history | 5 | Yes | No | LOW |
| Overtime | `overtime_*` request/calculation/lock tables | 8 | Yes | No | LOW |
| Payroll | `payroll` | 5 | Yes | No official legacy writer | LOW |
| User/authentication | `users` + session/provisioning state | 5 | Partial | Employee remains separate | MEDIUM |
| Approval routing | `approval_*` for orchestration only | 2 | Yes | Source domain remains owner | LOW |

## 4. Writer convergence matrix

### 4.1 Employee, Employment, Position, User

| Entry Point | Route/API | Service/Handler | DB Target | Validation Owner | Classification |
|---|---|---|---|---|---|
| Admin single create | `POST /dashboard/admin/employees/create` | `_create_employee` then Tab-6/readiness helpers | `employees` + aggregate children | Route plus several services | DUPLICATE BUSINESS LOGIC |
| Import promotion | Employee import commit/candidate approval | `EmployeeCreateCoordinator` | Employee aggregate | Employee import/create domain | SAFE CANONICAL WRITER |
| Client create | `POST /client/employees/create` | `_create_employee` then Assignment or pending bridge | `employees`, `assignments` or pending table | Legacy Client route | LEGACY COMPATIBILITY WRITER |
| Admin edit | `POST /dashboard/admin/employees/<id>/update` | root helper plus aggregate services | `employees` + aggregate | Route + Employee services | DIRECT WRITER — REVIEW REQUIRED |
| Client edit | `POST /client/employees/<id>/update` | `_update_employee` | Employee profile only | Legacy route; lifecycle status preserved | DIRECT WRITER — REVIEW REQUIRED (P2) |
| Movement | movement create/submit/approve/apply | `MovementService` | Employment/history; optional Assignment/contract | Employee domain | SAFE CANONICAL WRITER |
| Rehire | rehire create/submit/approve/apply | `RehireService` | Employment periods/history + effects | Employee domain | SAFE CANONICAL WRITER |
| Resign | single and bulk lifecycle actions | `ResignationService` | Employment/lifecycle/Assignment/User effects | Employee lifecycle domain | SAFE CANONICAL WRITER |
| Admin archive | single and bulk archive | `EmployeeArchiveService` | soft archive + lifecycle event | Employee lifecycle domain | SAFE CANONICAL WRITER |
| Client delete | `POST /client/employees/delete` | fail-closed compatibility handler | none; audit event only | canonical lifecycle required | READ-ONLY LEGACY / FAIL-CLOSED |
| Account provisioning | assisted single/bulk and readiness hooks | account services/helpers | `users` + provisioning/session | Auth/Employee adapter | SAFE ADAPTER |
| Position from Employee edit | unified form/Tab 6 | resolver + `EmploymentService` + coordinator | `positions`, Employment, active Assignment | Position coordinator after ID resolution | SAFE ADAPTER |
| Position inline | `PUT /dashboard/admin/employees/<id>/position` | `sync_employee_position` | Employment + active Assignment | canonical `positions.id` | SAFE ADAPTER |
| Position Movement/Rehire | workflow apply | Employment service/coordinator | Employment + active Assignment | canonical `positions.id` | SAFE ADAPTER |
| Position Assignment | Assignment create/update | `AssignmentService` → coordinator | Assignment + current Employment | canonical `positions.id` | SAFE ADAPTER |
| Admin/client user create/toggle | auth/admin/client routes | shared user helpers | `users` | Auth route rules | DUPLICATE BUSINESS LOGIC |

Employee is not User in schema or canonical resolution. Assignment and Roster use
`employee_id` as canonical identity and tolerate `employee_user_id` only as a
compatibility link. Email is still used by several legacy joins, but it does not
replace Employee ID in the official Attendance-to-Payroll chain.

### 4.2 Assignment

| Entry Point | Route/API | Service/Handler | DB Target | Validation Owner | Classification |
|---|---|---|---|---|---|
| Admin single create | Assignment create | `AssignmentService.create_assignment` | `assignments` | Assignment service | SAFE CANONICAL WRITER |
| Admin bulk create | Assignment bulk form | per-row shared Assignment service in one transaction | `assignments` | Assignment service | SAFE ADAPTER |
| Edit/replacement | Assignment update | `AssignmentService.update_assignment` | `assignments` | dated replacement/overlap service | SAFE ADAPTER |
| End/archive compatibility | Assignment actions | service `end_assignment` / `archive_assignment` | `assignments` | Assignment service | SAFE ADAPTER |
| Movement/Rehire effect | Employee workflow apply | `AssignmentService` | `assignments` | Employee workflow + Assignment owner | SAFE ADAPTER |
| Client create with User | Client Employee create | `_create_assignment_with_log` → Assignment service | `assignments` | Assignment service | SAFE ADAPTER |
| Client create without User | Client Employee create | `_create_pending_assignment` | pending bridge | Legacy compatibility | LEGACY COMPATIBILITY WRITER |
| Client delete | Client Employee delete | fail-closed route; no helper call | none | canonical lifecycle required | READ-ONLY LEGACY / FAIL-CLOSED |
| Exit lifecycle | Resign/movement lifecycle | Employee lifecycle effects | `assignments` status/end date | Lifecycle + Assignment semantics | SAFE ADAPTER |

The normal Assignment service validates Site existence/active state, Site→Client and
tenant consistency, Employee/User identity, date order, same-start conflict, dated
replacement, and Position ID. It ignores deprecated Shift and Work Mode inputs.

### 4.3 PKWT and generic employment contracts

| Entry Point | Route/API | Service/Handler | DB Target | Validation Owner | Classification |
|---|---|---|---|---|---|
| PKWT create/edit draft | `/api/employment-contracts*` | `services/pkwt.py` | `employee_contracts` | PKWT domain | SAFE CANONICAL WRITER |
| PKWT activate | PKWT action API | `pkwt.activate` | `employee_contracts` + audit | PKWT domain | SAFE CANONICAL WRITER |
| PKWT renew/stop/terminate | PKWT action API | `pkwt.decide/terminate` | `employee_contracts` + audit | PKWT domain | SAFE CANONICAL WRITER |
| PKWT expiry refresh | PKWT list/scheduler-compatible refresh | `pkwt.refresh_expiry` | `employee_contracts` | PKWT domain | SAFE CANONICAL WRITER |
| PKWT document mark | generate-document API | `pkwt.mark_document_generated` | `employee_contracts` | PKWT domain | SAFE ADAPTER |
| Employee generic contract | `POST .../employment/contracts` | `EmploymentService.create_contract` | `employee_contracts` | shared generic validator; PKWT rejected | SAFE CANONICAL WRITER for non-PKWT history |
| Import Contracts sheet | import commit | generic Employment contract service | `employee_contracts` | same generic validator; PKWT rejected | SAFE ADAPTER for non-PKWT history |
| Movement/Rehire contract effect | workflow apply | generic Employment contract service | `employee_contracts` | same generic validator; PKWT rejected | SAFE ADAPTER for non-PKWT history |

Generic non-PKWT employment history can legitimately share the physical table. The
shared discriminator guard now reserves `PKWT` for `services/pkwt.py`, so every
generic caller fails before persistence while the canonical PKWT contract remains
unchanged.

### 4.4 Shift, Work Mode, and Roster

| Entry Point | Route/API | Service/Handler | DB Target | Validation Owner | Classification |
|---|---|---|---|---|---|
| Shift CRUD | Work Rules settings | shared shift helpers | `shifts` | Shift owner/scope validator | SAFE CANONICAL WRITER |
| Daily Shift setup | Roster setup preview/save | `daily_roster_shift_setup.execute` | `shifts` | shared shift insert + preview token | SAFE ADAPTER |
| Rotation Shift setup | Roster group setup | group setup service/shared insert | `shifts` | rotation + Shift owner | SAFE ADAPTER |
| Work Mode create | settings | create + append version | policy + version tables | Work Mode owner | SAFE CANONICAL WRITER |
| Work Mode update | settings | update + retire/append version | policy + version tables | Work Mode owner | SAFE CANONICAL WRITER |
| Daily single roster | `POST /rosters/save` | payload validator → `_upsert_employee_roster` | `employee_rosters` | roster validation | SAFE CANONICAL WRITER |
| Bulk roster | preview/apply | R1G preflight/apply | `employee_rosters` | bulk preflight | SAFE ADAPTER |
| List edit | `POST /rosters/<id>/edit` | `_update_employee_roster_by_id` | `employee_rosters` | roster validation + CAS/lock | SAFE CANONICAL WRITER |
| Draft delete/bulk delete | roster delete/selected action | `_delete_employee_roster_by_id` | `employee_rosters` | scope + mutable/lock guard | SAFE CANONICAL WRITER |
| CSV import | `POST /rosters/import` | import parser → shared upsert | `employee_rosters` | roster validator | SAFE ADAPTER |
| Copy | `POST /rosters/copy` | copied values → shared upsert | `employee_rosters` | roster validator | SAFE ADAPTER |
| Rotation apply | rotation apply | preflight + rotation insert helper | `employee_rosters` | rotation contract | SAFE ADAPTER |
| Scheduled crew change | approved apply | direct roster insert/update after fresh checksum | `employee_rosters` | scheduled-change contract | DUPLICATE BUSINESS LOGIC |
| Duty Coverage planned | case apply | `DutyCoverageApplyService` | `employee_rosters` | coverage-specific invariant set | DUPLICATE BUSINESS LOGIC |
| Duty Coverage emergency | emergency apply | `DutyCoverageEmergencyApplyService` | `employee_rosters` | emergency override contract | DUPLICATE BUSINESS LOGIC |
| Duty Coverage recovery | recovery request | exact snapshot CAS restore/delete | `employee_rosters` | coverage recovery owner | SAFE ADAPTER |
| Publication/finalization | `POST /rosters/lock` | `_publish_employee_rosters` | roster lock + publication/items | completeness/snapshot/checksum | SAFE CANONICAL WRITER |
| Assignment Shift migration | CLI/operator migration | R1C dry-run/checksum/apply | `employee_rosters` | migration contract | LEGACY COMPATIBILITY WRITER |
| Legacy Schedule sync | retired settings route | immediate `410`; helper retained/tested | none at runtime route | fail-closed | DEAD / UNREACHABLE |

Answer to the priority question: all **active operational schedule consumers** use
`employee_rosters`, but not every writer shares one function. Daily/import/copy
converge closely. Rotation scheduled changes and Duty Coverage use independent,
well-tested preflight/CAS logic and write the same complete snapshot contract, so
they are P2 duplicate validation rather than a parallel authority.

`employee_schedules` remains writable by Calendar, but is a Calendar/support record.
It is not rendered as Employee schedule, not consulted by work-plan resolution, and
cannot be promoted through the retired browser sync route. No active runtime writer
uses `assignments.shift_id` or Assignment Work Mode fields as a daily schedule.

### 4.5 Attendance and Leave

| Entry Point | Route/API | Service/Handler | DB Target | Validation Owner | Classification |
|---|---|---|---|---|---|
| Check-in | `POST /api/attendance/checkin` | canonical context → shared writer | `attendance_events` + legacy projection | Attendance owner | SAFE CANONICAL WRITER |
| Check-out | `POST /api/attendance/checkout` | canonical context → shared writer | `attendance_events` + legacy projection | Attendance owner | SAFE CANONICAL WRITER |
| Break start/end | break APIs | shared action writer | `attendance_events` + legacy projection | Attendance owner | SAFE ADAPTER |
| Manual Attendance approval | two Admin surfaces | `_approve_manual_request_atomic` | request + event + legacy projection | shared transaction | SAFE ADAPTER |
| Auto checkout | background/operator path | shared Attendance writer | `attendance_events` + legacy projection | Attendance owner | SAFE ADAPTER |
| Regularization create/submit/cancel | Employee APIs | correction request transition | correction/history | Attendance correction owner | SAFE CANONICAL WRITER |
| Regularization decision | legacy Admin or routing callback | domain transition command | correction/history + new event effect | Attendance owner | SAFE ADAPTER |
| Calculation persist/version | calculation workflow | `_persist_attendance_calculation` | `attendance_calculations` | Attendance calculation owner | SAFE CANONICAL WRITER |
| Forensic review | review API | review metadata update | legacy `attendance` review fields | Anti-fraud compatibility | LEGACY COMPATIBILITY WRITER |
| Leave create | `/api/leave/create` aliases | `_create_leave_request` | `leave_requests` | Leave owner | SAFE CANONICAL WRITER |
| Leave submit/cancel | Employee request actions | `_transition_leave_request_employee` | `leave_requests` | Leave owner | SAFE CANONICAL WRITER |
| Leave approve/reject | legacy Admin actions | `_update_leave_request_status` | `leave_requests` | Leave owner + routing guard | SAFE CANONICAL WRITER |
| Routed Leave decision | Supervisor/routing | adapter domain command | `leave_requests` | Leave owner with revision CAS | SAFE ADAPTER |
| Guard Tour setup request | Employee add-on flow | reuses Leave create helper | `leave_requests` special subtype | Patrol control flow | LEGACY COMPATIBILITY WRITER |
| Guard Tour reset/clear | Patrol setup flows | bounded special-subtype update | `leave_requests` special subtype | Patrol control flow | LEGACY COMPATIBILITY WRITER |

`attendance_events` has no active UPDATE or DELETE writer. Corrections append domain
effects; calculations deactivate an old derived version and insert a new version.
The legacy `attendance` insert is a same-transaction compatibility projection and is
not an official Payroll source.

The fixed P0 was caused by a support-domain subtype stored in `leave_requests`, not by
a second Leave table. Filtering `guard_tour_setup` at Leave consumers restores the
contract that only actual approved absence requests affect Attendance and Payroll.

### 4.6 Timesheet, Overtime, Payroll, and Approval

| Entry Point | Route/API | Service/Handler | DB Target | Validation Owner | Classification |
|---|---|---|---|---|---|
| Timesheet generate | `POST /api/timesheets/generate` | `_canonical_timesheet_generate` | Timesheet + entries/history | final active Attendance calculations | SAFE CANONICAL WRITER |
| Timesheet submit | submit API | `_transition_timesheet` | Timesheet/history | Timesheet state machine | SAFE CANONICAL WRITER |
| Timesheet approve/reject | action API | shared transition; blocks active routing | Timesheet/history; locks calculations | Timesheet owner | SAFE CANONICAL WRITER |
| Routed Timesheet decision | approval adapter | callback to shared transition | source Timesheet + routing | Timesheet owner | SAFE ADAPTER |
| Timesheet reopen | reopen API | versioned regenerate with reason | new active Timesheet version | Timesheet owner | SAFE CANONICAL WRITER |
| Overtime policy | policy API | policy helper | `overtime_policies` | Overtime owner | SAFE CANONICAL WRITER |
| Coverage compensation policy | coverage policy API | coverage policy helper | coverage policy table | Overtime owner | SAFE CANONICAL WRITER |
| Standard request/evaluation | request API | create + calculation evaluator | request/calculation/history | approved locked Timesheet + policy | SAFE CANONICAL WRITER |
| Coverage candidate | evidence API | verified evidence → draft request | overtime request/calculation | Overtime owner | SAFE ADAPTER |
| Request transitions | submit/cancel/approve/reject | shared Overtime state machine | request/calculation/history | Overtime owner | SAFE CANONICAL WRITER |
| Routed Overtime decision | approval adapter | callback to shared transition | source Overtime + routing | Overtime owner | SAFE ADAPTER |
| Overtime period lock/reopen | period API | versioned lock transition | `overtime_period_locks` | Overtime owner | SAFE CANONICAL WRITER |
| Coverage evidence classify | coverage workflow | immutable evidence append | coverage evidence table | Overtime evidence owner | SAFE ADAPTER |
| Payroll profile | profile API | profile upsert | `payroll_employee_profiles` | Payroll input owner | SAFE CANONICAL WRITER |
| Payroll generate | `POST /api/payroll/generate` | `_canonical_payroll_authority` → shared engine | `payroll` | approved/locked Timesheet + Overtime lock | SAFE CANONICAL WRITER |
| Payroll adjustment | update API | bounded draft adjustment | `payroll` | canonical-source and draft guard | SAFE CANONICAL WRITER |
| Payroll approve | approve API | revalidates upstream IDs/versions/locks | `payroll` | Payroll owner | SAFE CANONICAL WRITER |
| Legacy work-plan review | legacy endpoints/helpers | immediate retirement error | none | fail-closed | DEAD / UNREACHABLE |
| Routing policy/delegation | Approval Admin | `ApprovalRoutingService` | `approval_*` | Approval orchestration | SAFE CANONICAL WRITER |
| Source decisions | Supervisor/Admin adapters | domain callback in routing transaction | source table + `approval_*` | source domain | SAFE ADAPTER |

Duty Coverage is evidence/context only for payable Overtime. A coverage case cannot
directly set a payable amount. Overtime calculation and approval remain mandatory.

Payroll generation defaults to `require_canonical=True` and explicitly rejects the
legacy option. Manual Overtime fields are rejected. Approval rechecks the exact
Timesheet version, active locked Overtime period, and approved locked Overtime
calculation IDs. Legacy calculation summaries are still generated for dry-run/diff
metadata, but cannot become the persisted official source.

## 5. Client Portal assessment

Verdict: **CONTAINED**

| Client writer | Convergence | Result |
|---|---|---|
| Site update | Shared `_update_site` with exact Client/Site context | CONTAINED |
| Attendance policy create/update/end | Same policy helpers as Admin, Site-scoped | CONTAINED |
| Client User create/toggle | Shared User helpers with Client/Site checks | CONTAINED, duplicate route validation |
| Payroll generate/update/approve | Same global Payroll owner and canonical upstream guards | SAFE ADAPTER |
| Attendance | Read/report only; no separate Client capture writer found | READ-ONLY |
| Assignment on Employee create | Uses Assignment service when User exists; otherwise pending bridge | PARTIAL |
| Employee create | Direct root helper and different readiness behavior | DIVERGENT |
| Employee update | Direct profile writer; current lifecycle status is preserved and toggle attempts are rejected/audited | CONTAINED P2 |
| Employee delete | Registered compatibility endpoint returns without Employee/Assignment/pending mutation | FAIL-CLOSED |

Client Portal can no longer create the two dangerous states identified by the audit:
it cannot change lifecycle status from profile edit and cannot delete Assignment
history. The Portal and compatibility endpoint were not removed; create/profile parity
remains a P2 certification concern.

## 6. Approval adapter findings

Leave, Attendance Regularization, Timesheet, Overtime, and Employee
Movement/Rehire adapters all load the source row, compare a source revision/checksum,
and execute a source-domain callback inside the routing decision. Legacy direct
approval routes check for an active routing instance and return a conflict rather than
deciding the source twice.

`approval_tasks.status` and related routing state do not replace final source status.
Approval Routing remains orchestration-only.

## 7. Hard-delete audit

| Target/action | Classification | Evidence |
|---|---|---|
| Admin Employee archive | Soft archive, history preserved | `EmployeeArchiveService` |
| Admin Employee hard-delete endpoint | Protected/retired | Returns without mutation |
| Client Employee delete | Protected/fail-closed compatibility action | Audit only; no Employee, Assignment, or pending mutation |
| Assignment normal end/archive | History-preserving | status/end/archive metadata |
| Roster draft delete | Legitimate bounded deletion | tenant scope, lock/publication/usage mutability guard |
| Duty Coverage recovery delete | Legitimate exact recovery | only own inserted roster; source/checksum/CAS guarded |
| Shift delete | Protected master delete | rejects global/cross-tenant and any table reference |
| Attendance events | Immutable | no active update/delete writer |
| Timesheet/Overtime/Payroll facts | Version/state transition | no UI hard-delete writer found |
| Import buffers/staging | Disposable workflow data | not core Employee facts |

No delete was executed during this audit.

## 8. Direct SQL assessment

| Direct SQL family | Assessment |
|---|---|
| `employees` root create/update helper | P2 duplicate boundary; Client route preserves lifecycle status |
| `assignments` repository SQL | Safe behind Assignment service |
| Client delete compatibility route | Fail-closed; legacy delete helpers are not called |
| Roster daily/import/copy SQL | Safe/adapter through common payload contract |
| Rotation/Duty Coverage roster SQL | P2 independent invariant implementations; same authority |
| `attendance` + `attendance_events` dual insert | Contained compatibility projection; event remains fact owner |
| `attendance_calculations` version insert | Safe derived owner |
| Leave source updates | Safe owner/CAS except special add-on subtype, now isolated downstream |
| Timesheet/Overtime SQL | Safe behind state machines and upstream locks |
| Payroll SQL | Safe behind canonical authority guard; legacy writers fail closed |
| Startup/backfill SQL | Compatibility debt; not a user command, but must remain migration-reviewed |

## 9. Critical findings and remediation status

### P0 — DATA AUTHORITY BREAK

| ID | Finding | Status |
|---|---|---|
| P0-01 | Approved Guard Tour setup controls were interpreted as actual Leave by Attendance and reporting, allowing false Leave to enter Timesheet/Payroll. | **FIXED** — all three consumers exclude `guard_tour_setup`; focused test green. |

No unresolved P0 remains.

### P1 — DANGEROUS WRITER

| ID | Finding | Status / required remediation |
|---|---|---|
| P1-01 | Client Employee update directly changed active state without Employee lifecycle. | **FIXED.** Profile SQL omits `is_active`; the route rejects mismatched lifecycle input and audits the attempt. |
| P1-02 | Client Employee delete hard-deleted Assignment history. | **FIXED BY CONTAINMENT.** The route is fail-closed, emits a blocked audit event, and the UI no longer exposes the destructive action. |
| P1-03 | Generic Employee contract writer did not reserve PKWT for `services/pkwt.py`. | **FIXED.** Shared generic validation rejects case-insensitive PKWT input for Admin, import, Movement, and Rehire callers. |

No unresolved P1 remains.

### P2 — DUPLICATE VALIDATION

| ID | Finding | Status |
|---|---|---|
| P2-01 | Admin single Employee create is not the same coordinator used by import. | Documented; compare parity in Employee certification. |
| P2-02 | Client create/profile update has separate Employee/readiness validation and pending-assignment behavior. | Lifecycle mutations are contained; compare profile/create parity in Employee certification. |
| P2-03 | Scheduled Crew Change writes Roster with its own preflight/apply contract. | Contained by checksum, fresh preview, transaction, and canonical snapshot. |
| P2-04 | Duty Coverage planned/emergency writers duplicate Roster invariants. | Contained by candidate, attendance, lock/override, snapshot, CAS, and recovery guards. |
| P2-05 | Client Site/policy/User routes duplicate some Admin route validation. | Shared helpers keep current DB authority singular. |
| P2-06 | Legacy direct approval routes coexist with optional routing adapters. | Contained by active-routing conflict guards and common source owner. |

### P3 — COMPATIBILITY DEBT

| ID | Finding | Status |
|---|---|---|
| P3-01 | `employee_schedules` remains writable by Calendar. | Supporting only; work-plan resolver ignores it and sync route is `410`. |
| P3-02 | Legacy `attendance` remains dual-written and used by legacy reports/anti-fraud UI. | Not an official downstream authority. |
| P3-03 | `employee_user_id`, email joins, root Site/Client, and pending assignments remain compatibility bridges. | Canonical downstream IDs verified; ambiguity guards exist on critical paths. |
| P3-04 | Assignment Shift/Work Mode fields and R1C migration helper remain. | Runtime schedule resolver does not consult them. |
| P3-05 | Legacy Payroll calculations remain for preview/diff metadata. | Persisted official writer and approve path require canonical source. |
| P3-06 | Guard Tour controls still share `leave_requests` storage. | Downstream isolation fixed; schema separation is a later product/migration decision. |

## 10. Exit-gate evaluation

| Gate condition | Result |
|---|---|
| Canonical authority for all core domains verified | PASS |
| No unknown/unresolved P0 | PASS after P0-01 fix |
| Every P1 fixed or safely fenced | PASS; no unresolved P1 remains |
| Legacy tables are not operational authority | PASS |
| Legacy routes do not create a second official source | PASS; dangerous Client lifecycle/delete mutations fail closed |
| Payroll writer uses canonical upstream authority | PASS |
| Attendance official flow is event → calculation | PASS |
| Daily schedule authority is only Employee Roster | PASS |
| Employee and User remain separate | PASS |
| Approval Routing remains orchestration-only | PASS |
| Client Portal risk is specific and bounded | PASS; remaining divergence is P2 profile/create parity |
| Project Workspace is excluded | PASS |

The audit and focused remediation are complete. Task 3 may start with the documented
P2/P3 compatibility boundaries carried into functional certification.

## 11. Changes made

Code:

- `app.py` now excludes `guard_tour_setup` from
  `_approved_leave_for_user_date`, `_attendance_leave_context`, and
  `_leave_active_for_email_date_with_conn`.
- `tests/test_hris_flow_integrity.py` asserts the approved control request still
  performs its Patrol setup but is invisible to all three Leave consumers.
- Client Employee edit now rejects lifecycle toggles while preserving profile-update
  compatibility; attempted bypasses are audited.
- Client Employee delete now fails closed and its destructive UI control is removed.
- Generic Employee contract validation reserves PKWT for `services/pkwt.py` across
  every caller using `EmploymentService.create_contract`.

Canonical baseline:

- `docs/00-CURRENT-APPLICATION-MAP.md` now records Client Employee lifecycle/delete
  containment, Admin single-create convergence detail, and the enforced distinction
  between generic Employment contracts and the PKWT lifecycle owner.

No schema migration, historical data mutation, route removal, compatibility-table
deletion, Client Portal removal, or Project Workspace change was performed.

## 12. Focused verification

Completed:

| Verification | Result |
|---|---|
| Guard Tour/Leave isolation regression | 1 PASS |
| Focused authority suite: retirement, Position, Assignment, Roster publication, Timesheet, Overtime, Payroll, approval adapters, PKWT | 46 PASS |
| P1 containment: Client lifecycle/delete and generic-contract PKWT guard | 2 PASS |
| Total automated result | **49 PASS, 0 FAIL, 0 SKIP** |
| Focused four-case remediation rerun, including normal generic and canonical PKWT controls | 4 PASS |
| Python compile and Client JavaScript syntax | PASS |
| Documentation structure validator | 385 files PASS; 0 violations |
| Diff whitespace check | PASS |

The focused suite comprised:

- `tests/test_legacy_retirement_ds9.py`
- `tests/test_position_multi_entry_sync.py`
- `tests/test_assignment_phase_f_regression.py`
- `tests/test_roster_publication_p0.py`
- `tests/test_canonical_timesheet_ds3.py`
- `tests/test_overtime_engine_ds4.py`
- `tests/test_payroll_source_ds5.py`
- the four Phase-7 source-domain approval adapter files
- `tests/test_pkwt_domain.py`
- the focused Guard Tour flow test in `tests/test_hris_flow_integrity.py`

This is static/focused local evidence, not real role/device UAT or full-suite
certification. Per task policy, no full pytest or broad E2E run was performed.

## 13. Task 3 handoff

No material authority blocker remains. Carry these bounded concerns into **CORE MODULE
FUNCTIONAL CERTIFICATION**:

1. Verify Client Employee create/profile parity as P2 compatibility behavior; do not
   re-enable lifecycle toggles or destructive deletion.
2. Verify generic non-PKWT contracts and canonical PKWT independently in the Employee
   and PKWT certification steps.
3. Preserve the verified Roster → Attendance → Timesheet/Overtime → Payroll chain.
