---
title: Employee Legacy Dashboard Batch 2 Readiness and Action Verification
document_type: evidence
status: HISTORICAL
module: employee
owner: employee
last_verified: 2026-09-14
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - templates/dashboard/employee.html
  - static/js/dashboard_employee_mobile.js
  - tests/test_employee_legacy_navigation.py
  - tests/test_employee_dashboard_v2.py
  - tests/test_operational_communication.py
  - tests/test_leave_policy_toggle.py
  - tests/test_attendance_writer_stage7.py
  - tests/test_attendance_stage9_parity.py
---

# Employee Legacy Dashboard Batch 2

Execution concern: [legacy entry-point plan](../../06-EXECUTION/active-roadmaps/employee-legacy-dashboard-unification.md).
Batch 2/B combines server readiness and action alignment (Phase 2), capability on
existing panels (remaining Phase 3), and targeted dependency verification. Batch 3/C
remains responsible for broad certification and operator handoff.

## Change and ownership

`GET /api/employee/legacy-state` is a guarded, read-only adapter for an authenticated
Employee. It composes existing helpers only: the Site-local business date, Attendance
readiness, active Assignment/Site context, effective vertical and communication
capabilities, the existing `attendance` compatibility read projection, and the
existing overnight checkout resolver. The route has no client/site/date selector and
does not call the Dashboard V2 aggregate, modify a policy, or create a business row.

The legacy Attendance UI starts disabled, renders server blockers, uses the server
action/method/requirements as its eligibility contract, and treats browser GPS,
selfie, and QR as capture evidence only. It requests the existing proof endpoint,
posts to the existing writer with a stable `Idempotency-Key`, and refreshes adapter
state before changing the visual status. The unknown-network path retains the key and
reconciles from the server. Browser time is no longer used as the attendance fact.
The adapter chooses the previous overnight business date only while checkout is open;
after it closes, the next check-in view returns to the live Site date.

Leave keeps its existing create/submit/cancel owner and routes. The legacy history
uses server-provided `can_submit`/`can_cancel` values and disables each action while it
is in flight. Guard Tour, Patroli Ops, and each Communication section use effective
server capability: SSR hides denied panels, runtime refresh synchronizes the state,
and denied panels do not initialize or poll feature endpoints. Existing authorization
still protects every direct API and route.

Dashboard V2 templates, scripts, styles, routes, payload behavior, Mobile contracts
and services, Attendance writers, policies, migrations, login/onboarding, and
Attendance-to-Payroll ownership are unchanged. Work stayed in the isolated Batch B
worktree with pytest temporary SQLite databases and localhost browser servers. No
operational database, Android source, deployment, or external communication was used.

## Verification

| Gate | PASS | FAIL | SKIP | Evidence |
|---|---:|---:|---:|---|
| Legacy navigation/read/action/browser suite | 16 | 0 | 0 | GET no-write snapshot, invalid method, effective policy, tenant isolation, check-in writer/event, replay, overnight recovery, capability-denied polling, Chromium mobile/desktop/Back/reload |
| Focused idempotency reconciliation rerun | 1 | 0 | 0 | Same key replays one Attendance row and one canonical event |
| Leave policy regression | 2 | 0 | 0 | Existing Leave policy routes and enforcement |
| Communication regression | 11 | 0 | 0 | Chat, thread, announcement, incident, tenant/site scope and disabled communication |
| Attendance writer Stage 7 | 4 | 0 | 0 | Canonical writer bridge and compatibility projection |
| Attendance Stage 9 parity | 2 | 0 | 0 | Attendance parity invariants |
| Dashboard V2 regression on Windows checkout | 42 | 1 | 0 | Only unchanged `employee_v2_pages.js` byte budget; see baseline limitation below |

The legacy browser action uses a disposable rostered Employee, localhost Chromium
geolocation, and the real proof/check-in writer path. It confirms no Guard Tour or
Chat request is issued when those capabilities are denied, then confirms a real
check-in changes server state to `checkout` and persists exactly one compatibility
row plus one canonical event. The non-browser reconciliation test repeats the same
idempotency key and proves the replay does not add a second row/event. The overnight
test proves a closed previous-date checkout does not leave the next check-in screen on
the previous business date.

## Known baseline limitation

`tests/test_employee_dashboard_v2.py` reported 42 PASS / 1 FAIL on this Windows
checkout. The sole failure is the unchanged size guard for
`static/js/employee_v2_pages.js`: Windows CRLF makes the working copy 90,229 bytes,
while the committed LF blob is 88,224 bytes and within the 90,000-byte budget. Batch B
does not modify this frozen V2 file or its test. This repeats the known Batch A
environment result; it is not an in-scope functional failure. No assertion was
weakened and no global Git configuration was changed.

## Remaining work

Batch B is complete locally. Batch C must perform the broader certification still
outside this batch: bidirectional dashboard parity, hard refresh/Back/error/retry
matrix across all enabled features, full downstream scope as justified, and an
operator UAT checklist. Device camera/GPS, native Android acceptance, production
acceptance, deployment, login/Home routing changes, and business-policy changes remain
separate decisions.
