---
title: Work Time Exception and Reconciliation Center Roadmap
document_type: execution
status: ACTIVE
module: cross-module
concern: work-time-exception-reconciliation
owner: time-review
last_verified: 2026-08-31
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/duty_coverage.py
  - services/work_time_exceptions.py
  - tests/test_work_time_exception_phase1.py
  - static/js/work_time_exception_phase2.js
  - templates/dashboard/admin_timesheet_overtime.html
  - tests/test_work_time_exception_phase2.py
  - migrations/20260831_work_time_exception_phase3_sla_outbox.sql
  - tests/test_work_time_exception_phase3.py
  - static/js/work_time_reconciliation_phase4.js
  - tests/test_work_time_exception_phase4.py
  - tests/test_work_time_exception_phase5.py
  - docs/04-DECISIONS/ADR-004-roster-daily-schedule-authority.md
  - docs/04-DECISIONS/ADR-005-attendance-payroll-authority.md
  - docs/05-MODULES/attendance.md
  - docs/05-MODULES/timesheet-overtime.md
  - docs/05-MODULES/payroll.md
---

# Work Time Exception and Reconciliation Center Roadmap

Tanggal rancangan: 2026-08-31

Status: **PHASE 0–4 COMPLETE; PHASE 5 LOCAL GATES COMPLETE — EXTERNAL SIGN-OFF PENDING**

## 1. Tujuan

Menyediakan satu inbox operasional untuk menemukan alasan Work Time atau Payroll
belum siap, menunjukkan owner dan next action, lalu deep-link ke modul canonical.
Center ini adalah read model/projection dan orchestration surface, bukan domain owner
baru dan bukan jalur mutation paralel.

## 2. Masalah yang Diselesaikan

Operator saat ini harus berpindah antara Roster, Penggantian, Attendance, Timesheet,
Overtime, Approval, dan Payroll untuk menemukan blocker. Data dan workflow canonical
sudah tersedia, tetapi belum ada projection terpadu yang menjawab:

- employee/periode mana yang belum siap;
- blocker berasal dari owner mana;
- siapa next owner;
- apakah evidence stale, pending, rejected, atau locked;
- action canonical mana yang aman dilakukan;
- apakah Payroll sudah boleh memakai authority final.

## 3. Boundary Arsitektur

```text
Roster / Duty Coverage / Attendance / Timesheet / Overtime / Payroll
  -> tenant-scoped exception projection
  -> operator inbox, detail, SLA, dan deep-link
  -> action tetap dijalankan oleh endpoint owner canonical
```

Invariant:

- [x] Tidak ada duplicate owner untuk status atau calculation.
- [x] Center tidak menulis Roster, Attendance, Timesheet, Overtime, atau Payroll.
- [x] Setiap exception mengikat owner type, canonical record ID, version/revision,
      tenant/Client/Site, source-updated-at, dan resolution state.
- [x] Browser tidak menentukan tenant/scope/owner sebagai authority.
- [x] Resolution dibuktikan dengan reload canonical state, bukan tombol fake success.
- [x] ADR-004 dan ADR-005 tetap dipertahankan.

## 4. MVP Exception Catalog

| Exception | Canonical owner | Next action awal |
| --- | --- | --- |
| Missing check-in/checkout | Attendance | Review/correction Attendance |
| No-show atau unpaid absence belum final | Attendance/Leave | Finalisasi disposition |
| Duty Coverage belum memiliki replacement | Duty Coverage | Pilih kandidat/consent |
| Coverage evidence blocked atau stale | Attendance/Timesheet/Overtime | Perbaiki owner yang ditunjuk |
| Timesheet draft/rejected/stale | Timesheet | Submit/review/reopen |
| Overtime pending/rejected/ineligible | Overtime | Review/reject/correction |
| Overtime period belum locked | Overtime | Selesaikan request lalu lock |
| Payroll authority stale/missing | Payroll consumer | Reconcile upstream authority |
| Approved Payroll immutable | Payroll | Buat correction cycle, jangan rewrite |

## 5. Target UX

Parent workspace yang direkomendasikan:

```text
Work Time Review
├── Perlu Ditangani   -> exception inbox + filter + SLA
└── Rekonsiliasi      -> Siap Payroll filter, per-employee source chain,
                         canonical owner history, dan export
```

Setiap detail wajib menunjukkan:

- employee, period, Client, Site;
- severity dan usia exception;
- canonical owner dan source/version;
- human-readable blocker;
- next owner dan deep-link;
- audit/history;
- retry/reload state;
- perbedaan current versus expected authority.

## 6. Roadmap Phase

### Phase 0 — Contract dan Ownership Audit

