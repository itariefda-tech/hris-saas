---
title: Duty Coverage Tukar Jaga Phase 0 Audit
document_type: audit
status: ACTIVE
module: shift-work-mode
concern: duty-coverage-tukar-jaga
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - app.py
  - services/assignment.py
  - templates/dashboard/admin_rosters.html
  - tests/test_shift_employee_canonical_r1b.py
  - tests/test_shift_resolver_cutover_r1d.py
  - tests/test_shift_rotation_downstream_rcr4b.py
  - tests/test_attendance_calculation_stage5.py
  - tests/test_canonical_timesheet_ds3.py
  - tests/test_overtime_engine_ds4.py
  - tests/test_payroll_source_ds5.py
---

# Duty Coverage / Tukar Jaga — Phase 0 Audit

Audit date: 2026-08-16  
Audit actor: Codex  
Product/HR reviewer: user approval through instruction to continue Phase 1  
Runtime mutation: none  
Schema migration: none

## 1. Outcome

At Phase 0 audit time, runtime supported the canonical foundations needed for Duty
Coverage but had no Duty Coverage schema, service, route, permission, or UI. Phase 1
subsequently added the non-apply foundation recorded in
`DUTY_COVERAGE_PHASE1_FOUNDATION.md`; future authoring/apply work must still write
only to `employee_rosters` and cannot introduce a second schedule authority.

The technical audit and dependency baseline are complete. The user instruction to
continue Phase 1 approved the recommended bundle and froze it as the V1 contract.

## 2. Scope and Evidence Boundary

This audit traced the current checkout through:

```text
Roster UI
-> admin routes and permission mapping
-> roster payload validation
-> roster mutation and audit
-> Attendance work-plan/snapshot
-> Attendance calculation
-> Timesheet/Overtime locks
-> Payroll source
```

It also traced Assignment dating, Leave lifecycle, notification persistence,
feature-builder behavior, and the local SQLite schema. The existing worktree was
dirty with Employee Import Phase 10/11 work; those changes were preserved and were
not edited as part of the runtime audit.

No browser behavior for Tukar Jaga can be claimed because the feature does not yet
exist. No production or tenant data was changed.

## 3. Canonical Authority Map

| Concern | Canonical owner | Duty Coverage rule |
| --- | --- | --- |
| Employee identity | `employees` plus deterministic user bridge | Reference only; never create identity |
| Deployment eligibility | dated `assignments` | Candidate must have an active, date-effective Assignment at target site |
| Daily schedule | `employee_rosters` | Only mutation target for replacement duty |
| Leave | `leave_requests` lifecycle | Reference only; never approve/reject/cancel Leave |
| Attendance facts | `attendance_events` and immutable work-plan snapshot | Hard stop after snapshot/evidence exists |
| Attendance result | `attendance_calculations` | Never write directly |
| Payable time | approved/locked Timesheet and Overtime | Never bypass or rewrite directly |
| Payroll | canonical Payroll calculation source | Never write directly |
| Duty Coverage history | proposed case plus append-only events | Workflow/audit owner, not schedule owner |

## 4. Confirmed Runtime Findings

### 4.1 Roster contract

- `employee_rosters` has canonical uniqueness on
  `(tenant_id, employee_id, roster_date)` and compatibility uniqueness on
  `(employee_user_id, roster_date)`.
- Current roster statuses are only `scheduled` and `cancelled`.
- Published/locked rows require an explicit versioned Work Mode snapshot.
- Locked rows are rejected by generic upsert.
- A roster referenced by an Attendance snapshot is rejected by generic upsert.
- Existing roster updates use optimistic `expected_updated_at` when supplied.
- Non-manual sources such as bulk, copy, import, migration, schedule sync, and
  system cannot overwrite an existing roster through generic upsert.
- Generic upsert owns its own connection/commit and calls generic audit after the
  roster commit. It is therefore not suitable for the atomic transaction required
  across Duty Coverage case, event, and roster mutation.
- Insert persists `source_reference`; update currently does not update that field.
  Duty Coverage needs a dedicated caller-owned transaction command rather than
  weakening the generic upsert.

### 4.2 Assignment and shift eligibility

- Assignment options already support active status and overlapping date filters.
- The generic roster validator confirms Employee, tenant, Assignment, Site, Client,
  active Shift, and Work Mode identity consistency.
- The generic roster validator does **not** enforce Assignment status or effective
  dates. Duty Coverage must do this explicitly for the duty date.
- Assignment no longer owns Shift or Work Mode. Those legacy fields are evidence
  only and must not be revived.
- `site_shift_availability` is a deprecated compatibility contract: its setter is
  intentionally a no-op after SHIFT-R1H, and tests prove Employee Shift is
  independent from site availability. It must not become a Duty Coverage blocker.
