---
title: "WORKMODE-R1 — Tenant-Safe Strict Resolution"
document_type: archive
status: SUPERSEDED
superseded_by: docs/05-MODULES/shift-work-mode.md
historical_only: true
do_not_use_for_implementation: true
---

> Historical only. This document is not current implementation authority.

# WORKMODE-R1 — Tenant-Safe Strict Resolution

Status: implemented behind feature flag  
Tanggal: 23 Juli 2026

## Outcome

Strict resolver tersedia tanpa synthetic policy, alias compatibility, cross-tenant policy read, atau silent ONSITE fallback. Default production behavior tetap legacy sampai feature flag diaktifkan.

## Resolution Contract

Strict resolver:

- menerima policy global atau policy milik tenant context;
- menolak policy tenant lain;
- menolak missing key/policy;
- menolak inactive policy;
- menolak key di luar vocabulary R0;
- menolak mismatch antara `work_mode` snapshot dan key policy;
- mengembalikan `ok`, `policy`, `reason_code`, `message`, dan resolution source.

Saat strict cutover aktif dan resolution gagal, Work Plan menambahkan blocker terstruktur dan `ready=false`.

## Shadow Mode

Setiap pemanggilan canonical resolver menghitung legacy dan strict result. Selama flag OFF:

- legacy result tetap dikembalikan;
- match/mismatch dihitung;
- mismatch ditulis ke logger `work_mode`;
- keputusan runtime tidak berubah.

Probe database:

```bash
.venv/bin/flask --app app:create_app \
  work-mode-strict-readiness-report --json-output
```

Scope tenant:

```bash
.venv/bin/flask --app app:create_app \
  work-mode-strict-readiness-report \
  --tenant-id <TENANT_ID> \
  --json-output
```

## Feature Flags

Aktifkan untuk tenant tertentu terlebih dahulu:

```bash
WORK_MODE_STRICT_RESOLUTION_TENANT_IDS=15,16
```

Aktifkan global hanya setelah tenant rollout lulus:

```bash
WORK_MODE_STRICT_RESOLUTION_ENABLED=true
```

Global flag mempunyai prioritas atas allowlist tenant. Menghapus kedua environment variables mengembalikan runtime ke legacy resolver tanpa menghapus data.

## Cutover Gate

Tenant hanya boleh dimasukkan allowlist jika:

- R0 blocker count nol;
- R1 shadow mismatch nol;
- test missing/unknown/inactive/cross-tenant lulus;
- Roster scheduled mempunyai policy ID dan key yang cocok;
- operator memahami bahwa strict failure akan memblokir Work Plan/Attendance readiness.

## Rollback

1. keluarkan tenant ID dari `WORK_MODE_STRICT_RESOLUTION_TENANT_IDS`;
2. atau set `WORK_MODE_STRICT_RESOLUTION_ENABLED=false`;
3. restart process;
4. jalankan strict readiness report untuk memastikan data mismatch tetap terlihat.

Rollback mengubah resolver kembali ke legacy decision. Ia tidak menghapus atau menulis ulang data.

## Deferred

- Policy version/effective dating: WORKMODE-R2.
- Immutable Roster snapshot: WORKMODE-R3.
- Immutable Attendance work instance: WORKMODE-R4.
- Enforcement behavioral flags: WORKMODE-R5.
