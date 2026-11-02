---
title: Payroll v8-04 and v8-05 local engineering checkpoint
document_type: evidence
status: ACTIVE
module: payroll
last_verified: 2026-11-02
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/payroll_setup_configuration.py
  - static/js/payroll_employee_earning.js
  - static/js/payroll_project_policy.js
  - static/js/payroll_setup_scope.js
  - templates/dashboard/_payroll_existing_profile.html
  - templates/dashboard/_payroll_design.html
  - tests/test_payroll_design_browser.py
  - tests/test_payroll_setup_configuration.py
---

# Payroll V8-04/05 — local engineering checkpoint

## Scope and result

The existing Setup Payroll form and canonical Compensation owner remain in place.
Employee scope can create or revise `EMPLOYEE_RATE` drafts for BASE, FIX_OT,
Daily, Shift, Transport, Other, THR, Less Salary, and Overtime Rate per Duty without
a private workbook extract. BASE is a separate Compensation input: it does not
modify the Saved Profile BASE used by Generate Existing. The Position BASE button
copies one full-period Site/Position rate only after an explicit click and records
the source revision/status in the Employee draft's source manifest. Ambiguous or
missing Position defaults leave BASE for manual entry. Draft submission uses the
existing Compensation route and approver lifecycle; it does not approve the rate.

Policy Project and Employee drafts now retain per-rule evidence classification,
reference and source version for Project Schedule, Corp Rate, Daily, and external
overtime. The classes are `UNRESOLVED`, `SOURCE_CONFIRMED`,
`SOURCE_RECONCILED`, `DESIGN_DEFAULT`, and `COMPLIANCE_UNVERIFIED`. Older JSON
revisions read with `UNRESOLVED` evidence defaults. Non-unresolved evidence
requires a source reference/version and an actual rule value. The revision remains
`DRAFT`; evidence classification never promotes a policy to approval.

No migration, operational data import, approval, official Payroll writer change,
or deployment was performed. BPJS and PPh21 fields remain draft review inputs and
are not bound to Generate Existing.

## Verification

- `python -m py_compile app.py services/payroll_setup_configuration.py`: PASS.
- `node --check` for the three changed Payroll JS files: PASS.
- `git diff --check`: PASS.
- `python -m pytest -q --tb=short tests/test_payroll_setup_configuration.py tests/test_payroll_design_browser.py tests/test_payroll_compensation_batch2.py`: **59 PASS, 0 FAIL, 0 SKIP** on disposable local fixtures. This includes browser save/reload, two Employees in one Position with different BASE, explicit Position template provenance, Project policy evidence save/reload, Employee policy inheritance/snapshot, and Compensation lifecycle regressions.
- `python scripts/validate_docs.py`: repository-wide gate reports 37 violations in other documentation (metadata/status/duplicate canonical entries); none names the Payroll files changed in this checkpoint. This existing repository-wide gate remains open and is outside this Payroll batch.

## Remaining acceptance boundary

No actual five-Site May rates or policy decisions were accepted here. Authorized
approvers must approve applicable Compensation revisions; the owner must review
evidence classes and policy content per Site/period. V8-06/07 still own policy/rate
binding, refreshed source snapshots and engine-to-source calculation. Source
arithmetic 86/86 is not engine UAT, and no GMI net payable or run is authorized.