- No canonical policy currently maps required certifications/positions to a
  site/shift, nor defines minimum rest, maximum hours, or consecutive-day limits.
  V1 cannot truthfully enforce those rules until their policy owner exists.

### 4.3 Work-plan and Attendance

- Runtime work-plan resolution is roster-only. Missing, cancelled, or deleted
  roster returns unresolved; Assignment and Site defaults are not fallbacks.
- Attendance readiness blocks off-day and approved Leave.
- Attendance event work-plan snapshots are immutable and retain the original
  roster context even when live masters later change.
- Attendance calculation precedence proven by tests is inactive Employee, Holiday,
  approved Leave, off-day, then punch/absence outcomes.
- The original absent Employee's roster must remain as historical schedule
  evidence. Duty Coverage adds or updates the replacement Employee's roster; it
  does not delete or transfer the original row.

### 4.4 Leave

- Employee lifecycle supports draft, pending, approved, rejected, and cancelled.
- Employee cancellation is currently limited to draft/pending; approved Leave has
  no employee cancellation path in the audited runtime.
- Only pending Leave can be approved/rejected by the current approval command.
- Approval uses hard-coded approver roles and scoped reads, not a dedicated Duty
  Coverage permission.
- One Leave request may span multiple dates. Duty Coverage should remain one case
  per roster/date and may link several cases to one Leave request.

### 4.5 Permission and tenant scope

- Admin roster GET currently maps to `manage_schedule`, while several roster
  mutations map to `manage_project`; Rotation uses `manage_schedule`. Reusing this
  inconsistent mapping would grant too much implicit authority.
- The admin blueprint generally evaluates global role permission defaults, while a
  separate tenant-aware permission helper exists for enterprise flows.
- `client_admin` is limited to a Rotation endpoint allowlist and cannot use the
  regular roster workspace.
- Duty Coverage needs additive, tenant-aware permissions for coordinate, approve,
  planned apply, emergency apply, and emergency review, plus explicit site scope.
- CSRF protection already covers session POST/PUT/DELETE requests and remains
  mandatory.

### 4.6 Audit and notification

- Generic `audit_logs` supports tenant context and before/after JSON, but its helper
  commits separately from roster mutation.
- Append-only `duty_coverage_events` must be the transaction-authoritative history;
  generic audit can be emitted after commit as a secondary projection.
- Generic notifications lack tenant/entity/idempotency/outbox fields and commit on
  a separate connection.
- Notification delivery must not roll back a successful roster mutation. Phase 1
  should persist idempotent notification intents/events for post-commit dispatch,
  or explicitly defer delivery until that contract exists.

### 4.7 Feature flag

- Independent feature control exists, but its normalizer and Owner Console are
  currently hard-coded to the Employee Import key.
- Tukar Jaga needs a catalog extension/refactor; inserting an unknown setting key
  alone will not expose or honor the toggle.
- Recommended contract is package-independent, global kill switch plus tenant
  toggle, default off.

### 4.8 UI placement

- The canonical location is a new `Tukar Jaga` tab in the existing Roster parent
  binder (`admin.rosters`), with its own list/filter and create/detail workflow.
- Leave approval can expose a later CTA/link, but Leave must not own the case.
- New UI should use external CSS/JS and must not copy the large inline-style
  footprint already present in the Roster template.

## 5. Local Database Read-only Evidence

Read-only inspection of `presensi.db` reported:

| Check | Result |
| --- | ---: |
| `PRAGMA integrity_check` | `ok` |
| `PRAGMA foreign_key_check` | 0 finding |
| Assignments | 3 |
| Employee rosters | 1 |
| Leave requests | 0 |
| Attendance events | 0 |
| Attendance calculations | 0 |
| Timesheets | 0 |
| Overtime requests | 0 |
| Duplicate canonical Employee/date roster groups | 0 |
| Duplicate compatibility user/date roster groups | 0 |

The empty downstream tables mean cross-domain behavior is proven by disposable
automated fixtures, not by local operational rows.

## 6. Approved V1 Contract Freeze

The following recommendation bundle was approved through the instruction to proceed
with Phase 1:

1. V1 is one-way replacement only, one Employee/one roster per date, same tenant
   and same site. Cross-site, symmetric swap, and multiple shifts/day are deferred.
2. Candidate must have an active, date-effective Assignment at the target site.
   The selected Shift must be active and tenant-valid; deprecated Site Shift
   availability is not consulted.
3. A planned case may be prepared while Leave is pending, and Leave may be approved
   without a replacement. Planned roster apply requires approved Leave. Emergency
   apply does not require approved Leave but requires a reason and later review.
4. Coordinator may attest consent received in person, phone, or chat. Store method,
   timestamp, actor, and a short redacted note; employee self-service is deferred.