- [x] Inventaris exception/error code aktif per owner.
- [x] Bekukan severity, lifecycle, deduplication key, SLA, dan resolution contract.
- [x] Putuskan projection on-read versus persisted read model.
- [x] Audit permission dan Approval Routing integration.
- [x] Tetapkan performance target dan retention.

Keputusan Phase 0 dibekukan pada 2026-08-31 dan dibuktikan dalam
[contract/ownership audit](../../07-EVIDENCE/regression-reports/20260831-work-time-exception-phase0-contract-audit.md):

- MVP memakai bounded **on-read projection** tanpa tabel exception, migration,
  background sync, atau status resolution baru;
- `exception_key` stabil tidak membawa PII dan terpisah dari `source_revision`;
- lifecycle MVP hanya `OPEN` dan computed `RESOLVED`; tidak ada dismiss/resolve
  mutation atau escalation paralel;
- severity adalah `BLOCKER`, `ACTION_REQUIRED`, atau `WARNING`; readiness `READY`
  bukan exception;
- SLA hanya diproyeksikan bila canonical owner sudah memiliki `due_at`; exception
  lain memakai `NOT_APPLICABLE`, bukan deadline buatan Center;
- tenant/Client/Site selalu berasal dari actor dan row canonical. Filter request hanya
  boleh mempersempit scope;
- Work Time read memakai permission existing; Payroll readiness/reconciliation wajib
  `view_payroll`, Attendance detail wajib `view_attendance`, dan Center tidak memberi
  mutation permission baru;
- default page 50, maksimum 200, keyset cursor, maksimum 12 SELECT per page, tanpa
  per-row query, target p95 lokal kurang dari 1,5 detik pada 1.000 Employee/31 hari;
- tidak ada retention baru karena projection tidak disimpan. History/retention tetap
  milik owner canonical.

### Phase 1 — Tenant-safe Read Projection

- [x] Implementasikan query/service projection tanpa domain mutation.
- [x] Tambahkan stable exception key dan source revision.
- [x] Implementasikan filter tenant/Client/Site/period/owner/severity.
- [x] Buktikan bounded query dan no N+1 pada dataset representatif.
- [x] Tambahkan permission/IDOR/read-only method negative tests; CSRF tidak berlaku
      pada GET dan POST ditolak `405`.

Hasil lokal Phase 1:

- service `WorkTimeExceptionProjection` membaca source canonical secara bounded;
- endpoint `GET /api/work-time/exceptions` hanya tersedia untuk Work Time admin yang
  memiliki permission existing;
- owner Duty Coverage, Attendance, Timesheet, Overtime evidence/request/period,
  Payroll, dan Approval Routing dinormalisasi tanpa menulis balik;
- Employee self-service, cross-tenant Client filter, invalid period/cursor/owner/
  severity, dan method mutation fail closed;
- Payroll dan Attendance rows tidak muncul tanpa permission view masing-masing;
- keyset pagination tidak menduplikasi row, key tetap stabil saat source revision
  berubah, dan query menggunakan maksimum 12 SELECT tanpa per-row lookup;
- fixture 1.000 Employee/Timesheet source memenuhi response maksimum 200 dalam
  target kurang dari 1,5 detik serta menghasilkan nol database change.

Evidence: [Phase 1 regression report](../../07-EVIDENCE/regression-reports/20260831-work-time-exception-phase1-read-projection.md).

### Phase 2 — Operator Inbox dan Detail

- [x] Buat binder `Perlu Ditangani` sebagai current-state inbox. `Siap Payroll` dan
      `Riwayat` tetap Phase 4 karena contract Phase 0 tidak menyimpan resolution;
      placeholder/fake success tidak dibuat.
- [x] Tampilkan blocker, next owner, source/revision, dan deep-link canonical.
- [x] Tambahkan desktop/mobile/loading/empty/error/retry states.
- [x] Buktikan reload, hard refresh, keyboard, focus, dan ARIA.
- [x] Jangan tampilkan action yang akan ditolak backend; Phase 2 tidak memiliki
      mutation action sama sekali.

Hasil lokal Phase 2:

- tab ketiga `Perlu Ditangani` ditambahkan ke binder Work Time tanpa mengubah owner
  Timesheet atau Overtime;
- operator dapat memfilter periode, Client, Site, owner, dan severity, refresh current
  state, serta memakai keyset `Muat berikutnya`;
- list dan detail menunjukkan severity, source ID/revision, Employee/periode,
  Client/Site, SLA, next owner, dan safe canonical deep-link;
- selected exception bertahan pada hard reload melalui PII-free `exception_key`;
- `Escape` dari detail mengembalikan focus ke row, status memakai live region,
  error menyediakan retry, dan mobile 390px tidak overflow;
- audit trail tetap dibuka pada owner canonical. Center tidak mengarang history atau
  menyediakan resolve/dismiss button.

