---
title: GMI Payroll Prompt Execution Checkpoint
document_type: evidence
status: HISTORICAL
module: payroll
owner: payroll
last_verified: 2026-10-22
verified_against_commit: worktree
supersedes: []
code_references:
  - services/payroll_gmi_source_mapping.py
  - tests/test_payroll_gmi_source_mapping.py
  - services/payroll_gmi_policy.py
  - migrations/20261022_payroll_gmi_reference_snapshots.sql
  - tests/test_payroll_gmi_policy.py
  - services/payroll_setup.py
  - tests/test_payroll_setup_identity.py
  - tests/test_payroll_setup.py
  - templates/dashboard/admin_payroll.html
  - services/payroll_readiness.py
  - services/payroll_setup_configuration.py
  - scripts/payroll/gmi_p0_reference.py
---

# GMI Payroll Prompt Execution Checkpoint — 22 October 2026

This is an implementation checkpoint for the user-provided GMI prompt and
blueprint, not a new canonical Payroll design or acceptance of open Finance
policy. The repository remains the authority for active behavior. The prompt
requested workbook name `blueprint_modul-setup_payroll-updated.md`; that file was
not supplied. The supplied `blueprint_finalisasi_modul_payroll_engine_hris_saas.md`
was used as the blueprint input and is now stored under `docs/06-EXECUTION/`.
The audit and legacy workbooks are stored under
`docs/08-REFERENCE/attendance-payroll/sources/`; their source copies were verified
by matching SHA-256 before the blueprint copy received repository metadata. The
legacy workbook contents were not edited.

## Batch 1 — Gap map

| Area | Status | Evidence and impact | Recommendation / change scope |
|---|---|---|---|
| Existing canonical Payroll/time authority | MATCH | [ADR-005](../04-DECISIONS/ADR-005-attendance-payroll-authority.md), `services/payroll_readiness.py`, and existing Payroll APIs require canonical Attendance → approved/locked Timesheet → approved/locked Overtime. | Preserve this chain. Do not make workbook attendance or legacy rows authoritative. |
| Five-Site GMI setup | PARTIAL | Owner clarified the five samples are canonical Sites in tenant GMI. The original extractor/source loader were PMR-specific; runtime source loading now binds by tenant + `sites.id` and treats workbook project name as provenance. | Prepare a reviewed private source extract per Site, then configure the effective period through existing Setup/Compensation owners. No source project label selects a Site. |
| Employee-specific compensation | MATCH | Payroll canonical contract and immutable Compensation employee-rate links already keep rates employee-specific; Position is context. | Reuse Compensation; do not add a second rate owner. |
| Duplicate source headers and Papertech source treatment | PARTIAL → source mapping implemented | The reference workbook identifies D/K Title, U/AJ Total, and AG/AH Kesehatan 1 by position. Prior component references did not provide a runtime source-column mapper. | Added read-only `gmi.source-columns.v1`; it records source label/sheet/column/header and maps Papertech Less Salary to `LEMBUR_EKSTERNAL`, employer health to employer contribution, and employee health to deduction. This does not calculate or persist Payroll. |
| PMR Bitung Corp Rate / Project Schedule | GAP in runtime | The provided prompt confirms `(Basic Salary + FIX OT) / Project Schedule`, with FIX OT included and Employee Schedule kept separate. Current diagnostic/setup flow does not calculate this formula. | Implement only as a versioned, effective-dated, Site policy with exact decimal inputs; add separate fixtures and source reconciliation before use. |
| Papertech Daily and external overtime | PARTIAL | Existing P0 reference keeps proposed formula and operational overtime authority separate. Source mapping now classifies external OT; Daily proration remains unapproved. | Preserve review-required behavior when duty coverage is incomplete; do not set a production default for proration. |
| Snapshot, source lineage, policy version, reconciliation | PARTIAL | Existing Payroll records and Setup revisions persist snapshots/fingerprints, but there is no GMI source-row lineage and workbook-versus-engine reconciliation lifecycle. | Reuse immutable Payroll snapshots and add GMI source-line records only with explicit privacy, retention, and tenant-scope boundaries. |
| Exceptions and excluded UAT participants | GAP in active UAT lifecycle | Reference workbook identifies two Papertech source rows as excluded while retaining their source evidence. No active UAT cohort lifecycle was added here. | Keep both source records in the untouched source; represent exclusions as reviewable metadata, never delete or correct source amounts. |
| GMI run review/approval/lock and reports | GAP | Existing readiness is diagnostic-only (`can_calculate_real_gmi=false`); P0 reference remains offline with Formula Gate BLOCKED. Existing Payroll approval is not a GMI run lifecycle. | Requires a scoped lifecycle/API/UI/database design and regression coverage; do not claim GMI run or lock capability from diagnostics. |
| PPh21, universal BPJS rates, Daily proration, rounding | NOT APPLICABLE for activation | The supplied materials mark these as open Finance/UAT decisions. Existing component catalog remains PROPOSED and P0 outputs keep final net null. | Keep blockers visible; do not invent formulas, rates, or rounding policy. |
| Project Workspace WIP | NOT APPLICABLE | Excluded by the current application baseline. | Keep the work in Global Payroll and canonical domain owners. |

