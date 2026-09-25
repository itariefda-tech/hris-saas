---
title: Bulk Operations Workspace Batch 1 Verification
document_type: evidence
status: COMPLETE
module: cross-domain-operations
concern: bulk-operations-workspace
verified_at: 2026-09-26
verified_against_commit: worktree
---

# Bulk Operations Workspace — Batch 1 Verification

Phases 1–3 are implemented locally for the bounded Employee operation
`employee.uniform.update`. This evidence does not approve deployment and does not claim
availability for Assignment, Position, Employment, or Roster bulk writers.

## Proven implementation

- Guarded shell and six frozen endpoints under `/dashboard/admin/bulk-operations`.
- Employee Directory filter/pagination reuse with safe row projection and tenant scope.
- Signed actor/tenant/filter/ordered-ID selection with 30-minute expiry and 1,000-row cap.
- Memory-only grid staging, dirty-cell summary, Enter/Tab navigation, multi-cell paste,
  fill-down, discard, pagination, filter invalidation, and unload warning.
- Preview outcomes and permitted before/after diffs without Employee domain writes.
- Atomic apply through `AdditionalInfoService`, 5,000-cell cap, full-profile merge,
  fingerprint conflict detection, idempotent receipt, and sanitized audit.
- Additive orchestration schema. Existing `employee_bulk_batches` was not repurposed.

## Automated verification

Service/API/static command:

```text
PYTHONPATH=. .venv/bin/pytest -q tests/test_bulk_operations_workspace_batch1.py -k 'not browser_stages' -vv
```

Result: **3 PASS, 0 FAIL, 0 SKIP, 1 DESELECTED** for service/API,
tenant/role isolation, explicit/all-filtered selection, unknown-field rejection,
preview non-mutation, explicit clear, full-profile preservation, exact audit projection,
stale conflict, idempotent replay, second-row audit-failure rollback, List Employee
filter handoff, and memory-only frontend contract.

Chromium command:

```text
PYTHONPATH=. .venv/bin/pytest -q \
  tests/test_bulk_operations_workspace_batch1.py::test_batch1_browser_stages_previews_applies_and_reloads -vv
```

Result: **1 PASS, 0 FAIL, 0 SKIP**. Chromium proved edit remains staged, Enter navigation,
VALID preview, atomic apply, canonical reload, persisted value, and zero page errors.
The first browser run exposed a DOM `change`/`blur` rerender race; the cell-state update
was narrowed to the affected row and the rerun passed.

Employee Import compatibility commands:

```text
PYTHONPATH=. .venv/bin/pytest -q \
  tests/test_employee_import_phase3_template_generator.py::test_phase3_golden_contract_round_trips_through_phase2_parser \
  tests/test_employee_import_phase5_core_batch_commit.py::test_phase5_http_commit_is_atomic_draft_reload_safe_and_side_effect_free -vv
```

Result: **2 PASS, 0 FAIL, 0 SKIP**. Existing Employee bulk preview/service regression
also produced **4 PASS**, and two current Add On service/API cases produced **2 PASS**.
One legacy Phase 9 UI assertion failed because it expects the superseded
`data-employee-tab` detail binder; the same failure was reproduced unchanged at baseline
commit `1eff787`, whose current Employee Detail renders the shared
`data-employee-create-parent-tab` binder. It is a pre-existing stale-test mismatch and
not a Batch 1 regression.

Syntax/static checks:

```text
.venv/bin/python -m py_compile app.py services/employee/bulk_operations_workspace.py
node --check static/js/bulk_operations_workspace.js
git diff --check
```

These checks passed. The additive migration was applied twice to a disposable SQLite
database; all three workspace tables existed and `PRAGMA foreign_key_check` returned no
rows. All database mutation tests used a `tmp_path` SQLite database.

## Boundaries

The initial workspace denies Supervisor and other scoped roles until a pre-pagination
Employee/Site scope resolver is proven. Manual HR operator UAT and deployment remain
separate gates. Batch 2 is the next planned implementation scope.
