---
title: Work Time Exception Phase 5 Local Verification and Synthetic Pilot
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
  - ../../../tests/test_work_time_exception_phase5.py
  - ../../../tests/test_work_time_exception_phase4.py
---

# Work Time Exception Phase 5 Local Verification and Synthetic Pilot

Phase 5 local gates menguji Center dan seluruh owner/downstream yang langsung
terdampak. Evidence ini bukan Product/HR/Operations/Payroll acceptance dan tidak
mengizinkan external rollout.

## Verification matrix

Final combined command mencakup:

- Work Time Exception/Reconciliation Phase 1–5;
- Approval Routing foundation/SLA/takeover;
- canonical Timesheet DS-3, Overtime DS-4, dan Payroll DS-5;
- Duty Coverage Compensation Phase 1–6;
- API, tenant/Client/Site scope, permission, IDOR, CSRF, read-only method;
- database constraints, immutable evidence, stale authority, retry/recovery;
- browser hard reload, mobile, keyboard/focus, failure/retry;
- concurrency, performance/keyset, migration, backup, dan restore.

Hasil: **90 PASS, 0 FAIL, 0 SKIP dalam 521,78 detik**.

Setelah operational CLI test ditambahkan, final focused Phase 5 rerun menghasilkan
**4 PASS, 0 FAIL, 0 SKIP dalam 16,53 detik**.

Syntax `py_compile`, JavaScript `node --check`, `git diff --check`, serta validasi
364 Markdown juga lulus tanpa broken link, duplicate authority, atau metadata issue.

## Concurrency, duplicate, retry, dan recovery

- [x] Dua worker menangkap tiga immutable Approval SLA events secara concurrent;
      unique source-event contract menghasilkan tepat tiga outbox row.
- [x] Duplicate Approval event dengan dedupe key sama ditolak dan tidak membentuk
      delivery intent baru.
- [x] Dua delivery worker memproses row yang sama melalui CAS claim; tepat tiga
      notification terkirim sekali, tanpa domain write atau auto-approval.
- [x] Retry/backoff 1/5/15/60/240 menit, attempt limit, exhausted metrics, dan stale
      processing lease recovery tetap hijau dari Phase 3 regression.
- [x] Stale Timesheet/Overtime authority terhadap approved Payroll menghasilkan
      `PAYROLL_APPROVED_STALE_IMMUTABLE` + `CORRECTION_CYCLE`, bukan rewrite.

## Persisted delivery migration and restore

- [x] Migration SLA outbox diaplikasikan ulang dua kali secara idempoten.
- [x] Native SQLite backup menyimpan tiga pending delivery intents.
- [x] Restored database lulus `integrity_check=ok` dan zero foreign-key error.
- [x] Worker pada restored database melanjutkan tiga pending intents sampai delivered.
- [x] Tenant-scoped `work-time-sla-process` menjalankan source SLA, capture,
      delivery, dan observability dengan `auto_approved=0` serta exhausted=0.

## Controlled synthetic operator pilot

Scenario menggunakan data sintetis/disposable dan dua Employee berbeda.

- [x] Operator dapat melihat SO asal 19 hadir dari 20 scheduled day dan satu absence.
- [x] Operator dapat melihat SO pengganti 21 hadir dari 21 scheduled day.
- [x] Operator dapat menelusuri Attendance IDs, Timesheet version, Overtime lock
      version, Duty Coverage case/evidence, request, dan calculation.
- [x] Operator melihat tepat satu coverage Overtime amount Rp800.000.
- [x] Operator melihat `compensation_owner=overtime` dan `salary_transfer=false`.
- [x] Kedua Payroll draft dapat ditelusuri ke authority snapshot canonical.
- [x] Reload/browser/mobile/retry dan CSV tenant-safe telah dibuktikan Phase 4.

Pilot ini otomatis dan sintetis. Ia membuktikan technical/operator explanation flow,
tetapi bukan human acceptance pada tenant/site target.

## Explained failures

1. Phase 4 API fixture awal ditolak 403 karena entitlement Payroll belum diaktifkan;
   fixture diperbaiki tanpa melonggarkan runtime permission.
2. Browser strict locator awal cocok ke Timesheet dan Overtime lock sekaligus;
   assertion diperjelas dan rerun lulus.
3. CLI test awal menjalankan full `_init_db()` terhadap fixture Approval Routing
   minimal yang sengaja tidak memiliki seluruh legacy Client columns. Test harness
   kemudian hanya mendaftarkan CLI pada fixture disposable. Runtime, migration, dan
   assertion tidak dilemahkan.

## External acceptance gate

- [ ] Product sign-off.
- [ ] HR sign-off.
- [ ] Operations sign-off.
- [ ] Payroll sign-off.
- [ ] Named hosted scheduler/alert owner.
- [ ] Controlled target-environment operator run dengan data non-production.

VPS, production database, real Employee/Attendance/Payroll data, deployment, dan
external notification tidak digunakan. External rollout tetap **HOLD**.
