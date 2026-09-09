---
title: Core HRIS Functional Certification 2026-09-09
document_type: evidence
status: HISTORICAL
module: core-hris
last_verified: 2026-09-09
verified_against_commit: 5e3724f
supersedes: []
code_references:
  - app.py
  - payroll_engine.py
  - services/assignment.py
  - services/employee/
  - services/pkwt.py
  - tests/test_assignment_phase_f_regression.py
  - tests/test_daily_roster_bulk_mode.py
  - tests/test_daily_roster_shift_contract.py
  - tests/test_shift_rotation_downstream_rcr4b.py
  - tests/test_shift_attendance_compatibility_r1e.py
  - tests/test_operational_workflow_continuity.py
  - tests/test_leave_policy_toggle.py
  - tests/test_overtime_coverage_compensation_phase4.py
  - tests/test_payroll_source_ds5.py
---

# Core HRIS Functional Certification — 2026-09-09

Status: **COMPLETE**

Repository: `hris-saas`

Branch/HEAD: `dev` / `5e3724f` plus audited worktree changes

## Verdict

# CORE HRIS FUNCTIONAL CERTIFICATION — PASS

Eight core software domains are functional and the three representative golden
flows are verified. No unresolved P0 or P1 was found. Manual device, operator, policy,
and deployment acceptance remains explicit and is not represented as automated proof.

The certified authority chain remains:

```text
Employee
→ Employment / Position
→ Assignment
→ employee_rosters
→ attendance_events
→ attendance_calculations
→ approved + locked Timesheet
→ approved Overtime + locked period
→ Payroll
```

## Scope and method

This fast-track certification reused the completed Task 1 documentation baseline and
Task 2 authority evidence. It did not repeat the repository inventory, full writer
audit, complete role matrix, full pytest, or browser suite.

Evidence stopped after each domain had:

- a connected entry point and backend path;
- confirmed canonical persistence;
- one representative main flow;
- a material guard or edge case;
- representative access evidence;
- no unresolved P0/P1.

Project Workforce / Project Workspace, historical Employee-child FK repair,
production hardening, deployment, PostgreSQL equivalence, and add-on rollout were
excluded.

## Domain certification matrix

| Domain | Entry/backend | Canonical authority | Representative functional proof | Material edge/access proof | Certification |
|---|---|---|---|---|---|
| Employee | List/Add/Edit, readiness, activation, Movement/Rehire services | `employees` + Employment/history | Task 2 Phase-F evidence covers import-created Draft → readiness → atomic activation → Assignment handoff | Concurrent activation single-transition; Employee denied Admin-only Client management route; Client lifecycle writers now fail closed | **FUNCTIONAL** |
| Assignment | Admin create/bulk/edit routes → `AssignmentService` | `assignments` | Employee-first creation and dated handoff; replacement/history and Position synchronization already focused-green | Tenant/Site/Client, overlap, stale write, optional Position, and userless Employee guards | **FUNCTIONAL** |
| Roster | Daily, bulk, Rotation route/service paths | `employee_rosters` | Daily create/edit, two-Employee bulk apply/replay, and Rotation apply persisted canonical roster snapshots | Wrong month/scope and existing roster preservation; no Assignment/Site schedule fallback | **FUNCTIONAL — MANUAL OPERATOR UAT PENDING** |
| Attendance | Readiness/proof/capture/calculation handlers | `attendance_events` → `attendance_calculations` | Rotation roster produced check-in/out events, overnight/off-day calculation, and Timesheet input | Missing roster blocks readiness and produces zero event/legacy side effect; Guard Tour subtype excluded from Leave | **FUNCTIONAL — MANUAL DEVICE UAT PENDING** |
| Leave | Employee request API and source-owner transitions | `leave_requests` | Draft/create/submit/cancel lifecycle plus approved Leave consumed by Attendance Calculation and Payroll snapshot | Duplicate/final-state and non-Leave subtype isolation; approval remains source-owned | **FUNCTIONAL** |
| Timesheet | Generate/detail/transition/reopen/export | `timesheets` + entries/history | Final Attendance Calculation generated, submitted, approved, and locked Timesheet in normal/Leave/Overtime flows | Missing/non-final calculation rejected; reopen/version and stale-source guards already focused-green | **FUNCTIONAL** |
| Overtime | Policy/request/evaluation/action/period routes | `overtime_*` | Eligible request was explicitly approved, calculation locked, period locked, then consumed by Payroll | Manual amount ignored; unsettled/ineligible/missing-policy and tenant scope fail closed; Duty Coverage remains evidence only | **FUNCTIONAL** |
| Payroll | Generate/update/approve owner and engine | `payroll` + canonical profiles | Representative normal, Leave, and approved Overtime cycles persisted `official_calculation_source=approved_timesheet_and_overtime` | Unlocked/stale/legacy authority rejected; canonical amount overrides arbitrary request input | **FUNCTIONAL — MANUAL OPERATOR/POLICY UAT PENDING** |

PKWT was used only as supporting Employment evidence. The canonical PKWT service
still handles its legal lifecycle; generic Employment contract callers reject PKWT.
PKWT rollout status was not promoted by this task.

## Golden-flow evidence

### Golden A — Normal Employee

```text
Employee/Assignment evidence
→ Rotation alternate writer
→ employee_rosters
→ check-in/out attendance_events
→ final attendance_calculations
→ approved/locked Timesheet
→ locked Overtime period with zero requests
→ canonical Payroll
```

