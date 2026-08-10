---
title: "Attendance, Time & Scheduling Integration Roadmap"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/attendance.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# Attendance, Time & Scheduling Integration Roadmap

Date: 2026-07-18

Status: STAGE 9 handover ready with documented residual broad-regression items. Stage 2 canonical Attendance context, Stage 3 Work Plan/Roster foundation, Stage 4 Attendance Event contract, Stage 5 dry-run calculation, Stage 6 correction/approval contracts, Stage 7 reversible check-in/checkout writer linkage, Stage 8 report/payroll-ready contract mapping, and Stage 9 parity checklist/handover are implemented with targeted tests and reports. Official report/payroll consumer cutover remains closed.

## Executive Decision

Integrate Attendance with the completed Organization, Movement/Rehire, and Assignment baselines by extending existing runtime, not rebuilding it.

Primary decisions:

| Area | Decision |
| --- | --- |
| Employee identity | EXTEND: make `employees.id` canonical for Attendance, keep `users.id` for login and legacy compatibility. |
| Assignment context | REUSE + EXTEND: use AssignmentService/AssignmentRepository as authority, add Attendance-specific as-of-date resolver. |
| Site context | MAP/ADAPT: use `sites.id` as canonical, keep `branch_id` compatibility read-only/presenter paths. |
| Shift/work schedule | REUSE + EXTEND: reuse `shifts`, `work_mode_policies`, `site_shift_availability`; add calculation-grade contract for break/timezone/work date. |
| Roster | REUSE + REFACTOR: keep `employee_rosters`, migrate toward canonical employee identity while preserving `employee_user_id`. |
| Raw attendance event | CREATE: introduce additive `attendance_events` immutable raw event contract; keep legacy `attendance` runtime unchanged until writer cutover. |
| Attendance calculation | CREATE: add separate recalculable calculation result contract. |
| Manual/correction | EXTEND: preserve manual requests, connect to correction/history/recalculation. |
| Timesheet | KEEP SEPARATE: optional future project/task hours module. |
| Overtime | KEEP SEPARATE: optional future approved overtime workflow; do not infer from checkout duration. |
| Payroll | MAP/ADAPT: provide stable attendance output contract to existing payroll helpers. |

## Source of Truth

| Data/Decision | Target Owner | Roadmap decision |
| --- | --- | --- |
| Identitas HR employee | `employees.id` | EXTEND |
| Identitas login | `users.id` | REUSE |
| Unit, position, level, grade | Organization Structure | REUSE |
| Alasan/perizinan perubahan | Movement/Rehire | REUSE |
| Penempatan client/site | Assignment | REUSE |
| Default shift/work mode | Assignment | REUSE |
| Jadwal aktual tanggal tertentu | Roster | REUSE + REFACTOR |
| Definisi shift dan jam kerja | Shift/Work Schedule | REUSE + EXTEND |
| Hari kerja/libur | Work Calendar | CREATE only if no reusable calendar source can satisfy core |
| Raw check-in/check-out | Attendance Event | EXTEND/CREATE |
| Late, early leave, duration, missing punch | Attendance Calculation | CREATE |
| Perubahan data attendance | Attendance Correction | EXTEND |
| Jam per proyek/tugas | Timesheet | OUT OF SCOPE |
| Lembur diminta/disetujui | Overtime | OUT OF SCOPE for core |
| Nominal dibayarkan | Payroll | REUSE |

## Ownership Boundary

Attendance must not rebuild:

- Organization master data.
- Movement/Rehire workflow.
- Assignment lifecycle.
- Payroll engine.
- Leave engine.

Attendance owns:

- raw attendance events/punches;
- work-date derivation;
- calculation result and recalculation;
- attendance correction/history;
- report/payroll-ready attendance output.

## Identity Contract

Decision: EXTEND.

Target:

- API/session starts with `users.id` only for authentication.
- Attendance resolver maps account to canonical `employees.id`.
- Attendance writer stores `employee_id` as canonical and stores `user_id`/email only as compatibility/audit metadata if added or available.
- Employee without login may still receive admin/device/import attendance through canonical employee path.
- User without employee cannot create authoritative employee attendance.
- Rehire must resolve the correct employee/employment/assignment period, not old inactive placement.

Required compatibility:

