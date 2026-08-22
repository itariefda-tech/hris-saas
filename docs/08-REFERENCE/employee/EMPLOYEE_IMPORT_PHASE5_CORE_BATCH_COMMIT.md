---
title: Employee Import XLSX Phase 5 Core Batch Commit
document_type: execution-evidence
status: HISTORICAL
module: employee
last_verified: 2026-08-15
code_references:
  - services/employee/import_commit.py
  - services/employee/import_validation.py
  - migrations/20260815_employee_import_phase5.sql
  - app.py
  - tests/test_employee_import_phase5_core_batch_commit.py
---

# Employee Import XLSX — Phase 5 Core Batch Commit

Phase 5 mengubah batch `READY` menjadi Employee draft secara atomic. Scope commit
hanya sheet `Employees` dan alamat `registered` primary dari `Addresses`; sheet
repeatable dan restricted yang memiliki data ditolak sampai phase pemiliknya.

## State dan transaksi

State validasi Phase 4 tetap pada kolom `status`. State mutation additive disimpan
terpisah pada `commit_status`: `NOT_STARTED`, `COMMITTING`, `COMMITTED`,
`FAILED_RETRYABLE`, atau `FAILED_FINAL`. Pemisahan ini menghindari rebuild CHECK
constraint Phase 4 dan mempertahankan bukti bahwa input pernah mencapai `READY`.

Commit menggunakan `BEGIN IMMEDIATE` dan compare-and-set claim token. Di dalam satu
transaksi yang sama, service:

1. mengklaim batch;
2. memverifikasi ulang actor, tenant, expiry, file hash, manifest, reference snapshot,
   duplicate, dan seluruh validation Phase 4;
3. memanggil `EmployeeCreateCoordinator` Phase 1 untuk setiap row;
4. menyimpan `employee_import_created_records`;
5. menulis audit individual serta summary batch yang disanitasi;
6. menyimpan result dan state `COMMITTED`.

Failure pada employee pertama, tengah, terakhir, child, audit, trace, atau finalisasi
melakukan rollback penuh. Status failure baru ditulis sesudah rollback sehingga
tidak ikut membocorkan mutation parsial.

## HTTP dan replay

- `POST /dashboard/admin/employees/import/batches/<batch_id>/commit` membutuhkan
  CSRF, `Idempotency-Key`, `confirmed=true`, dan `warnings_acknowledged=true`.
- `GET /dashboard/admin/employees/import/batches/<batch_id>/result` memulihkan hasil
  dari trace persistence, bukan dari state browser.
- Replay key sama maupun request paralel/key berbeda mengembalikan hasil commit yang
  sama dan tidak membuat Employee tambahan.
- Raw staging file dihapus sesudah commit; replay juga mengulang cleanup secara
  idempotent bila cleanup pertama gagal.

## Invariant

Seluruh Employee hasil import memiliki `is_active=0` dan Employment `draft` setelah
reload. Phase 5 tidak membuat user/password, invitation, assignment, attendance,
payroll profile/transaction, atau notification.

## Evidence

- targeted Phase 5: 12 test termasuk concurrency, replay, stale preview, rollback,
  tenant/actor denial, reload result, dan maximum 500 Employee;
- maximum commit 500 Employee terbukti di bawah 30 detik dan peak memory 80 MiB;
- Phase 4–5: 18 passed dalam 139,88 detik;
- Phase 1–5: 87 passed dalam 159,83 detik;
- combined Employee/PKWT: 159 passed dalam 582,20 detik;
- `py_compile`, `pip check`, dan `git diff --check` lulus.

## Batas tersisa

Family, emergency contact, contract, supervisor/manager second pass, serta child
repeatable lain tetap Phase 6 dan seterusnya. UI import penuh tetap Phase 10.
