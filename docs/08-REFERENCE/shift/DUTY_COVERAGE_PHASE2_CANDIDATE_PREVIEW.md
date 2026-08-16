---
title: Duty Coverage Tukar Jaga Phase 2 Candidate Preview
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage-tukar-jaga
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - services/duty_coverage.py
  - app.py
  - tests/test_duty_coverage_phase2_candidates.py
  - tests/test_duty_coverage_phase1_foundation.py
---

# Duty Coverage / Tukar Jaga — Phase 2 Candidate Preview

Execution date: 2026-08-16  
Implementation actor: Codex  
Authorization: user instruction `lanjut phase 2`  
Roster/case apply mutation: not implemented  
Target-environment rollout: not performed

## 1. Outcome

Phase 2 adds a read-only, server-authoritative candidate search and eligibility
preview. It derives tenant, site, date, Shift, absent Employee, and Work Mode from
the tenant-scoped case. The client cannot replace those values with query
parameters.

Runtime surface added:

```text
GET /dashboard/admin/rosters/duty-coverage/cases/<case_key>/candidates
    ?q=<display search>&page=<n>&page_size=<1..100>
```

The endpoint requires `duty_coverage.coordinate`, the effective global plus tenant
feature toggle, and the existing supervisor site scope. `client_admin` remains
outside the V1 permission contract.

No candidate choice is persisted in this phase. No case transition, Roster,
Assignment, Leave, Attendance, Timesheet, Overtime, or Payroll row is written by
preview.

## 2. Authority and Resolution Contract

Preview resolves in this order:

```text
tenant-bound case
-> current original employee_rosters row
-> material comparison with immutable case origin snapshot
-> active target Shift in tenant/global scope
-> explicit active/effective Work Mode policy and version
-> active, date-effective candidate Assignment at case site
-> batched Leave/Roster/Attendance/other-case conflict reads
-> deterministic eligibility response and freshness token
```

Runtime changes to the origin roster or Shift after case creation fail closed with
`coverage_origin_changed`. Missing/inactive Shift or unresolved Work Mode fails with
`coverage_work_plan_unresolved`. Deprecated Site Shift availability is not read.

Candidate identity is derived from stable Assignment/Employee/User IDs. Name, NIP,
and email are display/search fields only. The response exposes a case-bound HMAC
`candidate_key` and `assignment_key`, not raw Employee/User/Assignment IDs.

## 3. Evaluated Rules

Hard blockers implemented server-side:

| Code | Meaning / action |
| --- | --- |
| `coverage_candidate_assignment_ambiguous` | More than one active Assignment exists; repair Assignment first. |
| `coverage_candidate_approved_leave` | Candidate has approved Leave; choose another candidate or use Leave owner. |
| `coverage_candidate_scheduled_roster_conflict` | Candidate already has a scheduled duty that date. |
| `coverage_candidate_roster_state_conflict` | Existing roster state is not replaceable in V1. |
| `coverage_candidate_roster_context_invalid` | Candidate roster references an inactive or cross-tenant Shift; repair the Roster context first. |
| `coverage_candidate_overnight_overlap` | Previous/next dated roster interval overlaps target duty. |
| `coverage_candidate_attendance_conflict` | Attendance event or active calculation evidence exists; use Attendance Correction if wrong. |
| `coverage_candidate_active_case_conflict` | Another active Duty Coverage interval conflicts. |

Warnings implemented:

| Code | Meaning / action |
| --- | --- |
| `coverage_candidate_off_day_override_required` | Candidate remains eligible by evaluated V1 rules, but later apply must use the dedicated off-day path. |
| `coverage_candidate_pending_leave` | Candidate remains eligible by evaluated rules, but the pending Leave must be reviewed. |

The response deliberately uses `eligible_by_evaluated_rules`, not “safe”. The
following remain explicit `not_evaluated` on every row because no canonical policy
owner exists yet:

- minimum rest hours;
- maximum work hours;
- consecutive work days;
- required certification;
- required position.

## 4. Determinism and Freshness

Candidate order is stable by normalized Employee name and stable Employee ID.
Pagination is bounded to 100 rows. Candidate freshness includes immutable
duty/origin context, candidate Assignment/identity timestamps, and sorted conflict
evidence. Case revision remains a separate compare-and-set input. The token does not
depend on the current search query or page total, so the same candidate state has
the same token across filtered and unfiltered searches.

