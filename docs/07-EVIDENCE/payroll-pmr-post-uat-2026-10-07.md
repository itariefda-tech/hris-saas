---
title: PT. PRIMA MAKMUR BITUNG post-UAT persistence and readiness
document_type: evidence
status: ACTIVE
module: payroll
owner: payroll
last_verified: 2026-10-07
verified_against_commit: 37ba30d5e8c9
code_references:
  - services/payroll_setup_configuration.py
  - services/payroll_readiness.py
  - services/payroll_compensation.py
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
---

# Post-UAT checkpoint

The owner reported saving one employee Setup. Authorized inspection on 7 October
2026 used the live container's SQLite database with `mode=ro`, `query_only=ON` and
a read transaction. It called the deployed Setup/readiness services directly,
without creating an application session or running startup migration. Runtime image
was `hris-saas-app:37ba30d5e8c9`, healthy. Target tenant 2 / canonical Site 7 is
PT. PRIMA MAKMUR BITUNG, period 2026-09, earning dates 16 August–15 September 2026.
No employee identity, tax/BPJS identifiers or individual amounts are included here.

## Persistence verified

- Latest Setup version is 2, with one employee slot and matching immutable link.
- Compensation record has type EMPLOYEE_RATE and the same employee/Site identity;
  revision dates exactly cover the target period. Status is DRAFT with no approval
  instance. Source fingerprint and slot reference remain current.
- The participant contract contains 25 employees; 24 have no saved individual setup.
- Setup loading, link/scope/date assertions, integrity and FK checks passed.
  Database integrity is `ok`; foreign-key violations are zero.
- This verifies service-level persistence and reload. Authenticated browser reload,
  visual equality of entered values and employee salary correctness were not tested.

## Blockers for the selected employee

- Employment: zero effective non-deleted Employment periods. Dated Assignment
  passes the canonical readiness check. Do not invent a start date from roster.
- Finance: one active profile, unverified. PTKP, both BPJS membership numbers and
  statuses, and payroll effective date are absent. Tax number is present, but its
  correctness and effective tax identity have not been certified.
- Time: 31 roster rows, none locked; 21 raw check-in and 21 raw checkout events on
  21 dates. There are zero active Attendance calculations, Timesheets and Overtime
  period locks for the employee/period. Counts do not certify schedule correctness,
  absence/late policy or physical presence. Raw import cannot authorize Payroll.
- Approval: zero Compensation routing policies and approver assignments across the
  tenant, not merely absent from the Site-specific query. Tariff remains DRAFT.
- Setup review also reports incomplete BPJS rule/program parameters, transaction
  sources/treatments and component acceptance. Catalogue metadata remains PROPOSED.
- Existing readiness flags missing legacy payroll salary, unresolved deduction
  authority and bank/payment data. Its legacy salary diagnostic and Compensation
  resolver default are not proof that employee Setup failed. Do not populate a
  legacy salary or Position baseline merely to make that diagnostic green.
- Final GMI run/calculation/review lifecycle and policy acceptance remain separate
  prerequisites. No final net pay is calculated by Setup.

## Next operations in order

1. Obtain authorized Employment dates and Finance/PTKP/BPJS facts; fill and verify
   them in their canonical Employee domain. Unknown membership is not exemption.
2. Obtain the authorized tariff approver and accepted component treatment/version;
   configure the existing routing and submit/approve through Compensation controls.
   Never impersonate an approver or force APPROVED to bypass metadata gates.
3. Process canonical Attendance, then Timesheet review/approval/lock and Overtime
   period review/lock, including a properly reviewed zero-overtime period if applicable.
4. Connect the GMI run/review lifecycle to approved individual Compensation and
   ADR-005 time authority; reconcile the selected employee before cohort rollout.

The user was asked for source facts and the authorized approver. No defaults were
invented, no production data was changed, and no final statutory rates were asserted.
No automated mutation test is needed for this read-only inspection/docs checkpoint;
production service queries and explicit assertions are its verification boundary.

## Follow-up after owner source clarification, 7 October 2026

Owner identified the Site period endpoint, HR Payroll database as statutory source,
and Superadmin as tariff approver. Read-only runtime inspection confirms:

- `sites.payroll_cutoff_scheme` for target Site is MONTH_END, conflicting with the
  saved Setup earning dates 16 August–15 September. The canonical Project endpoint
  persists MONTH_END/MID_MONTH on Site; do not infer it is already configured 16–15.
  A decision on changing the ongoing Site cycle versus a period-specific exception
  is required before mutation, because changing Site affects other consumers.
- HR Payroll legacy profile count for the selected employee is zero. Active Finance
  has no PTKP/tax status or BPJS membership numbers. Naming this database as source
  does not supply the missing facts; no tax status is inferred from civil status.
- An active Employment summary exists with join_date, but the effective Employment
  period query remains empty. This is a lifecycle projection/history gap to trace,
  not a request for a payroll calendar date and not justification to invent dates.
- Exactly one active hr_superadmin exists in tenant, and it is the Setup creator.
  Existing requester self-decision guards prohibit that account from approving its
  own submission. Superadmin role does not bypass this separation. An authorized
  distinct approver is needed; routing policy/assignment remains absent.

No period setting, Employment/Finance row, approver assignment or permission was
changed. Owner was asked to specify Site cycle scope and a distinct approver.

## Owner-authorized UAT data application, 7 October 2026

Owner explicitly selected ongoing 16–15 Site cycle and authorized PTKP/BPJS UAT
injection for the single saved employee. Bounded VPS mutation completed:

- Site 7 / tenant 2 `payroll_cutoff_scheme`: MONTH_END → MID_MONTH, ongoing.
  The existing Project calendar resolves September to 16 August–15 September.
  Existing September Setup scheduled pay date was not changed. The calendar's
  generic suggested pay date is not an instruction to rewrite the saved pay date.
- Exactly one active Finance profile, belonging to the saved employee, received
  PTKP TK/0 and ACTIVE status for BPJS Health and Employment as UAT values.
  These are owner-authorized test assumptions, not certified employee facts.
- Finance verification remains unverified; existing migration provenance is retained
  with `OWNER_AUTHORIZED_UAT_PMR_2026-09_2026-10-07` appended. Membership numbers,
  tax identity, Employment periods, effective Finance date, rates, approvals and
  payroll results were not changed or invented.
- SQLite backup and rehearsal were created exclusively with private permissions:
  `/opt/hris-saas-data/backups/presensi-before-pmr-uat-20261006T221803Z.db`
  and its `.rehearsal` copy. UTC timestamp differs from the local operation date.
- The canonical Finance payload validator accepted the prepared profile. The
  rehearsal ran the same bounded transaction first. Live update revalidated exact
  Site, employee, saved Setup revision and old field values under BEGIN IMMEDIATE.
  Profile fields outside the explicit change set were asserted unchanged.
- Rehearsal/live/postflight succeeded; integrity OK, FK violations zero. Setup
  version remains 2, source current, Compensation DRAFT and final calculation off.

Superadmin requester self-approval was not enabled. UAT can progress through
non-approving checks and disposable calculation rehearsals without impersonation
or weakening production permission guards. Employment lifecycle gap, actual BPJS
identity, accepted statutory/component treatment, final time sources, distinct
approver and GMI run/reconciliation remain prerequisites for approved final pay.
