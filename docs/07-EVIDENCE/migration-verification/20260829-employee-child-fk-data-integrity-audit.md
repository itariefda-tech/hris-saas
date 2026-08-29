---
title: Employee-child FK Data Integrity Audit
document_type: evidence
status: ACTIVE
module: employee
owner: employee
environment: production-read-only
verified_at: 2026-08-29
verified_against_commit: 188e4ee
code_references:
  - app.py
  - services/employee/core_service.py
  - templates/dashboard/platform_tenant_detail.html
---

# Employee-child FK Data Integrity Audit

## Outcome

The production SQLite database remains structurally readable (`PRAGMA integrity_check`
returned `ok`), but it contains 878 foreign-key violations across 811 unique rows.
Every violation belongs to historical Employee child data; none belongs to Assignment.

The root cause is confirmed, not inferred from naming alone. The Platform Owner tenant
wipe implementation disables foreign keys, deletes Employee parents before all
Employee-owned children, and commits without a foreign-key postflight. Its generic
cleanup only discovers tables with a physical `tenant_id`, while the affected child
tables are scoped through `employee_id` and therefore survive. The same deployed defect
can create more orphaned sensitive data if either tenant wipe endpoint is used again.

No production row, schema, application process, deployment, backup, or credential was
mutated during this audit. Queries used SQLite read-only URI mode, and no Employee
identity value was printed or written to this repository.

## Verified baseline

- `PRAGMA integrity_check`: `ok`;
- foreign-key violations: 878;
- unique violating rows: 811;
- violation fingerprint SHA-256:
  `4cdc02525aa9b08e722051af885c87582baecb9a1c807b0537f8ab5524b37719`;
- affected logical people: 32 current Employees;
- historical orphan Employee IDs: 64, exactly two old IDs per current Employee;
- each mapped current Employee has exactly one active Employment;
- affected child creation interval: 2026-08-23 06:43:25 through
  2026-08-23 18:29:47;
- affected rows with a `migration_source` column use `service`.

`integrity_check=ok` does not clear this issue: SQLite's structural integrity check and
foreign-key consistency check answer different questions.

## Violation matrix

| Child table | Missing parent | FK violations | Unique rows |
|---|---|---:|---:|
| `employee_additional_profiles` | `employees` | 58 | 58 |
| `employee_addresses` | `employees` | 68 | 68 |
| `employee_bank_accounts` | `employees` | 67 | 67 |
| `employee_certifications` | `employees` | 30 | 30 |
| `employee_compliance_records` | `employees` | 172 | 172 |
| `employee_educations` | `employees` | 28 | 28 |
| `employee_emergency_contacts` | `employees` | 30 | 30 |
| `employee_employment_histories` | `employee_employments` | 67 | 67 |
| `employee_employment_histories` | `employees` | 67 | same 67 |
| `employee_family_members` | `employees` | 163 | 163 |
| `employee_payroll_finance_profiles` | `employees` | 64 | 64 |
| `employee_personal_profiles` | `employees` | 64 | 64 |
| **Total** |  | **878** | **811** |

Employment history contributes two violations per row because both its Employee and
Employment parents were removed.

## Identity correlation without PII disclosure

The 64 orphan Personal profiles were matched in memory against current Employee roots
using normalized national ID, email, phone, and birth-date fingerprints. Values were
never emitted. Every orphan had one uniquely best candidate:

| Matching fields | Orphan identities |
|---:|---:|
| 2 of 4 | 1 |
| 3 of 4 | 55 |
| 4 of 4 | 8 |

The mapping is not one-to-one: it resolves to 32 distinct current Employee IDs, with
exactly two orphan IDs per current Employee. Each current Employee has one orphan
identity from before the first destructive wipe and one from the second creation/wipe
cycle. This is a candidate recovery mapping, not authorization to mutate data. The
single two-field match and every conflicting child row still require controlled review.

## Timeline correlation

Three `TENANT_WIPED` audit events exist:

| Event time | Employee rows reported deleted | Employment rows reported deleted | Total rows reported deleted |
|---|---:|---:|---:|
| 2026-08-23 07:40:08 | 32 | 32 | 714 |
| 2026-08-23 13:02:15 | 0 | 0 | 60 |
| 2026-08-24 08:18:39 | 32 | 32 | 715 |

Exactly 32 orphan identity groups were created before the first Employee wipe and
exactly 32 more after it but before the third event. Both cohorts map pairwise to the
same 32 current Employees created on 2026-08-24 or 2026-08-25. The code path, audit
counts, creation windows, and two-to-one identity mapping independently agree.

## Child-row recovery classification

The 744 non-history rows were compared with their mapped current Employee. Exact
comparison excludes row identity and audit metadata. Natural keys use the canonical
record discriminator for each collection, such as address type, bank account number,
compliance type/document number, or family relation/name/birth date.

