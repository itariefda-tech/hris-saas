---
title: Add Employee V2 alternative entry verification
document_type: evidence
status: HISTORICAL
module: employee
owner: employee
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - templates/dashboard/admin_employee_create.html
  - templates/dashboard/partials/employee_create_form.html
  - static/js/employee_create_wizard.js
  - static/css/employee_create_wizard.css
  - tests/test_employee_create_wizard.py
  - tests/test_employee_core7_phase13.py
---

# Add Employee V2

## Scope and contract

Add Employee now has an alternative sequential method at
`/dashboard/admin/employees/create?mode=v2`. The method picker lives only on Add
Employee. Existing List, Detail/Update, Employee dashboard, Import and other module
pages are not redesigned. Both methods operate on the same controls: switching
does not clone inputs, rename fields, discard files or create another form writer.

Three input steps group Personal + Legal, Employment + Payroll, and Experience +
Additional. A fourth step previews entered values using text nodes and allows
correction. Required/invalid inputs reveal their owning step before receiving focus.
The stepper supports keyboard activation and locally scrolls to the active step on
mobile. All sections in an input step are visible without nested binder tabs.

Save submits multipart FormData to `admin.employees_create` with JSON response
negotiation. The existing guard, parser, conflict checks, tenant scope, document
validation, root writer, child sync and operational-readiness path remain in use.
Only the response adapter changes for V2. Pre-write HTTP 422 errors retain values
and files. Success navigates to the existing detail with its server flash messages.
An uncertain response never produces a success message or automatic retry. Pending
submission blocks repeated submits and mode changes.

## Authority finding

The application map's generic Draft/no-side-effects creation description does not
fully describe the existing Admin Create route. Runtime Admin Create calls
`_ensure_admin_employee_operational_ready` after root/child persistence and can set
up a User and Assignment. This change preserves that behavior and documents the
specific entry-method contract in [Employee](../../05-MODULES/employee.md).
It does not replace Admin Create with the separate Import/Recruitment coordinator.
Existing root/child/readiness partial-success behavior is not made transactional by
this UI change; partial messages remain visible in Detail.

## Local verification

Verification uses disposable SQLite fixtures and private document directories under
the repository `.tmp/` directory. Chromium runs against a fixture-only local server.
No operational database, real Employee data, deployment or remote publication is used.

Final unique-test outcome: **43 PASS, 1 known baseline FAIL, 0 SKIP**.

- `tests/test_employee_create_wizard.py`: 9 passed. Includes identical field/action
  contracts, Create-only assets, required/duplicate/document/invalid Site/certificate
  rejection without writes, CSRF and persisted role guards, and two Chromium cases.
- `tests/test_employee_core7_phase13.py`: 19 passed. The shared create persistence
  case runs for both classic and V2, retaining assertions for root, child profiles,
  employment, education, certification, finance, compliance and uploaded documents.
- `tests/test_employee_nip_generator.py`: 11 passed.
- `tests/test_jinja_template_integrity.py`: 3 passed, 1 baseline failure. The static
  orphan-template inventory flags 11 paths. Read-only comparison of HEAD/worktree
  template files and render/include/extends references proves identical flagged
  sets; this task introduces zero new missing/orphan references. The check does
  not trace all macro-import or dynamic consumers, so flags are not proof of disuse.
- Import toolbar/modal entry and single-initialization compatibility smoke:
  1 passed (`test_phase10_list_toolbar_and_workspace_are_separate_accessible_and_single_init`).
- After the final visual and browser-coverage adjustments, both Chromium cases
  reran: **2 passed, 0 failed, 0 skipped** (8 nonselected cases). They prove NIP
  generation, required-field focus, metadata-without-file rejection, file/value
  preservation across mode changes, escaped review text, 1440px/390px light/dark
  layout, active-step visibility after resize, uncertain network failure, server
  rejection/retry, duplicate-submit suppression, real save/Detail reload, document
  persistence and canonical Assignment persistence.
- `node --check static/js/employee_create_wizard.js` and `git diff --check`: passed.
- Documentation validation: zero violations in the two changed documents; the
  repository-wide validator still reports 14 unrelated metadata/authority violations
  in existing Android, Capability, Bulk and Roster documents. Those files are not
  modified here.

Local XML/logs are under `.tmp/employee-wizard-{final,ui-final,browser-last,import-check}*`.
Chromium screenshots under `.tmp/employee-wizard-browser-last/` were visually inspected.
The baseline comparison helper is `.tmp/employee-wizard-baseline-check.py`; all these
temporary test artifacts are ignored and are not part of the source commit.

Initial verification identified test-harness issues: an unavailable optional HTML
parser was replaced with the standard library; the role-denial fixture was corrected
to change the persisted test User authority rather than a session value refreshed by
runtime; the browser save test was corrected to verify the navigated Detail ID and
database rather than read a response body after navigation. Interrupted tool output
also required a fresh run with file-backed pytest output. Assertions were retained.

Visual inspection led to scoped fixes for the light-theme active mode/surface,
required-label text in summaries, and visibility of the active step in a horizontally
scrolling mobile stepper.

## Remaining acceptance boundary

Unsaved drafts are memory-only; reload retains the selected URL method but clears
the form after the leave warning. The tests establish local application behavior,
not production deployment or HR operator acceptance. The next checkpoint is manual
Add Employee V2 UAT using disposable data; retaining Mode Tab provides a fallback.
