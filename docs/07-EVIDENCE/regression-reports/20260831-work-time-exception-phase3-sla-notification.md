---
title: Work Time Exception Phase 3 SLA and Notification Regression
document_type: evidence
status: ACTIVE
module: cross-module
concern: work-time-exception-reconciliation
environment: local-disposable-sqlite
verified_at: 2026-08-31
verified_against_commit: worktree
code_references:
  - ../../../services/work_time_exceptions.py
  - ../../../migrations/20260831_work_time_exception_phase3_sla_outbox.sql
  - ../../../static/js/work_time_exception_phase2.js
  - ../../../app.py
  - ../../../tests/test_work_time_exception_phase3.py
---

# Work Time Exception Phase 3 SLA and Notification Regression

Phase 3 menambahkan delivery layer untuk event SLA Approval Routing tanpa memindahkan
ownership SLA, routing status, assignment, atau decision ke Work Time Center.

## Frozen operational contract

- Approval Routing tetap menghitung `due_at`, reminder, escalation, backup
  reassignment, blocked state, dan permissioned takeover.
- Duty Coverage tetap memakai `review_due_at` dan outbox miliknya sendiri.
- Work Time hanya menangkap immutable Approval Routing events ke durable in-app
  notification outbox. Tidak ada email/SMS atau external delivery.
- Recipient minimum adalah active current assignee dari step canonical. Blocked task
  memproyeksikan `approval_takeover` sebagai escalation owner tanpa mengarang user
  baru atau memperluas permission.
- Deduplikasi memakai tenant, source owner, dan immutable event ID. Satu event hanya
  membentuk satu intent kepada assignee canonical ketika event ditangkap.
- Retry memakai 1, 5, 15, 60, dan 240 menit, maksimum lima attempt, dengan recovery
  lease `processing` setelah 15 menit.
- Worker tidak auto-approve. Backup reassignment existing tetap event-audited dan
  penerimanya memperoleh notification intent sehingga bukan silent reassignment.

## Implementation evidence

- Migration additive membuat `work_time_sla_notification_outbox` dengan tenant/user/
  Approval-event foreign keys, unique delivery intent, due index, dan source index.
- `WorkTimeSlaNotificationOutbox` menangkap event reminder/reassignment/blocked/
  escalated, mengirim melalui in-app notification existing, dan mengekspos aggregate
  `pending`, `retrying`, `exhausted`, serta `delivered`.
- CLI `flask work-time-sla-process --tenant-id <id>` menjalankan owner SLA processor,
  capture, delivery, dan observability untuk satu tenant. Feature flag Approval
  Routing tetap fail closed.
- Projection/API/UI menampilkan source-owned SLA state/due-at, escalation owner, dan
  notification delivery state. Source tanpa SLA tetap `NOT_APPLICABLE`.

## Verification result

1. Phase 1–3 dan Approval Routing canonical:
   `23 PASS, 0 FAIL, 0 SKIP` dalam final rerun 71,46 detik.
2. Duty Coverage operational outbox, existing Work Time admin UI, dan Chromium Phase
   2 regression:
   `10 PASS, 0 FAIL, 0 SKIP` dalam 66,15 detik.
   Final focused Chromium rerun setelah assertion field Phase 3: `2 PASS` dalam
   34,42 detik.
3. `py_compile`, `node --check`, dan `git diff --check`: lulus.
4. Migration diaplikasikan dua kali pada disposable SQLite; `integrity_check = ok`
   dan kedua index target tersedia.

Failure awal berasal dari pemanggilan system `python3` yang tidak mempunyai pytest.
Satu browser assertion baru juga sempat memakai strict single locator untuk dua nilai
valid `NOT_APPLICABLE` (SLA dan notification). Assertion diperbaiki untuk membuktikan
dua field tersebut secara eksplisit lalu rerun lulus. Tidak ada implementation failure
dan tidak ada assertion yang dilemahkan.

Tidak ada VPS, production database, employee nyata, external notification, deployment,
atau policy mutation yang dipakai. VPS tidak diperlukan untuk membuktikan Phase 3
lokal; hosted scheduler/alert ownership tetap menjadi controlled-pilot gate Phase 5.

## Residual boundary

Phase 3 belum membentuk readiness/history/reconciliation/export. Seluruh concern
tersebut tetap Phase 4. Named hosted scheduler owner, target-environment delivery,
dan operator acceptance tetap external evidence, bukan alasan mengubah hasil lokal.