| Table | Exact duplicate | Same key, modified | Orphan-only key | Ambiguous key | Total |
|---|---:|---:|---:|---:|---:|
| Personal profile | 8 | 56 | 0 | 0 | 64 |
| Additional profile | 3 | 55 | 0 | 0 | 58 |
| Payroll-finance profile | 2 | 62 | 0 | 0 | 64 |
| Address | 67 | 1 | 0 | 0 | 68 |
| Bank account | 66 | 0 | 0 | 1 | 67 |
| Certification | 2 | 28 | 0 | 0 | 30 |
| Compliance | 63 | 109 | 0 | 0 | 172 |
| Education | 2 | 0 | 26 | 0 | 28 |
| Emergency contact | 30 | 0 | 0 | 0 | 30 |
| Family member | 65 | 48 | 48 | 2 | 163 |
| **Total** | **308** | **359** | **74** | **3** | **744** |

The 67 Employment history rows are all `employment_update`. Each maps to a current
Employee that already has history, but none is a semantic duplicate after ignoring
record IDs and audit timestamps. Their JSON snapshots also embed historical identity
fields. They require a dedicated history preservation/rewrite decision and must not be
blindly re-keyed or deleted.

The classification is a remediation preview, not a business truth decision. A
same-key difference may represent a correction made during a later import, while an
orphan-only key may be valid history or stale input. Only the 308 exact duplicates are
technical deletion candidates, and even those require backup-copy rehearsal and a
signed mapping/postflight before production mutation.

## Runtime trace and present impact

The destructive trace is:

```text
Platform Owner danger-zone form
-> POST /platform/tenants/<id>/clean-records or /wipe
-> _wipe_tenant_completely
-> collect Employee IDs
-> PRAGMA foreign_keys = OFF
-> delete employees
-> delete only remaining tables that physically carry tenant_id
-> commit
-> PRAGMA foreign_keys = ON
```

Relevant runtime facts:

- both POST routes call the same function and require Platform Owner;
- the function was introduced by commit `c44c1b4c`;
- affected child schemas declare Employee foreign keys but do not carry `tenant_id`;
- there is no pre-delete dependency preview, backup gate, or FK postflight;
- the UI says Employee and other tenant data will be deleted, although these Employee
  child records survive;
- no automated test covers `_wipe_tenant_completely`, either route's deletion graph,
  or the `TENANT_WIPED` postcondition;
- normal Employee services query children by the current `employee_id`, so the orphan
  rows are not rendered in normal Employee UI but remain retained in the database.

This is therefore both a data-integrity defect and a privacy/retention defect. The
historical debt is bounded to the fingerprint above, but the producer remains active.

## Safe remediation sequence

1. **P0 containment:** make both tenant wipe routes fail closed until a dependency-aware
   implementation, preview, backup/recovery gate, and exact FK postflight exist.
2. Add a disposable regression fixture proving Employee children and Employment history
   cannot survive a successful tenant wipe and that any failure rolls back atomically.
3. Generate a non-repository recovery manifest for the 64 old IDs to 32 current
   Employees, with ambiguity/conflict flags and no raw identity values.
4. Rehearse on a restored production backup copy. Treat the 308 exact duplicates,
   359 modified-key rows, 74 orphan-only rows, 3 ambiguous rows, and 67 histories as
   separate decision classes.
5. Obtain HR/data-owner decisions for conflicting and orphan-only business records and
   for Employment history preservation. Do not infer newest-wins or oldest-wins.
6. Only after explicit mutation approval: take and verify a target-native backup, apply
   a bounded transaction, run count/fingerprint checks, require zero FK violations,
   smoke Employee read/reload, and retain a tested restore path.

Production cleanup is intentionally not part of this audit.

## P0 containment follow-up

The deployed implementation at `df4637a8616f` now makes
`_wipe_tenant_completely` fail closed with
`TENANT_WIPE_CONTAINED`, keeps both routes permission-guarded and non-mutating, and
removes the destructive form from the Platform tenant-detail UI. Disposable regression
is green at 14 PASS plus 3 deployment-contract PASS. Target backup/live integrity are
`ok`, the exact 878-FK fingerprint and three historical wipe events are unchanged, and
HTTP/log postflight is green. This containment does not change historical production
data. See the
[containment evidence](20260829-tenant-wipe-p0-containment.md).

## P1 recovery rehearsal follow-up

The 2026-08-30 restricted backup-copy rehearsal generated a deterministic PII-safe
mapping manifest and proved bounded exact deletion, deduplicated orphan-only rekey, and
Employment-history parent/snapshot rewrite with full rollback. It reduces the 359
modified rows to 212 data-owner decision groups, the 74 orphan-only rows to 62 groups,
and confirms all 67 history events are unique. Production data remains unchanged and
cleanup remains HOLD. See the
[P1 recovery evidence](20260830-employee-child-fk-recovery-rehearsal.md).
