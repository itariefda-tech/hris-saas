---
title: Employee Legacy Dashboard Batch 1 Navigation Verification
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
  - templates/dashboard/_employee_legacy_services.html
  - static/css/employee_mobile.css
  - tests/test_employee_legacy_navigation.py
  - tests/test_employee_dashboard_v2.py
  - tests/test_operational_communication.py
  - tests/test_jinja_template_integrity.py
---

# Employee Legacy Dashboard Batch 1

Execution concern: [legacy entry point plan](../../06-EXECUTION/active-roadmaps/employee-legacy-dashboard-unification.md).
Batch 1/A combines Phase 1, menu-specific Phase 3, and targeted Phase 4 verification.
Existing legacy panel actions/readiness remain Batch 2/B; full parity certification
and downstream handoff remain Batch 3/C.

## Change and ownership

The legacy page now contains a collapsible `Layanan karyawan` menu with ordinary
links to existing v2 Attendance, personal/HR, documents, Payroll, Guard Tour, Patrol
Ops and emergency pages. No click in this menu submits a business action. Unavailable
services are explanatory text with no `href`; accounts without enterprise capability
retain their legacy page and see an unavailable-menu message.

Only `dashboard_employee()` adds data: `legacy_vertical_access` from the existing
`_employee_v2_vertical_access()` helper with dated Work Plan and Site/Client context.
The existing dashboard context supplies enterprise/Payroll flags. The route does not
load the v2 aggregate or create a new endpoint, calculation, permission, or writer.
Server-rendered links and native HTML `details` need no new JavaScript initializer,
fetch, client cache, loading spinner or retry mechanism. A reload recomputes capability;
the destination's existing guard handles stale links after an access change.

The v2 route/payload/templates/JS, login/onboarding handoff, v2 Home destination,
Mobile API/contract/services, and all domain writers are unchanged. `app.py` changes
were isolated in their own commit as required by the roadmap. Work was performed in
the separate existing worktree on `feat/employee-legacy-batch-a`, based on `486e297`.
The original checkout stayed on clean `main`; no Android checkout or production data
was used. No deploy, main promotion or communication to Gemini occurred.

## Test resources and regression boundary

All database tests use pytest `tmp_path` SQLite fixtures. Browser server binds only
to `127.0.0.1`, with disposable accounts and roster. Browser and regression outputs
live under ignored `.pytest_cache/legacy-batch-a-*`; dependencies were installed in
the task's local `.venv`, not global Python. No `.env` or operational database was
used. The tests compare actual rows of Employee, Assignment, Roster, attendance,
canonical events, Leave, chat, Patrol and Payroll before/after legacy GET.

Coverage includes enterprise OFF/ON, addon fallback, policy ON without addon, policy
OFF with addon, Employee override of Site policy, named destination rendering,
entitlement revocation, cleared session and separate-tenant entitlement. This is
menu capability coverage; it does not certify legacy panel/action capability or
all data-isolation queries inside the existing v2/legacy application.

No writer/helper implementation changed, so Mobile mutation and Attendance-to-Payroll
calculation suites were not rerun for this navigation batch. Existing v2 and
Communication regressions cover the affected route/context dependencies. Future
Batch 2/3 must test action persistence, retries, readiness and relevant downstreams.

## Failures investigated

1. Initial browser fixture failed twice before navigation because its roster had no
   tenant. Added the existing tenant-binding fixture before roster creation. No
   application validation or assertion was weakened.
2. Browser Back initially timed out under a single-threaded fixture while v2 prefetch
   reads serialized with navigation. Replaced the fixture server with threaded
   localhost Werkzeug and waited for destination DOM rather than network silence.
   Back subsequently completed; production server configuration was not changed.
3. A later enterprise-home navigation exceeded Playwright's default 30-second timeout
   during concurrent Windows regression. Test navigation timeout is now 120 seconds;
   URL, rendered-content, focus, overflow, duplicate-menu and JavaScript-error
   assertions are retained. This is not evidence of production performance or an SLA.
