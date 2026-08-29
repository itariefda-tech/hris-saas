---
title: Employee-child P1-A Controlled Data-owner Decision Pack
document_type: evidence
status: ACTIVE
module: employee
concern: employee-child-fk-data-owner-decisions
environment: local-restricted-repository-mirror
verified_at: 2026-08-30
verified_against_commit: worktree
canonical_references:
  - ../../05-MODULES/employee.md
  - ../../04-DECISIONS/ADR-002-employee-identity-lifecycle-owner.md
code_references:
  - ../../../scripts/employee_child_fk_recovery.py
  - ../../../scripts/employee_child_data_owner_decision_pack.py
  - ../../../tests/test_employee_child_fk_recovery.py
---

# Employee-child P1-A Controlled Data-owner Decision Pack

## Outcome

P1-A is technically complete locally. The freshly synchronized repository database was
opened only through immutable/query-only SQLite connections. It reproduced the exact
878-violation baseline and generated a controlled private workbook for authorized
HR/data/audit-owner review.

No Employee, child, Employment, history, schema, runtime, VPS database, or production
resource was mutated. No business decision was inferred. The generated template is
correctly `IN_REVIEW` with all 278 required inputs pending.

## Bound source

- source database SHA-256:
  `2b6bb0fe3d374671ed12ee56fc84ba7110815136a539dbd80139993c5ddfc688`;
- source integrity: `ok`;
- source FK count: `878`;
- source FK fingerprint:
  `4cdc02525aa9b08e722051af885c87582baecb9a1c807b0537f8ab5524b37719`;
- recovery manifest SHA-256:
  `4a767c5d9a01f36931db452e039ed6e77851417af425b1734a5dc58c0699fe9e`;
- decision-pack manifest SHA-256:
  `356c55d4033109a68519a151ed5b93802673f93a3c8b5003dec82ae1cf8010a6`;
- untouched-template validation SHA-256:
  `fb4469712f7767f2823a450d4bd57b6c27c67772de3c862a228dcb7d71ac74ec`.

The private artifacts are retained under the ignored, mode-`0700` directory
`backups/employee_child_decision_pack_20260830/`. Each manifest/workbook/result file is
mode `0600`. The workbook contains restricted Employee values and must not be committed,
uploaded, or shared outside an approved channel.

## Decision inventory

| Class | Source rows | Review decisions | Controlled choices | Recommended boundary |
|---|---:|---:|---|---|
| Same key, modified | 359 | 212 | Keep current; restore one generated historical variant; manual field merge; defer | Keep current operationally authoritative unless the owner supplies evidence for correction |
| Orphan-only key | 74 | 62 | Restore; do not restore; defer | Restore only after HR confirms that the historical Education/Family record belongs in the current aggregate |
| Ambiguous key | 3 | 3 | Select a generated current-row candidate for review; restore as additional record; do not restore; defer | Manual case resolution only; no automatic match or mutation |
| Employment history | 67 | 1 class policy plus 67-row inventory | Preserve/rekey/rewrite snapshot; keep orphaned on hold; delete; defer | ADR-002 prefers additive preservation; destructive deletion requires explicit audit/data-owner approval |

The 308 exact duplicates are deliberately absent from owner decisions because they
remain bounded technical cleanup candidates. Their final execution still requires a
fresh source manifest and approved runbook.

## Controls

- The companion JSON manifest contains IDs, classifications, allowed choices, and
  hashes only; generation actively rejects raw database values in that manifest.
- Workbook evidence includes only the fields needed to review a case. Each displayed
  row is hash-bound to the PII-safe manifest.
- The validator rejects edited evidence, missing/duplicate rows, token mismatch,
  formulas in editable cells, choices outside the generated allowlist, invalid
  historical-variant/current-row selections, missing rationale/reviewer/date, and
  non-ISO decision dates.
- `--require-complete` fails closed while any decision is pending or deferred.
- A validated decision manifest still records
  `production_mutation_authorized=false`; review completion is not an apply command.
- The workbook, manifest, and validation output are ignored by Git and Docker.

## Verification

- recovery plus decision-pack suite: 10 PASS, 0 FAIL, 0 SKIP;
- combined recovery/decision-pack plus P0 tenant-wipe containment: 16 PASS, 0 FAIL,
  0 SKIP;
- full scoped recovery, containment, deployment-contract, Assignment identity, and
  documentation regression: 29 PASS, 0 FAIL, 0 SKIP;
- actual mirror preview: integrity and exact FK fingerprint PASS;
- actual pack generation: 212 modified, 62 orphan-only, 3 ambiguous, 67 history PASS;
- untouched workbook structural/digest validation: PASS, status `IN_REVIEW`, 278
  pending;
- actual candidate-selection validation on a temporary workbook copy: PASS for one
  generated historical variant, one orphan restore, one generated ambiguous current-row
  candidate, and the preferred preserve/rekey history policy; strict incomplete gate
  remained fail-closed with the other 274 decisions pending;
- workbook structure: exact 212/62/3/1/67 row counts, four dropdown validations, zero
  cell formulas, and very-hidden control/option sheets PASS;
- mode checks: directory `0700`; private artifacts `0600`;
- production/VPS mutation: none.

## Remaining gate

Named HR/data/audit owners must complete the private workbook. The validator must then
pass with `--require-complete`. Only after that may P1-B create a fresh disposable clone
and rehearse the exact approved combination. Production cleanup remains HOLD pending a
fresh backup, exact live fingerprint, approved decision manifest, bounded transaction,
reload smoke, rollback ownership, and explicit execution authorization.

The strict local validation command after the workbook is completed is:

```bash
.venv/bin/python scripts/employee_child_data_owner_decision_pack.py validate \
  --pack-manifest backups/employee_child_decision_pack_20260830/decision-pack-manifest.json \
  --workbook backups/employee_child_decision_pack_20260830/employee-child-data-owner-decision-pack.xlsx \
  --result backups/employee_child_decision_pack_20260830/approved-decision-manifest.json \
  --require-complete
```

This command validates and seals decisions only; it does not mutate a database.