5. Default roles/permissions:
   - coordinate: `hr_superadmin`, `manager_operational`, `supervisor`,
     `admin_asistent`, limited by tenant/site scope;
   - planned approve/apply: `hr_superadmin`, `manager_operational`;
   - emergency apply: `hr_superadmin`, `manager_operational`, and site-scoped
     `supervisor`;
   - emergency review: `hr_superadmin` or `manager_operational`, different actor
     from emergency apply when another eligible reviewer exists;
   - `client_admin`: no V1 access.
6. Emergency may override a locked **off-day** roster for the replacement Employee
   only. It preserves the lock, records before/after, requires dedicated permission,
   and is always blocked after Attendance evidence/snapshot exists. Scheduled locked
   roster remains a conflict.
7. Emergency review SLA is 24 hours. An unresolved review blocks approval/locking
   of the affected Employee/date Timesheet, not the entire tenant or period.
8. Minimum rest, maximum hours, consecutive-day, certification, and position rules
   are explicitly deferred—not reported as safe—until canonical policies exist.
9. Feature is package-independent, controlled by global and tenant toggles, default
   off. Read-only history remains available when mutation is disabled.
10. Case and event retention follows the existing HR/audit baseline of 1,825 days;
    free-text notes are minimized/redacted. Notification delivery records may be
    pruned after 180 days while case events remain.
11. Notification audience is the requester/coordinator, replacement Employee,
    planned approver, original Employee when appropriate, and emergency reviewer.
    V1 uses in-app notification; external channels are deferred.
12. Planned becomes emergency when apply happens on/after the target Shift's
    operational check-in opening boundary. The server decides from Shift snapshot,
    never from a client-supplied mode flag.
13. Post-apply recovery before Attendance evidence requires the same approval level
    as apply plus a reason. Recovery after Attendance evidence is forbidden and
    must use Attendance correction/downstream owners.
14. Cancellation of approved Leave is outside current runtime. If added later, it
    must not silently reverse applied coverage; it opens a reviewed recovery case.

## 7. Proposed Foundation Contracts

### 7.1 State machine

```text
DRAFT -> READY -> PENDING_APPROVAL -> APPROVED -> APPLIED -> CLOSED
  |       |              |              |
  +-------+--------------+--------------+-> CANCELLED

DRAFT/READY -> EMERGENCY_APPLIED -> REVIEW_PENDING -> REVIEWED -> CLOSED
                                      |
                                      +-> REVIEW_REJECTED -> RECOVERY_REQUIRED

Any failed mutation -> APPLY_FAILED (no partial roster write)
```

Every transition must be compare-and-swap guarded and append one event in the same
database transaction.

### 7.2 Stable error families

- `coverage_feature_disabled`
- `coverage_case_not_found`
- `coverage_invalid_transition`
- `coverage_original_roster_changed`
- `coverage_candidate_same_employee`
- `coverage_candidate_assignment_invalid`
- `coverage_candidate_leave_conflict`
- `coverage_candidate_roster_conflict`
- `coverage_candidate_attendance_conflict`
- `coverage_candidate_policy_conflict`
- `coverage_confirmation_required`
- `coverage_leave_not_ready`
- `coverage_roster_locked_permission_required`
- `coverage_attendance_snapshot_locked`
- `coverage_timesheet_locked`
- `coverage_stale_revision`
- `coverage_apply_in_progress`
- `coverage_review_self_denied`
- `coverage_recovery_blocked`

### 7.3 Minimum sensitive-data rule

Do not store medical diagnosis, private conversation content, or raw attachment
content in a case/event/audit note. Store only operational reason category, consent
channel, short redacted note, identifiers, timestamps, actor, and before/after
schedule references.

### 7.4 Field ownership, type, required rule, and sensitivity

The roadmap's Section 11 column proposal is classified as follows before DDL is
allowed:

