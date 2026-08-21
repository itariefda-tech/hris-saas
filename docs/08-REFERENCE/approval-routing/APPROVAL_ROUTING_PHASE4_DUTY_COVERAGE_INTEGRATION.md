---
title: Approval Routing Phase 4 Duty Coverage Integration
document_type: evidence
status: HISTORICAL
module: saas-platform
concern: approval-routing-delegation
phase: 4
verified_on: 2026-08-20
verified_against_commit: worktree
code_references:
  - services/approval_routing/absence_coverage.py
  - services/duty_coverage.py
  - tests/test_duty_coverage_layered_dc_l2.py
  - tests/test_approval_routing_phase3_absence_coverage.py
---

# Approval Routing Phase 4 Duty Coverage Integration

## Integrated route matrix

| Route | Proven behavior | Owner boundary |
|---|---|---|
| `supervisor_primary` | Assigned Supervisor makes terminal planned decision | `DutyCoveragePlannedService` changes case; Apply remains separate |
| `supervisor_then_admin` | Supervisor approves first step; assigned Admin makes terminal decision | No case decision before terminal step; Admin decision uses domain owner |
| Coordinator layered Leave | Effective Kepala Regu selects canonical replacement, rejects, or escalates | Leave and Duty Coverage retain independent state/event/link lifecycle |
| Emergency | Existing Emergency Apply -> retrospective review remains unchanged | Coordinator is not an emergency pre-apply blocker |

The adapter now authorizes the actor according to the current routing step rather
than treating all planned decisions as Supervisor-only. Both `SUPERVISOR` and `ADMIN`
steps still require assigned task, routing permission, `duty_coverage.approve`,
tenant/scope validity, CAS/revision checks, and owner-domain terminal confirmation.

## Preserved contracts

- Only Duty Coverage Apply writes canonical `employee_rosters`; approval decision
  never applies roster.
- Duty Coverage recovery, notification outbox, security telemetry, and planned/
  emergency state owners remain unchanged.
- Approved Leave remains the only Leave evidence consumed by Attendance.
- Routing does not become an Attendance, Timesheet, Overtime, or Payroll writer;
  ADR-005 authority is unchanged.

## Verification matrix

| Scope | Command | Result |
|---|---|---|
| Routing + Duty Coverage Phase 1–10/core | `.venv/bin/python -m pytest -q tests/test_approval_routing_phase2_foundation.py tests/test_approval_routing_phase3_absence_coverage.py tests/test_duty_coverage_layered_dc_l2.py tests/test_duty_coverage_phase1_foundation.py tests/test_duty_coverage_phase2_candidates.py tests/test_duty_coverage_phase3_planned.py tests/test_duty_coverage_phase4_apply.py tests/test_duty_coverage_phase5_emergency.py tests/test_duty_coverage_phase7_recovery.py tests/test_duty_coverage_phase8_hardening.py tests/test_duty_coverage_phase9_operational.py tests/test_duty_coverage_phase10_rollout.py` | 77 passed, 0 failed, 0 skipped, 403.08s |
| Leave → Attendance → Timesheet/Overtime → Payroll | `.venv/bin/python -m pytest -q tests/test_leave_policy_toggle.py tests/test_attendance_payroll_integration.py tests/test_attendance_downstream_stage8.py tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py tests/test_payroll_source_ds5.py` | 44 passed, 0 failed, 0 skipped, 239.81s |

## Unresolved risk register

| Risk | Status | Next gate |
|---|---|---|
| Supervisor/Employee UI/API, role redirect, mobile/browser proof | intentionally not implemented | Parent Phase 5/6 and DC-L4 |
| Active tenant policy and pilot | default-off; no tenant mutation | DC-L5 controlled pilot |
| PostgreSQL/hosted scheduler/delivery proof | not local evidence | external rollout gate |

Local evidence is not external go-live authorization.
