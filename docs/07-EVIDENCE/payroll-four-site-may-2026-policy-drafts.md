# Four Site May 2026 Payroll policy draft injection

**Date:** 25 October 2026
**Scope:** Local repository database `presensi.db`, tenant `2`, canonical Sites
`6`, `8`, `9`, and `10`, period `2026-05` / 16 April–15 May 2026.
**State:** immutable Setup Payroll `DRAFT` revisions v2. These drafts do not approve
policy, create a Payroll run, calculate net pay, or authorize payment/production use.

## Saved revisions

| Site | Schedule | Daily | Revision |
|---|---:|---|---:|
| PT. PRIMA MAKMUR CENGKARENG (`6`) | 21 | UNRESOLVED; no Site entitlement established in v8 | 9 / v2 |
| PT. ROYALINDO (`8`) | 21 | UNRESOLVED; no Site entitlement established in v8 | 10 / v2 |
| PT. TORO PERKASA INDUSTRI (`9`) | 21 | UNRESOLVED; no Site entitlement established in v8 | 11 / v2 |
| PT. PAPERTECH INDONESIA (`10`) | 24 | `ATTENDANCE_DUTY_BASED`, `OBSERVED_PATTERN` | 12 / v2 |

Each revision records the v8 Corp Rate formula `(Basic + FIX OT) / Project Schedule`
and the project-specific schedule as `OBSERVED_PATTERN`, not `USER_CONFIRMED`. The
v8 Papertech Daily evidence is Rp300,000 per full period for four Danru, with the
design default pro-rated by eligible attendance days / scheduled days. It is not a
Rp300,000 daily rate. No partial-attendance sample verifies that proration. For the
other three Sites, no Daily entitlement is inferred from the lack of a workbook line.
Likewise, the separate external-overtime earning is marked observed only for
Papertech; the other three remain unresolved.

The Project Schedule is the v8 divisor and does not replace an Employee's roster or
the legal daily-wage conversion rule. PP 36/2021 as amended by PP 51/2023 and PP
49/2025 applies the 25/21 monthly-to-daily conversion where wages are set daily,
depending on the employee's actual six-day/five-day workweek. Do not substitute the
Project divisor without confirming the applicable wage basis and workweek.

## Proposed setup values

- **Absence:** `BASE_FIX_OT_DIVISOR`, based on v8's project divisor and eligible
  absence rule. Apply only to legally deductible, classified absence supported by
  approved Timesheet; do not treat every leave/no-show as unpaid.
- **Nonstatutory rounding:** `HALF_UP_IDR` is a proposed final-output convention.
  Preserve Decimal precision during intermediate calculations; apply statutory
  tax/contribution rules separately. This is a company design choice, not a general
  statutory payroll rounding mandate.
- **PPh21 method:** `GROSS` is a provisional UAT assumption (withholding from employee
  earnings), because v8 does not establish a net/gross-up employment promise. PP
  58/2023 and PMK 168/2023 govern tax computation: TER applies in applicable periods
  except the final tax period, which reconciles the annual/part-year amount using
  Article 17. Employee identity/tax category, taxable component treatment, and YTD
  remain necessary. PMK 105/2025 PPh21 DTP 2026 is conditional on employer KLU and
  employee criteria; no eligibility was assumed.
- **BPJS Kesehatan:** rates 4% employer / 1% employee and cap Rp12,000,000 are
  recorded. Minimum wage base remains blank because Site addresses are null and the
  parent Client address `Jakarta` is not proof of each work location; Perpres
  82/2018 as amended requires the applicable UMP/UMK floor (subject to its stated
  exception).
- **JHT:** 3.7% employer / 2% employee, no program cap; check individual enrollment
  and reported wage.
- **JP:** 2% employer / 1% employee, wage cap Rp11,086,300 for May 2026, effective
  March 2026 per BPJS Ketenagakerjaan notice B/1226/022026; check employee eligibility
  and reported wage.
- **JKK:** employee share 0%; employer rate and risk class remain blank. For workers
  covered by JKP, the recomposed JKK tiers apply; otherwise the ordinary tiers apply.
  Obtain GMI's registered BPJS occupational risk class and evidence of JKP status,
  including arrears/registration applicability.
