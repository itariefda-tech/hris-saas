---
title: "WORKMODE-R3 — Roster Snapshot Ownership"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R3 — Roster Snapshot Ownership

Status: implemented  
Tanggal: 23 Juli 2026

## Outcome

Employee Roster adalah pemilik Work Mode harian dan menyimpan policy version beserta immutable behavioral snapshot. Assignment, Site, dan default ONSITE tidak lagi digunakan untuk mengisi Work Mode pada write path Roster.

## Schema Additive

Kolom baru pada `employee_rosters`:

- `work_mode_policy_version_id`
- `work_mode_policy_snapshot`
- `work_mode_resolution_provenance`
- `published_at`

Kolom lama `work_mode_policy_id` dan `work_mode` dipertahankan sebagai lookup dan denormalized key.

## Explicit Write Contract

Manual Roster:

- Shift wajib explicit;
- Work Mode Policy wajib explicit;
- hanya Office, Visit, atau Remote yang tersedia pada UI operasional.

Bulk Roster:

- request ditolak sebelum dry-run jika Work Mode tidak dipilih;
- setiap candidate row mendapat policy version dan snapshot.

CSV Import:

```text
employee_id
roster_date
shift_id
work_mode_policy_id
```

Keempat kolom wajib tersedia dan bernilai valid.

Copy Roster:

- membawa `work_mode_policy_version_id` dari source Roster;
- snapshot dibangun ulang dari immutable version yang sama;
- perubahan master terbaru tidak mengubah arti source schedule.

## Snapshot Contract

`work_mode_policy_snapshot` menyimpan:

- policy ID dan policy version ID;
- version number;
- tenant dan key;
- label dan description;
- seluruh behavioral flags;
- active/effective metadata.

`work_mode_resolution_provenance` menyimpan:

- strategy;
- authoritative source;
- policy/version ID;
- write source;
- `fallback_used=false`;
- `legacy_sources_consulted=[]`;
- resolution timestamp.

## Resolver Behavior

Daily Work Plan membaca `work_mode_policy_snapshot` dari Roster. Ia tidak membaca behavioral flags dari master policy live.

Jika snapshot hilang, rusak, atau tidak cocok dengan policy/version/key Roster:

```text
work_mode_snapshot_invalid
```

Work Plan menjadi `ready=false`.

## Existing Roster Backfill

Bootstrap additive melakukan backfill hanya jika:

- Roster mempunyai policy ID;
- current version tersedia;
- key Roster cocok dengan key version.

Backfill tidak menggunakan Assignment, Site, atau synthetic ONSITE. Roster yang tidak dapat dibuktikan tetap menjadi blocker readiness.

## Lock Contract

Lock memvalidasi snapshot seluruh target sebelum update. Jika satu target invalid, operasi lock ditolak. Lock hanya mengubah approval/lock metadata dan tidak mengubah policy version atau snapshot.

## Readiness Command

```bash
.venv/bin/flask --app app:create_app \
  work-mode-roster-readiness-report --json-output
```

Report memeriksa:

- kolom R3 tersedia;
- policy ID/version/key konsisten;
- snapshot sama dengan immutable version;
- provenance valid dan tidak memakai fallback;
- Roster sudah memiliki `published_at`;
- locked Roster tetap valid.

## Rollback

Schema R3 additive dan kolom lama dipertahankan. Rollback aplikasi dapat membaca kolom lama, tetapi Roster yang dibuat setelah R3 tetap membawa snapshot.

Jangan menghapus snapshot sebelum WORKMODE-R4 selesai karena Attendance akan mewarisi contract ini.

## Deferred to R4

- policy snapshot pada immutable Attendance work instance;
- check-in dan checkout memakai snapshot yang sama;
- overnight checkout;
- manual Attendance dan correction snapshot behavior.
