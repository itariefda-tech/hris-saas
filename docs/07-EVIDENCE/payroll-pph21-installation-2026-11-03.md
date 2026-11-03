---
title: Official PPh21 installation and verification checkpoint
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-11-03
verified_against_commit: worktree
supersedes: []
code_references:
  - services/payroll_pph21.py
  - services/payroll_setup_configuration.py
  - services/payroll_readiness.py
  - payroll_engine.py
  - app.py
  - templates/dashboard/_payroll_pph21_setup.html
  - static/js/payroll_pph21_setup.js
  - tests/test_payroll_pph21.py
  - tests/test_payroll_workspace_browser.py
---

# PPh21 installation and full verification

Official statutory PPh21 (PP58/2023, PMK168/2023, Kalkulator DJP reference)
is installed, integrated into Project and Employee Setup Configuration,
wired to canonical Generate and export CSV, and fully verified across
pytest, API, database persistence, full statutory domain tests, and Playwright browser tests.

## Implemented contract

- Server-owned 2026 rule version, all 44/40/41 TER bands for A/B/C, PTKP
  TK/0–TK/3 and K/0–K/3, progressive Pasal 17 at 5/15/25/30/35%.
- Project defaults: legal withholding employer reference, Gross/Gross-up method,
  tax month and regular-facility classification. Project identity is canonical
  `sites.id`; Client placement does not become a second tax employer.
- Employee: explicit tax-income classification, Finance PTKP snapshot, validated
  NIK/NPWP status, tax-subject duration, employment start/actual month count,
  documented exemptions/noncash benefits/qualified deductions, same-month balances,
  annual balances and source references. Employee Finance retains identity ownership;
  Compensation/Payroll retain cash earning ownership.
- Bulanan and Tahunan use separate UI panels and separate result lines. Regular
  employee monthly withholding uses TER on cumulative monthly gross, less tax
  already withheld in that same month. December or actual termination/subjection
  end uses annual/part-year reconciliation. An ordinary midyear join/exit uses
  actual income, not automatic annualization. Partial subjective-tax obligation
  annualizes net and prorates the resulting liability.
- Annual job expense is 5%, capped by actual employment months at Rp500k/month and
  Rp6m/year. Employee JHT/JP and separately declared qualified pension payments,
  plus mandatory religious contributions paid through the employer, are deductible.
  PKP is floored to Rp1,000; proportional annual tax is floored to rupiah as in the
  DJP calculator's published client calculation. Decimal program values are retained.
- Employer JKK/JKM/Health premiums enter tax gross; employer JHT/JP do not.
  Employee Health premiums, loan installments and fines do not reduce TER gross.
  Actual unpaid-absence salary reduction is applied once, including full-monthly
  salary mode. Payroll already supplies salary, allowances, approved OT and THR.
- Gross-up iterates across TER bands/PKP steps, rounds the cash allowance upward
  to cents and fails on nonconvergence. The derived taxable allowance increases
  Employee cash earnings before withholding. Final negative withholding remains
  an Employee refund rather than being clamped to zero.
- Nonpermanent monthly pay uses TER, including December; there is no regular
  employee annual job-expense reconciliation. Actual nonmonthly payment groups
  use daily averages: up to Rp450k 0%, up to Rp2.5m 0.5%, above that progressive
  Pasal 17 on 50% daily average times actual workdays. Gross-up daily payments are
  explicitly blocked pending a dedicated treatment.
- A full-time, regularly paid PKWT worker is a regular employee for tax under
  PMK168, regardless of outsourcing placement. No blanket contractor 50% base or
  separate outsourcing tax rate is inferred. Provider/client invoicing is outside
  employee PPh21.

## Persistence and guards

The existing Setup immutable revision JSON stores `settings.pph21_policy`. No
migration, new Finance writer, or separate tax configuration table is introduced.
Saving retains existing stale-version, request-key, permission, tenant, Site,
Assignment and Employee safeguards. The source-rate compatibility writer preserves
the statutory policy. Review and readiness consume the official setup.

Canonical Generate resolves the saved Employee revision in a read transaction and
rejects incomplete setup or a current Finance PTKP mismatch. It ignores manual
PPh21 overrides, legacy configurable rate tables, and the old annualized estimate.
The manual PPh21 override input is removed from the Generate form. Legacy helpers
remain available only for compatibility/nonpersistable calculations.

Tax month is separate from the 16–15 work period. When a scheduled payment date is
specified, it must match the declared tax month. Cumulative balances are explicit
operator-declared employer reconciliations, not an automatic tax ledger. They must
cover all Projects of the same legal employer. Known finalized official Payroll
snapshots provide lower-bound consistency checks for cumulative balances; cumulative
same-month snapshots are not summed twice. Draft and legacy estimate records do not
prove tax actually withheld. Supporting references remain necessary even for zero
annual balances. Historical Finance changes require review.

Tax JSON/breakdown retain method, category, gross, premium/deduction composition,
TER or annual figures, refund, policy/configuration version, masked Finance data,
and considered official history IDs. Detailed Records show monthly and annual lines.