Evidence: [Phase 2 UI/browser report](../../07-EVIDENCE/regression-reports/20260831-work-time-exception-phase2-operator-inbox.md).

### Phase 3 — SLA, Escalation, dan Notification

- [x] Gunakan notification/outbox dan Approval Routing existing.
- [x] Tambahkan due-at, overdue, escalation owner, dan deduplication.
- [x] Tidak ada auto-approval atau silent reassignment.
- [x] Buktikan retry/backoff dan exhausted-failure observability.

Hasil lokal Phase 3:

- SLA, reminder, escalation, backup reassignment, blocked state, dan takeover tetap
  dimiliki Approval Routing; Duty Coverage tetap memakai SLA/outbox canonical sendiri;
- durable outbox additive hanya menangkap immutable event Approval Routing dan
  mengirim notification in-app kepada active current assignee;
- intent dideduplikasi oleh tenant/source event, retry dibatasi lima attempt
  dengan backoff 1/5/15/60/240 menit dan stale-processing recovery 15 menit;
- backup reassignment tetap event-audited dan menghasilkan notification intent;
  blocked task menunjuk capability `approval_takeover` tanpa silent user reassignment;
- projection/UI menampilkan due-at, overdue, escalation owner, serta delivery state
  `NOT_QUEUED`, `RETRYING`, `EXHAUSTED`, atau `DELIVERED`;
- CLI tenant-scoped menjalankan source SLA, capture, delivery, dan metrics tanpa
  auto-approval atau external channel.

Evidence: [Phase 3 SLA/notification report](../../07-EVIDENCE/regression-reports/20260831-work-time-exception-phase3-sla-notification.md).

### Phase 4 — Reconciliation dan Export

- [x] Tampilkan chain Attendance -> Timesheet -> Overtime -> Payroll.
- [x] Tambahkan reconciliation SO asal/pengganti tanpa transfer gaji semu.
- [x] Export tenant-safe dengan source ID/version dan status authority.
- [x] Approved Payroll tetap immutable.

Hasil lokal Phase 4:

- on-read projection baru mengikat Attendance source, Timesheet version/revision,
  active Overtime lock/version dan approved calculation, serta Payroll authority;
- state membedakan blocked, ready for Payroll, draft Payroll, approved immutable,
  dan approved-stale immutable yang hanya mengarahkan correction cycle;
- rekonsiliasi immutable Duty Coverage/Overtime membuktikan SO asal 19/20 dan SO
  pengganti 21/21 plus satu amount Overtime, dengan `salary_transfer=false`;
- canonical Timesheet/Overtime history ditampilkan tanpa menyimpan aggregated history;
- CSV maksimal 200 row membawa source ID/version dan immutable marker, tanpa email/
  nama Employee, dengan tenant/Client/Site scope dari actor;
- binder `Rekonsiliasi` mendukung readiness filter, detail, export, hard reload,
  keyboard/focus, error/retry, serta mobile 390px.

Evidence: [Phase 4 reconciliation/export report](../../07-EVIDENCE/regression-reports/20260831-work-time-exception-phase4-reconciliation-export.md).

### Phase 5 — Full Verification dan Controlled Pilot

- [x] Jalankan unit/API/integration/database/regression/browser/security.
- [x] Uji concurrency, stale revision, duplicate event, retry, dan recovery.
- [x] Rehearsal migration/backup/restore bila memakai persisted projection.
- [x] Pilot non-production dengan data sintetis dan operator checklist.
- [ ] Product/HR/Operations/Payroll sign-off sebelum rollout eksternal.

Hasil lokal Phase 5:

- combined Center Phase 1–5, Approval Routing, canonical Timesheet/Overtime/Payroll,
  dan Duty Coverage Compensation Phase 1–6 menghasilkan 90 PASS tanpa FAIL/SKIP;
- concurrent capture dan CAS delivery membuktikan tiga SLA event menghasilkan tepat
  tiga notification sekali, sementara duplicate source event tidak menambah intent;
- native SQLite backup/restore mempertahankan pending outbox dan worker restored
  menyelesaikan delivery dengan integrity/FK check hijau;
- tenant-scoped operational CLI membuktikan source SLA → capture → delivery →
  observability dengan `auto_approved=0`;
- controlled synthetic pilot membuktikan operator dapat menjelaskan 19/20 versus
  21/21, satu Rp800.000 Overtime, source versions, `salary_transfer=false`, dan
  Payroll authority state;
- external rollout tetap HOLD sampai named Product/HR/Operations/Payroll sign-off,
  hosted scheduler/alert owner, dan target-environment operator run tersedia.

