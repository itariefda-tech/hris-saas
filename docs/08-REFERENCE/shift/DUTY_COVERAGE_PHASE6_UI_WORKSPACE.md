---
title: Duty Coverage Phase 6 UI Workspace
document_type: evidence
status: ACTIVE
module: shift-work-mode
concern: duty-coverage
owner: scheduling
last_verified: 2026-08-16
verified_against_commit: worktree
code_references:
  - app.py
  - services/duty_coverage.py
  - templates/dashboard/admin_rosters.html
  - templates/dashboard/_duty_coverage_workspace.html
  - templates/dashboard/admin_approvals.html
  - static/css/duty_coverage_phase6.css
  - static/js/duty_coverage_phase6.js
  - tests/test_duty_coverage_phase6_ui.py
  - tests/test_duty_coverage_phase6_playwright_e2e.py
---

# Duty Coverage — Phase 6 UI Workspace

Execution date: 2026-08-16
Implementation actor: Codex
Authorization: user instruction `lanjut phase 6`
Target tenant/database mutation: not performed
Test storage: disposable local SQLite databases

## 1. Outcome

Phase 6 adds the tenant/permission-gated operator workspace at `HR Management ->
Roster -> Penggantian`. `Penggantian` is the cross-function UI label for security,
cleaning service, operator, and other outsourced roles; the internal route remains
`duty-coverage`. The workspace is a separate Roster responsibility and does
not become a new schedule owner. Planned and emergency apply still use the Phase
4/5 backend transactions and write only replacement schedule output to canonical
`employee_rosters`.

The workspace provides three state binders, planned creation from Leave, emergency
creation from a scheduled roster, candidate search with reasons, consent capture,
before/after preview, permission/state-aware actions, audit history, visible next
action/blockers, and loading/empty/success/failure/retry states.

## 2. UI and State Contract

The binders are derived from persisted case status:

- `Perlu Ditangani`: approval, apply, emergency review, overdue, recovery, and
  apply-failure states;
- `Sedang Diproses`: draft, ready, and pre-review processing;
- `Riwayat`: applied, reviewed, closed, rejected, cancelled, and expired states.

Selected binder and case use `coverage_binder` and `coverage_case` query
parameters. The workspace declares itself the dashboard history manager so the
global dashboard back guard does not replace its local back/forward flow. Reload,
hard refresh, back, and forward re-read server state; mutation state is never kept
only in JavaScript.

The script has a `data-dc-initialized` guard. Reload creates exactly one workspace
root and one handler set. A Leave prefill opens only before a case exists and its
query parameters are removed once creation succeeds, preventing the dialog from
reopening after refresh.

## 3. Planned and Emergency Flow

Planned UI trace:

```text
approved/pending Leave CTA -> create case -> candidate search/select
-> coordinator consent -> ready -> submit -> approve/reject
-> fresh detail/reload -> atomic planned apply -> APPLIED history
```

Emergency UI trace:

```text
scheduled original roster -> emergency case -> candidate search/select preview
-> explicit consent + emergency reason -> atomic emergency apply
-> REVIEW_PENDING -> different reviewer -> REVIEWED/REVIEW_REJECTED history
```

Candidate blocker/warning messages and their corrective actions are rendered from
the server response. The UI does not infer eligibility or manufacture an apply
success. Planned apply uses the refreshed selected-candidate token returned by the
detail endpoint. Emergency selection remains a client preview until the one-shot
server transaction revalidates it.

## 4. Leave Boundary and CTA

The Leave approval endpoint still owns approval. After a successful Leave approval,
it may return `coverage_url` plus the `Perlu Pengganti` badge when the independent
feature and `duty_coverage.coordinate` permission are active. The Approval page
then offers a link to the Roster workspace with Leave/date prefill.

The CTA does not create a case automatically, block Leave approval, or mutate
Leave from Duty Coverage. Integration tests prove the Leave becomes approved while
the case count remains zero until the operator explicitly submits the create form.

## 5. Permission and Feature Behavior

- workspace/tab: independent tenant feature plus `duty_coverage.view`;
- create and candidate search: `duty_coverage.coordinate`;
- emergency mode option and apply action: `duty_coverage.emergency_apply` in
  addition to the coordinate path required to create/search;
- planned decision: `duty_coverage.approve`;
- planned apply: `duty_coverage.apply`;
- retrospective review: `duty_coverage.emergency_review`;
- cancel: `duty_coverage.cancel`.

Buttons are derived from both permission and persisted status. Server permission,
tenant/site scope, revision, freshness, and state checks remain authoritative.
Feature-off direct navigation returns an explanatory panel and loads no workspace
script or mutation UI.

## 6. In-App Notification Safety

Phase 6 UI mutations opt into best-effort in-app delivery with
`X-Duty-Coverage-UI: phase6`. Existing API consumers without that marker preserve
the Phase 3–5 contract and do not gain an unexpected notification side effect.
The marker is not an authorization control; all normal permission and tenant guards
run first.

Delivery happens only after the domain transaction commits. Original/replacement
employees and relevant active tenant approvers receive the existing platform
notification records. Exact idempotent replay skips duplicate delivery. Recipient
lookup or individual delivery failure is caught and returned as
`notification_delivery`; it cannot roll back, falsify, or replace the committed
apply/review result. The UI reports partial delivery failure separately from the
successful domain outcome.

## 7. Responsive and Accessibility Evidence

