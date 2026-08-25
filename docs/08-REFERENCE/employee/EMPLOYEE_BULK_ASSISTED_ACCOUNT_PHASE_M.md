---
title: Employee Bulk Assisted Account Phase M Technical Closeout Evidence
document_type: evidence
status: ACTIVE
module: employee
concern: employee-bulk-assisted-account
owner: employee-platform
last_verified: 2026-08-26
verified_against_commit: worktree
supersedes: []
code_references:
  - services/account_provisioning.py
  - services/account_onboarding.py
  - migrations/20260825_employee_account_provisioning_phase_k.sql
  - migrations/20260825_employee_account_onboarding_phase_l.sql
  - app.py
  - templates/account_onboarding.html
  - static/js/account_onboarding.js
  - tests/test_employee_account_phase_m.py
---

# Employee Bulk Assisted Account — Phase M Technical Closeout

Status: **TECHNICAL CLOSEOUT COMPLETE LOCAL — controlled target UAT and rollout HOLD**

## Outcome

Phase M menutup implementation/recovery/regression lokal untuk rangkaian Employee bulk
Phase H–M. Satu test invocation unik membuktikan selection, batch coordination,
Movement Draft, Resign/Archive, assisted account provisioning, first-login onboarding,
Assignment/PKWT independence, dan Attendance→Payroll authority tetap konsisten.

Tidak ada non-disposable migration, external User/account mutation, controlled target
UAT, deployment, production data access, atau infrastructure change. Local technical
completion bukan rollout authorization.

## Verification inventory

Final run pada resource disposable:

```text
Employee bulk Phase H                         6 PASS
Employee bulk Phase I                        6 PASS
Employee bulk Phase J                       10 PASS
Assisted account Phase K                    10 PASS
First-login onboarding Phase L               6 PASS
Technical recovery/security Phase M          2 PASS
Assignment Phase F regression/browser        3 PASS
PKWT domain                                  10 PASS
Attendance downstream                        3 PASS
Attendance/Payroll integration              23 PASS
Payroll source authority                     4 PASS
Total                                       83 PASS, 0 FAIL, 0 SKIP
```

Command scope:

```text
tests/test_employee_bulk_phase_h.py
tests/test_employee_bulk_phase_i.py
tests/test_employee_bulk_phase_j.py
tests/test_employee_account_phase_k.py
tests/test_employee_account_phase_l.py
tests/test_employee_account_phase_m.py
tests/test_assignment_phase_f_regression.py
tests/test_assignment_phase_f_browser_e2e.py
tests/test_pkwt_domain.py
tests/test_attendance_downstream_stage8.py
tests/test_attendance_payroll_integration.py
tests/test_payroll_source_ds5.py
```

Result: `83 passed in 970.88s`, zero failure, zero skip.

## Proven recovery and security properties

- SQLite pre-migration backup dibuat melalui native backup API pada disposable fixture.
- Migration Phase K dan L masing-masing dijalankan dua kali; schema tetap additive dan
  repeatable, operational table snapshot tidak berubah, integrity `ok`, dan FK check
  kosong.
- Backup pre-migration direstore ke database baru; operational snapshot, integrity, dan
  FK state cocok dengan source sebelum migration.
- Dynamic completion memakai known synthetic temporary/final password lalu memindai
  full SQLite dump, provisioning audit payload, onboarding event payload, dan captured
  logs. Kedua plaintext tidak ditemukan.
- Assignment, PKWT, Attendance, Attendance Event, Payroll, dan Payroll profile snapshot
  tidak berubah selama assisted provisioning/onboarding.
- Chromium nyata pada viewport 390x844 dan 1366x950 membuktikan tanpa horizontal
  overflow, upload reference photo, hard reload persistence, enabled password step,
  completion, session rotation, dan dashboard handoff tanpa page error.
- Phase I–J regression mempertahankan idempotency, stale/tamper/race denial, atomic
  rollback, lifecycle owner, dan no-hard-delete contract.
- Phase K–L regression mempertahankan one-time credential, expiry/reissue/session
  revocation, direct route/API gate, invalid image/source denial, reset/cross-tenant/
  disabled/concurrent fail-closed behavior, dan no biometric/Attendance-proof claim.

## External boundary and next decision

Code release kemudian dideploy online pada 2026-08-26 setelah explicit user
authorization. `dev` dan `main` dipromosikan fast-forward ke `c03bfe0`; VPS menjalankan
image immutable `hris-saas-app:c03bfe073df8`. `deploy.sh` membuat backup SQLite konsisten
`presensi-c03bfe073df8-20260826-051738.db`, health lokal/publik HTTP 200, integrity `ok`,
dan FK violation tetap baseline 878. Log pascadeploy tidak memuat marker
traceback/exception/critical/fatal.

Deployment tidak menjalankan migration/cutover domain atau membuat User/Employee.
Tabel Phase K/L belum dibuat pada database sebelum first use, sesuai desain additive/lazy.
Checkpoint berikutnya adalah controlled online UAT oleh operator berwenang: pilih Employee
yang lifecycle login-eligible pada tenant scope, lakukan provision secara sadar, simpan
temporary credential melalui kanal privat, lalu uji first login foto referensi dan forced
password change. Jangan menggunakan data yang tidak berwenang atau menjalankan restore/
migration manual tanpa recovery decision terpisah.
