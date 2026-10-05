---
title: PT. PRIMA MAKMUR BITUNG Payroll period configuration
document_type: evidence
status: EVIDENCE
module: payroll
owner: payroll
last_verified: 2026-10-05
verified_against_commit: worktree
code_references:
  - services/payroll_setup_configuration.py
  - migrations/20261005_payroll_setup_configuration.sql
  - static/js/payroll_setup_configuration.js
  - tests/test_payroll_setup_configuration.py
  - tests/test_payroll_design_browser.py
---

# Konfigurasi PT. PRIMA MAKMUR BITUNG, September 2026

User requested completing Setup Payroll for 16 August–15 September 2026, using the
repository workbook and current module documentation. User explicitly chose inactive
blank rate components while preserving Excel nulls, and delegated tax method and
rounding selections to evidence-based recommendations which they would follow.
This checkpoint implements local draft configuration. It is not a production run,
source approval, VPS migration or deployment.

## Source and decisions

Read-only extraction of `docs/PAYROLL 16 - 15.xlsx`, sheet Lookup rows38–41:
BASE F38:F41, FIX_OT G38:G41 and DANRU POSITION_ALLOWANCE H39 provide September
rate values in the private extract. Other blank rate cells remain null. M38:M41 =21 is a source
divisor, not employee present-day count. Lookup has no effective year; the target
year/period comes from the user. No employee names, bank details, tax IDs or historical
personal monetary rows were copied into the private extract or this evidence.