- Keep `attendance.employee_email` for reports and legacy exports.
- Keep `employee_rosters.employee_user_id` until roster consumers migrate.
- Do not delete `assignments.employee_user_id`.

Implementation gate:

- Data-quality report for attendance/roster identity ambiguity must return no CRITICAL blockers before enforcing canonical writes.

## Assignment As-Of-Date Resolution

Decision: EXTEND.

Create an Attendance Assignment Context resolver:

Input:

- `employee_id`
- optional `user_id`
- event timestamp
- proposed work date
- tenant/client/site scope where available

Output:

- assignment id
- employee id/user id compatibility
- tenant/client/site id
- assignment period
- default shift/work mode
- source and blocker codes

Rules:

1. Resolve by canonical `assignments.employee_id` first.
2. Use `employee_user_id` only as compatibility fallback.
3. Use as-of work date/timestamp, not current active assignment only.
4. Do not use `branch_id` to choose operational location.
5. Return `assignment_unresolved`, not absent/late, when no valid assignment exists.

## Canonical Site Resolution

Decision: MAP/ADAPT.

Target:

- `site_id` is the only operational location authority.
- `branch_id` remains compatibility metadata.
- Attendance snapshots store site/client/tenant at write time.
- Reports prefer attendance snapshot, then assignment snapshot, then compatibility fallback only for legacy rows.

Rollback:

- Keep legacy branch fallback readers behind a compatibility helper until old rows are backfilled/classified.

## Shift and Work Schedule Contract

Decision: REUSE + EXTEND.

Reuse:

- `shifts`
- `work_mode_policies`
- `site_shift_availability`
- assignment default shift/work mode

Extend:

- Define calculation contract for scheduled start/end, grace, minimum work minutes, off day, overnight, timezone, and break policy.
- Decide whether break policy belongs in `shifts.rules_json`, additive shift columns, or a new lightweight schedule policy table.

Do not create a second shift master.

## Roster Precedence

Decision: REUSE + REFACTOR.

Precedence:

1. Approved/locked roster for employee/date.
2. Assignment default shift/work mode active as-of date.
3. Explicit site/company fallback only when configured.
4. If unresolved, return blocker codes:
   - `schedule_unresolved`
   - `assignment_unresolved`
   - `shift_unresolved`

Required changes later:

- Add canonical `employee_id` compatibility to roster or resolve through assignment id.
- Validate tenant/site/assignment scope.
- Validate overlap per employee/date.
- Preserve locked/historical roster behavior.

## Raw Event Contract

Decision: EXTEND/CREATE after design gate.

Preferred target:

- Immutable raw event records for check-in/check-out/manual/device/import.
- Capture event timestamp, ingestion timestamp, source, actor, device/proof, site/geolocation/selfie evidence, assignment/site snapshot.
- Add idempotency key for device/API retries.
- Do not mutate raw event during correction.

STAGE 4 decision:

- CREATE additive `attendance_events`.
- Keep current `attendance` table as legacy runtime/report compatibility until writer cutover.
- Map old `attendance` rows as legacy/source records in a later cutover stage.

Gate:

- New fields/table must have validation, tests, and data-quality report before writer cutover.
- Runtime writer and report/payroll consumer cutover remain gated for STAGE 7 and STAGE 8.

## Calculation Contract

Decision: CREATE.

Target calculation output:

- work date
- calculation version
- raw event ids
- assignment/site/shift/work-plan snapshot ids/json
- scheduled start/end
- actual first check-in/last checkout
- late minutes
- early leave minutes
- gross duration
- break deduction
- net worked duration
- missing punch status
- overtime candidate only, not approved overtime
- attendance status
- calculation status/blocker

Rules:

- Recalculation must be possible when roster/shift/policy/correction changes.
- Historical calculations keep trace to rule/snapshot used.
- Missing schedule or assignment is actionable unresolved, not automatically absent.

## Work-Date Policy

Decision: CREATE policy.

Target:

- Work date is derived from scheduled shift/work plan and site timezone.
- Overnight shift check-in before midnight and checkout after midnight belongs to the scheduled work date.
- Device delayed event must use event timestamp plus ingestion timestamp and source policy.
- Manual admin entry must explicitly provide work date.

Gate:

