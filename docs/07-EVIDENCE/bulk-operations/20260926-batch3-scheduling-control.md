---
title: Bulk Operations Workspace Batch 3 Evidence
document_type: evidence
status: HISTORICAL
module: employee-roster
verified_on: 2026-09-26
verified_against_commit: worktree
---

# Bulk Operations Workspace Batch 3

Batch 3 completes roadmap Phases 7–9 for local engineering. Bulk Operations now exposes
a contextual Roster command over the signed Employee selection while preserving Roster
as the only dated schedule owner.

## Implemented behavior

- The Roster tab accepts canonical Site, one date, an active shared Shift, explicit Work
  Mode, and optional notes. The command limit is 100 Employee.
- Preview reuses the native R1G Roster validator and receipt. It checks Employee and
  Assignment scope, Shift ownership, Work Mode, existing Roster, and canonical guards.
- Apply binds the batch to its actor and tenant, enforces a 30-minute lifetime, rechecks
  the source checksum, and runs all Roster inserts plus receipt completion under one
  `BEGIN IMMEDIATE` transaction.
- A canonical writer failure rolls back every row and leaves the receipt ready for a
  safe retry. Replaying an applied batch returns its stored result without duplication.
- Receipt output omits Employee email and signed tokens. The three HTTP endpoints require
  `manage_schedule` and are registered under the Roster module/menu contract.
- Existing Roster rows are preserved, so locked, Final, published, and Attendance-used
  records are not overwritten. The resulting rows remain visible in the canonical Roster
  list and resolve through the Attendance Work Plan chain.
- Desktop and 390-pixel browser flows provide labeled controls, non-color outcomes,
  loading/error/success states, dialog focus restoration, local table scrolling, and no
  browser page errors.

No migration was required. `shift_r1g_bulk_batches` remains coordination/receipt evidence
and `employee_rosters` remains the schedule projection.

## Verification

All mutation and performance coverage used disposable pytest SQLite databases and local
Flask/Chromium processes.

| Gate | Expected result |
|---|---:|
| Batch 3 route/permission, API, atomic rollback, actor/tenant, expiry, changed-reference, performance, and Chromium cases | 7 PASS, 0 FAIL, 0 SKIP |
| Batches 1–3 plus Roster bulk/list/Shift/publication/canonical downstream regression | 59 PASS, 0 FAIL, 0 SKIP |
| Rotation preview/scale and Scheduled Change compatibility regression | 19 PASS, 0 FAIL, 0 SKIP |
| 1,000-Employee signed selection fixture | PASS under 5-second budget |
| Roster command above 100 Employee | PASS: explicit HTTP 413, no truncation |
| Python compile, JavaScript syntax, and whitespace checks | PASS |
| Repository documentation validator | Batch 3 adds 0 violations; 14 pre-existing repository violations remain |

The browser scenario selected two Employees, previewed two valid Roster rows, applied
them atomically, reloaded the canonical projection, exposed the receipt, and retained a
usable modal at 390 pixels. The HTTP scenario additionally proved CSRF rejection,
idempotent replay, PII-safe receipt projection, and Attendance resolver provenance.

## Release boundary and UAT handoff

Manual UAT owner: **HR Operations product owner**.

Manual UAT status: **PENDING**. The operator should validate representative Site, Shift,
Work Mode, existing-Roster warning, apply, receipt, and Daftar Roster reload behavior in
an authorized non-production environment. Production deployment, real employee data,
and release approval were not used and remain separately authorized gates.

No unresolved P0/P1 defect was found in the local automated gate.
