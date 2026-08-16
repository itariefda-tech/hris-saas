---
title: Employee Import XLSX Phase 10 Operator Runbook
document_type: runbook
status: ACTIVE
module: employee
last_verified: 2026-08-16
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/employee/import_operations.py
  - services/employee/import_validation.py
  - services/employee/import_commit.py
  - tests/test_employee_import_phase10_ui_operations.py
  - tests/test_employee_import_phase10_playwright_e2e.py
---

# Employee Import XLSX — Phase 10 Operator Runbook

Runbook ini untuk batch create-only Employee XLSX. Semua diagnosis dan recovery
wajib memakai `batch_id` dan `tenant_id` yang sudah dikonfirmasi. Jangan mengubah
status batch langsung dengan SQL dan jangan menghapus staging secara manual.

## Pemeriksaan awal

Jalankan dari environment aplikasi yang memakai database dan private storage yang
sama dengan instance target. Ambil backup sesuai prosedur environment sebelum
recovery insiden. Mulai dengan perintah read-only:

```bash
flask employee-import-stale-report --stale-minutes 15
```

Output tidak memuat isi workbook atau restricted value. Untuk satu batch, catat
`recovery_action`, `created_record_count`, `batch_audit_count`, dan `storage_ok`.

## Cleanup staging expired

```bash
flask employee-import-cleanup
```

Perintah ini idempotent. Ia hanya membersihkan private staging batch yang expired
dan mengubah batch menjadi `EXPIRED`; Employee yang sudah di-commit tidak dihapus.
Jalankan terjadwal, lalu pantau `expired_batches_cleaned`. Angka yang terus tinggi
atau cleanup gagal adalah incident storage/retention.

## Recovery stale COMMITTING

Selalu lakukan dry-run dahulu:

```bash
flask employee-import-recover \
  --batch-id <OPAQUE_BATCH_ID> \
  --tenant-id <TENANT_ID> \
  --stale-minutes 15
```

Hanya `recovery_action=RESET_RETRYABLE` yang boleh diterapkan:

```bash
flask employee-import-recover \
  --batch-id <OPAQUE_BATCH_ID> \
  --tenant-id <TENANT_ID> \
  --stale-minutes 15 \
  --apply
```

Service melakukan `BEGIN IMMEDIATE`, memverifikasi ulang tidak ada created-record,
audit commit, atau persisted result, serta memastikan file staging masih ada dan
hash/size cocok. Jika ditemukan mutation evidence, staging hilang, atau staging
berubah, jangan retry commit. Eskalasi untuk reconciliation manual dan pertahankan
database serta private storage sebagai evidence.

Setelah reset berhasil, operator meminta actor pemilik batch membuka ulang URL
workspace dan menekan commit sekali. Idempotency dan CAS mencegah duplicate create.

## Audit dan metrics lookup

Gunakan parameter binding pada client SQLite, jangan interpolasi input operator.
Query diagnosis tenant-scoped:

```sql
SELECT batch_id, tenant_id, actor_user_id, status, commit_status,
       employee_count, child_count, error_count, warning_count,
       validation_duration_ms, commit_duration_ms, transaction_duration_ms,
       commit_error_code, created_at, validated_at, commit_started_at,
       committed_at, expires_at, file_cleaned_at
FROM employee_import_batches
WHERE tenant_id = ? AND batch_id = ?;
```

```sql
SELECT id, action, actor_email, actor_user_id, actor_role, summary,
       details_json, created_at
FROM audit_logs
WHERE tenant_id = ?
  AND details_json LIKE ?
  AND (entity_type = 'employee_import_batch'
       OR action = 'EMPLOYEE_IMPORT_BATCH_COMMIT')
ORDER BY id;
```

Parameter `LIKE` adalah `%"batch_id":"<OPAQUE_BATCH_ID>"%`. Jangan menyalin
`details_json` ke kanal publik. Untuk trace hasil, cocokkan
`employee_import_created_records` memakai tenant dan batch yang sama.

## Kill switch dan containment

Phase 11 memakai global emergency switch default-off dan toggle tenant yang
package-independent:

```text
EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=1
```

Aktivasi tenant dimiliki `Owner Console -> Tool Builder -> Fitur Independen -> Bulk
Import Employee (XLSX)`. Global switch dan toggle tenant wajib sama-sama aktif. Kill
switch utama adalah mengubah
`EMPLOYEE_IMPORT_XLSX_CREATE_ONLY_ENABLED=0` lalu restart/reload deployment sesuai
prosedur environment. Flag off menutup endpoint mutation berikut:

- `GET /dashboard/admin/employees/import/template.xlsx`;
- `POST /dashboard/admin/employees/import/batches`;
- `POST /dashboard/admin/employees/import/batches/<batch_id>/commit`.

Workspace, batch detail/issues/result, dan Employee detail tetap read-only agar
operator dapat diagnosis. Toggle tenant off menutup tenant tersebut walaupun flag
global bernilai true. Ingress/WAF block untuk tiga endpoint di atas tetap dapat
dipakai sebagai containment defense-in-depth. Jangan mengubah database saat incident.

Review tenant rollout dan alert aman dengan:

```bash
flask employee-import-rollout-report --tenant-id <TENANT_ID>
```

Sebelum rollout target, jalankan rehearsal SQLite disposable:

```bash
flask employee-import-backup-restore-rehearsal --tenant-id <TENANT_ID>
```

Hasil lokal tidak membuktikan backup/restore PostgreSQL atau environment hosted.

## Safe incident response

1. Hentikan mutation baru dengan containment di atas dan catat waktu serta tenant.
2. Jalankan stale report; jangan langsung memakai `--apply`.
3. Cocokkan batch, created trace, audit, hash staging, dan metrics.
4. Gunakan recovery otomatis hanya untuk `RESET_RETRYABLE`.
5. Untuk evidence mutation, lakukan reconciliation manual; jangan delete Employee
   atau replay batch tanpa keputusan incident owner.
6. Setelah perbaikan terverifikasi di data disposable, buka containment bertahap.
7. Jalankan cleanup expired dan simpan output command yang sudah direduksi sebagai
   evidence insiden.

Hard limit tetap 500 Employee, 2.500 child rows, dan 10 MiB per workbook. Phase 10
benchmark memenuhi target validation/commit di bawah 30 detik dan peak memory di
bawah 80 MiB; jangan menaikkan limit tanpa benchmark baru. Atomicity tidak boleh
diganti menjadi partial/chunk commit melalui prosedur operasional.
