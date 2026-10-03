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

Current implementation sequence is the
[six-stage owner map in the GMI roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#mulai-di-sini--peta-pemasangan-payroll-gmi).
This file is dated verification evidence, not another roadmap or a request to repeat
completed Batch 3 work. The later P0 checkpoint is linked from that map.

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

## Follow-up G1 contextual navigation and stored snapshot checkpoint

Baseline `f88a06b`. User authorized the next Batch 3 checkpoint. This follow-up closes
local G1 contextual navigation/snapshot delivery; it does not close H/I or full Phase G
(which includes G2 in Batch 4).

Changes:

- Parent tabs Readiness / Records / Setup separate diagnostic filters, persisted
  records and create/configuration controls; keyboard navigation and URL restoration.
- Position filtering uses dated Assignment joined to same-tenant Position. No inferred
  current Employee position, Pay Group owner or parallel selector identity is introduced.
- Separate read-only snapshot projection exposes stored gross/net, record identity,
  status, official source and engine version for exact Employee/earning interval,
  REGULAR queries only. Tenant and stored Client/Site restrictions apply. Current
  profile changes do not recalculate these amounts. No synthetic zero for missing rows.
- Work Time consumes canonical Employee/period filters in SQL before list limits;
  switching Timesheet/Overtime preserves these query fields.
- Assignment accepts Employee plus explicit date-range filters before pagination,
  retaining them on filter submit/reload. Reset clears context. Its Create form remains
  independent. Existing tenant/Client/Site guards remain; these inputs only narrow reads.

Verification uses the same disposable synthetic DB fixtures as the earlier checkpoint.
Initial targeted run: **5 PASS, 1 FAIL, 0 SKIP** (82.63s). The browser test assumed
its first summary was Technical Trace; the new snapshot summary precedes it. Selector
now targets the explicit Technical Trace label; the assertion still requires a visible
source revision. No application assertion or permission control was weakened.

Rerun Matrix domain/API plus browser: **5 PASS, 0 FAIL, 0 SKIP** (68.67s).
Additional Position/cursor query test: **1 PASS, 0 FAIL, 0 SKIP** (2.70s).
Final browser rerun including Timesheet-to-Overtime context retention:
**1 PASS, 0 FAIL, 0 SKIP** (40.42s). Counts overlap and are not summed as unique cases.
Browser navigated real local source pages/API, verified Employee filtering and Assignment
reload, expanded persisted snapshots, and exercised tabs with keyboard controls.
Python AST, JS syntax and scoped documentation validation pass. Global documentation
still has the 14 pre-existing violations recorded above.

Full Batch 3 remains conditional on operator answers and acceptance of H/I:
production formula, target-year statutory validation, component reconciliation and
real net-pay evidence are not supplied by these read-only UI checks. Live migration
and activation are separate, unapproved operations. No real data was used or mutated.

Final dependency regression:
`.venv/bin/python -m pytest tests/test_canonical_timesheet_ds3.py tests/test_assignment_ui_phase_d.py tests/test_payroll_batch2.py tests/test_payroll_source_ds5.py -q`
→ **38 PASS, 0 FAIL, 0 SKIP** (270.69s). This covers Timesheet lifecycle/authority,
Assignment UI/domain regressions, Batch 2 source gates and downstream Payroll source
locks. All scoped failures explained above have a passing rerun. No migration or
new write endpoint was introduced by this follow-up.
