---
title: Employee-child FK Conflict-aware Recovery Rehearsal
document_type: evidence
status: ACTIVE
module: employee
concern: employee-child-fk-conflict-aware-recovery
environment: local-restricted-backup-copy
verified_at: 2026-08-30
verified_against_commit: worktree
canonical_references:
  - ../../05-MODULES/employee.md
  - ../../04-DECISIONS/ADR-001-tenant-scoped-saas-authority.md
  - ../../04-DECISIONS/ADR-002-employee-identity-lifecycle-owner.md
code_references:
  - ../../../scripts/employee_child_fk_recovery.py
  - ../../../tests/test_employee_child_fk_recovery.py
---

# Employee-child FK Conflict-aware Recovery Rehearsal

## Outcome

P1 conflict-aware recovery preview and disposable rehearsal are complete. The source
was the mode-`0600` production deployment backup from the P0 containment release. It
was copied into `backups/employee_child_recovery_20260830/`, which is excluded from Git
and Docker, and opened with SQLite immutable/query-only semantics for manifest
generation. Mutation scenarios used separate disposable copies only.

No production database, runtime, schema, Employee, Employment, child record, history,
or audit event was mutated. No raw name, email, phone, address, national/tax identifier,
bank account, family identity, or document number is present in the repository evidence
or generated manifest.

## Source and manifest controls

- source database SHA-256:
  `4aa804b762c3583d8ae503a7c3c2c6dd25ad8ae0f731be95f4686859a650ad73`;
- source integrity: `ok`;
- source FK count: 878;
- source FK fingerprint:
  `4cdc02525aa9b08e722051af885c87582baecb9a1c807b0537f8ab5524b37719`;
- mapped identity: 64 old Employee IDs to 32 current Employee IDs;
- manifest SHA-256:
  `6efd5b318d639acac9f45e4bd6ce23d4513c5e57118f9999f4f7631523c0ca71`;
- manifest and result artifacts: mode `0600`, digest-verified;
- manifest output uses internal numeric IDs, classifications, field names, and hashes
  only; raw sensitive values are actively scanned and rejected.

The source checksum still matches the manifest after all scenarios. Every rollback copy
returned to `integrity=ok`, 878 FK violations, and the exact source FK fingerprint.

## Decision matrix

| Class | Source rows | Decision units | Rehearsal result | Production decision |
|---|---:|---:|---|---|
| Exact duplicate | 308 | 308 bounded rows | Commit on disposable copy passed; FK 878 -> 570; current Employee aggregate unchanged | Technical cleanup candidate after final manifest revalidation and approved production runbook |
| Same key, modified | 359 | 212 target/key groups | Preview only; no mutation scenario offered | Data owner must choose current vs historical value; never auto-overwrite |
| Orphan-only key | 74 | 62 target/key groups | 62 bounded rekeys plus 12 redundant deletes passed in-transaction; FK 878 -> 496 after including exact cleanup; full rollback passed | HR/data owner must confirm whether historical Education/Family data should be restored |
| Ambiguous key | 3 | 3 manual cases | Preview only; every row has two current-key matches | Manual resolution required; automation prohibited |
| Employment history | 67 | 67 unique events | 67 rekeys plus 140 embedded snapshot identity rewrites passed in-transaction; FK 878 -> 744; full rollback passed | Preserve/rekey is architecturally preferred, but audit/history owner approval is required |

The FK figures for orphan-only and history are independent scenario measurements. If
the exact, deduplicated orphan-only, and history policies were all approved and applied
successfully, the arithmetic residual would be 362 violations: 359 modified rows plus
3 ambiguous rows. Zero FK is therefore impossible without explicit resolution of those
remaining cases.

## Modified-row analysis

The 359 rows collapse into 212 business-key decision groups:

- 147 groups contain both historical incarnations, covering 294 rows;
- 80 of those pairs have the same historical payload;
- 67 pairs have different historical payloads and therefore represent three versions
  when the current row is included;
- 65 groups contain one historical row.

Affected groups are Personal, Additional, Payroll-Finance, Address, Certification,
Compliance, and Family. The dominant changed fields are Compliance status, Payroll
effective date, Compliance notes, Personal email, Additional notes, Family dependency,
PTKP status, and Certification notes/order. Field names are evidence only; values are
not included.

Recommended policy boundary: keep the current row operationally authoritative until a
data owner explicitly approves a field-level correction. Historical payloads must not
be silently copied over current Employee data.

## Orphan-only analysis

The 74 rows consist of 26 Education and 48 Family rows. They form 62 unique target/key
groups:

- 50 groups have one historical row;
- 12 Education groups have two old-incarnation rows with identical payload hashes.

The rollback rehearsal first removed the 308 exact duplicates in-transaction, re-keyed
one representative for each of the 62 orphan-only groups, and deleted the 12 redundant
Education rows. FK count reached 496 exactly, integrity remained `ok`, and rollback
restored the source fingerprint and current Employee aggregate. This proves technical
feasibility, not business correctness.

## Employment-history analysis

All 67 history rows are unique semantic events. Each has exactly one current active
Employment candidate, and none duplicates current Employee history. Re-keying the row
therefore requires both parent columns plus embedded snapshot identity to converge.
The rehearsal rewrote 140 `employee_id`/Employment identity fields inside snapshot JSON,
reduced FK count by the expected 134 violations, kept integrity `ok`, and then rolled
back to the exact baseline.

ADR-002 makes additive history preservation preferable to deletion. Approval is still
required because snapshot rewriting changes audit evidence representation and the
historical actor/user references were not remapped by this phase.

## Automated verification

The generator/rehearsal suite passed 7 tests with 0 FAIL and 0 SKIP. It proves:

- deterministic manifest generation;
- expected-baseline fail-closed behavior;
- raw PII exclusion and mode-`0600` output;
- bounded exact-duplicate commit on a disposable copy;
- exact-duplicate rollback;
- orphan-only deduplicated merge rollback;
- history parent/snapshot rewrite rollback.
- refusal to mutate the source database, a hardlink/symlink target, production data
  roots, or any target lacking explicit disposable-copy confirmation.

The combined P1 plus P0 containment run passed 13 tests with 0 FAIL and 0 SKIP.

## Artifacts and recovery boundary

Private ignored artifacts are retained locally under
`backups/employee_child_recovery_20260830/`:

- immutable source backup copy;
- PII-safe actionable mapping manifest;
- exact-delete rollback and commit-copy results;
- orphan-only merge rollback result;
- history rewrite rollback result;
- disposable scenario databases.

They are not committed or included in a Docker image. Production mutation remains
HOLD. A production run requires a freshly verified backup, manifest regeneration
against the live fingerprint, explicit class-by-class approval, bounded transaction,
zero unexplained delta, Employee reload smoke, and tested restore ownership.
