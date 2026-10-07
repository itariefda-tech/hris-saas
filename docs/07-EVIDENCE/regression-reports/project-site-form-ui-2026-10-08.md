---
title: Project Site forms and Roster copy UI verification
document_type: evidence
status: VERIFIED_LOCAL
module: organization, project-workspace, scheduling, shared-ui
date: 2026-10-08
verified_against_commit: worktree
---

# Scope and implementation

The requested Client/Project collapse buttons show one chevron, with accessible
labels, initial server-rendered state, keyboard activation and updated expanded
state. Edit Project now groups Project identity, coordinates/radius and notes,
with an aligned header/close control and action footer. Desktop columns collapse
to one column on mobile. Opening it closes the Organization action menu, and the
modal occupies its own overlay layer.

Project Setup adds a coordinates/radius form using the same fields and canonical
Organization Site update controller/writer as Edit Project. The workspace posts
`update_scope=geofence` and exact URL `project_site_id`; only latitude, longitude,
radius and update timestamp change. Both entry points preserve zero coordinates
and validate finite coordinate ranges and a positive integer radius. Existing
CSRF, Site edit permission, tenant and Project scope remain enforced. Unauthorized
roles follow the existing guard behavior; users without Site edit permission see
read-only location values in Project Setup.

The selected Roster copy modal now has a source summary, date guidance, target
field and action footer. The progress modal follows the same theme treatment.
Selection fields, canonical copy endpoint, Work Mode validation, target conflict
rules and server-confirmed completion remain unchanged.

The previously requested shared floating action notifications are included in this
publication scope. See [their earlier evidence](floating-action-notifications-2026-10-08.md).
They were reapplied to the current published layouts, including the latest Payroll
navigation. The Attendance inline flash loop was removed while preserving its
new toolbar layout, avoiding duplicate messages.

# Trace and persistence evidence

- Project Setup form → POST `/admin/organization/locations/901/update?project_site_id=901`
  → Organization dispatch → `admin.settings_sites_update` → existing guards and
  geofence parser → `_update_site(geofence_only=True)` → `sites` update/commit
  → redirect to the same Project Setup → rendered saved coordinates after reload.
- Full Edit Project → the same controller/writer → saved Site values visible in
  Project Setup. Submitted unrelated values on a partial update are ignored.
- Selected roster → JavaScript serializes source `roster_ids` and target date
  → POST `/dashboard/admin/rosters/copy` → canonical copy validation/writer
  → HTTP 200 with `ok=true` → progress reaches 100%. Browser verification checks
  two newly persisted rows for the same Site, on 2026-09-14 and 2026-09-21.
- Cross-tenant Site update is denied through canonical and legacy endpoints;
  mismatched Project context is denied; missing Site edit permission leaves the
  database unchanged. Employee role is redirected by the existing admin guard
  before mutation.

# Verification

All mutation tests use pytest temporary SQLite databases with synthetic records.
No operational, employee, customer, Attendance or Payroll database was used.

Focused release gate covers `test_project_site_form_ui.py`,
`test_floating_notifications.py`, `test_roster_copy_progress_ui.py`,
`test_organization_domain_routing.py` and `test_jinja_template_integrity.py`.
The scoped tests plus two latest Payroll layout/render checks establish
**41 unique PASS, 0 remaining scoped FAIL, 0 SKIP** after the focused rerun below.
Two existing inventory assertions are tracked separately and remain unchanged.

Browser coverage: 1440×1000/light and 390×844/dark; keyboard collapse/expand;
Edit Project modal and submitted zero coordinates; Project Setup save/reload;
actual roster selection, copy submission, completed progress and database rows;
modal viewport bounds and horizontal overflow; standard primary action colors.
Screenshots were visually reviewed after modal transitions completed.

Supporting checks: five edited Jinja templates parse, Python compiles,
`git diff --check` passes, static `url_for` endpoints exist and route/method pairs
remain unique. The latest Payroll navigation remains intact and renders HTTP 200.

## Failures and corrections during verification

- The first pytest run used a missing parent for its disposable basetemp; the
  parent directory was created and fixture setup rerun.
- Subscription provisioning on the intentionally small Project fixture attempted
  Head Office onboarding. The synthetic company profile is now completed before
  provisioning; no application onboarding rule was altered.
- The source roster fixture lacked its complete Work Mode contract. It is now
  validated and seeded through the canonical roster payload validator; server
  validation remains intact.
- The full suite exposed an intermittent browser navigation timeout. Waiting for
  an already matching URL did not wait for same-URL form submission. The test now
  explicitly waits for that navigation and limits browser requests to its local
  test server. The focused rerun verifies both themes and actual persistence.
- The copy response assertion was updated to the exact currently published
  redirect contract, retaining `roster_tab`, `list_month`, `month` and Site.

## Existing failures outside the changed behavior

`test_roster_list_exposes_operational_fields_with_column_manager` expects a
`roster-period-start`/`Tanggal Mulai` filter removed in the already published
Roster matrix contract. Its exact assertion is absent on `origin/dev` before this
change. It was not weakened or used to change the requested modal.

`test_static_template_references_exist_and_are_not_orphaned` reports nine existing
paths. The full path set is identical before and after this change. Its scanner
only scans `app.py`, while Attendance Bulk is rendered from its service. The other
legacy Employee/Project paths require separate inventory classification. No
template was deleted and the assertion remains visible.

# Git and operational boundary

Implementation was isolated from the user's dirty Roster/Attendance/Payroll
workspace in `.tmp-tests/project-site-ui-release`, based on current `origin/dev`.
Latest published commit `6ef93580` was fast-forward integrated before publication,
preserving its Payroll, Recruitment and Barcode changes. Only reviewed task files
are included. Original worktrees and unrelated edits remain preserved.

The user authorized push to `dev` and promotion to `main`. Git completion is
reported with verified final refs in the session. SSH access permission is not a
deployment request; no VPS mutation, service restart or live migration is part of
this checkpoint.

Next checkpoint: **P2 operator visual UAT** of both modals and Project Setup with
disposable local data, to confirm the requested presentation. Safe to perform
directly. Production deployment requires a separate explicit request and its
independent backup/gate/postflight sequence.
