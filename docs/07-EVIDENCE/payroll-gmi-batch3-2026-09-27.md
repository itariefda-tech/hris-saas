---
title: GMI Payroll Batch 3 Diagnostic Matrix and Reference Checkpoint
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-09-27
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/payroll_matrix.py
  - services/payroll_readiness.py
  - templates/dashboard/_payroll_matrix.html
  - static/js/payroll_matrix.js
  - scripts/payroll/batch3_reference.py
  - tests/test_payroll_batch3.py
  - tests/test_payroll_batch3_browser.py
  - tests/test_payroll_batch3_reference.py
---

# Batch 3 — verified engineering checkpoint

User authorized recording the four outstanding gates and continuing Batch 3.
Baseline `b8c656a`; existing direction-decision documentation changes were preserved.
Scope: read-only readiness Matrix, G1 blueprint, H draft with all 27 proposed registry
components mapped, independent synthetic arithmetic references and operator answer sheet.
This is not full G1/H/I acceptance or statutory/workbook reconciliation completion.

## Delivered

- Matrix GET shares existing Payroll read permission/module/tier/tenant guards.
  Query-only transaction, 25 candidate cursor window, canonical dated Site filter,
  name/ID search; historical Employee is not excluded by current active status.
  Mixed-scope histories cannot leak partial Employee readiness.
- Simple/Detailed displays diagnostic statuses and reasons, source revision trace,
  permission-filtered Employee/Finance detail links and period-scoped Work Time links.
  Page-local status filter, loading/empty/error/retry, stale-input clearing and URL
  filter reload. No payroll amount is fabricated or calculation action introduced.
- Existing Payroll list/detail continues exposing existing persisted snapshots;
  a new G2 component calculation Matrix/run summary/variance is not claimed.
- Ten formula families and mapping for all 27 proposed components, plus ten business
  reconciliation cases and ten synthetic reference examples, in the existing roadmap.
- Four operator gates are explicitly unanswered: production formula, statutory
  tax/BPJS validation, real net-pay reconciliation, migration/production activation.
  Actual approver accounts and deployment authorization cannot be invented.

## Verification

All DB mutations used repository tests' isolated `tmp_path` SQLite fixtures. Browser
used local Werkzeug with synthetic users and existing disposable Payroll fixtures.
No operational DB, workbook, real Employee records or external service was mutated.

Initial collection: **2 ERRORS**, before tests ran. Root cause: Mac `.venv` uses
Python 3.9; Batch 2 component/readiness annotations evaluated `bool | None` at import.
Added postponed annotation evaluation in these two modules, consistent with existing
app usage. No permission, business behavior or test assertions were weakened.

- Focused Matrix + Batch 2 rerun: **8 PASS, 0 FAIL, 0 SKIP** (74.99s).
- Initial Matrix browser: **1 PASS, 0 FAIL, 0 SKIP** (44.72s).
- Reference cases and negative inputs: **14 PASS, 0 FAIL, 0 SKIP** (0.37s).
- Combined regression:
  `.venv/bin/python -m pytest tests/test_payroll_batch3.py tests/test_payroll_batch3_reference.py tests/test_payroll_batch3_browser.py tests/test_payroll_batch1_browser.py tests/test_payroll_batch1_safety.py tests/test_payroll_batch2.py tests/test_payroll_compensation_batch2.py tests/test_payroll_source_ds5.py -q`
  **46 PASS, 0 FAIL, 0 SKIP** (176.91s).
- Final changed-scope rerun after bounded integer validation, Employee/Finance links,
  period links, reload restoration and stronger browser assertions:
  `.venv/bin/python -m pytest tests/test_payroll_batch3.py tests/test_payroll_batch3_browser.py -q`
  **4 PASS, 0 FAIL, 0 SKIP** (50.60s).
- Standalone reference script: **10 PASS**; explicitly synthetic only. Counts overlap
  pytest cases and are not added as distinct tests.
- Python AST: **8 files PASS**. JavaScript syntax and `git diff --check`: PASS.
- Changed Payroll documentation governance: **0 violations**. Global validator:
  **14 existing violations**, all affected files verified byte-identical to HEAD.
  These unrelated issues were not changed; global validation is not claimed green.

Proven: tenant/Site/query validation, read-only/redaction, bounded pagination through
omitted mixed-scope candidates, permission denial, browser Simple/Detailed trace,
empty status filter, simulated HTTP 503 and retry, changed-source re-evaluation,
desktop/mobile panel width, light theme visibility, reload and no browser JS errors.
Existing compensation migration/concurrency, source locks, Payroll adjustment,
approval and persisted snapshot regressions passed. No UI claim for G2 is made.

## Remaining acceptance

Full G1 requires deeper Employee/period context through all owning workspaces and
remaining roadmap UI acceptance. H formulas remain draft: denominator/rounding,
release metadata, target statutory year/program and recognition must be resolved.
I cases have no accepted Workbook/Normalized/Statutory numeric comparison yet;
synthetic reference examples do not mark them MATCH. Formula Gate remains BLOCKED,
full accepted phases remain 1/15. Production formula, real net calculation, live
migration and deployment remain unavailable/unapproved.

P1 next action: operator completes the
[answer sheet](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-3--operator-answer-sheet-and-implementation-boundary)
with synthetic examples and approved source references. Safe to review locally;
production activation requires separate explicit authorization and acceptance gates.
