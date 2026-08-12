---
title: "Employee Workflow Stage 11 — Deployment & Operations Runbook"
document_type: reference
status: ACTIVE
module: employee
last_verified: 2026-08-10
verified_against_commit: 92ddc03
supersedes: []
code_references: []
---

> Reference only. Canonical module documentation and accepted ADRs take precedence.

# Employee Workflow Stage 11 — Deployment & Operations Runbook

Dokumen ini adalah handoff final Movement, Rehire, Approval, SLA, Notification, Reporting, dan Retention. Setelah checklist otomatis lulus, lanjutkan uji manual; jangan menambah feature ketika rollout berlangsung.

## 1. Pre-deployment

1. Hentikan proses yang menulis database atau gunakan maintenance window.
2. Catat commit/release yang akan dipasang.
3. Buat backup SQLite konsisten. Jangan menyalin file database ketika transaksi aktif.

```bash
cd /Users/ariefda/Documents/hris-saas
mkdir -p backups
sqlite3 "$DATABASE_PATH" ".backup 'backups/pre-employee-workflow-stage11.sqlite3'"
```

Jika aplikasi tidak menggunakan `DATABASE_PATH`, resolve lokasi database dari konfigurasi runtime terlebih dahulu. Jangan menebak path production.

4. Jalankan pemeriksaan tanpa mutation:

```bash
.venv/bin/flask --app app:create_app employee-workflow-migrate
.venv/bin/flask --app app:create_app employee-workflow-readiness-check --json-output
```

## 2. Migrasi additive

Migrasi hanya menambah table, column, dan index. Tidak ada drop/rename data bisnis.

```bash
.venv/bin/flask --app app:create_app employee-workflow-migrate --apply
.venv/bin/flask --app app:create_app employee-workflow-readiness-check --json-output
```

Jangan lanjut jika `ready=false`. Warning boleh diterima hanya setelah dicatat oleh operator; `sla_job_never_run` normal pada deployment pertama.

## 3. Scheduler

Jalankan SLA setiap 15 menit dan retention sekali sehari. Command SLA tidak pernah auto-approve.

```cron
*/15 * * * * cd /Users/ariefda/Documents/hris-saas && .venv/bin/flask --app app:create_app employee-approval-sla-process >> logs/employee-workflow-sla.log 2>&1
20 2 * * * cd /Users/ariefda/Documents/hris-saas && .venv/bin/flask --app app:create_app employee-workflow-retention >> logs/employee-workflow-retention.log 2>&1
```

Untuk macOS production, gunakan `launchd` bila cron tidak diizinkan. Pastikan working directory, environment database, dan user OS sama dengan proses aplikasi.

Default retention:

- Idempotency response: 30 hari.
- Notification workflow yang sudah dibaca: 180 hari.
- Job run history: 365 hari.
- Movement/Rehire request dan audit bisnis: tidak dihapus.

## 4. Monitoring dan alert

Health endpoint untuk operator berizin:

```text
GET /dashboard/admin/employees/workflow-jobs/health
```

Alert wajib dibuat bila:

- health berstatus `DEGRADED`;
- latest SLA job `FAILED`;
- job tidak berjalan lebih dari 30 menit;
- `overdue_unescalated` lebih dari nol;
- command scheduler keluar non-zero.

Audit export harus menghasilkan action `employee_workflow_audit_export`. Periksa bahwa hanya role dengan `employee_workflow.export` yang melihat dan menjalankan export.

## 5. Backup–restore drill

Lakukan pada file drill, bukan database production aktif.

```bash
cp backups/pre-employee-workflow-stage11.sqlite3 backups/restore-drill.sqlite3
sqlite3 backups/restore-drill.sqlite3 "PRAGMA integrity_check;"
sqlite3 backups/restore-drill.sqlite3 "SELECT COUNT(*) FROM employee_movement_requests;"
```

Hasil `PRAGMA integrity_check` wajib `ok`. Cocokkan jumlah request dan sample Movement/Rehire dengan catatan sebelum deployment.

## 6. Uji manual terarah

Gunakan tiga akun berbeda bila bukan emergency override.

1. Requester membuat dan Submit Movement; pastikan Draft dan Submitted mempunyai timestamp berbeda.
2. Approver melihat request pada Approval Inbox dan menerima notification.
3. Approver lain/non-requester melakukan Approve atau Reject; alasan Reject wajib.
4. Applier melakukan Apply; double-click atau request dengan Idempotency-Key sama tidak menjalankan mutation dua kali.
5. Pastikan row tabel berubah tanpa refresh dan timeline menampilkan aktor/waktu yang benar.
6. Uji Rehire `KEEP_DISABLED`, lalu kasus terpisah `REACTIVATE_ON_APPLY`.
7. Pastikan Shift/Work Mode tidak muncul pada Rehire dan tetap dikelola Employee Roster.
8. Ubah satu deadline test menjadi overdue, jalankan SLA processor dua kali, dan pastikan hanya satu escalation serta tidak ada auto-approve.
9. Buka Workflow Analytics; cocokkan KPI dengan sample request.
10. Export CSV dengan role berizin dan tanpa izin; pastikan audit log hanya tercipta untuk export berhasil.
11. Pastikan tenant lain tidak muncul pada Inbox, Analytics, Audit Pagination, CSV, dan health overdue count.

## 7. Rollback

1. Nonaktifkan scheduler SLA dan retention.
2. Rollback aplikasi ke release sebelumnya.
3. Biarkan schema additive tetap ada karena release lama mengabaikan column/table baru.
4. Restore database hanya bila ada bukti corruption atau mutation salah; restore akan membuang transaksi setelah waktu backup.
5. Catat alasan rollback, waktu, operator, request terdampak, dan hasil validasi.

Jangan menghapus table/column Stage 1–11 sebagai prosedur rollback normal.

## 8. Go/No-Go

Go bila:

- readiness `ready=true`;
- regression otomatis lulus;
- backup dan restore drill valid;
- scheduler berjalan dan health tidak degraded;
- permission Requester/Approver/Applier/Exporter telah diuji;
- seluruh skenario manual kritis lulus.

No-Go bila ada blocker schema, cross-tenant exposure, duplicate mutation, auto-approval, audit export tanpa izin, atau rollback database tidak dapat dilakukan.
