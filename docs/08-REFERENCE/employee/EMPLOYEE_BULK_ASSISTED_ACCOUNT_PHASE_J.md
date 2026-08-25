---
title: Employee Bulk Actions Phase J Resign and Archive Safety
document_type: evidence
status: ACTIVE
module: employee
concern: employee-bulk-assisted-account
owner: employee-platform
last_verified: 2026-08-25
verified_against_commit: worktree
supersedes: []
code_references:
  - app.py
  - services/employee/lifecycle_service.py
  - services/employee/bulk_lifecycle.py
  - services/employee/core_service.py
  - migrations/20260825_employee_bulk_phase_j.sql
  - static/js/employee_bulk_phase_h.js
  - templates/dashboard/admin_employees.html
  - tests/test_employee_bulk_phase_j.py
---

# Employee Bulk Actions — Phase J

Status: **COMPLETE — canonical Resign and soft Archive execution**

Phase J menghubungkan mode `Pilih` ke eksekusi Resign dan `Nonaktifkan / Arsipkan`
yang tenant-scoped, auditable, dan atomic. Single-row dan bulk Resign memakai
`ResignationService` yang sama; caller memiliki transaksi sehingga coordinator dapat
membatalkan seluruh cohort bila satu Employee gagal. Tidak ada hard delete.

## Outcome

- Resign memakai common date/reason/notes dan grid finansial terpisah untuk setiap
  Employee. Total dihitung ulang server dari merit, severance, compensation, serta
  kompensasi cuti dikali nilai per hari; nilai total dari browser tidak dipercaya.
- Immediate Resign hanya menerima hari ini atau tanggal lampau dan tidak boleh sebelum
  join date. Tanggal masa depan diarahkan ke workflow Movement effective-date.
- Impact preview menampilkan Assignment aktif yang akan diakhiri, akun Employee yang
  akan dinonaktifkan, root Employee yang akan dinonaktifkan, dan record Payroll yang
  perlu direview tanpa mengubah Payroll.
- Execute Resign menulis resignation `completed`, status/history Employment, mengakhiri
  Assignment aktif, menonaktifkan exact-tenant User Employee, serta menyimpan audit.
- Archive hanya menerima Employee Draft/inactive tanpa active Assignment, account
  conflict, open Movement/Resign, Attendance, atau Payroll dependency. Root diberi
  `deleted_at`, actor, dan reason; seluruh child/history tetap disimpan.
- Preview dan execute maksimum 20 Employee, memerlukan dedicated permission, actor,
  tenant, CSRF, token hash, digest, expiry, expected version, typed confirmation, dan
  idempotency key yang sama.
- `RESIGN N EMPLOYEE` dan `ARSIPKAN N EMPLOYEE` wajib diketik persis. Kegagalan/stale
  pada satu baris menggagalkan seluruh lifecycle mutation; status dan failure batch
  tetap auditable.
- Label action per baris dan bulk menjadi `Nonaktifkan / Arsipkan`. Route hard-delete
  compatibility tetap non-mutating dan mengarahkan operator ke Archive.
- Snapshot preview yang dipersisten tidak menyimpan nama, email, atau nomor Employee;
  identitas hanya dikembalikan dalam response tenant-scoped untuk kebutuhan UI.

## Persistence and migration

Migration additive `migrations/20260825_employee_bulk_phase_j.sql` menggunakan kembali
batch/item/event Phase I dan menambahkan:

- `employee_lifecycle_events` untuk event soft Archive dan before/after state;
- `employee_bulk_lifecycle_results` untuk hubungan item batch ke resignation atau
  lifecycle event beserta result aman.

Migration dijalankan dua kali pada SQLite disposable. Hasilnya idempotent,
`PRAGMA foreign_key_check` kosong, dan Employee existing tidak berubah.

## Traceability

```text
Pilih Employee
→ collective ⋮ → Resign atau Nonaktifkan / Arsipkan
→ common form / financial grid
→ POST /employees/bulk/lifecycle/preview + CSRF
→ canonical ResignationService atau EmployeeArchiveService prepare
→ dependency impact + persisted safe snapshot/version/digest/token hash
→ typed confirmation
→ POST /employees/bulk/lifecycle/execute + CSRF + Idempotency-Key
→ actor/tenant/permission/expiry/version recheck
→ SAVEPOINT + canonical service per Employee
→ all completed atau rollback seluruh cohort
→ lifecycle/history/audit + reloadable batch detail
```

## Verification evidence

Phase J service/API/database/security tests:

```bash
PYTHONPATH=. .venv/bin/pytest -q tests/test_employee_bulk_phase_j.py -k 'not browser' -x
```

Result: **8 passed, 0 failed, 0 skipped**.

Phase J Chromium Resign dan Archive:

```bash
PYTHONPATH=. .venv/bin/pytest -q tests/test_employee_bulk_phase_j.py -k browser -x
```

Result: **2 passed, 0 failed, 0 skipped**.

Employee core, Phase H–I, Movement/Rehire, dashboard, dan Assignment readiness
regression:

```bash
PYTHONPATH=. .venv/bin/pytest -q \
  tests/test_employee_bulk_phase_h.py tests/test_employee_bulk_phase_i.py \
  tests/test_employee_core7_phase10.py tests/test_employee_core7_phase11.py \
  tests/test_employee_core7_phase12.py tests/test_employee_core7_phase13.py \
  tests/test_employee_movement_status_rehire_phase2.py \
  tests/test_employee_movement_status_rehire_phase3.py \
  tests/test_employee_movement_status_rehire_phase4.py \
  tests/test_employee_movement_status_rehire_phase5.py \
  tests/test_employee_movement_status_rehire_phase6.py \
  tests/test_employee_movement_status_rehire_phase7.py \
  tests/test_employee_movement_status_rehire_phase8.py \
  tests/test_employee_movement_status_rehire_phase9.py \
  tests/test_employee_dashboard_v2.py tests/test_assignment_employee_readiness_phase_a.py \
  -k 'not browser and not playwright' -x
```

Result: **87 passed, 0 failed, 0 skipped**. Tiga browser tests yang dikecualikan
kemudian dijalankan terpisah dan menghasilkan **3 passed, 0 failed, 0 skipped**.

Total final gate Phase J dan dependency: **100 passed, 0 failed, 0 skipped**.
Python compile, Node syntax check, `git diff --check`, two-row rollback, stale preview,
idempotent replay, reload history, cross-tenant denial, PII-minimized persistence, dan
browser runtime tanpa page error juga terbukti.

## Boundary and next recommendation

Phase J hanya dijalankan pada resource lokal disposable. Migration belum dijalankan
pada database non-disposable dan tidak ada deployment. Assisted account provisioning
serta first-login onboarding gate tetap belum tersedia. Legacy Client Dashboard masih
memiliki workflow penghapusan/site-removal tersendiri dan tidak diubah diam-diam dalam
phase ini; convergence-nya harus diaudit sebagai concern terpisah sebelum mengklaim
seluruh aplikasi hanya mempunyai satu archive entry point.

Langkah berikutnya adalah **Phase K — Assisted account provisioning**, prioritas
security/data integrity. Phase K aman dikerjakan lokal setelah implementasi mengikuti
platform-owned credential contract; aktivasi pada environment eksternal tetap
memerlukan persetujuan eksplisit.
