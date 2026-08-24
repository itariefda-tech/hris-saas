---
title: Assignment Employee Readiness Phase B Activation Implementation
document_type: reference
status: ACTIVE
module: assignment
concern: assignment-employee-readiness-activation
owner: employee
last_verified: 2026-08-24
verified_against_commit: worktree
supersedes: []
code_references:
  - services/employee/readiness.py
  - services/employee/core_service.py
  - app.py
  - static/js/employee_data_tab6_detail.js
  - templates/dashboard/employees/tabs/_employment.html
  - tests/test_employee_readiness_phase_b.py
---

# Assignment Employee Readiness — Phase B Activation Implementation

Tanggal implementasi: 2026-08-24
Roadmap: [Assignment and Deployment](../../06-EXECUTION/active-roadmaps/assignment-deployment.md)
Baseline commit: `407a464` plus Phase A worktree
Status: **COMPLETE — local runtime implementation and regression evidence**

Phase B tidak mengubah schema, migration, Assignment selector, Assignment identity,
User account, credential, Attendance, Payroll, atau data production. Seluruh mutation
verification memakai database SQLite sementara yang dibuat pytest.

## 1. Hasil utama

Phase B menambahkan satu service readiness Employee canonical dan satu aksi aktivasi
eksplisit. `Simpan Employment` tidak lagi dapat menyamarkan transisi Draft menjadi
Active, dan checkbox form edit root tidak dapat menjadi bypass aktivasi.

Flow runtime sekarang:

```text
Employee Draft
-> GET activation readiness
-> shared six-section score + critical-field gate
-> operator memilih target Active/Probation/Contract/Permanent
-> POST activate dengan readiness version
-> BEGIN IMMEDIATE
-> revalidate + compare version
-> update Employment status + employees.is_active
-> write employment history
-> commit
```

Tidak ada User, password, invitation, Assignment, Attendance, atau Payroll state yang
dibuat oleh flow tersebut.

## 2. Shared readiness contract

`EmployeeReadinessService` menjadi sumber runtime untuk:

- completeness enam section yang juga dipakai Employee Summary/header;
- threshold 40% dengan nilai diskret pertama 50% atau tiga dari enam section;
- critical-field hard gate;
- lifecycle activation status;
- account status sebagai information-only;
- `ready_for_activation`, `needs_attention`, dan `assignment_eligible` derived state.

Service tidak menyimpan persentase atau synthetic lifecycle status. Readiness selalu
dihitung dari Employee tables current. Email placeholder `@example.invalid`, email
tidak valid, duplicate canonical email dalam tenant, atau tenant mismatch gagal pada
critical gate.

Directory filter `profile_completeness=incomplete` masih memakai legacy core-field
SQL dan Assignment dropdown masih User-owned. Keduanya tidak dinyatakan converged
pada Phase B dan tetap menjadi pekerjaan roadmap berikutnya.

## 3. Endpoint dan UI

| Endpoint | Permission | Behavior |
| --- | --- | --- |
| `GET /dashboard/admin/employees/<id>/activation-readiness` | Employee view | Read-only readiness tanpa PII value |
| `POST /dashboard/admin/employees/<id>/activate` | Employee manage | Atomic explicit activation |
| `POST /dashboard/admin/employees/<id>/employment` | Employee manage | Menyimpan Employment; Draft -> eligible status ditolak |

Employment binder menampilkan:

- lifecycle dan root-active state;
- completeness `n/6` dan threshold;
- critical-field readiness;
- account status tanpa menjadikannya prerequisite;
- daftar blocker;
- target status serta tombol `Aktifkan Employee` hanya ketika ready.

Form edit Employee yang mencoba mengubah root inactive menjadi active diarahkan ke
Employment readiness. Sinkronisasi Tab 6 juga mempertahankan status Employment
existing ketika form edit tidak mengirim field status; ia tidak lagi mengisi status
kosong sebagai Draft.

## 4. Atomicity, concurrency, dan audit

Activation route mengambil SQLite write lock `BEGIN IMMEDIATE`, kemudian service:

1. membaca ulang readiness current;
2. mewajibkan `expected_readiness_version`;
3. membandingkan SHA-256 version atas lifecycle, section/count, critical value
   fingerprints, dan state timestamp tanpa mengirim PII mentah;
4. menolak stale state dengan HTTP 409;
5. mengubah `employee_employments.employment_status` dan `employees.is_active`;
6. menulis `employee_employment_histories.change_type=employee_activation`;
7. menyerahkan commit/rollback kepada route.

Audit route tetap ditulis setelah business commit, sementara history minimal berada
dalam transaksi yang sama dengan dua lifecycle mirror. Failure sintetis pada insert
history membuktikan kedua update lifecycle ikut rollback.

## 5. Regression dan failure yang diperbaiki

Targeted Phase B:

```text
6 passed in 34.54s
```

Employee/Assignment dependency regression setelah perbaikan:

```text
34 passed in 158.15s
```

Movement/Rehire dan import Draft regression:

```text
45 passed in 113.52s
```

Total final relevant gate: **79 passed, 0 failed, 0 skipped**.

Satu failure dependency sempat ditemukan pada
`test_employee_edit_hydrates_values_shown_by_canonical_detail`: form edit tanpa
`employment_status` diubah helper legacy menjadi Draft, guard baru menolak transisi,
dan seluruh Tab 6 sync rollback. Root cause diperbaiki dengan mempertahankan status
Employment existing; isolated rerun 1 passed dan full 34-test gate kemudian hijau.

Static verification:

- Python compile: passed;
- JavaScript syntax `node --check`: passed;
- documentation validation: 327 Markdown passed, broken link/duplicate authority/
  duplicate roadmap/metadata/stale active reference all 0;
- documentation test: 1 passed in 0.40s;
- `git diff --check`: passed.

## 6. Batas dan keputusan exit

Phase B selesai untuk explicit Employee activation readiness. Gap berikut tetap jelas:

1. Assignment masih menemukan User, bukan eligible Employee;
2. `assignments.employee_user_id` masih mandatory compatibility identity;
3. Directory incomplete filter belum memakai shared six-section result;
4. legacy Admin Create masih mempunyai operational auto-provisioning path dan wajib
   dikonvergensikan sebelum identity migration/final release;
5. data development Draft/root-active/assigned dari Phase A belum dinormalisasi.

Rekomendasi berikutnya: **Phase C — Canonical Assignment identity and migration
rehearsal**, dengan preflight pertama menginventarisasi dan memutus legacy Admin Create
auto-provisioning consumer. Migration hanya direhearse pada disposable database dan
tidak boleh memutasikan data development/production tanpa preview serta persetujuan.
