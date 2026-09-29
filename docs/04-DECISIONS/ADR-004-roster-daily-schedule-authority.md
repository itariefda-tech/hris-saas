---
title: ADR-004 Roster is the daily schedule authority
document_type: decision
status: ACTIVE
module: shift-work-mode
last_verified: 2026-08-29
verified_against_commit: worktree
supersedes:
  - docs/90-ARCHIVE/legacy-documentation/work-mode/WORK_MODE_R3_ROSTER_SNAPSHOT.md
  - docs/90-ARCHIVE/completed-roadmaps/shift/SHIFT_ROTATION_CREW_OUTSOURCE_IMPLEMENTATION_DESIGN.md
code_references:
  - app.py
  - migrations/20260829_shift_scheduled_change_v1.sql
  - tests/test_shift_scheduled_change_v1.py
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

`employee_rosters` is the canonical dated schedule. The runtime resolver does not use Assignment or legacy Site Shift fallback when no roster exists; a missing dated roster remains a blocker. Rotation/Crew is a deterministic authoring/preview/batch facility whose accepted result is applied to the roster.

Shift master ownership is explicit and tenant-scoped: `EMPLOYEE`, `SITE`, or
`CLIENT`, with operational precedence Employee → Site → Client for authoring choices.
`SITE` means the canonical Site/Branch/Project identity. This ownership controls where
a Shift master may be selected; it does not become a dated schedule authority and does
not override an existing `employee_rosters` row.

Holiday Calendar is an authoring input for dated Off rosters, not a second schedule
authority. Saving an active Holiday materializes Off shifts in `employee_rosters`
for unambiguous active Assignments, updates unlocked unused rosters, and preserves
locked, published, or Attendance-consumed rosters. Reversible links retain the
previous shift for safe deactivation or archive; the resolved daily Work Plan still
reads the roster row.

`roster_publications` dan `roster_publication_items` adalah lifecycle evidence
untuk membuktikan scope/periode Roster yang telah difinalisasi. Keduanya tidak
menjadi schedule owner dan Attendance tetap membaca detail jadwal hanya dari
`employee_rosters`. Tenant dapat mengaktifkan publication gate setelah locked
Roster lama memperoleh publication backfill terkontrol.

## Consequences

Existing roster precedence, snapshot/checksum, tenant/site scope, overnight shifts, and idempotent apply are mandatory. Template/member changes do not rewrite already applied rosters implicitly.

Perubahan Crew yang direncanakan dapat memakai workflow request/preview/approval
additive, tetapi tabel workflow hanya menyimpan lifecycle dan evidence. Apply yang
sah tetap menulis perubahan akhir ke `shift_crew_memberships` dan
`employee_rosters` dalam satu transaksi. Hanya roster Rotation yang belum Final,
belum memiliki publication item, dan belum dikonsumsi Attendance yang dapat direvisi;
exception source lain harus dipertahankan dan menjadi blocker.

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
- direct recurring Crew mutation tanpa preview, separate approver, checksum, dan audit;
- global or tenant-unsafe work-mode fallback.

## Supersedes

Scattered Work Mode R0-R7 and Rotation implementation design authority statements.

## Code Evidence

Shift/roster schema in `app.py` and shift/work-mode/Rotation regression tests.
