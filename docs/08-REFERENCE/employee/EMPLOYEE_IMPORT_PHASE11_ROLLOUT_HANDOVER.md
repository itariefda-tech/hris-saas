---
title: Employee Import XLSX Phase 11 Controlled Rollout and Handover
document_type: runbook
status: ACTIVE
module: employee
last_verified: 2026-08-16
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/employee/import_operations.py
  - tests/test_employee_import_phase11_controlled_rollout.py
  - docs/08-REFERENCE/employee/EMPLOYEE_IMPORT_PHASE10_OPERATOR_RUNBOOK.md
---

# Employee Import XLSX — Phase 11 Controlled Rollout dan Handover

Dokumen ini memisahkan gate yang terbukti lokal dari aktivitas environment nyata.
Create-only, draft-only, no-provisioning, tenant isolation, dan atomic commit tidak
boleh diubah selama rollout.

## Global kill switch dan fitur independen tenant

Default aplikasi adalah off. Environment hanya memiliki global emergency switch:

```text
EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=1
```

Aktivasi tenant dilakukan oleh Platform Owner melalui `Owner Console -> Tool Builder
-> Fitur Independen -> Bulk Import Employee (XLSX)`. Toggle disimpan exact per tenant,
default off untuk tenant baru, dan tidak diwariskan dari paket Pro, Pro Plus, atau
Enterprise. Flag global off tetap menutup template, upload, dan commit untuk semua
tenant tanpa menghapus pilihan toggle tenant. Workspace, batch detail/issues/error
workbook/result, dan Employee detail tetap read-only untuk investigasi.

Launcher canonical `npm run dev` / `npm run dev:flask` membaca global switch tersebut
secara eksplisit dari `.env` pada Mac/Linux dan Windows. Environment variable yang
sudah diberikan oleh deployment tetap menang atas nilai `.env`; launcher tidak
memuat key lain secara generik.

Urutan aktivasi:

1. Konfirmasi `tenant_id`, package/module, permission actor, backup owner, incident
   owner, dan change window.
2. Set flag global true, lalu aktifkan hanya satu tenant internal melalui Fitur
   Independen di Owner Console.
3. Restart/reload deployment sesuai platform dan verifikasi tenant lain tetap 404
   `EMPLOYEE_IMPORT_DISABLED` untuk tiga endpoint mutation.
4. Jalankan report sebelum pilot:

   ```bash
   flask employee-import-rollout-report --tenant-id <TENANT_ID>
   ```

5. Pilot maksimal 25 Employee memakai template baru dan data non-production.
6. Verifikasi seluruh hasil draft/inactive, audit count, error rate, staging cleanup,
   transaction duration, dan no user/assignment/payroll side effect.
7. Hanya tambah tenant berikutnya setelah sign-off pilot sebelumnya.

Hard limit tetap 500 Employee, 2.500 child rows, dan 10 MiB. Phase 11 tidak menaikkan
limit karena evidence Phase 10 sudah memenuhi target pada limit tersebut.

## Metrics dan alert operator

`employee-import-rollout-report` mengeluarkan count status, committed Employee,
validation/commit/transaction duration, error rate, audit count, cleanup due, stale
COMMITTING, dan alert berikut:

- `STALE_COMMITTING`;
- `CLEANUP_DUE`;
- `COMMIT_FAILURE_PRESENT`;
- `VALIDATION_BUDGET_EXCEEDED`;
- `COMMIT_BUDGET_EXCEEDED`;
- `COMMIT_AUDIT_MISSING`.

`ready_for_pilot_review=true` hanya berarti gate otomatis report bersih; nilai itu
bukan approval rollout.

## Backup dan restore rehearsal

Gate lokal SQLite:

```bash
flask employee-import-backup-restore-rehearsal --tenant-id <TENANT_ID>
```

Command melakukan online backup ke file sementara, restore ke database disposable,
`PRAGMA integrity_check`, foreign-key check, dan tenant row-count comparison. File
sementara dihapus setelah command. `production_environment_proven` selalu false.

