---
title: Work Time Exception Phase 4 Reconciliation and Export Regression
document_type: evidence
status: ACTIVE
module: cross-module
concern: work-time-exception-reconciliation
environment: local-disposable-sqlite
verified_at: 2026-08-31
verified_against_commit: worktree
code_references:
  - ../../../services/work_time_exceptions.py
  - ../../../app.py
  - ../../../templates/dashboard/admin_timesheet_overtime.html
  - ../../../static/js/work_time_reconciliation_phase4.js
  - ../../../tests/test_work_time_exception_phase4.py
---

# Work Time Exception Phase 4 Reconciliation and Export Regression

Phase 4 menambahkan on-read reconciliation projection dan CSV export tanpa tabel
read model baru, mutation lintas-owner, atau aggregated history owner baru.

## Frozen contract

- Satu chain berpusat pada active Timesheet dan mengikat Attendance calculation IDs/
  contract version, Timesheet ID/version/revision, active Overtime period lock ID/
  version, approved Overtime count/amount, dan Payroll authority snapshot.
- Authority state adalah `BLOCKED`, `READY_FOR_PAYROLL`, `PAYROLL_DRAFT`,
  `PAYROLL_APPROVED_IMMUTABLE`, atau `PAYROLL_APPROVED_STALE_IMMUTABLE`.
- Approved Payroll tidak pernah ditulis ulang. Bila active lock/version berubah,
  projection hanya menunjukkan `CORRECTION_CYCLE`.
- Rekonsiliasi SO berasal dari immutable Duty Coverage evidence dan active Overtime
  calculation. SO asal/pengganti tetap Employee berbeda; `salary_transfer=false`.
- Riwayat hanya menggabungkan event existing `timesheet_histories` dan
  `overtime_histories`, maksimum 20 event per chain. Center tidak menyimpan history.
- Endpoint dan export membutuhkan `manage_policies`, `view_attendance`, dan
  `view_payroll`. Tenant/Client/Site request hanya mempersempit actor scope.

## Implemented flow

- `GET /api/work-time/reconciliation` menyediakan bounded keyset projection.
- `GET /api/work-time/reconciliation/export.csv` mengekspor maksimal 200 row dengan
  source ID/version, authority state, immutable flag, serta SO reconciliation tanpa
  email atau nama Employee.
- Binder `Rekonsiliasi` menyediakan filter periode/Client/Site/authority, KPI
  readiness, list/detail source chain, canonical history, CSV export, reload state,
  keyboard focus, retry, dan mobile layout.

## Verification

- Focused domain/API/export/immutability: 3 PASS sebelum UI closure.
- Final combined Phase 1–4, canonical Duty Coverage Compensation Phase 4, Payroll,
  dan admin/browser regression: 29 PASS, 0 FAIL, 0 SKIP dalam 197,28 detik.
- Final focused Chromium rerun: 1 PASS dalam 29,88 detik.
- 250-row keyset/performance fixture: 200 + 50 row tanpa duplicate, maksimum tiga
  SELECT, dan kurang dari 1,5 detik untuk projection call.
- Post-pagination-hardening focused Phase 4/admin/browser rerun: 9 PASS, 0 FAIL,
  0 SKIP dalam 90,54 detik.
- Final syntax, documentation, diff, dan combined regression dicatat pada roadmap
  execution log setelah final rerun.

Failure awal yang dijelaskan:

1. API fixture belum mengaktifkan entitlement Payroll sehingga secara benar ditolak
   403; fixture diperbaiki tanpa mengubah runtime permission.
2. Browser locator menemukan dua teks `#1 v1` yang valid (Timesheet dan Overtime
   lock); assertion diperjelas menjadi exact Timesheet label lalu rerun lulus.

Tidak ada assertion yang dilemahkan, migration baru, VPS, production data, Payroll
nyata, deployment, atau external export.

## Residual

Full security/concurrency/recovery suite, non-production operator pilot, hosted
environment, dan owner sign-off tetap Phase 5. Export Phase 4 sengaja dibatasi 200
row per request; bulk asynchronous reporting bukan bagian MVP ini.