Result: **VERIFIED**.

The integration followed an effective-dated Assignment transfer across two Sites,
an overnight shift, an off-day, and a normal day. Event snapshots retained the exact
Roster and Assignment context. Payroll referenced the approved Timesheet and reported
zero approved Overtime minutes.

### Golden B — Leave

```text
Employee Leave draft/create
→ submit/source lifecycle
→ approved canonical Leave
→ Attendance status on_leave
→ approved/locked Timesheet
→ locked Overtime period
→ Payroll paid/unpaid Leave classification
```

Result: **VERIFIED**.

Annual Leave produced one paid day and no absence deduction. Unpaid Leave produced
one absence day and the expected deduction under the synthetic single-day policy.
`guard_tour_setup` remains invisible to Leave consumers.

### Golden C — Overtime

```text
Roster-derived Attendance Calculation
→ approved/locked Timesheet
→ Overtime request
→ explicit approval + locked calculation
→ locked Overtime period
→ canonical Payroll
```

Result: **VERIFIED**.

Payroll consumed 90 approved minutes and the canonical calculated amount of 225,000.
An arbitrary input amount of 999,999,999 did not override the Overtime owner.

## Representative role and scope checks

| Check | Result |
|---|---|
| Employee attempts Client/Admin Employee create | DENIED (`403`) |
| Missing canonical Roster/Assignment schedule context | DENIED before Attendance write |
| Authorized HR actor applies Roster, Timesheet, Overtime, and Payroll transitions | ALLOWED |
| Cross-tenant/foreign scope guards | REUSED Task 2 focused evidence; DENIED |
| Client Employee lifecycle/delete compatibility actions | FAIL-CLOSED and audited |

## Client Portal P2 parity

No remaining Client Portal path was found that can create the P0/P1 states identified
in Task 2. Profile edit cannot mutate lifecycle status, and delete cannot mutate
Employee, Assignment, or pending Assignment.

Client Employee create and profile edit still use a legacy validation/composition
boundary and may have different readiness/post-write behavior from Admin. They persist
to canonical Employee/Assignment or the documented pending bridge; this remains
**P2 POST-CERTIFICATION TECHNICAL DEBT**, not a second authority or certification
blocker.

## Verification performed

### Reused focused evidence

Task 2 ended with **49 unique focused tests passing**, including Employee activation,
Position synchronization, Assignment, Timesheet, Overtime, Payroll, source-domain
approval adapters, PKWT, and the three remediated authority blockers.

### Task 3 minimum sufficient run

Final selected result: **11 PASS, 0 FAIL, 0 SKIP**.

| Evidence | Result |
|---|---|
| Daily Roster create/edit | PASS |
| Daily bulk Roster apply/idempotent replay | PASS |
| Rotation → Attendance → Timesheet → Payroll integration | PASS after fixture correction |
| Missing Assignment/Roster readiness and zero-side-effect rejection | 3 PASS |
| Leave request lifecycle adapter | PASS |
| Approved paid/unpaid Leave → Payroll | 2 PASS |
| Approved Overtime → locked period → Payroll | PASS |
| Employee denied Admin-only Client action | PASS |

### Failures encountered and resolved

1. A selected test in `test_operational_workflow_continuity.py` initially could not
   collect under repository Python 3.9 because the module uses `str | None` without
   postponed annotations. No core test executed in that attempt. Adding
   `from __future__ import annotations` corrected the harness, and the exact missing-
   Assignment readiness test then passed.
2. The Rotation golden fixture initially inserted tenant Shifts without owner scope.
   The database correctly rejected them. The fixture was corrected to use explicit
   Site/Client ownership; the exact failed test then passed.

No runtime defect or unresolved functional failure remains.

### Lightweight structural checks

- Python compilation: PASS.
- Client JavaScript syntax: PASS.
- Documentation validator: PASS.
- Patch whitespace validation: PASS.
- Static route/service/authority trace: PASS.

No full pytest, full browser/Playwright, performance campaign, or physical-device test
was run.

## Open risk classification

| Severity | Open | Treatment |
|---|---:|---|
| P0 | 0 | None |
| P1 | 0 | None |
| P2 | 6 carried | Client parity, distributed Roster validation, and other Task 2 non-blocking duplication |
| P3 | 6 carried | Contained compatibility paths from Task 2 |

Historical Employee-child FK debt remains a known data issue outside Task 3 and was
not touched.

## Manual UAT still required

1. **Attendance device UAT:** physical GPS accuracy/geofence, camera/selfie capture,
   real QR scan, device permission denial/retry, and overnight behavior on target
   mobile hardware.
2. **Roster operator UAT:** representative HR operator review of Daily/Bulk/Rotation
   preview, lock/publication, reload, and error messaging on the target environment.
3. **Payroll operator/policy UAT:** HR/Payroll review of target policy values,
   deductions, tax/benefits, cutoff, payslip/export, approval, and correction cycle.
4. **Deployment acceptance:** hosted scheduler/worker ownership, monitoring,
   PostgreSQL equivalence where applicable, backup/recovery, and production cutover
   belong to Task 4/5 rather than this software certification.

## Certification conclusion

Core HRIS software status is **FUNCTIONAL**.

Roster, Attendance, and Payroll retain manual acceptance qualifiers, but no missing
software connection or P0/P1 authority defect blocks operational UAT. The next gate is
**REAL OPERATIONAL UAT / PRODUCTION READINESS**.