4. The first v2/Communication regression run returned 42 PASS / 12 FAIL / 0 SKIP.
   Eleven Communication cases failed in the shared fixture before their assertions:
   its Shift had no owner scope. The fixture now supplies `scope_type=CLIENT` and
   `client_id=1`, valid for its two Sites under the same Client; all eleven reran PASS
   with their existing assertions unchanged. No runtime Shift rule was altered.
5. The remaining v2 failure was the unchanged asset-size assertion: Windows checkout
   CRLF made `employee_v2_pages.js` 90,229 bytes while the Git LF blob is 88,224 bytes.
   A disposable verification copy of HEAD plus the current task patch was created
   under `.pytest_cache/legacy-batch-a-lf-verification`; text line endings were
   normalized only in that copy. The original v2 implementation and the 90,000-byte
   assertion were not edited. The targeted hardening test passed there (1 PASS / 0 FAIL / 0 SKIP), retaining
   all its route, markup, lifecycle, asset-size and guardrail assertions.
6. Repository documentation governance still reports the pre-existing missing
   frontmatter in Mobile A5 execution evidence. That Android-owned document was not
   edited. Scoped documentation checks must distinguish this baseline violation
   from changes introduced by this batch.

## Results

| Gate | PASS | FAIL | SKIP | Evidence |
|---|---:|---:|---:|---|
| New navigation/policy tests (first non-browser run) | 8 | 0 | 0 | Existing links, no aggregate load, business-row snapshots, effective policy matrix, revocation; 2 browser cases deselected for separate execution |
| Separate-tenant case + browser mobile/desktop (final resumed run) | 3 | 0 | 0 | 8 already-passed cases deselected; Chromium 390x844 and 1366x900, keyboard, 44px links, overflow, Back, reload, v2 Home, zero page errors |
| Jinja template integrity | 4 | 0 | 0 | Registered endpoints, no orphan/missing templates, unique route/method pairs |
| Communication regression after canonical fixture repair | 11 | 0 | 0 | Shared client-owned Shift fixture; message/thread/announcement/incident/site-scope/legacy rendering assertions unchanged |
| V2 regression on Windows checkout | 42 | 1 | 0 | Only failure: unchanged file-size assertion after checkout CRLF conversion |
| Documentation governance pytest | 0 | 1 | 0 | Same missing Mobile A5 frontmatter as baseline; independent validator confirms zero new violations |
| V2 hardening rerun on disposable LF copy | 1 | 0 | 0 | Original test and size budgets unchanged; 37.16 seconds |

Final combined unique functional checks: **69 PASS / 0 unresolved functional FAIL /
0 SKIP**, across targeted runs (11 new navigation tests + 43 v2 tests + 11
Communication tests + 4 template tests). This is not a claim of a single 69-test run.
The initial 12 regression failures are explained above; the final hardening PASS is
from the LF verification copy. Documentation governance remains **0 PASS / 1 FAIL /
0 SKIP**, caused by the unchanged Mobile A5 file. Windows checkout remains subject to the
existing CRLF byte-budget issue; rerunning the whole suite directly on that checkout
will still report that byte-budget failure. This task does not change global Git
configuration or v2 assets. A first LF-copy invocation hit a missing basetemp parent
before setup; the parent was created by report output and the next invocation passed.
Final template syntax and scoped documentation checks passed; the stylesheet URL
revision was updated so existing browsers obtain the new legacy menu styles. Screenshots from both final browser
cases were visually inspected. Function-AST comparison against `486e297` confirms
only `dashboard_employee` changed inside `create_app`; other function bodies are
unchanged. `git diff --check` passes. No v2, Mobile service/contract, migration or
business-writer implementation is in the patch.

## Checkpoint

Batch 1 implementation and relevant local verification are complete with the explicit
baseline/environment limitations above. This is neither full legacy restoration nor
production acceptance. The frozen v2/Mobile implementation remains unchanged.

## Remaining work

Batch 2 is the next P1: server-driven readiness and action/read parity in legacy,
including capability on existing panels. Preserve canonical writers and coordinate
any shared-backend defect with the Android work before editing those writers.
Device GPS/camera UAT, native Android acceptance and deployment remain separate.
