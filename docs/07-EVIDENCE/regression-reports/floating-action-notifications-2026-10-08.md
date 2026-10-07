---
title: Floating action notifications - trace and local verification
document_type: evidence
status: ACTIVE
module: shared-ui
owner: platform
last_verified: 2026-10-08
verified_against_commit: worktree
supersedes: []
code_references:
  - templates/components/floating_notifications.html
  - static/css/floating_notifications.css
  - static/js/floating_notifications.js
  - tests/test_floating_notifications.py
---

# Floating action notifications

User request: move interaction-result alerts above application panels so showing
or clearing feedback does not shift the page. Investigate the duplicate
`Roster harian berhasil disimpan.` message in the supplied screenshot.

## Root cause and complete message path

The legacy Roster save form posts to `POST /dashboard/admin/rosters/save`.
`rosters_save()` gets the current actor, requires HR/Client Admin access,
normalizes/validates the form, and preserves the selected canonical Site/date.
`_upsert_employee_roster()` validates dated Employee/Assignment/Shift/Work Mode
and tenant scope, reads the existing Employee/date row, and inserts/updates
`employee_rosters` in a transaction. It commits before the success `flash()`.
Validation failures instead flash their error and redirect back to authoring.

Flask stores flash messages in the session's `_flashes` queue. The redirect
GET renders the Roster template through `dashboard/base.html`. Previously,
both templates called `get_flashed_messages()` and rendered the same cached
request messages. Import markup also contained a conditional duplicate renderer;
its `open_roster_import` flag has no current Python producer, so it was not
treated as proof of an active open-on-load workflow or revived. The real Import
endpoint's validation-error redirect was tested instead.
Settings and Attendance also repeated the base renderer. `.alert` was an
ordinary block with padding and vertical margins inside the panel flow.
That explains both duplicate text and the visible gap/layout shift.

All direct flash consumers now use `components/floating_notifications.html`.
It consumes categories once, normalizes the presentation tone, suppresses
identical tone/message pairs, and renders a fixed document-level stack.
Refresh consumes no further flash; notification presentation has no database
storage. Existing route, transaction, permission, Site identity, and redirect
contracts were preserved.

The newer Daily Roster Preview/Apply flow is a separate existing response path:
the authoring handler POSTs to `/rosters/daily/preview`, renders its preview,
then POSTs its signed preview/batch reference to `/rosters/daily/apply`.
These JSON actions return `ok`, `message`, and an application redirect URL;
they do not use the legacy success flash. Their transient preview/validation
source now forwards to the same floating stack. Existing navigation timing
and the JSON contract remain unchanged; AJAX messages are not persisted
across navigation.

## Consumers and rendering contract

The shared component/assets are installed in ten root documents: public base,
Admin dashboard base, Client dashboard, Employee dashboard, Onboarding Status,
Platform Setup, Platform Tenant Detail, Platform Request Detail, Platform
Requests, and Owner Console. Child pages inherit the Admin integration.

Thirty-four transient feedback markup locations explicitly opt in with
`data-floating-feedback`. They cover Roster authoring/Shift setup/signatures,
Attendance export, Approvals, Payroll page/detail, Employee create/edit/NIP/
documents/import/profile, Communication, AI Analysis, Patrol/Guard Tour,
Change Password, Owner Console, and Employee Attendance/Leave/Patrol toasts.
Some locations are alternate template branches or the same source in
Create/Edit; this is a call-site inventory, not 34 simultaneous cards.

Existing handlers continue writing their original source node's text, classes,
`hidden`, and inline display. A shared observer forwards only opted-in sources,
without relocating the source node or breaking scoped selectors. Employee
toasts use `data-floating-feedback="show"` and honor their existing `.show`
lifecycle. Identical Payroll page/detail messages share one card. Hiding,
clearing, changing, or removing a source updates the corresponding card.
The source occupies no panel space even before JavaScript initializes.

The stack is fixed at the viewport's top right, bounded on mobile, and styled
with theme-aware surfaces and blue/green/amber/red accents. It sits above
custom CSS modals. With JavaScript, a manual popover also occupies the browser
top layer. While a native modal dialog is open, the stack moves inside that
dialog so modal inertness does not disable the close control; closing/removing
the dialog restores it to the document body. Empty space and the transparent
popover backdrop do not block underlying controls.