Response-level `preview_checksum` includes case revision, the request
pagination/search contract, and ordered candidate freshness tokens. Phase 3 now
consumes and revalidates the candidate token inside its command transaction; Phase 2
itself remains read-only.

## 5. Query Plan and Scale Evidence

The base candidate query uses one windowed, paginated query and five fixed batch
conflict queries. There is no query inside the per-candidate evaluation loop.

SQLite `EXPLAIN QUERY PLAN` on the runtime schema showed:

```text
SEARCH s USING INTEGER PRIMARY KEY
SEARCH a USING INDEX idx_assignments_tenant_user_site (tenant_id=?)
SEARCH e USING INTEGER PRIMARY KEY
SEARCH u USING INTEGER PRIMARY KEY
USE TEMP B-TREE FOR stable window/order operations
```

The scale fixture created 120 valid candidates. Page sizes 1 and 100 both used the
same bounded count of at most nine SELECT statements. Both previews stayed below
the calibrated local ceiling of 1.5 seconds. Two 50-row pages returned disjoint
stable candidate keys.

The current plan uses the existing tenant Assignment index and temporary sorting.
No new index was added from a synthetic 120-row fixture. Recalibrate with realistic
tenant cardinality in Phase 9 before deciding whether a dedicated
tenant/site/status/date index is justified.

## 6. No-Mutation and Security Evidence

Tests compare row counts before and after both valid and invalid previews for:

```text
duty_coverage_cases
duty_coverage_events
employee_rosters
assignments
leave_requests
attendance_events
attendance_calculations
```

They also compare case status, revision, and `updated_at`. All remain unchanged.
The endpoint tests prove feature-off denial, cross-tenant case concealment,
unassigned supervisor site concealment, invalid pagination rejection, and
server-side search scope.

## 7. Automated Verification

Targeted Phase 1 + Phase 2 gate:

```text
9 passed, 0 failed, 0 skipped in 26.33 seconds
```

Expanded local dependency/downstream gate across 35 selected suites:

```text
262 passed, 0 failed, 0 skipped in 581.40 seconds (00:09:41)
```

Coverage included Duty Coverage repository/API/security, Assignment, Shift/Roster,
Rotation/Crew, Work Mode, Leave, Attendance events/calculation/correction,
Timesheet, Overtime, and Payroll source/integration. All tests used disposable local
databases from pytest fixtures; tenant production data was not touched.

After the final fail-closed candidate-roster Shift-context hardening, the affected
Duty Coverage plus Shift/Roster/Work-Mode focused gate was rerun:

```text
42 passed, 0 failed, 0 skipped in 81.16 seconds
```

Python compilation for `app.py`, the Duty Coverage service, and the Phase 2 test
module also passed.

Post-update documentation validation:

- scoped Duty Coverage/canonical document validation: passed;
- repository-wide `tests/test_validate_docs.py`: 1 failed only because five
  unchanged Employee Import Phase 4–8 evidence files retain the legacy invalid
  metadata status `COMPLETE`;
- an exact-set assertion proved there are no Duty Coverage, roadmap,
  Shift/Work-Mode, Current State, or Module Status findings.

## 8. Residual Risks and Boundary

- No candidate is stored, confirmed, or applied; Phase 2 is intentionally preview-only.
- The API is available, but the Tukar Jaga workspace UI belongs to Phase 6.
- Freshness tokens are consumed by the Phase 3 selection command; Phase 4 must
  revalidate again before canonical apply.
- HMAC candidate keys are case-bound and change if the application secret rotates;
  no persisted reference currently depends on them.
- The synthetic 120-candidate scale gate is not production cardinality evidence.
- PostgreSQL query plan, hosted deployment, and browser workflow remain unproven.
- Rest/hour/consecutive/certification/position rules remain `not_evaluated` by
  approved contract; this is an explicit safety boundary, not an eligibility pass.

## 9. Phase 2 Gate

- read-only candidate preview: complete locally;
- tenant/site/date/Assignment isolation: proven;
- active Shift and explicit Work Mode validation: proven;
- Leave/Roster/Attendance/overnight/off-day classification: proven;
- deterministic opaque identity and freshness: proven;
- bounded-query scale and no-mutation assertions: proven;
- Phase 3 authorization was subsequently granted and is recorded in the Phase 3
  evidence document.