| Field/group | Owner/source | Type contract | Required rule | Sensitivity |
| --- | --- | --- | --- | --- |
| `id` | Duty Coverage repository | integer PK | database generated | internal |
| `case_key` | Duty Coverage service | opaque text | required, unique | internal identifier |
| `tenant_id` | authenticated actor/context | integer FK | required, server-derived | tenant-sensitive |
| `mode`, `status`, `revision` | state machine | enum text/integer | required and constrained | operational |
| `original_roster_id` | Roster | integer FK | required | operational identifier |
| absent Employee/user IDs | Employee identity bridge | integer FK | Employee required; user compatibility only | personal identifier |
| `leave_request_id` | Leave | nullable integer FK | optional; never copied as authority | sensitive HR link |
| replacement Employee/user IDs | Employee identity bridge | nullable integer FK | required from candidate selection onward | personal identifier |
| `replacement_assignment_id` | Assignment | nullable integer FK | required before readiness/apply | operational identifier |
| `replacement_roster_id` | Roster | nullable integer FK | required only after successful apply | operational identifier |
| tenant/client/site/shift/date snapshots | Roster/context owner | integer/date scalar snapshot | required at case creation where applicable | tenant operational |
| roster before/after snapshot JSON | Roster snapshot builder | sanitized JSON text | original required; replacement snapshots lifecycle-dependent | sensitive operational |
| `reason_code` | Duty Coverage taxonomy | enum text | required before readiness/apply | sensitive HR category |
| `reason_note` | coordinator | bounded sanitized text | optional except policy-required exception | sensitive free text |
| `confirmation_method` | consent command | enum text | required before planned/emergency apply | sensitive operational |
| confirmation actor/time | session plus server clock | integer FK/timestamp | required with confirmation | personal/audit |
| approval actor/time | approval command | integer FK/timestamp | required after planned approval | personal/audit |
| emergency apply actor/time | emergency command | integer FK/timestamp | required for emergency apply | personal/audit |
| review actor/time/note | review command | integer FK/timestamp/bounded text | required for completed review; note required on reject | sensitive audit |
| `apply_claim_token` | apply service | opaque text | transient/nullable, unique while claimed | security-sensitive |
| `applied_at` | server clock | timestamp | required after roster transaction succeeds | audit |
| create/update actor/time | repository/session | integer FK/timestamp | required | personal/audit |
| event identity/case/tenant | Duty Coverage repository | integer PK/FKs | required | internal/tenant-sensitive |
| event type/from/to | state machine | enum text | event type required; statuses transition-dependent | operational audit |
| event actor/role | authenticated session snapshot | integer FK/text | actor required for commands; system actor explicitly typed | personal/audit |
| event reason/details | command plus sanitizer | enum/bounded sanitized JSON | reason transition-dependent; unrestricted text forbidden | sensitive audit |
| event created time | server clock | timestamp | required and immutable | audit |

Names, emails, medical diagnosis, and raw chat content are not relation keys and
must not be copied into snapshot/event payloads. Concrete SQL types, FK actions,
and index names remain Phase 1 work after approval.

## 8. Baseline Automated Verification

Command used:

```bash
.venv/bin/python -m pytest -q \
  tests/test_assignment_data_quality_report.py \
  tests/test_shift_employee_canonical_r1b.py \
  tests/test_shift_assignment_migration_r1c.py \
  tests/test_shift_resolver_cutover_r1d.py \
  tests/test_shift_attendance_compatibility_r1e.py \
  tests/test_shift_site_assignment_deprecation_r1f.py \
  tests/test_shift_bulk_employee_management_r1g.py \
  tests/test_shift_schema_contract_cleanup_r1h.py \
  tests/test_shift_master_hardening_shift1.py \
  tests/test_shift_assignment_site_hardening_shift2.py \
  tests/test_shift_policy_resolution_shift3.py \
  tests/test_shift_attendance_snapshot_shift4.py \
  tests/test_work_plan_stage3.py tests/test_leave_policy_toggle.py \
  tests/test_attendance_context_stage2.py tests/test_attendance_event_stage4.py \
  tests/test_attendance_calculation_stage5.py \
  tests/test_attendance_correction_stage6.py \
  tests/test_shift_rotation_preview_rcr2.py \
  tests/test_shift_rotation_downstream_rcr4b.py \
  tests/test_canonical_timesheet_ds3.py tests/test_overtime_engine_ds4.py \
  tests/test_payroll_source_ds5.py
```

Result: **149 passed, 0 failed, 0 skipped in 530.23 seconds**.

This proves the audited baseline contracts on disposable data. It does not prove a
Duty Coverage workflow, browser UI, production database, external notification, or
target-tenant rollout.

## 9. Risks and Phase 1 Boundaries

| Risk/gap | Phase 1 response |
| --- | --- |
| Generic roster upsert is not transaction-composable | Add a dedicated caller-owned command; do not weaken generic guards |
| Assignment dates not checked by roster validator | Add explicit candidate/apply validation for target date |
| Permission mapping is broad/inconsistent | Add named tenant-aware Duty Coverage permissions |
| Notification has no outbox/idempotency | Persist intent/event separately from delivery |
| No labor/rest/certification authority | Defer explicitly; do not display false-safe eligibility |
| Client Admin roster access is special-cased | Keep disabled in V1 unless a separate product decision changes it |
| No Tukar Jaga runtime exists | Phase 1 is persistence/state/permission foundation only; no production apply |

## 10. Gate Status

- Technical re-audit: complete.
- Baseline regression: green.
- No parallel authority: proposed and technically feasible.
- State/data/error contracts: proposed.
- Product/HR policy approval: complete through user instruction.
- Phase 1 authorization: granted and completed locally; see
  `docs/08-REFERENCE/shift/DUTY_COVERAGE_PHASE1_FOUNDATION.md`.
