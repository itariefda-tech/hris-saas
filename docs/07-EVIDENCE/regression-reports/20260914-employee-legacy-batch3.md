---
title: Employee Legacy Dashboard Batch 3 Certification and Handoff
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
  - tests/test_mobile_api_attendance.py
  - tests/test_attendance_writer_stage7.py
  - tests/test_attendance_stage9_parity.py
  - tests/test_attendance_payroll_playwright_e2e.py
---

# Employee Legacy Dashboard Batch 3

Execution concern: [legacy entry-point plan](../../06-EXECUTION/active-roadmaps/employee-legacy-dashboard-unification.md).
Batch 3/C closes the remaining local certification and handoff gate. It does not add a
domain writer, change a V2/Mobile contract, alter login or Home routing, change policy,
or access an operational database.

## Certification result

The new legacy regression proof reads a successful shared check-in through both
`GET /api/employee/legacy-state` and `GET /api/employee/dashboard-v2`. Both read
models expose one check-in and no checkout; the persisted result remains one
compatibility projection row and one canonical Attendance event. The test verifies
read parity without making either dashboard an owner of Attendance.

Chromium on localhost verifies the remaining recovery matrix. The mobile shell reloads
after a real check-in and restores the server-owned `checkout` action. When the initial
legacy-state request is aborted, both action buttons remain disabled and the visible
error is retained; after the route becomes available, a hard reload restores a usable
check-in state. A desktop session with Guard Tour and Patroli Ops enabled receives an
online refresh after addon revocation and hides both panels. Existing desktop/mobile
navigation proof continues to cover service link focus, overflow, V2 destination,
browser Back, and reload without duplicate legacy service shells.

## Verification

| Gate | PASS | FAIL | SKIP | Coverage proved |
|---|---:|---:|---:|---|
| `tests/test_employee_legacy_navigation.py` | 19 | 0 | 0 | No-write navigation; policy/tenant guard; shared-writer parity; replay; overnight; mobile/desktop browser Back; reload persistence; error/retry; active-session capability revocation |
| Mobile, writer, parity, Leave, Communication, Jinja regression | 27 | 0 | 0 | `test_mobile_api_attendance`, Stage 7 writer, Stage 9 parity, Leave policy/lifecycle, Communication scope/actions, and template route/reference integrity |
| Canonical Attendance-to-Payroll Chromium flow | 1 | 0 | 0 | V2 GPS check-in/out, persisted attendance/canonical events, downstream authority revalidation and payroll browser flow |
| Python compile | 2 files | 0 | 0 | `app.py` and the extended legacy regression module compile successfully |
| Documentation governance | 0 | 1 baseline | 0 | The only finding is the pre-existing Android-owned `MOBILE_ATTENDANCE_PHASE_A5_EXECUTION_RECORD_2026-09-13.md` without frontmatter; the new/updated Employee documents add no finding |

All checks used temporary SQLite databases under pytest basetemp and localhost browser
servers. No migration rehearsal was required because this batch changes no schema or
migration. There are no unexplained in-scope failures.

## Operator UAT checklist

Run this checklist with an approved non-production tenant, a rostered Employee, and
an operator who is authorized for the relevant capability.

1. Open `/dashboard/pegawai` on the target browser/device. Confirm Attendance stays
   disabled while server readiness loads, then shows the correct blocker or active
   check-in/check-out action for the Site-local date.
2. Exercise the policy-approved capture method with real hardware: GPS inside and
   outside the geofence, live selfie when required, and a valid/invalid QR when QR is
   enabled. Confirm the server result after a reload, not the browser clock alone.
3. During a safe test action, interrupt connectivity after submit. Restore network and
   reload before retrying; verify a single Attendance result and its canonical event.
4. Open an enabled V2 service from legacy, use browser Back, and reload legacy. Confirm
   the legacy Services section occurs once and the persisted Attendance action remains
   correct.
5. For a test account with Guard Tour, Patroli Ops, and Communication enabled, validate
   each authorized action and its reload result. Disable the corresponding capability
   through the authorized configuration path; refresh and confirm the panel hides while
   its direct route/API remains guarded.
6. Create, submit, then cancel a disposable Leave request where policy permits. Confirm
   its canonical status after reload and that no Attendance regularization is created.
7. Record browser/device, Site timezone, roster, method, expected/actual results, and
   any failure identifier. Do not use customer, live payroll, or production data.

## Remaining boundaries

This batch is a local software certificate, not physical-device or production
acceptance. GPS precision, camera permission/capture, QR scanner hardware, native
Android behavior, target network, operator policy approval, and deployment remain
outside the disposable test boundary. Legacy computes its action date from the active
Site timezone; the frozen V2 aggregate still derives its aggregate date through its
existing server-day helper. The shared-result parity above is proven for the seeded
Site-local test date; cross-timezone midnight semantics need a separately scoped V2
product/architecture decision before either dashboard contract changes.

The unchanged full V2 suite has the Windows CRLF byte-budget baseline already recorded
in [Batch 2 evidence](20260914-employee-legacy-batch2.md): its sole failure is the
unchanged `employee_v2_pages.js` working-copy size guard, while the committed LF blob
is within budget. Batch C changes neither that frozen V2 source nor its assertion.