Success/info cards expire after eight seconds, with countdown paused on hover,
keyboard focus, and background-document visibility. Error/warning cards have
no stack timer. An existing handler's explicit source-clear/hide still takes
effect, including its existing toast lifetime. Each card has a labeled close
button and a status/alert role. Text is escaped/server-rendered or inserted via
`textContent`, never copied as arbitrary HTML. Duplicate script initialization
does not install a second observer/controller.

Contextual help, package/access notices, Shift/Project readiness, Roster
publication state, and native input validation remain page responsibilities.
Authentication's dedicated `.toast`/`.auth-alert` form UI remains its existing
separate surface; its layout was not part of this dashboard alert change.

## Local verification

All database tests use disposable fixtures; no operational database, production
resource, or employee/customer data was used.

- Initial foundation: Admin PKWT rendering, Daily Roster service/API/browser,
  and Jinja integrity: **14 PASS, 1 FAIL, 0 SKIP**.
- Final component + Admin PKWT checks: **14 PASS, 0 FAIL, 0 SKIP**. These include
  nine notification tests: persisted roster after POST/redirect, single message
  and consumed refresh, Roster/import/Settings/Attendance flash consumers,
  no-JS initial render, light/desktop and dark/mobile bounds, unchanged panel
  geometry, custom/native modal layering and usable close buttons, source
  updates/hide/removal, safe text, deduplication, timer pause/expiry, keyboard
  focus recovery, `.show` lifecycle, and duplicate initialization.
- JavaScript syntax (`node --check`) and whitespace (`git diff --check`): PASS.
- Final native-layer downstream rerun: real Employee retry/save, Payroll
  permission/adjustment/reload, and Employee Import approve/reload/persistence:
  **3 PASS, 0 FAIL, 0 SKIP**.
- Employee Wizard, Payroll Workspace, Payroll Adjustment, Employee Import,
  Employee legacy navigation, and Sidebar downstream regression:
  **89 PASS, 0 FAIL, 0 SKIP**. Existing `datetime.utcnow()` deprecation warnings
  were unchanged.
- Actual local browser screenshots were inspected at 1440px/light and 390px/dark.
  Notifications are opaque, bounded, and outside the panel layout.

Across the unique pytest cases above: **112 PASS, 1 pre-existing inventory FAIL,
0 SKIP**. Repeated foundation/PKWT cases and the three focused reruns are not
double-counted. Final in-scope checks are green.

The foundation FAIL is the pre-existing global orphan-template inventory:
`test_static_template_references_exist_and_are_not_orphaned` reports nine paths.
Removing only the new shared template/reference from the inventory produces
the identical pre-change orphan set. Its render-call scanner only scans
`app.py`, so `dashboard/attendance_bulk.html` is a false orphan: its real
renderer is in `services/attendance_bulk.py`. The other eight files have no
static consumer in that scanner's current inventory. They were neither
introduced nor removed by this task; safe retirement/complete dynamic-consumer
classification is a separate concern. The assertion was preserved.

Reported paths:

- `dashboard/attendance_bulk.html`
- `dashboard/employees/_employee_data_tabs.html`
- `dashboard/employees/tabs/_additional_information.html`
- `dashboard/employees/tabs/_education_experience.html`
- `dashboard/employees/tabs/_employment.html`
- `dashboard/employees/tabs/_legal_compliance.html`
- `dashboard/employees/tabs/_payroll_finance.html`
- `dashboard/employees/tabs/_personal.html`
- `dashboard/projects/_header.html`

The additional real Import validation test initially inspected the first
redirect response rather than its final page, producing a test-harness FAIL.
Its legacy import URL is normalized through a second redirect. The test now
follows the full chain, requires HTTP 200, and checks the single preserved error
on the terminal document. The focused rerun passed (**1 PASS, 0 FAIL, 0 SKIP**).
No application redirect or validation was changed.

## Operational boundary and next checkpoint

This is a local UI implementation. Existing dirty Roster/Attendance/Payroll
roadmap work was retained; backend/schema/migration/domain ownership did not
change. No Git promotion, external publication, or deployment was performed.

Next: P2 local operator UAT of the requested presentation on Roster and Payroll,
including success, validation failure, an open modal, and mobile. This is safe
to perform with disposable data and confirms the user's visual expectation.
Production release remains a separately authorized operation. The unrelated
global inventory failure remains visible rather than being masked.
