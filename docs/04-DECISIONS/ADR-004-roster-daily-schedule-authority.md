---
title: ADR-004 Roster is the daily schedule authority
document_type: decision
status: ACTIVE
module: shift-work-mode
last_verified: 2026-08-27
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R3_ROSTER_SNAPSHOT.md
  - docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
code_references:
  - app.py
  - tests/test_shift_rotation_crew_rcr1.py
  - tests/test_shift_rotation_preview_rcr2.py
---

# ADR-004 — Roster Is the Daily Schedule Authority

Status: Accepted  
Date: 2026-08-10  
Module: shift-work-mode

## Context

Shift master, work-mode policy, assignment fallback, roster, and Rotation/Crew generation can otherwise create competing schedule owners.

## Decision

`employee_rosters` is the canonical dated schedule. The resolver may use governed assignment fallback when no roster exists. Rotation/Crew is a deterministic authoring/preview/batch facility whose accepted result is applied to the roster.

`roster_publications` dan `roster_publication_items` adalah lifecycle evidence
untuk membuktikan scope/periode Roster yang telah difinalisasi. Keduanya tidak
menjadi schedule owner dan Attendance tetap membaca detail jadwal hanya dari
`employee_rosters`. Tenant dapat mengaktifkan publication gate setelah locked
Roster lama memperoleh publication backfill terkontrol.

## Consequences

Existing roster precedence, snapshot/checksum, tenant/site scope, overnight shifts, and idempotent apply are mandatory. Template/member changes do not rewrite already applied rosters implicitly.

Finalisasi baru harus atomik: completeness validation, lock/approval Roster,
publication record, immutable item snapshot, dan checksum tersimpan dalam satu
transaksi. Publication drift membuat Work Plan tidak ready ketika gate tenant aktif.

Publication key dibawa oleh Work Plan resolution provenance dan disimpan eksplisit
pada canonical `attendance_events.roster_publication_key`. Bukti publikasi dapat
dilihat dan diekspor, sementara consistency report mendeteksi missing/drifted Roster.
Republication membuat record baru dan menandai publication sebelumnya
`SUPERSEDED`; snapshot historis tidak ditimpa.

## Prohibited Legacy Paths

- a parallel rotation schedule table used directly by Attendance;
- silent overwrite of existing roster rows;
- global or tenant-unsafe work-mode fallback.

## Supersedes

Scattered Work Mode R0-R7 and Rotation implementation design authority statements.

## Code Evidence

Shift/roster schema in `app.py` and shift/work-mode/Rotation regression tests.
