---
title: Real GMI Payroll Batch 2 Local Evidence
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-09-26
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/payroll_components.py
  - services/payroll_readiness.py
  - tests/test_payroll_batch2.py
---

# Real GMI Payroll — Batch 2 checkpoint

> Checkpoint awal, dipertahankan untuk evidence 18 test cases dan batas saat itu.
> Status berikutnya ada pada [Batch 2 completion](payroll-gmi-batch2-completion-2026-09-26.md);
> keputusan owner dan pekerjaan saat ini mengikuti
> [roadmap aktif](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md).
> Pernyataan “belum ada jawaban owner/migration/UI” di bawah adalah historical.

Baseline dev `eb11c6c`; existing uncommitted Batch 1 work preserved. User request
“lanjut batch 2” authorizes D/E/F implementation within unresolved policy gates.
This evidence records local checks, not production acceptance or canonical policy.

Deliverables: 11 evidence-led policy decision packets in the
[active roadmap](../06-EXECUTION/active-roadmaps/real-gmi-payroll.md#batch-2--evidence-led-decision-packets-d),
27 proposed component definitions, strict metadata validation and read-only
`GET /api/payroll/readiness`. No rates, formula freeze, compensation migration,
workbook import or new persistence writer. Policy acceptance is still unresolved;
questions on POL-01/02 were submitted, with no owner answer at this checkpoint.

Verification uses disposable SQLite under `.tmp/payroll-batch2-*`, the existing
canonical Attendance/Timesheet/Overtime fixtures and the local Python venv.

- Initial focused check: `tests/test_payroll_batch2.py`: **4 PASS, 0 FAIL, 0 SKIP**.
- Final combined regression: `tests/test_payroll_batch2.py`,
  `tests/test_payroll_batch1_safety.py`, `tests/test_payroll_source_ds5.py`:
  **17 PASS, 0 FAIL, 0 SKIP** (76.58s).
- Added historical/finance/missing-source case:
  `tests/test_payroll_batch2.py::test_historical_employment_tax_conflict_and_missing_sources`:
  **1 PASS, 0 FAIL, 0 SKIP** (9.23s). Total final distinct cases: **18**.

Proven: unknown metadata cannot activate components; Bank affects only payment;
API permission and foreign Employee/tenant rejection; service Client/Site scope;
explicit date/run validation; canonical approved source checks; zero overtime
requires locked period; stale Attendance and reopened OT block; source revision
stable on identical facts and changes on salary mutation; no raw salary/Employee
email in payload; client-supplied policy acceptance cannot authorize calculation;
read-only service works under SQLite query_only with unchanged total_changes;
ended employment supports historical FINAL_PAY; PTKP disagreement is reported;
missing Bank source and incomplete requested period fail closed. Existing Batch 1
safety and DS5 source regressions remain green.

No automated Payroll test failures occurred. Python AST validation passed for the
four Batch 2 Python files and git diff --check passed. Global documentation
validation reports 14 pre-existing violations across 13 files; each affected file
was compared against HEAD and is unchanged. Scoped Payroll documentation has zero
reported violations. These unrelated metadata/duplicate-authority issues were
left outside this task; global documentation validation is not claimed green.

No browser verification is claimed for this API-only
checkpoint; no new UI was added. No real workbook rows, operational DB, production,
push or deployment were used. No migration was introduced, so migration rehearsal
is not applicable. Legacy payroll formulas are not certified for GMI by these tests.

Final D/E/F exit remains blocked: owner policy acceptance, effective compensation,
per-run eligibility, component metadata freeze, readiness UI and transactional
revalidation in future GMI calculation/approval. `DIAGNOSTIC_ONLY` is explicit;
readiness never authorizes real GMI even when individual sources are READY.
Roadmap remains 1/15 fully completed phases (6.7%). Next priority P1 is POL-01/02
acceptance to resolve B/C/E prerequisites, not automatic Batch 3 formula work.
