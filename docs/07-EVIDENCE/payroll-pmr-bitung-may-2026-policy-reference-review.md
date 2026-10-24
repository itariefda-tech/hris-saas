# PMR Bitung May 2026 policy and source mapping review

**Date:** 24 October 2026
**Scope:** local Payroll Setup policy revision for canonical Site `7` (tenant `2`),
period `2026-05` / 16 April–15 May 2026.
**State:** immutable local `DRAFT`, revision v4. This is not approval, payroll
calculation, final net, payment, or production activation.

## Saved draft

Revision v4 was created through the existing Setup Configuration service after a
SQLite backup at
`backups/presensi-before-pmr-may-legal-policy-v3-20261024-163221.db`.
The preceding draft's scheduled pay date, `2026-10-28`, was carried forward without
revalidation or alteration. No payroll run or employee compensation was created by
this policy revision.

- **Daily:** `ATTENDANCE_DUTY_BASED`, status `UNRESOLVED`. This is only a proposed
  source treatment for any Daily entitlement after eligible attendance is known.
  PMR's entitlement basis and worker classification remain unconfirmed. Workbook
  ENG-07 concerns Papertech and is not applied to PMR.
- **Project divisor:** source value 21 remains the PMR Corp Rate/absence/regular OT
  divisor. It is not an Employee roster or statutory daily-wage conversion setting.
- **Rounding:** `HALF_UP_IDR` recommendation for final non-statutory output only;
  keep intermediate Decimal precision. This is company policy metadata, not a
  generally prescribed statutory payroll rounding rule.
- **PPh21:** official rule references recorded; `tax_method=UNRESOLVED`. TER governs
  withholding computation for applicable employees, not whether the employer bears
  the employee's tax. Gross/net/gross-up needs the applicable employment terms or
  company policy. No PPh21 was calculated.
- **BPJS Kesehatan PPU:** draft employer/employee shares 4%/1%, wage floor
  Rp4,002,630 (UMP Sulawesi Utara 2026), ceiling Rp12,000,000. Confirm employee
  segment and applicable wage components before operational use.
- **JHT:** draft employer/employee shares 3.7%/2% on the recorded membership wage.
- **JP:** draft employer/employee shares 2%/1%, with the 2026 wage ceiling
  Rp11,086,300 from the BPJS Ketenagakerjaan 2026 notice.
- **JKK:** employer amount intentionally blank until the registered occupational
  risk class is confirmed. The legal schedule varies by class.
- **JKM:** employer amount intentionally blank until enrollment and applicability
  of JKP-related recomposition are confirmed; those conditions affect the rate.

The 2026 UMP and 2026 JP ceiling are time-sensitive values and must be rechecked for
later contribution periods. The BPJS basis is each member's applicable wage record,
not a blanket inference from the workbook's aggregate totals.

## Component source mapping

The Setup revision records **12 `CANONICAL`, 7 `UNRESOLVED`, and 1 `REFERENCE`**
mappings. These statuses identify proposed source ownership and evidence maturity;
they do not represent a live integration or approve a component value.

- **CANONICAL (12):** actual overtime → approved Overtime; unpaid absence → approved
  Timesheet/attendance authority; PPh21 → employee tax identity/PTKP/YTD and tax
  calculation authority; THR → eligibility and wage basis under the applicable THR
  rule; employee/employer BPJS components → each program's confirmed enrollment and
  member wage; health/JHT/JP shares retain separate employer and employee owners.
- **UNRESOLVED (7):** backpay candidate, loan, medical, other deduction, REG, THR
  offset, and Wagely. Their source ledger, eligibility, polarity, or settlement
  treatment needs a specific record or business rule before use. Loan/Wagely must
  remain separate from ordinary earnings and workbook totals.
- **REFERENCE (1):** workbook totals are reconciliation evidence only, not the
  source of a payable/withheld line.