- Add tests for normal, cross-midnight, timezone, delayed event, and transfer boundary.

## Overnight Shift Policy

Decision: EXTEND.

Reuse existing:

- `shifts.is_overnight`
- start greater than end detection
- `calculate_work_duration()` overnight duration behavior

Extend:

- Use overnight work-date derivation in duplicate checks.
- Pair checkout with prior work-date check-in when applicable.
- Store calculation work date separate from raw event date if needed.

## Timezone Policy

Decision: EXTEND.

Target:

- Use `sites.timezone` when present.
- Define tenant/company default timezone fallback.
- Store raw timestamp and normalized local work date.
- Never silently use server date when site timezone would produce a different work date.

## Correction and History Policy

Decision: EXTEND.

Target:

- Preserve `manual_attendance_requests`.
- Activate or replace `attendance_corrections` as the correction request/history table.
- Store before/after, reason, actor, status, approval where policy requires.
- Correction creates/updates calculation result, not raw event facts.
- Payroll/report lock policy must be explicit.

Do not use Movement workflow for Attendance corrections.

## Timesheet Boundary

Decision: OUT OF SCOPE / KEEP SEPARATE.

Timesheet means project/task allocation of worked time. It is not required for core Attendance correctness.

Stage action:

- Document NOT FOUND.
- Do not create menu/table/service until a later product instruction.

## Overtime Boundary

Decision: OUT OF SCOPE for core; KEEP SEPARATE.

Core Attendance may produce `overtime_candidate_minutes`, but payable overtime requires a separate approved Overtime owner.

Do not treat:

- late checkout,
- gross worked duration,
- payroll `overtime_json`,

as approved overtime unless an Overtime request/approval contract exists.

## Payroll Output Contract

Decision: MAP/ADAPT.

Target Attendance to Payroll payload:

- employee id
- period
- tenant/client/site scope
- scheduled work days
- present days
- absent days
- late days/minutes
- early leave days/minutes
- missing punch days
- net worked minutes
- under minimum work days
- off days
- unresolved schedule/assignment counts
- calculation version
- source summary: roster/default/fallback

Keep:

- Existing Payroll V2 work-plan review/cutover controls.
- Payroll approval/review workflow.

Do not rebuild Payroll.

## Permission and Tenant Policy

Decision: EXTEND.

Rules:

- Employee self-service can only create own attendance after employee mapping succeeds.
- Admin/manual/device/import paths must validate tenant/site/client scope.
- Supervisor/site operator can only approve/correct within assigned site scope.
- API/export permission must be backend-enforced.
- Tests must not be made green by weakening authorization.

## Legacy Compatibility

Decision: DEPRECATE LATER.

Keep during migration:

- `employee_user_id`
- `attendance.employee_email`
- `attendance.branch_id`
- `employee_rosters.employee_user_id`
- branch/site coalesce readers for old rows only

Deprecate later after:

- writers populate canonical fields;
- readers prefer canonical fields;
- old rows are classified/backfilled;
- tests cover compatibility behavior.

## Migration Strategy

Decision: EXTEND additively.

Sequence:

1. Report-only data-quality checks.
2. Add nullable compatibility columns/tables only when writer/reader/test plan is ready.
3. Backfill unambiguous rows.
4. Keep old runtime path available.
5. Flip readers to canonical-first with legacy fallback.
6. Flip writers to canonical-required for new records.
7. Monitor reports/payroll parity.
8. Deprecate later, not in core rollout.

No destructive migration in the first implementation stage.

## Rollback Strategy

Decision: DOCUMENT ONLY until implementation.

Rollback principles:

- Additive fields can be ignored by old runtime.
- Feature flags should guard new calculation output and payroll consumption.
- Existing attendance table remains readable.
- Legacy report/export remains available.
- New calculation tables, if created, can be dropped or disabled only after ensuring raw attendance events remain intact.

## Test Strategy

Decision: CREATE targeted coverage before broad regression.

Identity and Assignment:

- employee_id resolution
- legacy user_id compatibility
- employee without user
- user without employee
- duplicate/ambiguous mapping
- Rehire identity
- Assignment as-of date
- transfer boundary
- no branch authority
- tenant isolation

Shift and Roster:

