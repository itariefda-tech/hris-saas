---
title: Global Payroll shared Project scope verification
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: 7d77f62e62ab
code_references:
  - app.py
  - services/payroll_scope.py
  - static/js/payroll_workspace.js
  - static/js/payroll_design.js
  - static/js/payroll_matrix.js
  - static/css/payroll_workspace.css
  - templates/dashboard/admin_payroll.html
  - tests/test_payroll_project_scope.py
  - tests/test_payroll_design_browser.py
  - tests/test_payroll_workspace_browser.py
---

# Global Payroll — shared Project filter, 4 October 2026

Owner requested Global Payroll first, with one Project filter above every parent
navigation tab and downstream contracts following that Project. Project Workspace
can reuse the same `site_id` entry context later. This checkpoint does not add a
Project-owned Payroll domain or complete the versioned GMI configuration/run batch.

## Delivered

- Attendance-style location card above the top navigation; accessible labelled
  Project selector and active Project badge, using canonical `sites.id`.
- Server-rendered Project selection and active panel, including before JavaScript;
  tab changes, reload and Project switching preserve the entry context.
- Removed **Jenis Contoh Skema**, the independent Sumber Data Site dropdown and
  Records Site dropdown. When one Project is selected, Records also omits the
  competing Client selector.
- Design-preview GET/POST validates Site/tenant access. The preset follows existing
  internal Site/Client metadata, not a name heuristic. Amounts remain synthetic,
  both calendars remain available, and statutory/final net fields remain null.
- Browser drafts are scoped by account, tenant and Project; changing Project loads
  its own saved draft or preset. Earlier unscoped drafts are preserved under their
  original keys without inventing a Site mapping. **Semua Project** asks the
  operator to select one Project before opening the simulation.
- Readiness matrix/single diagnostics, Records/CSV and detail/update/approve carry
  and validate the selected Project. Records use the saved canonical snapshot Site;
  matching a legacy Branch number alone does not qualify a row.
- Employee selector uses dated ACTIVE/ENDED Assignment overlap with the existing
  earning period, retaining historical leavers and avoiding current-placement
  fallback. Profile validation uses the same cohort; profiles remain Employee-owned.
  A missing profile cannot load last Payroll inputs from another Project.
- Scoped Generate rechecks Assignment against the canonical source period, rejects
  mixed-Site/conflicting snapshot scope, and retains approved/locked Timesheet and
  Overtime authority. The validated historical Site is stored on the existing
  Employee/period record; no new run grain, table or policy is introduced.
- Existing cutoff remains explicitly **Default Tenant**. Save returns to the same
  Project/Setup tab. Per-Project GMI server configuration remains the next batch.
- Records mobile panels are bounded to the viewport; filters remain visible and
  the full data table scrolls horizontally. Light/dark screenshots were inspected.

## Verification and corrections

All implementation mutation checks used disposable synthetic SQLite fixtures and
local Chromium. No operational Employee, Attendance or Payroll rows were used by
the checks. The production deployment itself did not mutate application data.

1. Initial scoped/API regression: **79 PASS, 2 FAIL, 0 SKIP**. Scoped Generate caught
   a scope-denial HTTP exception as a generic 500; the exception now retains its
   authorization status. Matrix overflow-ID validation now returns its established
   400 contract before querying. Both targeted reruns passed.
2. First API/browser batch: **8 PASS, 1 FAIL, 0 SKIP**. The new browser case expected
   an Indonesian empty-state literal while the existing Records UI used English.
   Its assertion was corrected to the real empty state; the case then passed.
3. Stronger mobile bounds found an existing global `.card`/`.table-wrap` minimum
   width overriding Payroll layout and clipping controls inside the panel. Scoped
   Payroll CSS now overrides that minimum, bounds the body/title, and keeps table
   overflow in its wrapper. The affected browser/Records rerun: **2 PASS, 0 FAIL,
   0 SKIP**. The additional mixed-Site mutation case also passed.
4. Backend/downstream regression: **113 PASS, 0 FAIL, 0 SKIP, 1 DESELECTED** (browser
   deliberately collected separately). Files: `test_payroll_project_scope.py`,
   `test_payroll_design.py`, `test_payroll_batch3.py`,
   `test_payroll_batch1_safety.py`, `test_payroll_cycle_cutoff_settings.py`,
   `test_payroll_source_ds5.py`, `test_attendance_payroll_integration.py`.
5. Final draft-design browser rerun after responsive changes: **1 PASS, 0 FAIL,
   0 SKIP**. Existing workspace profile/save/generate, failure/retry, tenant cutoff,
   CSV escaping/filter parity and Matrix browser checks also passed in the earlier
   API/browser batch.
6. Final complete scoped suite: **33 PASS, 0 FAIL, 0 SKIP**, including latest-input
   isolation, scoped cutoff redirect, mixed-Site rejection and full browser flow.

`git diff --check` and Node syntax checks for all three changed JavaScript files
passed. Browser scope checks cover all parent tabs, draft separation, reload,
source queries, Employee/profile selection, actual existing Generate, Records,
both themes, mobile control bounds, horizontal table scrolling and no-JS initial
selection. Screenshots are in the disposable `.pytest-payroll-project-*` outputs.
All **69 local documentation links** across the changed module/roadmap/evidence
documents were validated.

## Boundaries and next checkpoint

## Deployment evidence — 4 October 2026

- Promoted/deployed commit: `7d77f62e62ab165396b4f7554f453f4234027c9c`.
- Target: production host `hris-prod-01`, checkout `/opt/hris-saas`, branch `main`.
- Server checkout was clean before deploy and fast-forwarded from `0d792ee` to the
  promoted `origin/main`; deploy script preflight passed.
- Deployment built immutable image `hris-saas-app:7d77f62e62ab` and created the
  consistent SQLite backup `/opt/hris-saas-data/backups/presensi-7d77f62e62ab-20261004-190028.db`.
- Postflight: container healthy; internal `/healthz` HTTP 200; public HTTPS HTTP 200;
  SQLite `integrity_check=ok`; foreign-key violations `0 → 0`; error-marker count in
  the five-minute post-deploy window `0`; server checkout clean at the deployed SHA.
- No database migration, payroll-row mutation, GMI formula acceptance or production
  activation occurred.

The filter change is ready for owner UI review with synthetic simulation inputs.
That review does not approve the GMI formula/policy or enable actual GMI calculation;
formula, policy and production-cutover acceptance remain pending.
