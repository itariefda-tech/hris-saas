---
title: Project Work Time multi-entrypoint implementation
document_type: evidence
status: IN_REVIEW
module: timesheet-overtime
last_verified: 2026-09-28
verified_against_commit: worktree after 9d46cd8
supersedes: []
code_references:
  - app.py
  - project_workspace/work_time.py
  - services/work_time_scope.py
  - services/work_time_exceptions.py
  - templates/dashboard/admin_timesheet_overtime.html
  - tests/test_project_work_time.py
  - tests/test_project_work_time_coverage.py
---

# Project Work Time — implementation and verification log

Scope requested: all four canonical Work Time tabs within the selected Project,
without Client/Site controls or unrelated Employees. No production data, deployment,
live migration, commit, or push is included.

## Implemented

- Timesheet, Overtime, Perlu Ditangani, Rekonsiliasi reuse the global binder/action
  template and canonical HTTP handlers/services. Project header/navigation stays present.
- Exact Site context protects reads, details, exports, Employee options, generation,
  policy creation, coverage candidates, submit/approve/reject, and lock/reopen.
- Scope is checked before list limits and before mutations. CSRF and existing action
  and Approval Routing decisions are preserved. Payroll visibility gates Rekonsiliasi.
- Assignment overlap controls dated Employee options; ended historical Assignment
  is not confused with current placement. Period changes refresh choices.
- Mixed-Site canonical Timesheets are not shown or mutated through Project, including
  nested snapshot sources and candidate creation. Global employee-period authority
  remains intact. Project policy cannot become tenant-wide.
- Scoped CSS follows Project panel/KPI tokens, 4/2/1 responsive grid, theme support.
  Selected period/Timesheet survives tab navigation and reload. Project opts into native
  URL history instead of the dashboard home/back-buffer guard; global navigation is unchanged.
- If an employee-period Payroll exists outside this Site, Rekonsiliasi returns BLOCKED
  with `PAYROLL_OUTSIDE_PROJECT_SCOPE`, without exposing its ID/details. Hiding a foreign
  Payroll must not turn a chain into a false READY state.

## Verification log

All fixtures use disposable databases under `.tmp-project-work-time-20260928`.
The normal local interpreter is `C:/Users/Administrator/.venv-presensi/Scripts/python.exe`.
Browser dependencies were installed only into the task-local `testdeps` directory;
browser comparison binaries are under the task-local `browsers` directory. Headless
browsers use disposable profiles. No global package/browser installation.

Initial verification exposed stale tests expecting the retired Project summary and
literal global hrefs, plus lost Project 404 copy. The Project error page is restored;
tests now verify all four scoped entrypoints and the actual reconciliation API fields.
The synthetic Timesheet source-ID fixture was corrected to refer to its actual
Attendance Calculation, so containment is tested against a real source row.

Further fixture failures established existing behavior: Payroll-disabled accounts do
not receive Rekonsiliasi, approved Timesheets cannot be regenerated without reopen,
and Overtime period actions require `reason` rather than request approval `note`.
Tests preserve these guards and exercise enabled Payroll only on synthetic tenants.

Backend verification:

- Owner/downstream regression: 94 PASS, 1 FAIL, 2 SKIP (Playwright not on that run's
  import path), 829.08 seconds. The sole failure expected the old Overview link;
  Review Exceptions now correctly targets the Project exceptions tab.
- Corrected-link/error-page/global-UI rerun: 9 PASS, 0 FAIL, 0 SKIP, 83.39 seconds.
- New Project API/service/database/security suite: 7 PASS, 0 FAIL, 1 browser test
  deselected, 120.69 seconds. Includes canonical Overtime amount, submit/approve,
  period lock/reopen, versioned Timesheet reopen/approval, coverage idempotency,
  policy scope persistence, foreign-resource rejection, and mixed-Site containment.
- Reconciliation final guard rerun: 6 PASS, 0 FAIL, 1 browser deselected, 146.47 seconds;
  confirms the scoped foreign-Payroll blocker and unchanged global reconciliation.
- Aggregate unique backend tests: 102 PASS, 0 remaining backend FAIL. JavaScript syntax
  and diff checks pass. Changed-document governance check: zero findings; 14 findings
  elsewhere in the documentation tree are outside these changed documents.

Browser verification:

- Initial runs stalled on navigation/reload or screenshot. The final Project binder
  removes duplicate Project CSS inclusion and opts out of the global dashboard history
  guard; browser tests wait for actual loaded data rather than only network-idle.
- Browser verification then found a genuine selection race: detail became visible
  before its fetch completed, so immediate reload lost selection. The selected ID now
  enters the Project URL synchronously; validation remains server-side.
- Project full flow: 1 PASS, 0 FAIL, 0 SKIP, 63.73 seconds. Covers all four tabs at
  1440px/390px, no Client/Site controls or foreign Employee, successful load/reload,
  theme visibility, contained layout, scoped CSV links, detail reload, tab navigation,
  Back/Forward, policy POST and persistence, explicit 503/retry, and no page errors.
- Global entrypoint browser regressions: 3 PASS, 0 FAIL, 0 SKIP, 127.99 seconds:
  exception inbox, reconciliation/export, coverage policy/candidate/approval. These
  also replace the two initial browser SKIPs; the third is additional JS regression.
- Normal-cache rerun initially reproduced a reload timeout, so cold-asset success was
  not treated as complete acceptance. The authenticated Project HTML now also sets
  `Cache-Control: no-store, private, max-age=0`, matching its operational APIs. Final
  normal-cache browser plus all-tab/dated-cohort/header regression: **2 PASS, 0 FAIL,
  0 SKIP, 69.26 seconds**. Static resources remain normally cacheable; the test no
  longer intercepts static requests. Retry waits for a successful response, not merely
  disappearance of its retry button.
- Final unique verified tests: **106 PASS, 0 remaining FAIL, 0 remaining SKIP** across
  the scoped/backend/global/browser runs above (reruns are not counted twice).
  Local implementation and automated verification are complete; operator acceptance
  on the target environment remains a separate checkpoint.
- Final desktop/mobile screenshot evidence was inspected locally under
  `.tmp-project-work-time-20260928/browser-cache-guard/test_project_work_time_browser0/`.

Reproduction (disposable data only; browser dependencies must already be available):

```powershell
$env:PRESENSI_DB_PATH = "$PWD/.tmp-project-work-time-20260928/bootstrap-reproduce.db"
$env:ENABLE_SEED_DATA = '0'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = "$PWD/.tmp-project-work-time-20260928/testdeps"
$env:TEMP = "$PWD/.tmp-project-work-time-20260928"
$env:TMP = $env:TEMP
& C:/Users/Administrator/.venv-presensi/Scripts/python.exe -m pytest tests/test_project_work_time.py tests/test_project_work_time_coverage.py --basetemp=.tmp-project-work-time-20260928/reproduce -q
```

## Boundaries

Inherited tenant/Client Overtime policies remain managed globally and are still used
by the canonical effective-policy resolver. A mixed-Site employee-period must be
handled globally; Project never creates a partial competing payroll snapshot.
Automated local browser verification is not target-environment operator acceptance
or authorization to deploy.