- default Assignment shift
- roster override
- no roster fallback
- overlapping roster
- inactive shift
- cross-site/cross-tenant roster
- holiday/special workday if calendar created
- overnight shift

Attendance Event:

- check-in/check-out
- duplicate event
- retry idempotency
- multiple punches policy
- missing check-in/out
- device delayed event
- manual admin event
- employee self-service
- selfie/geolocation persistence

Calculation:

- normal shift
- late arrival
- early departure
- break deduction
- gross vs net duration
- cross-midnight
- timezone
- holiday
- leave interaction
- overtime candidate
- recalculation after roster correction

Correction:

- immutable raw event
- before/after history
- authorization
- approval
- recalculation
- payroll-locked period
- audit log

Regression:

- Assignment admin UI
- Organization Structure
- Organization Chart
- Movement/Rehire
- Attendance employee portal
- Attendance admin
- Roster
- Shift
- Reporting
- Payroll integration
- Employee V2
- operational readiness
- signup/selfie

## Orphan Prevention

Every implementation stage must maintain this artifact register:

| Artifact | Type | Reused/Created/Extended | Runtime Writer | Runtime Reader | Test | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Attendance identity resolver | service/helper | CREATE | attendance writers | attendance/report/payroll | required | planned |
| Attendance assignment context resolver | service/helper | CREATE | attendance writers | report/payroll/correction | required | planned |
| Raw event contract | table/helper | EXTEND/CREATE | feature-flagged check-in/out bridge | dry-run calculation/report later | required | Stage 7 bridge complete |
| Calculation result contract | table/helper | CREATE | calculation service | Stage 8 downstream contract | required | Stage 8 contract complete |
| Roster employee_id bridge | schema/helper | EXTEND | roster UI/import | work-plan resolver | required | planned |
| Manual correction adapter | helper/service | EXTEND | manual approval/correction | calculation/report | required | planned |
| Payroll output adapter | helper | MAP/ADAPT | calculation dry-run | payroll contract review | required | Stage 8 dry-run contract complete |

Rules:

- No UNUSED artifact.
- TEMPORARY artifacts need a cleanup stage.
- New field requires writer, reader, validation, and test.
- New table requires service/runtime consumer.
- New route requires UI/API consumer.
- UI action must not be mock-only.
- Calculation field requires formula and boundary tests.

## Implementation Gates

Gate 1: Data quality and design approval

- Attendance identity audit report completed.
- Branch/site legacy rows classified.
- Manual request and old attendance rows classified.
- Decision made: extend `attendance` or create `attendance_events`.

Gate 2: Canonical context resolver

- Resolver returns employee, assignment, site, tenant, roster/default shift, and explicit blocker codes.
- Tests cover transfer, rehire, employee without user, and user without employee.

Gate 3: Raw event/calc split

- New calculation path is read-only/dry-run first.
- Existing reports/payroll can compare old versus new output.

Gate 4: Writer cutover

- New check-in/checkout writes canonical snapshots.
- Manual approval writes same context as self-service.
- Legacy branch/user/email fields remain populated for compatibility.

Gate 5: Report/payroll cutover

- Reports read calculation output where available.
- Payroll consumes stable output contract.
- Feature flag rollback exists.

## Next Implementation Stages

### STAGE 2 - Identity, Assignment, Site Contract

Decision: smallest safe first stage.

Deliverables:

- [x] AttendanceIdentityResolver.
- [x] AttendanceAssignmentContextResolver.
- [x] Canonical employee_id first; legacy user/email fallback.
- [x] Assignment as-of-date lookup.
- [x] Canonical `site_id`.
- [x] Tenant/client validation.
- [x] Rehire and transfer tests.
- [x] Branch compatibility report.

- [x] Do not change UI.

### STAGE 3 - Shift, Schedule, Calendar, Roster Foundation

Deliverables:

- [x] Harden work-plan contract around existing shift/roster.
- [x] Add canonical roster identity bridge or assignment-based bridge.
- [x] Define break/timezone/work-calendar behavior.
- [x] Validate roster overlap/site/tenant.
- [x] Keep `employee_schedules` as sync/supporting source.

### STAGE 4 - Attendance Event Contract

Deliverables:

- [x] Immutable raw event design.
- [x] Idempotency key/duplicate handling.
- [x] Selfie/geolocation/device metadata preserved.
- [x] Manual/device/import source distinction.
- [x] Missing punch representation.

### STAGE 5 - Attendance Calculation

Deliverables:

- [x] Work-date derivation.
- [x] Scheduled versus actual.
- [x] Late/early/gross/net/break/overnight.
- [x] Multiple punches policy.
- [x] Recalculation version/snapshot.
- [x] Dry-run parity report before cutover.

### STAGE 6 - Correction and Approval

Deliverables:

- [x] Correction history and approval.
- [x] Before/after/reason/actor.
- [x] Recalculation.
- [x] Payroll/report lock interaction.

### STAGE 7 - Assignment-Attendance Runtime Integration

Deliverables:

- [x] Check-in/out use canonical Attendance context behind `ATTENDANCE_CANONICAL_WRITER_ENABLED`.
- [x] Movement effective-date boundary covered by assignment as-of-date writer test.
- [x] Site transfer and Rehire cases use canonical resolver path from Stage 2; Stage 7 adds transfer-boundary writer coverage.
- [x] Staff HO/internal placement handling preserved through assignment/site canonical resolver and legacy fallback behavior.
- [x] No branch authority; writer bridge snapshots canonical `site_id` and keeps `branch_id` as compatibility metadata only.

Stage 7 guardrails:

- [x] Feature flag/reversible path created.
- [x] Legacy `attendance` row remains the preserved runtime writer output.
- [x] Canonical `attendance_events` row is additive and linked to legacy row.
- [x] Report/payroll cutover remains false until Stage 8.

### STAGE 8 - Reporting and Downstream Contract

Deliverables:

- [x] Attendance summary contract.
- [x] CSV/export metadata compatibility.
- [x] Payroll input contract.
- [x] Timesheet and Overtime boundaries documented.
- [x] No Payroll rebuild.

Stage 8 guardrails:

- [x] Downstream contract is read-only/dry-run.
- [x] Existing Attendance report consumers remain on existing paths.
- [x] Existing CSV/export behavior remains unchanged.
- [x] Existing Payroll generator remains on existing path.
- [x] Official report/payroll cutover remains false pending Stage 9 parity review.

### STAGE 9 - Regression, Cleanup, Documentation, Handover

Deliverables:

- [x] Targeted and broad regression executed; residual broad-regression items documented.
- [x] Artifact usage audit.
- [x] Compatibility documentation.
- [x] Operational commands.
- [x] Known limitations.
- [x] Handover.

Stage 9 guardrails:

- [x] Parity checklist uses canonical `employees.id`.
- [x] Existing Attendance report compared with Stage 8 contract.
- [x] Existing Payroll calculation compared with Stage 8 payroll input contract.
- [x] CSV legacy columns and candidate metadata compatibility documented.
- [x] Official report/payroll cutover remains false.

## Blockers by Severity

CRITICAL:

- Canonical attendance identity is incomplete.
- Raw event and calculation are mixed.
- Overnight work-date policy is incomplete.

HIGH:

- Assignment context is not a canonical reusable as-of-date resolver for attendance writers.
- Branch fallback remains in attendance/report/manual paths.
- Manual approval does not write full assignment/site/work-plan/policy snapshot.
- Roster still depends on `employee_user_id`.

MEDIUM:

- Break, holiday, and work calendar are not first-class.
- Correction workflow is incomplete.
- Payroll work-plan integration needs a stable upstream calculation contract.

LOW:

- Timesheet missing; optional future.
- Overtime request workflow missing; optional future.
- Local DB has sparse data for runtime validation.

## Current Recommendation

Current process position: STAGE 9 handover package is complete for this integration pass, with targeted Stage 2 through Stage 9 regression passing, template integrity passing, and broad payroll integration residuals documented.

Recommended next step: stop here for this pass and review the handover report. Do not enable official report/payroll cutover from this state.

Verification note: targeted Stage 2 through Stage 9 regression passes. Template integrity passes. Broad payroll integration was executed with `DISABLE_PLATFORM_OWNER_SEED=1`; 19 passed and 3 residual failures are documented in the Stage 9 handover report.

Process note: if any future stage is partially complete, keep its unfinished items unchecked and update this recommendation section with the safest next action based on the current checklist state.