- **JKM:** 0.30% employer / 0% employee for May 2026. PP 6/2025 funds JKP using the
  0.14% JKK recomposition plus 0.22% central-government contribution; it no longer
  takes a 0.10% share from JKM. Confirm PPU membership and reported wage.
- **JKP:** not a separate employee deduction in the five-program form; no added
  contribution is entered. Eligibility is subject to employer/worker criteria and
  BPJS registration.

## Component/source treatment

Every draft stores all 20 component codes: 12 `CANONICAL`, 7 `UNRESOLVED`, and 1
`REFERENCE`. CANONICAL records identify the source owner; they do not assert that a
runtime connector or approved component value exists.

- Approved/locked Overtime → `ACTUAL_OT`; approved/locked Timesheet →
  `UNPAID_ABSENCE`; employee tax profile and statutory calculation → `PPH21`; verified
  individual BPJS membership/wage, keeping payer shares separate → employee/employer
  JKN, JHT, JKK, JKM, and JP lines; statutory eligibility/payment evidence → `THR`.
- `BACKPAY_CANDIDATE`, `LOAN`, `MEDICAL`, `OTHER_DEDUCTION`, `REG`, `THR_OFFSET`, and
  `WAGELY` remain `UNRESOLVED` pending specific evidence, authorization, source
  ledger, or definition. Papertech `Less Salary` is an external-overtime earning in
  v8, not an approved backpay deduction; a distinct operational source is still
  needed.
- `WORKBOOK_TOTALS` is `REFERENCE` only and cannot become a payable/deduction input.

## Preservation and verification

Before writing, a SQLite backup was made at
`backups/payroll-policy-before-four-sites-20261025-122146.sqlite` and verified
`integrity_check=ok`, zero foreign-key violations, and four pre-existing Site
revisions. The existing service appended v2 for each Site, preserving v1 history and
its source fingerprint. No rate/Employee links were created or changed. Read-back
verified eight total v1/v2 policy rows and the live database returned
`integrity_check=ok` with zero foreign-key violations. No Payroll run was created.

The inherited setup source fingerprints are not the v8 workbook SHA and were not
refreshed by this task. The v8 SHA is recorded as policy reference only. The drafts
are not evidence that employee compensation/rate snapshots have been refreshed or
matched to v8. No automated tests or Payroll calculation were run.

## Official references

- [PP 36/2021 on Wages](https://peraturan.bpk.go.id/Details/161909/pp-no-36-tahun-2021),
  as amended by [PP 51/2023](https://peraturan.bpk.go.id/Details/265237/pp-no-51-tahun-2023)
  and [PP 49/2025](https://peraturan.bpk.go.id/Details/339037/pp-no-49-tahun-2025).
- [PP 58/2023](https://peraturan.bpk.go.id/Details/274247/pp-no-58-tahun-2023),
  [PMK 168/2023](https://jdih.kemenkeu.go.id/dok/pmk-168-tahun-2023/summary), and
  conditional [PMK 105/2025](https://jdih.kemenkeu.go.id/dok/pmk-105-tahun-2025/summary).
- [Perpres 59/2024](https://peraturan.bpk.go.id/details/285181/perpres-no-59-tahun-2024)
  amending JKN contribution provisions under Perpres 82/2018.
- [PP 44/2015](https://peraturan.bpk.go.id/Details/5612/pp-no-44-tahun-2015),
  [PP 49/2023](https://peraturan.bpk.go.id/Details/266186/pp-no-49-tahun-2023), and
  [PP 6/2025](https://peraturan.bpk.go.id/Download/375603/PP%20Nomor%206%20Tahun%202025.pdf) for JKK,
  JKM, and JKP.
- [PP 46/2015](https://peraturan.bpk.go.id/Details/5614/pp-no-46-tahun-2015) for JHT,
  [PP 45/2015](https://peraturan.bpk.go.id/Details/5613/pp-no-45-tahun-2015) and the
  [BPJS 2026 JP wage-cap notice](https://494075.fs1.hubspotusercontent-na1.net/hubfs/494075/compliance-portal/notification-number-b1226022026.pdf).
- [Permenaker 6/2016](https://jdih.kemnaker.go.id/peraturan/detail/1207/peraturan-menteri-ketenagakerjaan-nomor-6-tahun-2016)
  for religious THR.
