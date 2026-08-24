---
title: Assignment Phase C Canonical Employee Identity and Migration Rehearsal
document_type: reference
status: ACTIVE
module: assignment
concern: assignment-canonical-employee-identity
owner: assignment
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/assignment.py
  - services/assignment_identity_migration.py
  - migrations/20260824_assignment_employee_identity_phase_c.sql
  - app.py
  - tests/test_assignment_identity_phase_c.py
  - tests/test_assignment_data_quality_report.py
---

# Assignment Phase C — Canonical Employee Identity

Tanggal implementasi: 2026-08-24
Roadmap: [Assignment and Deployment](../../06-EXECUTION/active-roadmaps/assignment-deployment.md)
Baseline commit: `407a464` plus Phase A–B worktree
Status: **COMPLETE — local implementation and disposable migration rehearsal**

Tidak ada database development/production, credential, external service, deployment,
atau real employee data yang dimutasi. Seluruh mutation test memakai SQLite sementara
pytest. Migration runner belum dipanggil otomatis oleh `_init_db()`; non-disposable
cutover tetap membutuhkan backup terverifikasi, preview, change window, dan persetujuan.

## 1. Hasil utama

Phase C mengubah boundary Assignment menjadi Employee-first:

- `AssignmentService` menerima dan menyimpan `employee_id` sebagai identity canonical;
- input lama `employee_user_id` hanya compatibility adapter yang wajib memetakan tepat
  satu Employee dan menghasilkan warning terukur;
- Employee tanpa User dapat mempunyai Assignment setelah schema Phase C aktif;
- mapping User ambigu tidak ditebak; `employee_user_id` dibiarkan kosong untuk input
  Employee canonical;
- schema lama memberi error actionable `migration_required`, bukan raw integrity error;
- overlap lookup memakai `employee_id`; User ID hanya fallback untuk row legacy yang
  belum mempunyai Employee ID.

Legacy Admin Create masih mempertahankan behavior provisioning existing, tetapi jalur
Assignment-nya tidak lagi User-owned: helper lebih dahulu memastikan Employee tepat
satu, memvalidasi tenant Employee/Site, dan meneruskan `employee_id` bersama relation
User compatibility. Penghapusan side effect Admin Create merupakan lifecycle/product
change terpisah dan tidak diasumsikan oleh migration ini.

## 2. Consumer inventory

Pencarian runtime menemukan 110 referensi SQL Assignment pada `app.py` dan `services/`.
Klasifikasinya:

| Kelompok | Keputusan Phase C |
| --- | --- |
| `services/assignment.py` create/update/overlap | Converged ke Employee-first |
| `_create_assignment*` composition helpers | Menerima `employee_id`; User ID optional compatibility |
| Legacy Admin Create operational helper | Exact Employee + tenant preflight dan canonical ID diteruskan |
| Admin Assignment form/route | Tetap compatibility User selector sampai Phase D |
| `pending_employee_assignments` | Diberi measured Employee resolution tanpa auto-consume |
| PKWT, Movement, Roster, Work Plan, Attendance, Leave, Duty Coverage, Approval, reporting | Dicatat sebagai downstream compatibility consumer; cutover berada di Phase E |
| SHIFT-R1H historical schema rebuild/rollback | Diblokir setelah schema Phase C aktif agar tidak menghidupkan kembali User-mandatory schema |

Phase C sengaja tidak mengubah selector UI, API form contract, PKWT, Attendance, Payroll,
atau consumer lintas modul. Perubahan tersebut mempunyai gate sendiri pada Phase D–E.

## 3. Migration dan remediation contract

`AssignmentIdentityMigration` menjalankan urutan berikut dalam satu transaksi SQLite:

```text
BEGIN IMMEDIATE
-> tambah pending Employee-resolution columns
-> backfill hanya mapping exact + tenant-safe
-> preflight inventory
-> STOP + rollback jika unresolved/ambiguous/mismatch
-> rebuild assignments
-> index + FK + tenant trigger + overlap trigger
-> foreign_key_check + postflight
-> COMMIT
```

