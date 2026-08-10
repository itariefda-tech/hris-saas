---
title: Documentation Governance Completion Report
document_type: evidence
status: HISTORICAL
module: documentation-governance
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references:
  - scripts/documentation_audit_inventory.py
  - scripts/reorganize_documentation.py
  - scripts/validate_docs.py
  - tests/test_validate_docs.py
---

# Documentation Governance Completion Report

## A. Audit summary

The pre-change inventory contains exactly 230 tracked Markdown files at commit `92ddc03`:

- 18 canonical candidates;
- 23 execution documents;
- 52 evidence documents;
- 13 decision documents/discussions;
- 66 references;
- 58 existing archive documents;
- 0 delete-candidates.

The governed final tree contains 264 Markdown files including the three root entry points:

- 16 canonical documents: four repository-level authorities and 12 module authorities;
- 3 execution documents: one index and two unique active concerns;
- 36 evidence documents;
- 5 accepted ADRs;
- 30 references;
- 171 archive documents;
- 0 deleted documents.

## B. Critical findings and resolutions

- Multiple root/workforce phase documents competed as source of truth. They were consolidated into `00-CURRENT_STATE`, architecture/domain rules, module status, one module authority, and accepted ADRs.
- Completed Employee, Shift/Work Mode, SaaS, and other phase roadmaps were still shaped as active instruction. They are now archive/evidence.
- Assignment had two active trackers. Remaining future work is now one active roadmap.
- Rotation/Crew mixed completed RCR-0–RCR-5 history with the pending external pilot. The full design is archived and the active document contains only pilot work.
- Attendance/Payroll authority was repeated across roadmaps and audits. ADR-005 now fixes the canonical chain and prohibits legacy Payroll authority.
- Legacy documents relied on directory convention only. Every archive document now carries machine-readable historical/non-authority metadata and a visible warning.
- Ambiguous percentage-based readiness was replaced by controlled module status plus explicit next action and external-proof boundary.
- A path rewrite pass initially created malformed backtick references by replacing filenames as substrings. The four baseline reports were regenerated directly from `HEAD`, all malformed path patterns were removed, and validation was rerun.

See [DOCUMENTATION_DRIFT_REPORT.md](DOCUMENTATION_DRIFT_REPORT.md) for the full drift table.

## C. Changes

- Created the `00`–`08` active documentation hierarchy and `90-ARCHIVE` governance tree.
- Created 12 canonical module documents and five ADRs.
- Created two future-only active roadmaps.
- Created four pre-move audit artifacts plus this completion report.
- Updated `README.md`, `DOCS_START_HERE.md`, and `AGENTS.md` to use the short canonical reading path.
- Moved 227 tracked documents with `git mv`.
- Classified historical completion/migration/regression material as evidence.
- Archived completed roadmaps, superseded audits, old decision discussions, legacy documentation, and historical prompts.
- Added governance metadata and warnings without changing historical knowledge.
- Added inventory/reorganization tooling, a lightweight validator, and a validator regression test.
- Deleted no documentation and changed no application business logic, endpoint, schema, migration, UI, or business test.

## D. Canonical reading path

1. [Current State](../../00-CURRENT_STATE.md)
2. [Module Status](../../03-MODULE_STATUS.md)
3. One document from the [Canonical Module Index](../../05-MODULES/README.md)
4. Relevant [accepted ADR](../../04-DECISIONS/README.md)
5. One [active execution document](../../06-EXECUTION/README.md) only for that concern
6. Runtime code, schema/migration, and tests

Evidence and archive are not part of the default reading path.

## E. Validation

Commands and results:

```text
python scripts/validate_docs.py
PASS: 264 Markdown files
broken links=0
duplicate module authority=0
duplicate active roadmap=0
metadata violations=0
stale active references=0

python -m pytest --collect-only -q
PASS: 737 tests collected

python -m pytest tests/test_validate_docs.py -q
PASS: 1 passed

targeted application/documentation regression (10 files)
RESULT: 48 passed, 1 failed in 68.51s
FAILURE: tests/test_pkwt_domain.py::test_reference_workbook_is_readable
CAUSE: hard-coded /Users/ariefda/Downloads/pkwt.xlsx is absent in this Windows checkout

python -m pytest tests/test_pkwt_domain.py -q -k "not reference_workbook_is_readable"
PASS: 3 passed, 1 deselected

python -m pytest -q
INCOMPLETE: command timed out after 1204 seconds without a pytest summary
```

The targeted pass covers documentation governance, Jinja integrity, Assignment, Rotation/Crew, Timesheet, Overtime, Payroll, PKWT, and Organization. The PKWT failure is an existing non-portable external fixture dependency; it was not modified because business tests are outside this concern.

## F. Residual risk

- Full-suite status remains unproven in this run because 737 tests did not finish within 20 minutes. No assertion failure was emitted before timeout, but that is not a pass.
- The external PKWT workbook test requires owner-provided fixture data or a separately approved portability fix.
- PostgreSQL, hosted CI/deployment, external scheduler/worker registration, physical device behavior, and the Rotation/Crew external pilot remain environment-specific evidence boundaries.
- Canonical module statuses remain conservative (`PARTIAL`) until their named external or consumer gaps are closed.
- Archive content intentionally retains obsolete claims for traceability; its metadata and validator prevent it from becoming active authority.

## Recommended next step

Priority: operational verification. Run the 737-test suite in split file groups (or fix the test-runtime bottleneck under a separately approved test-infrastructure scope), provide a repository-owned PKWT fixture, and store the resulting evidence here. This is safe as a verification task; changing the PKWT test contract or business behavior requires explicit approval.