Sebelum staging/production, operator environment wajib menjalankan mekanisme backup
native platform/database, restore ke target disposable terpisah, integrity/query
parity, dan mencatat lokasi evidence serta recovery time. Jangan menganggap rehearsal
SQLite sebagai bukti PostgreSQL.

## Rollback dan incident response

1. Set flag global off dan reload deployment.
2. Pastikan template/upload/commit menghasilkan `EMPLOYEE_IMPORT_DISABLED`.
3. Biarkan history/result read-only; jangan menghapus Employee hasil commit.
4. Jalankan rollout report dan stale report.
5. Ikuti safe recovery pada
   `EMPLOYEE_IMPORT_PHASE10_OPERATOR_RUNBOOK.md`; gunakan `--apply` hanya untuk
   `RESET_RETRYABLE`.
6. Reconcile batch committed terhadap created-record trace dan audit. Jangan replay
   atau delete manual tanpa incident owner.

## Retention dan ownership

- Raw staging TTL: 24 jam atau cleanup setelah commit.
- Medical Notes permanen tetap mengikuti keputusan legal/product terpisah.
- Application owner: Employee domain owner.
- Database/backup owner: wajib diisi per environment.
- Incident commander dan on-call contact: wajib diisi sebelum staging/production.
- Product/HR sign-off: wajib menerima create-only, draft-only, dan no-provisioning.

## Rollout evidence template

| Field | Nilai wajib |
| --- | --- |
| Environment | development / staging / production |
| Tenant ID | exact integer |
| Change window | timezone + start/end |
| Flag state | global emergency switch + toggle exact tenant |
| Pilot size | maksimal 25 untuk pilot pertama |
| Backup/restore evidence | command/tool, integrity, restore target, RTO |
| Metrics | validation, commit, transaction, error rate, alerts |
| Data invariants | draft/inactive, no provisioning, no partial write |
| Operator feedback | issue, severity, decision |
| Incident owner | nama/team/contact |
| Product/HR sign-off | actor + timestamp |
| Decision | proceed / hold / rollback |

## Evidence lokal 2026-08-16

Disposable tenant `1` menjalankan pilot 25 Employee dengan 125 calibrated child rows.
Hasil: 25 draft/inactive, satu batch committed, satu audit batch, error rate 0, tidak
ada stale/cleanup due/alert, tidak ada user atau assignment baru, dan backup→restore
SQLite lulus integrity/FK/count parity. Evidence ini tidak mengaktifkan tenant nyata
dan tidak membuktikan staging, production, PostgreSQL, change window, operator
feedback, atau external Product/HR sign-off.

Development tenant `19` (`PT. GOTONG ROYONG`) kemudian menjalankan controlled pilot
canonical batch `0S7dcgAL1bJNhGzm5CvcPbuPnljTx9yo` dengan 25 Employee sintetis dan
125 child rows. Seluruh root inactive dan Employment draft; batch `COMMITTED`, issue,
error, warning, stale, cleanup due, dan alert bernilai nol. Validation 199.098 ms,
commit 289.854 ms, dan transaksi SQLite 288.716 ms. Created-record trace berjumlah
25 dan commit audit berjumlah satu tanpa PII pilot.

Backup aktual sebelum pilot tersimpan lokal di
`backups/presensi_employee_import_phase11_tenant19_pre_pilot_20260816T0046Z.sqlite3`
(gitignored), SHA-256
`b5fd0894466ab4b6d411fca81c81d49f46b5da206af45333b297652071d4d3b1`, dengan
integrity `ok`. Rehearsal restore disposable setelah pilot juga menghasilkan
integrity `ok`, foreign-key error 0, dan tenant row counts match. Replay idempotent
tidak menambah Employee; global kill switch mengembalikan
`EMPLOYEE_IMPORT_DISABLED` untuk template sementara history/result tetap HTTP 200.
Tidak ada user, pending assignment, assignment, attendance, atau payroll yang dibuat.
Evidence ini menutup controlled pilot development tenant 19, tetapi tidak membuktikan
staging/production atau menggantikan sign-off Product/HR dan incident owner target.
