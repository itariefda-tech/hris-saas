---
title: Employee Legacy Navbar and Attendance Parity Verification
document_type: evidence
status: HISTORICAL
module: employee
owner: employee
last_verified: 2026-09-15
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - templates/dashboard/employee.html
  - static/css/employee_mobile.css
  - static/js/dashboard_employee_mobile.js
  - tests/test_employee_legacy_navigation.py
  - tests/test_employee_dashboard_v2.py
---

# Legacy navbar and Attendance parity

Implemented against `dev@fe625c5`: floating navbar capability visibility, panel
offset/focus recovery, event-based Break In/Out, required task/client context and
break labels in history. Existing proof and writers retain ownership. No migration
or deployment was performed.

## Verification

Saved local XML results were read on 2026-09-15 without rerunning suites:

- Legacy navigation and Attendance: **24 PASS, 0 FAIL, 0 SKIP**.
- Attendance writer/calculation/downstream, Work Mode, Payroll, Mobile Attendance,
  Communication and Jinja dependencies: **46 PASS, 0 FAIL, 0 SKIP**.
- Employee V2 and Attendance-to-Payroll browser flow: **44 PASS, 0 FAIL, 0 SKIP**.
- Updated shared break guard and Mobile Attendance rerun: **5 PASS, 0 FAIL, 0 SKIP**;
  final Jinja rerun: **4 PASS, 0 FAIL, 0 SKIP**. These overlap the preceding suites.
- JavaScript syntax, Python compile and scoped whitespace checks passed.

Browser coverage includes Office desktop, Remote/Client Visit mobile, required
context, persistence, reload, lost successful break response, no duplicate event,
completed-break rejection, capability hide/show, focus, service links and Back.
Mobile screenshots were inspected. Tests used disposable SQLite and localhost.

## Resolved failures

- Missing Playwright: installed under ignored `tools/local/browser-deps`, loaded
  with process-local PYTHONPATH; no global environment change.
- CSS display overrode `hidden`: scoped visibility rules fix this. The in-session
  revocation test isolates the independent settings-revision reload poll.
- Second break cycle raised SQL unique-daily-action error: shared readiness now
  rejects a completed pair with `break_completed`, matching existing persistence.
  Multiple daily pairs were not enabled.
- Unchanged V2 pages asset exceeded its byte budget only with Windows CRLF. Local
  content normalized to identical committed LF: 88,224 versus 90,229 bytes. No
  semantic V2 asset change or relaxed assertion.

An obsolete intermediate legacy run was interrupted for the guard fix; the completed
24-test result supersedes it. No unexplained in-scope test failure remains.

## Limits and follow-up

The repository docs validator has one pre-existing missing-frontmatter finding in
`docs/07-EVIDENCE/completion-records/integration/MOBILE_ATTENDANCE_PHASE_A5_EXECUTION_RECORD_2026-09-13.md`.
Changed Employee documents had no finding. Physical-device/operator UAT and production
acceptance remain pending. Concurrent Mobile-auth changes observed on 2026-09-15
are outside this certificate and were not edited or retested here.

Read-only gap discovery found legacy offers only Izin/Sakit and lacks Save Draft
for new requests; V2 Attendance Permission offers policy-enabled annual, sick,
permission, special and unpaid types plus draft/submit. Work Plan, upcoming roster,
full reports, regularization, selfie evidence and payroll remain partly accessible
through V2 links instead of embedded legacy panels.

V2 Personal HR rekening/alamat options target the Leave endpoint, which rejects
those types; these are not working bank/address-change workflows. No implementation
of these further gaps was performed.