Core Payroll authority remains the approved/locked Attendance and Timesheet chain,
approved Overtime, employee tax/profile records, and verified contribution/ledger
sources. See [`payroll_components.py`](../../services/payroll_components.py) and
the source workbook's `41_Engine_Master` / `08_Aturan_FIX` sheets.

## Rules and source references

- **Daily wage conversion:** [PP 36/2021, Article 17](https://peraturan.bpk.go.id/Details/161909/pp-no-36-tahun-2021),
  as amended by [PP 51/2023](https://peraturan.bpk.go.id/Details/265237/pp-no-51-tahun-2023)
  and [PP 49/2025](https://peraturan.bpk.go.id/Details/339037/pp-no-49-tahun-2025).
  Monthly wage converts to daily wage by 25 for a six-day workweek or 21 for a
  five-day workweek, when the wage is set daily. Current worker wage basis and
  actual workweek still need verification.
- **PPh21:** [PP 58/2023](https://peraturan.bpk.go.id/Details/274247/pp-no-58-tahun-2023)
  and [PMK 168/2023](https://jdih.kemenkeu.go.id/dok/pmk-168-tahun-2023/summary).
  The 2026 PPh21 DTP incentive under [PMK 105/2025](https://jdih.kemenkeu.go.id/dok/pmk-105-tahun-2025/summary)
  is conditional; no eligibility is assumed in this draft.
- **BPJS Kesehatan:** [Perpres 64/2020](https://peraturan.bpk.go.id/Details/136650/perpres-no-64-)
  as amended by [Perpres 59/2024](https://peraturan.bpk.go.id/Details/285181/perpres-no-59-tahun-2024),
  and [Sulawesi Utara 2026 UMP data](https://data.sulutprov.go.id/dataset/upah-minimum-provinsi-ump-di-provinsi-sulawesi-utara-2026-id_1sw8y).
- **JHT / JP:** [PP 46/2015](https://peraturan.bpk.go.id/Details/5614/pp-no-46-tahun-2015)
  and [PP 45/2015](https://peraturan.bpk.go.id/Details/5613/pp-no-45-tahun-2015).
  The 2026 JP ceiling is from the [BPJS Ketenagakerjaan notice](https://494075.fs1.hubspotusercontent-na1.net/hubfs/494075/compliance-portal/notification-number-b1226022026.pdf).
- **JKK / JKM / JKP conditions:** [PP 49/2023](https://peraturan.bpk.go.id/Details/266186/pp-no-49-tahun-2023)
  and [PP 6/2025](https://peraturan.bpk.go.id/Details/313604/pp-no-6-tahun-2025).
  JKK depends on registered occupational risk class; confirm JKP status before
  applying any recomposed JKM rate.
- **THR:** [Permenaker 6/2016](https://peraturan.bpk.go.id/Details/146101/permenaker-no-6-tahun-2016).
  Determine individual entitlement from employment status/tenure and applicable
  wage basis; workbook total is not the authority.
- **Workbook evidence:** [`Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx`](../08-REFERENCE/attendance-payroll/sources/Payroll_5_Project_Audit_v8_Engine_Master_Finalisasi.xlsx),
  especially `41_Engine_Master` rows 7–11, 13, 17, and 19–21 plus
  `08_Aturan_FIX` row 7. Its PMR Project Schedule is a source divisor; Papertech Daily
  is Project-specific. ENG-17 recommends retaining precision through intermediate
  calculations and rounding the final output using a versioned method.

## Verification and remaining decisions

The policy contract was read back after save and returned revision v4 as `DRAFT` with
the expected open statuses and component mapping counts. No test suite or payroll
calculation was run. This review did not verify the source fingerprint as current,
the actual workweek, employee classification/contract, per-employee BPJS enrollment
or risk class, tax method, JKP status, seven unresolved component authorities, or
the carried-forward pay date.

**Next UAT gate:** confirm Daily entitlement and employment/workweek basis; confirm
per-employee contribution/tax records; settle the seven unresolved source mappings;
then review the immutable draft before any separate policy acceptance or Payroll
run lifecycle.
