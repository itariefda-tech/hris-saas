---
title: PMR Bitung Setup Payroll checkpoint
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-10-04
verified_against_commit: worktree
supersedes: []
code_references:
  - services/payroll_setup.py
  - scripts/payroll/import_pmr_setup.py
  - tests/test_payroll_setup.py
  - tests/test_payroll_design_browser.py
---

# PMR Bitung Setup Payroll

Owner requested replacement of the former design page with Setup Payroll, left-aligned
field labels, real PMR Bitung workbook setup inputs and an unprepared alert for other
Projects. This checkpoint supersedes the prior UI direction in the same GMI roadmap.

## Source scope

Read-only inspection of the supplied workbook located PMR BITUNG in Timesheet and
48 month/Position rates in Lookup: 12 months and CHIEF/DANRU/SECWAN/SO. Only 7 tariff
components and source Schedule were extracted into ignored private local storage.
Canonical Site metadata was inspected read-only and explicitly bound to that extract.
No personal identities, bank accounts, tax IDs, attendance records or employee net-pay
rows were copied. No rates or private extract are committed to this evidence.

REPORT!D3 indicates 16 April–15 May 2026; Timesheet!N6/AB6 indicate 16 December 2024
through 15 January 2025. Lookup has month labels without an effective year. The UI
retains source notes and requires an explicit setup period; this is not approval to
apply historical source tariffs to a new period.

## Implemented behavior and boundary

- Setup Payroll loads exact tenant/Site-bound PMR source via guarded GET/POST setup API.
- Source blanks remain null/empty. Required setup values must be entered explicitly.
- Other Projects have a server-rendered alert and unavailable setup form; their
  existing Payroll flows retain the prior canonical Project scope contract.
- Setup validation never calculates employee net, statutory or official Payroll.
- Browser drafts are isolated by account, tenant, Site, period, Position and source
  fingerprint. Existing draft keys/presets are not promoted into real setup inputs.
- Effective-date/compensation approval, server configuration, statutory and run/review
  remain separate roadmap work. No operational DB migration or production deployment.

## Verification

Initial source extraction rejected an empty tariff. Corrected extraction preserves
null instead of inferring zero. The final local extract contains all 48 tariff rows.

Initial browser verification failed because the rewritten partial omitted the script
include. Restored the script wiring; focused browser rerun passed. A blueprint app
context reference was also corrected to current_app before the completed rerun.

Completed verification runs:

- Backend service/API/authority regression: **63 PASS, 0 FAIL, 0 SKIP** across
  test_payroll_setup, test_payroll_design, test_payroll_batch1_safety and
  test_payroll_source_ds5.
- Final source/setup rerun, including six additional corrupted-source/binding cases:
  **17 PASS, 0 FAIL, 0 SKIP**. These replace the earlier 11 setup tests in the
  63-test group, giving 69 distinct backend cases at the final checkpoint.
- Final scope/workspace/browser/template/docs suite: **45 PASS, 2 FAIL, 0 SKIP**.
  Payroll functions, Project guards, existing profile/Generate/cutoff/Records/CSV,
  Setup source/review/save/reload/retry and multi-Position isolation passed.
  The failures are pre-existing repository governance conditions described below.
- Attendance/Payroll integration, existing cutoff and GMI readiness downstream:
  **32 PASS, 0 FAIL, 0 SKIP**.
- Final focused Setup browser rerun: **1 PASS, 0 FAIL, 0 SKIP** after source validation
  and multi-Position storage changes. This repeats the browser case in the 45-pass
  suite and is not an additional distinct case.

Distinct completed cases: **146 PASS, 2 explained pre-existing FAIL, 0 SKIP**.
Every mutation test used disposable fixtures and test databases on D:. No real
employee Payroll record or profile was generated/changed by this checkpoint.

Repository-wide failures and baseline proof:

1. test_validate_docs: 23 existing metadata/module-authority violations outside
   Payroll, primarily Android, Employee Capability and historical evidence.
2. test_static_template_references_exist_and_are_not_orphaned: 11 existing static
   orphan detections in Roster, Attendance, Employee and Project header templates.

Read-only comparison using HEAD content for affected app/templates/docs reproduced
exactly the same sets: **23 documentation violations and 11 orphan detections**.
No violation/detection was introduced by Setup Payroll. Unrelated documents/templates
were not altered and assertions were not weakened. The overall repository gate is
therefore not green; all in-scope Payroll verification is green.

Additional checks: source reconciliation matched all 48 month/Position rows and all
tariff values/nulls against the supplied workbook; private extraction is ignored by
Git. Python compilation, JavaScript syntax and git diff --check passed. Synthetic
desktop/mobile screenshots were visually inspected in dark/light themes, with no
page overflow and left-aligned field labels. Source-year/effective-date business
acceptance, actual operator UAT and deployment remain separate.
