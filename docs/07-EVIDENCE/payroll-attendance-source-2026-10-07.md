---
title: Payroll employee Attendance source correction
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-07
verified_against_commit: worktree
code_references:
  - app.py
  - services/attendance_employee_summary.py
  - static/js/payroll_setup_configuration.js
  - templates/dashboard/_payroll_design.html
  - tests/test_payroll_attendance_summary.py
  - tests/test_payroll_design_browser.py
---

# Scope and source correction

The owner requested employee Attendance counts from the existing HRIS database/API,
using Excel for formula knowledge and temporary reference only when actual data is
unavailable. Existing Setup displayed a workbook Schedule divisor but had no
individual Attendance GET. The self-service `/api/attendance/summary` targets the
logged-in employee and reads a legacy summary; advanced Reporting requires a
separate add-on. Neither is the correct canonical source for this Payroll selector.

A read-only Attendance adapter `/api/attendance/employee-summary` now projects
existing canonical tables by exact tenant/Site/employee/date. It does not introduce
another Attendance fact table, calculation engine or persistence owner. It requires
view Payroll AND view Attendance plus existing module/tenant/Site access checks.
An effective ACTIVE/ENDED Assignment bounds employee access for historical periods.

The UI has separate scheduled roster days, unique days with valid canonical
check-ins, and present days in active final/locked Attendance calculations. Final
summaries reuse the existing Attendance aggregator; partial/duplicate coverage is
explicit. Rejected, superseded and void events do not count. Position/Excel are not
query inputs. Off days and cancelled rosters retain their operational semantics.
No event check-in is inferred from a roster or a workbook salary row.

The API uses a read transaction and does not install schema or write facts. Missing
records are zero with pending-final status; missing tables and HTTP failures are
unavailable/retry, never Excel values or fabricated zero. Employee/period switching
clears the prior display and cancels/ignores older requests. A 15-second timeout
allows a retry. API counts are not persisted as compensation or setup inputs.

The former Schedule field is now the actual roster-day display. The Lookup divisor
has its own formula-reference field; it is not attendance and is not silently
replaced with observed days (which would change policy). Saved Compensation earning
values still take precedence; Excel remains an explicit per-employee reference
action. Site source-readiness gating is preserved. Official payroll authorization
remains approved/locked Timesheet plus approved Overtime/locked period (ADR-005).

## Verification boundary

Disposable domain/API fixtures and browser checks cover individual counts, dates,
Site/tenant exclusion, invalid scopes, repeated/void punches, off days, missing schema,
empty database, final/duplicate calculations, read-only persistence, permission
intersection, save/reload, API error/retry, employee/period changes and responsive UI.
The initial unit run had 5 passes and 2 fixture errors from a nonexistent basetemp
parent. The first combined run had 9 passes and 1 test harness failure because the
direct route invocation did not catch Flask's expected 403 exception. The harness
was corrected without weakening scope assertions. Final totals are recorded below.

No production database, approval policy or statutory acceptance was changed. This
correction is local and requires its own source release and target UAT. Earlier VPS
employee/PTKP/BPJS changes are separate evidence, not claims of this adapter deployment.

Final backend/domain/API/Setup/Project-scope/downstream regression: **69 passed,
0 failed, 0 skipped** (405.65s). Browser save/reload/scope and Attendance tests:
**3 passed, 0 failed, 0 skipped** (57.40s), with desktop/mobile images inspected.
A focused rerun after final wording passed (1 browser case). Final malformed-ID and
late-response guard rerun passed **2 cases, 0 failed, 0 skipped** (28.86s); these
cases overlap the main groups. Python compilation, JS
syntax and git diff whitespace checks passed. Documentation validation reports
zero violations in the changed documents; 29 violations elsewhere remain outside
this source-correction scope.
