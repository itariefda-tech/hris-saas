---
title: Employee Bulk Actions Phase I Batch Coordinator and Movement Draft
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
  - services/employee/bulk_movement.py
  - services/employee/core_service.py
  - migrations/20260825_employee_bulk_phase_i.sql
  - static/js/employee_bulk_phase_h.js
  - templates/dashboard/admin_employees.html
  - tests/test_employee_bulk_phase_i.py
---

# Employee Bulk Actions — Phase I

Status: **COMPLETE — batch coordinator and atomic Movement Draft creation**

Phase I menghubungkan mode `Pilih` Phase H ke canonical `MovementService`. Eksekusi
selalu menghasilkan satu individual Movement request berstatus `DRAFT` per Employee
dalam satu transaksi batch. Phase ini tidak menjalankan Submit, Approve, Apply,
activation, Assignment, PKWT, credential, Attendance, atau Payroll mutation.

## Outcome

- Common form menyediakan Promotion, Demotion, Mutation, Rotation, dan Employment
  Status Change dengan effective date, reason, notes, serta target structure/status.
- Preview menjalankan eligibility Phase H dan normalisasi/conflict check canonical
  Movement untuk setiap Employee sebelum tombol execute tersedia.
- Preview menyimpan batch, item version, digest, token hash, expiry 30 menit, serta
  immutable event. Token plaintext hanya dikembalikan ke sesi browser yang membuat
  preview dan tidak disimpan.
- Execute dibatasi exact tenant, permission `employee_movement.create`, actor pembuat
  preview, token, digest, expiry, dan `Idempotency-Key` 8–200 karakter.
- Seluruh individual Draft dibuat melalui `MovementService.create_request`; source
  ditandai `employee_bulk_movement_phase_i` dan request tetap `DRAFT` tanpa requester/
  approval timestamp.
- Perubahan Employee/lifecycle/reference/open Movement setelah preview menjadikan batch
  `STALE`; expiry menjadi `EXPIRED`. Kegagalan satu baris menggagalkan seluruh Draft
  dan menyimpan batch `FAILED` tanpa hasil parsial.
- Retry browser menggunakan key yang sama. Replay sukses mengembalikan result existing,
  sedangkan key berbeda atau reuse lintas batch ditolak.
- Detail batch dapat dimuat ulang oleh actor yang sama dan menampilkan request status,
  result, failure, serta event history tanpa token, token hash, idempotency hash, atau
  version hash.

Contract Extension sengaja tidak ditawarkan pada common-form awal. Canonical contract
memerlukan snapshot/detail kontrak yang dapat berbeda per Employee; menyederhanakannya
menjadi satu tanggal cohort akan menyesatkan dan berisiko invalid draft. Backend tetap
memakai semantic contract canonical bila payload lengkap diberikan, sedangkan UX bulk
Contract Extension menunggu rancangan grid per-employee terpisah.

## Persistence and migration

Migration additive
`migrations/20260825_employee_bulk_phase_i.sql` membuat:

- `employee_bulk_batches` untuk tenant/action/status/actor, request snapshot, digest,
  token hash, expiry, idempotency hash, result, dan failure;
- `employee_bulk_batch_items` untuk ordering, preview outcome, expected version,
  result, dan link individual Movement request;
- `employee_bulk_batch_events` untuk append-only preview/execute outcome.

Migration rehearsal dijalankan dua kali pada SQLite disposable, menghasilkan schema
yang sama, `PRAGMA foreign_key_check` kosong, serta tidak mengubah Employee,
Employment, atau Assignment existing.

## Traceability

```text
Pilih Employee
→ collective ⋮ → Preview Movement
→ common Movement form
→ POST /employees/bulk/movement/preview + CSRF
→ EmployeeBulkPreviewService lifecycle check
→ MovementService.preview_request canonical normalization/conflict check
→ persisted batch + version/digest/token hash + PREVIEW_CREATED
→ acknowledgement
→ POST /employees/bulk/movement/execute + CSRF + Idempotency-Key
→ tenant/actor/token/digest/expiry/version recheck
→ SAVEPOINT + MovementService.create_request per Employee
→ individual DRAFT requests + batch COMPLETED + immutable event
→ reload detail/history
```

## Verification evidence

Final dependency command:

```bash
.venv/bin/pytest -q \
  tests/test_employee_bulk_phase_i.py \
  tests/test_employee_bulk_phase_h.py \
  tests/test_employee_movement_status_rehire_phase2.py \
  tests/test_employee_movement_status_rehire_phase3.py \
  tests/test_employee_movement_status_rehire_phase4.py \
  tests/test_employee_movement_status_rehire_phase6.py \
  tests/test_employee_movement_operational_readiness_stage7.py \
  tests/test_employee_movement_status_rehire_phase8.py \
  tests/test_employee_movement_status_rehire_phase9.py \
  tests/test_employee_movement_semantic_contract.py \
  tests/test_employee_movement_organization_placement.py \
  tests/test_employee_movement_rbac_ui_stage6.py \
  tests/test_employee_blacklist_status.py \
  tests/test_employee_account_registration_filter_playwright_e2e.py \
  tests/test_employee_dashboard_v2.py
```

Result: **96 passed, 0 failed, 0 skipped** in 1169.80 seconds.

Coverage yang terbukti:

- additive and repeatable migration rehearsal serta foreign-key integrity;
- preview token hashing, digest tamper rejection, expiry, PII-minimized persistence;
- exact actor/tenant/permission boundary;
- existing Movement conflict dan stale employment version;
- atomic two-Draft success dan rollback saat baris kedua gagal;
- same-key replay, different-key rejection, reload detail, event, dan Movement history;
- no Employee/Employment/Assignment mutation sebelum maupun sesudah Draft creation;
- Chromium two-Employee preview/acknowledgement/execute dengan hasil dua Draft;
- Phase H selection/mobile/read-only preview, List Employee, account filter, Movement
  RBAC/semantic/organization/lifecycle/apply, serta blacklist regression.

Static gates juga lulus melalui Python compile, Node syntax check, `git diff --check`,
dan template/browser runtime tanpa page error.

## Boundary and next recommendation

Phase I belum menjalankan migration atau deployment pada database non-disposable.
Resign, archive, dan account provisioning tetap read-only sesuai Phase H. Langkah
berikutnya adalah **Phase J — Resign and archive safety**, prioritas data integrity,
karena endpoint single-row existing memutasi lifecycle/User dan harus diekstrak ke
canonical transaction owner sebelum batch execute boleh tersedia. Phase J aman
dikerjakan lokal pada fixture disposable; migration/deployment eksternal tetap
memerlukan persetujuan eksplisit.