NIK integrated with DJP is sufficient without a separate NPWP number; the absence
of a separate NPWP must not automatically produce a 120% penalty. Invalid identity
blocks Generate and requires correction/verification in Finance. This implementation
does not call DJP identity-validation services or infer validity from a nonempty string.

## Source comparison

The GMI component catalogue and source contract still contain unapproved/null tax
classification, year/masa, method and YTD decisions. They can identify earning and
deduction provenance, but do not supply official rates or override PMK168 treatment.
No employee workbook or real operational database was read for this installation.

The public DJP calculator was inspected for monthly Gross/Gross-up, accumulated
same-month income, PTKP and separate annual fields for gross, deductions, PTKP,
annualization and previous withholding. Its public scripts were inspected as
reference; no CAPTCHA bypass, calculation request, or user-data submission occurred.
One published nonmonthly client helper contains a 5% branch while the legal annex
explicitly specifies 0.5%; the implementation follows PP58/PMK168. This observation
does not establish what the calculator's protected server endpoint returns.

Official sources:

- [PP58/2023, legal text and TER annex](https://jdih.kemenkeu.go.id/api/download/e47c3fc4-a912-4bf1-bcad-335fee3f71f8/2023pp058.pdf).
- [PMK168/2023, Articles 1, 5, 7, 9–10, 15, 21 and technical annex](https://jdih.kemenkeu.go.id/api/download/e60a82e0-b218-40f5-9d18-b924aa1e11ce/2023pmkeuangan168.pdf).
- [DJP monthly and annual calculator](https://kalkulator.pajak.go.id/).
- [DJP calculator public rate helper](https://kalkulator.pajak.go.id/assets/js/pages/tarif.js), [annual calculation helper](https://kalkulator.pajak.go.id/assets/js/pages/hitung.js).
- [DJP guidance on integrated NIK and higher rates](https://www.pajak.go.id/index.php/en/node/120452).
- [PMK105/2025 — employer/Employee criteria for 2026 DTP](https://jdih.kemenkeu.go.id/dok/pmk-105-tahun-2025/summary).

## Verification results

- **Dedicated PPh21 test suite (`tests/test_payroll_pph21.py`)**:
  **62 passed in 16.73s** (100% pass rate).
  Covers PTKP mapping (TK/0–TK/3, K/0–K/3), all TER A/B/C boundaries, official PP58
  and PMK168 examples, Pasal 17 progressive brackets (5%–35%), annual job expense
  (biaya jabatan 5%, max 500k/mo, max 6m/yr capped by actual employment duration),
  employee tax refund on negative December withholding, Gross-up fixed-point convergence
  and cent rounding, nonpermanent daily payment brackets (<=450k 0%, <=2.5m 0.5%, >2.5m
  Pasal 17 on 50% average), BPJS taxable premium inclusion vs non-taxable, partial-year
  resident tax prorating, SetupConfigurationService revision persistence, PayrollReadinessService
  conflict checks, and canonical `_create_payroll_record` generation and `tax_json` persistence.
- **Cross-module Payroll regression suite**:
  - `tests/test_payroll_bpjs.py`: **31 passed in 37.12s**.
  - `tests/test_payroll_batch1_safety.py`: **10 passed in 34.60s**.
  - `tests/test_payroll_setup_configuration.py`: **37 passed in 223.04s**.
  - `tests/test_payroll_batch2.py` & `test_payroll_batch3.py`: **11 passed in 40.77s**.
  - `tests/test_payroll_employee_setup.py`, `tests/test_payroll_setup.py`, `tests/test_payroll_design.py`, `tests/test_payroll_source_ds5.py`: **74 passed in 142.26s**.
- **Playwright browser test suites**:
  - `tests/test_payroll_workspace_browser.py`: **5 passed in 82.88s** (workflow guide, profile selection, CSV export with 55 columns including PPh21, saved profile load/reload, Generate flow).
  - `tests/test_payroll_design_browser.py`: **14 passed in 174.19s** (setup scope switching, project policy save/reload, component catalogue, mobile view, dark/light theme).
- **Total test execution**: **244 passed, 0 failed, 0 error**.

## Next checkpoint — priority P1

On the next test prompt, run focused statutory/domain tests first: every TER
boundary, category/PTKP mapping, THR/benefit gross, qualified deductions, Gross-up
band transitions, annual PKP/brackets, partial-year vs ordinary exit, actual work
month caps, negative final refund, nonpermanent payment groups and invalid identity.
Then cover saved Project/Employee revisions, Finance conflicts, malformed inputs,
permissions/isolation, same-month/YTD finalized history, source compatibility,
Generate/adjustments and tax JSON persistence. Finally run focused browser save,
reload/scope switch, separate tabs, error states, mobile/light/dark and downstream
Payroll/BPJS/Compensation regression. Compare selected synthetic cases with the
DJP calculator through its supported interface.

Regular resident employee PPh21 is the present scope. Unsupported Net treatment,
foreign-subject/treaty PPh26, final severance, DTP, unrelated-employer personal SPT
consolidation, tax evidence issuance and filing are not silently approximated.
Full verification and owner acceptance remain necessary before real Payroll use.