The 80/20 adaptation applied in this checkpoint is limited to using the existing
canonical Site/Compensation authority while keeping the legacy project label as
source provenance. Workbook aliases are not operational Site IDs.

## Changes delivered

- Added `services/payroll_gmi_source_mapping.py` for deterministic, versioned,
  read-only mapping of source sheet/project/column/header to canonical source
  semantics.
- Added synthetic tests for duplicate headers, Papertech employer/employee
  distinction, external overtime classification, and invalid source locators.
- Did not edit either workbook. Did not load employee rows into a database, change
  a Payroll record, add a migration, enable component policy, or enable a GMI run.

## Verification

- `tests/test_payroll_gmi_source_mapping.py`: **4 PASS, 0 FAIL, 0 SKIP**.
- Python compile and import smoke: PASS.
- `git diff --check`: PASS.
- No route, schema, migration, or live Payroll writer changed; route/E2E tests and
  browser UAT were not applicable to this read-only mapping helper.
- The provided Excel source was only inspected to confirm sheet names and report
  context. The source workbook reports a 16 April–15 May 2026 period; its original
  file was not modified.

## Batch 2 engineering checkpoint — 22 October 2026

Owner clarification: the five sampled projects are already canonical `sites.id`
records in the Group Mitra Indonesia (GMI) tenant. Therefore the setup contract
must use the authenticated tenant and selected Site ID; workbook project names stay
source provenance. `services/payroll_setup.py` now loads a private extract by
tenant/Site binding without requiring its project label to match the Site name, and
`SetupConfigurationService` validates the canonical Site in that tenant. The PMR
extractor itself remains PMR-workbook-specific; no private extracts were fabricated
for the other four Sites.

Added `services/payroll_gmi_policy.py` as an isolated reference-only domain service.
It records confirmed/observed/review-required source-rule status, calculates the
confirmed PMR Corp Rate with exact decimals using Project Schedule while keeping
Employee Schedule separate, and compares source/engine amounts with an explicit
tolerance. A schedule-versus-roster mismatch remains review-required. No tax,
statutory rate, Daily proration, rounding, or final net formula is supplied.
The five audit labels/statuses are PMR Bitung (USER CONFIRMED), PMR Cengkareng and
Royalindo (OBSERVED PATTERN), Papertech (MIXED / OPEN), and Toro (OPEN / VERIFY).
These remain audit statuses with `policy_approved=false`; the Corp Rate function
rejects every source label except PMR Bitung.

Added the explicit additive migration
`migrations/20261022_payroll_gmi_reference_snapshots.sql`. Snapshots are scoped by
tenant, canonical Site and period; retain policy version, source row/sheet/column/
header, inputs, reference results and reconciliation; and reject update/delete.
The service is not connected to a route, UI, official Payroll writer, employee
cohort importer, approval or run lifecycle. It does not resolve source labels to
Sites. Actual workbook row values/employee identifiers were not persisted.

Focused verification after the Site-scope change: **37 PASS, 0 FAIL, 0 SKIP** across
`tests/test_payroll_setup.py`, `tests/test_payroll_setup_identity.py`,
`tests/test_payroll_gmi_policy.py`, and `tests/test_payroll_gmi_source_mapping.py`.
An initial run found one stale assertion for the old PMR-only error message; the
assertion was updated and the full focused set rerun green. The first `pytest`
console-script invocation could not import the repository package;
`python -m pytest` is the repository-compatible invocation. Snapshot behavior was
exercised with disposable SQLite fixtures. The follow-up GMI policy/source-mapping
and configuration-scope verification passed **16 PASS, 0 FAIL, 0 SKIP** after
project-specific rule scope was added. The configuration-scope test renames the
fixture Site while retaining tenant/Site IDs. Python compile and `git diff --check`
also passed.

The existing `tests/test_payroll_setup_configuration.py` regression suite was
also attempted. Its setup fixture fails before the test body because the fixed
fixture user ID `59901` already exists (`UNIQUE constraint failed: users.id`);
the same failure reproduces when one test is run alone. This is a test-fixture
collision and leaves Setup configuration regression coverage unverified here.
The repository-wide docs validator reports 32 existing violations, none in the
Payroll documents changed for this checkpoint.

## Remaining implementation and UAT handoff

Batch 2 remains partial: private source extracts for the five canonical Sites,
effective-dated policy configuration/integration, 84-person active cohort
snapshot/lineage, and end-to-end engine/source reconciliation remain unimplemented.
Batch 3 exceptions/reconciliation workflow, GMI review/lock/report lifecycle, and
UAT-ready forms also remain unimplemented. Existing calculation/payment gates remain
blocked by approved upstream time, approved Compensation, applicable statutory
policy, and owner/Finance acceptance. Use synthetic disposable fixtures for the
next code stage. Actual workbook-to-employee reconciliation or any operational DB
write requires explicit target/environment authorization.