Browser tests exercise desktop and 390px mobile layouts, light and dark theme,
zero document-level horizontal overflow, unique DOM ids, labelled navigation,
status live regions, native modal focus containment, keyboard Escape, disabled
blocked candidate actions, and a single initialized workspace after reload.

Playwright generates and size-validates planned mobile/dark and emergency
review-pending screenshots in disposable pytest storage. No screenshot is treated
as a substitute for persisted database/API assertions.

## 8. Automated Verification

Focused Phase 6 integration tests cover feature/permission gating, presentable case
projection, Leave CTA ownership, committed apply under simulated notification
failure, and database persistence.

Browser E2E covers a complete planned flow, complete emergency apply followed by a
different reviewer, reload, back/forward, theme, mobile overflow, keyboard/focus,
notification creation, and persisted canonical roster results.

Final local evidence:

```text
Duty Coverage Phase 1–6 non-browser gate: 28 PASS, 0 FAIL, 0 SKIP
Phase 6 planned browser flow:              1 PASS, 0 FAIL, 0 SKIP
Phase 6 emergency/reviewer browser flow:   1 PASS, 0 FAIL, 0 SKIP
Approval/Leave/Rotation dependency gate:  45 PASS, 0 FAIL, 0 SKIP in 387.22s
Legacy workforce baseline diagnostic:     14 PASS, 2 FAIL, stopped after 2
```

Interim browser runs exposed no runtime/domain failure. Two strict Playwright
locators were ambiguous after the status correctly appeared in both the binder
list and detail header; selectors were narrowed to the detail header and rerun
green. Earlier implementation checks also caught a post-commit notification-wrapper
signature mismatch before the final clean non-browser gate; the signature was
corrected and the Phase 3 protected-owner regression reran green.

The two legacy workforce-baseline failures are explained pre-existing fixture
drift, not a Phase 6 runtime regression. Both tests call
`_upsert_employee_roster()` with `work_mode='MOBILE'` and without the required
versioned Work Mode snapshot. The canonical database trigger introduced by
commit `77b4a09` accepts only `ONSITE`, `CLIENT_VISIT`, or `REMOTE` on published
rosters and correctly raises `work_mode_publish_contract_invalid`. Neither the
trigger, helper, nor those baseline fixtures is changed in Phase 6; the focused
Roster/Attendance/Rotation dependency gate remains green. The obsolete fixtures
must be migrated under the Work Mode test-maintenance concern instead of weakening
the canonical publish constraint here.

Python compilation, JavaScript syntax checking, `git diff --check`, and four Jinja
template-integrity tests pass. The
repository docs validator retains the known five legacy Employee Import metadata
findings described by earlier evidence; no Duty Coverage Phase 6 metadata, link,
authority, or stale-reference finding remains.

## 8.1 Tenant 19 UI Rollout Correction

The first tenant 19 manual check correctly exposed an operational wiring gap. The
tenant entitlement `independent_feature_duty_coverage` had not been
persisted, and all four development launchers loaded only the Employee Import
global flag from `.env`. Consequently both halves of the fail-closed feature gate
were false even though the template and permissions were correct.

The tenant 19 entitlement is now enabled, the local development global switch is
enabled, and Mac/Windows `run-dev` plus `run-flask` launchers load
`DUTY_COVERAGE_ENABLED`. After a real server restart, authenticated
HTTP checks on ports 5000 and 3000 returned status 200 with the tab and workspace
visible. A live Chromium check as tenant 19 opened Daftar Roster, clicked
`Penggantian`, reached `roster_tab=duty-coverage`, and rendered `Koordinasi
Penggantian`. The launcher regression and focused Phase 6 UI suite pass 4/4.

## 8.2 Work Schedule Navigation Refinement

The standalone `Daftar Roster` child tab is removed. `Create / Update` is now the
first child tab and owns, in accessible DOM and visual order: the daily roster
form, list filters, then the persisted roster table. Legacy `roster_tab=list`
links remain compatible by rendering the same combined workspace, while new
default and post-save navigation use `roster_tab=daily`.

The child label `Bulk Employee Shift` is shortened to `Bulk Shift`. The global UI
label for Duty Coverage is `Penggantian`, while the internal route remains
`duty-coverage`. Its workspace explains that the term covers security, cleaning
service, operators, and other outsourced functions. Live Chromium verification
as tenant 19 confirms the tab order, form/filter/list order, unchanged route, and
the cross-function explanation. The focused Roster/Rotation/Bulk/template gate is
20 PASS, 0 FAIL, 0 SKIP.

## 9. Residual Boundary

- Phase 6 tests use disposable databases. The subsequent rollout correction
  explicitly changed only tenant 19's independent feature setting; it did not
  create or mutate Employee, Roster, Leave, Attendance, or Duty Coverage cases.
- Safe recovery and downstream blockers were subsequently completed in Phase 7;
  see `DUTY_COVERAGE_PHASE7_DOWNSTREAM_RECOVERY.md`. The emergency browser test
  now extends the original Phase 6 review proof through recovery and persisted
  `CLOSED` reload state.
- Abuse metrics, durable retry/outbox worker, and operational alert escalation
  remain Phase 8; Phase 6 delivery is best-effort in-app with explicit failure
  visibility.
- PostgreSQL, hosted browser behavior, and external rollout remain unproven.
- Rest/hour/consecutive-day/certification/position policies remain explicit
  `not_evaluated` until canonical owners exist.