**Gross recommendation.** Masterdata!AU7=`AS7*AT7`, AV7=`SUM(AI7:AR7)+AU7`,
AW7=`AH7-AV7`: PPh21 reduces net salary. This is an inference from formula structure,
not a finding that all employee contracts mandate Gross. Current official
[Talenta documentation](https://help-center.talenta.co/hc/en-us/articles/11159908928793-How-to-Manage-Employee-Payroll-Information-Employee-Payroll-Info)
describes Gross as employee-borne tax, with Gross-up and Netto as separate methods.
[DJP educational explanation](https://pajak.go.id/id/artikel/penghitungan-ter-mau-terima-gaji-utuh-di-gross-saja)
also distinguishes employee-borne Gross from employer-provided tax allowance.
The DJP article contains its author's personal-opinion disclaimer and is educational
context, not statutory authority. Rule references for review are
[PP58/2023](https://jdih.kemenkeu.go.id/dok/pp-58-tahun-2023/view) and
[PMK168/2023](https://jdih.kemenkeu.go.id/dok/pmk-168-tahun-2023). Applicability, tax
subject/PTKP/TER, incentives, YTD and final-period reconciliation remain unverified.
No historical tax amount or cached TER result is reused for September.

Official [BPJS Ketenagakerjaan PU guidance](https://www.bpjsketenagakerjaan.go.id/penerima-upah.html)
was consulted: JHT 3.7% employer/2% employee, JP 2%/1%, JKM 0.3% employer, JKK
varies by assigned risk. [BPJS Kesehatan participant guidance](https://web.bpjs-kesehatan.go.id/uploads/information/4bd28c6ea8f022040f6eb93cfcd6e723.pdf)
describes PPU shares 4%/1%. These are reference rates, not evidence of target employee
membership, wage basis, employer-paid employee share, assigned JKK risk or effective
September 2026 floor/cap. They are not silently substituted for period-specific
validated rules. The current public PU page lists a JP ceiling without a clear
effective-year boundary; do not treat it as verified target-year ceiling.

**Rounding recommendation.** No ROUND/ROUNDUP/ROUNDDOWN/MROUND/TRUNC/INT formula was
found in Lookup, Masterdata or REPORT; financial Masterdata cells display zero
decimals. Formatting does not quantize stored values. Use HALF_UP_IDR for each final
non-statutory earning component while retaining intermediate precision. It follows
nearest integer behavior described in [Microsoft Excel ROUND documentation](https://support.microsoft.com/en-us/excel/functions/round-function),
but is a recommendation, not an existing workbook calculation rule. Tax/BPJS rounding
stays program-specific. No production formula engine is activated by this metadata.
It also matches the existing [P0 formula proposal](../08-REFERENCE/attendance-payroll/gmi-payroll-p0-formula-specification.md):
sum unrounded earning slices first, then quantize once per non-statutory component.
That proposal alone is not production acceptance.

These recommendations are explicitly prepared for 2026-09 only. The importer accepts
period, inactive blanks, tax method, rounding and references; other periods remain
unresolved. Saved settings take precedence over a changed recommendation default.
The reviewed private local extract has 48 month/role rate records and no employee
identities. It is ignored by Git and has not been installed at the VPS.

Scheduled payday 2026-09-30 follows accepted P01-A1, with actual settlement/tax
recognition separate. February payday fallback is unset. Documentation drift on
weekend/holiday adjustment was identified; no date-shifting policy was implemented.

## Trace and persistence

Setup UI → versioned JS → existing Compensation create/revise API → canonical
Compensation revision/lines → guarded configuration POST → one transaction inserts
immutable configuration and all role links → response/reload GET renders server
settings and amounts derived from Compensation. Monetary values have one owner.
These are two write transactions; a configuration failure after Compensation save
is explicitly reported. Unchanged retry reuses receipts without duplicate rates.

Configuration includes effective dates, scheduled paydate, tax/BPJS recognition
month, canonical Position mapping and period cohort, 7 active/inactive rate components,
20 other catalogue components, and parameters for JKK/JKM/JHT/JP/Kesehatan. Missing
parameter, explicit zero, no-cap and cap amount are distinguished. Unknown statutory
parameters remain visible and block readiness; they are not inferred from historic
employee amounts. Mandatory actual OT/unpaid sources and statutory components cannot
be bypassed through a global inactive option. Workbook totals are reference only.

GET is query-only and never installs a schema. POST requires tenant/Site scope,
Admin manage_payroll, existing entitlement, enabled Compensation and explicit schema.
Client reads remain scoped and cannot save. Version/source collisions, foreign
Position/rate links, malformed payloads and incompatible units are rejected.
Configuration state is DRAFT; real calculation/payment/approval authority stays off.

## Verification

Completed local verification uses disposable
SQLite fixtures, synthetic rate inputs and a local Playwright server; no operational
database is mutated. Migration is additive and rehearsed twice for idempotence, with
FK/integrity and rollback checks. Browser covers Save/reload across two roles, partial
write/retry, default recommendations, unprepared Projects, unavailable storage,
labels, overflow and light/dark desktop/mobile.

Initial fixture failure: required positions.created_at was missing; fixed the fixture.
Initial broad run: 84 PASS, 1 FAIL, 0 SKIP. The failure was a historical Project browser
test expecting the retired draft form for non-PMR Projects; it now asserts the required
unprepared alert, while separate bound-PMR browser tests cover persistence and retry.
Final combined rerun: **108 PASS, 0 FAIL, 0 SKIP**, 655.93s, across
`test_payroll_setup_configuration`, `test_payroll_design_browser`, `test_payroll_setup`,
`test_payroll_setup_identity`, `test_payroll_project_scope`,
`test_payroll_compensation_batch2`, `test_payroll_batch3`, `test_payroll_source_ds5`,
`test_payroll_batch1_safety`, `test_payroll_workspace_browser` and
`test_payroll_batch3_browser`. JUnit retained privately at
`instance/payroll-setup-tests-20261005.xml`.

Captured 12 screenshots (three panels, two themes, desktop1440/mobile390), retained
privately at `instance/payroll-setup-ui-20261005/`. Visually inspected configuration
light desktop, component dark desktop, configuration dark mobile and sources light
mobile. Controls/labels are left-aligned, panels stay within viewport, long source/BPJS
tables scroll inside their containers. Automatic viewport/label checks passed for
all 12 combinations. These are synthetic-fixture screenshots, not live VPS UAT.
`node --check`, Python compile and `git diff --check` passed. Actual workbook extract
was checked read-only for the four September roles, preserved nulls and recommendation
scope; no database access in that source check. The prepared default private extract
contains the reviewed decisions; its earlier version is retained privately.

## Release boundary and next dependency

Work was isolated at `D:/Github/hris-saas-payroll-production`, branch
`feat/payroll-production-setup`, from origin/dev `059198b`. Other dirty worktrees and
concurrent dev advances were preserved. No automatic integration, push/promotion or
deployment is part of this implementation checkpoint.
The latest observed origin/dev `1c889cb` introduces shared Project filters, including
the Payroll host template. This branch's tests ran on baseline `059198b` plus the
configuration changes; integration must include a fresh Project/browser smoke check.

VPS rollout needs independent backup/preflight, Compensation/approval foundation,
the additive configuration migration, reviewed private extract/target Site resolution,
feature activation and postflight. No operational attendance, payroll profile or run
was written in this turn. Subsequent run readiness requires all cohort Position rates
mapped, accepted component treatments/routing, Compensation approvals, validated
BPJS/PTKP/TER/YTD, approved/locked Timesheets and OT, then reconciled snapshots.