Target schema:

- `assignments.employee_id NOT NULL` dengan FK `employees(id) ON DELETE RESTRICT`;
- `assignments.employee_user_id NULL` dengan FK `users(id) ON DELETE SET NULL`;
- `assignments.tenant_id NOT NULL`;
- index tenant/Employee/status/date, Employee/Site, Site/status, User compatibility,
  dan archive status;
- trigger Employee/Site/Client tenant consistency;
- trigger active-period overlap berdasarkan Employee dan interval tanggal.

Remediation report hanya memuat scope, row ID, dan reason code; tidak memuat email atau
nilai PII. Reason utama mencakup unresolved/ambiguous identity, identity mismatch,
missing Site, tenant unresolved/mismatch, dan invalid status.

Recovery contract adalah restore backup SQLite pre-cutover yang telah diverifikasi.
DDL dan backfill bersifat atomic; test ambiguity membuktikan perubahan column/backfill
ikut rollback. File migration sengaja tidak berisi SQL `MIN(id)` atau mapping generik
karena keputusan identity harus dibuat oleh runner tenant-safe.

## 4. Pending Assignment convergence

Bridge pending tetap menyimpan email dan history existing. Phase C menambahkan:

- `employee_id` nullable;
- `identity_resolution_status`;
- index `employee_id, consumed_at, status`.

Open pending row hanya diberi Employee ID ketika tepat satu kandidat tenant-safe.
Unresolved/ambiguous row menjadi migration blocker. Phase C tidak mengonsumsi pending,
tidak membuat Assignment otomatis, dan tidak menghapus row. Retirement baru aman bila:

1. open unresolved/ambiguous = 0;
2. producer baru = 0;
3. seluruh consumer Phase E tidak lagi membaca email bridge;
4. history/reload regression dan UAT Phase F lulus.

## 5. Verification evidence

Final Phase A–C + Assignment quality + SHIFT-R1H + PKWT + Organization/Movement
dependency gate:

```text
39 passed, 0 failed, 0 skipped
```

Coverage yang terbukti:

- Employee tanpa User setelah migration;
- deterministic backfill dan preservation Assignment/pending history;
- ambiguous mapping memblokir serta rollback transaction;
- mandatory Employee ID dan optional User relation pada PRAGMA schema;
- FK, tenant, dan active-period overlap guard;
- legacy User input menjadi warning compatibility adapter;
- unmigrated schema menghasilkan actionable migration error;
- canonical data-quality report menerima Assignment tanpa User;
- replay/rollback SHIFT-R1H diblokir setelah Phase C;
- existing Assignment service, archive, stale-write, Phase B activation, dan
  data-quality regression tetap hijau.

Python compile dan `git diff --check` lulus. Documentation validation lulus untuk
328 Markdown dengan broken link/duplicate authority/duplicate active roadmap/metadata/
stale active reference semuanya 0; documentation test 1 passed. Test browser/UI
belum relevan karena selector/API integration memang scope Phase D. Beberapa legacy
test module tidak dapat dikoleksi oleh interpreter lokal Python 3.9 karena memakai
runtime union annotation tanpa `from __future__ import annotations`; keterbatasan itu
bukan dianggap PASS dan dicatat sebagai gap environment.

## 6. Exit dan rekomendasi

Phase C complete secara lokal. Schema migration telah direhearse tetapi belum diterapkan
ke database development/production. Rekomendasi berikutnya: **Phase D — Assignment
UI/API integration**, priority **blocker**, karena UI masih memilih User sehingga
Employee eligible tanpa akun belum terlihat meskipun service/schema contract sudah
siap. Phase D aman dikerjakan lokal; deployment atau migration non-disposable tetap
membutuhkan persetujuan terpisah.
