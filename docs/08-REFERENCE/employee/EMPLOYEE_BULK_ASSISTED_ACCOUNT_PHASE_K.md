---
title: Employee Bulk Assisted Account Phase K Evidence
document_type: evidence
status: HISTORICAL
module: employee
concern: employee-bulk-assisted-account
owner: employee-platform
last_verified: 2026-08-25
verified_against_commit: worktree
supersedes: []
code_references:
  - services/account_provisioning.py
  - migrations/20260825_employee_account_provisioning_phase_k.sql
  - app.py
  - repositories/employee/core_repository.py
  - static/js/employee_bulk_phase_h.js
  - templates/dashboard/admin_employees.html
  - tests/test_employee_account_phase_k.py
---

# Employee Bulk Assisted Account — Phase K

Status: **COMPLETE LOCAL — deployment and external account mutation HOLD**

> Historical Phase K evidence. The current credential length is 8 characters as defined
> by `TEMPORARY_CREDENTIAL_LENGTH`; do not reuse the 16-character statement below as a
> current implementation contract.

## Outcome

Phase K menambahkan satu owner Platform/Auth untuk assisted Employee account:

- preview actor-bound menyimpan selected Employee, version snapshot, digest, token hash,
  expiry, item outcome, dan audit event;
- execute all-or-none membuat User role `employee` dari exact canonical Employee dan
  tenant, tanpa mengaktifkan Employee atau membuat Assignment/PKWT/Attendance/Payroll;
- password sementara acak mempunyai 16 karakter, berlaku maksimum 72 jam, di-hash pada
  User, dan plaintext hanya tersedia pada response sukses pertama;
- response credential memakai `Cache-Control: no-store, private`; replay idempotent dan
  batch reload tidak mengembalikan plaintext;
- reissue hanya berlaku untuk assisted account `SETUP_PENDING`, menaikkan revision,
  mencabut credential/sesi lama, dan mengembalikan kode baru satu kali;
- Directory memproyeksikan `Unregistered`, `Registered - Setup pending`,
  `Registered - Ready`, dan `Registered - Disabled`;
- UI mewajibkan acknowledgement private delivery, menampilkan result summary, dan
  menyembunyikan setiap credential sampai operator memilih `Tampilkan & salin` pada
  Employee tersebut.

## Security boundary

Phase L belum tersedia. Karena route/API onboarding-only belum dapat ditegakkan,
assisted User `SETUP_PENDING` ditolak pada login server-side walaupun password benar.
Credential kedaluwarsa ditolak dengan aman. Ini mencegah dashboard/API bypass tanpa
menganggap banner `must_change_password` sebagai security gate.

Tidak ada endpoint untuk membaca password existing. Plaintext tidak masuk provisioning,
credential-issue, batch-result, event, atau audit persistence. Cross-tenant Employee dan
email yang sudah dimiliki User tenant/role lain ditolak tanpa re-parenting atau identity
fallback.

## Persistence and recovery

Migration additive dan repeatable menambah:

- `employee_account_provisionings`;
- `employee_account_credential_issues`;
- `employee_bulk_account_results`.

Migration direhearse dua kali pada SQLite disposable dengan foreign-key check bersih.
Atomic failure pada account kedua membatalkan seluruh User/provisioning/credential
cohort dan mempertahankan batch `FAILED` untuk audit. Tidak ada migration non-disposable,
backup/restore target, deployment, push, atau external mutation pada Phase K.

## Verification

Final unique test set:

```text
Phase H–K service/API/database/security/Chromium: 32 PASS
Employee Directory/Assignment/session downstream: 17 PASS
Total: 49 PASS, 0 FAIL, 0 SKIP
```

Coverage yang terbukti:

- additive/repeatable schema dan zero plaintext column/value persistence;
- unique credential/hash/expiry, one-time response, no-store, dan idempotent replay;
- exact tenant/role/email guard, cross-tenant privacy, global email conflict, RBAC,
  acknowledgement, CSRF route path, dan actor-bound batch;
- two-account atomic rollback, stale version, batch reload, safe result persistence,
  reissue revision, old-password invalidation, dan session revocation;
- expired credential dan assisted pre-Phase-L login lock fail closed;
- four-state Directory projection dan no Employee/Assignment/Attendance side effect;
- Chromium preview/execute, hidden-until-reveal credential, reload state, serta reissue;
- Phase H selection, Phase I Movement Draft, Phase J Resign/Archive, Assignment Phase F,
  Employee Directory, dan tenant/session baseline regression.

Satu defect ditemukan dan diperbaiki selama verification: rule CSS umum pada elemen
`code` mengalahkan atribut `hidden`, sehingga credential terlihat sebelum reveal.
Selector `code[hidden]` sekarang memaksa `display:none`. Test Chromium Phase H juga
dikonvergensikan dari preview langsung/read-only ke acknowledgement dan persisted
preview Phase K, sambil mempertahankan assertion bahwa preview tidak memutasi Employee,
User, Assignment, atau lifecycle.

## Remaining gate

Phase L wajib menyediakan onboarding-only route/API gate, photo capture/upload dengan
source audit, forced password change, completion state, session regeneration, logout,
serta denial untuk direct URL/API, concurrent/disabled/cross-tenant access. Sampai itu
selesai dan Phase M rollout evidence tersedia, deploy dan account mutation pada target
eksternal tetap tidak diotorisasi.
