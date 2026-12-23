---
title: Client Dashboard v2 Rebuild
document_type: execution
status: ACTIVE
module: client-portal
concern: client-dashboard-overtime-review
last_verified: 2026-12-18
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - templates/dashboard/client.html
  - static/js/client_dashboard.js
  - static/css/client_dashboard.css
  - tests/test_overtime_engine_ds4.py
  - tests/test_client_dashboard_overtime_browser.py
---

# Client Dashboard v2 Rebuild

## Scope

`/dashboard/client` now uses a new project-centric UI shell. The shell is isolated
in `templates/dashboard/client.html`, `static/css/client_dashboard.css`, and
`static/js/client_dashboard.js`, with an explicit `data-client-dashboard-contract="v2"`
marker for external/Figma skin injection.

The primary workspace is deliberately limited to the Client's selected canonical
`sites.id`:

- Overview: project HR snapshot and pending-work attention state.
- Employee: project directory, profile, and existing Client employee actions.
- Attendance: current attendance, date-range preview, and CSV export.
- Work Time: canonical Overtime approval inbox, latest approved-request history, and
  Employee Capability policy.
- Settings: Client users and account security.

## Authority and boundaries

- Client Site selection remains sourced from `client_user_sites`; `users.site_id` is
  compatibility metadata only.
- Timesheet and Overtime reads, detail, period transitions, and Overtime decisions
  are guarded by the selected mapped Site context.
- Overtime approval uses `/api/overtime/requests` and
  `/api/overtime/requests/<id>/<action>`. The dashboard does not add a Client-side
  Overtime create flow because the canonical create endpoint is not authorized for
  Client roles and requires an approved/locked Timesheet.
- Approval Routing remains authoritative when active; direct approval returns the
  existing `approval_routing_required` response. The API's `allowed_actions` projection
  also marks active routing so the Client UI explains where the decision must happen.
- The history card reads the latest approved rows from the canonical request endpoint;
  it stores no second history. Overtime calculation remains employee-pay/Payroll-owned;
  current Client Billing does not apply an Overtime invoice tariff.
- Patrol and Payroll cards deep-link to their canonical workspaces and do not copy
  or create a second operational data owner inside the Client dashboard.

## External pattern references

The interaction model follows established enterprise patterns: an action-oriented
home page with Needs Attention/quick links, a dedicated approval inbox with
filterable cards or rows, and a manager dashboard with configurable operational
widgets. References used during the rebuild:

- SAP SuccessFactors Home Page: <https://help.sap.com/docs/successfactors-platform/managing-sap-successfactors-user-experience/sap-successfactors-home-page>
- SAP SuccessFactors workflow approvals: <https://learning.sap.com/courses/sap-successfactors-employee-central-core-academy/configuring-workflows-during-implementation_a0840dea-10fb-4626-bd53-7c3795cbf3b8>
- Workday Hubs experience guide: <https://www.workday.com/content/dam/web/en-us/documents/datasheets/guide-to-the-hubs-experience.pdf>
- Zoho People welcome guide: <https://www.zoho.com/people/welcome-guide.html>
- UKG Overtime Manager: <https://communityfiles.ukg.com/support/KOL/OnlineHelp-WorkforceDimensions/en-us/Content/Timekeeping/Overtime-manager.htm>

## Verification evidence

- `python -m py_compile app.py` — PASS.
- `node --check static/js/client_dashboard.js` — PASS.
- `git diff --check` — PASS.
- Focused Client suite (`test_client_subscription_portal.py`,
  `test_organization_domain_routing.py`, `test_admin_attendance_policy_labels.py`,
  `test_report_export_portal_ds6.py`) — **36 passed**.
- A wider legacy/baseline selection also ran: **162 passed, 15 failed**. The 15
  failures were in unrelated admin Policy, Roster, Site, Payroll, and experience
  profile marker coverage; they were not changed by this dashboard rebuild. One
  Client JS source-marker failure was corrected and is included in the focused
  36-test rerun.

## Remaining gate

Manual browser verification is still required for desktop/mobile visual fidelity,
real Client approval data, active Approval Routing, and external skin injection.
This record does not claim production deployment or production acceptance.

## UAT follow-up: mobile-first navy skin

The post-UAT refinement aligns the Client shell with DSBEV1 and the GMI website:
`#061e43` / `#09285c` navy tokens, a full-width mobile footer dock, and a 42px
footer-nav icon target. Sticky shell positioning was removed so pages scroll as
normal document flow; safe-area and bottom content padding protect the last card
from being hidden behind the footer. The mobile spacing contract is now explicit:
14px shell/page rhythm, 16px card padding, 12px card-internal gap, and 10px KPI
tile gap. Focused Client regression remains green after the refinement.

## Overtime review/history continuation — 2026-12-18

The Work Time panel now explains the PIC-instruction → request → authorization →
tenant Overtime calculation flow, labels hours versus duty replacement/reinforcement,
requires a rejection reason, shows when Approval Routing owns the decision, and
includes a separate read-only card for the latest eight approved requests. Employee
display names and numbers are resolved from tenant-scoped Employee rows. The inbox and
history still read `overtime_requests`; no Client-side request table or invoice amount
was introduced.

Verification after the continuation:

- Focused API/domain/downstream and Client browser suite — **51 passed** across
  `test_overtime_engine_ds4.py`, `test_approval_routing_phase7_overtime.py`,
  `test_canonical_timesheet_ds3.py`, `test_payroll_source_ds5.py`,
  `test_admin_timesheet_overtime_ui.py`, `test_organization_domain_routing.py`,
  `test_client_subscription_portal.py`, and
  `test_client_dashboard_overtime_browser.py`.
- Python compilation, JavaScript syntax, Jinja parsing, and `git diff --check` passed.
- The first mobile browser run exposed an intrinsic-width overflow in the Overtime
  approval grid. Its narrow-screen track now uses `minmax(0, 1fr)` with shrinkable
  children; the final desktop/mobile browser run passed without horizontal page overflow.
- Repository-wide `tests/test_validate_docs.py` still reports 38 findings in unrelated
  existing documents; the modified Overtime module document and Client Dashboard roadmap
  have no validator findings.
- Manual desktop/mobile browser UAT is still required. Client Billing does not yet add
  approved Overtime to a customer invoice; a separate tariff/contract rule is needed.

## Card spacing and desktop/mobile parity — 2026-12-23

Desktop and mobile views in `static/css/client_dashboard.css` now share unified
card-rhythm tokens (`--client-card-gap`, `--client-card-padding`,
`--client-card-inner-gap`) across `.client-page`, `.work-panel`, `.content-grid`,
`.client-kpi-grid`, and `.surface-card`:

- Desktop (`> 780px`): uniform `16px` gap between all cards and grids vertically and
  horizontally (resolving `0px`/`2px` touching cards across Employee, Attendance,
  Work Time, and Settings), `20px` card padding, `14px` internal card gap, and hiding
  the mobile-only `.client-kpi-marquee` duplicate grid clone.
- Mobile (`<= 780px`): uniform `14px` gap between all cards and grids (removing the
  extra `2px` offset on `#overtimeHistory`), `16px` card padding, `12px` internal card
  gap, and `10px` KPI tile gap; `static/js/client_dashboard.js` mirrors live KPI counts
  onto the mobile marquee clone without duplicating DOM IDs.
