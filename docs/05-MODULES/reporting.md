---
title: Reporting
document_type: canonical
status: ACTIVE
module: reporting
owner: reporting
last_verified: 2026-09-28
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/ADVANCED_REPORTING.md
  - docs/90-ARCHIVE/legacy-documentation/Roadmap_advance-reporting.md
code_references:
  - app.py
  - tests/test_report_export_portal_ds6.py
  - project_workspace/queries.py
  - tests/test_project_workspace_audit_completion.py
---

# Reporting

Reporting owns read-only projections, filters, exports, templates, and schedules. It does not own Employee, Assignment, Attendance, or Payroll facts; every report must use the current canonical domain source and tenant/permission scope.

Status is `PARTIAL` because reporting routes/tables/tests exist while full parity across evolving downstream contracts is not globally proven.

## Project reporting contract

Project Overview is the live operational summary for the current calendar date in
the Site timezone (fallback Asia/Jakarta). Historical date filters belong to the
separate Reports page, not to cards labelled "hari ini". Reports shows Attendance
for the displayed range (maximum 31 days), effective Workforce at its end date,
and Work Time/Payroll for the explicitly selected month. Reports does not grant
additional domain permissions; Attendance export requires both report and
Attendance access.

Project Attendance lists use 100-row pages with total, row range, navigation,
and a fixed maximum event ID carried across links. Event IDs are ordered descending.
New events above that cutoff are excluded until filters are reapplied; this is
not an immutable database snapshot and existing records still follow canonical
corrections. Tenant, Site, and dates are checked independently of the cutoff.

CSV export keeps the existing 5,000-row per-file ceiling. An unqualified export
above the ceiling fails explicitly with HTTP 400 and a Reports link, never a
successful silently truncated CSV. Reports/Attendance provide numbered parts.
All parts are required for the complete result; part > 1 requires the shared ID
cutoff. Filename, CSV title, HTTP metadata, and export audit record identify part,
total, row count, and cutoff. Event ID supports reconciliation across parts.
CSV formula protection remains active. GET reporting does not mutate source facts.

Overview query failures render unavailable (—), not zero or a healthy empty state.
Independent metrics remain visible, failed alerts cannot report "all clear",
and a retry link reloads the read model. Logs contain fixed metric codes and
exception types only, without SQL, employee details, or raw exception messages.


## Shared Features navigation

The application sidebar groups Bulk Operations, Calendar, and Reports under Features,
in that order. Each child retains its existing role, permission, and menu-visibility
checks. Features is hidden when no child is accessible. Its default destination is
Bulk Operations, then Calendar, then Reports according to access.

A first normal click opens the submenu and navigates to the default child. While
Features is active, clicking its parent closes the submenu without navigation; the
next click reopens it while keeping the current child page. Collapsed desktop and
mobile rails expose child icons only while the submenu is open. Direct page loads
and reloads open the active Features group. Modified clicks retain normal link behavior.
This is navigation grouping only; it creates no new domain owner or persistence path.