Evidence: [Phase 5 local verification/pilot](../../07-EVIDENCE/regression-reports/20260831-work-time-exception-phase5-local-verification-pilot.md).

## 7. Explicit Non-scope

- calculation engine baru;
- direct mutation lintas owner;
- auto-correction Attendance;
- auto-approval Timesheet/Overtime/Payroll;
- pengganti Approval Routing;
- payroll formula baru;
- staffing forecast atau optimization engine;
- `EXTRA_DAY_RATE`.

## 8. Definition of Done

- [x] Projection tidak menjadi duplicate domain owner.
- [x] Semua exception memiliki stable source/version dan next owner.
- [x] Tenant isolation, permission, audit, reload, dan retry terbukti.
- [x] Operator dapat menjelaskan kenapa employee/periode belum siap Payroll.
- [x] Resolution hanya terjadi setelah canonical state benar-benar berubah.
- [x] Query/performance bounded pada volume target.
- [x] Canonical docs dan evidence diperbarui.
- [x] PASS/FAIL/SKIP dan residual gap dilaporkan.

## 9. Prioritas Sesudah MVP

1. Work-Hour Safety & Fatigue Guard (`rest_enforced`, waiver, alert).
2. Overtime Policy Governance (draft/publish/archive/four-eyes/simulation).
3. Approval SLA & substitute approver memakai routing existing.
4. `EXTRA_DAY_RATE` sebagai contract freeze Overtime terpisah.
5. Coverage analytics dan staffing forecast setelah data operational stabil.

## 10. Execution Log

| Tanggal | Phase | Status | Hasil | Verification | Residual |
| --- | --- | --- | --- | --- | --- |
| 2026-08-31 | Phase 0 | COMPLETE | Contract on-read, stable key/revision, computed resolution, source-owned SLA, permission, performance, dan retention boundary dibekukan. | Read-only code/schema/ADR audit dan docs validation | Persisted projection, dismiss, escalation, dan SLA buatan ditolak dari MVP. |
| 2026-08-31 | Phase 1 | COMPLETE_LOCAL | Additive read-only service dan GET API menggabungkan exception canonical secara tenant-safe tanpa schema atau domain mutation. | Focused 4 PASS; canonical Timesheet/Overtime/Payroll/Approval regression bersama Phase 1: 23 PASS, 0 FAIL, 0 SKIP | Belum ada operator UI; browser/mobile/accessibility menjadi Phase 2. |
| 2026-08-31 | Phase 2 | COMPLETE_LOCAL | Menambahkan tab `Perlu Ditangani`, filter, current-state list/detail, canonical deep-link, reload selection, mobile, keyboard/focus, loading/empty/error/retry. Tidak ada mutation action. | Phase 1–2 + existing UI focused: 9 PASS; final Phase 2 browser/static rerun: 2 PASS; combined owner regression: 28 PASS, 0 FAIL, 0 SKIP dalam 148,59 detik | `Siap Payroll`, aggregated history, dan reconciliation/export tetap Phase 4 sesuai frozen on-read contract. |
| 2026-08-31 | Phase 3 | COMPLETE_LOCAL | Source-owned SLA diproyeksikan bersama escalation owner dan durable in-app delivery state. Approval events ditangkap idempoten; retry/backoff, lease recovery, exhausted metrics, dan non-silent audited reassignment terbukti tanpa auto-approval. | Phase 1–3 + Approval Routing: 23 PASS; Duty Coverage/UI/browser regression: 10 PASS; migration rerun/integrity, syntax, dan diff checks lulus, 0 FAIL/SKIP | Hosted scheduler/alert dan target delivery tetap Phase 5 controlled pilot; reconciliation/export menjadi Phase 4. |
| 2026-08-31 | Phase 4 | COMPLETE_LOCAL | Menambahkan read-only authority chain, ready/blocked/immutable state, canonical history, SO 19/20 versus replacement 21/21 reconciliation, dan tenant-safe CSV tanpa salary transfer atau Payroll rewrite. | Final combined 29 PASS dalam 197,28 detik; focused Chromium 1 PASS; 250-row keyset/performance 1 PASS; syntax/docs checks green, 0 FAIL/SKIP | Full security/concurrency/recovery dan controlled operator pilot tetap Phase 5. |
| 2026-08-31 | Phase 5 | LOCAL_GATES_COMPLETE | Full regression, concurrent/duplicate/retry/recovery, persisted outbox migration/backup/restore, operational CLI, dan controlled synthetic operator pilot selesai lokal. | Combined 90 PASS dalam 521,78 detik; final focused Phase 5 4 PASS; syntax/JS/docs/diff green, 0 FAIL/SKIP | External Product/HR/Operations/Payroll sign-off, hosted scheduler owner, dan target operator pilot masih wajib sebelum rollout. |
